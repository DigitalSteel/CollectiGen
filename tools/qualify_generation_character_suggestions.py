"""Measure the Character suggestion path against disposable indexed sidecars.

This qualification creates only synthetic files in a temporary directory. It
does not open a configured library, image pixels, model, or user profile.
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
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.annotation import CharacterAnnotation, ImageAnnotation
from core.dataset_index import DatasetIndex
from core.generation_character_suggestions import (
    load_suggestion_sources, recheck_suggestion_sources,
    suggest_character_outfit_setup,
)
from version import VERSION


class _SyntheticDataset:
    scope_library_ids = ("synthetic-library",)

    def __init__(self, index: DatasetIndex):
        self.index = index

    def identity_for_path(self, path: Path):
        return SimpleNamespace(library_id="synthetic-library", key=path.name)

    def storage_availability(self, _path: Path):
        return SimpleNamespace(readable=True)

    def library_availability(self, _library_id: str):
        return "current"


def _digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _git_revision() -> str:
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True, check=True)
    return result.stdout.strip()


def qualify(count: int) -> dict:
    if count < 1 or count > 100_000:
        raise ValueError("Choose between 1 and 100,000 synthetic images.")
    with TemporaryDirectory(prefix="collectigen-character-suggestions-") as temporary:
        root = Path(temporary)
        library = root / "library"
        library.mkdir()
        index = DatasetIndex(library, root / "index")
        annotation = ImageAnnotation(
            image="synthetic.png",
            characters=[CharacterAnnotation(slot=1, character_id="synthetic-character",
                                            tags={"appearance": ["silver hair"]})],
            plain_language=["a silver-haired figure in a long coat"],
        )
        sidecar_template = annotation.to_dict()
        start = perf_counter()
        with closing(index.connect()) as db, db:
            for number in range(count):
                path = library / f"image-{number:06d}.png"
                path.write_bytes(b"synthetic")
                sidecar = {**sidecar_template, "image": path.name}
                path.with_suffix(".tags.json").write_text(
                    json.dumps(sidecar), encoding="utf-8",
                )
                index.put(path, ["synthetic-character"], db=db)
        fixture_seconds = perf_counter() - start

        dataset = _SyntheticDataset(index)
        start = perf_counter()
        sources, capture = load_suggestion_sources(dataset, dataset.scope_library_ids)
        discovery_seconds = perf_counter() - start
        start = perf_counter()
        report = suggest_character_outfit_setup(
            "character", "synthetic-character", sources,
            included_library_ids=dataset.scope_library_ids,
        )
        aggregation_seconds = perf_counter() - start
        start = perf_counter()
        recheck_suggestion_sources(dataset, capture)
        recheck_seconds = perf_counter() - start
        assert len(sources) == count
        assert report.eligible_images == report.owner_assigned_images == count
        assert any(row.text == "silver hair" and row.supporting_images == count
                   for row in report.suggestions)
        assert any(row.source_type == "description" and row.supporting_images == count
                   for row in report.suggestions)

        # A one-image smoke fixture has no second row after its first progress
        # callback; ask to stop before that row instead.
        cancelled = [count == 1]

        def progress(position: int, _total: int) -> None:
            if position >= (250 if count >= 250 else 1):
                cancelled[0] = True

        try:
            load_suggestion_sources(dataset, dataset.scope_library_ids,
                                    should_cancel=lambda: cancelled[0], progress=progress)
        except InterruptedError:
            pass
        else:
            raise AssertionError("The indexed source scan ignored cancellation.")

        first_sidecar = library / "image-000000.tags.json"
        with first_sidecar.open("ab") as stream:
            stream.write(b" ")
        try:
            recheck_suggestion_sources(dataset, capture)
        except ValueError as error:
            assert "Image Knowledge changed" in str(error)
        else:
            raise AssertionError("A changed source passed the save recheck.")

        return {
            "schema_version": 1,
            "status": "passed",
            "synthetic_images": count,
            "fixture_seconds": round(fixture_seconds, 3),
            "discovery_seconds": round(discovery_seconds, 3),
            "aggregation_seconds": round(aggregation_seconds, 3),
            "recheck_seconds": round(recheck_seconds, 3),
            "cancellation": "passed",
            "stale_save_refusal": "passed",
            "application_version": VERSION,
            "git_revision": _git_revision(),
            "runner_sha256": _digest(Path(__file__)),
            "source_sha256": {
                path: _digest(ROOT / path)
                for path in ("core/generation_character_suggestions.py",
                             "core/dataset_index.py", "core/image_record.py")
            },
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=int, default=10_000)
    parser.add_argument("--output", type=Path, required=True,
                        help="New run-specific directory for the JSON receipt.")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    report = qualify(args.images)
    path = args.output / "report.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "report": str(path),
                      "images": report["synthetic_images"],
                      "discovery_seconds": report["discovery_seconds"],
                      "recheck_seconds": report["recheck_seconds"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
