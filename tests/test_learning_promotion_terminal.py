"""Terminal promotion evidence/admission on generated data, no restart process."""
import json
from pathlib import Path
from datetime import datetime,timedelta
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox
from core import knowledge_promotion as core
from test_learning_promotion_isolated_workflow import store,selected,backup_record,payload,write,capture,generated_source_font


def snapshot(root):return {p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob('*') if p.is_file()}


def pending(store,monkeypatch):
    root,service,*_=store;chosen=selected(service);save=core._write_payload
    def fault(path,value):
        if Path(path)==service.defaults/'promotion_manifest.json':raise OSError('Generated terminal publication unavailable')
        save(path,value)
    monkeypatch.setattr(core,'_write_payload',fault)
    with pytest.raises(core.PromotionRecoveryHold) as held:service.apply(chosen)
    backup,_=backup_record(root);return root,service,chosen,backup,save,held.value


def test_manifest_exception_after_write_is_verified_without_replay(store,monkeypatch):
    root,service,*_=store;save=core._write_payload;calls=[]
    def fault(path,value):
        save(path,value)
        if Path(path)==service.defaults/'promotion_manifest.json':calls.append(True);raise OSError('Generated error after actual publication')
    monkeypatch.setattr(core,'_write_payload',fault);report=service.apply(selected(service))
    assert calls==[True] and report.promoted=={'category':1,'series':1}
    state=service.inspect_promotion_recovery(report.backup);assert state['state']=='complete'


@pytest.mark.parametrize('after',[False,True])
def test_completion_receipt_exception_uses_durable_state(store,monkeypatch,after):
    root,service,*_=store;save=core._write_payload;calls=[]
    def fault(path,value):
        if Path(path).name=='recovery.json' and value.get('status')=='complete':
            calls.append(True)
            if after:save(path,value)
            raise OSError('Generated completion receipt fault')
        save(path,value)
    monkeypatch.setattr(core,'_write_payload',fault)
    if after:
        report=service.apply(selected(service));assert service.inspect_promotion_recovery(report.backup)['state']=='complete'
    else:
        chosen=selected(service)
        with pytest.raises(core.PromotionRecoveryHold) as exc:service.apply(chosen)
        assert exc.value.state=='publication_verified'
        backup,_=backup_record(root);assert service.inspect_promotion_recovery(backup)['state']=='publication_verified'
        before=snapshot(root)
        with pytest.raises(core.PromotionRecoveryHold):core.KnowledgePromotionService(root).apply(chosen)
        assert snapshot(root)==before
    assert calls==[True]


@pytest.mark.parametrize('case',['absent','diverged','corrupt_backup','corrupt_receipt','redirected_target','legacy'])
def test_read_only_inspection_and_fresh_admission_preserve_evidence(store,monkeypatch,case):
    root,service,chosen,backup,save,held=pending(store,monkeypatch);monkeypatch.setattr(core,'_write_payload',save)
    receipt=backup/'recovery.json'
    if case=='diverged':(service.defaults/'categories.json').write_bytes(b'{"later_generated_correction":true}')
    if case=='corrupt_backup':(backup/'data/defaults/categories.json').write_bytes(b'{"generated_corrupt_backup":true}')
    if case=='corrupt_receipt':receipt.write_bytes(b'{generated interrupted receipt')
    if case=='redirected_target':
        value=payload(receipt);value['files'][0]['target']='../outside-generated-root.json';write(receipt,value)
    if case=='legacy':write(receipt,dict(schema_version=1,status='complete',files=[]))
    before=snapshot(root)
    if case in {'corrupt_backup','corrupt_receipt','redirected_target'}:
        with pytest.raises(core.PromotionRecoveryHold):service.inspect_promotion_recovery(backup)
    else:
        result=service.inspect_promotion_recovery(backup)
        assert result['state']=={'absent':'publication_pending','diverged':'diverged','legacy':'legacy_unknown'}[case]
    assert snapshot(root)==before
    if case!='legacy':
        with pytest.raises(core.PromotionRecoveryHold):core.KnowledgePromotionService(root).apply(chosen)
        assert snapshot(root)==before


def test_completed_receipt_allows_later_legitimate_promotion(store,monkeypatch):
    root,service,*_=store;first=service.apply(selected(service))
    real_datetime=core.datetime
    class Later(datetime):
        @classmethod
        def now(cls,tz=None):return real_datetime.now(tz)+timedelta(seconds=2)
    monkeypatch.setattr(core,'datetime',Later)
    corrected=payload(service.defaults/'categories.json');corrected['future_extension']={'later_generated_correction':True};write(service.defaults/'categories.json',corrected)
    assert service.inspect_promotion_recovery(first.backup)['state']=='diverged'
    remaining=core.KnowledgePromotionService(root).candidates();assert len(remaining)==1
    second=core.KnowledgePromotionService(root).apply(remaining)
    assert first.backup!=second.backup and second.promoted=={'category':1}
    assert payload(service.defaults/'categories.json')['future_extension']=={'later_generated_correction':True}
    assert len(core.KnowledgePromotionService(root).candidates())==0
    # Old complete receipts don't claim today's data still equals old after bytes.
    assert service.inspect_promotion_recovery(first.backup)['state']=='diverged'
    assert service.inspect_promotion_recovery(second.backup)['state']=='complete'


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_terminal_warning_retains_review_without_replay(store,monkeypatch,qt_test_scope,generated_source_font,theme):
    from qt_app.knowledge_promotion_dialog import KnowledgePromotionDialog
    from qt_app.theme import apply_theme
    root,service,*_=store;apply_theme(qt_test_scope.app,theme);dialog=qt_test_scope.show(KnowledgePromotionDialog(root),size=(1180,760))
    save=core._write_payload
    def fault(path,value):
        if Path(path)==service.defaults/'promotion_manifest.json':raise OSError('Generated terminal publication unavailable')
        save(path,value)
    monkeypatch.setattr(core,'_write_payload',fault);errors=[];confirmed=[];watch=QTimer(dialog);watch.setInterval(20);deadline=QTimer(dialog);deadline.setSingleShot(True)
    def attend():
        box=QApplication.activeModalWidget()
        if not isinstance(box,QMessageBox):return
        try:
            if box.windowTitle()=='Apply checked future defaults':confirmed.append(True);QTest.mouseClick(box.button(QMessageBox.Yes),Qt.LeftButton)
            elif box.windowTitle()=='Promotion failed':
                assert 'publication_pending' in box.text();capture(box,theme,'00_terminal_error');QTest.mouseClick(box.button(QMessageBox.Ok),Qt.LeftButton)
            else:raise AssertionError(box.windowTitle())
        except BaseException as exc:errors.append(repr(exc));box.reject()
    def timeout():
        errors.append('Terminal warning deadline');box=QApplication.activeModalWidget()
        if isinstance(box,QDialog):box.reject()
    watch.timeout.connect(attend);deadline.timeout.connect(timeout);watch.start();deadline.start(8000)
    try:QTest.mouseClick(dialog.apply_button,Qt.LeftButton)
    finally:watch.stop();deadline.stop()
    assert not errors and confirmed==[True],errors
    assert dialog.isVisible() and dialog._promotion_uncertain and not dialog.apply_button.isEnabled()
    assert 'could not be confirmed' in dialog.validation.text();capture(dialog,theme,'01_terminal_review_held')
    before=snapshot(root);QTest.mouseClick(dialog.apply_button,Qt.LeftButton);assert snapshot(root)==before
    assert dialog.close()
