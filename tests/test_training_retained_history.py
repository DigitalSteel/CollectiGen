"""Only exact caller-retained Anima and validation reviews become history pointers."""
from __future__ import annotations

from hashlib import sha256
from dataclasses import asdict, replace
from types import SimpleNamespace

import pytest

from core.training_anima import AnimaPrepared, AnimaTrainingService
from core.training_process import TrainingProcessResult, _bytes
from core.training_run_index import ScopedTrainingHistory, TrainingRunIndex, TrainingRunIndexError, TrainingRunRecord
from core.training_retained_history import check_retained_pointer, upsert_retained_review
from core.training_validation import PreparedValidation, TrainingValidationOutcome
from test_training_run_dialog import prepared as training_prepared


def test_scoped_history_reopens_saved_validation_without_live_inputs(tmp_path, monkeypatch):
    from core import training_validation as validation
    from core.training_process import ProcessInput, TrainingProcessService, TrainingRunJournal

    plan, _ = training_prepared(tmp_path)
    request = {"qualification": "product", "cases": [{"stable_id": "fixture"}]}
    request_path = tmp_path / (plan.name + ".validation-request.json")
    request_path.write_bytes(_bytes(request))
    request_input = ProcessInput.capture(request_path)
    plan = replace(plan, preview_fingerprint=validation._digest(request),
                   inputs=(*plan.inputs, request_input))
    (plan.destination / "events").mkdir(parents=True)
    (plan.destination / "work").mkdir()
    journal = TrainingRunJournal(plan.destination)
    reserved = TrainingProcessService._receipt(plan)
    tip = journal.append("reserved", {"plan": reserved, "fingerprint": validation._digest(reserved)}, "")
    for state, details in (("starting", {}), ("running", {}),
                           ("exited_unverified", {"tree_stopped": True, "exit_code": 0})):
        tip = journal.append(state, details, tip)
    report = {"schema_version": 1, "kind": "sdxl_heldout_validation_result",
              "profile": validation.PROFILE, "request_sha256": request_input.sha256,
              "process_fingerprint": plan.fingerprint, "metric": "epsilon_denoising_mse",
              "qualification": "product", "timesteps": list(validation.TIMESTEPS),
              "values": [{"stable_id": "fixture", "mse_by_timestep": [1.0, 3.0]}],
              "mean_mse": 2.0, "elapsed_seconds": 1.0, "peak_cuda_memory_bytes": 1024}
    (plan.destination / "work" / validation.RESULT_NAME).write_bytes(_bytes(report))
    receipt = tmp_path / "review.json"
    payload = {"schema_version": 1, "kind": "sdxl_heldout_validation_review",
               "plan": asdict(plan), "request_path": str(request_path),
               "request_sha256": request_input.sha256, "candidate": False}
    receipt.write_bytes(_bytes(payload))
    index = TrainingRunIndex(tmp_path / "training-runs.json")
    prepared = validation.restore_prepared(receipt, sha256(_bytes(payload)).hexdigest())
    outcome = TrainingValidationOutcome("complete", "Measured",
        TrainingProcessResult("exited_unverified", plan.destination, "", 0, True, tip), report)
    update = {"prepared": prepared, "outcome": outcome, "registered": False}

    def deny_live_inputs(*args):
        pytest.fail("Saved validation indexing and review must not inspect live inputs")

    monkeypatch.setattr(validation, "_current_inputs", deny_live_inputs)
    before = index.snapshot()
    with pytest.raises(TrainingRunIndexError, match="report identity changed"):
        upsert_retained_review(index, "validation", {
            **update, "outcome": replace(outcome, report={**report, "elapsed_seconds": 2.0}),
        })
    assert index.snapshot() == before
    record = upsert_retained_review(index, "validation", update)
    records, revision = index.snapshot()
    assert records[0].validation_report_sha256 == sha256(_bytes(report)).hexdigest()
    history = ScopedTrainingHistory(tmp_path)
    assert history.review_validation(records[0], revision) == report
    replaced = {**report, "mean_mse": 4.0,
                "values": [{"stable_id": "fixture", "mse_by_timestep": [3.0, 5.0]}]}
    (plan.destination / "work" / validation.RESULT_NAME).write_bytes(_bytes(replaced))
    with pytest.raises(TrainingRunIndexError, match="changed after indexing"):
        history.review_validation(index.snapshot()[0][0], revision)

    payload["request_path"] = str(tmp_path.parent / "foreign-request.json")
    receipt.write_bytes(_bytes(payload))
    revision = index.forget(record.run_id, revision)
    revision = index.register(replace(record, review_sha256=sha256(_bytes(payload)).hexdigest()), revision)
    monkeypatch.setattr(validation, "restore_prepared", lambda *args: pytest.fail("foreign request reached reader"))
    with pytest.raises(TrainingRunIndexError, match="does not match its run"):
        history.review_validation(index.snapshot()[0][0], revision)


