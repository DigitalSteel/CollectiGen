"""Original exclusion writer over new flat synthetic ledgers;promotion/admission forbidden."""
from pathlib import Path
from types import SimpleNamespace as NS
import json,os
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox,QPushButton
from shiboken6 import delete,isValid

from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_setup_export_review_ui import Reading,read
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def exclusions(qt_test_scope,monkeypatch,tmp_path):
    from core.paths import USER_DATA_DIR
    from core import knowledge_promotion as core
    from core import catalog_admission
    from qt_app import knowledge_promotion_dialog as module
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert tmp_path.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    forbidden=[];actors=[]
    def never(*a,**kw):forbidden.append(True);pytest.fail('Promotion/discovery/admission/enrollment forbidden')
    monkeypatch.setattr(core.KnowledgePromotionService,'apply',never)
    monkeypatch.setattr(core.KnowledgePromotionService,'candidates',never)
    monkeypatch.setattr(core.RulePairAdmission,'admit',never)
    monkeypatch.setattr(catalog_admission,'_observed',never)
    def make(selected=False):
        root=tmp_path/('new-anchor-'+str(len(actors)));service=core.KnowledgePromotionService(root)
        service.defaults=tmp_path/('flat-exclusions-'+str(len(actors)));service.defaults.mkdir()
        service.user=tmp_path/('unused-flat-local-'+str(len(actors)))
        monkeypatch.setattr(service,'validate',lambda chosen:[])
        candidates=[core.PromotionCandidate('tag_'+str(i),'tag',name,'Update','Tag',{'id':'fixture-'+str(i),'display':name},i!=1)
            for i,name in enumerate(('Synthetic Alpha','Synthetic Beta','Synthetic Gamma'))]
        calls=[];readers=[];original=service.record_exclusions;keep_open=[False]
        def record(chosen,**kwargs):
            calls.append(tuple(c.id for c in chosen));count=original(chosen,**kwargs)
            if keep_open[0]:readers.append(Reading(d,'collectigenLearningLibraryOwner'))
            return count
        monkeypatch.setattr(service,'record_exclusions',record)
        monkeypatch.setattr(module,'KnowledgePromotionService',lambda app_root:service)
        parent=QDialog();d=module.KnowledgePromotionDialog(root,parent,candidates=candidates,selected_fields_only=selected)
        qt_test_scope.show(d,size=(1180,760));finished=[];d.finished.connect(finished.append)
        o=NS(d=d,parent=parent,service=service,candidates=candidates,calls=calls,readers=readers,keep_open=keep_open,
            ledger=service.defaults/'promotion_exclusions.json',finished=finished,scope=qt_test_scope,core=core)
        actors.append(o);return o
    o=make();o.make=make;yield o
    assert not forbidden
    for a in reversed(actors):
        if isValid(a.d):
            for r in a.readers:r.refuse=False;r.close()
            delete(a.d)
        if isValid(a.parent):delete(a.parent)


def existing(o):
    payload={'schema_version':1,'future_metadata':{'retain':'synthetic extension'},'exclusions':[{
        'candidate_id':'tag_old','kind':'tag','payload_hash':'0'*64,'reason':'reviewed','reviewed_at':'2026-10-01T00:00:00+00:00','future_row':True}]}
    o.ledger.write_text(json.dumps(payload),encoding='utf-8');return payload


def confirm(o,answer=QMessageBox.Yes,*,group=None):
    errors=[]
    def click():
        box=QApplication.activeModalWidget()
        try:
            assert isinstance(box,QMessageBox) and box.windowTitle()=='Record reviewed exclusions'
            if group:capture(box,group,'02_confirmation')
            QTest.mouseClick(box.button(answer),Qt.LeftButton)
        except BaseException as exc:
            errors.append(exc)
            if isinstance(box,QDialog):box.reject()
    QTimer.singleShot(0,click);QTest.mouseClick(o.d.exclude_button,Qt.LeftButton)
    assert not errors,errors


def test_corrupt_existing_ledger_refuses_instead_of_overwriting(exclusions):
    o=exclusions;o.ledger.write_bytes(b'{synthetic interrupted ledger');before=o.ledger.read_bytes()
    with pytest.raises(ValueError):o.service.record_exclusions([o.candidates[1]])
    assert o.ledger.read_bytes()==before


@pytest.mark.parametrize('payload',[
    '[]','{}','{"schema_version":2,"exclusions":[]}',
    '{"schema_version":1,"schema_version":1,"exclusions":[]}',
    '{"schema_version":1,"exclusions":{}}',
    '{"schema_version":1,"exclusions":[42]}',
    '{"schema_version":1,"exclusions":[{"candidate_id":"x","kind":"tag","payload_hash":"bad"}]}',
    '{"schema_version":1,"exclusions":[],"extension":NaN}',
])
def test_unrecognized_ledger_is_preserved_before_writer(exclusions,monkeypatch,payload):
    o=exclusions;o.ledger.write_text(payload,encoding='utf-8');before=o.ledger.read_bytes();writes=[]
    monkeypatch.setattr(o.core,'_write_payload',lambda *a,**kw:writes.append(True))
    with pytest.raises(ValueError):o.service.record_exclusions([o.candidates[1]])
    assert not writes and o.ledger.read_bytes()==before


def test_duplicate_identity_and_unreadable_ledger_refuse_without_replacement(exclusions,monkeypatch):
    o=exclusions;data=existing(o);data['exclusions'].append(dict(data['exclusions'][0]));o.ledger.write_text(json.dumps(data));before=o.ledger.read_bytes()
    with pytest.raises(ValueError):o.service.record_exclusions([o.candidates[1]])
    assert o.ledger.read_bytes()==before
    original=Path.read_text
    def denied(path,*a,**kw):
        if path==o.ledger:raise PermissionError('Synthetic ledger unavailable')
        return original(path,*a,**kw)
    monkeypatch.setattr(Path,'read_text',denied)
    with pytest.raises((OSError,ValueError)):o.service.record_exclusions([o.candidates[1]])
    assert o.ledger.read_bytes()==before


