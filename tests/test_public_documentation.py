from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest
from PIL import Image, PngImagePlugin

from version import VERSION
from tools.test_evidence import build_test_evidence


ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs" / "USER_GUIDE.md"
MEDIA_GUIDE = ROOT / "docs" / "PUBLIC_MEDIA.md"
MEDIA_ROOT = ROOT / "docs" / "media" / f"v{VERSION}"
LINK_PATTERN = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _public_media_builder():
    path = ROOT / "tools" / "Build-PublicMedia.py"
    spec = importlib.util.spec_from_file_location("build_public_media", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _targeted_about_report(source: Path) -> dict:
    image_path = source / "1080p_about_dark.png"
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("private-test-marker", "must be stripped")
    Image.new("RGB", (24, 16), "navy").save(image_path, pnginfo=metadata)
    return {
        "schema_version": 2,
        "status": "passed",
        "scope": "public_media",
        "synthetic_fixture": True,
        "privacy_safe": True,
        "requested_screens": ["1080p_about_dark"],
        "started_at": "2026-08-12T18:00:00+00:00",
        "issue_count": 0,
        "screens": [
            {
                "name": "1080p_about_dark",
                "file": str(image_path.resolve()),
                "issues": [],
            }
        ],
        **build_test_evidence(ROOT, VERSION, ROOT / "qt_visual_test.py"),
    }


def test_public_guide_is_version_matched_and_covers_release_contract():
    text = GUIDE.read_text(encoding="utf-8")
    assert text.startswith(f"# CollectiGen v{VERSION} user guide")
    assert f"releases/v{VERSION}.md" in text
    for heading in (
        "Start safely",
        "Verify a release download",
        "First run by goal",
        "The everyday workflow",
        "Data ownership and storage",
        "Backups, recovery, updates, and removal",
        "Offline and network behavior",
        "Optional AI expectations",
        "Accessibility and content safety",
        "Help, support, and security",
        "Troubleshooting",
        "Known limitations for this candidate",
    ):
        assert f"## {heading}" in text
    assert "Windows 11 Pro 25H2 x64" in text
    assert "NTFS on Windows 11 x64 is the tested local filesystem baseline" in text
    lowered = " ".join(text.casefold().split())
    assert "first collectigen community alpha" in lowered
    assert "feature-complete beta or stable release" in lowered
    assert "only a separately approved official release is a public download" in lowered


def test_newcomer_documents_use_collectigen_release_identity():
    documents = (
        ROOT / "README.md",
        GUIDE,
        ROOT / "docs" / "WINDOWS_DISTRIBUTION.md",
        ROOT / "docs" / "UPDATE_AND_MIGRATION.md",
    )
    for document in documents:
        text = document.read_text(encoding="utf-8")
        assert "tag-manager-release.json" not in text, document
        assert "Start_Tag_Manager" not in text, document
    guide_text = GUIDE.read_text(encoding="utf-8")
    assert "collectigen-release.json" in guide_text
    assert "collectigen-release.json.sig" in guide_text
    release_builder = (ROOT / "tools" / "Build-ReleaseBundle.ps1").read_text(encoding="utf-8")
    assert '"collectigen-release.json"' in release_builder
    assert '"collectigen-release.json.sig"' in release_builder
    assert '"tag-manager-release.json"' not in release_builder
    assert '"tag-manager-release.json.sig"' not in release_builder


def test_public_documentation_local_links_resolve():
    public_files = set(
        json.loads(
            (ROOT / "tools" / "public-source-manifest.json").read_text(encoding="utf-8")
        )["files"]
    )
    documents = (
        ROOT / "README.md",
        GUIDE,
        MEDIA_GUIDE,
        ROOT / "PRIVACY.md",
        ROOT / "SECURITY.md",
        ROOT / "SUPPORT.md",
        ROOT / "WINDOWS_PREREQUISITES.md",
        ROOT / "docs" / "WINDOWS_DISTRIBUTION.md",
        ROOT / "docs" / "OFFLINE_FIRST_AUDIT.md",
        ROOT / "docs" / "releases" / f"v{VERSION}.md",
    )
    missing = []
    for document in documents:
        for raw_target in LINK_PATTERN.findall(document.read_text(encoding="utf-8")):
            target = raw_target.strip().split(maxsplit=1)[0]
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            relative = unquote(target.split("#", 1)[0])
            resolved = (document.parent / relative).resolve()
            assert resolved.is_relative_to(ROOT), (document, target)
            if not resolved.exists():
                missing.append((document.relative_to(ROOT).as_posix(), target))
                continue
            relative_to_root = resolved.relative_to(ROOT).as_posix()
            if document.relative_to(ROOT).as_posix() in public_files:
                if relative_to_root not in public_files:
                    missing.append(
                        (document.relative_to(ROOT).as_posix(), f"not public: {target}")
                    )
    assert not missing, missing


def test_public_media_is_synthetic_metadata_free_and_hash_verified():
    manifest = json.loads((MEDIA_ROOT / "media.json").read_text(encoding="utf-8"))
    assert manifest["application_version"] == VERSION
    assert manifest["visual_report_captures"] >= len(manifest["assets"])
    assert manifest["visual_report_issue_count"] == 0
    assert manifest["assets"]
    assert {asset["theme"] for asset in manifest["assets"]} <= {"light", "dark"}
    for asset in manifest["assets"]:
        path = MEDIA_ROOT / asset["file"]
        assert path.is_file()
        assert asset["synthetic_fixture"] is True
        assert asset["license"] == "CC-BY-SA-4.0"
        assert asset["alt"] and asset["caption"]
        assert _sha256(path) == asset["sha256"]
        with Image.open(path) as image:
            assert list(image.size) == [asset["width"], asset["height"]]
            assert not image.info
            assert not image.getexif()


def test_public_media_builder_accepts_exact_targeted_about_and_preserves_other_assets(
    tmp_path,
):
    builder = _public_media_builder()
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source.mkdir()
    destination.mkdir()
    report = _targeted_about_report(source)
    (source / "report.json").write_text(json.dumps(report), encoding="utf-8")
    retained = {
        "file": "dataset-dark.png",
        "source": "1080p_dark_dataset.png",
        "sha256": "retained-hash",
        "synthetic_fixture": True,
    }
    (destination / "media.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "application_version": VERSION,
                "visual_report_started_at": "2026-08-11T12:00:00+00:00",
                "visual_report_captures": 175,
                "source": "qt_visual_test.py --full",
                "assets": [retained],
            }
        ),
        encoding="utf-8",
    )

    manifest = builder.build(
        source_root=source,
        destination_root=destination,
        asset_files=("about-dark.png",),
    )

    assert manifest["schema_version"] == 2
    assert manifest["visual_report_captures"] == 1
    assert [item["file"] for item in manifest["assets"]] == [
        "dataset-dark.png", "about-dark.png",
    ]
    assert manifest["assets"][0] == {
        **retained,
        "visual_report_started_at": "2026-08-11T12:00:00+00:00",
        "visual_report_scope": "full",
        "visual_report_captures": 175,
    }
    about = manifest["assets"][1]
    assert about["visual_report_scope"] == "public_media"
    assert about["visual_report_captures"] == 1
    output = destination / "about-dark.png"
    assert about["sha256"] == _sha256(output)
    with Image.open(output) as image:
        assert image.size == (24, 16)
        assert not image.info
        assert not image.getexif()


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("status", "failed", "passing Qt visual report"),
        ("issue_count", 1, "layout issues"),
        ("synthetic_fixture", False, "synthetic fixtures"),
        ("privacy_safe", False, "privacy-safe preflight"),
        ("requested_screens", [], "exact requested views"),
        ("screens", [], "incomplete"),
    ],
)
def test_public_media_builder_rejects_invalid_targeted_reports(
    tmp_path, field, value, message,
):
    builder = _public_media_builder()
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    source.mkdir()
    report = _targeted_about_report(source)
    report[field] = value
    (source / "report.json").write_text(json.dumps(report), encoding="utf-8")

    with pytest.raises(RuntimeError, match=message):
        builder.build(
            source_root=source,
            destination_root=destination,
            asset_files=("about-dark.png",),
        )


