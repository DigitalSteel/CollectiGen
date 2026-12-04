from __future__ import annotations

import re
from pathlib import Path

from core.release_notes import canonical_release_notes_path,load_release_history,load_release_notes,release_dates
from release_contract import SemVer
from version import APP_TITLE,KNOWLEDGE_VERSION,PRODUCT_NAME,PRODUCT_TAGLINE,PUBLIC_REPOSITORY,PUBLIC_REPOSITORY_URL,SCHEMA_VERSION,VERSION


ROOT=Path(__file__).resolve().parents[1]


def test_application_version_is_semantic_and_synchronized():
    SemVer.parse(VERSION)
    assert APP_TITLE==f"{PRODUCT_NAME} v{VERSION}"
    assert PRODUCT_NAME=="CollectiGen"
    assert PRODUCT_TAGLINE=="Collect. Identify. Organize. Generate."
    assert PUBLIC_REPOSITORY=="DigitalSteel7/CollectiGen"
    assert PUBLIC_REPOSITORY_URL=="https://github.com/DigitalSteel7/CollectiGen"

    changelog=(ROOT/"CHANGELOG.md").read_text(encoding="utf-8")
    assert re.search(rf"^## v{re.escape(VERSION)} — \d{{4}}-\d{{2}}-\d{{2}}$",changelog,re.MULTILINE)
    assert re.search(r"^## Unreleased\s*$",changelog,re.MULTILINE)

    notes_path=canonical_release_notes_path(ROOT,VERSION)
    assert notes_path==ROOT/"docs"/"releases"/f"v{VERSION}.md"
    notes=load_release_notes(ROOT,VERSION)
    assert "repository is still private" not in notes.lower()
    assert "shared github token" not in notes.lower()
    assert notes.startswith(f"# {PRODUCT_NAME} v{VERSION}\n")
    history=load_release_history(ROOT,VERSION)
    assert history[0].version==VERSION
    assert history[0].released_at==release_dates(ROOT)[VERSION]
    assert history[0].label==f"v{VERSION} — {history[0].released_at}"
    assert len(history)<=12
    assert all(history[index].version!=history[index+1].version for index in range(len(history)-1))

    build=(ROOT/"tools"/"Build-PortableRuntime.ps1").read_text(encoding="utf-8")
    assert 'Join-Path $RepositoryRoot "version.py"' in build
    assert "application_version = $AppVersion" in build


def test_release_history_orders_prereleases_by_semver(tmp_path):
    releases=tmp_path/"docs"/"releases"
    releases.mkdir(parents=True)
    versions=("0.87.0","0.88.0-alpha.1","0.88.0-alpha.2","0.88.0-beta.1","0.88.0")
    for version in versions:
        (releases/f"v{version}.md").write_text(f"# CollectiGen v{version}\n",encoding="utf-8")
    (tmp_path/"CHANGELOG.md").write_text(
        "# Changelog\n\n## Unreleased\n\n"+"".join(
            f"## v{version} — 2026-08-31\n\n" for version in reversed(versions)
        ),
        encoding="utf-8",
    )

    history=load_release_history(tmp_path,"0.88.0-beta.1")

    assert [entry.version for entry in history]==[
        "0.88.0-beta.1","0.88.0-alpha.2","0.88.0-alpha.1","0.87.0",
    ]
    assert canonical_release_notes_path(tmp_path,"0.88.0-alpha.1")==(
        releases/"v0.88.0-alpha.1.md"
    )


def test_release_bundle_requires_the_versioned_canonical_notes_file():
    build=(ROOT/"tools"/"Build-ReleaseBundle.ps1").read_text(encoding="utf-8")
    assert '"docs\\releases\\v$Version.md"' in build
    assert "Release notes must come from the canonical file" in build
    assert "[System.IO.File]::ReadAllText($CanonicalReleaseNotes" in build
    assert "release_notes = $ReleaseNotesText" in build
    assert "Get-Content -LiteralPath $ReleaseNotesFile -Raw" not in build
    assert "Test-Path -LiteralPath $SignaturePath -PathType Leaf" in build
    assert 'if ($LASTEXITCODE -ne 0) { throw "Release manifest signing failed." }' not in build
    assert 'Join-Path $Work "verify-release-bundle.py"' in build
    assert "-B -c $Verification" not in build


