"""Known-folder reading and Accepted handoff over synthetic metadata only."""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import json
import os

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont,QFontDatabase,QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QFileDialog,QMessageBox
from shiboken6 import isValid

from core.model_folder_discovery import KnownFolderReview,KnownModelFolder,FolderOrigin
from core.swarm_model_paths import ModelPathInventory,ROLE_FIELDS
from qt_app.model_workspace_dialog import KnownModelFoldersDialog,ModelWorkspaceDialog
from test_learning_model_selector_guards_ui import Reading
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_model_file_review_ui import open_library


@pytest.fixture
def source_app(monkeypatch):
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'):monkeypatch.setenv('QT_QPA_PLATFORM','windows')
    return QApplication.instance() or QApplication([])


@contextmanager
def actor(scope,preloaded=False,count=51,theme='dark'):
    from qt_app.theme import apply_theme
    apply_theme(scope.app,theme,False)
    owner=QDialog();owner._settings_snapshot={};owner._snapshot_token='revision'
    owner.workspace=SimpleNamespace(protected_roots=());owner._task=None;owner._closing=False
    calls=[];reads=[];submissions=[]
    inventory=ModelPathInventory('D:/synthetic-captured-root',{k:'D:/synthetic-captured-root/'+k for k in ROLE_FIELDS},{'source':'synthetic'},'captured-fingerprint')
    owner._swarm_folder_reader=(lambda:inventory) if preloaded else None
    def read():
        assert preloaded,'No actual connected reader is allowed'
        reads.append('captured');return inventory
    owner._read_known_swarm_folders=read
    owner.jobs=SimpleNamespace(cancel=lambda key:calls.append(('cancel',key)))
    owner._load=lambda:calls.append('reload');owner._choose_destination=lambda:calls.append('setup')
    owner._preview_known_folder=lambda path:calls.append(('preview',path))
    owner.registry=SimpleNamespace(snapshot=lambda:({},'revision'))
    scope.show(owner,size=(560,300))
    d=KnownModelFoldersDialog(owner,preloaded_swarm=preloaded);owner._known_folders_dialog=d
    if not preloaded:
        d.review=KnownFolderReview(tuple(KnownModelFolder(f'D:/synthetic-recorded-{i:03}',(FolderOrigin('Synthetic saved source',f'D:/synthetic-recorded-{i:03}'),)) for i in range(count)),())
        d._render()
    d._run=lambda *args:submissions.append(args) # Never run read/check functions.
    scope.show(d,size=(1000,700));scope.settle(2)
    if d.folders.topLevelItemCount():d.folders.setCurrentItem(d.folders.topLevelItem(0))
    try:yield SimpleNamespace(d=d,owner=owner,calls=calls,reads=reads,submissions=submissions,inventory=inventory)
    finally:
        if isValid(d):
            for reading in d.findChildren(Reading):reading.refuse=False;reading.close()
            for lib in d.findChildren(QDialog):
                if lib.property('collectigenLearningLibraryOwner') and hasattr(lib,'_note_baseline'):
                    lib._note_baseline=lib.note.toPlainText()
            d._task=None;d._closing=False;d.reject()
        if isValid(owner):owner.close()
        scope.settle(2)


@pytest.mark.parametrize('route',['read','preview','browse','next','reload','setup','return','accept','reject','done_accept','done_reject','close'])
def test_reading_veto_precedes_folder_decision_effects(qt_test_scope,monkeypatch,route):
    with actor(qt_test_scope) as o:
        d=o.d;before=(d._page,d.review,d.folders.currentItem().data(0,Qt.UserRole))
        picker=[];monkeypatch.setattr(QFileDialog,'getExistingDirectory',lambda *a:picker.append(True) or 'D:/synthetic-picked')
        reading=Reading(d);reading.show()
        def invoke():
            if route=='read':QTest.mouseClick(d.read_swarm,Qt.LeftButton)
            elif route=='preview':QTest.mouseClick(d.preview,Qt.LeftButton)
            elif route=='browse':QTest.mouseClick(d.browse,Qt.LeftButton)
            elif route=='next':QTest.mouseClick(d.following,Qt.LeftButton)
            elif route in {'reload','setup'}:QTest.mouseClick(getattr(d,route),Qt.LeftButton)
            elif route=='return':d._return_to(lambda:o.calls.append('direct'))
            elif route=='accept':d.accept()
            elif route=='reject':d.reject()
            elif route=='done_accept':d.done(QDialog.Accepted)
            elif route=='done_reject':d.done(QDialog.Rejected)
            else:d.close()
        invoke();qt_test_scope.settle(2)
        assert d.isVisible() and reading.isVisible() and not o.calls and not o.submissions and not picker
        assert before==(d._page,d.review,d.folders.currentItem().data(0,Qt.UserRole))
        reading.refuse=False;reading.close();qt_test_scope.settle(2)
        assert not o.calls and not o.submissions and not picker # Never replay.
        invoke();qt_test_scope.settle(2)
        if route in {'read','preview'}:assert len(o.submissions)==1 and d.isVisible()
        elif route=='next':assert d._page==1 and d.isVisible()
        elif route=='browse':assert picker==[True] and o.calls==[('preview','D:/synthetic-picked')]
        elif route in {'reload','setup'}:assert o.calls==[route] and not d.isVisible()
        elif route=='return':assert o.calls==['direct'] and not d.isVisible()
        else:assert not d.isVisible() and not o.calls


