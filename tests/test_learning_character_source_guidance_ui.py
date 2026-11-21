"""Character Source reading and parent intents;memory effects,isolated notes only."""
from types import SimpleNamespace
import os
import pytest
from PySide6.QtCore import Qt,QSignalBlocker
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget,QDialog,QMessageBox,QDialogButtonBox
from shiboken6 import isValid,delete
from qt_app import character_record_editor as owner,learning_help_search
from test_learning_character_source_custody_ui import actor,source_app
from test_learning_model_selector_guards_ui import Reading
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_model_file_review_ui import open_library


@pytest.mark.parametrize('route',['create','choose','removed','review'])
def test_reading_refusal_precedes_intent_and_requires_explicit_retry(qt_test_scope,monkeypatch,route):
    with actor(qt_test_scope) as o:
        d=o.d;restores=[]
        monkeypatch.setattr(owner,'review_removed_identities',lambda *a,**k:(restores.append(True) or SimpleNamespace(restored_ids=())))
        if route=='removed':o.state.restore=True;d.search.setText('Removed World')
        elif route=='create':d.search.setText('New World')
        r=Reading(d);r.show()
        def invoke():
            if route=='create':d._resolve_exact_search()
            elif route=='choose':d._accept_existing()
            elif route=='removed':d._resolve_exact_search()
            else:d._review_links()
        invoke();assert not o.state.calls and not restores and not d.review_requested and not o.results
        r.refuse=False;r.close();assert not o.state.calls and not restores and not d.review_requested
        invoke()
        assert len(o.state.calls)==int(route in {'create','choose'})
        assert len(restores)==int(route=='removed')
        assert d.review_requested==(route=='review')


@pytest.mark.parametrize('change',['service','knowledge','identity','search','row','role','exclude','owner','destroyed','reentrant'])
def test_preflight_rechecks_exact_picker_context(qt_test_scope,monkeypatch,change):
    with actor(qt_test_scope) as o:
        d=o.d;newparent=QWidget()
        def settle(_):
            if change=='service':d.service=object()
            elif change=='knowledge':d.knowledge=object()
            elif change=='identity':d.identity_service=object()
            elif change=='search':
                with QSignalBlocker(d.search):d.search.setText('changed')
            elif change=='row':d.results.setCurrentIndex(d.model.index(-1,0))
            elif change=='role':d.category_ids={'changed'}
            elif change=='exclude':d.exclude_ids.add(o.tag.id)
            elif change=='owner':d.setParent(newparent)
            elif change=='destroyed':delete(d)
            else:d._create_or_use('reentrant');d.accept();d.reject()
            return True
        with monkeypatch.context() as m:
            m.setattr(learning_help_search,'close_learning_libraries',settle)
            d._create_or_use('Synthetic World')
        assert len(o.state.calls)==int(change=='reentrant')
        assert o.results==([QDialog.Accepted] if change=='reentrant' else [])
        if isValid(d) and change=='owner':d.setParent(None)


@pytest.mark.parametrize('stage',['entry','finished'])
@pytest.mark.parametrize('change',['veto','service','busy','dirty','creating','timer','reentrant'])
def test_parent_timer_and_handoff_require_current_reading_context(qt_test_scope,monkeypatch,stage,change):
    with actor(qt_test_scope) as o:
        p=QWidget();events=[];statuses=[]
        p._save_task=None;p._dirty=True;p.creating=False;p.service=o.service
        p.timer=SimpleNamespace(stop=lambda:events.append('stop'),start=lambda:events.append('start'))
        p._set_status=statuses.append;p._review_source_tag_links=lambda **kw:events.append(('review',kw['query']))
        qt_test_scope.show(p,size=(500,240))
        factory=lambda:owner.CharacterRecordEditorDialog._source_picker(p,o.knowledge,SimpleNamespace(path_label=lambda _:'Sources'),identity_service=o.identity,category_ids=('copyright_series',),parent=p)
        def settle(_):
            if change=='veto':return False
            if change=='service':p.service=object()
            elif change=='busy':p._save_task=object()
            elif change=='dirty':p._dirty=False
            elif change=='creating':p.creating=True
            elif change=='timer':p.timer=object()
            else:assert factory() is None
            return True
        armed=False
        def dispatch(widget):return settle(widget) if armed else True
        with monkeypatch.context() as m:
            m.setattr(learning_help_search,'close_learning_libraries',dispatch)
            d=factory() if stage=='finished' else None
            assert events==(['stop'] if stage=='finished' else [])
            armed=True
            if stage=='entry':result=factory()
            else:
                d.review_requested=True
                # Source component notification only;no Source link workflow executes.
                d.finished.emit(QDialog.Rejected);d.finished.emit(QDialog.Rejected)
        if change=='reentrant':
            assert events==(['stop',('review',''),'start'] if stage=='finished' else ['stop'])
        else:assert events==(['stop'] if stage=='finished' else [])


