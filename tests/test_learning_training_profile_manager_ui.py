"""Synthetic profile store and reading authority; never inspect actual images."""
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QInputDialog,QMessageBox,QPushButton
from shiboken6 import isValid
from core.image_record import ImageRecord
from core.tag_database import TagDatabase
from core.export_profile import builtin_export_profiles
from core.export_profile_store import ExportProfileStore
from qt_app import export_profile_dialog as ui
from test_learning_focused_help_ui import library,wait_for,capture


def show(scope,tmp_path):
    store=ExportProfileStore(tmp_path/'profiles.json')
    personal=store.duplicate(builtin_export_profiles()[0],'Generated personal profile').profile
    record=ImageRecord(tmp_path/'synthetic-no-file.png');record.annotation.sdxl_tags=['solo']
    dialog=scope.show(ui.ExportProfileManagerDialog(store,record,None,TagDatabase(tmp_path/'tags.json'),'explicit',current_profile_id=personal.profile_id))
    return dialog,store


class Reading(QDialog):
    def __init__(self,parent,marker):
        super().__init__(parent);self.setProperty(marker,True);self.ready=False;self.show()
    def closeEvent(self,event):event.accept() if self.ready else event.ignore()


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['duplicate','save','delete','close','escape','accept','reject','done'])
def test_reading_refuses_before_profile_intent_without_replay(qt_test_scope,tmp_path,monkeypatch,marker,route):
    d,store=show(qt_test_scope,tmp_path);d.name_edit.setText('Generated unsaved draft')
    before=(store.path.read_bytes(),d.name_edit.text(),d.save_status.text(),d.selected_profile_id());calls=[];results=[]
    d.finished.connect(results.append);child=Reading(d,marker)
    monkeypatch.setattr(QInputDialog,'getText',lambda *a,**k:calls.append('prompt'))
    monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:calls.append('confirmation'))
    for name in ['duplicate','save_profile','delete_profile']:
        monkeypatch.setattr(store,name,lambda *a,**k:calls.append('store'))
    actions={'duplicate':lambda:QTest.mouseClick(d.duplicate_button,Qt.LeftButton),'save':lambda:QTest.mouseClick(d.save_button,Qt.LeftButton),'delete':lambda:QTest.mouseClick(d.delete_button,Qt.LeftButton),'close':d.close,'escape':lambda:QTest.keyClick(d,Qt.Key_Escape),'accept':d.accept,'reject':d.reject,'done':lambda:d.done(QDialog.Accepted)}
    actions[route]();assert not calls and not results and d.isVisible()
    assert (store.path.read_bytes(),d.name_edit.text(),d.save_status.text(),d.selected_profile_id())==before
    child.ready=True;child.close();QTest.qWait(20);assert not calls and not results
    d.close()


def test_deliberate_profile_save_is_canonical_and_reopenable(qt_test_scope,tmp_path):
    d,store=show(qt_test_scope,tmp_path);identity=d.selected_profile_id();old=store.resolve(identity)
    d.name_edit.setText('Generated saved profile');QTest.mouseClick(d.save_button,Qt.LeftButton)
    saved=ExportProfileStore(store.path).resolve(identity)
    assert saved.name=='Generated saved profile' and saved.version==old.version+1
    assert 'Saved ' in d.save_status.text() and not (tmp_path/'synthetic-no-file.png').exists()
    d.close()


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_help_library_keyboard_and_return(qt_test_scope,tmp_path,library,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,store=show(qt_test_scope,tmp_path)
    before=store.path.read_bytes();d.name_edit.setText('Generated retained draft');group=theme+'-profile-guide'
    capture(d,group,'01_personal');assert sum(s.key().toString()=='F1' for s in d.findChildren(QShortcut))==1
    d.activateWindow();d.raise_();d.setFocus();wait_for(d.hasFocus);QTest.keyClick(d,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None);g=d.help_button._help_dialog;capture(g,group,'02_help')
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    l=library[1][-1];r=l._reader;assert l._context=='training-profile-manager'
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'Refused actions');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert 'Match ' in r.find_status.text();capture(r,group,'03_find');r.find_text.clear();r.guide.setFocus()
    QTest.keyClick(r.guide,Qt.Key_Home,Qt.ControlModifier);assert r.guide.textCursor().position()==0;capture(r,group,'04_start')
    QTest.keyClick(r.guide,Qt.Key_End,Qt.ControlModifier);assert r.guide.textCursor().atEnd();capture(r,group,'05_end')
    QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    l.close();g.close();assert d.name_edit.text()=='Generated retained draft' and store.path.read_bytes()==before
    capture(d,group,'06_same_draft');d.close()