@pytest.mark.parametrize('mutation',['hidden','closing','busy','replaced','token','new_accept','new_reject','deleted'])
def test_actual_accepted_signal_does_not_authorize_stale_parent_context(qt_test_scope,mutation):
    with actor(qt_test_scope) as o:
        d=o.d
        def mutate():
            if mutation=='hidden':o.owner.hide()
            elif mutation=='closing':o.owner._closing=True
            elif mutation=='busy':o.owner._task=object()
            elif mutation=='replaced':o.owner._known_folders_dialog=object()
            elif mutation=='token':o.owner._snapshot_token='changed'
            elif mutation=='new_accept':d.accept()
            elif mutation=='new_reject':d.reject()
            else:d.deleteLater();QApplication.sendPostedEvents(d,52)
        # Avoid recursively invoking the same signal from a superseding accept.
        def once():d.accepted.disconnect(once);mutate()
        d.accepted.connect(once)
        assert not d._return_to(lambda:o.calls.append('unsafe'),expected_token='revision')
        assert not o.calls
        o.owner._task=None;o.owner._closing=False


def test_return_dispatches_once_and_repeated_hidden_attempt_cannot_replay(qt_test_scope):
    with actor(qt_test_scope) as o:
        signals=[];o.d.accepted.connect(lambda:signals.append(True))
        assert o.d._return_to(lambda:o.calls.append('one'))
        assert signals==[True] and o.calls==['one']
        assert not o.d._return_to(lambda:o.calls.append('again')) and o.calls==['one']


def test_false_accept_and_old_dialog_result_never_dispatch(qt_test_scope,monkeypatch):
    with actor(qt_test_scope) as o:
        o.d.setResult(QDialog.Accepted)
        from qt_app.dialog_lifetime import LearningOwnerDialog
        monkeypatch.setattr(LearningOwnerDialog,'accept',lambda self:None)
        assert not o.d._return_to(lambda:o.calls.append('unsafe'))
        assert o.d.isVisible() and not o.calls


@pytest.mark.parametrize('preloaded',[False,True])
def test_recorded_and_captured_inventory_entry_do_not_connect_or_scan(qt_test_scope,preloaded):
    with actor(qt_test_scope,preloaded=preloaded) as o:
        assert o.reads==(['captured'] if preloaded else []) and not o.submissions
        assert o.d.read_swarm.isHidden()==preloaded
        if preloaded:
            assert o.d._inventory==o.inventory and o.d._inventory is not o.inventory
            assert all(row.uses_swarm for row in o.d.review.candidates)
        else:assert all(not row.uses_swarm for row in o.d.review.candidates)
        assert o.d.help_button.learning_context=='known-model-folders'


def test_preview_handoff_requires_current_cached_source_without_reading_again(qt_test_scope):
    with actor(qt_test_scope,preloaded=True) as o:
        o.d._preview_selected();name,check,complete=o.submissions.pop()
        assert 'recorded source' in name
        o.owner._snapshot_token='changed'
        complete('D:/synthetic-source') # explicit fake result,never execute check
        assert o.d.isVisible() and not o.calls and o.reads==['captured']


@pytest.mark.parametrize('route',['reload','setup'])
def test_explicit_recovery_can_leave_stale_source_context(qt_test_scope,route):
    with actor(qt_test_scope) as o:
        o.owner._snapshot_token='changed';QTest.mouseClick(getattr(o.d,route),Qt.LeftButton)
        assert o.calls==[route] and not o.d.isVisible()


def test_parent_entry_reading_refusal_prevents_child_construction(qt_test_scope,monkeypatch):
    from types import MethodType
    from qt_app import model_workspace_dialog as module
    with actor(qt_test_scope) as o:
        p=o.owner;p._open_known_folders=MethodType(ModelWorkspaceDialog._open_known_folders,p)
        created=[];monkeypatch.setattr(module,'KnownModelFoldersDialog',lambda *a,**k:created.append(True))
        reading=Reading(p);reading.show();p._open_known_folders()
        assert not created and reading.isVisible()
        reading.refuse=False;reading.close()


