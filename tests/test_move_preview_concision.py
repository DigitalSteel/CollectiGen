import os
from pathlib import Path

from core import (
    DestinationSafetyDecision,ImageWorkflowState,LibraryBoundaryDecision,
    LibraryMovePlan,LibraryMovePlanItem,LibraryMoveProtectionPlan,
    LibraryProfile,LibraryRole,
)


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtGui import QFont,QFontDatabase
    from PySide6.QtWidgets import QApplication
    app=QApplication.instance() or QApplication([])
    font_path=Path("C:/Windows/Fonts/segoeui.ttf")
    if font_path.exists():
        font_id=QFontDatabase.addApplicationFont(str(font_path))
        families=QFontDatabase.applicationFontFamilies(font_id)
        if families:
            app.setFont(QFont(families[0]))
    return app


def _capture(dialog,name):
    directory=os.environ.get("MOVE_PREVIEW_CAPTURE_DIR","")
    if not directory:
        return
    target=Path(directory)
    target.mkdir(parents=True,exist_ok=True)
    dialog.resize(1920,1080)
    assert dialog.grab().save(str(target/name))


def test_move_preview_keeps_technical_detail_in_separate_help(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.library_move_dialog import LibraryMovePreviewDialog

    destination=LibraryProfile.create(
        "Shared collection",tmp_path/"shared",LibraryRole.NETWORK_SHARED,
    )
    image=tmp_path/"incoming.png"
    state=ImageWorkflowState(
        "reviewed","green","Image Knowledge complete","Ready",100,True,
    )
    safety=DestinationSafetyDecision(
        "ready_with_warning","explicit","Confirmed rating",
        ("Confirmed rating exceeds this destination's preferred limit.",),
        destination.share_safety_policy,"synthetic-policy","a"*64,
    )
    plan=LibraryMovePlan(
        [LibraryMovePlanItem(image,state,Path(destination.root),.99,safety=safety)],
        destination,
        LibraryBoundaryDecision(
            True,True,"This exact synthetic family crosses the Local Only boundary.",
        ),
    )
    dialog=LibraryMovePreviewDialog(plan,include_projection_options=False)
    dialog.show(); app.processEvents()
    try:
        assert dialog.destination_heading.isVisible()
        assert dialog.summary.isVisible()
        assert dialog.summary.height()>0
        assert "1 ready" in dialog.summary.text()
        assert dialog.filename_summary.text()=="Filenames: keep current names"
        assert dialog.filename_summary.isVisible()
        assert dialog.filename_summary.height()>0
        assert dialog.safety_note.isVisible()
        assert dialog.safety_warning is not None and dialog.safety_warning.isVisible()
        assert dialog.boundary_group is not None and dialog.boundary_group.isVisible()
        assert dialog.boundary_confirmation is not None
        assert not dialog.ready_button.isEnabled()
        assert not hasattr(dialog,"technical_details")
        assert not hasattr(dialog,"technical_toggle")
        assert dialog.help_button.isVisible()
        assert dialog.tree.isColumnHidden(3)
        assert dialog.tree.isColumnHidden(4)
        assert str(destination.root) in dialog.tree.topLevelItem(0).toolTip(2)
        _capture(dialog,"warning.png")

        geometry=dialog.geometry()
        dialog.help_button.click(); app.processEvents()
        help_dialog=dialog.help_button._help_dialog
        assert help_dialog.isVisible()
        assert "same-volume" in help_dialog.guide.toPlainText()
        assert "SHA-256" in help_dialog.guide.toPlainText()
        assert "Setup > Library & Storage" in help_dialog.guide.toPlainText()
        assert dialog.geometry()==geometry
        assert dialog.tree.isColumnHidden(3)
        assert dialog.tree.isColumnHidden(4)
        assert not dialog.boundary_confirmation.isChecked()
        help_dialog.close(); app.processEvents()
        dialog.boundary_confirmation.setChecked(True)
        assert dialog.ready_button.isEnabled()
    finally:
        dialog.close(); app.processEvents()


def test_move_preview_captures_ready_and_held_decision_states(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from qt_app.library_move_dialog import LibraryMovePreviewDialog

    destination=LibraryProfile.create(
        "Local collection",tmp_path/"local",LibraryRole.LOCAL_ONLY,
    )
    state=ImageWorkflowState(
        "reviewed","green","Image Knowledge complete","Ready",100,True,
    )
    ready=LibraryMovePlan([
        LibraryMovePlanItem(tmp_path/"ready.png",state,Path(destination.root),.99),
    ],destination)
    held=LibraryMovePlan([
        LibraryMovePlanItem(
            tmp_path/"held.png",state,Path(destination.root),.25,
            safety=DestinationSafetyDecision(
                "review_required","unknown","No confirmed rating",
                ("Confirm a content rating before moving this image.",),
                destination.share_safety_policy,"synthetic-policy","b"*64,
            ),
        ),
    ],destination)
    for name,plan in (("ready.png",ready),("held.png",held)):
        dialog=LibraryMovePreviewDialog(plan,include_projection_options=False)
        dialog.resize(1180,760); dialog.show(); app.processEvents()
        try:
            assert dialog.destination_heading.isVisible()
            assert dialog.summary.isVisible()
            assert dialog.safety_note.isVisible()
            _capture(dialog,name)
        finally:
            dialog.close(); app.processEvents()


def test_protection_failure_stays_visible_without_opening_help(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.library_move_dialog import LibraryMovePreviewDialog

    state=ImageWorkflowState(
        "reviewed","green","Image Knowledge complete","Ready",100,True,
    )
    plan=LibraryMovePlan(
        [LibraryMovePlanItem(tmp_path/"protected.png",state,tmp_path,.99)],
        protection=LibraryMoveProtectionPlan(
            backup_enabled=True,required_free_bytes=10,available_free_bytes=0,
            errors=("Synthetic protected backup is unavailable.",),
        ),
    )
    dialog=LibraryMovePreviewDialog(plan,include_projection_options=False)
    dialog.show(); app.processEvents()
    try:
        assert dialog.help_button._help_dialog is None
        assert dialog.protection_warning is not None
        assert dialog.protection_warning.isVisible()
        assert "Synthetic protected backup" in dialog.protection_warning.text()
    finally:
        dialog.close(); app.processEvents()
