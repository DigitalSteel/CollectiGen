from __future__ import annotations

import pytest


def select_labels(chips,values):
    chips.select_values(chip.value for chip in chips._chips if chip.label.text() in values)


@pytest.mark.parametrize("incoming",["shirt","shirt alias"])
@pytest.mark.parametrize("action",["add","ignore"])
def test_pending_tag_merges_related_support_without_duplicate_decisions(
    monkeypatch,tmp_path,qt_test_scope,incoming,action,
):
    from copy import deepcopy
    from PySide6.QtWidgets import QDialog
    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as module

    monkeypatch.setattr(module,"CATEGORIES_PATH",tmp_path/"categories.json")
    monkeypatch.setattr(module.ImageDataEditor,"_confirm_discard",lambda self:True)
    image=tmp_path/"synthetic.png"
    image.write_bytes(b"synthetic fixture without image pixels")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["striped shirt"]
    record.annotation.source["candidate_findings"]=[
        {"kind":"tag","value":incoming,"sources":["AI Tags"]},
    ]
    knowledge=TagDatabase(tmp_path/"tags.json")
    shirt=knowledge.add_known_tag("shirt",category="test")
    shirt.aliases=["shirt alias"]
    striped=knowledge.add_known_tag("striped shirt",category="test")
    striped.parent_id=shirt.id
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    before=deepcopy(record.annotation.to_dict())
    editor=module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    qt_test_scope.show(editor)

    def assert_one_decision():
        chips=editor.pending_tag_chips._chips
        assert [chip.label.text() for chip in chips]==["shirt"]
        assert "AI Tags" in chips[0].toolTip()
        assert "striped shirt" in chips[0].toolTip()
        assert "Broader Tag" in chips[0].toolTip()
        assert "Reviewed System Knowledge" in chips[0].toolTip()
        assert editor.tag_activity_tabs.tabText(0)=="Review Pending (1)"
        assert editor.suggestion_status.text().startswith("1 finding(s) to review;")

    assert_one_decision()
    select_labels(editor.pending_tag_chips,["shirt"])
    assert editor.suggestion_status.text().startswith("1 finding(s) to review; 1 selected.")
    if action=="add":
        editor.confirm_tag_suggestions.click()
        assert editor.current_tags.to_list().count("shirt")==1
    else:
        editor.ignore_tag_suggestions.click()
        assert "shirt" in editor.pending_ignored_tags
    assert not editor.pending_tag_chips._chips
    assert record.annotation.to_dict()==before
    editor._undo_tag_change(); qt_test_scope.settle()
    assert_one_decision()
    editor.done(QDialog.Rejected)
    assert record.annotation.to_dict()==before


@pytest.mark.parametrize("with_incoming",[False,True])
def test_related_ignore_is_visible_undoable_and_persists_with_restore(
    monkeypatch,tmp_path,qt_test_scope,with_incoming,
):
    from copy import deepcopy
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QDialog
    from core import AIEvidence,CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    monkeypatch.setattr(editor_module.ImageDataEditor,"_confirm_discard",lambda self:True)
    image=tmp_path/"synthetic.png"
    image.write_bytes(b"synthetic fixture, no private image")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["striped shirt"]
    if with_incoming:
        record.annotation.ai_evidence=[AIEvidence(
            model_id="synthetic",kind="sdxl_tags",
            tags=[{"tag":"blue eyes","confidence":0.9}],decisions={},
        )]
    knowledge=TagDatabase(tmp_path/"tags.json")
    composite=knowledge.add_known_tag("striped shirt",category="test")
    shirt=knowledge.add_known_tag("shirt",category="test")
    knowledge.add_known_tag("blue eyes",category="test")
    composite.parent_id=shirt.id
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    before=deepcopy(record.annotation.to_dict())
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,"dark",False)

    def open_editor(current):
        editor=editor_module.ImageDataEditor(
            current,knowledge=knowledge,characters=characters,allow_ai=False,
            image_knowledge_only=True,
        )
        qt_test_scope.show(editor)
        editor.tabs.setCurrentWidget(editor.image_data_tab)
        editor.tag_activity_tabs.setCurrentWidget(editor.pending_tags_page)
        qt_test_scope.settle()
        return editor

    expected={"shirt","blue eyes"} if with_incoming else {"shirt"}
    editor=open_editor(record)
    assert editor.ignore_tag_suggestions.isVisible()
    assert not editor.ignore_tag_suggestions.isEnabled()
    select_labels(editor.pending_tag_chips,expected)
    qt_test_scope.settle()
    button=editor.ignore_tag_suggestions
    assert button.isEnabled()
    assert editor.rect().contains(button.mapTo(editor,QPoint(0,0)))
    assert editor.rect().contains(button.mapTo(editor,button.rect().bottomRight()))
    assert button.width()>=button.sizeHint().width()
    assert editor.grab().save(str(tmp_path/"related-ignore-1080p.png"))
    editor.ignore_tag_suggestions.click()
    qt_test_scope.settle()
    assert set(editor.pending_ignored_tags)==expected
    assert not editor.related_tag_suggestions
    assert editor.ignored_items.topLevelItemCount()==len(expected)
    assert record.annotation.to_dict()==before
    assert not record.sidecar_path.exists()
    assert editor.has_unsaved_changes()
    editor._undo_tag_change()
    assert not editor.pending_ignored_tags
    assert {item.display for item in editor.related_tag_suggestions}=={"shirt"}
    assert not editor.has_unsaved_changes()

    # Cancel discards staged ignores, including synthetic related-row identifiers.
    select_labels(editor.pending_tag_chips,expected)
    editor.ignore_tag_suggestions.click()
    qt_test_scope.settle()
    monkeypatch.setattr(editor,"_confirm_discard",lambda:True)
    editor.reject()
    assert record.annotation.to_dict()==before
    assert not record.sidecar_path.exists()
    editor=open_editor(record)
    select_labels(editor.pending_tag_chips,expected)
    editor.ignore_tag_suggestions.click()
    assert editor._save_record(),editor.save_status.text()
    assert set(record.annotation.source["rejected_tags"])==expected
    assert record.annotation.sdxl_tags==["striped shirt"]
    # Undo remains a staged inverse even after the ignore was saved.
    editor._undo_tag_change()
    assert editor.pending_restored_tags==expected
    assert {item.display for item in editor.related_tag_suggestions}=={"shirt"}
    assert set(record.annotation.source["rejected_tags"])==expected
    assert editor._save_record(),editor.save_status.text()
    editor._refresh_suggestions()
    select_labels(editor.pending_tag_chips,expected)
    editor.ignore_tag_suggestions.click()
    assert editor._save_record(),editor.save_status.text()
    qt_test_scope.settle()
    editor.done(QDialog.Rejected)

    reloaded=ImageRecord(image); reloaded.load()
    editor=open_editor(reloaded)
    editor._refresh_suggestions()
    assert not editor.related_tag_suggestions
    assert not editor.pending_tag_chips._chips
    for index in range(editor.ignored_items.topLevelItemCount()):
        editor.ignored_items.topLevelItem(index).setSelected(True)
    editor.restore_ignored_button.click()
    qt_test_scope.settle()
    assert {item.display for item in editor.related_tag_suggestions}=={"shirt"}
    assert editor._save_record(),editor.save_status.text()
    editor.done(QDialog.Rejected)
    restored=ImageRecord(image); restored.load()
    editor=open_editor(restored)
    assert {chip.label.text() for chip in editor.pending_tag_chips._chips}==expected
    assert not restored.annotation.source.get("rejected_tags")
    editor.done(QDialog.Rejected)


