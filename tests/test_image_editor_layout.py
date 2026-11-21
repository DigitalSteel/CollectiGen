"""Responsive Tag workspace regressions, using generated records only."""

import json
import os
from pathlib import Path

import pytest


@pytest.fixture
def tag_workspace(monkeypatch,tmp_path,request):
    from PySide6.QtCore import QCoreApplication,QEvent
    from PySide6.QtGui import QFont,QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core import AppSettings,CharacterDatabase,ImageRecord,TagDatabase
    import qt_app.image_data_editor as module
    from qt_app.theme import apply_theme

    app=QApplication.instance() or QApplication([])
    old_font=app.font(); old_palette=app.palette(); old_stylesheet=app.styleSheet()
    # Windows' offscreen backend does not always discover system fonts.
    for filename in ("segoeui.ttf","segoeuib.ttf"):
        font_path=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/filename
        if font_path.is_file():
            QFontDatabase.addApplicationFont(str(font_path))
    app.setFont(QFont("Segoe UI",10))
    app.setStyle("Fusion")
    parameters=getattr(getattr(request.node,"callspec",None),"params",{})
    apply_theme(app,parameters.get("theme","system"),parameters.get("color_blind",False))
    monkeypatch.setattr(module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"synthetic-tag-layout.png"
    image.write_bytes(b"synthetic fixture without image pixels")
    record=ImageRecord(image)
    confirmed=[f"confirmed tag {index:02}" for index in range(40)]
    pending=[f"pending tag {index:02}" for index in range(25)]
    record.annotation.sdxl_tags=confirmed
    record.annotation.source["candidate_findings"]=[
        {"kind":"tag","value":value,"sources":["AI Tags"]}
        for value in pending
    ]
    knowledge=TagDatabase(tmp_path/"tags.json")
    for value in confirmed+pending:
        knowledge.add_known_tag(value,category="general")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,settings=AppSettings(),
        allow_ai=False,image_knowledge_only=True,source_correction_available=True,
    )
    yield app,editor,confirmed,pending
    editor._confirm_discard=lambda:True
    editor.close(); app.processEvents()
    editor.deleteLater()
    QCoreApplication.sendPostedEvents(editor,QEvent.DeferredDelete)
    app.setFont(old_font); app.setPalette(old_palette); app.setStyleSheet(old_stylesheet)


def settle(app):
    from PySide6.QtTest import QTest
    QTest.qWait(40)
    app.processEvents()


def test_tag_workspace_resizes_without_losing_work(tag_workspace):
    from PySide6.QtCore import Qt

    app,editor,confirmed,pending=tag_workspace
    editor.resize(1920,1000); editor.show(); settle(app)
    split=editor.tag_workspace_splitter
    assert split.orientation()==Qt.Horizontal
    assert editor.tag_activity_tabs.geometry().right()<editor.confirmed_tags_scroll.x()
    editor.tag_chips.select_values(confirmed[:2])
    editor.pending_tag_chips.select_values(pending[:2])
    split.moveSplitter(740,1); settle(app)
    chosen=split.sizes()
    editor._refresh_tag_lists(); settle(app)
    assert split.sizes()==chosen
    assert editor.tag_chips.selected_values()==tuple(confirmed[:2])
    assert editor._selected_pending_tag_values()==tuple(pending[:2])

    editor.resize(1180,760); settle(app)
    assert editor.width()==1180
    assert split.orientation()==Qt.Horizontal
    assert editor.tag_activity_tabs.geometry().right()<editor.confirmed_tags_scroll.x()
    editor.resize(940,760); settle(app)
    assert split.orientation()==Qt.Vertical
    assert editor.confirmed_tags_scroll.geometry().bottom()<editor.tag_activity_tabs.y()
    assert editor.confirmed_tags_scroll.height()>=190
    assert editor.tag_activity_tabs.height()>=170
    editor.resize(1920,1000); settle(app)
    assert split.orientation()==Qt.Horizontal
    assert split.sizes()==chosen
    assert editor.tag_chips.selected_values()==tuple(confirmed[:2])
    assert editor._selected_pending_tag_values()==tuple(pending[:2])
    editor.confirm_tag_suggestions.click(); settle(app)
    assert set(pending[:2])<=set(editor.current_tags)
    assert editor.record.annotation.sdxl_tags==confirmed
    editor._undo_tag_change(); settle(app)
    assert not set(pending[:2])&set(editor.current_tags)


