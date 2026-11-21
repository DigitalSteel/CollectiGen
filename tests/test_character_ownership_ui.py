from __future__ import annotations


def test_character_ownership_dialog_requires_explicit_owner_group(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication,QDialog

    from core import (
        CharacterOwnerChoice,CharacterOwnershipFact,CharacterOwnershipView,
    )
    from qt_app.image_data_editor import CharacterOwnershipDialog

    app=QApplication.instance() or QApplication([])
    view=CharacterOwnershipView(
        owners=(
            CharacterOwnerChoice(
                "new:hero","hero-tag","hero","","Example Hero",False,
            ),
            CharacterOwnerChoice(
                "new:rival","rival-tag","rival","","Example Rival",False,
            ),
        ),
        facts=(CharacterOwnershipFact(
            "hair-tag","long hair","appearance_body","",(),(),
        ),),
    )
    dialog=CharacterOwnershipDialog(view)
    dialog.show(); app.processEvents()
    try:
        assert not dialog.apply_button.isEnabled()
        dialog.owners.topLevelItem(0).setCheckState(0,Qt.Checked)
        app.processEvents()
        assert not dialog.apply_button.isEnabled()
        dialog.group.setCurrentIndex(dialog.group.findData("appearance"))
        app.processEvents()
        assert dialog.apply_button.isEnabled()
        assert dialog.selection()=={
            "fact_tag_id":"hair-tag",
            "owner_keys":("new:hero",),
            "group":"appearance",
        }
    finally:
        dialog.done(QDialog.Rejected)
        app.processEvents()
