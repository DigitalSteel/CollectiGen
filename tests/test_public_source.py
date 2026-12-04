from __future__ import annotations

import importlib.util
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from version import VERSION


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import public_source as public_source_module  # noqa: E402

from public_source import (  # noqa: E402
    PRIVATE_EXACT_PATHS,
    PUBLIC_GITHUB_PATHS,
    PublicSourceError,
    _git_reader,
    _tree_reader,
    audit_private_distribution_completeness,
    build_public_source,
    load_manifest,
    prepare_files,
    scan_public_tree,
    validate_default_references,
    verify_public_inventory,
)


WORKING_TREE_REVIEWED_DEFAULTS = {
    "data/defaults/automation_rules.json",
    "data/defaults/categories.json",
    "data/defaults/character_variant_reviews.json",
    "data/defaults/characters.json",
    "data/defaults/community_tags.json",
    "data/defaults/consumer_policies.json",
    "data/defaults/outfits.json",
    "data/defaults/patterns.json",
    "data/defaults/promoted_tags.json",
    "data/defaults/release-trust.json",
    "data/defaults/relationships.json",
    "data/defaults/series.json",
    "data/defaults/tag_aliases.json",
    "data/defaults/tag_appearance.json",
}

HASH_LOCKED_CHECKOUT_INPUTS = {
    "LICENSE",
    "licenses/Apache-2.0.txt",
    "licenses/CC-BY-SA-4.0.txt",
    "licenses/GPL-3.0-only.txt",
    "licenses/LGPL-3.0-only.txt",
    "licenses/Llama-3.1-Community.txt",
    "licenses/WTFPL-2.txt",
    "requirements-runtime.lock",
    "tools/runtime-pins.json",
}


def test_documented_public_source_launcher_resolves_repository_imports():
    launcher = (TOOLS / "Build-PublicSource.py").read_text(encoding="utf-8")

    root_setup = 'ROOT = Path(__file__).resolve().parents[1]'
    path_setup = 'sys.path.insert(0, str(ROOT))'
    public_source_import = 'from public_source import PublicSourceError, main'
    assert root_setup in launcher
    assert path_setup in launcher
    assert launcher.index(path_setup) < launcher.index(public_source_import)