def test_preparation_saves_staged_image_decisions_before_emitting_ai_request(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QMessageBox

    from core import CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    image=tmp_path/"staged-ignore.png"
    image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("looking at another",category="test")
    characters=CharacterDatabase(tmp_path/"characters")
    characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    emitted=[]; saved=[]
    editor.ai_requested.connect(emitted.append)
    editor.pending_ignored_tags["looking at another"]="looking at another"
    monkeypatch.setattr(
        editor_module.QMessageBox,"question",
        lambda *_args,**_kwargs:QMessageBox.Save,
    )
    monkeypatch.setattr(editor,"_save_record",lambda:saved.append(True) or True)
    try:
        editor._request_ai("tags")
        assert saved==[True]
        assert emitted==["tags"]
        assert editor._ai_busy
    finally:
        editor.close()
        app.processEvents()


def test_image_editor_reviews_and_stages_related_tags_as_one_undoable_batch(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QTimer, Qt
    from PySide6.QtWidgets import (
        QApplication,QDialog,QPlainTextEdit,QPushButton,QTreeWidget,
    )

    from core import CharacterDatabase, ImageRecord, TagDatabase
    import qt_app.image_data_editor as editor_module

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", tmp_path / "categories.json")
    image = tmp_path / "sample.png"
    image.write_bytes(b"not a rendered preview")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["blue striped shirt"]
    knowledge = TagDatabase(tmp_path / "tags.json")
    composite = knowledge.add_known_tag("blue striped shirt", category="test")
    shirt = knowledge.add_known_tag("shirt", category="test")
    blue = knowledge.add_known_tag("blue", category="test")
    striped = knowledge.add_known_tag("striped shirt", category="test")
    composite.parent_id = shirt.id
    composite.attributes = [blue.id]
    composite.implies = [striped.id]
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()

    editor = editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
    )
    editor.show()
    app.processEvents()
    try:
        assert not hasattr(editor,"related_tags_group")
        assert [
            editor.tag_activity_tabs.tabText(index)
            for index in range(editor.tag_activity_tabs.count())
        ]==[
            "Review Pending (2)","Add Tags",
        ]
        editor.tabs.setCurrentWidget(editor.image_data_tab)
        editor.tag_activity_tabs.setCurrentWidget(editor.pending_tags_page)
        app.processEvents()
        assert editor.pending_tags_group.isAncestorOf(editor.pending_tag_chips)
        assert editor.pending_tag_chips.isVisible()
        assert editor.confirmed_tags_group.isVisible()
        assert editor.pending_tags_group.title()=="Tags to Review"
        assert editor.pending_tag_filter_panel.isHidden()
        assert editor.pending_tag_chips.isVisible()
        assert editor.pending_tag_empty.isHidden()
        tab_index = editor.tabs.indexOf(editor.image_data_tab)
        assert editor.tabs.tabText(tab_index) == "Image Knowledge (2 related)"
        assert len(editor.related_tag_editors) == 1
        related = editor.related_tag_editors[0]
        assert [chip.label.text() for chip in related._chips] == [
            "shirt",
            "striped shirt",
        ]
        assert "Suggested because: blue striped shirt \u2192 shirt (Broader Tag)" in next(
            chip.toolTip() for chip in related._chips if chip.label.text() == "shirt"
        )
        assert "Applies to:" not in next(
            chip.toolTip() for chip in related._chips if chip.label.text() == "shirt"
        )
        assert all(
            not chip._state_indicator[0]
            for chip in related._chips
        )
        assert editor.inspect_related_tag_button.text()=="Why Suggested\u2026"
        assert editor.inspect_related_tag_button.isHidden()
        assert related is editor.pending_tag_chips

        reviewed = []

        def accept_detailed_review():
            dialog = next(
                widget
                for widget in app.topLevelWidgets()
                if isinstance(widget, QDialog)
                and widget.windowTitle() == "Review Related Tags"
            )
            tree = dialog.findChild(QTreeWidget)
            assert tree.headerItem().text(3) == "Path"
            assert tree.headerItem().text(4) == "Scope"
            assert any(
                button.text()=="Edit Starting Tag\u2026"
                for button in dialog.findChildren(QPushButton)
            )
            technical=dialog.findChild(QPlainTextEdit)
            assert technical is not None
            assert "Policy path:" in technical.toPlainText()
            tree.topLevelItem(0).setCheckState(0, Qt.Checked)
            add = next(
                button
                for button in dialog.findChildren(QPushButton)
                if button.text() == "Add Selected"
            )
            reviewed.append(tree.topLevelItem(0).text(1))
            add.click()

        select_labels(related,("shirt",))
        assert editor.inspect_related_tag_button.isVisible()
        QTimer.singleShot(0, accept_detailed_review)
        editor.inspect_related_tag_button.click()
        app.processEvents()
        assert reviewed
        assert reviewed[0] in editor.current_tags.to_list()
        assert editor._tag_history[-1][0] == "add_related_batch"
        editor._undo_tag_change()
        app.processEvents()

        related = editor.related_tag_editors[0]
        select_labels(related,("blue eyes","shirt"))
        assert editor.confirm_tag_suggestions.isEnabled()
        editor.confirm_tag_suggestions.click()
        app.processEvents()

        assert {"blue striped shirt", "shirt"} <= set(
            editor.current_tags.to_list()
        )
        assert len(editor._tag_history) == 1
        assert editor._tag_history[-1][0] == "add_related_batch"
        assert editor.tag_activity_tabs.tabText(0)=="Review Pending (1)"

        editor._undo_tag_change()
        app.processEvents()
        assert editor.current_tags.to_list() == ["blue striped shirt"]
        assert editor.tag_activity_tabs.tabText(0)=="Review Pending (2)"

        record.annotation.confirmed_absent = ["shirt"]
        striped.conflicts = [composite.id]
        editor._refresh_related_tags()
        app.processEvents()

        by_value = {
            chip.label.text(): chip
            for related_editor in editor.related_tag_editors
            for chip in related_editor._chips
        }
        assert "blue" not in by_value
        assert not by_value["shirt"].isEnabled()
        assert "Confirmed absent on this image" in by_value["shirt"].toolTip()
        assert not by_value["striped shirt"].isEnabled()
        assert "Conflicts with confirmed tag" in by_value["striped shirt"].toolTip()
        select_labels(editor.pending_tag_chips,("shirt", "striped shirt"))
        assert not editor.confirm_tag_suggestions.isEnabled()
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()


def test_related_tag_refresh_stays_inside_review_pending_without_changing_tabs(
    monkeypatch, tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog

    from core import CharacterDatabase, ImageRecord, TagDatabase
    import qt_app.image_data_editor as editor_module

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path / "categories.json",
    )
    image=tmp_path / "sample.png"
    image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["synthetic blue shirt"]
    knowledge=TagDatabase(tmp_path / "tags.json")
    composite=knowledge.add_known_tag("synthetic blue shirt",category="test")
    parent=knowledge.add_known_tag("synthetic shirt",category="test")
    composite.parent_id=parent.id
    characters=CharacterDatabase(tmp_path / "characters")
    characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
    )
    editor.show()
    app.processEvents()
    try:
        editor.tabs.setCurrentWidget(editor.image_data_tab)
        app.processEvents()
        pages=(
            editor.pending_tags_page,
            editor.available_tags_group,
        )
        assert all(editor.tag_activity_tabs.indexOf(page)>=0 for page in pages)
        assert not hasattr(editor,"related_tags_group")
        assert editor.pending_tags_group.isAncestorOf(editor.pending_tag_chips)
        assert [
            editor.tag_activity_tabs.tabText(index)
            for index in range(editor.tag_activity_tabs.count())
        ]==["Review Pending (1)","Add Tags"]

        for current in pages:
            editor.tag_activity_tabs.setCurrentWidget(current)
            editor._refresh_related_tags()
            app.processEvents()
            assert editor.tag_activity_tabs.currentWidget() is current
            assert current.isVisible()
            assert all(not page.isVisible() for page in pages if page is not current)
            assert editor.pending_tag_chips.isVisible()==(
                current is editor.pending_tags_page
            )

        editor.tag_activity_tabs.setCurrentWidget(editor.available_tags_group)
        composite.parent_id=None
        editor._refresh_related_tags()
        app.processEvents()
        assert not hasattr(editor,"related_tags_group")
        assert editor.tag_activity_tabs.currentWidget() is editor.available_tags_group
        assert editor.available_tags_group.isVisible()
        assert not editor.pending_tags_group.isVisible()
        assert not editor.pending_tag_chips.isVisible()
        assert [
            editor.tag_activity_tabs.tabText(index)
            for index in range(editor.tag_activity_tabs.count())
        ]==["Review Pending","Add Tags"]

        composite.parent_id=parent.id
        editor._refresh_related_tags()
        app.processEvents()
        assert not hasattr(editor,"related_tags_group")
        assert editor.tag_activity_tabs.currentWidget() is editor.available_tags_group
        assert editor.available_tags_group.isVisible()
        assert not editor.pending_tags_group.isVisible()
        assert not editor.pending_tag_chips.isVisible()
        assert editor.tag_activity_tabs.tabText(0)=="Review Pending (1)"
        editor.tag_activity_tabs.setCurrentWidget(editor.pending_tags_page)
        app.processEvents()
        assert editor.pending_tag_chips.isVisible()
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()


