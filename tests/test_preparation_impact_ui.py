from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from time import monotonic

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton

from core import AIEvidence, AppSettings, ImageRecord
from core.ai_interrogation import hash_image
from core.preparation_policy_impact import (
    PreparationImpactItem, PreparationPolicyImpact, PreparationPolicyImpactService,
)
from core.preparation_workflow import PreparationOptions
from qt_app.preparation_controls import PreparationControls
from qt_app.preparation_impact_dialog import (
    PreparationImpactContext, PreparationImpactDialog, preparation_impact_context,
)


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def _context(paths, current=lambda: True):
    return PreparationImpactContext(tuple(paths), Mock(), Mock(), current)


def test_one_image_preview_has_one_status_and_keyboard_readable_reason(app, monkeypatch):
    monkeypatch.setattr(PreparationImpactDialog, "_start", lambda self: None)
    paths = (Path("sample.png"),)
    detail = "Read the existing description before choosing how to prepare this image. " * 4
    dialog = PreparationImpactDialog(_context(paths), PreparationOptions())
    dialog.show()
    dialog._ready(PreparationPolicyImpact(paths, (), (
        PreparationImpactItem(paths[0], "review", detail),
    )))
    app.processEvents()

    assert dialog.heading.text() == "Check preparation for 1 image"
    assert dialog.page_label.text() == "1 match • 1 image in scope"
    assert dialog.previous.isHidden() and dialog.next.isHidden()
    assert [label for label in dialog.findChildren(QLabel)
            if label.isVisible() and dialog.status.text() in label.text()] == [dialog.status]
    assert dialog.close_button.text() == "Back to Options"
    feedback_middle = dialog._feedback_button.mapTo(dialog, dialog._feedback_button.rect().center())
    return_middle = dialog.close_button.mapTo(dialog, dialog.close_button.rect().center())
    assert abs(feedback_middle.y() - return_middle.y()) <= 2
    assert dialog.size().width() < dialog.screen().availableGeometry().width()
    assert dialog.size().height() < dialog.screen().availableGeometry().height()
    dialog.rows.setFocus()
    QTest.keyClick(dialog.rows, Qt.Key_Home)
    assert dialog.selected_reason.isVisible() and dialog.selected_reason.isReadOnly()
    assert dialog.selected_reason.toPlainText() == detail
    dialog.close_button.click()
    assert not dialog.isVisible()


@pytest.mark.parametrize("count", (101, 10_000, 20_000))
def test_impact_pages_keep_exact_scope_and_bound_widgets(app, monkeypatch, count):
    monkeypatch.setattr(PreparationImpactDialog, "_start", lambda self: None)
    paths = tuple(Path(f"image-{i:05}.png") for i in range(count))
    context = _context(paths)
    dialog = PreparationImpactDialog(context, PreparationOptions())
    dialog.show()
    report = PreparationPolicyImpact(paths, ("Read current evidence.",), tuple(
        PreparationImpactItem(p, "review", "Keep reviewed facts; open the existing image editor.")
        for p in paths
    ))
    dialog._ready(report)
    app.processEvents()
    assert dialog.rows.topLevelItemCount() == 100
    assert dialog.rows.topLevelItem(0).data(0, Qt.UserRole) == str(paths[0])
    QTest.mouseClick(dialog.next, Qt.LeftButton)
    assert dialog.rows.topLevelItem(0).data(0, Qt.UserRole) == str(paths[100])
    dialog.page = (count - 1) // 100
    dialog._render()
    last_idx = (count - 1) % 100
    assert dialog.rows.topLevelItem(last_idx).data(0, Qt.UserRole) == str(paths[-1])
    if count == 101:
        assert dialog.page_label.text() == "101 of 101 matches • 101 images in scope"
    assert dialog.report.images == paths
    assert not dialog.next.isEnabled()
    dialog.outcome_filter.setCurrentIndex(dialog.outcome_filter.findData("unavailable"))
    assert dialog.rows.topLevelItemCount() == 0
    assert dialog.report.images == paths
    dialog.outcome_filter.setCurrentIndex(0)
    assert dialog.rows.topLevelItemCount() == 100
    QTest.keyClick(dialog.rows, Qt.Key_Return)
    assert dialog.isVisible()
    dialog.reject()


def test_late_changed_or_cancelled_report_is_discarded(app, monkeypatch):
    monkeypatch.setattr(PreparationImpactDialog, "_start", lambda self: None)
    paths = (Path("one.png"),)
    state = {"current": True}
    dialog = PreparationImpactDialog(_context(paths, lambda: state["current"]), PreparationOptions())
    task = Mock()
    dialog._task = task
    state["current"] = False
    report = PreparationPolicyImpact(paths, (), (PreparationImpactItem(paths[0], "eligible", "fill"),))
    dialog._ready(report)
    assert dialog.report is None
    assert "discarded" in dialog.status.text()
    assert dialog.rows.topLevelItemCount() == 0
    dialog.reject()
    state["current"] = True
    dialog._ready(report)
    assert dialog.report is None


