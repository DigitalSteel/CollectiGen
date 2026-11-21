"""G88C actual service I/O on new generated stores; no application Root/profile."""
from __future__ import annotations
import hashlib,json,os
from pathlib import Path
import pytest
from PySide6.QtCore import QPoint,Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox
from core import knowledge_promotion as core
from core.automation_rule_conversion import RulePairAdmission,RuleConversionAdmissionError


def write(path,payload):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def payload(path):return json.loads(path.read_bytes())
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def generated_root(tmp_path):
    root=tmp_path/'generated-promotion';root.mkdir()
    assert root.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    defaults=root/'data/defaults';user=root/'data/user'
    categories=[dict(id='alpha',name='Generated Alpha',parent_id=None),dict(id='leave',name='Generated Leave',parent_id=None)]
    write(defaults/'categories.json',dict(schema_version=1,categories=categories,future_extension={'preserve':'generated'}))
    write(user/'categories.json',dict(schema_version=1,categories=[dict(categories[0],name='Generated Alpha Reviewed'),dict(categories[1],name='Generated Leave Reviewed')]))
    write(defaults/'series.json',dict(schema_version=1,series=[dict(id='series',name='Generated Series')]))
    write(user/'series.json',dict(schema_version=1,series=[dict(id='series',name='Generated Series Reviewed')]))
    for layer in [defaults,user]:
        for file,key in [('tags.json','tags'),('relationships.json','relationships'),('patterns.json','patterns'),('characters.json','characters'),('outfits.json','outfits')]:
            write(layer/file,dict(schema_version=1,**{key:[]}))
    for name in ['foundation_tags.json','community_tags.json','promoted_tags.json']:write(defaults/name,dict(schema_version=1,tags=[]))
    write(defaults/'concepts.json',dict(schema_version=1,concepts=[]))
    write(defaults/'modifiers.json',dict(schema_version=1,groups={}))
    write(defaults/'unrelated.json',dict(generated_sentinel='unchanged'))
    return root


@pytest.fixture
def store(tmp_path,monkeypatch):
    root=generated_root(tmp_path);service=core.KnowledgePromotionService(root)
    # Observe and restrict real service reads/writes; delegate original effects.
    reads=[];writes=[];read=core._read_payload;save=core._write_payload
    def observed_read(path):
        assert Path(path).resolve().is_relative_to(root.resolve());reads.append(str(Path(path).relative_to(root)));return read(path)
    def observed_write(path,value):
        assert Path(path).resolve().is_relative_to(root.resolve());writes.append(str(Path(path).relative_to(root)));return save(path,value)
    monkeypatch.setattr(core,'_read_payload',observed_read);monkeypatch.setattr(core,'_write_payload',observed_write)
    before={p.relative_to(root).as_posix():p.read_bytes() for p in (root/'data').rglob('*.json')}
    yield root,service,before,reads,writes
    evidence=Path(os.environ['G88_EVIDENCE_DIR'])/('store-'+tmp_path.name+'.json')
    evidence.write_text(json.dumps(dict(root=str(root),reads=reads,writes=writes,files={p.relative_to(root).as_posix():digest(p) for p in root.rglob('*') if p.is_file()}),indent=2)+'\n',encoding='utf-8')


def selected(service):
    rows=service.candidates();assert len(rows)==3
    chosen=[c for c in rows if c.payload.get('id')!='leave']
    assert {c.kind for c in chosen}=={'category','series'};assert service.validate(chosen)==[]
    return chosen


def originals_unchanged(root,before):
    assert {p:(root/p).read_bytes() for p in before}==before


PROMOTION_PARTICIPANTS={'data/defaults/'+name for name in ['categories.json','series.json','characters.json','outfits.json','relationships.json']}


def backup_record(root):
    dirs=list((root/'backups').iterdir());assert len(dirs)==1
    backup=dirs[0];record=payload(backup/'recovery.json')
    assert {(Path(x['target']).relative_to(root).as_posix() if Path(x['target']).is_absolute() else x['target']) for x in record['files']}==PROMOTION_PARTICIPANTS
    return backup,record


