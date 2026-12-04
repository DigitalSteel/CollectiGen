from pathlib import Path

from tools.tester_documentation import (
    render_compact_changelog,render_delivered_copy,render_tester_guide,render_testing_checklist,
    validate_tester_documents,
)


def test_generated_tester_documents_are_versioned_and_compact(tmp_path):
    version="0.98.0-alpha.1"; notes=f"# CollectiGen v{version}\n\n## New features\n\n- Review pairs.\n"
    assert "Review pairs." not in render_tester_guide(version,notes)
    root=tmp_path; (root/"docs/releases").mkdir(parents=True)
    (root/"README.md").write_text("[Guide](docs/USER_GUIDE.md)",encoding="utf-8")
    (root/"docs/USER_GUIDE.md").write_text(render_tester_guide(version,notes),encoding="utf-8")
    (root/"docs/TESTING.md").write_text(render_testing_checklist(version,notes),encoding="utf-8")
    for name in ("WINDOWS_PREREQUISITES.md","PRIVACY.md","SUPPORT.md"):
        (root/name).write_text("ok",encoding="utf-8")
    (root/f"docs/releases/v{version}.md").write_text(notes,encoding="utf-8")
    assert not validate_tester_documents(root)


def test_validator_rejects_maintainer_documents_and_broken_links(tmp_path):
    (tmp_path/"README.md").write_text("[missing](docs/nope.md)",encoding="utf-8")
    (tmp_path/"docs").mkdir(); (tmp_path/"docs/ROADMAP.md").write_text("internal",encoding="utf-8")
    errors=validate_tester_documents(tmp_path)
    assert any("ROADMAP" in error for error in errors)
    assert any("broken tester link" in error for error in errors)
    compact=render_compact_changelog("## v1.0.0 — 2026-01-01\n\n- New\n")
    assert "docs/releases/v1.0.0.md" in compact


def test_validator_checks_delivered_release_note_links(tmp_path):
    notes=tmp_path/"docs/releases"; notes.mkdir(parents=True)
    (notes/"v1.0.0.md").write_text("[missing](missing.md)",encoding="utf-8")

    errors=validate_tester_documents(tmp_path)

    assert errors==["broken tester link: docs/releases/v1.0.0.md -> missing.md"]


def test_validator_leaves_external_mailto_and_fragment_links_alone(tmp_path):
    address = "test" + "@" + "example.test"
    (tmp_path/"README.md").write_text(
        f"[web](https://example.test/help) [mail](mailto:{address}) [part](#help)",
        encoding="utf-8",
    )

    assert not validate_tester_documents(tmp_path)


def test_delivered_copy_repairs_omitted_maintainer_link_without_dropping_notice_text():
    source="Keep this notice. [audit](docs/OFFLINE_FIRST_AUDIT.md)"
    result=render_delivered_copy(source,replacements={"[audit](docs/OFFLINE_FIRST_AUDIT.md)":"audit documentation"})
    assert result=="Keep this notice. audit documentation"


def test_package_builder_runs_validation_by_absolute_script_path():
    builder=(Path(__file__).resolve().parents[1]/"tools"/"Build-PortablePackage.ps1").read_text(encoding="utf-8")
    assert 'Join-Path $PSScriptRoot "tester_documentation.py"' in builder
    assert "--validate-root $PackageRoot" in builder
    assert "from tools.tester_documentation" not in builder
