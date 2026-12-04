"""Named definition editor with explicit synthetic registry; no real profiles or browsing."""
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox,QPushButton,QMessageBox
from shiboken6 import isValid
from core.library_profiles import LibraryProfile,LibraryProfileRegistry
from qt_app.library_profile_dialog import LibraryProfileDialog
from test_learning_focused_help_ui import library,wait_for,capture


def type_text(field,text):
    field.setFocus();QTest.keyClick(field,Qt.Key_A,Qt.ControlModifier)
    if text:QTest.keyClicks(field,text)
    else:QTest.keyClick(field,Qt.Key_Backspace)


def choose(combo,index):
    QTest.mouseClick(combo,Qt.LeftButton);wait_for(combo.view().isVisible)
    view=combo.view();QTest.keyClick(view,Qt.Key_Home)
    for _ in range(index):QTest.keyClick(view,Qt.Key_Down)
    QTest.keyClick(view,Qt.Key_Return)
    assert combo.currentIndex()==index


def make(scope,tmp_path,profile=None):
    registry=LibraryProfileRegistry([profile] if profile is not None else [])
    dialog=scope.show(LibraryProfileDialog(registry,profile=profile),size=(760,440))
    if profile is None:
        type_text(dialog.name,'Synthetic Collection');type_text(dialog.root,str(tmp_path/'candidate'))
    return dialog,registry


def button(dialog,role):return dialog.findChild(QDialogButtonBox).button(role)


def read(dialog,library):
    guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    return guide,library[1][0]


def test_profile_article_exact_reviewed_body():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    j=json.loads((Path(__file__).resolve().parents[1]/'resources/learning/bundled_topics.json').read_text(encoding='utf-8'))
    a=next(a for a in j['topics'] if a['topic_id']=='learning:library-profile')
    assert a['body']==SECTION_HELP['library-profile'] and a['review_state']=='reviewed-source'
    assert LEARNING_CONTEXT_TOPICS['library-profile']==a['topic_id'] and a['license']=='CC-BY-SA-4.0'
    for text in ['No ordinary rating limit','Mark Reviewed','does not migrate','absolute','explicitly retry']:
        assert text in a['body']


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('entry',['button','f1'])
def test_profile_reading_preserves_draft_then_returns_exact_candidate(qt_test_scope,library,tmp_path,theme,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);dialog,registry=make(qt_test_scope,tmp_path)
    # Visible keyboard changes emit activated: explicit safety choice survives later type changes.
    choose(dialog.role,1);assert dialog.share_safety.currentData()=='through_questionable'
    choose(dialog.share_safety,3);choose(dialog.role,2)
    assert dialog.share_safety.currentData()=='general_only'
    before=registry.to_dicts();draft=(dialog.name.text(),dialog.root.text(),dialog.role.currentData(),dialog.share_safety.currentData())
    group=theme+'-profile'
    if entry=='f1':
        capture(dialog,group,'01_definition_draft');dialog.activateWindow();dialog.name.setFocus();wait_for(dialog.name.hasFocus);QTest.keyClick(dialog.name,Qt.Key_F1)
    else:QTest.mouseClick(dialog.help_button,Qt.LeftButton)
    wait_for(lambda:dialog.help_button._help_dialog is not None)
    if entry=='f1':capture(dialog.help_button._help_dialog,group,'02_exact_guide')
    guide,reading=read(dialog,library);reader=reading._reader
    assert reading._context=='library-profile' and reading._current.topic.topic_id=='learning:library-profile'
    if entry=='f1':capture(reader,group,'03_source_qualified_article')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Save');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert 'Match ' in reader.find_status.text()
    if entry=='f1':capture(reader,group,'04_find_save_authority')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible());reading.close();guide.close()
    assert (dialog.name.text(),dialog.root.text(),dialog.role.currentData(),dialog.share_safety.currentData())==draft
    assert registry.to_dicts()==before and dialog.profile is None
    if entry=='f1':capture(dialog,group,'05_retained_definition_before_save')
    QTest.mouseClick(button(dialog,QDialogButtonBox.Save),Qt.LeftButton)
    assert not dialog.isVisible() and dialog.profile is not None and registry.to_dicts()==before
    assert (dialog.profile.name,dialog.profile.root,dialog.profile.role,dialog.profile.share_safety_policy)==draft
    # Explicit test adapter round-trip, not real Setup/AppSettings persistence.
    p=tmp_path/'returned-definition.json';p.write_text(json.dumps(dialog.profile.to_dict()),encoding='utf-8')
    assert LibraryProfile.from_dict(json.loads(p.read_text())).to_dict()==dialog.profile.to_dict()


