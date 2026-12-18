from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.test_suites import (
    ROOT,
    SUITES,
    canonical_test_modules,
    is_public_source_tree,
    main,
    normalize_requested_paths,
    plan_for_paths,
    pytest_command,
    suite_test_modules,
    suite_modules_from_inventory,
    validate_suite_manifest,
)


def test_manifest_validation_discovers_canonical_modules_once(monkeypatch):
    from tools import test_suites
    original=test_suites.canonical_test_modules
    calls=[]
    def observe(root=ROOT):
        calls.append(root)
        return original(root)
    monkeypatch.setattr(test_suites,'canonical_test_modules',observe)
    assert test_suites.validate_suite_manifest()==()
    assert calls==[ROOT]


def test_pure_domain_selection_preserves_exact_modules_and_deduplicates():
    modules=['tests/test_public_source.py','tests/test_acceptance_runner.py','tests/test_acceptance_runner.py']
    assert suite_modules_from_inventory('acceptance-harness',modules)==('tests/test_acceptance_runner.py',)
    assert suite_modules_from_inventory('full',modules)==tuple(sorted(set(modules)))
    with pytest.raises(ValueError,match='Unknown test suite'):
        suite_modules_from_inventory('unknown',modules)


@pytest.mark.parametrize(("source", "suite", "module"), [
    ("suite_core/manager/selected_package_launch.py", "suite-component-lifecycle",
     "tests/test_manager_selected_package_launch.py"),
    ("suite_core/manager/host_contracts.py", "suite-component-lifecycle",
     "tests/test_manager_selected_package_launch.py"),
    ("suite_core/inventory_view.py", "suite-inventory", "tests/test_suite_inventory_view.py"),
    ("suite_core/inventory_version.py", "suite-inventory", "tests/test_suite_inventory_view.py"),
    ("suite_core/registry/status_view.py", "suite-inventory", "tests/test_suite_inventory_view.py"),
    ("suite_core/backend_contracts.py", "suite-inventory", "tests/test_suite_inventory_view.py"),
    ("suite_core/backend_contracts.py", "suite-component-lifecycle",
     "tests/test_manager_selected_package_launch.py"),
    ("core/image_record.py", "history-versions", "tests/test_image_record_integrity.py"),
    ("core/annotation.py", "history-versions", "tests/test_image_record_integrity.py"),
])
def test_source_impact_selects_retained_regressions(tmp_path, source, suite, module):
    # Exercise the routing even in the public export, which omits these tests.
    test_path = tmp_path / module
    test_path.parent.mkdir()
    test_path.touch()

    plan = plan_for_paths([source], root=tmp_path)

    assert plan["unknown_paths"] == []
    assert suite in plan["suites"]
    assert plan["direct_tests"] == []
    assert plan["test_modules"] == [module]


def test_every_canonical_test_module_belongs_to_a_named_domain_suite():
    assert validate_suite_manifest() == ()
    if is_public_source_tree():
        assert "test_core.py" not in canonical_test_modules()
    else:
        assert "test_core.py" in canonical_test_modules()
        assert "test_core.py" in suite_test_modules("core-smoke")
        assert all(suite_test_modules(name) for name in SUITES)
    assert "tests/test_test_suites.py" in canonical_test_modules()


def test_public_source_profile_allows_private_only_patterns_but_covers_present_modules(tmp_path):
    tests = tmp_path / "tests"
    tests.mkdir()
    public_test = tests / "test_test_suites.py"
    public_test.write_text("", encoding="utf-8")
    default_diff = tmp_path / "reviewed-defaults.diff.json"
    default_diff.write_text("{}", encoding="utf-8")
    marker = tmp_path / "public-source.json"

    marker.write_text("{}", encoding="utf-8")
    assert not is_public_source_tree(tmp_path)

    marker.write_text(
        json.dumps({
            "schema_version": 1,
            "allowlisted_source_file_count": 1,
            "source_ref": "working-tree",
            "reviewed_defaults_ref": "HEAD",
            "working_tree_reviewed_defaults": [],
            "fresh_history_required": True,
            "manifest_excludes_self": True,
            "reviewed_defaults_digest": "0" * 64,
            "files": {
                "reviewed-defaults.diff.json": {
                    "sha256": "1" * 64,
                    "size_bytes": default_diff.stat().st_size,
                },
                "tests/test_test_suites.py": {
                    "sha256": "2" * 64,
                    "size_bytes": public_test.stat().st_size,
                },
            },
        }),
        encoding="utf-8",
    )

    assert is_public_source_tree(tmp_path)
    assert validate_suite_manifest(tmp_path) == ()

    (tests / "test_unmapped_public_boundary.py").write_text("", encoding="utf-8")
    assert validate_suite_manifest(tmp_path) == (
        "Canonical test module is not assigned to a domain suite: "
        "tests/test_unmapped_public_boundary.py",
    )

    marker.write_text("{not-json", encoding="utf-8")
    assert not is_public_source_tree(tmp_path)


