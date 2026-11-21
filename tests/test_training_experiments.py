"""Synthetic retained-run iteration, including exact package and index evidence."""
from __future__ import annotations

from dataclasses import replace
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import training_execution as execution
from core.training_dataset_preparation import binding as package_binding, digest
from core.training_experiments import TrainingExperiments
from core.training_package import MANIFEST_NAME, TrainingPackageService
from core.training_plan_drafts import TrainingPlanDraftStore
from core.training_process import (ProcessInput, TrainingProcessPlan,
    TrainingProcessService, TrainingRunJournal, _bytes, _directory)
from core.training_run_index import TrainingRunAnnotation, TrainingRunIndex, TrainingRunIndexError, TrainingRunRecord
from test_training_package import _ready_plan


def _case(tmp_path):
    candidate, _images = _ready_plan(tmp_path)
    packages = TrainingPackageService()
    destination = tmp_path / "packages" / "frozen"
    destination.parent.mkdir()
    planned = packages.preview(candidate, destination)
    assert planned.ready, planned.issues
    published = packages.apply(planned, planned.decision.execution())
    assert published.status == "created", published.issues
    verified = packages.verify(destination)
    assert verified.valid, verified.issues
    selection = {"root": str(destination), "package_fingerprint": verified.package_fingerprint,
        "manifest_sha256": hashlib.sha256((destination / MANIFEST_NAME).read_bytes()).hexdigest(),
        "recipe": {"rank": 16, "alpha": 16, "output_precision": "fp16",
            "gradient_checkpointing": False, "schema_version": 1}}
    binding = package_binding(selection)
    contract = {"resources": {"registry_revision": "a" * 64}, "package": binding,
        "result_binding": {"package_path": str(destination),
            "package_fingerprint": verified.package_fingerprint,
            "manifest_sha256": selection["manifest_sha256"]}}
    executable = tmp_path / "generated-python.exe"
    executable.write_bytes(b"synthetic nonexecutable")
    plan = TrainingProcessPlan("b" * 32, str(tmp_path), _directory(tmp_path), "run",
        (str(executable), "-I"), (ProcessInput.capture(executable),),
        hashlib.sha256(_bytes(contract)).hexdigest())
    review_path, review_sha = execution.retain_review(plan, contract)
    index = TrainingRunIndex(tmp_path / "state" / "training-runs.json")
    record = TrainingRunRecord(plan.run_id, "execution", str(review_path), review_sha,
        plan.fingerprint, str(plan.destination), str(tmp_path / "registry.json"), "a" * 64)
    index.register(record, index.snapshot()[1])
    return TrainingExperiments(index, tmp_path / "state" / "drafts.json"), index, destination


def test_annotation_is_cas_durable_and_preserves_forward_fields(tmp_path):
    service, index, _ = _case(tmp_path)
    first, initial_revision = index.snapshot()
    prior = first[0]
    index.update_annotation(prior.run_id, TrainingRunAnnotation.from_dict({
        "name": "earlier", "notes": "", "favorite": False,
        "future_review_flag": {"version": 2}}), initial_revision)
    page = service.page(limit=1)
    assert page.total == 1 and page.next_offset is None
    run_id = page.records[0].run_id
    revision = service.annotate(run_id, page.revision, name="  trial A  ",
        notes="  consistent caption  ", favorite=True)
    with pytest.raises(TrainingRunIndexError, match="changed after review"):
        service.annotate(run_id, page.revision, name="stale", notes="", favorite=False)
    fresh = TrainingRunIndex(index.path).page()
    assert fresh.revision == revision
    assert (fresh.records[0].annotation.name, fresh.records[0].annotation.notes,
        fresh.records[0].annotation.favorite) == ("trial A", "consistent caption", True)
    assert fresh.records[0].annotation.payload()["future_review_flag"] == {"version": 2}
    assert fresh.records[0].review_sha256 == page.records[0].review_sha256
    with pytest.raises(TrainingRunIndexError, match="annotation"):
        index.update_annotation(run_id, TrainingRunAnnotation("x" * 101), revision)


def test_clone_exact_package_creates_new_draft_without_launch_or_source_mutation(tmp_path):
    service, index, package = _case(tmp_path)
    before = {path: path.read_bytes() for path in package.rglob("*") if path.is_file()}
    page = service.page()
    reviewed = service.review(page.records[0].run_id, page.revision)
    assert reviewed.package_fingerprint
    draft = service.clone(page.records[0].run_id, page.revision, "Second trial")
    reopened = TrainingPlanDraftStore(service.draft_store_path).all_drafts()
    assert len(reopened) == 1 and reopened[0].draft_id == draft.draft_id
    assert reopened[0].plan_manifest == reviewed.candidate_manifest
    assert {path: path.read_bytes() for path in package.rglob("*") if path.is_file()} == before
    assert index.snapshot()[1] == page.revision


