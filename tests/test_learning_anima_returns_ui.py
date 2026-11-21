"""Actual return custody with original UI callbacks and typed synthetic services."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from core.training_anima import AnimaResourcePreparation,AnimaPrepared,AnimaPreview,AnimaVerifiedResult
from core.training_process import TrainingProcessResult
from test_training_anima_ui import Service,setup,synthetic_prepared
from test_learning_anima_completion_ui import anima,reader
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def returned_anima(anima,monkeypatch):
    o=anima;o.d.service=Service();o.d.registry.snapshot=lambda:({},'1'*64)
    o.d.package.package_fingerprint='a'*64
    values=setup(Path('D:/Synthetic'))
    for key,line in o.d.fields.items():line.setText(values[key])
    o.d.run_name.setText(values['run_name']);o.d._actions()
    o.published=[];o.registered=[];o.d.reviewRetained.connect(o.published.append)
    o.d.resourceRegistered.connect(o.registered.append)
    return o


def work(t):return t.operation(NS(cancel_requested=False,update=lambda *a:None))


def terminal(t,signal,value=None):
    if signal=='complete':t.signals.complete.emit(value)
    elif signal=='failed':t.signals.failed.emit('Synthetic late terminal failure')
    else:t.signals.cancelled.emit()


def settle(o):
    t=o.tasks[-1];v=work(t);terminal(t,'complete',v);return v


def ready(o):o.d.preview_button.click();settle(o);assert type(o.d._preview) is AnimaPreview
def prepared(o):ready(o);o.d.prepare_button.click();settle(o);assert type(o.d._prepared) is AnimaPrepared


def begin(o,kind):
    if kind=='readiness':o.d.preview_button.click()
    elif kind=='prepare':ready(o);o.d.prepare_button.click()
    elif kind in {'run','recover','launch-check','verify','register'}:
        prepared(o);p=o.d._prepared
        if kind=='run':o.d.acknowledge.setChecked(True);o.d.start_button.click()
        elif kind in {'recover','launch-check'}:
            o.d._run_attempted=True
            o.d._outcome=None if kind=='launch-check' else TrainingProcessResult('recovery_required',p.plan.destination,'Synthetic recovery',None,False,'d'*64)
            o.d.service.open_review=lambda path:(p,None,o.d.qualification_path)
            o.d._actions();o.d.recover_button.click()
        else:
            o.d.acknowledge.setChecked(True);o.d.start_button.click();settle(o)
            o.d.verify_button.click()
            if kind=='register':settle(o);o.d.register_button.click()
    return o.tasks[-1]


@pytest.mark.parametrize('kind',['readiness','prepare','run','recover','launch-check','verify','register'])
@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
@pytest.mark.parametrize('closing',[False,True])
def test_actual_returns_survive_terminal_kind_and_close_once(returned_anima,kind,signal,closing):
    o=returned_anima;t=begin(o,kind);value=work(t);before=len(o.published);before_registered=len(o.registered)
    if closing:o.d.reject()
    terminal(t,signal,NS(forged=True))
    r=o.d._anima_returns[-1]
    assert r['returned'] and r['result'] is value and r['validated'] and r['acknowledged'],r.get('error')
    if kind=='prepare':assert o.d._prepared is value[2]
    elif kind=='run':assert o.d._outcome is value
    elif kind=='recover':assert o.d._outcome is value
    elif kind=='verify':assert o.d._verified is value
    elif kind=='register':assert o.d._registered and o.registered[-1]==value
    assert o.finished==([0] if closing else [])
    count=len(o.published);registered_count=len(o.registered);receipts=len(o.d._anima_returns)
    for duplicate in ['complete','failed','cancelled']:terminal(t,duplicate,value)
    assert len(o.published)==count and len(o.registered)==registered_count and len(o.d._anima_returns)==receipts
    assert count-before==(0 if kind in {'readiness','verify'} else 1)
    assert registered_count-before_registered==(1 if kind=='register' else 0)


@pytest.mark.parametrize('kind',['prepare','run','register'])
def test_signal_payload_cannot_invent_actual_operation_return(returned_anima,kind):
    o=returned_anima;t=begin(o,kind);before=len(o.published);before_registered=len(o.registered)
    terminal(t,'complete',NS(fake=True));r=o.d._anima_returns[-1]
    assert not r['returned'] and not r['acknowledged'] and o.d._anima_acknowledgement_held
    assert len(o.published)==before and len(o.registered)==before_registered
    o.d.accept();assert not o.finished


@pytest.mark.parametrize('kind',['prepare','register'])
def test_projection_retry_reuses_return_without_repeating_operation_or_notifications(returned_anima,monkeypatch,kind):
    o=returned_anima;t=begin(o,kind);v=work(t);calls=list(o.d.service.calls)
    original=o.d._publish_review
    def fail():raise RuntimeError('Synthetic review projection unavailable')
    monkeypatch.setattr(o.d,'_publish_review',fail);before=len(o.published);terminal(t,'cancelled')
    r=o.d._anima_returns[-1]
    assert r['result'] is v and r['validated'] and not r['acknowledged']
    assert o.d.review_return_button.isVisible() and o.d.review_return_button.isEnabled()
    assert len(o.published)==before+1
    before_registered=len(o.registered)
    monkeypatch.setattr(o.d,'_publish_review',original);o.d.review_return_button.click()
    assert r['acknowledged'] and not o.d._anima_acknowledgement_held
    assert o.d.service.calls==calls and len(o.published)==before+1 and len(o.registered)==before_registered


def test_chartless_prepare_failure_preserves_actual_review_before_storage_projection(returned_anima,monkeypatch):
    o=returned_anima;t=begin(o,'prepare');v=work(t);original=o.d._show_storage
    monkeypatch.setattr(o.d,'_show_storage',lambda:(_ for _ in ()).throw(RuntimeError('Synthetic storage panel failed')))
    terminal(t,'failed');assert o.d._anima_returns[-1]['result'] is v and o.published[-1]['prepared'] is v[2]
    monkeypatch.setattr(o.d,'_show_storage',original);o.d.review_return_button.click()
    assert o.d._anima_returns[-1]['acknowledged'] and o.d._prepared is v[2]


@pytest.mark.parametrize('invalid',['destination','candidate','untyped','source-generation'])
def test_wrong_preparation_is_retained_without_adoption(returned_anima,monkeypatch,invalid):
    o=returned_anima;ready(o);p=o.d._preview
    original=o.d.service.prepare
    def bad(*a,**kw):
        v=original(*a,**kw)
        if invalid=='destination':return replace(v,plan=replace(v.plan,name='another-run'))
        if invalid=='candidate':return replace(v,preview=replace(v.preview,mode='trial'))
        if invalid=='untyped':return NS(**vars(v))
        return v
    monkeypatch.setattr(o.d.service,'prepare',bad);o.d.prepare_button.click();t=o.tasks[-1];v=work(t)
    if invalid=='source-generation':o.d._generation+=1
    terminal(t,'complete',v)
    assert o.d._anima_returns[-1]['result'] is v and not o.d._anima_returns[-1]['acknowledged']
    assert o.d._prepared is None and not o.published and not o.d.start_button.isEnabled()


def resources(o,*,retained=False):
    service=o.d.service;selected=service.prepare_selection(o.d.package.destination,o.d._request(),Path('D:/Synthetic/selection'),should_cancel=lambda:False)
    path=Path('D:/Synthetic/runs/resource-review/anima-resources.json')
    selected=replace(selected,execution_receipt=str(path),execution_id='f'*32)
    p=service.preview(selected,o.d._settings(),qualification_path=o.d.qualification_path,should_cancel=lambda:False)
    run=synthetic_prepared(p,Path('D:/Synthetic/runs'),'retained-run')
    r=AnimaResourcePreparation(selected,p.settings,'ready','Synthetic resources retained',path,
        'a'*32,'bound',run.preparation_root/'anima-review.json' if retained else None)
    service.open_resources=lambda *a,**kw:r
    service.recover_resources=lambda *a,**kw:r
    service.packages=NS(verify=lambda *a,**kw:o.d.package)
    service.open_review=lambda *a:(run,None,o.d.qualification_path)
    return r,run


@pytest.mark.parametrize('kind',['resources-open','resources-recover','discard'])
@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
def test_resource_returns_are_retained_without_copy_or_release_replay(returned_anima,kind,signal,monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    o=returned_anima;r,p=resources(o)
    if kind=='resources-open':o.d.open_resource_preparation(r.receipt_path)
    else:
        o.d._resource_receipt=r.receipt_path;o.d._resource_preparation=r;o.d._selection=r.selection
        o.d._actions()
        if kind=='resources-recover':o.d.retry_resources_button.click()
        else:
            o.d.service.cache_discard=lambda *a,**kw:'released'
            monkeypatch.setattr(QMessageBox,'question',lambda *a,**kw:QMessageBox.Yes)
            o.d.discard_resources_button.click()
    t=o.tasks[-1];v=work(t);terminal(t,signal,v);row=o.d._anima_returns[-1]
    assert row['kind']==kind and row['result'] is v and row['acknowledged'],row['error']
    if kind=='discard':assert o.d._resource_receipt is None
    else:assert o.d._resource_preparation is r


@pytest.mark.parametrize('blocked',['none','close','reading'])
def test_resource_return_retained_entry_is_one_shot_and_close_reading_safe(returned_anima,blocked):
    o=returned_anima;r,p=resources(o,retained=True);o.d.open_resource_preparation(r.receipt_path)
    t=o.tasks[-1];v=work(t)
    if blocked=='close':o.d.reject()
    if blocked=='reading':read=reader(o)
    terminal(t,'complete',v);parent=o.d._anima_returns[-1]
    if blocked!='none':
        assert len(o.tasks)==1 and not o.finished and o.d._anima_acknowledgement_held
        if blocked=='reading':read.refuse=False;read.close();o.scope.settle(2)
        assert len(o.tasks)==1
        o.d.review_return_button.click()
    assert len(o.tasks)==2 and o.d._task is o.tasks[-1]
    read_task=o.tasks[-1];settle(o)
    assert o.d._prepared is p and not o.d._registered
    terminal(t,'complete',v);terminal(read_task,'complete',None)
    assert len(o.tasks)==2 and len(o.published)==1 and not o.finished


@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
@pytest.mark.parametrize('closing',[False,True])
def test_setup_return_uses_actual_dictionary_once(returned_anima,signal,closing):
    o=returned_anima;value=setup(Path('D:/Synthetic'));o.d.saved_setup=lambda **kw:value
    o.d.saved_button.setEnabled(True);o.d.saved_button.click();t=o.tasks[-1];actual=work(t)
    if closing:o.d.reject()
    terminal(t,signal,NS(fake=True));r=o.d._anima_returns[-1]
    assert r['kind']=='setup' and r['result'] is actual and r['acknowledged']
    assert o.finished==([0] if closing else []) and not o.published


@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
def test_retained_run_return_is_exact_and_keeps_registration_separate(returned_anima,signal):
    o=returned_anima;r,p=resources(o,retained=True);o.d._registered=True
    o.d.open_retained_review(p.preparation_root/'anima-review.json');t=o.tasks[-1];v=work(t)
    terminal(t,signal,None);record=o.d._anima_returns[-1]
    assert record['kind']=='retained-open' and record['result'] is v and record['acknowledged']
    assert o.d._prepared is p and not o.d._registered and o.published[-1]['registered'] is False


def test_review_projection_refusal_never_replays_when_reader_later_closes(returned_anima,monkeypatch):
    o=returned_anima;t=begin(o,'prepare');v=work(t);original=o.d._publish_review
    monkeypatch.setattr(o.d,'_publish_review',lambda:(_ for _ in ()).throw(RuntimeError('Synthetic view unavailable')))
    terminal(t,'complete',v);r=o.d._anima_returns[-1];read=reader(o);calls=list(o.d.service.calls)
    monkeypatch.setattr(o.d,'_publish_review',original);o.d.review_return_button.click()
    assert not r['acknowledged'] and o.d.service.calls==calls
    read.refuse=False;read.close();o.scope.settle(2);assert not r['acknowledged']
    o.d.review_return_button.click();assert r['acknowledged'] and o.d.service.calls==calls


@pytest.mark.parametrize('wrong',['process','verified','verified-path','registration','resource-receipt'])
def test_other_run_or_resource_facts_never_authorize_next_step(returned_anima,monkeypatch,wrong):
    o=returned_anima
    if wrong=='resource-receipt':
        r,p=resources(o);o.d._resource_receipt=r.receipt_path
        o.d.service.recover_resources=lambda *a,**kw:replace(r,receipt_path=Path('D:/Synthetic/other-receipt'))
        o.d._actions();o.d.retry_resources_button.click()
    elif wrong=='process':
        prepared(o);p=o.d._prepared
        o.d.service.execute=lambda *a,**kw:TrainingProcessResult('exited_unverified',Path('D:/Synthetic/other-run'),'Wrong run',0,True,'d'*64)
        o.d.acknowledge.setChecked(True);o.d.start_button.click()
    elif wrong in {'verified','verified-path'}:
        prepared(o);o.d.acknowledge.setChecked(True);o.d.start_button.click();settle(o)
        original=o.d.service.verify_result
        o.d.service.verify_result=lambda *a,**kw:replace(original(*a,**kw),
            **({'journal_tip':'e'*64} if wrong=='verified' else {'output_path':Path('D:/Synthetic/other-model')}))
        o.d.verify_button.click()
    else:
        t=begin(o,'register')
        o.d.service.register=lambda *a,**kw:'sha256:'+'b'*64
    t=o.tasks[-1];v=work(t);before=len(o.published);terminal(t,'complete',v)
    record=o.d._anima_returns[-1]
    assert record['result'] is v and not record['acknowledged'] and o.d._anima_acknowledgement_held
    assert not o.registered and len(o.published)==before
    assert not o.d.start_button.isEnabled() and not o.d.register_button.isEnabled()


def test_notification_attempt_is_not_repeated_by_explicit_projection_review(returned_anima,monkeypatch):
    o=returned_anima;t=begin(o,'prepare');v=work(t);attempts=[];actual=o.d.reviewRetained
    def fail(payload):attempts.append(payload);raise RuntimeError('Synthetic notification boundary failed')
    monkeypatch.setattr(o.d,'reviewRetained',NS(emit=fail));terminal(t,'failed')
    r=o.d._anima_returns[-1]
    assert len(attempts)==1 and r['review_notification_attempted'] and not r['acknowledged']
    monkeypatch.setattr(o.d,'reviewRetained',actual);o.d.review_return_button.click()
    assert r['acknowledged'] and len(attempts)==1 and not o.published


def test_readiness_cannot_promote_truthy_unknown_ready_flag(returned_anima,monkeypatch):
    o=returned_anima;original=o.d.service.preview
    monkeypatch.setattr(o.d.service,'preview',lambda *a,**kw:replace(original(*a,**kw),ready='unknown'))
    o.d.preview_button.click();t=o.tasks[-1];v=work(t);terminal(t,'complete',v)
    assert o.d._preview is None and not o.d.prepare_button.isEnabled()
    assert o.d._anima_returns[-1]['result'] is v and not o.d._anima_returns[-1]['acknowledged']


def test_held_label_with_process_journal_cannot_release_restart_permission(returned_anima,monkeypatch):
    o=returned_anima;prepared(o);p=o.d._prepared
    monkeypatch.setattr(o.d.service,'execute',lambda *a,**kw:TrainingProcessResult('held',p.plan.destination,
        'Synthetic contradictory ownership',None,False,'d'*64))
    o.d.acknowledge.setChecked(True);o.d.start_button.click();t=o.tasks[-1];v=work(t);terminal(t,'complete',v)
    assert o.d._run_attempted and not o.d.start_button.isEnabled() and not o.d.open_button.isEnabled()
    assert o.d._anima_returns[-1]['result'] is v and not o.d._anima_returns[-1]['acknowledged']


def test_explicit_resource_restore_keeps_its_reviewed_adapter_settings(returned_anima):
    o=returned_anima;r,p=resources(o);r=replace(r,settings=replace(r.settings,rank=8))
    o.d.service.open_resources=lambda *a,**kw:r
    o.d.open_resource_preparation(r.receipt_path);settle(o)
    assert o.d._anima_returns[-1]['acknowledged'] and o.d.rank.value()==8
    assert o.d._resource_preparation is r and o.d._prepared is None


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_known_return_projection_hold_and_explicit_review(returned_anima,monkeypatch,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=returned_anima;apply_theme(o.scope.app,theme);t=begin(o,'prepare');v=work(t)
    original=o.d._show_storage
    def fail():raise RuntimeError('Synthetic storage view unavailable')
    monkeypatch.setattr(o.d,'_show_storage',fail);terminal(t,'failed')
    assert o.d.review_return_button.isVisible() and o.d.review_return_button.isEnabled()
    assert not o.d.start_button.isEnabled()
    capture(o.d,theme+'-anima-returns','01_return_retained')
    monkeypatch.setattr(o.d,'_show_storage',original);o.d.review_return_button.click()
    assert o.d._prepared is v[2] and o.d._anima_returns[-1]['acknowledged']
    capture(o.d,theme+'-anima-returns','02_return_reviewed')