@pytest.mark.parametrize("size",[(940,760),(1180,760),(1920,1000),(2346,1564)])
@pytest.mark.parametrize("theme,color_blind",[("light",False),("dark",False),("dark",True)])
def test_tag_workspace_actions_remain_reachable(tag_workspace,size,theme,color_blind):
    from PySide6.QtCore import QPoint
    from qt_app.theme import apply_theme

    app,editor,confirmed,pending=tag_workspace
    editor.resize(*size); editor.show(); settle(app)
    editor.pending_tag_chips.select_values(pending[:2]); settle(app)
    page=editor.pending_tags_page
    footer=editor.pending_tag_footer
    for button in (
        editor.confirm_tag_suggestions,editor.dismiss_tag_suggestions,
        editor.ignore_tag_suggestions,
    ):
        rect=button.rect().translated(button.mapTo(page,QPoint(0,0)))
        assert button.isVisibleTo(editor)
        assert page.rect().contains(rect),(size,button.text(),rect,page.rect())
        assert button.width()>=button.sizeHint().width()
    # Source corrections are exposed only for a uniquely matching source value.
    # This generated Image Knowledge fixture has no dataset-owned TXT or Metadata.
    for button in (
        editor.remove_pending_from_training_txt_button,
        editor.remove_pending_from_metadata_button,
    ):
        assert not button.isVisibleTo(editor)
        assert not button.isEnabled()
    before=footer.geometry()
    scroll=editor.pending_tags_scroll.verticalScrollBar()
    scroll.setValue(scroll.maximum())
    confirmed_scroll=editor.tag_chips.scroll.verticalScrollBar()
    confirmed_scroll.setValue(confirmed_scroll.maximum()); settle(app)
    assert footer.geometry()==before
    capture_root=os.environ.get("COLLECTIGEN_TAG_LAYOUT_CAPTURES")
    if capture_root:
        from tools.test_evidence import build_test_evidence
        from version import VERSION
        output=Path(capture_root)
        output.mkdir(parents=True,exist_ok=True)
        name=f"{size[0]}x{size[1]}-{theme}-cb{int(color_blind)}"
        scroll.setValue(0); confirmed_scroll.setValue(0); settle(app)
        assert editor.grab().save(str(output/f"{name}.png"))
        evidence=build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__))
        evidence.update({"size":size,"theme":theme,"color_blind":color_blind,"layout":editor.tag_workspace_splitter.orientation().name})
        (output/f"{name}.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
    editor.tag_palette.filter_toggle.setChecked(True); settle(app)
    for control in (editor.tag_palette.search,editor.tag_root_category,
                    editor.tag_palette.availability,editor.tag_palette.main,
                    editor.tag_palette.child,editor.reset_tag_filters_button):
        rect=control.rect().translated(control.mapTo(editor,QPoint(0,0)))
        assert control.isVisibleTo(editor)
        assert editor.rect().contains(rect)
        assert rect.bottom()<editor.tag_workspace_splitter.mapTo(editor,QPoint(0,0)).y()
    if capture_root:
        assert editor.grab().save(str(output/f"{name}-filters.png"))
    apply_theme(app,"system")


def test_default_size_add_tags_keeps_both_panes_usable(tag_workspace):
    from PySide6.QtCore import QPoint,Qt

    app,editor,confirmed,pending=tag_workspace
    editor.resize(1180,760); editor.show(); settle(app)
    editor.tag_activity_tabs.setCurrentWidget(editor.available_tags_group)
    settle(app)
    assert editor.tag_workspace_splitter.orientation()==Qt.Horizontal
    assert editor.tag_activity_tabs.geometry().right()<editor.confirmed_tags_scroll.x()
    page=editor.available_tags_group
    for button in (editor.create_tag_button,editor.add_exact_tags_button,
                   editor.add_palette_selected_button):
        page.ensureWidgetVisible(button); settle(app)
        rect=button.rect().translated(button.mapTo(page.viewport(),QPoint(0,0)))
        assert page.viewport().rect().contains(rect)
        assert button.width()>=button.sizeHint().width()
    from PySide6.QtTest import QTest
    for value in pending[:2]:
        chip=next(chip for chip in editor.tag_palette._buttons if chip.value==value)
        QTest.mouseClick(chip,Qt.LeftButton,Qt.ControlModifier)
    editor.add_palette_selected_button.click(); settle(app)
    assert set(pending[:2])<=set(editor.current_tags)
    assert editor.record.annotation.sdxl_tags==confirmed
    editor._undo_tag_change(); settle(app)
    assert not set(pending[:2])&set(editor.current_tags)


def test_confirmed_conflict_summary_discloses_full_details(tag_workspace,monkeypatch):
    from types import SimpleNamespace

    app,editor,confirmed,pending=tag_workspace
    explanation="Possible contrary lengths. Assign each Tag to its subject before removing anything."
    monkeypatch.setattr(editor,"_conflicts_for_tags",lambda values:[
        SimpleNamespace(message=explanation,found_tags=tuple(confirmed[:2]))
    ])
    editor._refresh_confirmed_tag_surface()
    editor.resize(1920,1000); editor.show(); settle(app)
    assert "1 conflict group" in editor.confirmed_conflict_status.text()
    assert explanation not in editor.confirmed_conflict_status.text()
    assert editor.confirmed_conflict_status.toolTip()==explanation
    assert editor.confirmed_conflict_status.accessibleDescription()==explanation
    assert editor.confirmed_conflict_details.isHidden()
    editor.show_confirmed_conflicts_button.click(); settle(app)
    assert editor.confirmed_conflict_details.isVisibleTo(editor)
    assert editor.confirmed_conflict_details.text()==explanation
    assert {chip.value for chip in editor.tag_chips._chips}==set(confirmed[:2])
    editor.confirmed_tag_filter.setCurrentIndex(editor.confirmed_tag_filter.findData("all"))
    assert editor.confirmed_conflict_details.isHidden()


@pytest.mark.parametrize("subject_tags,ambiguous",[
    (["1boy","1girl"],True),
    (["3girls"],True),
    (["solo","1girl"],False),
])
@pytest.mark.parametrize("theme",["dark"])
def test_hair_lengths_use_actual_subject_classification(tag_workspace,subject_tags,ambiguous,theme):
    from core.conflict_rules import ConflictRule,ConflictRuleEngine
    from core.tag_collection import TagCollection

    app,editor,_confirmed,_pending=tag_workspace
    editor.automation_engine.conflicts=ConflictRuleEngine([
        ConflictRule("hair",["short hair","long hair"],scope="same_character",
                     label="Conflicting hair lengths on one character"),
    ])
    values=[*subject_tags,"short hair","long hair"]
    for value in values:
        editor.knowledge.add_known_tag(value,category="general")
    editor.current_tags=TagCollection(values)
    editor._refresh_confirmed_tag_surface()
    editor.resize(1920,1000); editor.show(); settle(app)
    tab=editor.tabs.indexOf(editor.image_data_tab)
    chips={chip.value:chip for chip in editor.tag_chips._chips}
    if ambiguous:
        assert editor._confirmed_conflict_count==0
        assert editor._confirmed_ownership_count==1
        assert "1 ownership check" in editor.tabs.tabText(tab)
        assert "conflict" not in editor.tabs.tabText(tab).lower()
        assert "⚠" not in editor.confirmed_conflict_status.text()
        for value in ("short hair","long hair"):
            assert chips[value]._state_indicator[0]=="Subject ownership unclear"
            assert chips[value]._state_indicator[2:]==("solid","i")
            assert "not a proven conflict" in chips[value].toolTip()
            assert "Subject ownership unclear" in chips[value].accessibleName()
    else:
        assert editor._confirmed_conflict_count==1
        assert editor._confirmed_ownership_count==0
        assert "1 conflict" in editor.tabs.tabText(tab)
        assert chips["short hair"]._state_indicator[0]=="Conflict needing review"
    editor.show_confirmed_conflicts_button.click(); settle(app)
    assert {chip.value for chip in editor.tag_chips._chips}=={"short hair","long hair"}
    assert editor.current_tags.to_list()==values
    assert editor.confirmed_conflict_details.isVisibleTo(editor)
    assert editor.show_confirmed_conflicts_button.width()>=editor.show_confirmed_conflicts_button.sizeHint().width()
    capture_root=os.environ.get("COLLECTIGEN_TAG_LAYOUT_CAPTURES")
    if capture_root and ambiguous and subject_tags==["1boy","1girl"]:
        from tools.test_evidence import build_test_evidence
        from version import VERSION
        output=Path(capture_root); output.mkdir(parents=True,exist_ok=True)
        assert editor.grab().save(str(output/"hair-ownership-1920x1000.png"))
        evidence=build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__))
        (output/"hair-ownership-1920x1000.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")


