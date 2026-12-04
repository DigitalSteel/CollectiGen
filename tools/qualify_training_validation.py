"""Run an exact stopped-run held-out native candidate, without product admission.

No command writes an evaluator qualification profile. The normal process owner
enforces GPU/tree cancellation and recovery. The coordinator reviews retained
candidate evidence before pinning independent product qualification.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.background_jobs import BackgroundJobManager
from core.training_checkpoint_export import export_checkpoint
from core.training_execution import recovery_choices, restore_review
from core.training_process import (_bytes, ProcessInput, TrainingProcessResult, TrainingProcessService,
    TrainingRunJournal, _read)
from core.training_result import SdxlTrainingResultService
from core.training_validation import (PROFILE, WORKER, RESULT_NAME,
    OWNED_NATIVE_CODE, TrainingValidationService, qualified_profile, restore_prepared)
from core.training_verification import verified_receipt_hashes


SHA = re.compile(r'[0-9a-f]{64}\Z')


def _sha(value):
    if not SHA.fullmatch(value or ''):
        raise ValueError('Choose an exact 64-character SHA-256 receipt.')
    return value


def _stopped(plan):
    process = TrainingProcessService()
    rows, tip = TrainingRunJournal(plan.destination).read()
    if not rows:
        raise ValueError('The selected run has no process journal.')
    recovered = process.recover(plan.destination, tip)
    rows, fresh_tip = TrainingRunJournal(plan.destination).read()
    if not recovered.tree_stopped or recovered.journal_tip != fresh_tip:
        raise ValueError('The selected run needs process recovery before evaluation.')
    details = rows[-1]['details']
    return process, TrainingProcessResult(rows[-1]['state'], plan.destination,
        details.get('message', ''), details.get('exit_code'), True, fresh_tip)


def _model(options, plan, contract, process, outcome):
    if options.result_anchor_sha:
        if outcome.status != 'exited_unverified' or outcome.exit_code != 0:
            raise ValueError('The selected final result did not finish normally.')
        return SdxlTrainingResultService().verify(plan, outcome, contract,
            _sha(options.result_anchor_sha))
    if not options.checkpoint_anchor_sha or options.checkpoint_sequence is None or not options.export:
        raise ValueError('Choose one exact anchored checkpoint and existing export.')
    anchor = _sha(options.checkpoint_anchor_sha)
    matches = [row['previous'] for row in recovery_choices(plan, contract, anchor)
               if row['sequence'] == options.checkpoint_sequence]
    if len(matches) != 1:
        raise ValueError('The checkpoint selection is no longer available.')
    previous = matches[0]
    destination = Path(options.export).absolute()
    if not destination.is_file() or not destination.with_suffix('.evaluation-export.json').is_file():
        raise ValueError('Create and review the checkpoint export before native qualification.')
    export = export_checkpoint(plan, contract, previous, destination,
        confirmed_selection=hashlib.sha256(_bytes(previous)).hexdigest(), process_service=process)
    return previous, export


def _inventories(contract):
    selected = {row['purpose']: row for row in contract['process']['inventories']}
    if set(selected) != {'source_inventory', 'environment_inventory',
                          'python_base_inventory', 'package_inventory'}:
        raise ValueError('The retained software inventory selection is incomplete.')
    return {
        'source_root': selected['source_inventory']['root'],
        'source_inventory': selected['source_inventory']['manifest_path'],
        'environment_root': selected['environment_inventory']['root'],
        'environment_inventory': selected['environment_inventory']['manifest_path'],
        'python_base_root': selected['python_base_inventory']['root'],
        'python_base_inventory': selected['python_base_inventory']['manifest_path'],
        'package_inventory': selected['package_inventory']['manifest_path'],
    }


def run_candidate(options, *, service=None, jobs=None):
    plan, contract = restore_review(options.review, _sha(options.review_sha))
    process, outcome = _stopped(plan)
    selected = _model(options, plan, contract, process, outcome)
    service = service or TrainingValidationService(process=process)
    prepared = service.prepare_candidate(plan, contract, selected,
        root=options.root, name=options.name, interpreter=plan.command[0], **_inventories(contract))
    if len(prepared.request['cases']) < 2:
        raise ValueError('Native qualification needs at least two exact Validation images in one job.')
    print(_bytes({'kind': 'sdxl_heldout_validation_candidate_preview',
        'process_fingerprint': prepared.plan.fingerprint,
        'training_process_fingerprint': plan.fingerprint,
        'sample_count': len(prepared.request['cases']),
        'timesteps': prepared.request['timesteps'],
        'model_origin': prepared.request['model_origin'],
        'review_path': str(prepared.review_path), 'review_sha256': prepared.review_sha256,
        'timeout_seconds': prepared.plan.timeout_seconds,
        'product_readiness': False}).decode('utf-8'), flush=True)
    jobs = jobs or BackgroundJobManager()
    result = service.run_candidate(prepared, jobs, confirmed_fingerprint=prepared.plan.fingerprint)
    print(_bytes({'kind': 'sdxl_heldout_validation_candidate_outcome',
        'status': result.status, 'process_fingerprint': prepared.plan.fingerprint,
        'report_sha256': hashlib.sha256(_bytes(result.report)).hexdigest() if result.report else None,
        'sample_count': len(result.report['values']) if result.report else 0,
        'mean_mse': result.report['mean_mse'] if result.report else None,
        'elapsed_seconds': result.report['elapsed_seconds'] if result.report else None,
        'peak_cuda_memory_bytes': result.report['peak_cuda_memory_bytes'] if result.report else None,
        'product_readiness': False}).decode('utf-8'), flush=True)
    return 0 if result.status == 'candidate_complete' else 2


def evidence_draft(options):
    """Recheck one candidate and print a non-admitting aggregate draft."""
    prepared = restore_prepared(options.review, _sha(options.review_sha))
    if not prepared.candidate:
        raise ValueError('Only an exact candidate review can supply native evidence.')
    captured = {item.path: item.sha256 for item in prepared.plan.inputs}
    owned = {str(WORKER): hashlib.sha256(WORKER.read_bytes()).hexdigest(),
        str(ROOT / 'core/training_validation.py'):
            hashlib.sha256((ROOT / 'core/training_validation.py').read_bytes()).hexdigest(),
        **{str(path): ProcessInput.capture(path).sha256 for path in OWNED_NATIVE_CODE.values()}}
    if any(captured.get(path) != digest for path, digest in owned.items()):
        raise ValueError('The evaluator source changed after this candidate; rerun qualification.')
    outcome = TrainingValidationService().recover(prepared)
    if outcome.status != 'candidate_complete' or outcome.report is None:
        raise ValueError('The candidate process has no complete verified report.')
    request, report = prepared.request, outcome.report
    native = request['native']
    if len(report['values']) < 2:
        raise ValueError('Native qualification needs multiple held-out images.')
    evidence = {'schema_version': 1, 'kind': 'sdxl_heldout_validation_native_evidence',
        'profile': PROFILE, 'worker_sha256': hashlib.sha256(WORKER.read_bytes()).hexdigest(),
        'evaluator_sha256': hashlib.sha256((ROOT / 'core/training_validation.py').read_bytes()).hexdigest(),
        'owned_code_sha256': {name: owned[str(path)] for name, path in OWNED_NATIVE_CODE.items()},
        'source_revision': native['source_revision'], 'runtime_profile': native['runtime_profile'],
        'source_inventory_sha256': native['source_inventory_sha256'],
        'environment_inventory_sha256': native['environment_inventory_sha256'],
        'python_base_inventory_sha256': native['python_base_inventory_sha256'],
        'package_fingerprint': request['package_fingerprint'],
        'base_sha256': request['base_sha256'], 'output_sha256': request['model_sha256'],
        'request_sha256': prepared.request_sha256,
        'process_fingerprint': prepared.plan.fingerprint,
        'process_journal_tip': outcome.process.journal_tip,
        'input_verification_sha256': verified_receipt_hashes(prepared.plan),
        'report_sha256': hashlib.sha256(_read(prepared.plan.destination / 'work' / RESULT_NAME)).hexdigest(),
        'candidate_status': 'candidate_complete', 'qualification': 'candidate_only',
        'tree_stopped': True, 'sample_count': len(report['values']),
        'timesteps': report['timesteps'], 'mean_mse': report['mean_mse'],
        'elapsed_seconds': report['elapsed_seconds'],
        'peak_cuda_memory_bytes': report['peak_cuda_memory_bytes'],
        'negative_cases': {key: False for key in ('empty_split', 'changed_model',
            'changed_package', 'changed_tokenizer', 'nonfinite_measurement',
            'corrupt_report', 'cancelled_tree_stopped')}}
    print(_bytes(evidence).decode('utf-8'))
    print('Evidence draft is non-admitting. Complete and review every negative case before any profile is pinned.',
          file=sys.stderr)
    return 0


def _parser():
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_subparsers(dest='command', required=True)
    command.add_parser('status', help='Show static source hashes; no GPU work')
    run = command.add_parser('run', help='Run one candidate in a new owned process workspace')
    run.add_argument('--review', required=True, type=Path)
    run.add_argument('--review-sha', required=True)
    source = run.add_mutually_exclusive_group(required=True)
    source.add_argument('--result-anchor-sha')
    source.add_argument('--checkpoint-anchor-sha')
    run.add_argument('--checkpoint-sequence', type=int)
    run.add_argument('--export', type=Path)
    run.add_argument('--root', type=Path, required=True)
    run.add_argument('--name', required=True)
    evidence = command.add_parser('evidence', help='Print a checked non-admitting candidate evidence draft')
    evidence.add_argument('--review', required=True, type=Path)
    evidence.add_argument('--review-sha', required=True)
    return parser


def main(argv=None):
    options = _parser().parse_args(argv)
    if options.command == 'status':
        profile = qualified_profile()
        print(_bytes({'profile': PROFILE, 'worker_sha256': hashlib.sha256(WORKER.read_bytes()).hexdigest(),
            'evaluator_sha256': hashlib.sha256((ROOT / 'core/training_validation.py').read_bytes()).hexdigest(),
            'product_readiness': profile is not None}).decode('utf-8'))
        return 0
    try:
        return evidence_draft(options) if options.command == 'evidence' else run_candidate(options)
    except (OSError, ValueError, RuntimeError, InterruptedError) as exc:
        print(f'Candidate unavailable: {str(exc)[:500]}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