def test_setup_ai_plan_is_focused_and_retains_checkpoint_gate():
    plan = plan_for_paths(
        ["qt_app/pages.py", "core/settings.py", "core/ai_interrogation.py"]
    )

    assert plan["suites"] == [
        "core-smoke",
        "history-versions",
        "settings-startup",
        "setup-ai",
        "shell-ui",
    ]
    assert (
        "tests/test_setup_polish.py" in plan["test_modules"]
    ) == (ROOT / "tests" / "test_setup_polish.py").is_file()
    assert "tests/test_florence_caption.py" in plan["test_modules"]
    assert "tests/test_public_source.py" not in plan["test_modules"]
    assert plan["visual_scopes"] == ["--ai-tabs"]
    assert plan["full_at_checkpoint"] is True
    assert plan["unknown_paths"] == []


def test_source_launcher_and_setup_map_to_runtime_contract_checks():
    plan = plan_for_paths(["Start_CollectiGen.bat", "tools/Setup-Development.ps1"])
    assert not plan["unknown_paths"]
    assert {"settings-startup", "release"}.issubset(plan["suites"])
    assert "tests/test_portable_runtime.py" in plan["test_modules"]


@pytest.mark.parametrize("path", [
    "core/history_versions.py", "core/image_knowledge_history.py",
    "core/history_legacy.py", "core/history_configuration.py", "core/history_workflow.py",
    "core/image_identity_correction.py",
])
def test_history_services_select_capture_and_recovery_checks(path):
    plan = plan_for_paths([path])
    assert plan["unknown_paths"] == []
    assert "history-versions" in plan["suites"]
    # Core writer mappings still retain their conservative checkpoint gate.
    assert plan["full_at_checkpoint"]
    for test_path in (
        "tests/test_history_versions.py", "tests/test_image_knowledge_history.py",
        "tests/test_history_legacy.py", "tests/test_history_configuration.py", "tests/test_history_workflow.py",
        "tests/test_history_browser.py", "tests/test_history_versions_ui.py", "tests/test_history_editor.py",
        "tests/test_ingest_history.py", "tests/test_dataset_history.py", "tests/test_history_identity_correction.py",
        "tests/test_history_ai_dialogs.py", "tests/test_history_initialization.py", "tests/test_history_automatic_ai.py",
        "tests/test_history_library_refresh.py",
        "tests/test_image_record_integrity.py", "tests/test_image_record_recovery.py",
    ):
        assert (test_path in plan["test_modules"]) == (ROOT / test_path).is_file()


@pytest.mark.parametrize("path", [
    "core/swarm_companion_inventory.py",
    "qt_app/swarm_companion_package_dialog.py",
    "tools/swarm_companion_package_visual.py",
    "integrations/swarmui/CollectiGenReadOnlyInventory/InventoryContract.cs",
    "integrations/swarmui/CollectiGenReadOnlyInventory/CollectiGenReadOnlyInventory.csproj",
    "tests/fixtures/swarm_companion_contract/Program.cs",
    "tools/check_swarm_companion_contract.ps1",
    "tools/qualify_swarm_companion_host.ps1",
    "tools/prepare_swarm_companion_loader.py",
    "core/swarm_recovery_scope.py",
    "tests/fixtures/swarm_companion_host/Program.cs",
])
def test_companion_boundaries_select_runtime_consumer_checks(path):
    plan = plan_for_paths([path])
    assert not plan["unknown_paths"]
    assert "generation" in plan["suites"]
    assert "tests/test_swarm_runtime.py" in plan["test_modules"]
    if (ROOT / "tests/test_swarm_companion_inventory.py").is_file():
        assert "tests/test_swarm_companion_inventory.py" in plan["test_modules"]


def test_changed_test_module_runs_directly_without_expanding_its_domain():
    direct = (
        "tests/test_setup_polish.py"
        if (ROOT / "tests" / "test_setup_polish.py").is_file()
        else "tests/test_test_suites.py"
    )
    plan = plan_for_paths([direct])

    assert plan["suites"] == []
    assert plan["test_modules"] == [direct]
    assert plan["full_at_checkpoint"] is False


def test_visual_harness_maps_to_shell_suite_and_smoke_gate():
    plan = plan_for_paths(["qt_visual_test.py"])

    assert plan["suites"] == ["shell-ui"]
    assert plan["visual_scopes"] == ["smoke"]
    assert plan["unknown_paths"] == []
    assert plan["full_at_checkpoint"] is False


def test_documentation_change_adds_no_pytest_and_unknown_code_requires_full_gate():
    documentation = plan_for_paths(["docs/ROADMAP.md", "CHANGELOG.md"])
    unknown = plan_for_paths(["new_unmapped_boundary.py"])

    assert documentation["test_modules"] == []
    assert documentation["documentation_paths"] == [
        "CHANGELOG.md",
        "docs/ROADMAP.md",
    ]
    assert unknown["unknown_paths"] == ["new_unmapped_boundary.py"]
    assert unknown["full_at_checkpoint"] is True


def test_unknown_executable_path_refuses_focused_execution(capsys):
    assert main(["plan", "new_unmapped_boundary.py", "--run"]) == 2
    assert "Refusing focused execution" in capsys.readouterr().out


