"""Relocation reading/intents/original evidence; controlled services and temporary notes."""
from pathlib import Path
from types import SimpleNamespace as NS
import hashlib,json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox

from core.model_relocation import RelocationSelection,RelocationRow,RelocationPreview
from test_learning_model_relocation_returns_ui import relocation,Registry,begin,work,terminal
from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def owner(relocation):
    o=relocation;o.readers=[]
    yield o
    for r in o.readers:r.refuse=False;r.close()


def reader(o,marker='collectigenLearningLibraryOwner'):
    r=Reading(o.d,marker);o.readers.append(r);return r


@pytest.mark.parametrize('route',['load','check_files','preview_files','check_ready','apply','preview_recovery','recover','review_result_recovery','setup'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_reading_precedes_every_intent_and_never_replays(owner,monkeypatch,route,marker):
    o=owner;effects=[];monkeypatch.setattr(o.d,'_'+route+'_after_reading',lambda:effects.append(route))
    r=reader(o,marker);getattr(o.d,'_'+route)();assert not effects and not o.tasks
    r.refuse=False;r.close();o.scope.settle(2);assert not effects
    getattr(o.d,'_'+route)();assert effects==[route]


@pytest.mark.parametrize('field',['registry','service','jobs','token','identities','setup'])
@pytest.mark.parametrize('failure',['false','raise'])
def test_failed_reader_source_change_cannot_become_fresh_intent(owner,monkeypatch,field,failure):
    from qt_app import learning_help_search
    o=owner;effects=[];monkeypatch.setattr(o.d,'_apply_after_reading',lambda:effects.append(True))
    def changed(parent):
        if field in {'registry','service','jobs'}:setattr(o.d,field,NS(changed=True))
        elif field=='token':o.d._token='f'*64
        elif field=='identities':o.d.resource_ids=('other',)
        else:o.d.setup_folders=lambda:None
        if failure=='raise':raise RuntimeError('Synthetic reader error')
        return False
    with monkeypatch.context() as patch:
        patch.setattr(learning_help_search,'close_learning_libraries',changed);o.d._apply()
    assert not effects and o.d._relocation_hold and not o.tasks
    o.d._apply();assert not effects


@pytest.mark.parametrize('failure',[False,True])
def test_policy_factory_cannot_change_source_before_effect(owner,failure):
    o=owner
    def factory(snapshot):
        o.d.registry=Registry()
        if failure:raise OSError('Synthetic factory error')
        return NS(protected_roots=None,managed_roots=None,recorded_engine_roots=None)
    o.d.service_factory=factory
    o.d._preview=RelocationPreview('p','a'*64,'d',());o.d._checked_rows=lambda:('row-1',)
    o.d._apply();assert not o.calls and not o.tasks and o.d._relocation_hold


@pytest.mark.parametrize('stage',['setup','policy'])
@pytest.mark.parametrize('error',[OSError,TypeError])
def test_failed_setup_or_policy_cannot_adopt_changed_source(owner,stage,error):
    o=owner
    def change(*args):
        o.d.registry=Registry()
        raise error('Synthetic source mutation during failed setup/policy')
    if stage=='setup':o.d.setup_folders=change;o.d._setup()
    else:
        o.d.service_factory=change;o.d._preview=RelocationPreview('p','a'*64,'d',());o.d._checked_rows=lambda:('row-1',);o.d._apply()
    assert o.d._relocation_hold and not o.calls and not o.tasks
    o.d._load();assert not o.tasks


@pytest.mark.parametrize('route',['accept','reject','done','close','escape','button'])
@pytest.mark.parametrize('busy',[False,True])
def test_reading_precedes_every_result_and_original_cancel(owner,route,busy):
    o=owner;t=begin(o,'read') if busy else None;r=reader(o)
    def finish():
        if route=='accept':o.d.accept()
        elif route=='reject':o.d.reject()
        elif route=='done':o.d.done(77)
        elif route=='close':o.d.close()
        elif route=='escape':QTest.keyClick(o.d,Qt.Key_Escape)
        else:o.d.close_button.click()
    finish();assert not o.finished and not o.cancelled and not o.d._closing
    r.refuse=False;r.close();o.scope.settle(2);assert not o.finished and not o.cancelled
    finish()
    if busy:
        if route in {'accept','done'}:assert not o.cancelled;o.d.reject()
        assert o.cancelled==[t.job_id];work(t);terminal(t);assert o.finished==[0]
    else:assert len(o.finished)==1
    old=list(o.finished);finish();assert o.finished==old


def test_direct_cancel_requires_reading_then_fresh_request(owner):
    o=owner;t=begin(o,'read');r=reader(o);o.d._stop();assert not o.cancelled
    r.refuse=False;r.close();o.scope.settle(2);assert not o.cancelled
    o.d._stop();o.d._stop();assert o.cancelled==[t.job_id]


@pytest.mark.parametrize('kind',['apply','recover'])
def test_late_reading_preserves_known_return_without_close_or_replay(owner,kind):
    o=owner;t=begin(o,kind);work(t);o.d.reject();r=reader(o);terminal(t)
    row=o.d._relocation_returns[-1];assert row['checked_outcomes']==(o.outcome,) and not o.finished
    assert o.d._relocation_hold and not o.d._closing
    calls=list(o.calls);reads=list(o.registry.calls);r.refuse=False;r.close();o.scope.settle(2)
    assert o.calls==calls and o.registry.calls==reads and not o.finished
    o.d.review_return.click();assert row['reviewed'] and 'op-1' in o.d.recovery_details.toPlainText()
    assert o.calls==calls and o.registry.calls==reads
    o.d.close_button.click();assert o.finished==[0]


def test_readonly_original_review_then_explicit_reload_does_not_repeat_write(owner):
    o=owner;o.registry.fail=True;t=begin(o,'apply');work(t);terminal(t,'failed')
    o.d.reject();assert not o.finished
    calls=list(o.calls);reads=len(o.registry.calls);o.d.review_return.click()
    assert 'Original returned relocation evidence' in o.d.recovery_details.toPlainText()
    assert 'complete: Synthetic move return' in o.d.recovery_details.toPlainText()
    assert o.calls==calls and len(o.registry.calls)==reads and o.d.reload.isEnabled()
    o.registry.fail=False;o.d.reload.click();work(o.tasks[-1]);terminal(o.tasks[-1])
    assert o.calls==calls and len(o.registry.calls)==reads+1 and not o.d._relocation_hold


def test_changed_source_can_only_inspect_old_result_and_leave(owner):
    o=owner;t=begin(o,'apply');work(t);o.d.registry=Registry();terminal(t)
    o.d.review_return.click();assert str(o.outcome.source) in o.d.recovery_details.toPlainText()
    assert not o.d.reload.isEnabled();o.d.accept();assert not o.finished
    o.d.reject();assert o.finished==[0] and o.d._parent_closing and o.d._close_parent is None


@pytest.mark.parametrize('change',['reader','registry','identities','factory'])
def test_setup_return_abandons_reload_until_deliberate_new_action(owner,change):
    o=owner
    def setup():
        if change=='reader':reader(o)
        elif change=='registry':o.d.registry=Registry()
        elif change=='identities':o.d.resource_ids=('other',)
        else:o.d.service_factory=lambda *a:NS(changed=True)
    o.d.setup_folders=setup;o.d._setup();assert not o.tasks
    for r in o.readers:r.refuse=False;r.close()
    o.scope.settle(2);assert not o.tasks
    if change=='reader':o.d.reload.click();assert len(o.tasks)==1
    else:assert o.d._relocation_hold


@pytest.mark.parametrize('late_reader',[False,True])
def test_parent_completion_once_or_abandoned_with_new_reading(owner,late_reader):
    o=owner;continued=[]
    o.d.finished.connect(lambda result:o.d._close_parent() if getattr(o.d,'_parent_closing',False) and getattr(o.d,'_close_parent',None) else None)
    t=begin(o,'read');assert not o.d.request_parent_close(lambda:continued.append(True))
    r=reader(o) if late_reader else None;work(t);terminal(t)
    if late_reader:
        assert not continued and not o.finished and o.d._close_parent is None
        r.refuse=False;r.close();o.scope.settle(2);assert not continued and not o.finished
        o.d.review_return.click();o.d.reject();assert o.finished==[0] and not continued
    else:assert continued==[True] and o.finished==[0]


def test_idle_parent_completion_uses_true_return_without_stored_callback(owner):
    o=owner;continued=[]
    if o.d.request_parent_close(lambda:continued.append(True)):continued.append(True)
    assert continued==[True] and o.finished==[0] and o.d._close_parent is None
    assert not o.d.request_parent_close(lambda:continued.append(True))


@pytest.mark.parametrize('changed_in_finished',[False,True])
def test_parent_callback_requires_actual_settlement_and_is_consumed_once(owner,changed_in_finished):
    o=owner;continued=[]
    if changed_in_finished:
        o.d.finished.connect(lambda result:setattr(o.d,'registry',Registry()) if o.d._relocation_result_delivered else None)
    o.d.finished.connect(lambda result:o.d._close_parent() if getattr(o.d,'_close_parent',None) else None)
    t=begin(o,'read');o.d.request_parent_close(lambda:continued.append(True));callback=o.d._close_parent
    o.d.finished.emit(77);assert not continued and o.d._task is t and not o.d._relocation_result_delivered
    work(t);terminal(t);callback();callback()
    assert continued==([] if changed_in_finished else [True]) and o.d._close_parent is None


def test_new_reader_during_settlement_consumes_original_intent(owner,monkeypatch):
    from qt_app import learning_help_search
    o=owner;effects=[];monkeypatch.setattr(o.d,'_apply_after_reading',lambda:effects.append(True))
    def new(parent):reader(o);return True
    with monkeypatch.context() as patch:
        patch.setattr(learning_help_search,'close_learning_libraries',new);o.d._apply()
    assert not effects
    for r in o.readers:r.refuse=False;r.close()
    o.scope.settle(2);assert not effects
    o.d._apply();assert effects==[True]


def test_reentrant_parent_close_during_reading_does_not_create_pending_authority(owner,monkeypatch):
    from qt_app import learning_help_search
    o=owner;continued=[];effects=[];monkeypatch.setattr(o.d,'_apply_after_reading',lambda:effects.append(True))
    def close(parent):
        assert not o.d.request_parent_close(lambda:continued.append(True))
        return True
    with monkeypatch.context() as patch:
        patch.setattr(learning_help_search,'close_learning_libraries',close);o.d._apply()
    assert effects==[True] and not continued and not getattr(o.d,'_parent_closing',False)
    assert o.d._relocation_parent_request is None and not o.finished


def populate(o):
    d=o.d;d.resource_ids=('resource',)
    snapshot={'resources':{'resource':{'locations':[{'path':str(o.outcome.source)}],
        'declarations':[{'role':'lora','family':'SDXL'}],'user':{'display_name':'Synthetic selected model'}}},'model_relocations':{}}
    d._loaded((snapshot,'a'*64));return snapshot


def test_native_checkbox_gesture_is_consumed_before_reading_and_fresh_input_works(owner):
    o=owner;populate(o);item=o.d.files.topLevelItem(0);o.d.files.setCurrentItem(item);r=reader(o)
    o.d.activateWindow();o.d.files.setFocus();QTest.keyClick(o.d.files,Qt.Key_Space)
    assert item.checkState(0)==Qt.Unchecked and r.isVisible()
    r.refuse=False;r.close();o.scope.settle(2);assert item.checkState(0)==Qt.Unchecked
    QTest.keyClick(o.d.files,Qt.Key_Space);assert item.checkState(0)==Qt.Checked


def test_exact_relocation_guide_and_all_prior_objects_and_bindings():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    from test_learning_bundled_topics import _assert_source_boundary
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());current=json.loads(Path('docs/patches/LRN-01G99A2-reviewed-identity.json').read_bytes())
    old=json.loads(Path('docs/patches/LRN-01H8C-reviewed-identity.json').read_bytes())
    # The central shipped snapshot owns full-cohort identity; this check owns its guide.
    assert all(LEARNING_CONTEXT_TOPICS[k]==v for k,v in old['context_topics'].items())
    t=next(t for t in d['topics'] if t['topic_id']=='learning:model-relocation');assert t['topic_id']=='learning:model-relocation' and t['body']==SECTION_HELP['model-relocation'];_assert_source_boundary(t)
    for words in ['standalone model file','Engine folder settings are not changed','Save Note','Review Original Result','source retirement','Finishing a reader','no move, recovery, registry read']:
        assert words.casefold() in t['body'].casefold()


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_choices_move_hold_original_review_reload_and_exact_guide(owner,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme);d.resize(1200,800);snapshot=populate(o);group=theme+'-relocation-completion'
    o.registry.snapshot=lambda:(snapshot,'a'*64) if not o.registry.fail else (_ for _ in ()).throw(OSError('Synthetic registry read unavailable'))
    d.check_files.click()
    for widget in d._sources['resource'][1:]:
        d.activateWindow();widget.setFocus();QTest.keyClick(widget,Qt.Key_End)
        assert widget.currentData() is not None
    preview=RelocationPreview('p','a'*64,'digest',(RelocationRow('row-1',RelocationSelection('resource',o.outcome.source,'lora','SDXL'),o.outcome.destination,'synthetic','ready','Synthetic ready row'),))
    o.service.preview=lambda *a,**kw:preview
    d.preview_button.click();work(o.tasks[-1]);terminal(o.tasks[-1]);d.check_ready.click()
    assert d.apply_button.isEnabled() and d.apply_button.property('primary');capture(d,group,'01_exact_move_review')
    guide,lib=read(d,library);assert lib._context=='model-relocation' and lib._current.topic.topic_id=='learning:model-relocation'
    scroll(lib._reader.guide,lib._reader,group,'02_full_guide');lib._reader.close();lib.close();guide.close();o.scope.settle(2)
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus);QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible());d.help_button._help_dialog.close()
    o.registry.fail=True;d.apply_button.click();work(o.tasks[-1]);terminal(o.tasks[-1],'failed')
    assert d.review_return.property('primary');capture(d,group,'03_known_move_held')
    d.review_return.click();assert 'op-1' in d.recovery_details.toPlainText();capture(d,group,'04_original_evidence')
    o.registry.fail=False;d.reload.click();work(o.tasks[-1]);terminal(o.tasks[-1]);assert len(o.calls)==1
    assert d.rows.topLevelItemCount()==0 and 'No current move preview' in d.review_summary.text()
    assert d.review_return.isEnabled() and d.close_button.property('primary')
    calls=list(o.calls);d.review_return.click();assert 'op-1' in d.recovery_details.toPlainText() and o.calls==calls
    capture(d,group,'05_explicit_reload');d.close_button.click();assert o.finished==[0]


def test_failed_note_save_holds_read_intent_until_fresh_click(owner,library,monkeypatch):
    o=owner;guide,lib=read(o.d,library);lib._reader.close();lib.notes_button.click()
    QTest.keyClicks(lib.note,'Synthetic independent relocation note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    o.d.reload.click();assert not o.tasks and lib._note_dirty()
    save=library[0].save_note
    def fail(*a,**kw):raise OSError('Synthetic note save failure')
    monkeypatch.setattr(library[0],'save_note',fail);lib.save_note_button.click();wait_for(lambda:lib._task is None)
    o.d.reload.click();assert not o.tasks and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',save);lib.save_note_button.click();wait_for(lambda:lib._task is None and not lib._note_dirty())
    lib.close();guide.close();o.scope.settle(2);assert not o.tasks
    o.d.reload.click();assert len(o.tasks)==1