def test_scoped_validation_preparation_reads_no_linked_request(tmp_path):
    plan, _ = training_prepared(tmp_path)
    path = tmp_path / "validation-review.json"
    raw = _bytes({"schema_version": 1, "kind": "sdxl_heldout_validation_review",
                  "plan": asdict(plan), "request_path": str(tmp_path / "missing.json"),
                  "request_sha256": "a" * 64, "candidate": False})
    path.write_bytes(raw)
    index = TrainingRunIndex(tmp_path / "training-runs.json")
    record = TrainingRunRecord(plan.run_id, "validation", str(path), sha256(raw).hexdigest(),
                               plan.fingerprint, str(plan.destination))
    revision = index.register(record, index.snapshot()[1])
    history = ScopedTrainingHistory(tmp_path)
    assert history.review_preparation(index.snapshot()[0][0], revision) == plan.timeout_seconds

    revision = index.forget(record.run_id, revision)
    revision = index.register(replace(record, plan_fingerprint="0" * 64), revision)
    with pytest.raises(TrainingRunIndexError, match="saved run identity"):
        history.review_preparation(index.snapshot()[0][0], revision)


@pytest.mark.parametrize("missing_seed", [False, True])
def test_scoped_anima_settings_read_does_not_open_linked_files(tmp_path, missing_seed):
    from core.training_anima import AnimaSettings

    plan, _ = training_prepared(tmp_path)
    path = tmp_path / "anima-review.json"
    settings = AnimaSettings(max_steps=17, timeout_seconds=plan.timeout_seconds)
    saved_settings = settings.payload()
    if missing_seed:
        del saved_settings["seed"]
    raw = _bytes({"schema_version": 1, "kind": "collectigen_anima_retained_review",
                  "plan": asdict(plan), "settings": saved_settings,
                  "contract_path": str(tmp_path / "missing-contract.json")})
    path.write_bytes(raw)
    index = TrainingRunIndex(tmp_path / "training-runs.json")
    record = TrainingRunRecord(plan.run_id, "anima", str(path), sha256(raw).hexdigest(),
                               plan.fingerprint, str(plan.destination))
    revision = index.register(record, index.snapshot()[1])
    history = ScopedTrainingHistory(tmp_path)
    saved = index.snapshot()[0][0]
    if missing_seed:
        with pytest.raises(TrainingRunIndexError, match="complete set of saved Anima settings"):
            history.review_anima_settings(saved, revision)
    else:
        assert history.review_anima_settings(saved, revision) == settings
    assert path.read_bytes() == raw

    changed = raw.replace(b'"max_steps":17', b'"max_steps":18')
    assert changed != raw
    path.write_bytes(changed)
    with pytest.raises(TrainingRunIndexError):
        history.review_anima_settings(saved, revision)


def test_anima_pointer_rechecks_review_and_journal_then_preserves_newer_phase(tmp_path, monkeypatch):
    plan, _ = training_prepared(tmp_path)
    root = tmp_path / 'retained'
    root.mkdir()
    review = root / 'anima-review.json'
    review.write_bytes(b'synthetic-retained-review')
    value = AnimaPrepared(SimpleNamespace(mode='normal'), plan, root / 'contract.json', root)
    process = [None]
    monkeypatch.setattr(AnimaTrainingService, 'open_review',
        lambda path: (value, process[0], root / 'qualification.json'))
    index = TrainingRunIndex(tmp_path / 'state' / 'training-runs.json')
    initial = {'prepared': value, 'outcome': None, 'registered': False}
    first = upsert_retained_review(index, 'anima', initial)
    assert first.kind == 'anima' and first.phase == 'prepared'
    assert first.review_sha256 == sha256(review.read_bytes()).hexdigest()
    process[0] = TrainingProcessResult('exited_unverified', plan.destination,
        'Synthetic stopped run', 0, True, 'a' * 64)
    stopped = upsert_retained_review(index, 'anima',
        {'prepared': value, 'outcome': process[0], 'registered': False})
    assert stopped.phase == 'verification_required' and stopped.latest_journal_tip == 'a' * 64
    assert upsert_retained_review(index, 'anima', initial).phase == 'verification_required'
    assert upsert_retained_review(index, 'anima',
        {'prepared': value, 'outcome': process[0], 'registered': True}).phase == 'completed'
    rows, revision = index.snapshot()
    assert len(rows) == 1 and rows[0].phase == 'completed'
    assert check_retained_pointer(index, rows[0], revision) == rows[0]
    review.write_bytes(b'changed-retained-review')
    with pytest.raises(TrainingRunIndexError, match='changed'):
        check_retained_pointer(index, rows[0], revision)


