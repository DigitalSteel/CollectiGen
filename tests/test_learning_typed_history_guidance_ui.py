"""Exact workspace guide and isolated notes through typed/hosted reading guards."""
from pathlib import Path
from types import SimpleNamespace
import hashlib,json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton,QMessageBox
from qt_app.help_content import section_help,SAVED_HISTORY_WORKSPACE_HELP
from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import read,scroll,Reading
from test_learning_typed_history_lifetime_ui import typed
from test_learning_history_completion_ui import actor
from test_learning_history_intent_ui import snapshot
from test_learning_history_intent_ui import ready
from test_learning_guided_review_completion_ui import guided_source_font

TOPIC='learning:saved-history-workspace';CONTEXT='saved-history-workspace'


def test_exact_workspace_guide_and_immutable_predecessor():
    corpus=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    article=next(x for x in corpus['topics'] if x['topic_id']==TOPIC)
    assert article['body']==SAVED_HISTORY_WORKSPACE_HELP==section_help(CONTEXT)
    assert article['contexts']==[CONTEXT] and LEARNING_CONTEXT_TOPICS[CONTEXT]==TOPIC
    assert article['review_state']=='reviewed-source'
    for phrase in ['Saved history for','partial page','No decisions are selected automatically',
        'Record Current Saved State','unsaved editor draft','full current saved Collection',
        'Missing changes are not reconstructed','complete current image family','earlier completed families',
        'retained Recycle recovery','Workspace Help','previous TXT bytes','never replays','Local Only']:
        assert phrase in article['body'],phrase
    new=json.loads(Path('docs/patches/LRN-01G75C2-reviewed-identity.json').read_bytes())
    oldpath=Path(new['previous_snapshot']['path']);old=json.loads(oldpath.read_bytes())
    assert hashlib.sha256(oldpath.read_bytes()).hexdigest()==new['previous_snapshot']['sha256']
    prefix=corpus['topics'][:old['topic_count']]
    assert hashlib.sha256(json.dumps(prefix,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==new['previous_topic_objects_sha256']
    assert [x['topic_id'] for x in corpus['topics'][old['topic_count']:new['topic_count']]]==[TOPIC]


@pytest.mark.parametrize('kind',['organization','collection'])
@pytest.mark.parametrize('theme',['light','dark'])
def test_workspace_f1_offline_find_return_preserves_scope(qt_test_scope,monkeypatch,library,guided_source_font,kind,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme)
    with typed(qt_test_scope,monkeypatch,kind) as o:
        before=o.p._decision_context();group=theme+'-'+kind+'-workspace-guide'
        capture(o.d,group,'01_workspace_help')
        o.d.activateWindow();o.d.domain.setFocus();wait_for(o.d.domain.hasFocus)
        QTest.keyClick(o.d.domain,Qt.Key_F1);wait_for(lambda:o.d.help_button._help_dialog is not None)
        guide=o.d.help_button._help_dialog
        assert guide.windowTitle()=='Saved History Workspace Help'
        scroll(guide.guide,guide,group,'02_exact_guide');guide.close()
        guide,lib=read(o.d,library)
        assert lib._context==CONTEXT and lib._current.topic.topic_id==TOPIC
        r=lib._reader;scroll(r.guide,r,group,'03_offline_article')
        QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier)
        QTest.keyClicks(r.find_text,'Missing changes are not reconstructed');QTest.keyClick(r.find_text,Qt.Key_Return)
        assert r.guide.textCursor().hasSelection();capture(r,group,'04_find_recording_boundary')
        QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if 'Return' in b.text()),Qt.LeftButton)
        lib.close();guide.close()
        assert o.p._decision_matches(before) and not o.browser.calls and not o.results
        capture(o.d,group,'05_same_workspace')


