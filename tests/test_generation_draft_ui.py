"""Draft recovery, close failure and first-image guidance with synthetic state."""
import json
import os
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from core.annotation import GenerationRecord
from core.generation_planning import load_plan
from qt_app import generation_dialog as module
from qt_app.generation_page import GenerationPage
from test_generation_saved_work_ui import ImmediateTask, HangingTask


def test_new_random_seed_retained_and_source_seed_unchanged(qt_test_scope, tmp_path):
    draft = module.GenerationDialog(SimpleNamespace(), storage_root=tmp_path)
    assert draft.plan.seed_choice == "random"
    assert type(draft.plan.request.seed) is int
    seed = draft.plan.request.seed
    draft._refresh_from_plan()
    assert draft.plan.request.seed == seed
    draft.save_to(tmp_path / "explicit.json")
    assert load_plan(tmp_path / "explicit.json").request.seed == seed
    source = module.GenerationDialog(SimpleNamespace(), storage_root=tmp_path,
                                    source_record=GenerationRecord(seed=42))
    assert source.plan.request.seed == 42
    assert source.plan.seed_choice == "same"


def test_image_request_footer_keeps_next_step_and_draft_recovery_visible(
        qt_test_scope, tmp_path, monkeypatch):
    draft = qt_test_scope.show(module.GenerationDialog(SimpleNamespace(), storage_root=tmp_path))
    try:
        assert draft.next_step_button.isVisible()
        assert not draft.submit_button.isVisible()
        assert not draft.save_button.isVisible()
        assert not draft.load_button.isVisible()
        assert not draft.export_button.isVisible()
        QTest.mouseClick(draft.more_draft_actions_button, Qt.LeftButton)
        assert all(button.isVisible() for button in (
            draft.save_button, draft.load_button, draft.export_button))
        QTest.mouseClick(draft.more_draft_actions_button, Qt.LeftButton)
        draft.positive.setPlainText("a synthetic blue sculpture")
        assert draft.save_button.isVisible()
        assert not draft.export_button.isVisible()
        draft._draft_save_error = True
        draft._update_actions()
        assert draft.save_button.isVisible()
        draft.prepared = {"valid": True, "request": {"synthetic": True}}
        draft.safety_ack.setChecked(False)
        draft._update_actions()
        assert draft.submit_button.isVisible() and not draft.submit_button.isEnabled()
        assert draft.next_step_button.isVisible()
        draft.tabs.setCurrentIndex(draft._results_tab_index)
        assert draft.draft_status.isVisible() and draft.save_button.isVisible()
        assert not draft.more_draft_actions_button.isVisible() and not draft.submit_button.isVisible()
        draft.tabs.setCurrentIndex(0)
        monkeypatch.setattr(draft, "_execution_active", lambda: True)
        draft._update_draft_action_presentation()
        assert not draft.submit_button.isVisible() and draft.next_step_button.isVisible()
    finally:
        draft._draft_save_error = False
        draft._draft_saved_digest = draft.plan.digest
        draft.close()


def test_image_origin_without_recorded_seed_starts_with_replayable_random_choice(
    qt_test_scope, tmp_path,
):
    identity = {"collection": [{"image_sha256": "a" * 64,
                                "knowledge_sha256": None}]}
    for source_record in (None, GenerationRecord()):
        draft = module.GenerationDialog(
            SimpleNamespace(), storage_root=tmp_path,
            source_record=source_record, source_identity=identity,
        )
        assert draft.plan.seed_choice == "random"
        assert draft.seed_mode.currentData() == "random"
        assert type(draft.plan.request.seed) is int
        seed = draft.plan.request.seed
        assert 0 <= seed < 2**63
        draft._refresh_from_plan()
        assert draft.plan.request.seed == seed
        path = tmp_path / f"image-origin-{source_record is not None}.json"
        draft.save_to(path)
        loaded = load_plan(path)
        assert loaded.request.seed == seed and loaded.seed_choice == "random"
        rerolled = loaded.choose_seed("random")
        assert rerolled.request.seed != seed
        if source_record is not None:
            assert draft.plan.source.seed is None