def test_public_media_builder_rejects_stale_source_provenance(tmp_path):
    builder = _public_media_builder()
    source = tmp_path / "source"
    source.mkdir()
    report = _targeted_about_report(source)
    report["source_fingerprint_sha256"] = "0" * 64
    (source / "report.json").write_text(json.dumps(report), encoding="utf-8")

    with pytest.raises(RuntimeError, match="source_fingerprint_sha256"):
        builder.build(
            source_root=source,
            destination_root=tmp_path / "destination",
            asset_files=("about-dark.png",),
        )


def test_public_media_builder_rejects_a_targeted_screen_from_another_path(tmp_path):
    builder = _public_media_builder()
    source = tmp_path / "source"
    source.mkdir()
    report = _targeted_about_report(source)
    other = tmp_path / "untrusted.png"
    Image.new("RGB", (8, 8), "red").save(other)
    report["screens"][0]["file"] = str(other.resolve())
    (source / "report.json").write_text(json.dumps(report), encoding="utf-8")

    with pytest.raises(RuntimeError, match="exact source PNG"):
        builder.build(
            source_root=source,
            destination_root=tmp_path / "destination",
            asset_files=("about-dark.png",),
        )


def test_public_media_and_documentation_are_exported():
    manifest = json.loads(
        (ROOT / "tools" / "public-source-manifest.json").read_text(encoding="utf-8")
    )
    files = set(manifest["files"])
    expected = {
        "docs/USER_GUIDE.md",
        "docs/PUBLIC_MEDIA.md",
        "docs/OFFLINE_FIRST_AUDIT.md",
        f"docs/media/v{VERSION}/media.json",
        f"docs/media/v{VERSION}/about-dark.png",
        "docs/media/v0.80.14/media.json",
        "docs/media/v0.80.14/ingest-workflow.png",
        "docs/media/v0.80.14/dataset-training.png",
        "docs/media/v0.80.14/dataset-dark.png",
        "tests/test_public_documentation.py",
        "tools/Build-PublicMedia.py",
    }
    assert expected <= files


