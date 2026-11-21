from __future__ import annotations


def test_context_assignment_dialog_lists_only_main_scene_tag_owners(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel

    from core import ImageAnnotation,TagDatabase,move_image_facts
    from qt_app.image_data_editor import ImageContextAssignmentDialog

    app=QApplication.instance() or QApplication([])
    knowledge=TagDatabase(tmp_path/"tags.json")
    window=knowledge.add_known_tag("window",category="test")
    beach=knowledge.add_known_tag("beach",category="test")
    annotation=ImageAnnotation("view.png")
    annotation.sdxl_tags=["window","beach"]
    annotation.tag_identities={"window":window.id,"beach":beach.id}
    context=annotation.add_context(kind="seen_through")
    move_image_facts(annotation,("beach",),context_id=context.id)

    dialog=ImageContextAssignmentDialog(
        annotation,("beach",),knowledge,None,current_context_id=context.id,
    )
    try:
        assert dialog.selected_facts.toPlainText() == "beach"
        assert any("Selected confirmed facts (1)" in label.text()
                   for label in dialog.findChildren(QLabel))
        assert any("Undo Tag Change" in label.text() for label in dialog.findChildren(QLabel))
        assert dialog._confirmed_owner_ids=={window.id}
        dialog.destination.setCurrentIndex(
            dialog.destination.findData(dialog.NEW_CONTEXT)
        )
        assert dialog.new_context_group.isVisibleTo(dialog)
        assert not dialog.owner_tag_label.isVisibleTo(dialog)
        dialog.owner.setCurrentIndex(1)
        assert dialog.owner_tag_label.isVisibleTo(dialog)
        assert not dialog.ok_button.isEnabled()
    finally:
        dialog.close(); app.processEvents()


def test_universal_editor_stages_context_move_undo_and_verified_save(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog

    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    image=tmp_path/"window-view.png"
    image.write_bytes(b"synthetic image fixture")
    record=ImageRecord(image)
    knowledge=TagDatabase(tmp_path/"tags.json")
    records={
        name:knowledge.add_known_tag(name,category="test")
        for name in ("indoors","window","beach","ocean")
    }
    record.annotation.scene["location"]=["indoors"]
    record.annotation.sdxl_tags=["window","beach","ocean"]
    record.annotation.tag_identities={
        name:item.id for name,item in records.items()
    }
    characters=CharacterDatabase(tmp_path/"characters")
    characters.load()

    class ContextDialog:
        NEW_CONTEXT="__new_context__"

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

        def assignment(self):
            return {
                "context_id":self.NEW_CONTEXT,
                "kind":"seen_through",
                "owner_kind":"tag",
                "owner_id":records["window"].id,
                "owner_label":"window",
            }

    monkeypatch.setattr(
        editor_module,"ImageContextAssignmentDialog",ContextDialog,
    )
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    editor.show(); app.processEvents()
    try:
        editor.tag_chips.select_values(("beach","ocean"))
        assert editor.set_context_button.isEnabled()
        editor._set_selected_context(); app.processEvents()

        assert len(editor._working_contexts)==1
        context=editor._working_contexts[0]
        assert context.display_label=="Seen Through Window"
        assert context.tags==["beach","ocean"]
        assert editor.has_unsaved_changes()
        indicators={chip.value:chip._state_indicator[0] for chip in editor.tag_chips._chips}
        assert indicators["beach"]=="Seen Through Window"

        editor._undo_tag_change(); app.processEvents()
        assert editor._working_contexts==[]

        editor.tag_chips.select_values(("beach","ocean"))
        editor._set_selected_context(); app.processEvents()
        assert editor._save_record()

        restored=ImageRecord(image)
        assert restored.annotation.contexts[0].tags==["beach","ocean"]
        assert set(restored.annotation.all_structured_tags(include_contexts=False))=={
            "indoors","window",
        }
        assert set(restored.annotation.all_structured_tags())=={
            "indoors","window","beach","ocean",
        }
    finally:
        editor.close(); app.processEvents()
