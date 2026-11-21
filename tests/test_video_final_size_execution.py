"""Native video verification, faithful final resize, recovery and exact handoff."""
from dataclasses import replace
from pathlib import Path
from copy import deepcopy
import pytest

from core.video_generation_execution import VideoExecutionService, _digest
from core.video_decoder import verify_video_output
from core.video_output_goal import validate_video_output_goal
from test_video_workflow_integration import _mp4, _prepared, _Jobs, _NativeTransport, _Adapter


def test_verified_native_and_final_video_keep_timeline_and_recover_without_resubmit(tmp_path):
    raw = _mp4(tmp_path / "synthetic.mp4")
    prepared, request, *_ = _prepared(tmp_path, image=False)
    request = replace(request, expected_output_bytes=1024 * 1024, storage_budget_bytes=4 * 1024 * 1024,
        extra_fields={"output_goal": {"final_width": 128, "final_height": 96, "detail_preference": "faithful"}})
    graph = prepared["graph_plan"]
    graph["manifest"]["request"] = request.to_dict()
    graph["fingerprint"] = _digest({key: graph[key] for key in ("graph", "manifest", "translation_report")})
    jobs = _Jobs()
    transport = _NativeTransport(raw)
    adapter = _Adapter(transport)
    service = VideoExecutionService(tmp_path / "jobs", jobs,
        verify_output=lambda path, expected: verify_video_output(path, expected, allowed_root=path.parent),
        poll_interval=0, timeout=1)
    service.submit(adapter, prepared, confirmed=True)
    assert jobs.error is None, jobs.error
    receipt = jobs.result
    output = service.verified_video_outputs(receipt)[0]
    native = output["generation"]["native_output"]
    assert Path(native["path"]).read_bytes() == raw
    assert output["source_asset"]["probe_provenance"]["width"] == 128
    assert output["source_asset"]["probe_provenance"]["height"] == 96
    assert output["source_asset"]["timing"]["frame_count"] == 4
    assert native["timeline"]
    assert service.recover(receipt["job_id"], adapter) == receipt
    assert len(transport.submissions) == 1
    for field in ("recipe", "timeline"):
        changed = deepcopy(receipt)
        changed["outputs"][0]["generation"]["native_output"][field]["invented_lineage"] = "foreign"
        service._save(changed, expected=receipt)
        with pytest.raises(ValueError):
            service.verified_video_outputs(changed)
        service._save(receipt, expected=changed)
    Path(native["path"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="native clip changed"):
        service.verified_video_outputs(receipt)


@pytest.mark.parametrize("goal", [
    {"final_width": 8192, "final_height": 8192, "detail_preference": "faithful"},
    {"final_width": 128, "final_height": 128, "detail_preference": "generative"},
    {"final_width": 127, "final_height": 128, "detail_preference": "faithful"},
])
def test_unsupported_final_goals_never_change_native_sampling(tmp_path, goal):
    _, request, *_ = _prepared(tmp_path, image=False)
    request = replace(request, expected_output_bytes=1024, storage_budget_bytes=2048,
        extra_fields={"output_goal": goal})
    with pytest.raises(ValueError):
        validate_video_output_goal(request)