def capture(widget,theme,name):
    target=Path(os.environ['G88_EVIDENCE_DIR'])/'captures'/theme/(name+'.png');target.parent.mkdir(parents=True,exist_ok=True)
    assert widget.width()<=1920 and widget.height()<=1080
    assert widget.grab().save(str(target))


@pytest.fixture
def generated_source_font(qt_test_scope):
    # Same explicit installed-font setup as guided_source_font; no app/theme edit.
    from PySide6.QtGui import QFont,QFontDatabase
    font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf');assert font>=0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10))
    try:yield
    finally:assert QFontDatabase.removeApplicationFont(font)


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_real_promotion_backup_and_saved_reopen(store,qt_test_scope,theme,generated_source_font):
    from qt_app.knowledge_promotion_dialog import KnowledgePromotionDialog
    from qt_app.theme import apply_theme
    root,service,before,reads,writes=store;scope=qt_test_scope;apply_theme(scope.app,theme)
    dialog=scope.show(KnowledgePromotionDialog(root),size=(1180,760))
    assert len(dialog.candidates)==3 and dialog.apply_button.isEnabled()
    capture(dialog,theme,'00_discovered')
    # Visible advanced choice: omit one generated local change, not the other two.
    item=next(row for row in dialog._items() if dialog.by_id[str(row.data(0,Qt.UserRole))].payload.get('id')=='leave')
    rect=dialog.tree.visualItemRect(item)
    QTest.mouseClick(dialog.tree.viewport(),Qt.LeftButton,pos=QPoint(rect.left()+9,rect.center().y()))
    assert item.checkState(0)==Qt.Unchecked and len(dialog.checked())==2
    capture(dialog,theme,'01_reviewed_subset')
    events=[];errors=[];watch=QTimer(dialog);watch.setInterval(20);deadline=QTimer(dialog);deadline.setSingleShot(True)
    def attend():
        box=QApplication.activeModalWidget()
        if not isinstance(box,QMessageBox):return
        try:
            title=box.windowTitle()
            if title=='Apply checked future defaults':
                assert not events;assert 'timestamped backup' in box.text();capture(box,theme,'02_confirmation');events.append('confirmed')
                QTest.mouseClick(box.button(QMessageBox.Yes),Qt.LeftButton)
            elif title=='Future defaults applied':
                assert events==['confirmed'];capture(box,theme,'03_saved_notice');events.append('saved-notice');QTest.mouseClick(box.button(QMessageBox.Ok),Qt.LeftButton)
            else:raise AssertionError('Unexpected promotion notice: '+title+' '+box.text())
        except BaseException as exc:
            errors.append(repr(exc));box.reject()
    def timeout():
        errors.append('Generated promotion modal deadline')
        box=QApplication.activeModalWidget()
        if isinstance(box,QDialog):box.reject()
    watch.timeout.connect(attend);deadline.timeout.connect(timeout);watch.start();deadline.start(8000)
    try:QTest.mouseClick(dialog.apply_button,Qt.LeftButton)
    finally:watch.stop();deadline.stop()
    assert not errors,errors
    assert events and events[0]=='confirmed';assert dialog.result()==QDialog.Accepted
    assert dialog._promotion_outcome[0]=='promotion';report=dialog._promotion_outcome[1];assert report.promoted=={'category':1,'series':1}
    assert 'Applied 2' in dialog.validation.text() and not dialog.apply_button.isEnabled()
    backup,recovery=backup_record(root);assert recovery['status']=='complete' and Path(report.backup)==backup
    for p in PROMOTION_PARTICIPANTS:assert (backup/p).read_bytes()==before[p]
    for p,raw in before.items():
        if p not in PROMOTION_PARTICIPANTS:assert (root/p).read_bytes()==raw,p
    categories=payload(root/'data/defaults/categories.json');assert categories['future_extension']=={'preserve':'generated'}
    assert next(x for x in categories['categories'] if x['id']=='alpha')['name']=='Generated Alpha Reviewed'
    assert next(x for x in categories['categories'] if x['id']=='leave')['name']=='Generated Leave'
    manifest=payload(root/'data/defaults/promotion_manifest.json');assert manifest['counts']==report.promoted
    assert manifest['source_fingerprints']=={p:digest(root/p) for p in PROMOTION_PARTICIPANTS}
    # A fresh original service and dialog rediscover only the deliberately omitted change.
    reopened=scope.show(KnowledgePromotionDialog(root),size=(1180,760))
    assert len(reopened.candidates)==1 and reopened.candidates[0].payload['id']=='leave'
    capture(reopened,theme,'04_saved_reopen')
    close=next(b for b in reopened.findChildren(__import__('PySide6.QtWidgets',fromlist=['QPushButton']).QPushButton) if b.text()=='Close')
    QTest.mouseClick(close,Qt.LeftButton);assert not reopened.isVisible()
    assert core.KnowledgePromotionService(root).candidates()[0].payload['id']=='leave'


