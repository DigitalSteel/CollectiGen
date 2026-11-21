from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core.image_record import ImageRecord
from core.image_workflow_state import (
    ImageWorkflowState, ImageWorkflowStateService, image_preparation_stage,
)
from core.dataset_search_projection import DatasetSearchProjectionStore, DatasetSearchSpec
from qt_app.ingest_page import IngestPage
from qt_app.dataset_page import DatasetPage


def _record(tmp_path, kind="empty"):
    path = tmp_path / f"{kind}.png"
    path.write_bytes(b"synthetic image")
    record = ImageRecord(path)
    if kind == "tags":
        record.annotation.sdxl_tags = ["blue sky"]
    elif kind == "descriptions":
        record.annotation.plain_language = ["A blue sky stretches above a quiet forest."]
    elif kind.startswith("pending_"):
        record.annotation.source["candidate_findings"] = [{
            "kind": "tag" if kind == "pending_tags" else "description",
            "value": "blue sky" if kind == "pending_tags" else "A blue sky stretches above a quiet forest.",
            "sources": ["TXT caption"],
        }]
    record.modified = True
    record.save_sidecar(force=True)
    return record


@pytest.mark.parametrize("kind,stage", [
    ("empty", "unprepared"), ("tags", "partial"), ("descriptions", "partial"),
    ("pending_tags", "partial"), ("pending_descriptions", "partial"),
])
def test_assessed_content_drives_fresh_and_restored_ingest_stage(tmp_path, kind, stage):
    record = _record(tmp_path, kind)
    before = record.sidecar_path.read_bytes()
    workflow = ImageWorkflowStateService().assess_record(record, include_output_health=False)
    # A missing-content gap is not a damaged image or preparation progress.
    if kind == "empty":
        assert (workflow.key, workflow.color, workflow.label) == (
            "incomplete", "orange", "Tags and Description needed",
        )
        assert workflow.has_saved_tags is False
        assert workflow.has_pending_tags is False
        assert workflow.has_saved_descriptions is False
        assert workflow.has_pending_descriptions is False
    for state in (workflow, ImageWorkflowState.from_cache_dict(workflow.to_cache_dict())):
        assert image_preparation_stage(state, has_record=True) == stage
        assert IngestPage._state_cache_value((None, None), state, has_record=True)[3] == stage
    assert record.sidecar_path.read_bytes() == before


def test_attention_unknown_and_complete_states_keep_their_routes(tmp_path):
    empty = ImageWorkflowStateService().assess_record(_record(tmp_path), include_output_health=False)
    for code in ("unreadable_record", "canonical_tag_conflict", "typed_boundary_review", "future_diagnostic"):
        assert image_preparation_stage(replace(empty, issue_codes=(code,)), has_record=True) == "partial"
    for field in ("has_saved_tags", "has_saved_descriptions", "has_pending_tags", "has_pending_descriptions"):
        assert image_preparation_stage(replace(empty, **{field: None}), has_record=True) == "partial"
    assert image_preparation_stage(None, has_record=True) == "partial"
    assert image_preparation_stage(None, has_record=False) == "unprepared"
    ready = replace(empty, key="reviewed", ready=True, has_saved_tags=True, has_saved_descriptions=True)
    assert image_preparation_stage(ready, has_record=True) == "complete"


def test_dataset_filters_counts_and_pending_assessment_agree(tmp_path):
    records = [_record(tmp_path, kind) for kind in ("empty", "tags", "pending_descriptions")]
    states = {r.image_path: (None, ImageWorkflowStateService().assess_record(r, include_output_health=False)) for r in records}
    paths = [r.image_path for r in records]
    missing = tmp_path / "no-record.png"
    unknown = tmp_path / "not-assessed.png"
    ready = tmp_path / "ready.png"
    paths += [missing, unknown, ready]
    states[ready] = (None, replace(states[paths[1]][1], key="reviewed", ready=True))
    rows = {p: SimpleNamespace(sidecar_exists=p != missing, tags=[], plain_language=[]) for p in paths}
    dataset = SimpleNamespace(images=paths, index=SimpleNamespace(
        _records_revision=0, records_by_path=lambda: rows,
    ))
    store = DatasetSearchProjectionStore()
    expected = {"unprepared": (paths[0], missing), "partial": (paths[1], paths[2]), "complete": (ready,)}
    for stage, expected_paths in expected.items():
        result = store.project(dataset, DatasetSearchSpec(stage_mode=stage), readiness_cache=states)
        assert result.paths == expected_paths
        assert result.stage_counts == {"unprepared": 2, "partial": 2, "complete": 1}
        assert result.unknown_count == 1
        assert result.stale_paths == (unknown,)

    labels = {}
    tabs = SimpleNamespace(count=lambda: 3, tabData=lambda i: tuple(expected)[i],
                           setTabText=lambda i, text: labels.__setitem__(i, text))
    page = SimpleNamespace(stage_tabs=tabs, dataset=dataset, _filter_records=rows, _readiness_cache=states)
    DatasetPage._update_stage_tab_counts(page)
    assert labels == {0: "Unprepared (2)", 1: "Partially Prepared (2 + checking)", 2: "Complete (1 + checking)"}


def test_entering_unprepared_assesses_unknown_saved_records(tmp_path):
    path = tmp_path / "saved-but-empty.png"
    page = SimpleNamespace(page=3, images=[path], _state_cache={}, _known_record_paths={path},
                           _sync_state_filter_options=Mock(), _start_state_scan=Mock(), render_page=Mock())
    IngestPage._stage_changed(page)
    page._start_state_scan.assert_called_once_with([path])
    page.render_page.assert_called_once()
    assert page.page == 0
