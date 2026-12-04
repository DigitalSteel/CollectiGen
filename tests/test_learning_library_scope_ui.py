"""Synthetic library filter: no profiles, native Root, folder picker or real scans."""
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox,QPushButton,QMessageBox
from shiboken6 import isValid
from core.library_profiles import LibraryProfile,LibraryProfileRegistry
from qt_app.library_profile_dialog import LibraryScopeDialog
from test_learning_focused_help_ui import library,wait_for,capture


def make(scope,tmp_path,*,empty=False,explicit=False):
    profiles=[LibraryProfile.create('Synthetic First',tmp_path/'first'),LibraryProfile.create('Synthetic Second',tmp_path/'second','network_shared')]
    invalid=LibraryProfile.create('Unsupported synthetic','relative-root','future_type')
    registry=LibraryProfileRegistry([invalid] if empty else [*profiles,invalid])
    dialog=scope.show(LibraryScopeDialog(registry,selected_library_ids=[profiles[0].stable_id] if explicit else (),default_library_id=profiles[0].stable_id,counts_by_id={profiles[0].stable_id:7,profiles[1].stable_id:11}),size=(760,230) if empty else (760,470))
    return dialog,registry,profiles


def cancel_button(dialog):return dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel)


def open_reading(dialog,library):
    guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    return guide,library[1][0]


def toggle_row(dialog,index):
    dialog.libraries.setFocus();QTest.keyClick(dialog.libraries,Qt.Key_Home)
    for _ in range(index):QTest.keyClick(dialog.libraries,Qt.Key_Down)
    QTest.keyClick(dialog.libraries,Qt.Key_Space)


def test_scope_article_exact_reviewed_body():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    j=json.loads((Path(__file__).resolve().parents[1]/'resources/learning/bundled_topics.json').read_text(encoding='utf-8'))
    a=next(a for a in j['topics'] if a['topic_id']=='learning:library-scope')
    assert a['body']==SECTION_HELP['library-scope'] and a['review_state']=='reviewed-source'
    assert LEARNING_CONTEXT_TOPICS['library-scope']==a['topic_id'] and a['license']=='CC-BY-SA-4.0'
    for text in ['empty saved list means All Libraries','known counts','separate folder picker','explicitly retry','Local Only']:
        assert text in a['body']


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('entry',['button','f1'])
def test_scope_help_preserves_exact_subset_before_visible_apply(qt_test_scope,library,tmp_path,theme,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);dialog,registry,profiles=make(qt_test_scope,tmp_path);before=registry.to_dicts();events=[];dialog.finished.connect(events.append)
    assert dialog.all_libraries.isChecked() and not dialog.libraries.isEnabled() and dialog.libraries.count()==2
    assert '18 known' in dialog.summary.text() and 'default' in dialog.libraries.item(0).text()
    dialog.all_libraries.setFocus();QTest.keyClick(dialog.all_libraries,Qt.Key_Space);toggle_row(dialog,0);toggle_row(dialog,1)
    assert not dialog.apply_button.isEnabled() and '0 known' in dialog.summary.text()
    group=theme+'-scope'
    if entry=='f1':capture(dialog,group,'01_no_selection_correction')
    toggle_row(dialog,0);assert dialog.apply_button.isEnabled() and '7 known' in dialog.summary.text()
    sentinels={tmp_path/'synthetic-image.bin':b'pixels',tmp_path/'synthetic.tags.json':b'{"raw":"retained","confirmed":"exact"}'}
    for p,data in sentinels.items():p.write_bytes(data)
    summary=dialog.summary.text()
    if entry=='f1':
        capture(dialog,group,'02_exact_subset');dialog.activateWindow();dialog.libraries.setFocus();wait_for(dialog.libraries.hasFocus);QTest.keyClick(dialog.libraries,Qt.Key_F1)
    else:QTest.mouseClick(dialog.help_button,Qt.LeftButton)
    wait_for(lambda:dialog.help_button._help_dialog is not None)
    if entry=='f1':capture(dialog.help_button._help_dialog,group,'03_exact_guide')
    guide,reading=open_reading(dialog,library);reader=reading._reader
    assert reading._context=='library-scope' and reading._current.topic.topic_id=='learning:library-scope'
    if entry=='f1':capture(reader,group,'04_qualified_article')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'subset');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert 'Match ' in reader.find_status.text()
    if entry=='f1':capture(reader,group,'05_find_subset')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible());reading.close();guide.close()
    assert not events and dialog.scope_library_ids==() and not dialog.choose_folder and registry.to_dicts()==before
    assert dialog.summary.text()==summary and dialog.libraries.item(0).checkState()==Qt.Checked and dialog.libraries.item(1).checkState()==Qt.Unchecked
    if entry=='f1':capture(dialog,group,'06_subset_retained_before_apply')
    QTest.mouseClick(dialog.apply_button,Qt.LeftButton)
    assert not dialog.isVisible() and dialog.scope_library_ids==(profiles[0].stable_id,) and not dialog.choose_folder and events==[1]
    assert registry.to_dicts()==before
    for p,data in sentinels.items():assert p.read_bytes()==data
    p=tmp_path/'synthetic-filter-result.json';p.write_text(json.dumps(list(dialog.scope_library_ids)))
    assert tuple(json.loads(p.read_text()))==(profiles[0].stable_id,) # Explicit result adapter, not Root save.