def test_portable_package_requires_delivered_tester_documentation():
    builder = (ROOT / "tools" / "Build-PortablePackage.ps1").read_text(encoding="utf-8")
    verifier = (ROOT / "tools" / "Test-PortablePackage.ps1").read_text(encoding="utf-8")
    for required in (
        "USER_GUIDE.md",
        "TESTING.md",
        "CHANGELOG.md",
        "PRIVACY.md",
        "SECURITY.md",
        "SUPPORT.md",
        "THIRD_PARTY_NOTICES.md",
        "WINDOWS_PREREQUISITES.md",
        "docs\\releases\\v$Version.md",
    ):
        assert required in builder or required in verifier
    assert "tester_documentation.py" in builder
    assert "--validate-root $PackageRoot" in builder
    assert "TesterMarkdown" in verifier
    assert "missing delivered file" in verifier


def test_portable_tester_link_gate_executes_fragment_image_and_escape_cases(tmp_path):
    powershell = shutil.which("powershell") or shutil.which("pwsh")
    if powershell is None:
        pytest.skip("Windows PowerShell is unavailable")
    verifier = (ROOT / "tools" / "Test-PortablePackage.ps1").read_text(encoding="utf-8")
    prefix_end = verifier.find('$Python = Join-Path $PackageRoot')
    gate_start = verifier.find('$TesterMarkdown = @(')
    gate_end = verifier.find('foreach ($Excluded in @(')
    assert prefix_end > 0 and gate_start > prefix_end and gate_end > gate_start
    script = tmp_path / "run-link-gate.ps1"
    script.write_text(
        verifier[:prefix_end] + verifier[gate_start:gate_end], encoding="utf-8"
    )

    def package_with(readme: str) -> Path:
        package = tmp_path / f"package-{len(tuple(tmp_path.glob('package-*')))}"
        (package / "docs" / "releases").mkdir(parents=True)
        (package / "assets").mkdir()
        (package / "README.md").write_text(readme, encoding="utf-8")
        (package / "CHANGELOG.md").write_text("", encoding="utf-8")
        for name in (
            "PRIVACY.md", "SECURITY.md", "SUPPORT.md", "THIRD_PARTY_NOTICES.md",
            "WINDOWS_PREREQUISITES.md",
        ):
            (package / name).write_text("", encoding="utf-8")
        (package / "Prerequisites").mkdir()
        (package / "Prerequisites" / "README.md").write_text("", encoding="utf-8")
        (package / "docs" / "USER_GUIDE.md").write_text(
            "[Release](releases/v1.md#changes)", encoding="utf-8"
        )
        (package / "docs" / "TESTING.md").write_text("", encoding="utf-8")
        (package / "docs" / "releases" / "v1.md").write_text("# Release\n", encoding="utf-8")
        (package / "assets" / "about.png").write_bytes(b"synthetic image")
        return package

    def run(package: Path):
        return subprocess.run(
            [
                powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                str(script), "-PackageRoot", str(package) + "\\",
            ],
            text=True, capture_output=True, check=False,
        )

    good = run(package_with("[Guide](docs/USER_GUIDE.md#top) ![About](assets/about.png#preview)"))
    assert good.returncode == 0, good.stderr
    missing = run(package_with("![Missing](assets/missing.png#preview)"))
    assert missing.returncode != 0
    assert "missing delivered file" in (missing.stderr + missing.stdout)
    outside = tmp_path / "outside.md"; outside.write_text("outside", encoding="utf-8")
    escaped = run(package_with("[Escape](../outside.md#top)"))
    assert escaped.returncode != 0
    assert "missing delivered file" in (escaped.stderr + escaped.stdout)