def test_review_pending_adds_pending_and_related_tags_with_one_shared_undo(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication,QDialog

    from core import AIEvidence,CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    image=tmp_path/"combined-review.png"
    image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["blue striped shirt"]
    record.annotation.ai_evidence=[AIEvidence(
        model_id="tagger",kind="sdxl_tags",
        tags=[{"tag":"blue eyes","confidence":0.9}],decisions={},
    )]
    knowledge=TagDatabase(tmp_path/"tags.json")
    composite=knowledge.add_known_tag("blue striped shirt",category="test")
    shirt=knowledge.add_known_tag("shirt",category="test")
    knowledge.add_known_tag("blue eyes",category="test")
    composite.parent_id=shirt.id
    characters=CharacterDatabase(tmp_path/"characters")
    characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
    )
    editor.show(); app.processEvents()
    try:
        assert editor.pending_tag_filter_panel.isVisible()
        assert editor.pending_tag_chips.isVisible()
        assert editor.pending_tag_chips.isVisible()
        editor.pending_tag_chips.select_values(("blue eyes",))
        related=next(
            item for item in editor.related_tag_editors
            if any(chip.label.text()=="shirt" for chip in item._chips)
        )
        assert related is editor.pending_tag_chips
        # One Shift range crosses incoming evidence and relationship suggestions.
        related._select("blue eyes",Qt.NoModifier)
        related._select(next(chip.value for chip in related._chips if chip.label.text()=="shirt"),Qt.ShiftModifier)
        assert len(related.selected_values())==2
        assert editor.confirm_tag_suggestions.isEnabled()

        editor.confirm_tag_suggestions.click(); app.processEvents()

        assert set(editor.current_tags.to_list())=={
            "blue striped shirt","blue eyes","shirt",
        }
        assert len(editor._tag_history)==1
        assert editor._tag_history[-1][0]=="add_review_batch"

        editor._undo_tag_change(); app.processEvents()

        assert editor.current_tags.to_list()==["blue striped shirt"]
        assert [chip.label.text() for chip in editor.pending_tag_chips._chips]==[
            "blue eyes","shirt",
        ]
        assert {item.display for item in editor.related_tag_suggestions}=={"shirt"}
        select_labels(related,("blue eyes","shirt"))
        dragged=related._drag_values(related.selected_values()[0])
        editor._add_dropped_pending_tags(dragged); app.processEvents()
        assert set(editor.current_tags.to_list())=={"blue striped shirt","blue eyes","shirt"}
        assert len(editor._tag_history)==1
        assert editor._tag_history[-1][0]=="add_review_batch"
        editor._undo_tag_change(); app.processEvents()
        assert editor.current_tags.to_list()==["blue striped shirt"]
    finally:
        editor.done(QDialog.Rejected); app.processEvents()


def test_editor_explicitly_reverses_confirmed_absence_and_undoes_the_stage(
    monkeypatch, tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog

    from core import AIEvidence, CharacterDatabase, ImageRecord, TagDatabase
    import qt_app.image_data_editor as editor_module

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module, "CATEGORIES_PATH", tmp_path / "categories.json"
    )
    image = tmp_path / "confirmed-absence.png"
    image.write_bytes(b"not a rendered preview")
    record = ImageRecord(image)
    record.annotation.confirmed_absent = ["blue eyes"]
    record.annotation.export_excluded = ["blue eyes"]
    record.annotation.ai_evidence = [
        AIEvidence(
            model_id="synthetic",
            observed_tags=[{"tag": "blue eyes", "confidence": 0.92}],
            tags=[{"tag": "blue eyes", "confidence": 0.92}],
            raw_output={"kept": True},
        )
    ]
    record.modified = True
    record.save_sidecar(force=True)
    knowledge = TagDatabase(tmp_path / "tags.json")
    knowledge.add_known_tag("blue eyes", category="appearance_body")
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()

    editor = editor_module.ImageDataEditor(
        ImageRecord(image),
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
        image_knowledge_only=True,
    )
    editor.show()
    app.processEvents()
    try:
        monkeypatch.setattr(
            editor, "_confirm_restore_absent_tags", lambda _values: False
        )
        assert not editor._stage_add_tag("blue eyes")
        assert "blue eyes" not in editor.current_tags
        assert editor.pending_restored_absent_tags == set()

        reviewed = []
        monkeypatch.setattr(
            editor,
            "_confirm_restore_absent_tags",
            lambda values: reviewed.append(tuple(values)) or True,
        )
        assert editor._stage_add_tag("blue eyes")
        assert reviewed == [("blue eyes",)]
        assert editor.pending_restored_absent_tags == {"blue eyes"}
        assert editor.has_unsaved_changes()

        editor._undo_tag_change()
        assert "blue eyes" not in editor.current_tags
        assert editor.pending_restored_absent_tags == set()

        assert editor._stage_add_tag("blue eyes")
        assert editor._save_record()
        saved = ImageRecord(image).annotation
        assert saved.confirmed_absent == []
        assert saved.sdxl_tags == ["blue eyes"]
        assert saved.export_excluded == ["blue eyes"]
        assert saved.ai_evidence[0].observed_tags == [
            {"tag": "blue eyes", "confidence": 0.92}
        ]
        assert saved.ai_evidence[0].raw_output == {"kept": True}
        assert editor.pending_restored_absent_tags == set()
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()


