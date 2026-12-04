"""Synthetic source projections only; no installed tools or model inventories."""
from pathlib import Path
import os

import pytest

from core.model_folder_discovery import review_known_model_folders
from core.swarm_model_paths import ModelPathInventory, ROLE_FIELDS, SwarmModelPaths


def inventory(root=r"D:\Swarm\Models", **overrides):
    return ModelPathInventory(root, {key: overrides.get(key, "relative-" + key) for key in ROLE_FIELDS},
        {"record_sha256": "a" * 64, "server_id": "synthetic"}, "b" * 64)


def test_saved_paths_deduplicate_lexically_without_io_and_keep_all_origins(monkeypatch):
    def forbidden(*args, **kwargs): pytest.fail("Projection must not access the filesystem")
    monkeypatch.setattr(Path, "stat", forbidden)
    monkeypatch.setattr(os, "scandir", forbidden)
    snapshot = {"workspace": {"default_destination": r"D:\Models\Shared",
        "destination_overrides": {"lora:SDXL": "d:/models/./shared"},
        "family_destinations": {"Images:Flux.1": r"D:\Models\Elsewhere\..\Shared"},
        "indexed_folders": [r"d:\MODELS\SHARED"]}}
    review = review_known_model_folders(snapshot)
    assert len(review.candidates) == 1
    row = review.candidates[0]
    assert row.actionable and len(row.origins) == 4
    assert "Different role/family hints" in row.detail()
    assert "availability and contents have not been checked" in row.detail()
    assert row.origins[1].recorded_path == "d:/models/./shared"


@pytest.mark.parametrize("path", ["Models", "D:relative", r"\root-relative", "%MODELS%", "D:/a;D:/b",
    "D:/a\nb", "D:/a/*", "D:/a/{family}", r"\\?\D:\Models", r"\\.\device", "D:/a:stream",
    "D:/a/CON.txt", "D:/a/trailing.", "D:/a/trailing ", "D:/a ", r"\\server\share.\models",
    r"\\server:22\share\models", 42, {"future": "D:/Models"}, "D:/" + "x" * 4096])
def test_unsupported_paths_stay_visible_without_becoming_preview_targets(path):
    review = review_known_model_folders({"workspace": {"indexed_folders": [path]}})
    assert len(review.candidates) == 1
    assert not review.candidates[0].actionable
    assert review.candidates[0].issue


def test_protected_overlap_is_lexical_and_blocks_ancestors_descendants_and_alias_spelling():
    paths = ["D:/Library", "d:/LIBRARY/nested", "D:/", "D:/Models/../Library", "D:/Library-Models"]
    review = review_known_model_folders({"workspace": {"indexed_folders": paths}}, protected_roots=["D:/Library"])
    assert sum(row.actionable for row in review.candidates) == 1
    assert review.candidates[-1].path == "D:\\Library-Models"


def test_current_swarm_producer_payload_projects_only_model_settings():
    from tests.test_swarm_model_paths import _settings
    values = {key: "relative-folder" for key in ROLE_FIELDS}
    values["sdlorafolder"] = "D:/Models/LoRAs"
    root, roles = SwarmModelPaths._project(_settings(values, root="D:/Models"))
    current = ModelPathInventory(root, roles, {"server_id": "fixture"}, "fixture-fingerprint")
    review = review_known_model_folders({}, swarm_inventory=current)
    assert len(review.candidates) == 8
    assert sum(row.actionable for row in review.candidates) == 2
    assert all(row.uses_swarm for row in review.candidates)
    assert "secret" not in " ".join(row.detail() for row in review.candidates).lower()
    assert any("LoRAs" in row.detail() for row in review.candidates)


def test_projection_is_paged_bounded_and_reports_incomplete_origins():
    review = review_known_model_folders({"workspace": {"indexed_folders": [f"D:/models/{i}" for i in range(700)]}})
    assert len(review.candidates) == 512 and len(review.page()) == 50 and len(review.page(10)) == 12
    assert "limit reached" in review.warnings[0]
    assert len(review.page(11)) == 0


def test_malformed_sources_are_held_and_unknown_inventory_shapes_rejected():
    review = review_known_model_folders({"workspace": {"destination_overrides": [], "indexed_folders": 1}})
    assert len(review.candidates) == 2 and not any(row.actionable for row in review.candidates)
    with pytest.raises(ValueError, match="unsupported"):
        review_known_model_folders({"workspace": []})
    with pytest.raises(ValueError, match="unsupported"):
        review_known_model_folders({}, swarm_inventory={"modelroot": "D:/Models"})
    broken = inventory(); broken.values.pop("sdclipfolder")
    with pytest.raises(ValueError, match="unsupported"):
        review_known_model_folders({}, swarm_inventory=broken)


def test_absolute_unc_root_and_swarm_setup_duplicate_keep_two_authorities():
    path = r"\\server\share\models"
    review = review_known_model_folders({"workspace": {"indexed_folders": [path]}},
        swarm_inventory=inventory(root=path.upper()))
    row = review.candidates[0]
    assert row.actionable and row.uses_swarm and len(row.origins) == 2