def test_mixed_ownership_and_conflicts_keep_definite_chip_priority(tag_workspace,monkeypatch):
    from core.conflict_rules import ConflictMatch,ConflictRule

    app,editor,confirmed,pending=tag_workspace
    rule=ConflictRule("test",[],scope="same_character")
    matches=[
        ConflictMatch(rule,[confirmed[0],pending[0]],ambiguous=True),
        ConflictMatch(rule,[confirmed[0],pending[1]],character_slot=1),
    ]
    monkeypatch.setattr(editor,"_conflicts_for_tags",lambda values:tuple(matches))
    editor._refresh_confirmed_tag_surface()
    editor._refresh_pending_tag_surface()
    settle(app)
    assert editor._confirmed_conflict_count==1
    assert editor._confirmed_ownership_count==1
    assert "1 conflict group(s); 1 ownership check(s)" in editor.confirmed_conflict_status.text()
    chips={chip.value:chip for chip in editor.tag_chips._chips}
    assert chips[confirmed[0]]._state_indicator[0]=="Conflict needing review"
    pending_chips={chip.value:chip for chip in editor.pending_tag_chips._chips}
    assert pending_chips[pending[0]]._state_indicator[0]=="Subject ownership unclear"
    assert pending_chips[pending[1]]._state_indicator[0]=="Conflict needing review"
    assert "1 conflict group(s); 1 ownership check(s)" in editor.pending_tag_conflict_status.text()
    # A refresh after resolution must remove stale ownership counts and wording.
    monkeypatch.setattr(editor,"_conflicts_for_tags",lambda values:())
    editor._refresh_confirmed_tag_surface()
    assert editor._confirmed_ownership_count==0
    assert "ownership" not in editor.tabs.tabText(editor.tabs.indexOf(editor.image_data_tab))