def test_image_editor_previews_policy_eligible_related_tags_before_one_staged_batch(
    monkeypatch,tmp_path
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication,QDialog,QLabel,QPushButton,QTreeWidget

    from core import AppSettings,CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"safe-related.png"; image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image); record.annotation.sdxl_tags=["blue striped shirt"]
    knowledge=TagDatabase(tmp_path/"tags.json")
    composite=knowledge.add_known_tag("blue striped shirt",category="test")
    shirt=knowledge.add_known_tag("shirt",category="test")
    blue=knowledge.add_known_tag("blue",category="test")
    striped=knowledge.add_known_tag("striped shirt",category="test")
    composite.parent_id=shirt.id
    composite.attributes=[blue.id]
    composite.implies=[striped.id]
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    settings=AppSettings(
        fact_expansion_enabled=True,
        fact_expansion_relationships=["base"],
        fact_expansion_max_depth=1,
    )
    editor=editor_module.ImageDataEditor(
        record,
        settings=settings,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
    )
    editor.show(); app.processEvents()
    try:
        assert not editor.review_tag_more_button.isHidden()
        assert editor.review_tag_more_button.text()=="More"
        assert editor.safe_related_action.text()=="Add 1 Safe Related Tag\u2026"
        previewed=[]

        def accept_safe_preview():
            dialog=next(
                widget for widget in app.topLevelWidgets()
                if isinstance(widget,QDialog)
                and widget.windowTitle()=="Add Safe Related Tags"
            )
            labels=[label.text() for label in dialog.findChildren(QLabel)]
            assert any("Reviewed relationship expansion v3" in text for text in labels)
            tree=dialog.findChild(QTreeWidget)
            assert tree.topLevelItemCount()==1
            assert tree.topLevelItem(0).text(0)=="shirt"
            assert tree.topLevelItem(0).text(2)=="blue striped shirt \u2192 shirt"
            previewed.append(tree.topLevelItem(0).text(0))
            next(
                button for button in dialog.findChildren(QPushButton)
                if button.text()=="Stage 1 Safe Tag"
            ).click()

        QTimer.singleShot(0,accept_safe_preview)
        editor.safe_related_action.trigger()
        app.processEvents()
        assert previewed==["shirt"]
        assert editor.current_tags.to_list()==["blue striped shirt","shirt"]
        assert len(editor._tag_history)==1
        assert editor._tag_history[-1][0]=="add_related_batch"
        assert not record.modified
        assert {item.display for item in editor.related_tag_suggestions}=={
            "striped shirt",
        }
    finally:
        editor.done(QDialog.Rejected); app.processEvents()


def test_image_editor_routes_reusable_character_tags_to_tag_rooted_workspace(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog

    from core import CharacterDatabase, ImageRecord, TagDatabase
    import qt_app.image_data_editor as editor_module

    class _NoMetadata:
        def __init__(self, *_args, **_kwargs):
            pass

        def is_available(self):
            return False

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", tmp_path / "categories.json")
    monkeypatch.setattr(editor_module, "MetadataSyncService", _NoMetadata)
    image = tmp_path / "character.png"
    image.write_bytes(b"not a rendered preview")
    record = ImageRecord(image)
    knowledge = TagDatabase(tmp_path / "tags.json")
    source_tag = knowledge.add_known_tag("Example Work", category="copyright_series")
    hero_tag = knowledge.add_known_tag("Example Hero", category="character_identity")
    outfit_tag = knowledge.add_known_tag(
        "Example Hero (winter)", category="character_outfit"
    )
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    source = characters.add_series("Example Work")
    hero = characters.add_character("Example Hero", series_id=source.id)
    outfit = characters.add_outfit(
        "Example Hero (winter)",
        character_ids=[hero.id],
        series_id=source.id,
    )
    source.knowledge_tag = {"tag_id": source_tag.id, "status": "reviewed"}
    hero.knowledge_tag = {"tag_id": hero_tag.id, "status": "reviewed"}
    outfit.knowledge_tag = {"tag_id": outfit_tag.id, "status": "reviewed"}
    assignment = record.annotation.add_character(character_id=hero.id)
    assignment.outfit_ids = [outfit.id]
    monkeypatch.setattr(record, "save_sidecar", lambda **_kwargs: True)
    monkeypatch.setattr(record, "export_caption", lambda **_kwargs: True)

    editor = editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
    )
    editor.show()
    app.processEvents()
    try:
        before=assignment.to_dict()
        assert not editor.related_tag_suggestions
        assert set(editor._character_view.suggested_values)=={
            source_tag.display,hero_tag.display,outfit_tag.display,
        }
        editor.tabs.setCurrentWidget(editor.character_tab)
        editor.stage_legacy_character_tags_button.click()
        app.processEvents()

        assert not editor._pending_scoped_tag_additions
        assert editor._tag_history[-1][0] == "add_batch"
        assert editor._save_record()
        assert assignment.to_dict()==before
        assert set(record.annotation.sdxl_tags)=={
            source_tag.display,hero_tag.display,outfit_tag.display,
        }
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()


