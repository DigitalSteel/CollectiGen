"""Actual Training catalog/controller factories in a dedicated generated profile."""
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QVBoxLayout

from core.background_jobs import BackgroundJobManager
from test_training_experiments_merge import adapter_file
from test_training_merge_inspection_ui import capture, wait


ROOT = Path(__file__).resolve().parents[1]


def snapshot(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes()
            for p in folder.rglob("*") if p.is_file()}


@pytest.fixture(scope="module")
def generated_profile():
    evidence = os.environ.get("MERGE_ASSEMBLY_EVIDENCE_DIR")
    if not evidence or ROOT.absolute() != Path(evidence).absolute().parent / "component-tree":
        pytest.skip("Dedicated generated source runner required; no normal profile is inspected")
    from core.paths import USER_DATA_DIR, TRAINING_PLAN_DRAFTS_PATH
    from core.concept_groups import ConceptGroupStore
    user = Path(USER_DATA_DIR).absolute()
    owned = Path(os.environ["TAG_MANAGER_TEST_OWNED_ROOT"]).absolute()
    assert user.is_relative_to(owned) and owned.is_relative_to(Path(evidence).absolute())
    user.mkdir(parents=True, exist_ok=True)
    store = ConceptGroupStore(user / "concept_groups.json")
    group = store.create("Generated Merge source collection", "No image members; Merge inspection is independent of training.",
                         expected_revision=store.snapshot()[1])
    assert group["members"] == []
    return user, Path(TRAINING_PLAN_DRAFTS_PATH), group


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_original_factories_preserve_saved_profile_and_close_idle(generated_profile, qt_test_scope,
                                                               tmp_path, monkeypatch, theme):
    from core.training_workspace import TrainingWorkspace
    from core.training_setup_resources import SavedTrainingSetupResolver
    from core.training_run_index import TrainingRunIndex
    from qt_app.training_workflow_controller import TrainingWorkflowController, shared_training_workflow
    from qt_app import training_workspace, training_merge_dialog
    from qt_app.modal_feedback import FeedbackEnabledDialog
    from qt_app.theme import apply_theme
    user, draft_path, group = generated_profile
    before = snapshot(user)
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    apply_theme(qt_test_scope.app, theme)
    jobs = BackgroundJobManager()
    shell = FeedbackEnabledDialog()
    shell.state = SimpleNamespace(jobs=jobs)
    page = training_workspace.create_training_page(shell)  # No factory interception.
    shell.training_page = page
    QVBoxLayout(shell).addWidget(page)
    controller = page.controller
    try:
        assert type(page.catalog) is TrainingWorkspace
        assert type(controller) is TrainingWorkflowController
        assert shared_training_workflow(shell.state, shell) is controller
        assert page.catalog.concept_store_path == user / "concept_groups.json"
        assert page.catalog.draft_store_path == draft_path
        assert type(controller.run_index) is TrainingRunIndex
        assert controller.run_index.path == user / "training-runs.json"
        assert type(controller.saved_setup) is SavedTrainingSetupResolver
        assert controller.run_service.run_index is controller.run_index
        qt_test_scope.show(shell, size=(1500, 920))
        wait(qt_test_scope, lambda: page._loaded and page._task is None)
        assert any(page.items.topLevelItem(i).text(0) == group["name"]
                   for i in range(page.items.topLevelItemCount()))
        capture(shell, theme, "stock-00-saved-collection")
        paths = [adapter_file(tmp_path, "generated-left.safetensors"),
                 adapter_file(tmp_path, "generated-right.safetensors", rank=2)]
        models_before = [p.read_bytes() for p in paths]
        # Only file-choice plumbing is adapted; no catalog/controller/job/inspection
        # service or result callback is replaced. The real chooser is retained C evidence.
        monkeypatch.setattr(training_merge_dialog.QFileDialog, "getOpenFileNames",
                            lambda *_a, **_k: ([str(p) for p in paths], ""))
        QTest.mouseClick(page.merge_button, Qt.LeftButton)
        wait(qt_test_scope, lambda: page._merge_dialog is not None)
        dialog = page._merge_dialog
        QTest.mouseClick(dialog.add_button, Qt.LeftButton)
        QTest.mouseClick(dialog.inspect_button, Qt.LeftButton)
        wait(qt_test_scope, lambda: dialog._task is None and dialog._review is not None)
        assert "Input inspection complete" in dialog.status.text()
        assert "unavailable" in dialog.hold.text()
        assert dialog._scope.physically_drained()
        assert controller.open_reviews() == () and not controller.has_active_background_work()
        capture(dialog, theme, "stock-01-real-controller-result")
        QTest.mouseClick(dialog.close_button, Qt.LeftButton)
        wait(qt_test_scope, lambda: page._merge_dialog is None)
        assert page.request_background_shutdown() is False
        assert controller.request_background_shutdown() is False
        assert not page.has_active_background_work() and not controller.has_active_background_work()
        assert shell.close()
        assert snapshot(user) == before
        assert [p.read_bytes() for p in paths] == models_before
        receipt = {"theme": theme, "catalog": type(page.catalog).__name__,
                   "controller": type(controller).__name__, "group_id": group["id"],
                   "profile_authority_unchanged": True, "input_bytes_unchanged": True,
                   "factory_replacements": 0, "training_or_merge_execution": False,
                   "page_and_controller_idle_close": True}
        out = Path(os.environ["MERGE_ASSEMBLY_EVIDENCE_DIR"]) / (theme + "-assembly.json")
        out.write_bytes((json.dumps(receipt, indent=2) + "\n").encode())
    finally:
        if page._merge_dialog is not None:
            page._merge_dialog._stop()
            wait(qt_test_scope, lambda: page._merge_dialog._task is None)
            page._merge_dialog.close()
        page.request_background_shutdown()
        controller.request_background_shutdown()
        jobs.shutdown()