def test_scope_drift_blocks_start_without_saving_and_preview_keeps_draft(app, monkeypatch):
    settings = AppSettings()
    settings.save = Mock()
    controls = PreparationControls(settings, inline_options=False)
    controls.set_scope(1, button_text="Prepare Selected (1)", description="one selected image")
    state = {"current": True}
    context = _context((Path("selected.png"),), lambda: state["current"])
    controls.impact_context_provider = lambda: context
    dialog, editor = controls.create_options_dialog()
    editor.suggest_tags.setChecked(False)
    original_options = editor.options()
    observed = []

    def inspect(child):
        observed.append((child.context.images, child.options))
        child.reject()
        return QDialog.Rejected

    monkeypatch.setattr(PreparationImpactDialog, "exec", inspect)
    button = next(b for b in dialog.findChildren(QPushButton) if b.text() == "Preview Impact…")
    button.click()
    assert observed == [(context.images, original_options)]
    assert editor.options() == original_options
    settings.save.assert_not_called()
    state["current"] = False
    start = next(b for b in dialog.findChildren(QPushButton) if b.text() == "Start Preparation")
    start.click()
    assert dialog.result() != QDialog.Accepted
    assert not start.isEnabled()
    settings.save.assert_not_called()
    dialog.reject()
    controls.close()


def test_setup_return_reopens_fresh_scope_with_one_run_choices(app,monkeypatch):
    settings=AppSettings()
    settings.save=Mock()
    controls=PreparationControls(settings,inline_options=False)
    controls.set_scope(1,button_text="Prepare Selected (1)",description="one selected image")
    selected=Path("selected.png")
    scope={"paths":(selected,)}
    controls.impact_context_provider=lambda:_context(scope["paths"])
    options=PreparationOptions(
        read_external_evidence=False,suggest_sdxl_tags=True,
        suggest_plain_language=False,confirm_safe_tags=False,
        prepare_preferred_descriptions=False,skip_ai_value=2,
        skip_ai_unit="hours",force_all_ai=True,confidence_preset="custom",minimum_tag_votes=3,
        count_external_evidence_vote=False,
    )
    controls._submitted_mode="force_all_ai"
    controls.remember_setup_return(options,(selected,),False)
    seen=[]

    def inspect(dialog):
        editor=dialog.findChild(PreparationControls)
        seen.append((dialog.impact_context.images,editor.options(),
                     dialog.create_duplicate_fingerprints.isChecked()))
        return QDialog.Rejected

    monkeypatch.setattr(QDialog,"exec",inspect)
    assert controls.reopen_setup_return()
    assert seen==[((selected,),options,False)]
    assert not controls.reopen_setup_return()
    settings.save.assert_not_called()

    scope["paths"]=(Path("different.png"),)
    controls.remember_setup_return(options,(selected,),False)
    notice=Mock()
    monkeypatch.setattr("qt_app.preparation_controls.QMessageBox.information",notice)
    assert not controls.reopen_setup_return()
    assert len(seen)==1
    assert "changed" in notice.call_args.args[2].lower()
    controls.close()


def test_setup_opens_wd_components_without_an_enabled_model(app):
    from PySide6.QtWidgets import QCheckBox
    from core import WD_EVA02_MODEL
    from qt_app.pages import SetupPage

    checkbox=QCheckBox()
    checkbox.setEnabled(False)
    page=SimpleNamespace(
        settings=AppSettings(enabled_wd_taggers=[]),
        wd_taggers={WD_EVA02_MODEL:checkbox},
        show_section=Mock(),
        dependency_panel=SimpleNamespace(focus_capability=Mock(),refresh=Mock()),
    )
    SetupPage.open_dependencies(page,"wd")
    page.show_section.assert_called_once_with("ai","components")
    assert page.dependency_panel.focus_capability.call_args_list[0].args==(
        "wd",[WD_EVA02_MODEL],
    )


def test_evidence_only_context_does_not_construct_a_captioner(tmp_path, monkeypatch):
    settings=AppSettings()
    page=SimpleNamespace(settings=settings,state=SimpleNamespace(jobs=Mock()),
                         preparation_paths=lambda:[tmp_path/"unread.png"],root=tmp_path)
    factory=Mock(side_effect=AssertionError("No captioner needed"))
    monkeypatch.setattr("qt_app.preparation_impact_dialog.configured_plain_language_backend",factory)
    context=preparation_impact_context(page)
    report=context.service.preview(context.images,PreparationOptions(
        suggest_sdxl_tags=False,suggest_plain_language=False,
        confirm_safe_tags=False,prepare_preferred_descriptions=False,
    ))
    assert report.count("not_assessed")==1
    assert context.is_current()
    factory.assert_not_called()