def test_validation_pointer_keeps_exact_review_and_uses_no_registry_authority(tmp_path, monkeypatch):
    plan, _ = training_prepared(tmp_path)
    review = tmp_path / 'heldout.validation-review.json'
    review.write_bytes(b'synthetic-validation-review')
    digest = sha256(review.read_bytes()).hexdigest()
    value = PreparedValidation(plan, tmp_path / 'request.json', 'b' * 64,
        {'qualification': 'product'}, False, review, digest)
    monkeypatch.setattr('core.training_validation.restore_prepared', lambda path, expected: value)
    index = TrainingRunIndex(tmp_path / 'state' / 'training-runs.json')
    first = upsert_retained_review(index, 'validation',
        {'prepared': value, 'outcome': None, 'registered': False})
    assert first.phase == 'prepared' and not first.registry_path
    outcome = TrainingValidationOutcome('complete', 'Measured',
        TrainingProcessResult('exited_unverified', plan.destination, '', 0, True, 'c' * 64),
        {'mean_mse': 0.5})
    def read_report(prepared, tip):
        assert prepared is value and tip == 'c' * 64
        return outcome.report

    monkeypatch.setattr('core.training_validation.read_retained_report', read_report)
    before = index.snapshot()
    with pytest.raises(TrainingRunIndexError, match='report identity changed'):
        upsert_retained_review(index, 'validation',
            {'prepared': value, 'outcome': replace(outcome, report={'mean_mse': 1.0}), 'registered': False})
    assert index.snapshot() == before
    completed = upsert_retained_review(index, 'validation',
        {'prepared': value, 'outcome': outcome, 'registered': False})
    assert completed.phase == 'completed' and completed.latest_journal_tip == 'c' * 64
    assert completed.validation_report_sha256 == sha256(_bytes(outcome.report)).hexdigest()
    with pytest.raises(TrainingRunIndexError, match='report identity changed'):
        upsert_retained_review(index, 'validation',
            {'prepared': value, 'outcome': replace(outcome, report={'mean_mse': 1.0}), 'registered': False})
    rows, revision = index.snapshot()
    with pytest.raises(TrainingRunIndexError, match='changed'):
        check_retained_pointer(index, rows[0], 'd' * 64)
    assert check_retained_pointer(index, rows[0], revision) == rows[0]
    with pytest.raises(TrainingRunIndexError, match='registration'):
        upsert_retained_review(index, 'validation',
            {'prepared': value, 'outcome': outcome, 'registered': True})

    def restore_while_index_changes(path, expected):
        index.forget(rows[0].run_id, revision)
        return value

    monkeypatch.setattr('core.training_validation.restore_prepared', restore_while_index_changes)
    with pytest.raises(TrainingRunIndexError, match='changed while opening'):
        check_retained_pointer(index, rows[0], revision)
    assert review.read_bytes() == b'synthetic-validation-review'


def test_pointer_update_refuses_foreign_review_or_unrestored_bytes(tmp_path, monkeypatch):
    plan, _ = training_prepared(tmp_path)
    root = tmp_path / 'retained'; root.mkdir()
    review = root / 'anima-review.json'; review.write_bytes(b'one')
    value = AnimaPrepared(SimpleNamespace(mode='normal'), plan, root / 'contract.json', root)
    monkeypatch.setattr(AnimaTrainingService, 'open_review',
        lambda _path: (value, None, root / 'qualification.json'))
    index = TrainingRunIndex(tmp_path / 'state' / 'training-runs.json')
    upsert_retained_review(index, 'anima',
        {'prepared': value, 'outcome': None, 'registered': False})
    review.write_bytes(b'two')
    with pytest.raises(TrainingRunIndexError, match='another retained review'):
        upsert_retained_review(index, 'anima',
            {'prepared': value, 'outcome': None, 'registered': False})
    monkeypatch.setattr(AnimaTrainingService, 'open_review',
        lambda _path: (_ for _ in ()).throw(ValueError('Synthetic changed review')))
    with pytest.raises(ValueError, match='Synthetic changed review'):
        upsert_retained_review(index, 'anima',
            {'prepared': value, 'outcome': None, 'registered': False})


def test_saved_pointer_cannot_borrow_another_plan_identity(tmp_path, monkeypatch):
    plan, _ = training_prepared(tmp_path)
    root = tmp_path / 'retained'; root.mkdir()
    review = root / 'anima-review.json'; review.write_bytes(b'exact-review')
    prepared = AnimaPrepared(SimpleNamespace(mode='normal'), plan, root / 'contract.json', root)
    monkeypatch.setattr(AnimaTrainingService, 'open_review',
        lambda _path: (prepared, None, root / 'qualification.json'))
    index = TrainingRunIndex(tmp_path / 'state' / 'training-runs.json')
    first = upsert_retained_review(index, 'anima',
        {'prepared': prepared, 'outcome': None, 'registered': False})
    for field, value in [('run_id', 'd' * 32), ('plan_fingerprint', 'e' * 64),
                         ('destination', str(tmp_path / 'different-run'))]:
        foreign = TrainingRunIndex(tmp_path / field / 'index.json')
        foreign.register(replace(first, **{field: value}), foreign.snapshot()[1])
        rows, revision = foreign.snapshot()
        with pytest.raises(TrainingRunIndexError, match='does not match'):
            check_retained_pointer(foreign, rows[0], revision)
