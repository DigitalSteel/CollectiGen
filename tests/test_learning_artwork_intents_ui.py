"""Remaining artwork intents; native chooser and every artwork producer intercepted."""
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog

from test_learning_artwork_completion_ui import artwork, reading, removal
from test_learning_focused_help_ui import library, wait_for, capture
from test_learning_setup_export_review_ui import read, scroll
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture(autouse=True)
def source_controls_available(monkeypatch):
    """Supply only the constructor inputs enabling the original source controls."""
    from qt_app import model_artwork_dialog as owner
    original=owner.ModelArtworkDialog.__init__
    def init(self,*a,**kw):
        kw.setdefault('registry',object())
        kw.setdefault('swarm_service_factory',lambda *a:pytest.fail('Actual Swarm factory forbidden'))
        original(self,*a,**kw)
    monkeypatch.setattr(owner.ModelArtworkDialog,'__init__',init)


def prepare(o, route, monkeypatch):
    d=o.d; chosen=[]; operation='a'*32
    path=d.service.root/operation/'receipt.json'
    def choose(*a,**k):chosen.append(True);return (str(path) if 'open' in route else 'synthetic.png','')
    monkeypatch.setattr(QFileDialog,'getOpenFileName',choose)
    if route in ('recover','new'):d._operation_id=operation
    if route in ('find','swarm-read'):
        d.source_kind.setCurrentIndex(1)
        d.swarm_path.addItem('Synthetic permanent model','synthetic-model.safetensors')
        d.swarm_path.setCurrentIndex(1)
        d._snapshot={'resources':{d.resource_id:{'locations':[]}}}
        d.swarm_service_factory=lambda *a:pytest.fail('Actual Swarm factory forbidden')
        d._swarm_service=object()
        d.swarm_source.addItem('Synthetic matching entry',NS(subtype='LoRA',model_name='Synthetic model'))
        d.swarm_source.setCurrentIndex(1)
    d._actions();o.calls.clear()
    routes={'reload':d.reload,'choose':d._choose,'preview':lambda:d.preview_path('synthetic.png'),
            'remove':d._review_remove,'recover':d._recover_review,'open':d._open_recovery,
            'open-path':lambda:d.open_recovery_path(path),'new':d._new_review,
            'find':d._find_swarm,'swarm-read':d._read_swarm}
    return routes[route],chosen