@pytest.mark.parametrize('theme',['dark','light'])
def test_profile_validation_correction_and_edit_preserve_identity(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    from qt_app.status_notifications import _footer_for_window
    apply_theme(qt_test_scope.app,theme,False)
    profile=LibraryProfile.create('Synthetic existing',tmp_path/'existing','future_type').with_changes(extra={'future_field':{'keep':True},'require_reviewed_image_knowledge':False,'share_safety_policy':'through_sensitive'})
    dialog,registry=make(qt_test_scope,tmp_path,profile);before=registry.to_dicts();group=theme+'-validation'
    assert 'Unsupported' in dialog.role.currentText();QTest.mouseClick(button(dialog,QDialogButtonBox.Save),Qt.LeftButton)
    assert dialog.isVisible() and dialog.profile is None
    footer=_footer_for_window(dialog);wait_for(footer.details_button.isVisible);QTest.mouseClick(footer.details_button,Qt.LeftButton)
    assert 'supported library type' in footer.details.toPlainText();capture(dialog,group,'01_unsupported_warning')
    choose(dialog.role,0);assert dialog.share_safety.currentData()=='through_sensitive'
    type_text(dialog.name,'');QTest.mouseClick(button(dialog,QDialogButtonBox.Save),Qt.LeftButton)
    assert dialog.profile is None and 'short library name' in footer.details.toPlainText()
    type_text(dialog.name,'Corrected synthetic');capture(dialog,group,'02_corrected_fields')
    QTest.mouseClick(button(dialog,QDialogButtonBox.Save),Qt.LeftButton)
    assert dialog.profile.stable_id==profile.stable_id and dialog.profile.extra==profile.extra
    assert registry.to_dicts()==before


@pytest.mark.parametrize('issue',['relative','overlap','duplicate'])
def test_profile_invalid_roots_hold_result_until_visible_correction(qt_test_scope,library,tmp_path,issue):
    existing=LibraryProfile.create('Existing',tmp_path/'existing');registry=LibraryProfileRegistry([existing])
    dialog=qt_test_scope.show(LibraryProfileDialog(registry),size=(760,440));type_text(dialog.name,'Candidate')
    root={'relative':'relative-path','overlap':str(tmp_path/'existing'/'nested'),'duplicate':str(tmp_path/'existing')}[issue]
    type_text(dialog.root,root);QTest.mouseClick(button(dialog,QDialogButtonBox.Save),Qt.LeftButton)
    assert dialog.isVisible() and dialog.profile is None and registry.to_dicts()==[existing.to_dict()]
    type_text(dialog.root,str(tmp_path/'sibling'));QTest.mouseClick(button(dialog,QDialogButtonBox.Save),Qt.LeftButton)
    assert not dialog.isVisible() and dialog.profile.root==str(tmp_path/'sibling')


@pytest.mark.parametrize('route',['save','reject','escape','accept','done'])
def test_profile_note_refusal_precedes_candidate_publication(qt_test_scope,library,tmp_path,monkeypatch,route):
    dialog,registry=make(qt_test_scope,tmp_path);QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide,reading=read(dialog,library);reading._reader.close()
    QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Exact synthetic definition note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    def finish():
        if route=='save':QTest.mouseClick(button(dialog,QDialogButtonBox.Save),Qt.LeftButton)
        elif route=='escape':dialog.activateWindow();dialog.name.setFocus();QTest.keyClick(dialog.name,Qt.Key_Escape)
        elif route=='done':dialog.done(7)
        else:getattr(dialog,route)()
    finish();assert dialog.isVisible() and dialog.profile is None and registry.to_dicts()==[]
    save=library[0].save_note
    monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic note refusal')))
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
    assert 'synthetic note refusal' in reading.status.text();finish()
    assert dialog.isVisible() and dialog.profile is None and reading.note.toPlainText()=='Exact synthetic definition note'
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
    finish();assert not dialog.isVisible() and registry.to_dicts()==[]
    assert (dialog.profile is not None)==(route in ['save','accept'])
    assert library[0].note('learning:library-profile')=='Exact synthetic definition note'


@pytest.mark.parametrize('theme',['dark','light'])
def test_profile_save_waits_for_legacy_search_return(qt_test_scope,library,tmp_path,monkeypatch,theme):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);group=theme+'-profile-search';entered,release=Event(),Event()
    topics=help_guide_topics([('synthetic:profile','Synthetic profile guide','## Definition\n\nSave returns a candidate.','synthetic:G18A')])
    def held(*a,**k):
        entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic drain')
    monkeypatch.setattr(ui,'bundled_help_topics',lambda:topics);monkeypatch.setattr(ui,'search_help_guides',held)
    dialog,registry=make(qt_test_scope,tmp_path);QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'definition');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        capture(search,group,'01_search_pending');QTest.mouseClick(button(dialog,QDialogButtonBox.Save),Qt.LeftButton)
        assert dialog.isVisible() and search._task is not None and dialog.profile is None;capture(search,group,'02_save_waits_for_search')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible())
        assert dialog.isVisible() and dialog.profile is None and registry.to_dicts()==[]
        QTest.mouseClick(button(dialog,QDialogButtonBox.Save),Qt.LeftButton);assert not dialog.isVisible() and dialog.profile is not None
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
        dialog.reject()
