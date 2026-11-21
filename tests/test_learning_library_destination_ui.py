"""Synthetic destination chooser only; never construct a move preview or native host."""
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox,QPushButton,QMessageBox
from shiboken6 import isValid
from core import LIBRARY_NAMING_KEEP,LIBRARY_NAMING_IMAGE_HASH
from core.library_profiles import LibraryProfile,LibraryProfileRegistry
from qt_app.library_profile_dialog import LibraryDestinationDialog
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_library_profile_ui import choose


def make(scope,tmp_path,*,empty=False):
    profiles=[LibraryProfile.create('Synthetic Private',tmp_path/'private'),LibraryProfile.create('Synthetic Shared',tmp_path/'shared','network_shared')]
    invalid=LibraryProfile.create('Synthetic unsupported','relative','future_type')
    registry=LibraryProfileRegistry([invalid] if empty else [*profiles,invalid])
    dialog=scope.show(LibraryDestinationDialog(registry,active_library_id=profiles[0].stable_id,source_count=3,naming_policy=LIBRARY_NAMING_KEEP),size=(860,590))
    return dialog,registry,profiles


def cancel_button(dialog):return dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel)


def advanced(dialog):
    choose(dialog.destination,1);choose(dialog.naming,1);QTest.mouseClick(dialog.details_toggle,Qt.LeftButton)
    assert dialog.storage_details.isVisible() and 'full SHA-256' in dialog.storage_details.text()
    assert 'operation-only' in dialog.storage_details.text() and 'Shared destination' in dialog.guidance.text()


def read(dialog,library):
    guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    return guide,library[1][0]


def test_destination_static_guide_reuses_existing_move_topic():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    j=json.loads((Path(__file__).resolve().parents[1]/'resources/learning/bundled_topics.json').read_text(encoding='utf-8'))
    assert 'library-destination' not in LEARNING_CONTEXT_TOPICS
    assert LEARNING_CONTEXT_TOPICS['library-move']=='learning:library-move'
    assert not any(a['topic_id']=='learning:library-destination' for a in j['topics'])
    text=SECTION_HELP['library-move']
    for term in ['Review Move','operation only','Show Storage Details','exact live plan','explicitly retry']:
        assert term in text


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('entry',['button','f1'])
def test_destination_existing_move_reading_preserves_draft_then_returns_result(qt_test_scope,library,tmp_path,theme,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);dialog,registry,profiles=make(qt_test_scope,tmp_path);before=registry.to_dicts();events=[];dialog.finished.connect(events.append);group=theme+'-destination'
    assert dialog.destination.count()==2 and not dialog.storage_details.isVisible()
    if entry=='f1':capture(dialog,group,'01_ordinary_destination')
    advanced(dialog)
    sentinels={tmp_path/'synthetic-image.bin':b'pixels',tmp_path/'synthetic.tags.json':b'{"raw":"exact","confirmed":"retained"}',tmp_path/'synthetic.txt':b'caption'}
    for p,data in sentinels.items():p.write_bytes(data)
    if entry=='f1':
        capture(dialog,group,'02_advanced_choice');dialog.activateWindow();dialog.naming.setFocus();wait_for(dialog.naming.hasFocus);QTest.keyClick(dialog.naming,Qt.Key_F1)
    else:QTest.mouseClick(dialog.help_button,Qt.LeftButton)
    wait_for(lambda:dialog.help_button._help_dialog is not None);guide=dialog.help_button._help_dialog
    assert str(tmp_path) not in guide.guide.toPlainText()
    if entry=='f1':capture(guide,group,'03_exact_local_guide')
    guide,reading=read(dialog,library);reader=reading._reader
    assert reading._context=='library-move' and reading._current.topic.topic_id=='learning:library-move'
    assert 'cannot replace the exact live preview' in reading._current.topic.body
    if entry=='f1':capture(reader,group,'04_existing_qualified_move_article')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'preview');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert 'Match ' in reader.find_status.text()
    if entry=='f1':capture(reader,group,'05_find_preview_boundary')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible());reading.close();guide.close()
    assert not events and dialog.profile is None and dialog.naming_policy==LIBRARY_NAMING_KEEP
    assert dialog.destination.currentData()==profiles[1].stable_id and dialog.naming.currentData()==LIBRARY_NAMING_IMAGE_HASH and dialog.storage_details.isVisible()
    if entry=='f1':capture(dialog,group,'06_draft_retained_before_review')
    QTest.mouseClick(dialog.continue_button,Qt.LeftButton)
    assert not dialog.isVisible() and dialog.profile==profiles[1] and dialog.naming_policy==LIBRARY_NAMING_IMAGE_HASH and events==[1]
    assert registry.to_dicts()==before
    for p,data in sentinels.items():assert p.read_bytes()==data
    p=tmp_path/'synthetic-destination-result.json';p.write_text(json.dumps({'profile':dialog.profile.to_dict(),'naming':dialog.naming_policy}),encoding='utf-8')
    assert LibraryProfile.from_dict(json.loads(p.read_text(encoding='utf-8'))['profile'])==profiles[1]


