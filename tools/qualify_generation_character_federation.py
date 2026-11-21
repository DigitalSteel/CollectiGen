"""Prove checked-library Character suggestions avoid a large unchecked index.

All source files and indexes are synthetic and temporary. This does not read a
configured library, user profile, model, image pixels, or Local Only content.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.annotation import CharacterAnnotation, ImageAnnotation
from core.dataset_index import DatasetIndex
from core.federated_dataset import FederatedDatasetManager
from core.generation_character_suggestions import (
    load_suggestion_sources, recheck_suggestion_sources,
    suggest_character_outfit_setup,
)
from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
from version import VERSION


def _digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def qualify(unchecked_count: int, selected_count: int = 1) -> dict:
    if unchecked_count < 1 or unchecked_count > 100_000:
        raise ValueError("Choose between 1 and 100,000 unchecked synthetic images.")
    if selected_count < 1 or selected_count > 10_000:
        raise ValueError("Choose between 1 and 10,000 selected synthetic images.")
    with TemporaryDirectory(prefix="collectigen-character-federation-") as temporary:
        root = Path(temporary)
        selected_root = root / "selected"
        unchecked_root = root / "unchecked"
        selected_root.mkdir()
        unchecked_root.mkdir()
        selected = LibraryProfile.create(
            "Selected synthetic", selected_root, LibraryRole.LOCAL_ONLY,
        )
        unchecked = LibraryProfile.create(
            "Unchecked synthetic", unchecked_root, LibraryRole.LOCAL_ONLY,
        )
        dataset = FederatedDatasetManager(LibraryProfileRegistry((selected, unchecked)))
        for profile in (selected, unchecked):
            manager = dataset.manager(profile.stable_id)
            manager.root = Path(profile.root)
            manager.index = DatasetIndex(Path(profile.root), root / "indexes")
            dataset.set_library_availability(profile.stable_id, "current")

        selected_index = dataset.manager(selected.stable_id).index
        start = perf_counter()
        with closing(selected_index.connect()) as db, db:
            for number in range(selected_count):
                chosen = selected_root / (
                    "portrait.png" if selected_count == 1
                    else f"portrait-{number:06d}.png"
                )
                chosen.write_bytes(b"synthetic image")
                annotation = ImageAnnotation(
                    image=chosen.name,
                    characters=[CharacterAnnotation(
                        slot=1, character_id="synthetic-character",
                        tags={"appearance": ["silver hair"]},
                    )],
                )
                chosen.with_suffix(".tags.json").write_text(
                    json.dumps(annotation.to_dict()), encoding="utf-8",
                )
                selected_index.put(chosen, ["synthetic-character"], db=db)
        selected_fixture_seconds = perf_counter() - start

        unchecked_index = dataset.manager(unchecked.stable_id).index
        start = perf_counter()
        with closing(unchecked_index.connect()) as db, db:
            for number in range(unchecked_count):
                path = unchecked_root / f"image-{number:06d}.png"
                path.write_bytes(b"synthetic")
                unchecked_index.put(path, [f"other-tag-{index}" for index in range(20)],
                                    db=db)
        unchecked_fixture_seconds = perf_counter() - start

        def forbidden(*_args, **_kwargs):
            raise AssertionError("An unchecked index was opened or decoded.")

        unchecked_index.connect = forbidden
        unchecked_index.all_records = forbidden
        unchecked_index.iter_records = forbidden
        dataset.index.all_records = forbidden
        start = perf_counter()
        sources, capture = load_suggestion_sources(dataset, (selected.stable_id,))
        discovery_seconds = perf_counter() - start
        start = perf_counter()
        report = suggest_character_outfit_setup(
            "character", "synthetic-character", sources,
            included_library_ids=(selected.stable_id,),
        )
        aggregation_seconds = perf_counter() - start
        start = perf_counter()
        recheck_suggestion_sources(dataset, capture)
        recheck_seconds = perf_counter() - start
        assert len(sources) == report.eligible_images == selected_count
        assert all(source.state == "current" for source in sources)
        assert len(capture.source_fingerprints) == selected_count
        assert any(row.text == "silver hair" and row.supporting_images == selected_count
                   for row in report.suggestions)
        revision = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT,
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return {
            "schema_version": 1,
            "status": "passed",
            "selected_images": selected_count,
            "unchecked_index_rows": unchecked_count,
            "selected_fixture_seconds": round(selected_fixture_seconds, 3),
            "fixture_seconds": round(unchecked_fixture_seconds, 3),
            "selected_discovery_seconds": round(discovery_seconds, 3),
            "aggregation_seconds": round(aggregation_seconds, 3),
            "recheck_seconds": round(recheck_seconds, 3),
            "unchecked_open_or_decode": "refused",
            "application_version": VERSION,
            "git_revision": revision,
            "runner_sha256": _digest(Path(__file__)),
            "source_sha256": {
                path: _digest(ROOT / path)
                for path in ("core/federated_dataset.py",
                             "core/generation_character_suggestions.py",
                             "core/dataset_index.py")
            },
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unchecked-images", type=int, default=10_000)
    parser.add_argument("--selected-images", type=int, default=1)
    parser.add_argument("--output", type=Path, required=True,
                        help="New run-specific directory for the JSON receipt.")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    report = qualify(args.unchecked_images, args.selected_images)
    path = args.output / "report.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "report": str(path),
                      "selected_images": report["selected_images"],
                      "unchecked_rows": report["unchecked_index_rows"],
                      "selected_discovery_seconds": report["selected_discovery_seconds"],
                      "recheck_seconds": report["recheck_seconds"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
