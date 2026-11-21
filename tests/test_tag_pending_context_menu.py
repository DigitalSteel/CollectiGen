from copy import deepcopy


def test_pending_menu_selection_identity_and_staging(monkeypatch,tmp_path,qt_test_scope):
    from PySide6.QtCore import QPoint,Qt,QEvent,QTimer
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QMenu,QApplication
    from core import AIEvidence,CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as module
    monkeypatch.setattr(module,"CATEGORIES_PATH",tmp_path/"categories.json")
    monkeypatch.setattr(module.ImageDataEditor,"_confirm_discard",lambda self:True)
    image=tmp_path/"synthetic.png"; image.write_bytes(b"synthetic")
    record=ImageRecord(image); record.annotation.sdxl_tags=["striped shirt"]
    record.annotation.ai_evidence=[AIEvidence(model_id="synthetic",kind="sdxl_tags",tags=[{"tag":"blue eyes","confidence":0.9},{"tag":"unknown detail","confidence":0.8}],decisions={})]
    knowledge=TagDatabase(tmp_path/"tags.json")
    composite=knowledge.add_known_tag("striped shirt",category="test")
    shirt=knowledge.add_known_tag("shirt",category="test")
    eyes=knowledge.add_known_tag("blue eyes",category="test")
    composite.parent_id=shirt.id
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    before=deepcopy(record.annotation.to_dict())
    editor=module.ImageDataEditor(record,knowledge=knowledge,characters=characters,allow_ai=False)
    qt_test_scope.show(editor)
    editor.tabs.setCurrentWidget(editor.image_data_tab)
    editor.tag_activity_tabs.setCurrentWidget(editor.pending_tags_page)
    qt_test_scope.settle()
    opened=[]; menus=[]
    editor.edit_tag_requested.connect(lambda stable_id,parent:opened.append((stable_id,parent)))
    def capture_menu():
        menu=QApplication.activePopupWidget()
        assert isinstance(menu,QMenu)
        menus.append({a.text():a for a in menu.actions() if not a.isSeparator()})
        assert menu.sizeHint().width()<1920 and menu.sizeHint().height()<1080
        menu.close()
    def chip(label):return next(c for c in editor.pending_tag_chips._chips if c.label.text()==label)
    QTimer.singleShot(0,capture_menu)
    chip("blue eyes").customContextMenuRequested.emit(QPoint(5,5))
    assert editor.pending_tag_chips.selected_values()==("blue eyes",)
    menus[-1]["Open Tag Details…"].trigger()
    assert opened==[(eyes.id,editor)]
    assert not editor.has_unsaved_changes()
    assert "Remove from This Image" not in menus[-1]
    editor.pending_tag_chips.select_values([chip("blue eyes").value,chip("shirt").value])
    selected=editor.pending_tag_chips.selected_values()
    QTimer.singleShot(0,capture_menu)
    chip("shirt").keyPressEvent(QKeyEvent(QEvent.KeyPress,Qt.Key_F10,Qt.ShiftModifier))
    assert editor.pending_tag_chips.selected_values()==selected
    menus[-1]["Open Tag Details…"].trigger()
    assert opened[-1]==(shirt.id,editor)
    assert "Why Suggested…" in menus[-1]
    menus[-1]["Add Selected"].trigger()
    assert set(editor.current_tags.to_list())=={"striped shirt","blue eyes","shirt"}
    assert record.annotation.to_dict()==before
    assert not record.sidecar_path.exists()
    editor._undo_tag_change()
    assert editor.current_tags.to_list()==["striped shirt"]
    QTimer.singleShot(0,capture_menu)
    chip("unknown detail").keyPressEvent(QKeyEvent(QEvent.KeyPress,Qt.Key_Menu,Qt.NoModifier))
    assert "Open Tag Details…" not in menus[-1]
    assert menus[-1]["Add Selected"].isEnabled()
    menus[-1]["Decide Later"].trigger()
    assert "unknown detail" not in {c.label.text() for c in editor.pending_tag_chips._chips}
    assert record.annotation.to_dict()==before
    monkeypatch.setattr(editor,"_confirm_discard",lambda:True)
    editor.close()