def test_exact_repeated_identity_retains_unknown_fields_and_updates_reviewed_version(exclusions):
    o=exclusions;data=existing(o);row=data['exclusions'][0];row['candidate_id']=o.candidates[1].id
    o.ledger.write_text(json.dumps(data));assert o.service.record_exclusions([o.candidates[1]])==1
    saved=json.loads(o.ledger.read_bytes());assert len(saved['exclusions'])==1
    assert saved['exclusions'][0]['future_row'] is True
    assert saved['exclusions'][0]['payload_hash']==o.core._payload_hash(o.candidates[1].payload)
    assert saved['future_metadata']==data['future_metadata']


@pytest.mark.parametrize('invalid',['duplicate','empty-id','empty-kind','empty-reason'])
def test_invalid_new_reviews_cannot_create_a_self_incompatible_ledger(exclusions,invalid):
    o=exclusions;chosen=[o.candidates[1]];reason='reviewed'
    if invalid=='duplicate':chosen*=2
    elif invalid=='empty-id':chosen[0].id=''
    elif invalid=='empty-kind':chosen[0].kind=''
    else:reason=''
    with pytest.raises(ValueError):o.service.record_exclusions(chosen,reason=reason)
    assert not o.ledger.exists()


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_confirmation_writes_exact_unchecked_version_and_retains_prior_unknowns(exclusions,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=exclusions;apply_theme(o.scope.app,theme);prior=existing(o);o.keep_open[0]=True;group=theme+'-exclusion-saved'
    QTest.keyClicks(o.d.search,'Alpha');capture(o.d,group,'01_hidden_unchecked_scope')
    confirm(o,group=group);value=json.loads(o.ledger.read_bytes())
    assert o.calls==[('tag_1',)] and value['future_metadata']==prior['future_metadata']
    old=next(r for r in value['exclusions'] if r['candidate_id']=='tag_old');assert old==prior['exclusions'][0]
    row=next(r for r in value['exclusions'] if r['candidate_id']=='tag_1')
    assert row['payload_hash']==o.core._payload_hash(o.candidates[1].payload)
    assert set(row)=={'candidate_id','kind','payload_hash','reason','reviewed_at'}
    assert all(name not in o.ledger.read_text() for name in ['Synthetic Alpha','Synthetic Beta','Synthetic Gamma','fixture-'])
    assert not o.finished and 'Recorded 1 exact' in o.d.validation.text()
    o.readers[0].refuse=False;o.readers[0].close();capture(o.d,group,'03_saved_receipt')
    before=o.ledger.read_bytes();o.d.record_exclusions();assert len(o.calls)==1 and o.ledger.read_bytes()==before
    o.d.reject();assert o.finished==[QDialog.Rejected]


def test_missing_ledger_no_confirmation_and_selected_mode_have_distinct_authority(exclusions):
    o=exclusions;confirm(o,QMessageBox.No);assert not o.calls and not o.ledger.exists() and not o.finished
    confirm(o);assert o.calls==[('tag_1',)] and len(json.loads(o.ledger.read_bytes())['exclusions'])==1 and o.finished==[QDialog.Accepted]
    selected=o.make(selected=True);selected.d.record_exclusions();assert not selected.calls and not selected.ledger.exists()


@pytest.mark.parametrize('after_replace',[False,True])
def test_original_write_failure_retains_bytes_or_unknown_effect_and_cannot_retry(exclusions,monkeypatch,after_replace):
    o=exclusions;existing(o);before=o.ledger.read_bytes();original=o.core._write_payload
    def fail(path,value):
        if after_replace:original(path,value)
        raise OSError('Synthetic writer failure after replacement' if after_replace else 'Synthetic pre-replace failure')
    monkeypatch.setattr(o.core,'_write_payload',fail);confirm(o)
    assert o.d._promotion_uncertain and not o.finished and len(o.calls)==1
    assert (o.ledger.read_bytes()!=before)==after_replace
    assert 'could not be confirmed' in o.d.validation.text()
    retained=o.ledger.read_bytes();o.d.record_exclusions();assert len(o.calls)==1 and o.ledger.read_bytes()==retained
    o.d.reject();assert o.finished==[QDialog.Rejected]


@pytest.mark.parametrize('theme',['light','dark'])
def test_corrupt_ledger_refusal_has_visible_recovery_without_overwrite(exclusions,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=exclusions;apply_theme(o.scope.app,theme);o.ledger.write_bytes(b'{synthetic damaged ledger');before=o.ledger.read_bytes()
    confirm(o);assert o.ledger.read_bytes()==before and o.d._promotion_uncertain and not o.finished
    assert not o.d.exclude_button.isEnabled();capture(o.d,theme+'-exclusion-refusal','ledger_preserved')


def test_exact_guide_note_refusal_precedes_real_exclusion_and_needs_explicit_retry(exclusions,library,monkeypatch):
    o=exclusions;guide,lib=read(o.d,library);assert lib._context=='future-defaults-review'
    lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic ledger review note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    QTest.mouseClick(o.d.exclude_button,Qt.LeftButton);assert lib._note_dirty() and not o.calls and not o.ledger.exists()
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    lib.close();guide.close();o.scope.settle(2);assert not o.calls
    confirm(o);assert o.calls==[('tag_1',)] and json.loads(o.ledger.read_bytes())['exclusions'][0]['candidate_id']=='tag_1'