@pytest.mark.parametrize("page_class", ("dataset", "ingest"))
def test_page_shutdown_cancels_owned_impact_dialog(app, monkeypatch, page_class):
    from test_learning_preparation_impact_completion_ui import Signals
    from qt_app import preparation_impact_dialog as impact_module
    from qt_app.dataset_page import DatasetPage
    from qt_app.ingest_page import IngestPage
    cls=DatasetPage if page_class=="dataset" else IngestPage
    monkeypatch.setattr(impact_module.QTimer,"singleShot",lambda *args:None)
    page=SimpleNamespace(_batch_task=None,_notify_background_work_finished=lambda:None)
    page.has_active_background_work=lambda:cls.has_active_background_work(page)
    cancellations=[]
    jobs=SimpleNamespace(cancel=cancellations.append)
    context=PreparationImpactContext((Path("one.png"),),jobs,Mock(),lambda:True,page)
    task=SimpleNamespace(signals=Signals(),job_id="synthetic-impact",start=lambda:None)
    monkeypatch.setattr(impact_module,"CoordinatedCallTask",lambda *args,**kwargs:task)
    dialog=PreparationImpactDialog(context,PreparationOptions())
    dialog._start()
    assert cls.has_active_background_work(page)
    assert cls.request_background_shutdown(page)
    assert cancellations==[task.job_id]
    assert cls.has_active_background_work(page)
    assert page._preparation_impact_dialog is dialog
    task.signals.cancelled.emit()
    assert not cls.has_active_background_work(page)
    assert page._preparation_impact_dialog is None


def test_context_reads_real_synthetic_evidence_without_mutation_and_detects_model_scope_drift(tmp_path):
    settings = AppSettings()
    settings.save = Mock()
    paths = [tmp_path / "synthetic.png"]
    paths[0].write_bytes(b"synthetic image bytes")
    page = SimpleNamespace(settings=settings, state=SimpleNamespace(jobs=Mock()),
                           preparation_paths=lambda: paths, root=tmp_path)
    context = preparation_impact_context(page)
    identity = context.service.preferred_service.preferred_identity_provider(None)
    record = ImageRecord(paths[0])
    record.annotation.ai_evidence = [AIEvidence(
        id="test-current-caption", image_hash=hash_image(paths[0]),
        plain_language="A synthetic blue circle.", **identity,
    )]
    record.modified = True
    record.save_sidecar(force=True)
    before = {p: p.read_bytes() for p in tmp_path.iterdir() if p.is_file()}
    result = context.service.preview(paths, PreparationOptions())
    assert result.count("eligible") == 1
    assert {p: p.read_bytes() for p in tmp_path.iterdir() if p.is_file()} == before
    settings.save.assert_not_called()
    assert context.is_current()
    settings.joycaption_prompt += " changed"
    assert not context.is_current()
    paths.append(tmp_path / "another.png")
    assert not context.is_current()


def test_accepted_dialog_freezes_scope_and_full_or_focused_persistence(app, monkeypatch):
    settings = AppSettings()
    settings.save = Mock()
    controls = PreparationControls(settings, inline_options=False)
    context = _context((Path("one.png"), Path("two.png")))
    controls.impact_context_provider = lambda: context
    controls.set_scope(2, button_text="Prepare", description="two images")
    paths_received = []
    controls.requested.connect(lambda: paths_received.append(controls.take_submitted_paths()))
    monkeypatch.setattr(QDialog, "exec", lambda self: QDialog.Accepted)
    controls._action_requested("full")
    controls._action_requested("evidence")
    assert paths_received == [context.images, context.images]
    assert controls.take_submitted_paths() is None
    settings.save.assert_called_once()
    controls.close()


def test_real_coordinated_preview_returns_to_unchanged_options(app):
    from core.background_jobs import BackgroundJobManager
    jobs=BackgroundJobManager()
    settings=AppSettings()
    settings.save=Mock()
    controls=PreparationControls(settings,inline_options=False)
    paths=tuple(Path(f"synthetic-{i}.png") for i in range(20_000))
    context=PreparationImpactContext(paths,jobs,PreparationPolicyImpactService(),lambda:True)
    controls.impact_context_provider=lambda:context
    controls.set_scope(len(paths),button_text="Prepare",description="20,000 selected images")
    options,editor=controls.create_options_dialog("evidence")
    original=editor.options()
    observed=[]
    deadline=monotonic()+10

    def inspect_and_return():
        children=options.findChildren(PreparationImpactDialog)
        if not children:
            if monotonic()<deadline:QTimer.singleShot(10,inspect_and_return)
            return
        child=children[0]
        if child.report is None and monotonic()<deadline:
            QTimer.singleShot(10,inspect_and_return)
            return
        observed.append((child.report,child.rows.topLevelItemCount()))
        if child.report is not None:
            child.next.click()
            observed.append(child.rows.topLevelItem(0).data(0,Qt.UserRole))
        child.close_button.click()

    try:
        options.show()
        button=next(b for b in options.findChildren(QPushButton) if b.text()=="Preview Impact…")
        QTimer.singleShot(10,inspect_and_return)
        QTest.mouseClick(button,Qt.LeftButton)
        assert observed[0][0] is not None
        assert observed[0][0].images==paths
        assert observed[0][1]==100
        assert observed[1]==str(paths[100])
        assert options.isVisible()
        assert editor.options()==original
        settings.save.assert_not_called()
    finally:
        options.reject()
        controls.close()
        assert jobs.shutdown(wait=True)