def test_image_editor_uses_one_confirmed_character_for_staged_source_suggestions(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog

    from core import CharacterDatabase, ImageRecord, TagDatabase
    import qt_app.image_data_editor as editor_module

    class _NoMetadata:
        def __init__(self, *_args, **_kwargs):
            pass

        def is_available(self):
            return False

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", tmp_path / "categories.json")
    monkeypatch.setattr(editor_module, "MetadataSyncService", _NoMetadata)
    image = tmp_path / "confirmed-character-source.png"
    image.write_bytes(b"not a rendered preview")
    record = ImageRecord(image)
    knowledge = TagDatabase(tmp_path / "tags.json")
    source_tag = knowledge.add_known_tag("Example Work", category="copyright_series")
    hero_tag = knowledge.add_known_tag("Example Hero", category="character_identity")
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    source = characters.add_series("Example Work", aliases=["Sample Source"])
    hero = characters.add_character(
        "Example Hero", series_id=source.id, aliases=["Sample Protagonist"]
    )
    characters.add_outfit(
        "Travel clothes",
        character_ids=[hero.id],
        aliases=["Road gear"],
        sdxl_tags=["traveler outfit"],
    )
    source.knowledge_tag = {"tag_id": source_tag.id, "status": "reviewed"}
    hero.knowledge_tag = {"tag_id": hero_tag.id, "status": "reviewed"}
    record.annotation.sdxl_tags = [hero_tag.display]
    monkeypatch.setattr(record, "save_sidecar", lambda **_kwargs: True)
    monkeypatch.setattr(record, "export_caption", lambda **_kwargs: True)

    editor = editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
    )
    editor.show()
    app.processEvents()
    try:
        assert not hasattr(editor,"known_character")
        assert not hasattr(editor,"outfit")
        assert not hasattr(editor,"character_type")
        assert not record.annotation.characters
        assert not editor.related_tag_suggestions
        assert editor._character_view.suggested_values == (source_tag.display,)
        assert "No per-image ownership needed" in editor.character_summary.text()
        character_index = editor.tabs.indexOf(editor.character_tab)
        assert editor.tabs.tabText(character_index) == "Characters (1 suggested)"
        assert editor._character_view.facts[0].linked_id == hero.id
        suggestions=editor.character_facts.topLevelItem(1)
        assert suggestions.text(0)=="Suggested additions"
        assert suggestions.text(1)=="Not confirmed"
        assert suggestions.childCount()==1
        assert suggestions.child(0).text(0)==source_tag.display
        assert suggestions.child(0).text(1)=="Character Source"
        assert source_tag.display not in editor.current_tags
        assert "Add Suggested Tags" in editor.stage_legacy_character_tags_button.text()

        editor.tabs.setCurrentWidget(editor.character_tab)
        editor.stage_legacy_character_tags_button.click()
        app.processEvents()

        assert source_tag.display in editor.current_tags
        assert not editor._character_view.suggested_values
        assert editor.character_facts.topLevelItemCount()==1
        assert editor.tabs.tabText(character_index)=="Characters"
        assert not record.annotation.characters
        assert not editor._pending_scoped_tag_additions
        editor._undo_tag_change()
        assert source_tag.display not in editor.current_tags
        assert editor.character_facts.topLevelItem(1).child(0).text(0)==source_tag.display
        assert not record.annotation.characters
        editor.stage_legacy_character_tags_button.click()
        assert editor._save_record()

        assert not record.annotation.characters
        assert set(record.annotation.sdxl_tags) == {
            hero_tag.display,
            source_tag.display,
        }
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()


def test_image_editor_does_not_infer_character_owner_from_multiple_identity_tags(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog

    from core import CharacterDatabase, ImageRecord, TagDatabase
    import qt_app.image_data_editor as editor_module

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", tmp_path / "categories.json")
    image = tmp_path / "ambiguous-character-sources.png"
    image.write_bytes(b"not a rendered preview")
    record = ImageRecord(image)
    knowledge = TagDatabase(tmp_path / "tags.json")
    source_tag = knowledge.add_known_tag("Example Work", category="copyright_series")
    hero_tag = knowledge.add_known_tag("Example Hero", category="character_identity")
    rival_tag = knowledge.add_known_tag("Example Rival", category="character_identity")
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    source = characters.add_series("Example Work")
    hero = characters.add_character("Example Hero", series_id=source.id)
    rival = characters.add_character("Example Rival", series_id=source.id)
    source.knowledge_tag = {"tag_id": source_tag.id, "status": "reviewed"}
    hero.knowledge_tag = {"tag_id": hero_tag.id, "status": "reviewed"}
    rival.knowledge_tag = {"tag_id": rival_tag.id, "status": "reviewed"}
    record.annotation.sdxl_tags = [hero_tag.display, rival_tag.display]

    editor = editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
    )
    editor.show()
    app.processEvents()
    try:
        assert not hasattr(editor,"known_character")
        assert not record.annotation.characters
        assert editor._character_view.identity_count == 2
        assert editor._character_view.ownership_state == "Ownership not specified"
        assert "Ownership not specified" in editor.character_summary.text()
        assert not any(
            item.relationship_label == "Reviewed Character Source"
            for item in editor.related_tag_suggestions
        )
        editor.stage_legacy_character_tags_button.click()
        app.processEvents()
        assert {
            editor.character_facts.topLevelItem(index).text(0)
            for index in range(editor.character_facts.topLevelItemCount())
        }=={"Example Hero","Example Rival","Shared Character Tags"}
        editor._undo_tag_change()
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()