@pytest.mark.parametrize('theme',['dark','light'])
def test_destination_empty_registry_keeps_help_and_correction_route(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);dialog,registry,_=make(qt_test_scope,tmp_path,empty=True);before=registry.to_dicts()
    assert not dialog.continue_button.isEnabled() and not dialog.details_toggle.isVisible() and 'Setup > Library' in dialog.guidance.text()
    capture(dialog,theme+'-empty','01_no_valid_destination')
    QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide,reading=read(dialog,library)
    assert reading._current.topic.topic_id=='learning:library-move'
    reading._reader.close();reading.close();guide.close();QTest.mouseClick(cancel_button(dialog),Qt.LeftButton)
    assert not dialog.isVisible() and dialog.profile is None and registry.to_dicts()==before


@pytest.mark.parametrize('action',['review','cancel'])
def test_destination_no_library_retains_ordinary_result(qt_test_scope,tmp_path,action):
    dialog,registry,profiles=make(qt_test_scope,tmp_path);before=registry.to_dicts();advanced(dialog)
    QTest.mouseClick(dialog.continue_button if action=='review' else cancel_button(dialog),Qt.LeftButton)
    assert not dialog.isVisible() and registry.to_dicts()==before
    assert dialog.profile==(profiles[1] if action=='review' else None)
    assert dialog.naming_policy==(LIBRARY_NAMING_IMAGE_HASH if action=='review' else LIBRARY_NAMING_KEEP)


@pytest.mark.parametrize('route',['review','cancel','reject','escape','accept','done','close'])
def test_destination_note_refusal_precedes_profile_and_naming_publication(qt_test_scope,library,tmp_path,monkeypatch,route):
    dialog,registry,profiles=make(qt_test_scope,tmp_path);advanced(dialog);before=registry.to_dicts();events=[];dialog.finished.connect(events.append)
    QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide,reading=read(dialog,library);reading._reader.close()
    QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Exact synthetic move-reading note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    def finish():
        if route=='review':QTest.mouseClick(dialog.continue_button,Qt.LeftButton)
        elif route=='cancel':QTest.mouseClick(cancel_button(dialog),Qt.LeftButton)
        elif route=='escape':dialog.activateWindow();dialog.help_button.setFocus();QTest.keyClick(dialog.help_button,Qt.Key_Escape)
        elif route=='done':dialog.done(7)
        else:getattr(dialog,route)()
    def retained():
        assert dialog.isVisible() and not events and dialog.profile is None and dialog.naming_policy==LIBRARY_NAMING_KEEP
        assert dialog.destination.currentData()==profiles[1].stable_id and dialog.naming.currentData()==LIBRARY_NAMING_IMAGE_HASH and dialog.storage_details.isVisible() and registry.to_dicts()==before
    finish();retained();save=library[0].save_note
    monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic move-note refusal')))
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);finish();retained()
    assert reading.note.toPlainText()=='Exact synthetic move-reading note' and 'synthetic move-note refusal' in reading.status.text()
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
    finish();assert not dialog.isVisible() and len(events)==1 and registry.to_dicts()==before
    assert dialog.profile==(profiles[1] if route in ['review','accept'] else None)
    assert dialog.naming_policy==(LIBRARY_NAMING_IMAGE_HASH if route in ['review','accept'] else LIBRARY_NAMING_KEEP)


@pytest.mark.parametrize('theme',['dark','light'])
def test_destination_review_waits_for_physical_legacy_search_return(qt_test_scope,library,tmp_path,monkeypatch,theme):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);group=theme+'-destination-search';entered,release=Event(),Event()
    topics=help_guide_topics([('synthetic:destination','Synthetic destination guide','## Preview\n\nReview the exact destination.','synthetic:G19B1')])
    def held(*a,**k):
        entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic drain')
    monkeypatch.setattr(ui,'bundled_help_topics',lambda:topics);monkeypatch.setattr(ui,'search_help_guides',held)
    dialog,registry,profiles=make(qt_test_scope,tmp_path);advanced(dialog);events=[];dialog.finished.connect(events.append)
    QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'preview');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        capture(search,group,'01_pending');QTest.mouseClick(dialog.continue_button,Qt.LeftButton)
        assert dialog.isVisible() and not events and search._task is not None and dialog.profile is None and dialog.naming_policy==LIBRARY_NAMING_KEEP
        capture(search,group,'02_review_waits_for_search');release.set();wait_for(lambda:not isValid(search) or not search.isVisible())
        assert dialog.isVisible() and not events and dialog.profile is None and dialog.naming_policy==LIBRARY_NAMING_KEEP
        QTest.mouseClick(dialog.continue_button,Qt.LeftButton)
        assert not dialog.isVisible() and events==[1] and dialog.profile==profiles[1] and dialog.naming_policy==LIBRARY_NAMING_IMAGE_HASH
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
        dialog.reject()