def test_isolated_note_save_requires_deliberate_source_retry(qt_test_scope,library,monkeypatch):
    with actor(qt_test_scope) as o:
        guide,lib=open_library(o.d,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic Source note')
        monkeypatch.setattr(QMessageBox,'warning',lambda *a:QMessageBox.Cancel)
        o.d._accept_existing();assert not o.state.calls
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert not o.state.calls
        QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close),Qt.LeftButton);wait_for(lambda:not lib.isVisible());guide.close()
        QTest.mouseClick(o.d.choose_button,Qt.LeftButton)
        assert len(o.state.calls)==1 and o.results==[QDialog.Accepted]


def test_refused_review_close_does_not_leave_a_handoff_queued(qt_test_scope,monkeypatch):
    with actor(qt_test_scope) as o:
        settlements=[]
        def settle(_):
            settlements.append(True)
            return len(settlements)==1
        with monkeypatch.context() as m:
            m.setattr(learning_help_search,'close_learning_libraries',settle)
            o.d._review_links()
        assert not o.results and not o.d.review_requested
        o.d.reject();assert o.results==[QDialog.Rejected] and not o.d.review_requested


def test_parent_constructor_failure_resumes_original_draft_timer(qt_test_scope,monkeypatch):
    with actor(qt_test_scope) as o:
        p=QWidget();events=[];p._save_task=None;p._dirty=True;p.creating=False;p.service=o.service
        p.timer=SimpleNamespace(stop=lambda:events.append('stop'),start=lambda:events.append('start'))
        def fail(*a,**k):raise ValueError('Synthetic constructor failure')
        monkeypatch.setattr(owner,'CharacterSourcePickerDialog',fail)
        with pytest.raises(ValueError,match='constructor'):
            owner.CharacterRecordEditorDialog._source_picker(p,o.knowledge,None)
        assert events==['stop','start'] and not p._source_picker_intent and not o.state.calls


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_source_guide_library_find_return(source_app,qt_test_scope,library,theme):
    with actor(qt_test_scope,theme=theme) as o:
        d=o.d;group=theme+'-source-guide';capture(d,group,'01_existing')
        QTest.keyClick(d.search,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
        guide=d.help_button._help_dialog;guide.resize(900,500);capture(guide,group,'02_help');guide.close()
        guide,lib=open_library(d,library);lib.resize(900,500);reader=lib._reader;reader.resize(900,500)
        assert lib._context=='character-source';capture(reader,group,'03_article')
        bar=reader.guide.verticalScrollBar();page=0
        while bar.value()<bar.maximum():
            assert page<20;bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15)
            capture(reader,group,f'03_scroll_{page:02d}');page+=1
        QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Cancel');QTest.keyClick(reader.find_text,Qt.Key_Return)
        assert reader.guide.textCursor().hasSelection();capture(reader,group,'04_find')
        reader.close();capture(lib,group,'05_library');QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close),Qt.LeftButton);wait_for(lambda:not lib.isVisible());guide.close()
        d.search.setText('New World');capture(d,group,'06_new')
        o.state.restore=True;d.search.setText('Removed World');capture(d,group,'07_removed')
        o.state.restore=False;d.search.clear();o.service.source_tag_error=lambda _:'Needs review';o.service.source_creation_error=lambda _:'Review link';d._selection_changed(d.results.currentIndex());capture(d,group,'08_review')
        assert not o.state.calls and not o.results
