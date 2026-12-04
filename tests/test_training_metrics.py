from __future__ import annotations

import hashlib
import json

import pytest

from core import training_metrics as metrics


PROCESS = "a" * 64
CONTRACT = "b" * 64


def progress(revision: int, step: int, *, state="running", loss=.25, epoch=1):
    checkpoint = state in {"checkpoint", "completed"}
    return {"schema_version": 1, "kind": "training_progress", "revision": revision,
            "process_fingerprint": PROCESS, "execution_contract_sha256": CONTRACT,
            "state": state, "optimizer_step": step, "max_train_steps": 20,
            "epoch": epoch, "loss": loss, "checkpoint_sequence": 0 if checkpoint else None,
            "checkpoint_tip": "f" * 64 if checkpoint else None}


def test_observed_samples_persist_exact_source_and_gaps(tmp_path):
    history = metrics.TrainingMetricsHistory(tmp_path, PROCESS, CONTRACT, 20)
    assert history.snapshot().records == ()
    first = history.observe(progress(1, 1), elapsed_seconds=2.0)
    assert first.records[0].source_sha256 == hashlib.sha256(
        metrics._bytes(progress(1, 1))).hexdigest()
    assert history.observe(progress(1, 1), elapsed_seconds=2.0) == first
    second = history.observe(progress(4, 5, loss=.19), elapsed_seconds=8.0)
    assert second.records[-1].missed_steps_before == 3
    assert second.records[-1].missed_revisions_before == 2
    assert second.observed_gaps
    reopened = metrics.TrainingMetricsHistory(tmp_path, PROCESS, CONTRACT, 20)
    assert reopened.snapshot() == second
    assert reopened.observe(progress(5, 20, state="completed", loss=.1, epoch=2),
                            elapsed_seconds=25).final_progress_observed


def test_source_identity_staleness_and_regression_refused(tmp_path):
    history = metrics.TrainingMetricsHistory(tmp_path, PROCESS, CONTRACT, 20)
    history.observe(progress(1, 2), elapsed_seconds=3)
    with pytest.raises(metrics.TrainingMetricsError):
        metrics.TrainingMetricsHistory(tmp_path, "c" * 64, CONTRACT, 20)
    for value in (progress(1, 2, loss=.7), progress(0, 1), progress(2, 1),
                  {**progress(2, 3), "process_fingerprint": "c" * 64},
                  {**progress(2, 3), "max_train_steps": 21}):
        with pytest.raises(metrics.TrainingMetricsError):
            history.observe(value, elapsed_seconds=4)
    with pytest.raises(metrics.TrainingMetricsError):
        history.observe(progress(2, 3), elapsed_seconds=2)
    assert len(history.snapshot().records) == 1


def test_reopen_refuses_tamper_and_live_owner_detects_replacement(tmp_path):
    history = metrics.TrainingMetricsHistory(tmp_path, PROCESS, CONTRACT, 20)
    history.observe(progress(1, 1), elapsed_seconds=2)
    path = tmp_path / metrics.NAME
    document = json.loads(path.read_text(encoding="utf-8"))
    document["records"][0]["loss"] = .9
    path.write_bytes(metrics._bytes(document))
    with pytest.raises(metrics.TrainingMetricsError):
        history.snapshot()
    with pytest.raises(metrics.TrainingMetricsError):
        metrics.TrainingMetricsHistory(tmp_path, PROCESS, CONTRACT, 20)


def test_history_is_bounded_and_invalid_elapsed_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(metrics, "MAX_RECORDS", 2)
    history = metrics.TrainingMetricsHistory(tmp_path, PROCESS, CONTRACT, 20)
    for elapsed in (float("nan"), float("inf"), -1, True):
        with pytest.raises(metrics.TrainingMetricsError):
            history.observe(progress(1, 1), elapsed_seconds=elapsed)
    history.observe(progress(1, 1), elapsed_seconds=1)
    history.observe(progress(2, 2), elapsed_seconds=2)
    with pytest.raises(metrics.TrainingMetricsError):
        history.observe(progress(3, 3), elapsed_seconds=3)
    assert len(history.snapshot().records) == 2


def test_elapsed_cannot_regress_across_unmeasured_sample(tmp_path):
    history = metrics.TrainingMetricsHistory(tmp_path, PROCESS, CONTRACT, 20)
    history.observe(progress(1, 1), elapsed_seconds=10)
    history.observe(progress(2, 2))
    with pytest.raises(metrics.TrainingMetricsError):
        history.observe(progress(3, 3), elapsed_seconds=9)
    assert len(history.snapshot().records) == 2


def test_redirected_history_path_refused(tmp_path):
    other = tmp_path / "other.json"
    other.write_text("{}", encoding="utf-8")
    link = tmp_path / metrics.NAME
    try:
        link.symlink_to(other)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation unavailable")
    with pytest.raises(metrics.TrainingMetricsError):
        metrics.TrainingMetricsHistory(tmp_path, PROCESS, CONTRACT, 20)