def test_image_editor_stages_undoes_and_saves_exact_character_fact_ownership(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog

    from core import CharacterDatabase,ImageRecord,TagDatabase
    from core.tag_collection import normalize_tag
    import qt_app.image_data_editor as editor_module

    class _NoMetadata:
        def __init__(self,*_args,**_kwargs):
            pass

        def is_available(self):
            return False

    class _OwnershipChoice:
        def __init__(self,view,_parent=None):
            self.view=view

        def exec(self):
            return QDialog.Accepted

        def selection(self):
            hero_owner=next(
                owner for owner in self.view.owners
                if owner.character_id==hero.id
            )
            return {
                "fact_tag_id":hair_tag.id,
                "owner_keys":(hero_owner.key,),
                "group":"appearance",
            }

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    monkeypatch.setattr(editor_module,"MetadataSyncService",_NoMetadata)
    image=tmp_path/"character-ownership.png"
    image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    knowledge=TagDatabase(tmp_path/"tags.json")
    hero_tag=knowledge.add_known_tag(
        "Example Hero",category="character_identity",
    )
    rival_tag=knowledge.add_known_tag(
        "Example Rival",category="character_identity",
    )
    hair_tag=knowledge.add_known_tag("long hair",category="appearance_body")
    characters=CharacterDatabase(tmp_path/"characters")
    characters.load()
    hero=characters.add_character("Example Hero")
    rival=characters.add_character("Example Rival")
    hero.knowledge_tag={"tag_id":hero_tag.id,"status":"reviewed"}
    rival.knowledge_tag={"tag_id":rival_tag.id,"status":"reviewed"}
    record.annotation.sdxl_tags=[
        hero_tag.display,rival_tag.display,hair_tag.display,
    ]
    record.annotation.tag_identities={
        normalize_tag(tag.display):tag.id
        for tag in (hero_tag,rival_tag,hair_tag)
    }
    monkeypatch.setattr(record,"save_sidecar",lambda **_kwargs:True)
    monkeypatch.setattr(record,"export_caption",lambda **_kwargs:True)
    monkeypatch.setattr(
        editor_module,"CharacterOwnershipDialog",_OwnershipChoice,
    )

    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    editor.show(); app.processEvents()
    try:
        editor.tabs.setCurrentWidget(editor.character_tab); app.processEvents()
        assert editor.review_character_ownership_button.isVisibleTo(editor)
        assert editor.review_character_ownership_button.isEnabled()
        editor.review_character_ownership_button.click(); app.processEvents()

        assert not record.annotation.characters
        assert len(editor._working_characters)==1
        assert editor._working_characters[0].character_id==hero.id
        assert editor._working_characters[0].tags["appearance"]==[
            hair_tag.display
        ]
        assert editor.has_unsaved_changes()
        assert "1 retained ownership context" in editor.character_summary.text()

        editor._undo_tag_change(); app.processEvents()
        assert not editor._working_characters
        assert not editor.has_unsaved_changes()
        editor.review_character_ownership_button.click(); app.processEvents()
        before_failed_save=record.annotation.to_dict()
        before_modified=record.modified

        def fail_sidecar(**_kwargs):
            raise OSError("synthetic ownership write failure")

        monkeypatch.setattr(record,"save_sidecar",fail_sidecar)
        monkeypatch.setattr(
            editor_module.QMessageBox,"critical",
            lambda *_args,**_kwargs:editor_module.QMessageBox.Ok,
        )
        assert not editor._save_record()
        assert record.annotation.to_dict()==before_failed_save
        assert record.modified==before_modified
        assert len(editor._working_characters)==1
        assert editor.has_unsaved_changes()

        monkeypatch.setattr(record,"save_sidecar",lambda **_kwargs:True)
        assert editor._save_record()

        assert len(record.annotation.characters)==1
        assert record.annotation.characters[0].character_id==hero.id
        assert record.annotation.characters[0].tags["appearance"]==[
            hair_tag.display
        ]
        assert hair_tag.display not in record.annotation.sdxl_tags
        assert set(record.annotation.all_structured_tags())=={
            hero_tag.display,rival_tag.display,hair_tag.display,
        }
        assert record.annotation.tag_identities[
            normalize_tag(hair_tag.display)
        ]==hair_tag.id
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()


def test_character_tag_staging_preserves_legacy_context_until_explicit_clear(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog

    from core import CharacterAnnotation,CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    image=tmp_path/"legacy-character-context.png"
    image.write_bytes(b"not a rendered preview")
    record=ImageRecord(image)
    knowledge=TagDatabase(tmp_path/"tags.json")
    source_tag=knowledge.add_known_tag(
        "Example Work",category="copyright_series",
    )
    hero_tag=knowledge.add_known_tag(
        "Example Hero",category="character_identity",
    )
    rival_tag=knowledge.add_known_tag(
        "Example Rival",category="character_identity",
    )
    outfit_tag=knowledge.add_known_tag(
        "Winter Outfit",category="character_outfit",
    )
    knowledge.add_known_tag("blue eyes",category="appearance_body")
    characters=CharacterDatabase(tmp_path/"characters")
    characters.load()
    source=characters.add_series("Example Work")
    hero=characters.add_character("Example Hero",series_id=source.id)
    rival=characters.add_character("Example Rival",series_id=source.id)
    outfit=characters.add_outfit(
        "Winter Outfit",character_ids=[hero.id],series_id=source.id,
    )
    source.knowledge_tag={"tag_id":source_tag.id,"status":"reviewed"}
    hero.knowledge_tag={"tag_id":hero_tag.id,"status":"reviewed"}
    rival.knowledge_tag={"tag_id":rival_tag.id,"status":"reviewed"}
    outfit.knowledge_tag={"tag_id":outfit_tag.id,"status":"reviewed"}
    record.annotation.source["character_type"]="Known character"
    record.annotation.characters=[
        CharacterAnnotation.from_dict({
            "id":"hero-owner","slot":1,"character_id":hero.id,
            "role":"foreground","outfit_ids":[outfit.id],
            "tags":{"appearance":["blue eyes"]},
            "future_owner_field":{"keep":True},
        },1),
        CharacterAnnotation.from_dict({
            "id":"rival-owner","slot":2,"character_id":rival.id,
            "role":"background","outfit_ids":[],"tags":{},
        },2),
    ]
    before=[item.to_dict() for item in record.annotation.characters]
    monkeypatch.setattr(record,"save_sidecar",lambda **_kwargs:True)
    monkeypatch.setattr(record,"export_caption",lambda **_kwargs:True)

    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    editor.show(); app.processEvents()
    try:
        assert len(editor._character_view.legacy_contexts)==2
        assert set(editor._character_view.suggested_values)=={
            source_tag.display,hero_tag.display,rival_tag.display,
            outfit_tag.display,
        }
        editor.tabs.setCurrentWidget(editor.character_tab)
        editor.stage_legacy_character_tags_button.click()
        app.processEvents()
        assert [item.to_dict() for item in record.annotation.characters]==before
        assert set(editor.current_tags)>=set(
            editor._character_view_service.analyze(
                record.annotation,[],
            ).suggested_values
        )
        assert editor._save_record()
        assert [item.to_dict() for item in record.annotation.characters]==before
        assert record.annotation.source["character_type"]=="Known character"
        assert {
            source_tag.display,hero_tag.display,rival_tag.display,
            outfit_tag.display,
        }<=set(record.annotation.sdxl_tags)

        editor._stage_clear_confirmed_data()
        assert editor.has_unsaved_changes()
        assert not editor._character_view.legacy_contexts
        assert editor._save_record()
        assert not record.annotation.characters
        assert "character_type" not in record.annotation.source
    finally:
        editor._confirm_discard=lambda:True
        editor.done(QDialog.Rejected)
        app.processEvents()


def test_image_editor_saves_system_relationships_to_exact_character_groups(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog

    from core import CharacterDatabase, ImageRecord, TagDatabase
    import qt_app.image_data_editor as editor_module

    class _NoMetadata:
        def __init__(self, *_args, **_kwargs):
            pass

        def is_available(self):
            return False

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", tmp_path / "categories.json")
    monkeypatch.setattr(editor_module, "MetadataSyncService", _NoMetadata)
    image = tmp_path / "character-groups.png"
    image.write_bytes(b"not a rendered preview")
    record = ImageRecord(image)
    knowledge = TagDatabase(tmp_path / "tags.json")
    large_breasts = knowledge.add_known_tag("large breasts", category="test")
    breasts = knowledge.add_known_tag("breasts", category="test")
    striped_shirt = knowledge.add_known_tag("blue striped shirt", category="test")
    shirt = knowledge.add_known_tag("shirt", category="test")
    large_breasts.parent_id = breasts.id
    striped_shirt.parent_id = shirt.id
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    assignment = record.annotation.add_character(role="subject")
    assignment.tags["appearance"] = ["large breasts"]
    assignment.tags["clothing"] = ["blue striped shirt"]
    monkeypatch.setattr(record, "save_sidecar", lambda **_kwargs: True)
    monkeypatch.setattr(record, "export_caption", lambda **_kwargs: True)

    editor = editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
    )
    editor.show()
    app.processEvents()
    try:
        by_name = {item.display: item for item in editor.related_tag_suggestions}
        assert by_name["breasts"].owner_id == assignment.id
        assert by_name["breasts"].owner_group == "appearance"
        assert by_name["shirt"].owner_id == assignment.id
        assert by_name["shirt"].owner_group == "clothing"
        assert len(editor.related_tag_editors)==1
        for related in editor.related_tag_editors:
            related.select_values(chip.value for chip in related._chips)
        editor._update_related_tag_actions()
        editor.confirm_tag_suggestions.click()
        app.processEvents()

        assert {
            (owner_id, group)
            for _kind, owner_id, group, _tag_id
            in editor._pending_scoped_tag_additions
        } == {
            (assignment.id, "appearance"),
            (assignment.id, "clothing"),
        }
        assert editor._save_record()
        assert assignment.tags["appearance"] == ["large breasts", "breasts"]
        assert assignment.tags["clothing"] == ["blue striped shirt", "shirt"]
        assert not record.annotation.sdxl_tags
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()


@pytest.mark.parametrize("with_incoming",[False,True])
def test_related_tag_tooltips_distinguish_the_same_tag_in_two_owner_scopes(
    monkeypatch, tmp_path, with_incoming,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog

    from core import CharacterDatabase, ImageRecord, TagDatabase
    import qt_app.image_data_editor as editor_module

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", tmp_path / "categories.json")
    image = tmp_path / "two-owner-scopes.png"
    image.write_bytes(b"not a rendered preview")
    record = ImageRecord(image)
    knowledge = TagDatabase(tmp_path / "tags.json")
    specific = knowledge.add_known_tag("large breasts", category="test")
    broader = knowledge.add_known_tag("breasts", category="test")
    specific.parent_id = broader.id
    if with_incoming:
        record.annotation.source["candidate_findings"]=[
            {"kind":"tag","value":broader.display,"sources":["AI Tags"]},
        ]
    first = record.annotation.add_character(role="first subject")
    second = record.annotation.add_character(role="second subject")
    first.tags["appearance"] = [specific.display]
    second.tags["appearance"] = [specific.display]
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()

    editor = editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
    )
    editor.show()
    app.processEvents()
    try:
        suggestions = [
            item for item in editor.related_tag_suggestions
            if item.display == broader.display
        ]
        assert len(suggestions) == 2
        assert len({item.scope for item in suggestions}) == 2
        matching = [
            (related, chip)
            for related in editor.related_tag_editors
            for chip in related._chips
            if chip.label.text() == broader.display and chip.value.startswith("related-review:")
        ]
        assert len(matching) == 2
        assert len(editor.pending_tag_chips._chips)==2+int(with_incoming)
        assert editor._related_suggestion_count==2
        tooltips = {chip.toolTip() for _related, chip in matching}
        assert all(
            "Suggested because: large breasts \u2192 breasts (Broader Tag)" in text
            for text in tooltips
        )
        assert all(any(f"Applies to: {scope}" in text for text in tooltips)
                   for scope in {item.scope for item in suggestions})
        assert all("Policy path:" not in text for text in tooltips)
        assert all("Supported by:" not in text for text in tooltips)
        assert all("Effective use:" not in text for text in tooltips)

        matching[0][0].select_values((matching[0][1].value,))
        selected = editor._selected_related_suggestions()
        assert len(selected) == 1
        selected_owner=selected[0].owner_id
        editor.related_tag_suggestions=tuple(reversed(editor.related_tag_suggestions))
        editor._refresh_pending_tag_surface()
        assert editor._selected_related_suggestions()[0].owner_id==selected_owner
        editor._refresh_suggestions()
        assert editor._selected_related_suggestions()[0].owner_id==selected_owner
        dragged=editor.pending_tag_chips._drag_values(editor.pending_tag_chips.selected_values()[0])
        editor._add_dropped_pending_tags(dragged)
        app.processEvents()
        assert {
            owner_id
            for _kind, owner_id, group, tag_id
            in editor._pending_scoped_tag_additions
            if group == "appearance" and tag_id == broader.id
        } == {selected_owner}
        before=list(editor._tag_history)
        editor._add_dropped_pending_tags(dragged)
        assert editor._tag_history==before  # stale row must not become a raw tag
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()


def test_image_editor_deduplicates_shared_character_source_outside_owner_scope(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog

    from core import CharacterDatabase, ImageRecord, TagDatabase
    import qt_app.image_data_editor as editor_module

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", tmp_path / "categories.json")
    image = tmp_path / "owners.png"
    image.write_bytes(b"not a rendered preview")
    record = ImageRecord(image)
    knowledge = TagDatabase(tmp_path / "tags.json")
    source_tag = knowledge.add_known_tag("Example Work", category="copyright_series")
    hero_tag = knowledge.add_known_tag("Example Hero", category="character_identity")
    rival_tag = knowledge.add_known_tag("Example Rival", category="character_identity")
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    source = characters.add_series("Example Work")
    hero = characters.add_character("Example Hero", series_id=source.id)
    rival = characters.add_character("Example Rival", series_id=source.id)
    source.knowledge_tag = {"tag_id": source_tag.id, "status": "reviewed"}
    hero.knowledge_tag = {"tag_id": hero_tag.id, "status": "reviewed"}
    rival.knowledge_tag = {"tag_id": rival_tag.id, "status": "reviewed"}
    hero_assignment = record.annotation.add_character(character_id=hero.id)
    rival_assignment = record.annotation.add_character(character_id=rival.id)

    editor = editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
    )
    editor.show()
    app.processEvents()
    try:
        before=[
            hero_assignment.to_dict(),rival_assignment.to_dict(),
        ]
        assert not editor.related_tag_suggestions
        assert editor._character_view.suggested_values.count(
            source_tag.display
        )==1
        assert set(editor._character_view.suggested_values)=={
            hero_tag.display,rival_tag.display,source_tag.display,
        }
        editor.stage_legacy_character_tags_button.click()
        app.processEvents()

        assert editor.current_tags.to_list().count(source_tag.display)==1
        assert not editor._pending_scoped_tag_additions
        assert [
            hero_assignment.to_dict(),rival_assignment.to_dict(),
        ]==before
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()


def test_image_editor_saves_related_tags_to_exact_structured_image_groups(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog

    from core import CharacterDatabase, ImageRecord, TagDatabase
    import qt_app.image_data_editor as editor_module

    class _NoMetadata:
        def __init__(self, *_args, **_kwargs):
            pass

        def is_available(self):
            return False

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", tmp_path / "categories.json")
    monkeypatch.setattr(editor_module, "MetadataSyncService", _NoMetadata)
    image = tmp_path / "structured-image-groups.png"
    image.write_bytes(b"not a rendered preview")
    record = ImageRecord(image)
    knowledge = TagDatabase(tmp_path / "tags.json")
    pairs = (
        ("wide composition", "composition"),
        ("city street", "street"),
        ("oil painting", "painting"),
        ("red prop", "prop"),
    )
    records = {}
    for specific, base in pairs:
        records[specific] = knowledge.add_known_tag(specific, category="test")
        records[base] = knowledge.add_known_tag(base, category="test")
        records[specific].parent_id = records[base].id
    record.annotation.global_tags["composition"] = ["wide composition"]
    record.annotation.scene["location"] = ["city street"]
    record.annotation.visual_style.style_tags = ["oil painting"]
    record.annotation.custom_groups["foreground props"] = ["red prop"]
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    monkeypatch.setattr(record, "save_sidecar", lambda **_kwargs: True)
    monkeypatch.setattr(record, "export_caption", lambda **_kwargs: True)

    editor = editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
    )
    editor.show()
    app.processEvents()
    try:
        by_name = {item.display: item for item in editor.related_tag_suggestions}
        assert by_name["composition"].owner_kind == "global"
        assert by_name["street"].owner_kind == "scene"
        assert by_name["painting"].owner_kind == "visual_style"
        assert by_name["prop"].owner_kind == "custom_group"
        for related in editor.related_tag_editors:
            related.select_values(chip.value for chip in related._chips)
        editor._update_related_tag_actions()
        editor.confirm_tag_suggestions.click()
        app.processEvents()

        assert {
            (kind, group)
            for kind, _owner_id, group, _tag_id
            in editor._pending_scoped_tag_additions
        } == {
            ("global", "composition"),
            ("scene", "location"),
            ("visual_style", "style_tags"),
            ("custom_group", "foreground props"),
        }
        assert editor._save_record()
        assert record.annotation.global_tags["composition"] == [
            "wide composition",
            "composition",
        ]
        assert record.annotation.scene["location"] == ["city street", "street"]
        assert record.annotation.visual_style.style_tags == [
            "oil painting",
            "painting",
        ]
        assert record.annotation.custom_groups["foreground props"] == [
            "red prop",
            "prop",
        ]
        assert not record.annotation.sdxl_tags
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()


def test_image_editor_saves_related_tags_to_the_exact_object_assignment(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog

    from core import CharacterDatabase, ImageRecord, TagDatabase
    import qt_app.image_data_editor as editor_module

    class _NoMetadata:
        def __init__(self, *_args, **_kwargs):
            pass

        def is_available(self):
            return False

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", tmp_path / "categories.json")
    monkeypatch.setattr(editor_module, "MetadataSyncService", _NoMetadata)
    image = tmp_path / "object-assignment.png"
    image.write_bytes(b"not a rendered preview")
    record = ImageRecord(image)
    knowledge = TagDatabase(tmp_path / "tags.json")
    striped_shirt = knowledge.add_known_tag("blue striped shirt", category="test")
    shirt = knowledge.add_known_tag("shirt", category="test")
    buttons = knowledge.add_known_tag("buttons", category="test")
    striped_shirt.parent_id = shirt.id
    assignment = record.annotation.add_object(
        identity_tag_id=striped_shirt.id,
        identity_tag=striped_shirt.display,
    )
    assignment.tags = [buttons.display]
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    monkeypatch.setattr(record, "save_sidecar", lambda **_kwargs: True)
    monkeypatch.setattr(record, "export_caption", lambda **_kwargs: True)

    editor = editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
    )
    editor.show()
    app.processEvents()
    try:
        suggestion = next(
            item
            for item in editor.related_tag_suggestions
            if item.display == "shirt"
        )
        assert suggestion.owner_kind == "object"
        assert suggestion.owner_id == assignment.id
        assert suggestion.owner_group == "tags"
        assert suggestion.scope == "Object 1 \u2014 blue striped shirt"
        assert not hasattr(editor, "objects_tab")
        assert not hasattr(editor, "object_assignment")
        assert [item.to_dict() for item in editor._working_objects] == [
            assignment.to_dict()
        ]

        related = next(
            item
            for item in editor.related_tag_editors
            if suggestion in editor._related_editor_suggestions[id(item)]
        )
        select_labels(related,("shirt",))
        editor._update_related_tag_actions()
        editor.confirm_tag_suggestions.click()
        app.processEvents()

        assert (
            "object",
            assignment.id,
            "tags",
            shirt.id,
        ) in editor._pending_scoped_tag_additions
        assert editor._save_record()
        saved = record.annotation.get_object(assignment.id)
        assert saved is not None
        assert saved.identity_tag == "blue striped shirt"
        assert saved.tags == ["buttons", "shirt"]
        assert not record.annotation.sdxl_tags
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()


def test_visual_runner_tracks_current_editor_widgets_and_async_ingest_state():
    from pathlib import Path

    source=(Path(__file__).parents[1]/"qt_visual_test.py").read_text(
        encoding="utf-8"
    )
    for retired_reference in (
        "editor.objects_tab",
        "editor.object_assignment",
        "editor.object_identity_chips",
        "editor.object_tag_chips",
        "editor.review_findings_tab",
        "editor.confirmed_tags_label",
        "editor.confirmed_tag_chips",
        "editor.findings_empty",
        "editor.findings_group",
    ):
        assert retired_reference not in source
    assert "retained_objects=tuple(editor._working_objects)" in source
    assert "score_markers=(" in source
    assert "all(marker in score_explanation for marker in score_markers)" in source
    assert "visual_default_relationships=(" in source
    assert "aqua_policy=knowledge._modifier_policy_service.effective_for_tag(aqua.id)" in source
    assert "startswith(\"[{Color}] [{Material}]\")" not in source
    assert "projection_reference=reference" in source
    assert "next(iter(dataset.dataset.images),None)" not in source
    assert source.index("visual_dataset_profile=LibraryProfile.create(")<source.index(
        "projection_reference=reference"
    )
    assert "window.dataset_page.open_function(" not in source
    assert 'visual_training_source=OUTPUT/"full-training-export-library"' in source
    assert "visual_training_registry=dataset.settings.library_registry()" not in source
    assert "1080p_setup_preparation_permissive" not in source
    assert "Setup still exposes retired AI Tag behavior controls" in source
    assert '"1080p_dataset_exact_training_exclusion"' in source


def test_object_related_tag_ingress_restores_ignore_and_remains_undoable(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog

    from core import CharacterDatabase, ImageRecord, TagDatabase
    import qt_app.image_data_editor as editor_module

    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", tmp_path / "categories.json")
    image = tmp_path / "object-ingress.png"
    image.write_bytes(b"not a rendered preview")
    record = ImageRecord(image)
    knowledge = TagDatabase(tmp_path / "tags.json")
    vase = knowledge.add_known_tag("vase", category="test")
    container = knowledge.add_known_tag("container", category="test")
    vase.parent_id = container.id
    assignment = record.annotation.add_object(
        identity_tag_id=vase.id,
        identity_tag=vase.display,
    )
    record.annotation.source["rejected_tags"] = [container.display]
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()

    editor = editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
        image_knowledge_only=True,
    )
    restored = []
    monkeypatch.setattr(
        editor,
        "_confirm_restore_ignored_tags",
        lambda values: restored.append(tuple(values)) or True,
    )
    editor.show()
    app.processEvents()
    try:
        assert not editor.related_tag_suggestions
        # The UI hides ignores, but a previously obtained proposal still has to
        # restore the current decision before ingress can confirm it.
        suggestion = next(
            item
            for item in editor._related_tag_service.suggest(
                (),annotation=editor._related_annotation_state(),
            )
            if item.owner_kind == "object" and item.display == "container"
        )
        assert editor._stage_add_related_suggestions((suggestion,)) == ("container",)
        assert restored == [("container",)]
        assert editor.pending_restored_tags == {"container"}
        assert editor.current_tags.to_list() == ["vase", "container"]
        assert record.annotation.source["rejected_tags"] == ["container"]

        editor._undo_tag_change()
        assert [item.to_dict() for item in editor._working_objects] == [
            assignment.to_dict()
        ]
        assert editor.current_tags.to_list() == ["vase"]
        assert editor.pending_restored_tags == set()
        assert editor._scoped_ingress_restore_states == {}
        assert record.annotation.source["rejected_tags"] == ["container"]

        assert editor._stage_add_related_suggestions((suggestion,)) == ("container",)
        assert editor.pending_restored_tags == {"container"}
        assert editor._save_record()
        reloaded = ImageRecord(image)
        saved = reloaded.annotation.get_object(assignment.id)
        assert saved is not None
        assert saved.identity_tag == "vase"
        assert saved.tags == ["container"]
        assert reloaded.annotation.source["rejected_tags"] == []
        assert editor.pending_restored_tags == set()
        assert editor._scoped_ingress_restore_states == {}
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()