@pytest.mark.parametrize('mutation',['closing','busy'])
def test_parent_entry_rechecks_owner_after_reading_settles(qt_test_scope,monkeypatch,mutation):
    from types import MethodType
    from qt_app import model_workspace_dialog as module,learning_help_search
    with actor(qt_test_scope) as o:
        p=o.owner;p._open_known_folders=MethodType(ModelWorkspaceDialog._open_known_folders,p)
        created=[];monkeypatch.setattr(module,'KnownModelFoldersDialog',lambda *a,**k:created.append(True))
        def settle(owner):
            if mutation=='closing':p._closing=True
            else:p._task=object()
            return True
        monkeypatch.setattr(learning_help_search,'close_learning_libraries',settle)
        p._open_known_folders();assert not created
        p._closing=False;p._task=None


def test_real_learning_note_save_requires_explicit_handoff_retry(qt_test_scope,monkeypatch,library):
    with actor(qt_test_scope) as o:
        guide,lib=open_library(o.d,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic folder decision note')
        monkeypatch.setattr(QMessageBox,'warning',lambda *args:QMessageBox.Cancel)
        QTest.mouseClick(o.d.reload,Qt.LeftButton)
        assert lib.isVisible() and lib._note_dirty() and not o.calls and o.d.isVisible()
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
        wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert not o.calls
        QTest.mouseClick(o.d.reload,Qt.LeftButton)
        assert o.calls==['reload'] and not o.d.isVisible()


def test_exact_guide_context_and_source_boundary():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    from tests.test_learning_bundled_topics import _assert_source_boundary,_defines_source_symbol
    x=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());topic=next(t for t in x['topics'] if t['topic_id']=='learning:known-model-folders')
    assert topic['body']==SECTION_HELP['known-model-folders'] and LEARNING_CONTEXT_TOPICS['known-model-folders']==topic['topic_id']
    _assert_source_boundary(topic)
    for ref in topic['source'].split('; '):
        path,symbol=ref.split('::');assert _defines_source_symbol(Path(path).read_text(encoding='utf-8-sig'),symbol)


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_help_library_find_return_and_accepted_handoff(source_app,qt_test_scope,library,theme):
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'):assert QGuiApplication.platformName()=='windows'
    font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf');assert font>=0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10))
    try:
        with actor(qt_test_scope,preloaded=True,theme=theme) as o:
            group=theme+'-folders';capture(o.d,group,'01_captured_source')
            QTest.keyClick(o.d.folders,Qt.Key_F1)
            wait_for(lambda:o.d.help_button._help_dialog is not None and o.d.help_button._help_dialog.isVisible())
            guide=o.d.help_button._help_dialog;capture(guide,group,'02_help');guide.close()
            guide,lib=open_library(o.d,library)
            assert lib._context=='known-model-folders' and lib._current.topic.topic_id=='learning:known-model-folders'
            reader=lib._reader;capture(reader,group,'03_article')
            bar=reader.guide.verticalScrollBar();page=0
            while bar.value()<bar.maximum():
                assert page<12,'Unexpected unbounded guide scrolling'
                bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)))
                QTest.qWait(15);capture(reader,group,f'03_article_scroll_{page:02d}');page+=1
            QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'captured');QTest.keyClick(reader.find_text,Qt.Key_Return)
            assert reader.guide.textCursor().hasSelection();capture(reader,group,'04_find')
            reader.close();capture(lib,group,'05_library')
            QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close),Qt.LeftButton)
            wait_for(lambda:not lib.isVisible());guide.close()
            assert o.d.isVisible() and not o.calls and o.reads==['captured']
            QTest.mouseClick(o.d.reload,Qt.LeftButton)
            assert o.calls==['reload'] and not o.d.isVisible()
    finally:assert QFontDatabase.removeApplicationFont(font)


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_empty_and_original_hold_guidance(source_app,qt_test_scope,theme):
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'):assert QGuiApplication.platformName()=='windows'
    font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf');assert font>=0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10))
    try:
        with actor(qt_test_scope,count=0,theme=theme) as o:
            d=o.d;group=theme+'-empty-hold';capture(d,group,'01_empty')
            assert not d.preview.isEnabled() and 'No model folders' in d.details.toPlainText()
            d._task=SimpleNamespace(job_id='synthetic-original');d._admission_unconfirmed=True
            d.status.setText('Read startup is unconfirmed. Keep this original review open.');d._update_actions()
            assert 'unconfirmed' in d.details.toPlainText() and not d.preview.isEnabled()
            capture(d,group,'02_original_hold');QTest.mouseClick(d.stop,Qt.LeftButton)
            assert o.calls==[('cancel','synthetic-original')]
            d.reject();assert d.isVisible() and d._task is not None
            capture(d,group,'03_close_pending')
    finally:assert QFontDatabase.removeApplicationFont(font)
