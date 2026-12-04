"""Compose component/profile/runtime checks without broadening their authority."""
from __future__ import annotations

from pathlib import Path
import os
from uuid import uuid4

from .training_local_components import ContainedLocalComponentService, _path, SHA
from .training_preflight import PreflightReply
from .training_process import TrainingProcessError, _bytes, _sha, _write_new
from . import training_selected_tokenizers as selected

WORKER = Path(__file__).resolve().parents[1] / 'tools/training_tokenizer_profile_worker.py'
PROFILE_REASONS = {'profile_checked', 'unsupported_tokenizer_configuration',
                   'unsupported_tokenizer_special_ids', 'selected_tokenizer_changed',
                   'selected_tokenizer_unavailable_or_invalid'}


def profile_report(selection, reason):
    if reason not in PROFILE_REASONS:
        raise ValueError('invalid_tokenizer_profile_reason')
    return {'schema_version': 1, 'kind': 'sdxl_tokenizer_profile_check',
            'status': 'profile_checked' if reason == 'profile_checked' else 'held',
            'profile': selected.PROFILE, 'reason': reason, 'binding': selected.binding(selection),
            'tokenizer_behavior_verified': False, 'model_compatibility_verified': False,
            'offline_execution_verified': False, 'execution_ready': False}


class ProfileReply(PreflightReply):
    def decode(self, value, plan):
        if type(value) is not dict or _bytes(value) != _bytes(profile_report(self.request['selection'], value.get('reason'))):
            raise ValueError('invalid_tokenizer_profile_report')
        return (value,)


class ContainedTokenizerBindingService(ContainedLocalComponentService):
    def profile(self, selection, root, jobs, *, should_cancel=None, progress=None, timeout_seconds=300):
        selected.validate_selection(selection)
        root = _path(str(Path(os.path.abspath(root))))
        if any(root.is_relative_to(Path(row['path'])) for row in selection['slots']):
            raise TrainingProcessError('Keep tokenizer work outside selected input directories.')
        request = {'schema_version': 1, 'nonce': uuid4().hex, 'operation': 'tokenizer_profile',
                   'selection': selection}
        report, receipt = self._run(request, root, jobs, worker=WORKER,
            extra_code=(Path(__file__),), reply_type=ProfileReply, should_cancel=should_cancel,
            progress=progress, timeout_seconds=timeout_seconds)
        return {**report, 'preflight_receipt_sha256': _sha(_bytes(receipt))}

    def qualify_selection(self, components, expected_binding, source, environment, python_base, root, jobs,
                          *, profile='kohya-uv-45088f04', should_cancel=None, progress=None):
        """Caller must authorize selected component reads and tokenizer execution.

        No user caption/model loading occurs. Before/after components, early
        profile failure and the selected runtime share one recovery owner.
        """
        components.validate()
        if type(expected_binding) is not str or not SHA.fullmatch(expected_binding):
            raise ValueError('Bind an exact reviewed component report before tokenization.')
        root = _path(str(Path(os.path.abspath(root))))
        if any(root.is_relative_to(path) for path in components.roots()):
            raise TrainingProcessError('Keep tokenizer work outside selected component locations.')
        before = self.check(components, root, jobs, expected_binding=expected_binding,
                            should_cancel=should_cancel, progress=progress)
        report = {'schema_version': 1, 'kind': 'sdxl_component_tokenizer_qualification',
            'status': 'held', 'reason': 'component_check_held', 'component_binding_sha256': expected_binding,
            'component_checks': [before], 'profile_check': None, 'runtime_check': None,
            'selected_tokenizer_behavior_verified': False, 'component_binding_verified': False,
            'model_compatibility_verified': False, 'offline_execution_verified': False,
            'runtime_code_verified': False, 'execution_ready': False}
        if before['status'] != 'inputs_checked':
            return report, None
        selection = {'binding_sha256': expected_binding,
            'slots': [{'role': role, 'path': getattr(components, 'tokenizer_' + str(role)),
                       'identity': before['components']['tokenizer_' + str(role)]['identity']} for role in (1, 2)]}
        report['profile_check'] = self.profile(selection, root, jobs, should_cancel=should_cancel, progress=progress)
        if report['profile_check']['status'] != 'profile_checked':
            report['reason'] = report['profile_check']['reason']
            return report, None
        memory = selected.SelectionMemory(selection)
        try:
            runtime_report, destination = self.qualify(source, environment, root, jobs, profile=profile,
                probe_parser=True, python_base=python_base, should_cancel=should_cancel, progress=progress,
                selected_tokenizers={'memory': memory.descriptor, 'binding': selected.binding(selection)})
        finally:
            memory.close()
        report['runtime_check'] = runtime_report
        # The runtime artifact measures its own tokenizer inputs only. Complete
        # component authority comes from this final, independent full recheck.
        after = self.check(components, root, jobs, expected_binding=expected_binding,
                           should_cancel=should_cancel, progress=progress)
        report['component_checks'].append(after)
        if after['status'] != 'inputs_checked':
            report['reason'] = 'component_changed_after_probe'
        elif runtime_report.get('selected_tokenizer_behavior_verified') is not True or runtime_report.get('status') != 'parser_checked':
            report['reason'] = 'tokenizer_runtime_held'
        else:
            selected.validate_report(runtime_report['selected_tokenizer_checks'], selected.binding(selection))
            report.update(status='tokenizer_inputs_checked', reason='selected_components_and_synthetic_captions_only',
                          component_binding_verified=True, selected_tokenizer_behavior_verified=True)
        if destination is not None:
            _write_new(destination / 'component-tokenizer-qualification.json', _bytes(report))
        return report, destination