@pytest.mark.parametrize('route',['reload','choose','preview','remove','recover','open','open-path','new','find','swarm-read'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_each_intent_refuses_before_mutation_and_requires_explicit_retry(artwork,monkeypatch,route,marker):
    o=artwork;action,chosen=prepare(o,route,monkeypatch)
    review={'synthetic':'review'};o.d._review=review;o.d._mode='retained-review'
    before=(o.d._review,o.d._mode,o.d._operation_id,o.d.recovery_id.text())
    r=reading(o,marker);action()
    assert not chosen and not o.calls
    assert (o.d._review,o.d._mode,o.d._operation_id,o.d.recovery_id.text())==before
    r.refuse=False;r.close();o.scope.settle(2)
    assert not chosen and not o.calls
    action()
    if route=='remove':assert o.d._mode=='remove' and not o.calls
    else:assert len(o.calls)==1
    assert len(chosen)==(1 if route in ('choose','open') else 0)


@pytest.mark.parametrize('combo',['source_kind','swarm_path','swarm_source'])
def test_visible_choice_refusal_restores_index_and_review(artwork,combo):
    o=artwork;d=o.d
    if combo!='source_kind':
        d.source_kind.setCurrentIndex(1)
        target=getattr(d,combo)
        target.addItem('Synthetic first','first');target.addItem('Synthetic second','second')
        target.setCurrentIndex(1)
    target=getattr(d,combo);d._actions();review=removal(o);before=target.currentIndex()
    r=reading(o);target.setFocus();QTest.keyClick(target,Qt.Key_Down)
    assert target.currentIndex()==before and d._review is review and not o.calls
    r.refuse=False;r.close();o.scope.settle(2)
    assert target.currentIndex()==before and d._review is review
    target.setFocus();QTest.keyClick(target,Qt.Key_Down)
    assert target.currentIndex()!=before and d._review is None and not o.calls


@pytest.mark.parametrize('route',['choose','open'])
def test_late_native_choice_reading_refuses_without_inspection_or_replay(artwork,monkeypatch,route):
    o=artwork;action,chosen=prepare(o,route,monkeypatch);review=removal(o)
    def choose(*a,**k):
        chosen.append(True);reading(o)
        return (str(o.d.service.root/('a'*32)/'receipt.json') if route=='open' else 'synthetic.png','')
    monkeypatch.setattr(QFileDialog,'getOpenFileName',choose)
    action();assert len(chosen)==1 and not o.calls and o.d._review is review
    o.readers[-1].refuse=False;o.readers[-1].close();o.scope.settle(2)
    assert not o.calls


@pytest.mark.parametrize('change',['resource','revision','review','service','selection','nested'])
def test_intent_revalidates_source_and_drops_reentrant_actions(artwork,monkeypatch,change):
    from qt_app import learning_help_search as helper
    o=artwork;removal(o)
    def settle(d):
        if change=='resource':d.resource_id='changed'
        elif change=='revision':d._revision='changed'
        elif change=='review':d._review={'changed':True}
        elif change=='service':d.service=object()
        elif change=='selection':
            from PySide6.QtCore import QSignalBlocker
            with QSignalBlocker(d.source_kind):d.source_kind.setCurrentIndex(1)
        else:d.reload();d._apply();d.reject()
        return True
    monkeypatch.setattr(helper,'close_learning_libraries',settle)
    o.d.preview_path('synthetic.png')
    assert o.calls==(['Reviewing selected local image'] if change=='nested' else [])
    assert not o.results


def test_explicit_cancel_settles_reading_before_exact_task_request(artwork):
    o=artwork;task=NS(job_id='controlled');o.d._task=task;o.d._actions();r=reading(o)
    QTest.mouseClick(o.d.cancel,Qt.LeftButton)
    assert not o.cancels and o.d._task is task
    r.refuse=False;r.close();o.scope.settle(2);assert not o.cancels
    QTest.mouseClick(o.d.cancel,Qt.LeftButton)
    assert o.cancels==['controlled'] and o.d._task is task


@pytest.mark.parametrize('route',['choose','open'])
def test_native_chooser_reentrancy_and_changed_source(artwork,monkeypatch,route):
    o=artwork;action,chosen=prepare(o,route,monkeypatch)
    def choose(*a,**k):
        chosen.append(True);action();o.d._apply();o.d.reject()
        o.d._revision='changed-during-chooser'
        return (str(o.d.service.root/('a'*32)/'receipt.json') if route=='open' else 'synthetic.png','')
    monkeypatch.setattr(QFileDialog,'getOpenFileName',choose)
    action();assert len(chosen)==1 and not o.calls and not o.results


def test_exact_guide_body_context_and_prior_topics():
    import json,hashlib
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    identity=json.loads(Path('docs/patches/LRN-01G91B-reviewed-identity.json').read_bytes())
    assert hashlib.sha256(json.dumps(c['topics'][:identity['topic_count']-1],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==identity['previous_topic_objects_sha256']
    topic=next(t for t in c['topics'] if t['topic_id']=='learning:model-artwork')
    assert topic['topic_id']=='learning:model-artwork' and topic['body']==SECTION_HELP['model-artwork']
    assert LEARNING_CONTEXT_TOPICS['model-artwork']==topic['topic_id']
    for text in ('not a saved association','no dependable content rating','Closing a reader never replays',
                 'stop request is not an undo','preserves earlier receipts','remain separately unqualified'):
        assert text in topic['body']


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_source_recovery_and_exact_guide_route(artwork,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=artwork;d=o.d;apply_theme(o.scope.app,theme);group=theme+'-artwork-guidance'
    assert d.source_controls.isVisible() and not d.recovery_panel.isVisible()
    capture(d,group,'01_default')
    QTest.mouseClick(d.recovery_toggle,Qt.LeftButton);assert d.recovery_panel.isVisible()
    capture(d,group,'02_recovery')
    QTest.mouseClick(d.recovery_toggle,Qt.LeftButton)
    review=removal(o);guide,lib=read(d,library)
    assert lib._context=='model-artwork' and lib._current.topic.topic_id=='learning:model-artwork'
    reader=lib._reader
    reader.guide.setFocus();QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier)
    QTest.keyClicks(reader.find_text,'stop request is not an undo');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert reader.guide.textCursor().hasSelection();capture(reader,group,'03_guide_find')
    reader.close();lib.close();guide.close()
    assert d._review is review and not o.calls
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
    d.help_button._help_dialog.close();assert not o.calls and d._review is review


def test_exact_note_failed_save_retains_source_intent_until_retry(artwork,library,monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    o=artwork;d=o.d;review=removal(o);guide,lib=read(d,library);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic artwork decision note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    QTest.mouseClick(d.reload_button,Qt.LeftButton)
    assert d._review is review and lib._note_dirty() and not o.calls
    save=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic note save refused')
    monkeypatch.setattr(library[0],'save_note',fail);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None)
    QTest.mouseClick(d.reload_button,Qt.LeftButton);assert d._review is review and not o.calls
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();guide.close();o.scope.settle(2)
    assert not o.calls
    QTest.mouseClick(d.reload_button,Qt.LeftButton);assert o.calls==['Reading recorded artwork']


@pytest.mark.parametrize('route',['choose','open'])
def test_cancelled_native_file_choice_preserves_proposal(artwork,monkeypatch,route):
    o=artwork;action,chosen=prepare(o,route,monkeypatch);review=removal(o)
    monkeypatch.setattr(QFileDialog,'getOpenFileName',lambda *a,**k:('',''))
    action();assert o.d._review is review and not o.calls


def test_read_only_artwork_has_guide_reload_and_no_change_controls(artwork):
    from qt_app.model_artwork_dialog import ModelArtworkDialog
    o=artwork;d=ModelArtworkDialog(o.d.service,o.d.jobs,'synthetic-read-only',read_only=True)
    o.scope.show(d,size=(1000,760))
    assert d.help_button.isVisible() and d.reload_button.isVisible()
    assert not d.source_controls.isVisible() and not d.recovery_toggle.isVisible()
    assert not d.choose.isVisible() and not d.remove.isVisible() and not d.apply.isVisible()
    d.reject();assert not d.isVisible()


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_swarm_unavailable_and_read_only_routes(artwork,theme,guided_source_font):
    from PySide6.QtGui import QImage
    from qt_app.theme import apply_theme
    from qt_app.model_artwork_dialog import ModelArtworkDialog
    o=artwork;d=o.d;apply_theme(o.scope.app,theme);group=theme+'-artwork-source-branches'
    d.source_kind.setFocus();QTest.keyClick(d.source_kind,Qt.Key_Down)
    assert d.source_kind.currentData()=='swarm' and d.swarm_controls.isVisible()
    assert 'No permanent registered file' in d.status.text() and not d.find_swarm.isEnabled()
    capture(d,group,'01_swarm_unavailable')
    readonly=ModelArtworkDialog(d.service,d.jobs,'synthetic-read-only',read_only=True)
    o.scope.show(readonly,size=(1000,760))
    readonly._loaded((None,'synthetic-read-only-revision',QImage(),'',None));readonly._actions()
    assert readonly.consequences.text().startswith('No artwork is assigned')
    assert readonly.help_button.isVisible() and readonly.reload_button.isVisible()
    assert not readonly.source_controls.isVisible() and not readonly.recovery_toggle.isVisible()
    capture(readonly,group,'02_read_only');readonly.reject()