def test_shared_filters_cover_confirmed_pending_related_and_palette(tag_workspace):
    from PySide6.QtTest import QTest

    app,editor,confirmed,pending=tag_workspace
    for values in (confirmed,pending):
        editor.knowledge.find(values[0]).category="appearance_eyes"
        editor.knowledge.find(values[1]).category="clothing_tops"
        editor.knowledge.find(values[2]).category="appearance_hair"
    related=editor.knowledge.add_known_tag("related appearance",category="appearance_eyes")
    other=editor.knowledge.add_known_tag("related clothing",category="clothing_tops")
    editor.knowledge.find(confirmed[0]).implies=[related.id,other.id]
    editor.refresh_system_knowledge()
    editor.resize(1920,1000); editor.show(); settle(app)

    def shown():
        return (
            {chip.value for chip in editor.tag_chips._chips},
            {chip.value for chip in editor.pending_tag_chips._chips if chip.value in pending},
            {item.display for item in editor._related_review_rows.values()},
            {record.display for record in editor.tag_palette._records()},
        )

    editor.pending_tag_chips.select_values([pending[1]])
    editor.tag_root_category.setCurrentIndex(editor.tag_root_category.findData("appearance"))
    settle(app)
    views=shown()
    assert views[0]=={confirmed[0],confirmed[2]}
    assert views[1]=={pending[0],pending[2]}
    assert views[2]=={related.display}
    assert views[3]=={pending[0],pending[2],related.display}
    assert {item.display for item in editor._safe_related_suggestions()}<={related.display}
    assert editor._selected_pending_tag_values()==()
    assert not editor.confirm_tag_suggestions.isEnabled()
    editor.tag_palette.child.setCurrentIndex(editor.tag_palette.child.findData("appearance_eyes"))
    settle(app)
    assert shown()[0]=={confirmed[0]}
    assert shown()[1]=={pending[0]}

    editor.tag_palette.search.setText("tag 00"); QTest.qWait(220); settle(app)
    assert shown()==({confirmed[0]},{pending[0]},set(),{pending[0]})
    editor.tag_activity_tabs.setCurrentWidget(editor.available_tags_group); settle(app)
    assert editor.tag_palette.search.text()=="tag 00"
    assert shown()==({confirmed[0]},{pending[0]},set(),{pending[0]})
    editor.tag_activity_tabs.setCurrentWidget(editor.pending_tags_page)
    editor.tag_palette.search.setText("no matching tags"); QTest.qWait(220); settle(app)
    assert all(not values for values in shown())
    assert editor.pending_tag_footer.isHidden()
    assert editor.pending_tag_empty.text()=="No Tags match these filters."
    assert "0 of" in editor.tag_activity_tabs.tabText(0)
    assert editor.record.annotation.sdxl_tags==confirmed
    editor.reset_tag_filters_button.click(); settle(app)
    assert shown()[0]==set(confirmed)
    assert shown()[1]==set(pending)
    for value in (confirmed[0],pending[0],related.display):
        editor.knowledge.find(value).aliases=[f"unifying alias for {value}"]
    editor.knowledge._rebuild_lookup(); editor.refresh_system_knowledge()
    editor.tag_palette.search.setText("unifying"); QTest.qWait(220); settle(app)
    assert shown()==({confirmed[0]},{pending[0]},{related.display},{pending[0],related.display})