@pytest.mark.parametrize('theme',['dark','light'])
def test_scope_all_result_retains_future_library_intent(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);dialog,registry,profiles=make(qt_test_scope,tmp_path,explicit=True)
    assert not dialog.all_libraries.isChecked();dialog.all_libraries.setFocus();QTest.keyClick(dialog.all_libraries,Qt.Key_Space)
    assert not dialog.libraries.isEnabled() and '18 known' in dialog.summary.text()
    capture(dialog,theme+'-all','01_all_scope')
    QTest.mouseClick(dialog.apply_button,Qt.LeftButton);assert dialog.scope_library_ids==() and not dialog.choose_folder
    third=LibraryProfile.create('Synthetic Third',tmp_path/'third');registry.add(third)
    reopened=qt_test_scope.show(LibraryScopeDialog(registry,selected_library_ids=dialog.scope_library_ids),size=(760,470))
    assert reopened.all_libraries.isChecked() and reopened.libraries.count()==3
    QTest.mouseClick(cancel_button(reopened),Qt.LeftButton)


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('action',['folder','cancel'])
def test_first_library_help_returns_only_deliberate_folder_request(qt_test_scope,library,tmp_path,theme,action):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);dialog,registry,_=make(qt_test_scope,tmp_path,empty=True);before=registry.to_dicts();events=[];dialog.finished.connect(events.append)
    assert dialog.windowTitle()=='Choose Your First Image Library' and not dialog.apply_button.isVisible() and not dialog.libraries.isVisible()
    assert dialog.choose_folder_button.isDefault() and dialog.choose_folder_button.isVisible()
    if action=='folder':capture(dialog,theme+'-first','01_first_folder_action')
    dialog.activateWindow();dialog.choose_folder_button.setFocus();wait_for(dialog.choose_folder_button.hasFocus);QTest.keyClick(dialog.choose_folder_button,Qt.Key_F1)
    wait_for(lambda:dialog.help_button._help_dialog is not None);guide,reading=open_reading(dialog,library)
    assert reading._current.topic.topic_id=='learning:library-scope'
    reading._reader.close();reading.close();guide.close()
    assert not events and not dialog.choose_folder and dialog.scope_library_ids==() and registry.to_dicts()==before
    QTest.mouseClick(dialog.choose_folder_button if action=='folder' else cancel_button(dialog),Qt.LeftButton)
    assert not dialog.isVisible() and dialog.choose_folder==(action=='folder') and events==[1 if action=='folder' else 0] and registry.to_dicts()==before


@pytest.mark.parametrize('route,empty',[('apply',False),('folder',False),('folder',True),('cancel',False),('escape',False),('accept',False),('done',False),('close',False)])
def test_scope_note_refusal_precedes_both_result_channels(qt_test_scope,library,tmp_path,monkeypatch,route,empty):
    dialog,registry,profiles=make(qt_test_scope,tmp_path,empty=empty,explicit=not empty);before=registry.to_dicts();events=[];dialog.finished.connect(events.append)
    QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide,reading=open_reading(dialog,library);reading._reader.close()
    QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Exact synthetic scope note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    def finish():
        if route=='apply':QTest.mouseClick(dialog.apply_button,Qt.LeftButton)
        elif route=='folder':QTest.mouseClick(dialog.choose_folder_button,Qt.LeftButton)
        elif route=='cancel':QTest.mouseClick(cancel_button(dialog),Qt.LeftButton)
        elif route=='escape':dialog.activateWindow();dialog.help_button.setFocus();QTest.keyClick(dialog.help_button,Qt.Key_Escape)
        elif route=='done':dialog.done(7)
        else:getattr(dialog,route)()
    def retained():
        assert dialog.isVisible() and not events and dialog.scope_library_ids==() and not dialog.choose_folder and registry.to_dicts()==before
    finish();retained();save=library[0].save_note
    monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic scope-note refusal')))
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);finish();retained()
    assert reading.note.toPlainText()=='Exact synthetic scope note' and 'synthetic scope-note refusal' in reading.status.text()
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
    finish();assert not dialog.isVisible() and len(events)==1 and registry.to_dicts()==before
    assert dialog.choose_folder==(route=='folder')
    assert dialog.scope_library_ids==((profiles[0].stable_id,) if route in ['apply','accept'] else ())


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('route',['apply','folder'])
def test_scope_results_wait_for_physical_legacy_search_return(qt_test_scope,library,tmp_path,monkeypatch,theme,route):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);group=theme+'-'+route+'-scope-search';entered,release=Event(),Event()
    topics=help_guide_topics([('synthetic:scope','Synthetic scope guide','## Filter\n\nChoose an exact subset.','synthetic:G19A')])
    def held(*a,**k):
        entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic drain')
    monkeypatch.setattr(ui,'bundled_help_topics',lambda:topics);monkeypatch.setattr(ui,'search_help_guides',held)
    dialog,registry,profiles=make(qt_test_scope,tmp_path,explicit=True);events=[];dialog.finished.connect(events.append)
    QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    target=dialog.apply_button if route=='apply' else dialog.choose_folder_button
    try:
        QTest.keyClicks(search.query,'subset');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        capture(search,group,'01_pending');QTest.mouseClick(target,Qt.LeftButton)
        assert dialog.isVisible() and not events and search._task is not None and dialog.scope_library_ids==() and not dialog.choose_folder
        capture(search,group,'02_result_waits_for_search');release.set();wait_for(lambda:not isValid(search) or not search.isVisible())
        assert dialog.isVisible() and not events and dialog.scope_library_ids==() and not dialog.choose_folder
        QTest.mouseClick(target,Qt.LeftButton);assert not dialog.isVisible() and events==[1]
        assert dialog.choose_folder==(route=='folder') and dialog.scope_library_ids==((profiles[0].stable_id,) if route=='apply' else ())
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
        dialog.reject()
