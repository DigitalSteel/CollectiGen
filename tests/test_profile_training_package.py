"""Focused checks for the opt-in synthetic training-package profiler corpus."""
from __future__ import annotations

from collections import Counter
import json

from PIL import Image
import pytest

from core import training_candidate_selection, training_image_transform
from core.export_profile import ExportProfile
from tools import profile_training_package as profiler


def test_representative_sources_are_deterministic_varied_rgb_with_sidecars(tmp_path):
    paths = profiler._write_representative_sources(tmp_path, 9)
    assert len(paths) == len(set(paths)) == 9
    seen = Counter()
    hashes = set()
    for index, path in enumerate(paths):
        expected_format, expected_dimensions = profiler._representative_spec(index)
        with Image.open(path) as image:
            assert (image.format, image.mode, image.size) == (
                expected_format, "RGB", expected_dimensions,
            )
            image.load()
            assert len(image.resize((16, 16)).getcolors(maxcolors=256)) > 1
        sidecar = json.loads(path.with_suffix(".tags.json").read_text(encoding="utf-8"))
        assert sidecar["image"] == path.name
        assert sidecar["sdxl_tags"] == ["hero", f"scale_{index:05d}"]
        hashes.add(profiler.file_sha256(path))
        seen[(expected_format, expected_dimensions)] += 1
    assert len(hashes) == 9
    assert set(seen) == {
        (image_format, dimensions)
        for image_format in profiler.REPRESENTATIVE_FORMATS
        for dimensions in profiler.REPRESENTATIVE_DIMENSIONS
    }
    first = profiler._representative_image(0, profiler.REPRESENTATIVE_DIMENSIONS[0])
    again = profiler._representative_image(0, profiler.REPRESENTATIVE_DIMENSIONS[0])
    assert first.tobytes() == again.tobytes()


@pytest.mark.parametrize("corpus,expected_resolution", [
    ("tiny", 256), ("representative", 1024),
])
def test_profiler_runs_complete_small_package_and_preserves_sources(
    tmp_path, corpus, expected_resolution,
):
    fixture = profiler._load_fixture()
    original_writer = fixture._write_sources
    original_selection = fixture.TrainingCandidateSelectionService

    run = profiler._run_once(
        fixture, tmp_path, 9, image_corpus=corpus, capture_working_set=False,
    )

    assert fixture._write_sources is original_writer
    assert fixture.TrainingCandidateSelectionService is original_selection
    assert run["pair_count"] == run["source_count"] == 9
    assert run["preview_ready"]
    assert run["artifact_count"] == 2 * 9 + 5
    assert run["source_identity_matches"]
    assert run["sidecar_identity_matches"]
    assert run["source_corpus"]["target_resolution"] == expected_resolution
    assert run["source_corpus"]["input_bytes"] == sum(
        item["size"] for item in run["source_receipts_before"]
    )
    assert len({item["sha256"] for item in run["source_receipts_before"]}) == 9
    assert len(run["sidecar_receipts_before"]) == 9
    assert run["instrumented_calls"]["image_inspection"] >= 9
    assert run["instrumented_calls"]["stable_source_read_candidate"] >= 18
    assert run["instrumented_calls"]["stable_source_read_transform"] >= 9
    assert run["instrumented_calls"]["caption_projection"] >= 9
    if corpus == "representative":
        assert run["source_corpus"]["format_counts"] == {"JPEG": 3, "PNG": 3, "WEBP": 3}
        assert run["source_corpus"]["dimension_counts"] == {
            "512x512": 3, "1024x768": 3, "1536x1024": 3,
        }
    else:
        assert run["source_corpus"]["format_counts"] == {"PNG": 9}
        assert run["source_corpus"]["dimension_counts"] == {"256x256": 9}


def test_profiler_restores_scoped_hooks_after_package_failure(tmp_path, monkeypatch):
    fixture = profiler._load_fixture()
    selection_type = fixture.TrainingCandidateSelectionService
    original = (
        fixture._write_sources,
        fixture.TrainingCandidateSelectionService,
        selection_type.__dict__["_inspect_image"],
        training_candidate_selection.read_stable_training_source,
        training_image_transform.read_stable_training_source,
        ExportProfile.project,
        fixture.TrainingPackageService._write_stage,
    )

    def fail_package(*_args):
        raise RuntimeError("synthetic package failure")

    monkeypatch.setattr(fixture, "_package", fail_package)
    with pytest.raises(RuntimeError, match="synthetic package failure"):
        profiler._run_once(
            fixture, tmp_path, 9, image_corpus="representative", capture_working_set=False,
        )
    assert (
        fixture._write_sources,
        fixture.TrainingCandidateSelectionService,
        selection_type.__dict__["_inspect_image"],
        training_candidate_selection.read_stable_training_source,
        training_image_transform.read_stable_training_source,
        ExportProfile.project,
        fixture.TrainingPackageService._write_stage,
    ) == original
