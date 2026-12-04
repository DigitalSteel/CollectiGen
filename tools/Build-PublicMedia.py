from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from version import VERSION  # noqa: E402
from tools.test_evidence import IDENTITY_FIELDS,build_test_evidence  # noqa: E402


DESTINATION = ROOT / "docs" / "media" / f"v{VERSION}"

ASSETS = (
    {
        "source": "1080p_ingest_grouped_gallery.png",
        "file": "ingest-workflow.png",
        "alt": (
            "CollectiGen Ingest page with synthetic image cards grouped by review "
            "state and controls for evidence, local AI, and safe automatic changes."
        ),
        "caption": (
            "Ingest keeps source evidence, optional local AI, review state, and "
            "preparation scope together without changing the synthetic images."
        ),
        "theme": "light",
    },
    {
        "source": "1080p_dataset_training_preview.png",
        "file": "dataset-training.png",
        "alt": (
            "CollectiGen Dataset page showing three synthetic image cards and the "
            "selected image's training-profile projection decisions."
        ),
        "caption": (
            "Dataset previews which confirmed SDXL Tags and descriptions a selected "
            "training profile will emit before Training TXT is written."
        ),
        "theme": "dark",
    },
    {
        "source": "1080p_dark_dataset.png",
        "file": "dataset-dark.png",
        "alt": (
            "Dark-theme CollectiGen Dataset page with synthetic image cards and an "
            "Issues panel separating Image Knowledge, Training TXT, and Metadata health."
        ),
        "caption": (
            "The dark theme retains the same labelled workflow states; color is not "
            "the only indicator of review, selection, or health."
        ),
        "theme": "dark",
    },
    {
        "source": "1080p_about_dark.png",
        "file": "about-dark.png",
        "alt": (
            f"About CollectiGen dialog for version {VERSION} in dark theme with the "
            "application logo, schema versions, license summary, and optional-model terms."
        ),
        "caption": (
            "About reports the installed application, Knowledge, and data-schema "
            "versions together with the public license and optional-model disclosures."
        ),
        "theme": "dark",
    },
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _selected_assets(asset_files: tuple[str, ...] | None) -> tuple[dict, ...]:
    if not asset_files:
        return ASSETS
    requested = set(asset_files)
    known = {definition["file"] for definition in ASSETS}
    unknown = sorted(requested - known)
    if unknown:
        raise ValueError("Unknown public-media asset(s): " + ", ".join(unknown))
    return tuple(definition for definition in ASSETS if definition["file"] in requested)


def _screen_name(definition: dict) -> str:
    return Path(definition["source"]).stem


def _validated_report(source_root: Path, definitions: tuple[dict, ...]) -> dict:
    report_path = source_root / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report.get("status") != "passed":
        raise RuntimeError("Public media requires a passing Qt visual report.")
    if report.get("issue_count") != 0:
        raise RuntimeError("Public media cannot use a visual report with layout issues.")
    if report.get("synthetic_fixture") is not True:
        raise RuntimeError("Public media must use synthetic fixtures.")
    if report.get("privacy_safe") is not True:
        raise RuntimeError("Public media must pass its privacy-safe preflight.")
    expected_evidence = build_test_evidence(ROOT, VERSION, ROOT / "qt_visual_test.py")
    for field in IDENTITY_FIELDS:
        if report.get(field) != expected_evidence[field]:
            raise RuntimeError(
                f"Public media visual evidence does not match current {field}."
            )
    expected_names = {_screen_name(definition) for definition in definitions}
    screens = report.get("screens")
    if not isinstance(screens, list):
        raise RuntimeError("Public media requires a visual report screen inventory.")
    by_name: dict[str, dict] = {}
    for screen in screens:
        if not isinstance(screen, dict) or not str(screen.get("name") or ""):
            raise RuntimeError("Public media found a malformed visual report screen.")
        name = str(screen["name"])
        if name in by_name:
            raise RuntimeError(f"Public media found duplicate visual screen {name!r}.")
        by_name[name] = screen

    scope = str(report.get("scope") or "")
    if scope != "full":
        if scope != "public_media":
            raise RuntimeError(
                "Public media requires a full report or an exact public-media report."
            )
        requested = report.get("requested_screens")
        if (
            not isinstance(requested, list)
            or len(requested) != len(expected_names)
            or set(map(str, requested)) != expected_names
        ):
            raise RuntimeError(
                "Targeted public-media report does not declare the exact requested views."
            )
        if set(by_name) != expected_names:
            raise RuntimeError(
                "Targeted public-media report is incomplete or contains unrelated views."
            )

    missing = sorted(expected_names - set(by_name))
    if missing:
        raise RuntimeError(
            "Public-media report is missing requested view(s): " + ", ".join(missing)
        )
    for definition in definitions:
        name = _screen_name(definition)
        screen = by_name[name]
        if screen.get("issues"):
            raise RuntimeError(f"Public-media view {name!r} reported layout issues.")
        expected_path = (source_root / definition["source"]).resolve()
        reported_path = Path(str(screen.get("file") or "")).resolve()
        if reported_path != expected_path:
            raise RuntimeError(
                f"Public-media view {name!r} does not reference its exact source PNG."
            )
        if not expected_path.is_file():
            raise RuntimeError(f"Public-media source PNG is missing: {expected_path}")
    return report


def _existing_records(destination_root: Path) -> dict[str, dict]:
    manifest_path = destination_root / "media.json"
    if not manifest_path.is_file():
        return {}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("application_version") != VERSION:
        raise RuntimeError("Existing public-media manifest has the wrong application version.")
    records: dict[str, dict] = {}
    legacy_scope = "full" if manifest.get("source") == "qt_visual_test.py --full" else None
    for item in manifest.get("assets", ()):
        if not isinstance(item, dict) or not str(item.get("file") or ""):
            continue
        record = dict(item)
        record.setdefault(
            "visual_report_started_at", manifest.get("visual_report_started_at")
        )
        record.setdefault("visual_report_scope", legacy_scope)
        record.setdefault(
            "visual_report_captures", manifest.get("visual_report_captures")
        )
        records[str(record["file"])] = record
    return records


def build(
    *,
    source_root: Path,
    destination_root: Path = DESTINATION,
    asset_files: tuple[str, ...] | None = None,
) -> dict:
    definitions = _selected_assets(asset_files)
    report = _validated_report(source_root, definitions)

    destination_root.mkdir(parents=True, exist_ok=True)
    records_by_file = _existing_records(destination_root)
    for definition in definitions:
        source = source_root / definition["source"]
        destination = destination_root / definition["file"]
        with Image.open(source) as opened:
            opened.load()
            image = opened.convert("RGBA" if opened.mode == "RGBA" else "RGB")
            image.save(destination, format="PNG", optimize=True)
            width, height = image.size
        with Image.open(destination) as verified:
            if verified.info or verified.getexif():
                raise RuntimeError(f"Public PNG retained metadata: {destination}")
        records_by_file[definition["file"]] = {
            **definition,
            "width": width,
            "height": height,
            "sha256": _sha256(destination),
            "synthetic_fixture": True,
            "license": "CC-BY-SA-4.0",
            "visual_report_started_at": report.get("started_at"),
            "visual_report_scope": report.get("scope"),
            "visual_report_captures": len(report.get("screens", [])),
            "visual_source_fingerprint_sha256": report.get("source_fingerprint_sha256"),
            "visual_runner_sha256": report.get("runner_sha256"),
            "visual_git_head": report.get("git_head"),
        }

    ordered_files = [definition["file"] for definition in ASSETS]
    records = [records_by_file[name] for name in ordered_files if name in records_by_file]

    manifest = {
        "schema_version": 2,
        "application_version": VERSION,
        "visual_report_started_at": report.get("started_at"),
        "visual_report_captures": len(report.get("screens", [])),
        "visual_report_issue_count": report.get("issue_count"),
        "visual_source_fingerprint_sha256": report.get("source_fingerprint_sha256"),
        "visual_runner_sha256": report.get("runner_sha256"),
        "visual_git_head": report.get("git_head"),
        "source": (
            "qt_visual_test.py --full"
            if report.get("scope") == "full"
            else "qt_visual_test.py targeted public-media report"
        ),
        "assets": records,
    }
    (destination_root / "media.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Sanitize selected reviewed Qt captures into versioned public media."
    )
    parser.add_argument(
        "--source-root",
        type=Path,
        required=True,
        help="Exact run-specific directory printed by qt_visual_test.py.",
    )
    parser.add_argument(
        "--asset",
        action="append",
        choices=tuple(definition["file"] for definition in ASSETS),
        help="Regenerate only this destination asset; repeat for multiple assets.",
    )
    options = parser.parse_args()
    result = build(
        source_root=options.source_root.resolve(),
        asset_files=tuple(options.asset) if options.asset else None,
    )
    print(
        f"Built {len(result['assets'])} sanitized public media assets for "
        f"CollectiGen v{result['application_version']}."
    )