def test_public_scanner_refuses_unprepared_tree_before_content_scan(tmp_path, monkeypatch):
    from unittest.mock import Mock
    spec = importlib.util.spec_from_file_location("public_scan_guard", TOOLS / "Test-PublicSource.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    scan = Mock(side_effect=AssertionError("Unprepared tree must not be scanned"))
    monkeypatch.setattr(module, "scan_public_tree", scan)
    monkeypatch.setattr(sys, "argv", ["Test-PublicSource.py", str(tmp_path)])
    with pytest.raises(SystemExit, match="inventory is not ready"):
        module.main()
    scan.assert_not_called()


def test_public_contributor_guide_uses_only_explicitly_allowlisted_source(tmp_path, monkeypatch):
    public_path = public_source_module.PUBLIC_AGENT_GUIDE_SOURCE
    private_path = public_source_module.ROOT_AGENT_GUIDE
    guide = b"# Contributor instructions\n"
    manifest = {"files": [public_path], "reviewed_defaults": [], "required_provenance": []}
    monkeypatch.setattr(public_source_module, "validate_default_references", lambda *_: [])

    prepared, _, _ = prepare_files(manifest, {public_path: guide}.__getitem__)
    assert prepared[private_path] == guide
    source_path = tmp_path / public_path
    source_path.parent.mkdir()
    source_path.write_bytes(guide)
    root_guide = tmp_path / private_path
    root_guide.write_bytes(guide)
    assert scan_public_tree(tmp_path) == []
    root_guide.write_bytes(b"# Internal maintainer instructions\n")
    assert scan_public_tree(tmp_path) == ["private file: AGENTS.md"]

    for path in (private_path, private_path.lower(), ".agents/skills/example/SKILL.md"):
        input_manifest = tmp_path / "allowlist.json"
        input_manifest.write_text(json.dumps({"schema_version": 1, "files": [path]}), encoding="utf-8")
        with pytest.raises(PublicSourceError, match="Private path is allowlisted"):
            load_manifest(input_manifest)


def test_default_pytest_collection_excludes_the_visual_runner_module():
    pytest_configuration = (ROOT / "pytest.ini").read_text(encoding="utf-8")

    assert "python_files = test_*.py" in pytest_configuration
    assert re.search(r"^norecursedirs\s*=.*\bdist\b", pytest_configuration, re.MULTILINE)


def _synthetic_completeness_check(
    tmp_path: Path,
    findings: tuple[str, ...] = (),
):
    authority = tmp_path / "synthetic-completeness-authority"
    authority.mkdir(exist_ok=True)
    state = authority / "findings.json"
    state.write_text(json.dumps({"findings": list(findings)}), encoding="utf-8")
    original = state.read_bytes()
    calls: list[Path] = []

    def check() -> list[str]:
        calls.append(authority)
        payload = json.loads(state.read_text(encoding="utf-8"))
        return [str(value) for value in payload["findings"]]

    return check, authority, state, original, calls


def _release_notes_module():
    path = TOOLS / "Test-ReleaseNotes.py"
    spec = importlib.util.spec_from_file_location("tag_manager_release_notes_check", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_public_creation_runtime_imports_are_allowlisted():
    """An exported runtime must include every directly imported local module."""
    import ast

    files = set(load_manifest(TOOLS / "public-source-manifest.json")["files"])
    sources = sorted(path for path in files if path.endswith(".py")
                     and path.startswith(("core/", "qt_app/")))
    missing = set()
    for source in sources:
        tree = ast.parse((ROOT / source).read_text(encoding="utf-8"), filename=source)
        package = Path(source).parent.parts
        for node in ast.walk(tree):
            modules = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                prefix = ".".join(package[:len(package) - node.level + 1]) if node.level else ""
                module = ".".join(part for part in (prefix, node.module) if part)
                modules = [module] + [f"{module}.{alias.name}" for alias in node.names]
            for module in modules:
                parts = module.split(".")
                if parts[0] not in {"core", "qt_app"}:
                    continue
                path = "/".join(parts) + ".py"
                if path == "qt_app/knowledge_promotion_dialog.py":
                    # This guarded maintainer-only action is absent by design.
                    continue
                if parts[-1].isupper():
                    # A `from core import CONSTANT` is an attribute, not a module.
                    continue
                if (ROOT / path).is_file() and path not in files:
                    missing.add((source, path))
    assert not missing, f"Runtime imports missing from the public-source manifest: {sorted(missing)}"


def test_public_help_guides_load_without_private_maintainer_files(tmp_path):
    """The shell's shared guides must survive a source export on their own."""
    files = set(load_manifest(TOOLS / "public-source-manifest.json")["files"])
    assert {"qt_app/help_content.py", "tools/help_visual.py"} <= files
    assert "docs/HELP_MAINTENANCE.md" not in files
    isolated = tmp_path / "help_content.py"
    isolated.write_bytes((ROOT / "qt_app/help_content.py").read_bytes())
    result = subprocess.run(
        [sys.executable, "-I", "-c",
         "import runpy,sys; data=runpy.run_path(sys.argv[1]); "
         "assert set(data['WORKSPACE_HELP']) == "
         "{'dashboard','ingest','dataset','review','automation','knowledge','setup','generate','training'}; "
         "assert all(data['workspace_help'](key).strip() for key in data['WORKSPACE_HELP']); "
         "assert all(data['section_help'](key).strip() for key in data['SECTION_HELP'])",
         str(isolated)],
        cwd=tmp_path, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_public_allowlist_is_explicit_and_excludes_private_maintainer_state():
    manifest = load_manifest(TOOLS / "public-source-manifest.json")
    files = set(manifest["files"])
    assert ".gitattributes" in files
    assert not files.intersection(PRIVATE_EXACT_PATHS)
    assert "core/default_sync.py" in files
    assert {
        "core/command_search.py", "qt_app/command_bar.py",
        "qt_app/command_icons.py", "qt_app/secondary_workspace_commands.py",
        "qt_app/workspace_commands.py",
    } <= files
    assert "core/character_projection_storage.py" in files
    assert "core/release_notes.py" in files
    assert {"core/consumer_policies.py","core/consumer_policy_search.py"} <= files
    assert {"core/image_workflow_state.py","core/library_move_plan.py","core/typed_boundary.py"} <= files
    assert {
        "core/automation_templates.py",
        "core/confirmed_tag_identity.py",
        "core/default_relationship_compiler.py",
        "core/evidence_query.py",
        "core/fact_expansion_policy.py",
        "core/image_contexts.py",
        "core/image_fact_decisions.py",
        "core/image_knowledge_health.py",
        "core/image_tag_removal.py",
        "core/preparation_workflow.py",
        "core/projection_rule_repair.py",
    } <= files
    assert {
        "qt_app/ai_evaluation_dialog.py",
        "qt_app/image_tag_removal_dialog.py",
        "qt_app/joy_quality_dialog.py",
        "qt_app/preparation_controls.py",
    } <= files
    assert {
        "core/ai_evaluation.py",
        "docs/AI_BASELINE_EVALUATION.md",
        "tests/test_ai_evaluation.py",
    } <= files
    assert {"WINDOWS_PREREQUISITES.md","tools/Install-WindowsPrerequisite.ps1","tools/Test-WindowsPrerequisites.ps1"} <= files
    assert f"docs/releases/v{VERSION}.md" in files
    audit_files = {
        str(path.relative_to(ROOT)).replace("\\", "/")
        for path in (TOOLS / "tag-semantic-audits").glob("*.json")
    }
    assert audit_files <= files
    assert "core/knowledge_promotion.py" not in files
    assert "qt_app/knowledge_promotion_dialog.py" not in files
    assert "data/defaults/promotion_manifest.json" not in files
    assert "data/defaults/promotion_exclusions.json" not in files
    assert "data/defaults/tag_appearance.json" in files
    assert "data/defaults/consumer_policies.json" in files
    assert {
        "tools/audit_relationship_authority.py",
        "tools/relationship-authority-matrix.json",
        "tests/test_relationship_authority_matrix.py",
    } <= files
    assert "docs/ROADMAP.md" not in files
    assert "AGENTS.md" not in files
    assert "tools/Review-KnowledgePromotion.py" not in files
    assert files.intersection(PUBLIC_GITHUB_PATHS)==PUBLIC_GITHUB_PATHS
    assert not any(value.startswith(".github/") and value not in PUBLIC_GITHUB_PATHS for value in files)


def test_public_github_checks_cover_tests_security_and_dependency_updates():
    ci=(ROOT/".github/workflows/ci.yml").read_text(encoding="utf-8")
    codeql=(ROOT/".github/workflows/codeql.yml").read_text(encoding="utf-8")
    dependabot=(ROOT/".github/dependabot.yml").read_text(encoding="utf-8")

    assert "windows-latest" in ci and 'python-version: "3.13.15"' in ci
    assert "python tools/test_suites.py run full" in ci
    assert "Audit-PublicComponents.py --root . --release" in ci
    assert "Test-PublicSource.py . --allow-git-metadata" in ci
    assert "bug_backlog_status.py" not in ci
    manifest_files=set(load_manifest(TOOLS / "public-source-manifest.json")["files"])
    local_commands=re.findall(r"(?m)^\s*run:\s+python\s+tools/([^\s]+)",ci)
    assert local_commands
    assert {f"tools/{command}" for command in local_commands} <= manifest_files
    assert "tools/test_suites.py" in manifest_files
    assert "github/codeql-action/init@v4" in codeql
    assert "github/codeql-action/analyze@v4" in codeql
    assert "package-ecosystem: pip" in dependabot
    assert "package-ecosystem: github-actions" in dependabot


def test_public_checkout_audit_ignores_only_current_git_metadata(tmp_path):
    payload=b"reviewed public file\n"
    (tmp_path/"allowed.txt").write_bytes(payload)
    (tmp_path/".git").mkdir()
    (tmp_path/".git/config").write_text("[core]\n",encoding="utf-8")
    (tmp_path/"public-source.json").write_text(json.dumps({
        "manifest_excludes_self":True,
        "files":{
            "allowed.txt":{
                "size_bytes":len(payload),
                "sha256":hashlib.sha256(payload).hexdigest(),
            },
        },
    }),encoding="utf-8")

    assert any(".git" in finding for finding in scan_public_tree(tmp_path))
    assert any(".git" in finding for finding in verify_public_inventory(tmp_path))
    assert not scan_public_tree(tmp_path,allow_git_metadata=True)
    assert not verify_public_inventory(tmp_path,allow_git_metadata=True)


def test_hash_locked_public_inputs_keep_lf_bytes_across_checkouts():
    attributes = {
        line.strip()
        for line in (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }
    assert {
        "/requirements-runtime.lock text eol=lf",
        "/tools/runtime-pins.json text eol=lf",
        "/LICENSE text eol=lf",
        "/licenses/*.txt text eol=lf",
        "/assets/brand/*.svg text eol=lf",
        "/integrations/swarmui/CollectiGenReadOnlyInventory/*.cs text eol=lf",
        "/integrations/swarmui/CollectiGenReadOnlyInventory/*.csproj text eol=lf",
    } <= attributes
    for relative in HASH_LOCKED_CHECKOUT_INPUTS:
        assert b"\r\n" not in (ROOT / relative).read_bytes(), relative
    for source in (ROOT / "assets" / "brand").glob("*.svg"):
        assert b"\r\n" not in source.read_bytes(), source.name
    companion = ROOT / "integrations" / "swarmui" / "CollectiGenReadOnlyInventory"
    for pattern in ("*.cs", "*.csproj"):
        for source in companion.glob(pattern):
            assert b"\r\n" not in source.read_bytes(), source.name


def test_public_export_uses_reviewed_committed_defaults_and_is_deterministic(tmp_path):
    manifest_path = TOOLS / "public-source-manifest.json"
    manifest = load_manifest(manifest_path)
    has_private_history = (ROOT / ".git").is_dir()
    defaults_reader = _git_reader(ROOT, "HEAD") if has_private_history else _tree_reader(ROOT)
    prepared, diff, digest = prepare_files(
        manifest,
        _tree_reader(ROOT),
        defaults_reader,
        WORKING_TREE_REVIEWED_DEFAULTS,
    )
    assert diff["schema_version"] == 1
    assert len(digest) == 64
    assert b"reviewed_at" not in prepared["data/defaults/promoted_tags.json"]
    assert "data/defaults/promotion_manifest.json" not in prepared
    assert "data/defaults/promotion_exclusions.json" not in prepared
    trust = json.loads(prepared["data/defaults/release-trust.json"])
    assert [key["key_id"] for key in trust["keys"]] == ["tag-manager-release-2026"]
    assert not validate_default_references(prepared, manifest)
    broken = dict(prepared)
    for filename in (
        "foundation_tags.json", "community_tags.json", "promoted_tags.json",
    ):
        relative = f"data/defaults/{filename}"
        payload = json.loads(broken[relative])
        payload["tags"] = [
            item
            for item in payload.get("tags", ())
            if item.get("id") != "baggy_clothes"
        ]
        broken[relative] = json.dumps(payload).encode("utf-8")
    assert (
        "tag redirect baggy references missing tag baggy_clothes"
    ) in validate_default_references(broken, manifest)
    completeness_check, authority, state, original, calls = (
        _synthetic_completeness_check(tmp_path)
    )

    first = tmp_path / "first"
    second = tmp_path / "second"
    first_manifest = build_public_source(
        ROOT,
        first,
        manifest_path,
        digest,
        completeness_check=completeness_check,
        working_tree=True,
        reviewed_defaults_ref="HEAD" if has_private_history else None,
        working_tree_reviewed_defaults={value.replace("/", "\\") for value in WORKING_TREE_REVIEWED_DEFAULTS},
    )
    assert first_manifest["working_tree_reviewed_defaults"] == sorted(
        WORKING_TREE_REVIEWED_DEFAULTS, key=str.casefold,
    )
    build_public_source(
        ROOT,
        second,
        manifest_path,
        digest,
        completeness_check=completeness_check,
        working_tree=True,
        reviewed_defaults_ref="HEAD" if has_private_history else None,
        working_tree_reviewed_defaults=WORKING_TREE_REVIEWED_DEFAULTS,
    )
    first_files = {
        path.relative_to(first).as_posix(): path.read_bytes()
        for path in first.rglob("*")
        if path.is_file()
    }
    second_files = {
        path.relative_to(second).as_posix(): path.read_bytes()
        for path in second.rglob("*")
        if path.is_file()
    }
    assert first_files == second_files
    assert calls == [authority, authority]
    assert state.read_bytes() == original
    imported = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            "-c",
            (
                "import sys; sys.path.insert(0, sys.argv[1]); "
                "import core; import qt_app.main_window; "
                "import core.collection_rules; import qt_app.swarm_model_paths_dialog; "
                "import qt_app.swarm_configuration_backup_dialog"
            ),
            str(first),
        ],
        capture_output=True,
        text=True,
    )
    assert imported.returncode == 0, imported.stderr or imported.stdout
    assert not scan_public_tree(first)
    assert not verify_public_inventory(first)
    assert not (first / ".git").exists()
    source_manifest=json.loads((first/"public-source.json").read_text(encoding="utf-8"))
    assert source_manifest["manifest_excludes_self"] is True
    assert "reviewed-defaults.diff.json" in source_manifest["files"]
    extra=first/"unexpected.txt"; extra.write_text("unexpected",encoding="utf-8")
    assert verify_public_inventory(first)==["unlisted exported file: unexpected.txt"]


def test_public_export_refuses_unreviewed_default_digest(tmp_path):
    has_private_history = (ROOT / ".git").is_dir()
    completeness_check, _, _, _, _ = _synthetic_completeness_check(tmp_path)
    with pytest.raises(PublicSourceError, match="approval digest"):
        build_public_source(
            ROOT,
            tmp_path / "export",
            TOOLS / "public-source-manifest.json",
            "0" * 64,
            completeness_check=completeness_check,
            working_tree=True,
            reviewed_defaults_ref="HEAD" if has_private_history else None,
            working_tree_reviewed_defaults=WORKING_TREE_REVIEWED_DEFAULTS,
        )


def test_public_export_rejects_unreviewed_working_tree_override(tmp_path):
    completeness_check, _, _, _, _ = _synthetic_completeness_check(tmp_path)
    with pytest.raises(PublicSourceError, match="not reviewed defaults"):
        build_public_source(
            ROOT,
            tmp_path / "export",
            TOOLS / "public-source-manifest.json",
            "0" * 64,
            completeness_check=completeness_check,
            working_tree=True,
            reviewed_defaults_ref="HEAD" if (ROOT / ".git").is_dir() else None,
            working_tree_reviewed_defaults={"version.py"},
        )


def test_routine_pytest_cannot_start_live_private_completeness_audit():
    with pytest.raises(PublicSourceError, match="Routine pytest cannot audit"):
        audit_private_distribution_completeness(ROOT)


def test_routine_pytest_profile_paths_exclude_live_user_and_cache_authority():
    assert os.environ["TAG_MANAGER_PYTEST"] == "1"
    assert Path(os.environ["TAG_MANAGER_PYTEST_USER_DATA_DIR"]).resolve() != (
        ROOT / "data" / "user"
    ).resolve()
    assert Path(os.environ["TAG_MANAGER_PYTEST_CACHE_DIR"]).resolve() != (
        ROOT / "data" / "cache"
    ).resolve()


def test_private_maintainer_preflight_refuses_a_pytest_subprocess():
    preflight = TOOLS / "Review-KnowledgePromotion.py"
    if not preflight.is_file():
        pytest.skip("Private maintainer preflight is intentionally absent from public source.")
    result = subprocess.run(
        [sys.executable, "-B", str(preflight), "--check-distribution-ready"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env=os.environ.copy(),
    )

    assert result.returncode == 2
    assert "Routine pytest cannot audit" in result.stderr


def test_explicit_completeness_audit_accepts_only_the_injected_synthetic_root(tmp_path):
    synthetic_root = tmp_path / "synthetic-maintainer-root"
    seen: list[Path] = []

    class SyntheticService:
        def __init__(self, root: Path):
            seen.append(root)

        def distribution_findings(self) -> list[str]:
            return ["synthetic difference"]

    assert audit_private_distribution_completeness(
        synthetic_root,
        service_factory=SyntheticService,
    ) == ["synthetic difference"]
    assert seen == [synthetic_root.resolve()]


def test_public_export_holds_synthetic_completeness_difference_without_writing(tmp_path):
    completeness_check, _, state, original, _ = _synthetic_completeness_check(
        tmp_path,
        ("synthetic difference",),
    )
    output = tmp_path / "export"

    with pytest.raises(PublicSourceError, match="synthetic difference"):
        build_public_source(
            ROOT,
            output,
            TOOLS / "public-source-manifest.json",
            "0" * 64,
            completeness_check=completeness_check,
            working_tree=True,
            reviewed_defaults_ref="HEAD" if (ROOT / ".git").is_dir() else None,
            working_tree_reviewed_defaults=WORKING_TREE_REVIEWED_DEFAULTS,
        )

    assert not output.exists()
    assert state.read_bytes() == original


def test_maintainer_cli_keeps_the_explicit_completeness_failure_gate(tmp_path, monkeypatch):
    seen: list[Path] = []

    def synthetic_release_audit(root: Path) -> list[str]:
        seen.append(root)
        return ["synthetic release difference"]

    monkeypatch.setattr(
        public_source_module,
        "audit_private_distribution_completeness",
        synthetic_release_audit,
    )
    output = tmp_path / "export"

    with pytest.raises(PublicSourceError, match="synthetic release difference"):
        public_source_module.main([
            "--repository", str(ROOT),
            "--manifest", str(TOOLS / "public-source-manifest.json"),
            "--output", str(output),
            "--working-tree",
            "--approve-defaults-digest", "0" * 64,
        ])

    assert seen == [ROOT.resolve()]
    assert not output.exists()


def test_interrupted_synthetic_completeness_check_writes_nothing(tmp_path):
    completeness_check, _, state, original, _ = _synthetic_completeness_check(tmp_path)
    output = tmp_path / "export"

    def interrupted_check() -> list[str]:
        completeness_check()
        raise RuntimeError("synthetic interruption")

    with pytest.raises(RuntimeError, match="synthetic interruption"):
        build_public_source(
            ROOT,
            output,
            TOOLS / "public-source-manifest.json",
            "0" * 64,
            completeness_check=interrupted_check,
            working_tree=True,
            reviewed_defaults_ref="HEAD" if (ROOT / ".git").is_dir() else None,
            working_tree_reviewed_defaults=WORKING_TREE_REVIEWED_DEFAULTS,
        )

    assert not output.exists()
    assert state.read_bytes() == original


@pytest.mark.parametrize("suffix", [".cs", ".csproj", ".CS"])
def test_companion_source_and_project_files_receive_privacy_scan(tmp_path, suffix):
    target = tmp_path / ("synthetic-companion" + suffix)
    target.write_text("// synthetic fixture: /home/private-fixture\n", encoding="utf-8")
    assert any(row.startswith("Unix home path:") for row in scan_public_tree(tmp_path))
    target.write_text("// source without private data\n", encoding="utf-8")
    assert not scan_public_tree(tmp_path)


def test_reviewed_default_override_is_exactly_scoped():
    manifest = load_manifest(TOOLS / "public-source-manifest.json")
    committed_reader = _tree_reader(ROOT)

    def working_reader(relative: str) -> bytes:
        payload = committed_reader(relative)
        if relative == "data/defaults/release-trust.json":
            value = json.loads(payload)
            value["working_tree_marker"] = True
            return json.dumps(value).encode("utf-8")
        if relative == "data/defaults/automation_rules.json":
            value = json.loads(payload)
            value["unreviewed_marker"] = True
            return json.dumps(value).encode("utf-8")
        return payload

    prepared, _, _ = prepare_files(
        manifest,
        working_reader,
        committed_reader,
        {"data/defaults/release-trust.json"},
    )
    trust = json.loads(prepared["data/defaults/release-trust.json"])
    rules = json.loads(prepared["data/defaults/automation_rules.json"])
    assert trust["working_tree_marker"] is True
    assert "unreviewed_marker" not in rules


def test_portable_package_excludes_private_maintainer_paths():
    build = (TOOLS / "Build-PortablePackage.ps1").read_text(encoding="utf-8")
    verify = (TOOLS / "Test-PortablePackage.ps1").read_text(encoding="utf-8")
    for relative in (
        "core\\knowledge_promotion.py",
        "qt_app\\knowledge_promotion_dialog.py",
        "data\\defaults\\promotion_exclusions.json",
        "data\\defaults\\promotion_manifest.json",
    ):
        assert relative in build
        assert relative in verify
    assert "--check-distribution-ready" in build
    pages = (ROOT / "qt_app" / "pages.py").read_text(encoding="utf-8")
    assert "Review release data" not in pages
    assert "promote_knowledge" not in pages
    assert "Run validation" not in pages
    assert "run_tests" not in pages
    assert 'QGroupBox("Application Updates")' in pages
    assert 'QGroupBox("Knowledge Packs")' not in pages
    assert 'QGroupBox("Maintenance")' not in pages
    assert '"AI Configuration"' in pages
    automation = (ROOT / "qt_app" / "automation_page.py").read_text(encoding="utf-8")
    assert 'self.value_sections.addTab(packs,"Knowledge Packs")' in automation
    assert '"Export Knowledge Pack…"' in automation
    assert '"Import Knowledge Pack…"' in automation
    assert "Images and built-in knowledge are not included" in automation
    main=(ROOT/"qt_app"/"main_window.py").read_text(encoding="utf-8")
    assert "What's New in {PRODUCT_NAME}" in main
    assert "Knowledge version" in main
    assert 'addMenu("Go")' not in main
    for relative in ("ingest_page.py","dataset_page.py","review_page.py","knowledge_page.py","automation_page.py","pages.py"):
        page=(ROOT/"qt_app"/relative).read_text(encoding="utf-8")
        assert 'add_action("Help"' not in page
        assert 'QPushButton("Help")' not in page


def test_release_notes_have_one_normalized_body(tmp_path):
    module = _release_notes_module()
    canonical = tmp_path / "v1.2.3.md"
    manifest = tmp_path / "tag-manager-release.json"
    draft = tmp_path / "draft.md"
    canonical.write_bytes(b"# CollectiGen 1.2.3\r\n\r\nRelease notes.\r\n")
    manifest.write_text(
        json.dumps({"version": "1.2.3", "release_notes": "# CollectiGen 1.2.3\n\nRelease notes.\n"}),
        encoding="utf-8",
    )
    draft.write_text("# CollectiGen 1.2.3\n\nRelease notes.\n", encoding="utf-8")
    module.verify_release_notes(canonical, manifest, draft)
    draft.write_text("Different notes.\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Draft GitHub Release body"):
        module.verify_release_notes(canonical, manifest, draft)


@pytest.mark.parametrize('case', ['exact', 'changed', 'other_path', 'other_line'])
def test_upstream_example_provenance_is_bound_to_bytes_path_rule_and_line(tmp_path, monkeypatch, case):
    relative = 'tools/trainer-sources/synthetic/example.py'
    raw = b"# generated upstream fixture\nexample = '/home/synthetic-example'\npassword = 'synthetic_long_value'\n"
    pinned = raw
    if case == 'changed':
        raw += b"another = '/home/new-private-location'\n"
    if case == 'other_line':
        raw = b'# new line\n' + raw
        pinned = raw  # Even a reviewed hash does not waive the exact location.
    monkeypatch.setattr(public_source_module, 'REVIEWED_UPSTREAM_MATCHES', {
        relative: (hashlib.sha256(pinned).hexdigest(), frozenset({('Unix home path', 2)})),
    })
    if case == 'other_path':
        relative = 'tools/trainer-sources/synthetic/another.py'
    target = tmp_path / relative
    target.parent.mkdir(parents=True)
    target.write_bytes(raw)
    findings = scan_public_tree(tmp_path)
    assert any(row.startswith('likely credential:') for row in findings)
    assert any(row.startswith('Unix home path:') for row in findings) is (case != 'exact')
    assert any(row.startswith('stale upstream provenance:') for row in findings) is (case == 'changed')
