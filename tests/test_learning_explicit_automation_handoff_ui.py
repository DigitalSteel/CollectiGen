"""F11 original modal handoffs; no Automation, rule or image jobs execute."""
import json,os,sys,traceback
from pathlib import Path
import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QDialog,QPushButton
from shiboken6 import isValid
from test_learning_tag_details_factory_ui import harness as original_harness,Reading,button
from test_learning_tag_details_factory_ui import test_alias_matching_dispatch_requires_actual_completion_after_explicit_retry
from test_learning_guided_review_completion_ui import guided_source_font
from test_learning_focused_help_ui import capture


@pytest.fixture(autouse=True)
def no_unhandled_qt_callbacks(monkeypatch):
    errors=[]
    monkeypatch.setattr(sys,'excepthook',lambda kind,value,tb:errors.append(''.join(traceback.format_exception(kind,value,tb))))
    yield
    assert not errors,errors


@pytest.fixture
def harness(original_harness,request,monkeypatch):
    o=original_harness
    settle=o.scope.settle
    def settle_visible_owner(rounds=4):
        dialog=o.page._active_tag_editor_dialog
        # A synchronous finished signal already completed this modal. Return
        # to its exec caller before re-entering the platform dispatcher.
        assert dialog is None or not dialog._tag_delivered, 'Return from the completed modal before pumping Qt events'
        settle(rounds)
    monkeypatch.setattr(o.scope,'settle',settle_visible_owner)
    def run(scenario):
        receipt={'test':request.node.name,'phase':'starting','driver_entered':False,'driver_returned':False,'finished':[]}
        errors=[];timer=QTimer();timer.setSingleShot(True)
        def expired():
            errors.append(AssertionError('Modal deadline: '+repr(receipt)))
            dialog=o.page._active_tag_editor_dialog
            # Test cleanup only, even if already hidden. Never a product pass.
            if dialog is not None and isValid(dialog):QDialog.done(dialog,QDialog.Rejected)
        def drive():
            dialog=o.page._active_tag_editor_dialog;receipt.update(phase='driving',driver_entered=True)
            dialog.finished.connect(lambda result:receipt['finished'].append(int(result)))
            try:scenario(dialog)
            except BaseException as error:errors.append(error)
            finally:
                receipt.update(phase='driver-returned',driver_returned=True)
                for reader in dialog.findChildren(Reading):reader.refuse=False;reader.close()
                if isValid(dialog) and dialog.isVisible():QDialog.done(dialog,QDialog.Rejected)
        timer.timeout.connect(expired);QTimer.singleShot(0,drive)
        timer.start(15000)
        try:o.page._show_tag_editor_dialog('Synthetic Tag Details')
        finally:
            timer.stop();receipt['phase']='modal-returned'
            out=os.environ.get('LRN_FOCUS_CAPTURE_DIR')
            if out:
                dest=Path(out).parent/'modal-receipts.jsonl'
                with dest.open('a',encoding='utf-8') as stream:stream.write(json.dumps(receipt)+'\n')
        if errors:raise errors[0]
        assert receipt['driver_entered'] and receipt['driver_returned'] and len(receipt['finished'])==1,receipt
    o.run=run
    return o


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('continuation',['close','explicit-automation'])
def test_conflicts_require_explicit_action_after_reading(harness,theme,continuation,guided_source_font):
    from qt_app.theme import apply_theme
    o=harness;p=o.page;p.tags.tags[o.record.id]=o.record;p.current_tag_id=o.record.id
    apply_theme(o.scope.app,theme);original_name=p.tag_name.text()
    def scenario(dialog):
        # Explicit harness action calls the original owner; destination shell
        # and original panel entry remain separate from component evidence.
        action=QPushButton('Review Canonical Conflicts in Automation',dialog)
        dialog.layout().insertWidget(1,action);action.clicked.connect(p._open_tag_conflict_rules)
        reader=Reading(dialog);action.click()
        assert not o.events and p._pending_tag_conflict_handoff is None
        reader.refuse=False;reader.close()
        assert not o.events and p._pending_tag_conflict_handoff is None
        capture(dialog,theme+'-conflicts-'+continuation,'00_explicit_action_after_reading')
        if continuation=='close':button(dialog,'Close').click()
        else:action.click()
        assert dialog._tag_delivered and p.tag_name.text()==original_name
    o.run(scenario)
    expected=['flush','refresh']
    if continuation=='explicit-automation':expected.append(('handoff',('conflicts.guided_checks',{'tag_id':o.record.id,'origin':'tag_details'})))
    assert o.events==expected and p._pending_tag_conflict_handoff is None


@pytest.mark.parametrize('change',['scope','source'])
def test_retained_matching_scope_or_source_drift_does_not_dispatch(harness,change):
    o=harness;p=o.page;p.tags.tags[o.record.id]=o.record;p.current_tag_id=o.record.id
    scope={'stable_ids':(o.record.id,),'label':'Synthetic matching review'}
    def scenario(dialog):
        original=p._tag_learning_context()
        pending={'scope':dict(scope),'context':original,'requested':False,'delivered':False}
        dialog._tag_matching_handoff=pending
        if change=='source':p.tag_name.setText('Changed pending source')
        requested=dict(scope)
        if change=='scope':requested['stable_ids']=('different-stable-id',)
        p._complete_alias_matching_handoff(requested)
        assert not pending['requested'] and not pending['delivered'] and dialog.isVisible()
        assert not o.events and 'changed' in p.tag_save_status.text()
        button(dialog,'Close').click()
    o.run(scenario)
    assert o.events==['flush','refresh']