def test_shared_favorites_refresh_and_conflicts_never_act_on_hidden_tags(tag_workspace,monkeypatch):
    from types import SimpleNamespace

    app,editor,confirmed,pending=tag_workspace
    editor._favorite_tags=[confirmed[0],pending[0]]
    editor._refresh_tag_lists()
    editor.tag_palette.main.setCurrentIndex(editor.tag_palette.main.findData("__favorites__"))
    assert {chip.value for chip in editor.tag_chips._chips}=={confirmed[0]}
    assert {chip.value for chip in editor.pending_tag_chips._chips}=={pending[0]}
    editor._favorite_tags=[confirmed[1],pending[1]]
    editor._refresh_tag_lists()
    assert {chip.value for chip in editor.tag_chips._chips}=={confirmed[1]}
    assert {chip.value for chip in editor.pending_tag_chips._chips}=={pending[1]}
    editor._reset_shared_tag_filters()
    monkeypatch.setattr(editor,"_conflicts_for_tags",lambda values:[
        SimpleNamespace(message="Synthetic conflict",found_tags=(confirmed[0],pending[0]))
    ])
    monkeypatch.setattr(editor,"_palette_conflicts",lambda values:{pending[0]:("Synthetic conflict",)})
    editor._refresh_tag_lists()
    editor.tag_conflict_filter.setCurrentIndex(editor.tag_conflict_filter.findData("conflicts"))
    assert {chip.value for chip in editor.tag_chips._chips}=={confirmed[0]}
    assert {chip.value for chip in editor.pending_tag_chips._chips}=={pending[0]}
    assert {record.display for record in editor.tag_palette._records()}=={pending[0]}
    editor.pending_tag_chips.select_values([pending[0]])
    editor.tag_conflict_filter.setCurrentIndex(editor.tag_conflict_filter.findData("clear"))
    assert editor._selected_pending_tag_values()==()
    assert not editor.confirm_tag_suggestions.isEnabled()
    assert confirmed[0] not in {chip.value for chip in editor.tag_chips._chips}
    assert pending[0] not in {chip.value for chip in editor.pending_tag_chips._chips}


@pytest.mark.parametrize("theme,color_blind",[("light",False),("dark",False),("dark",True)])
@pytest.mark.parametrize("overlap",[False,True])
def test_unified_pending_flow_at_1080p(tag_workspace,theme,color_blind,overlap):
    from PySide6.QtCore import QPoint
    from qt_app.tag_editor import TagChipEditor
    app,editor,confirmed,pending=tag_workspace
    base=(editor.knowledge.find(pending[0]) if overlap else
          editor.knowledge.add_known_tag("related sample",category="appearance_eyes"))
    editor.knowledge.find(confirmed[0]).implies=[base.id]
    editor.refresh_system_knowledge()
    editor.resize(1180,760); editor.show(); settle(app)
    chips=editor.pending_tag_chips
    assert editor.pending_tags_group.findChildren(TagChipEditor)==[chips]
    assert len(chips._chips)==len(pending)+int(not overlap)
    supported=[chip for chip in chips._chips if chip.label.text()==base.display]
    assert len(supported)==1
    assert "Suggested because:" in supported[0].toolTip()
    assert not supported[0]._state_indicator[0]
    if overlap:assert "AI Tags" in supported[0].toolTip()
    footer=editor.pending_tag_footer
    rect=footer.rect().translated(footer.mapTo(editor,QPoint(0,0)))
    assert editor.rect().contains(rect)
    capture_root=os.environ.get("COLLECTIGEN_TAG_LAYOUT_CAPTURES")
    if capture_root:
        from tools.test_evidence import build_test_evidence
        from version import VERSION
        output=Path(capture_root); output.mkdir(parents=True,exist_ok=True)
        name=f"unified-1180x760-{theme}-cb{int(color_blind)}-overlap{int(overlap)}"
        assert editor.grab().save(str(output/f"{name}.png"))
        evidence=build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__))
        evidence.update({"size":[1180,760],"theme":theme,"color_blind":color_blind})
        (output/f"{name}.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