def test_changed_or_missing_package_cannot_clone(tmp_path):
    service, index, package = _case(tmp_path)
    page = service.page()
    (package / MANIFEST_NAME).write_bytes(b"changed")
    with pytest.raises(TrainingRunIndexError, match="package"):
        service.clone(page.records[0].run_id, page.revision, "Unsafe")
    assert not service.draft_store_path.exists()


def test_cancel_and_stale_revision_do_not_create_draft(tmp_path):
    service, index, _ = _case(tmp_path)
    page = service.page()
    with pytest.raises(InterruptedError):
        service.clone(page.records[0].run_id, page.revision, "Cancelled",
            should_cancel=lambda: True)
    changed = index.update_annotation(page.records[0].run_id,
        TrainingRunAnnotation(name="updated"), page.revision)
    assert changed != page.revision
    with pytest.raises(TrainingRunIndexError, match="changed"):
        service.clone(page.records[0].run_id, page.revision, "Stale")
    assert not service.draft_store_path.exists()


def test_search_and_filters_span_entire_bounded_index_not_only_first_page(tmp_path):
    records = tuple(TrainingRunRecord(f"{number:032x}", "execution",
        str(tmp_path / f"review-{number}.json"), "a" * 64, "b" * 64,
        str(tmp_path / f"run-{number}"), str(tmp_path / "registry.json"), "c" * 64,
        phase="completed" if number % 2 else "failed", sequence=number + 1,
        annotation=TrainingRunAnnotation("Target" if number >= 110 else "Other",
            "tracked note" if number == 180 else "", number % 2 == 1))
        for number in range(205))
    index = SimpleNamespace(snapshot=lambda: (records, "d" * 64))
    service = TrainingExperiments(index, tmp_path / "drafts.json")
    first = service.page(query="target", limit=40)
    second = service.page(query="target", offset=40, limit=40)
    third = service.page(query="target", offset=80, limit=40)
    assert (first.total, first.next_offset, second.next_offset, third.next_offset) == (
        95, 40, 80, None)
    assert len(first.records) == 40 and len(second.records) == 40 and len(third.records) == 15
    filtered = service.page(query="tracked note", favorite_only=False, status="failed")
    assert [record.sequence for record in filtered.records] == [181]
    favorites = service.page(query="target", favorite_only=True, status="completed")
    assert favorites.total == 47 and all(record.annotation.favorite for record in favorites.records)
    with pytest.raises(InterruptedError):
        service.page(query="target", should_cancel=lambda: True)
    with pytest.raises(TrainingRunIndexError, match="filters"):
        service.page(query="x" * 201)


def _record_process(index, review, phase, terminal):
    plan = review.indexed.plan
    plan.destination.mkdir()
    (plan.destination / 'events').mkdir()
    journal = TrainingRunJournal(plan.destination)
    receipt = TrainingProcessService._receipt(plan)
    tip = journal.append('reserved', {'plan': receipt,
        'fingerprint': hashlib.sha256(_bytes(receipt)).hexdigest()}, '')
    if terminal == 'exited_unverified':
        tip = journal.append('starting', {}, tip)
        tip = journal.append('running', {}, tip)
    tip = journal.append(terminal, {'exit_code': 0 if terminal == 'exited_unverified' else 1}, tip)
    index.update_phase(plan.run_id, phase, index.snapshot()[1], latest_journal_tip=tip)


def test_compare_distinguishes_exact_stopped_outcomes_without_claiming_quality(tmp_path):
    service, index, _ = _case(tmp_path)
    first = service.review(index.page().records[0].run_id, index.page().revision)
    second_plan = replace(first.indexed.plan, run_id='c' * 32, name='run-two')
    second_path, second_sha = execution.retain_review(second_plan, first.indexed.value)
    index.register(TrainingRunRecord(second_plan.run_id, 'execution', str(second_path),
        second_sha, second_plan.fingerprint, str(second_plan.destination),
        first.record.registry_path, first.record.registry_revision), index.snapshot()[1])
    second = service.review(second_plan.run_id, index.page().revision)
    _record_process(index, first, 'failed', 'failed')
    _record_process(index, second, 'completed', 'exited_unverified')
    page = index.page()
    compared = service.compare((first.record.run_id, second.record.run_id), page.revision)
    assert 'Recorded outcome' in compared.differences
    assert compared.first_outcome.indexed_phase == 'failed'
    assert compared.first_outcome.process_state == 'failed'
    assert compared.first_outcome.exit_code == 1
    assert compared.second_outcome.indexed_phase == 'completed'
    assert compared.second_outcome.process_state == 'exited_unverified'
    assert compared.second_outcome.exit_code == 0
    assert compared.second_outcome.observed_loss is None
    assert 'model bytes and image quality are not checked' in compared.second_outcome.evidence
    index.update_phase(first.record.run_id, 'failed', index.snapshot()[1],
        latest_journal_tip='f' * 64)
    changed = service.compare((first.record.run_id, second.record.run_id), index.page().revision)
    assert changed.first_outcome.process_state == 'unavailable'
    assert changed.first_outcome.observed_loss is None
