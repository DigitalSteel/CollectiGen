"""Mode-accurate original picker heading and focused Help; no identity writer."""
from types import SimpleNamespace as NS
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QLabel
from qt_app.tag_relationship_editor import TagReferencePickerDialog
from test_tag_reference_picker_layout_ui import knowledge
from test_learning_focused_help_ui import capture,wait_for
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.mark.parametrize('allow_creation',[False,True])
@pytest.mark.parametrize('theme',['light','dark'])
def test_original_picker_heading_help_and_return_follow_existing_mode(qt_test_scope,monkeypatch,theme,allow_creation,guided_source_font):
    from qt_app import tag_relationship_editor as module
    from qt_app.theme import apply_theme
    def forbidden(*args,**kwargs):pytest.fail('Identity planning/creation, Automation or recovery excluded from heading correction')
    monkeypatch.setattr(module,'active_automation_engine',forbidden)
    apply_theme(qt_test_scope.app,theme);k=knowledge();before={key:value.to_dict() for key,value in k.tags.items()}
    # Creation-enabled display regression uses an explicit refusal adapter; only
    # an existing exact identity is selected. Creation itself is not qualified.
    identity=NS(plan=forbidden,commit=forbidden,require_existing=forbidden)
    d=TagReferencePickerDialog(k,None,title='Choose Context Owner Tag',exclude_ids=('excluded',),category_ids=('scene',),allow_identity_creation=allow_creation,identity_service=identity if allow_creation else None)
    qt_test_scope.show(d,size=(760,560));finished=[];d.finished.connect(finished.append)
    expected='Choose or create a reusable Tag' if allow_creation else 'Choose an existing reusable Tag'
    group=theme+('-create-enabled' if allow_creation else '-existing-only')
    try:
        heading=next(label for label in d.findChildren(QLabel) if label.objectName()=='sectionTitle')
        assert heading.text()==d.help_button.help_title==expected
        assert d.help_button.accessibleName()=='Help for '+expected
        assert d.windowTitle()=='Choose Context Owner Tag'
        assert d.allow_identity_creation is allow_creation and not d.create_exact_button.isVisible()
        assert d.model.rowCount()==2 and not d.model.index_for_id('excluded').isValid()
        search='' if allow_creation else 'Synthetic landscape'
        if search:d.search.setFocus();QTest.keyClicks(d.search,search);qt_test_scope.app.processEvents()
        index=d.model.index_for_id('landscape');d.results.scrollTo(index)
        QTest.mouseClick(d.results.viewport(),Qt.LeftButton,pos=d.results.visualRect(index).center());qt_test_scope.app.processEvents()
        assert d.model.rowCount()==(2 if allow_creation else 1) and d.selected_tag_id()=='landscape'
        capture(d,group,'00_mode_heading')
        d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus)
        QTest.keyClick(d.help_button,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
        guide=d.help_button._help_dialog
        assert guide.windowTitle()==expected+' Help'
        assert guide.guide.accessibleName()==expected+' help'
        assert guide.guide.toPlainText() and d.search.text()==search
        capture(guide,group,'01_matching_focused_help')
        guide.close();qt_test_scope.app.processEvents()
        assert d.isVisible() and d.search.text()==search
        assert d.selected_tag_id()=='landscape' and heading.text()==expected
        d.choose_button.click();assert finished==[QDialog.Accepted]
        assert d.selected_tag_id()=='landscape' and not d.created_tag_ids() and not d.identity_outcomes()
        assert {key:value.to_dict() for key,value in k.tags.items()}==before
    finally:
        if d.help_button._help_dialog is not None:d.help_button._help_dialog.close()
        d.close();qt_test_scope.app.processEvents()