@pytest.mark.parametrize('theme',['dark','light'])
def test_failed_note_then_deliberate_profile_save(qt_test_scope,tmp_path,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,store=show(qt_test_scope,tmp_path);identity=d.selected_profile_id()
    d.name_edit.setText('Generated after reading');before=store.path.read_bytes();QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    l=library[1][-1];l._reader.close();QTest.mouseClick(l.notes_button,Qt.LeftButton);QTest.keyClicks(l.note,'Generated profile note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);real=library[0].save_note
    def fail(*a,**k):raise OSError('Generated note failure')
    monkeypatch.setattr(library[0],'save_note',fail);QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None)
    assert l._note_dirty() and 'failed' in l.status.text();capture(l,theme+'-profile-note','01_failed_note')
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert store.path.read_bytes()==before and d.name_edit.text()=='Generated after reading'
    monkeypatch.setattr(library[0],'save_note',real);QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None and not l._note_dirty())
    assert library[0].note('learning:training-profile-manager')=='Generated profile note'
    l.close();g.close();assert store.path.read_bytes()==before;capture(d,theme+'-profile-note','02_retry')
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert ExportProfileStore(store.path).resolve(identity).name=='Generated after reading'
    capture(d,theme+'-profile-note','03_saved');d.close()


def test_exact_manager_topic_and_prior_corpus_objects():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    data=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    t=next(t for t in data['topics'] if t['topic_id']=='learning:training-profile-manager')
    assert t['body']==SECTION_HELP['training-profile-manager'] and LEARNING_CONTEXT_TOPICS['training-profile-manager']==t['topic_id']


@pytest.mark.parametrize('route',['duplicate','delete'])
def test_deliberate_profile_action_after_reading(qt_test_scope,tmp_path,monkeypatch,route):
    d,store=show(qt_test_scope,tmp_path);identity=d.selected_profile_id();before=store.path.read_bytes();child=Reading(d,'collectigenLearningLibraryOwner')
    monkeypatch.setattr(QInputDialog,'getText',lambda *a,**k:('Generated duplicate',True))
    monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:QMessageBox.Yes)
    button=d.duplicate_button if route=='duplicate' else d.delete_button
    QTest.mouseClick(button,Qt.LeftButton);assert store.path.read_bytes()==before
    child.ready=True;child.close();QTest.qWait(20);assert store.path.read_bytes()==before
    QTest.mouseClick(button,Qt.LeftButton);reopened=ExportProfileStore(store.path)
    if route=='duplicate':assert reopened.resolve(d.selected_profile_id()).name=='Generated duplicate' and d.selected_profile_id()!=identity
    else:assert identity not in reopened.profiles_by_id
    d.close()


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_search_refuses_profile_save_without_replay(qt_test_scope,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from core.learning_help_catalog import help_guide_topics
    import qt_app.learning_help_search as helper
    apply_theme(qt_test_scope.app,theme,False);entered,release=Event(),Event()
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:help_guide_topics([('generated:profile','Generated profile','## Profile\n\nProjection.','synthetic:G46A')]))
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated search cancellation')
    monkeypatch.setattr(helper,'search_help_guides',held);d,store=show(qt_test_scope,tmp_path);before=store.path.read_bytes()
    QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'profile');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        capture(search,theme+'-profile-search','01_pending');d.name_edit.setText('Generated delayed save')
        QTest.mouseClick(d.save_button,Qt.LeftButton);assert store.path.read_bytes()==before and d.isVisible()
        release.set();wait_for(lambda:search._task is None);assert store.path.read_bytes()==before
        if isValid(search):search.close()
        g.close();QTest.mouseClick(d.save_button,Qt.LeftButton)
        assert ExportProfileStore(store.path).resolve(d.selected_profile_id()).name=='Generated delayed save';capture(d,theme+'-profile-search','02_saved');d.close()
    finally:release.set();wait_for(lambda:not isValid(search) or search._task is None)
