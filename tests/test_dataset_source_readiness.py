from copy import deepcopy
from pathlib import Path
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QApplication

from core import AppSettings, AppState, DatasetManager, ImageRecord, TagDatabase
from core.dataset_index import DatasetIndex
from core.evidence_freshness import current_candidate_findings
from core.image_workflow_state import ImageWorkflowStateService
from core.source_inspection import EvidenceSource, ImageEvidenceInspector, ImageEvidenceReport
from qt_app.dataset_page import DatasetPage


def _complete_record(path, source="Image metadata"):
    path.write_bytes(b"synthetic image")
    record = ImageRecord(path)
    record.annotation.sdxl_tags = ["general", *[f"test tag {i}" for i in range(15)]]
    record.annotation.custom_groups = {f"group {i}": [f"test tag {i}"] for i in range(5)}
    record.annotation.plain_language = [
        "A person stands beside a bright window.", "Soft blue lighting fills the room.",
        "The tall window overlooks a grassy field.", "A black coat hangs from a wooden hook.",
    ]
    record.annotation.source["candidate_findings"] = [
        {"kind": "tag", "value": "old source tag", "sources": [source]},
    ]
    record.modified = True
    record.save_sidecar(force=True)
    return record


@pytest.mark.parametrize("source", ["Image metadata", "TXT caption"])
@pytest.mark.parametrize("outcome", ["gone", "new", "unreadable", "failure"])
def test_scan_and_click_agree_without_rewriting_evidence(tmp_path, monkeypatch, source, outcome):
    record = _complete_record(tmp_path / "synthetic.png", source)
    before = record.sidecar_path.read_bytes()
    raw = deepcopy(record.annotation.to_dict())
    observation = EvidenceSource(source, available=True,
        tags=["new source tag"] if outcome == "new" else [],
        error="unreadable" if outcome == "unreadable" else "")
    report = ImageEvidenceReport(record.image_path, [observation])
    inspect = Mock(return_value=report, side_effect=OSError("unavailable") if outcome == "failure" else None)
    close = Mock()
    factory = Mock(return_value=SimpleNamespace(inspect=inspect, metadata=SimpleNamespace(close=close)))
    monkeypatch.setattr("core.source_inspection.ImageEvidenceInspector", factory)
    legacy = ImageWorkflowStateService()
    service = ImageWorkflowStateService(inspect_sources=True)
    assert not legacy.assess(record.image_path).ready
    assert legacy.context_fingerprint() != service.context_fingerprint()
    try:
        scan = service.assess(record.image_path)
        candidates = current_candidate_findings(record.annotation.source["candidate_findings"], report, record=record) if outcome != "failure" else None
        click = service.assess_record(record, derived_result={"candidate_findings": candidates})
        assert scan == click
        assert scan.ready is (outcome == "gone")
        assert scan.has_pending_tags is (outcome != "gone")
        service.assess(record.image_path)
        factory.assert_called_once()  # one reader reused for the scan
    finally:
        service.close()
    close.assert_called_once()
    assert record.sidecar_path.read_bytes() == before
    assert record.annotation.to_dict() == raw


@pytest.mark.parametrize("outer_refresh", [False, True])
def test_point_refresh_coalesces_batch_without_source_reads(tmp_path, monkeypatch, outer_refresh):
    callbacks = []
    monkeypatch.setattr("qt_app.dataset_page.QTimer.singleShot", lambda delay, callback: callbacks.append(callback))
    paths = [tmp_path / f"synthetic-{i}.png" for i in range(100)]
    page = SimpleNamespace(_readiness_cache={p: object() for p in paths}, workflow_states=Mock(),
                           apply_filters=Mock())
    for path in paths:
        assert DatasetPage._refresh_cached_workflow_state(page, path) is None
    assert page._readiness_cache == {}
    page.workflow_states.assess.assert_not_called()
    page.apply_filters.assert_not_called()
    assert len(callbacks) == 1
    if outer_refresh:
        page._dataset_search_task = object()
    callbacks[0]()
    assert page.apply_filters.call_count == (0 if outer_refresh else 1)
    assert page._workflow_refresh_queued is False


def _wait(app, predicate):
    deadline = monotonic() + 10
    while not predicate() and monotonic() < deadline:
        app.processEvents()
        sleep(.01)
    assert predicate()


def test_completed_scan_is_ready_before_click_and_reused_after_restart(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    library = tmp_path / "library"
    library.mkdir()
    record = _complete_record(library / "synthetic.png")
    before = record.sidecar_path.read_bytes()
    metadata = Mock(return_value=EvidenceSource("Image metadata", available=True))
    monkeypatch.setattr(ImageEvidenceInspector, "_read_metadata", metadata)
    monkeypatch.setattr(DatasetPage, "_start_conflict_preparation", lambda self: None)
    for session in range(2):
        state = AppState(settings=AppSettings(), knowledge=TagDatabase(tmp_path / "tags.json"))
        dataset = DatasetManager(knowledge=state.knowledge)
        dataset.root = library
        dataset.images = [record.image_path]
        dataset.index = DatasetIndex(library, tmp_path / "index")
        if session == 0:
            dataset.index.put(record.image_path, record.annotation.all_structured_tags())
            legacy = ImageWorkflowStateService(state.knowledge)
            dataset.index.record_workflow_states(
                {record.image_path: legacy.assess(record.image_path).to_cache_dict()},
                context_fingerprint=legacy.context_fingerprint(),
            )
        page = DatasetPage(state, defer_expensive_initialization=True)
        try:
            calls = metadata.call_count
            page.set_dataset(dataset)
            _wait(app, lambda: page._dataset_search_results_ready())
            assert page._readiness_cache[record.image_path][1].ready
            assert tuple(page.filtered) == (record.image_path,)
            assert metadata.call_count - calls == (1 if session == 0 else 0)
            assessed = page._readiness_cache[record.image_path][1]
            if session == 0:
                page.inspect_image(str(record.image_path))
                _wait(app, lambda: page._record_inspection_task is None)
                assert page._readiness_cache[record.image_path][1] == assessed
        finally:
            page.request_background_shutdown()
            state.jobs.shutdown(wait=True)
            page.pool.waitForDone(5000)
            page.close()
            app.processEvents()
    assert record.sidecar_path.read_bytes() == before