def test_close_publishes_recoverable_draft_before_removing_workspace(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    page = GenerationPage()
    draft = module.GenerationDialog(SimpleNamespace(), storage_root=tmp_path)
    page.add_workspace(draft)
    draft.positive.setPlainText("synthetic recovery prompt")
    path = draft._draft_path
    draft.reject()
    assert page.draft_choice.count() == 0
    assert load_plan(path).request.positive_prompt == "synthetic recovery prompt"
    reopened = module.GenerationDialog(SimpleNamespace(), storage_root=tmp_path)
    reopened.load_from(path)
    assert reopened.prepared is None and reopened.adapter is None
    assert reopened.plan.request.positive_prompt == "synthetic recovery prompt"


def test_save_failure_keeps_draft_and_cancel_keeps_invalid_edits(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    draft = module.GenerationDialog(SimpleNamespace(), storage_root=tmp_path)
    draft.goal.setText("Keep this work")
    def fail(*_args): raise OSError("Synthetic storage unavailable")
    monkeypatch.setattr(draft, "_save_path", fail)
    draft.reject()
    assert not draft._closed and not draft._draft_close_pending
    assert draft.plan.goal == "Keep this work"
    monkeypatch.setattr(module.QMessageBox, "warning", lambda *_args: QMessageBox.Cancel)
    draft.seed.setText("unfinished")
    draft.reject()
    assert not draft._closed and draft.seed.text() == "unfinished"
    monkeypatch.setattr(module.QMessageBox, "warning", lambda *_args: QMessageBox.Discard)
    draft.reject()
    assert draft._closed


def test_app_close_retries_only_its_own_completed_draft_save(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", HangingTask)
    page = GenerationPage()
    draft = module.GenerationDialog(SimpleNamespace(), storage_root=tmp_path)
    page.add_workspace(draft)
    signals = []
    page.draft_save_finished.connect(lambda: signals.append(True))
    draft.draft_save_finished.emit()
    assert not signals
    draft.goal.setText("Resume tomorrow")
    assert not page.confirm_draft_loss()
    assert page._draft_close_pending
    task = draft._pending["autosave"][0]
    task.signals.complete.emit(task.work(None))
    assert signals == [True] and page.confirm_draft_loss()


def test_output_blocker_routes_to_final_dimensions(qt_test_scope, tmp_path, monkeypatch):
    capture_root = os.environ.get("COLLECTIGEN_OUTPUT_FOCUS_CAPTURE_DIR")
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        theme = os.environ.get("COLLECTIGEN_OUTPUT_FOCUS_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(qt_test_scope.app, theme, False)
        visual.OUTPUT = claim_output_directory(Path(capture_root))
    draft = qt_test_scope.show(module.GenerationDialog(SimpleNamespace(), storage_root=tmp_path))
    try:
        draft.resize(1693, 850)
        draft.positive.setPlainText("a synthetic detailed sculpture")
        draft.model.setText("synthetic model")
        draft.final_width.setValue(4096)
        draft.final_height.setValue(4096)
        assert draft._output_followup_blocker()
        QTest.mouseClick(draft.next_step_button, Qt.LeftButton)
        assert draft.tabs.currentIndex() == 0
        assert draft.output_customization.isChecked()
        assert draft.final_width.isVisible()
        assert draft.focusWidget() is draft.final_width
        QTest.qWait(20)
        request_scroll = draft.tabs.currentWidget()
        field_y = draft.final_width.mapTo(request_scroll.viewport(), QPoint()).y()
        assert 0 <= field_y < request_scroll.viewport().height()
        assert not draft.prepare_button.isEnabled()
        if capture_root:
            report = visual.capture(qt_test_scope.app, draft,
                                    "01_revealed_final_size", 1693, 850)
            assert not report["issues"]
            (Path(capture_root) / "report.json").write_text(
                json.dumps({"captures": [report]}, indent=2), encoding="utf-8")
    finally:
        monkeypatch.setattr(draft, "confirm_draft_loss", lambda **_kwargs: True)
        draft.reject()


def test_untouched_source_draft_is_saved_on_close(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    draft = module.GenerationDialog(SimpleNamespace(), storage_root=tmp_path,
        source_record=GenerationRecord(seed=42, positive_prompt="Retained source prompt"))
    path = draft._draft_path
    draft.reject()
    assert draft._closed
    assert load_plan(path).source.positive_prompt == "Retained source prompt"


def test_partial_output_size_requires_choice_and_shutdown_suppresses_picker(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", HangingTask)
    draft = module.GenerationDialog(SimpleNamespace(), storage_root=tmp_path)
    draft.final_width.setValue(2048)
    assert "both final width" in draft._output_followup_blocker()
    assert not draft.prepare_button.isEnabled()
    monkeypatch.setattr(module.QMessageBox, "warning", lambda *_args: QMessageBox.Cancel)
    assert not draft.confirm_draft_loss()
    assert not draft._closed and draft.final_width.value() == 2048
    draft.final_height.setValue(2048)
    called = []
    assert not draft.confirm_draft_loss(after_saved=lambda: called.append("picker"))
    task = draft._pending["autosave"][0]
    draft.request_background_shutdown()
    task.signals.complete.emit(task.work(None))
    assert not called and not draft.has_active_background_work()
    assert not draft._draft_close_pending and draft._draft_after_save is None
    assert load_plan(draft._draft_path).target_context["output_goal"]["final_width"] == 2048


def test_saved_remix_reconnects_only_exact_source_and_keeps_request(qt_test_scope, tmp_path, monkeypatch):
    from PIL import Image
    from qt_app.generation_workflow import _source_identity
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    source = tmp_path / "source.png"
    Image.new("RGB", (64, 64), "blue").save(source)
    raw = source.read_bytes(); identity = _source_identity((source,))
    original = module.GenerationDialog(SimpleNamespace(), storage_root=tmp_path,
        source_identity=identity, source_image_bytes=raw,
        source_image_provider=lambda: {"bytes": raw, "sha256": identity["collection"][0]["image_sha256"]},
        source_current_provider=lambda: identity)
    original.configure_remix(); original.save_to(tmp_path / "remix.json")
    resumed = module.GenerationDialog(SimpleNamespace(), storage_root=tmp_path)
    resumed.load_from(tmp_path / "remix.json")
    before = resumed.plan.to_dict()
    assert resumed.source_image_provider is None
    monkeypatch.setattr(module.QFileDialog, "getOpenFileNames", lambda *_args: ([str(source)], ""))
    resumed.reconnect_sources()
    assert resumed.plan.to_dict() == before
    assert resumed.source_current_provider() == identity
    assert resumed.source_image_provider()["bytes"] == raw
    assert resumed.prepared is None
    Image.new("RGB", (64, 64), "red").save(source)
    resumed.reconnect_sources()
    assert "do not match" in resumed.status.text()
    import pytest
    with pytest.raises(ValueError, match="changed"):
        resumed.source_current_provider()