def test_requested_paths_must_stay_inside_repository():
    outside = ROOT.parent / "outside-test-suite-boundary.py"
    with pytest.raises(ValueError, match="outside the repository"):
        normalize_requested_paths([str(outside)], ROOT)


def test_pytest_command_uses_current_required_interpreter():
    command = pytest_command(["tests/test_test_suites.py"])

    assert command[1:3] == ["-m", "pytest"]
    assert command[-2:] == ["tests/test_test_suites.py", "-q"]


def test_shipped_knowledge_changes_select_domains_and_release_checks():
    plan = plan_for_paths(['data/defaults/characters.json'])
    assert set(plan['suites']) == {'knowledge-tags', 'knowledge-characters', 'review-safety', 'release'}
    assert not plan['unknown_paths']
    assert plan['full_at_checkpoint']


def test_relative_traversal_is_rejected():
    with pytest.raises(ValueError):
        normalize_requested_paths(['docs/../../outside.md'], ROOT)


def test_root_test_changes_are_direct_checkpoint_inputs():
    plan = plan_for_paths(["test_core.py"])
    assert plan["direct_tests"] == ["test_core.py"]
    assert plan["test_modules"] == ["test_core.py"]
    assert plan["unknown_paths"] == []


def test_owned_checkpoint_requires_scope_before_execution(monkeypatch):
    from tools import test_checkpoint

    monkeypatch.setattr(test_checkpoint, "run", lambda *a, **k: pytest.fail("must not execute"))
    with pytest.raises(ValueError, match="explicit task-owned paths"):
        main(["checkpoint", "--owned-only"])


@pytest.mark.parametrize("owned_only", [False, True])
def test_checkpoint_cli_preserves_explicit_scope_and_mode(monkeypatch, tmp_path, owned_only):
    from tools import test_checkpoint

    report = tmp_path / "report.json"
    report.write_text(json.dumps({"status": "affected_checks_passed"}), encoding="utf-8")
    calls = []

    def run(paths, **kwargs):
        calls.append((paths, kwargs))
        return 0, report

    monkeypatch.setattr(test_checkpoint, "run", run)
    arguments = ["checkpoint", "tests/test_test_suites.py"]
    if owned_only:
        arguments.append("--owned-only")
    assert main(arguments) == 0
    assert calls[0][0] == ["tests/test_test_suites.py"]
    assert calls[0][1]["owned_only"] is owned_only


def test_repository_skill_documents_need_no_application_tests():
    paths = [f".agents/skills/{name}/SKILL.md" for name in
             ("collectigen-verify", "collectigen-ui-review")]
    plan = plan_for_paths(paths)
    assert plan["documentation_paths"] == sorted(paths)
    assert plan["test_modules"] == []
    assert plan["visual_scopes"] == []
    assert plan["unknown_paths"] == []

@pytest.mark.parametrize('path,expected', [
    ('core/trainer_runtime_acquisition.py', {'setup-ai', 'storage-recovery', 'tooling'}),
    ('core/training_workflow.py', {'ingest-dataset', 'review-safety'}),
    ('qt_app/training_execution_setup_dialog.py', {'setup-ai', 'ingest-dataset', 'shell-ui'}),
    ('qt_app/training_workflow_controller.py', {'setup-ai', 'ingest-dataset', 'shell-ui'}),
    ('qt_app/training_restore_dialog.py', {'setup-ai', 'ingest-dataset', 'shell-ui'}),
    ('tools/training_execution_worker.py', {'ingest-dataset', 'tooling'}),
    ('tools/training_execution_readiness_worker.py', {'ingest-dataset', 'tooling'}),
    ('tools/qualify_training_reference.py', {'ingest-dataset', 'tooling'}),
    ('tools/trainer_runtime_profile.json', {'setup-ai', 'storage-recovery', 'tooling'}),
    ('tools/trainer-sources/sd-scripts/sdxl_train_network.py', {'setup-ai', 'storage-recovery', 'tooling'}),
    ('tools/trainer-tokenizers/sdxl/tokenizer/vocab.json', {'setup-ai', 'storage-recovery', 'tooling'}),
    ('tools/training_execution_profile.json', {'ingest-dataset', 'tooling', 'release'}),
    ('tools/training_sdxl_layout.json', {'ingest-dataset', 'tooling', 'release'}),
])
def test_training_completion_boundaries_select_relevant_checks(path, expected):
    plan = plan_for_paths([path])
    assert expected <= set(plan['suites'])
    assert plan['unknown_paths'] == []


def test_protected_video_qualification_tool_maps_without_visual_checks():
    plan = plan_for_paths(["tools/qualify_protected_video.py",
                           "tests/test_protected_video_qualification.py"])
    assert "generation" in plan["suites"]
    assert "tests/test_protected_video_qualification.py" in plan["test_modules"]
    assert plan["direct_tests"] == ["tests/test_protected_video_qualification.py"]
    assert plan["unknown_paths"] == []
    assert plan["visual_scopes"] == []