@pytest.mark.parametrize('kind',['organization','collection'])
@pytest.mark.parametrize('failed_save',[False,True])
def test_actual_workspace_note_protects_typed_restore_until_retry(qt_test_scope,monkeypatch,library,kind,failed_save):
    with typed(qt_test_scope,monkeypatch,kind) as o:
        comparison=SimpleNamespace(ready=True,needs_confirmation=False,plan=SimpleNamespace(can_apply=True,companions=()))
        o.p._comparison=comparison;o.p.update_actions()
        calls=[];monkeypatch.setattr(o.p,'launch',lambda *a,**kw:calls.append(a))
        guide,lib=read(o.d,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic workspace history note')
        monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
        save=library[0].save_note
        if failed_save:
            def unavailable(*a,**kw):raise OSError('Synthetic workspace note unavailable')
            monkeypatch.setattr(library[0],'save_note',unavailable)
            QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
        o.p.apply_button.click()
        assert not calls and o.p._comparison is comparison and lib._note_dirty()
        monkeypatch.setattr(library[0],'save_note',save)
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert library[0].note(TOPIC)=='Synthetic workspace history note'
        lib.close();guide.close();assert not calls
        o.p.apply_button.click();assert len(calls)==1


@pytest.mark.parametrize('route',['compare','done','domain','close'])
def test_workspace_note_owner_protects_hosted_image_routes(qt_test_scope,monkeypatch,route):
    with actor(qt_test_scope,monkeypatch,'embedded') as o:
        d=o.d.active_panel;before=snapshot(d)
        if route=='domain':
            from test_learning_history_completion_ui import MemoryPanel
            o.d._factories['memory']=lambda:MemoryPanel(o.jobs,o.d)
            o.d.domain.addItem('Other synthetic section','memory')
        r=Reading(o.d,'collectigenLearningLibraryOwner')
        if route=='compare':d.compare()
        elif route=='done':d.accept()
        elif route=='domain':
            o.d.domain.setCurrentIndex(1)
        else:o.d.reject()
        assert snapshot(d)==before and not o.calls and not o.results and r.isVisible()
        if route=='domain':assert o.d.domain.currentData()=='image_knowledge'
        r.refuse=False;r.close();assert not o.calls and not o.results


def test_embedded_f1_keeps_nearest_image_guide(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch,'embedded') as o:
        image=o.d.active_panel;o.d.activateWindow();image.units.setFocus();wait_for(image.units.hasFocus)
        QTest.keyClick(image.units,Qt.Key_F1)
        wait_for(lambda:image.help_button._help_dialog is not None)
        assert o.d.help_button._help_dialog is None
        assert image.help_button._help_dialog.windowTitle()=='Image Knowledge History & Versions Help'
        image.help_button._help_dialog.close()


@pytest.mark.parametrize('failed_save',[False,True])
def test_actual_workspace_note_protects_embedded_image_restore(qt_test_scope,monkeypatch,library,failed_save):
    with ready(qt_test_scope,monkeypatch,'embedded') as o:
        before=snapshot(o.d);guide,lib=read(o.host,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic workspace note for embedded image')
        monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
        save=library[0].save_note
        if failed_save:
            def unavailable(*a,**kw):raise OSError('Synthetic note save failed')
            monkeypatch.setattr(library[0],'save_note',unavailable)
            QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
        o.d.apply_button.click()
        assert not o.calls and snapshot(o.d)==before and lib._note_dirty()
        monkeypatch.setattr(library[0],'save_note',save)
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
        lib.close();guide.close();assert not o.calls and snapshot(o.d)==before
        o.d.apply_button.click();assert len(o.calls)==1 and o.calls[0][1][0]=='restore'


@pytest.mark.parametrize('change',['workspace-jobs','workspace-factory','reentrant'])
def test_embedded_reading_rechecks_workspace_before_dispatch(qt_test_scope,monkeypatch,change):
    from qt_app import learning_help_search as helper
    with ready(qt_test_scope,monkeypatch,'embedded') as o:
        def settle(owner):
            assert owner is o.host
            if change=='workspace-jobs':o.host.jobs=object()
            elif change=='workspace-factory':o.host._factories['image_knowledge']=object()
            else:o.host.reject();o.d.apply_button.click()
            return True
        with monkeypatch.context() as m:
            m.setattr(helper,'close_learning_libraries',settle)
            o.d.apply_button.click()
        assert len(o.calls)==(1 if change=='reentrant' else 0) and not o.results


@pytest.mark.parametrize('route',['domain','close'])
def test_actual_workspace_note_protects_routing_and_close(qt_test_scope,monkeypatch,library,route):
    with typed(qt_test_scope,monkeypatch,'organization') as o:
        before=o.p._decision_context();guide,lib=read(o.d,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic note before workspace routing')
        monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
        if route=='domain':o.d.domain.setCurrentIndex(1)
        else:o.d.reject()
        assert o.d._active=='organization' and not o.results and not o.browser.calls
        assert o.p._decision_matches(before) and lib._note_dirty()
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
        lib.close();guide.close();assert o.d._active=='organization' and not o.results
        if route=='domain':o.d.domain.setCurrentIndex(1);assert o.d._active=='other'
        else:o.d.reject();assert len(o.results)==1