@pytest.mark.parametrize('mode',['pending','invalid'])
def test_real_admission_or_validation_refuses_without_backup(store,mode):
    root,service,before,reads,writes=store;chosen=selected(service)
    if mode=='pending':
        pending=RulePairAdmission(service.user).pending_root;pending.mkdir();(pending/'generated-opaque').write_bytes(b'generated pending hold')
        with pytest.raises(RuleConversionAdmissionError,match='pending'):service.apply(chosen)
    else:
        chosen[0].payload['parent_id']='generated-missing-parent'
        with pytest.raises(ValueError,match='unresolved references'):service.apply(chosen)
    originals_unchanged(root,before);assert not (root/'backups').exists();assert not (service.defaults/'promotion_manifest.json').exists();assert not writes


@pytest.mark.parametrize('mode',['write','readback'])
def test_real_participant_failure_restores_exact_preimages(store,monkeypatch,mode):
    root,service,before,reads,writes=store;chosen=selected(service);save=core._write_payload;fired=[]
    def fault(path,value):
        if Path(path)==service.defaults/'series.json' and not fired:
            fired.append(True)
            if mode=='write':raise OSError('Generated participant write failure')
            save(path,value);Path(path).write_bytes(b'{"generated":"readback-mismatch"}\n');return
        save(path,value)
    monkeypatch.setattr(core,'_write_payload',fault)
    with pytest.raises((OSError,RuntimeError),match='Generated participant|read-back verification'):service.apply(chosen)
    assert fired==[True];originals_unchanged(root,before);backup,recovery=backup_record(root);assert recovery['status']=='restored'
    for p in PROMOTION_PARTICIPANTS:assert (backup/p).read_bytes()==before[p]
    assert not (service.defaults/'promotion_manifest.json').exists()
    # New real admission succeeds after rollback; no automatic replay of the failed write.
    with RulePairAdmission(service.user).admit():assert core.KnowledgePromotionService(root).validate(selected(service))==[]


def test_terminal_manifest_failure_retains_written_authority_and_backup_without_success(store,monkeypatch):
    root,service,before,reads,writes=store;chosen=selected(service);save=core._write_payload;fired=[]
    def fault(path,value):
        if Path(path)==service.defaults/'promotion_manifest.json':fired.append(True);raise OSError('Generated terminal manifest failure')
        save(path,value)
    monkeypatch.setattr(core,'_write_payload',fault)
    with pytest.raises(core.PromotionRecoveryHold,match='publication_pending'):service.apply(chosen)
    assert fired==[True];backup,recovery=backup_record(root)
    # Participant verification is durable, but publication remains incomplete.
    assert recovery['status']=='participants_verified';assert not (service.defaults/'promotion_manifest.json').exists()
    assert (service.defaults/'categories.json').read_bytes()!=before['data/defaults/categories.json']
    assert (service.defaults/'series.json').read_bytes()!=before['data/defaults/series.json']
    for p in PROMOTION_PARTICIPANTS:assert (backup/p).read_bytes()==before[p]
    assert len(core.KnowledgePromotionService(root).candidates())==1
    snapshots={p:p.read_bytes() for p in root.rglob('*') if p.is_file()}
    with pytest.raises(core.PromotionRecoveryHold):core.KnowledgePromotionService(root).apply(chosen)
    assert {p:p.read_bytes() for p in snapshots}==snapshots