def test_about_and_help_expose_the_installed_versions_and_current_notes():
    from qt_app.main_window import about_text

    about=about_text()
    assert f"{PRODUCT_NAME} v{VERSION}" in about
    assert PRODUCT_TAGLINE in about
    assert f"Knowledge version {KNOWLEDGE_VERSION}" in about
    assert f"Application data schema {SCHEMA_VERSION}" in about
    assert "AGPL-3.0-or-later" in about
    assert "CC-BY-SA-4.0" in about
    assert "Built with Llama" in about
    available,planned=about.split("Planned\n",1)
    assert "Available in this alpha" in available
    assert "Ingest, duplicate checks" in available
    assert "Local SDXL 1.0 LoRA training" in available
    assert "Image/video request drafts" in available
    assert "Execution needs a ready supported generator" in available
    assert "generation/video adapters" in planned and "training recipes" in planned

    main=(ROOT/"qt_app"/"main_window.py").read_text(encoding="utf-8")
    assert 'f"What\'s New in {PRODUCT_NAME} v{VERSION}"' in main
    assert "load_release_history" in main


def test_collectigen_alpha_uses_one_public_package_identity():
    release=(ROOT/"release_contract.py").read_text(encoding="utf-8")
    runtime=(ROOT/"runtime_contract.py").read_text(encoding="utf-8")
    entry=(ROOT/"qt_main.py").read_text(encoding="utf-8")
    caption=(ROOT/"core"/"caption_import.py").read_text(encoding="utf-8")
    public_manifest=(ROOT/"tools"/"public-source-manifest.json").read_text(encoding="utf-8")

    assert 'PRODUCT_ID = "collectigen"' in release
    assert '"collectigen-portable-windows-x64"' in release
    assert '"collectigen-core"' in runtime
    assert 'setOrganizationName(PRODUCT_NAME)' in entry
    assert 'state.get("writer") not in {"collectigen","tag_manager"}' in caption
    assert '"Start_CollectiGen.bat"' in public_manifest
    assert '"Start_Tag_Manager.bat"' not in public_manifest


def test_feedback_issue_url_targets_the_collectigen_form_with_report_title():
    from PySide6.QtCore import QUrlQuery
    from qt_app.main_window import feedback_issue_url

    url=feedback_issue_url("CBR-0123456789ABCDEF","Can tasks queue?")
    query=QUrlQuery(url)
    assert url.scheme()=="https"
    assert url.host()=="github.com"
    assert url.path()=="/DigitalSteel7/CollectiGen/issues/new"
    assert query.queryItemValue("template")=="feedback.yml"
    assert query.queryItemValue("title")=="[CBR-0123456789ABCDEF] Can tasks queue?"


def test_private_alpha_identity_audit_has_no_current_public_tag_manager_wording():
    current_public_files=[
        ROOT/"README.md",
        ROOT/"SUPPORT.md",
        ROOT/"SECURITY.md",
        ROOT/"PRIVACY.md",
        ROOT/"CONTRIBUTING.md",
        ROOT/"FUNDING.md",
        ROOT/"LICENSES.md",
        ROOT/"WINDOWS_PREREQUISITES.md",
        ROOT/".github"/"ISSUE_TEMPLATE"/"feedback.yml",
        ROOT/".github"/"ISSUE_TEMPLATE"/"config.yml",
    ]
    assert all("Tag Manager" not in path.read_text(encoding="utf-8") for path in current_public_files)
    allowed_current_ui={}
    ui_files=[ROOT/"qt_main.py",*(ROOT/"qt_app").glob("*.py")]
    for path in ui_files:
        relative=path.relative_to(ROOT).as_posix()
        for line in path.read_text(encoding="utf-8").splitlines():
            if "Tag Manager" in line:
                assert relative in allowed_current_ui, (relative,line)

    current_repository_files=[
        ROOT/"version.py",
        ROOT/"core"/"application_update.py",
        ROOT/".github"/"ISSUE_TEMPLATE"/"config.yml",
        ROOT/".github"/"ISSUE_TEMPLATE"/"feedback.yml",
    ]
    assert all(
        "DigitalSteel7/TagManager" not in path.read_text(encoding="utf-8")
        for path in current_repository_files
    )
