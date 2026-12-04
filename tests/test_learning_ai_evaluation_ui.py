"""Fabricated AI result review only; no evaluator/resources/models or user clipboard."""
from copy import deepcopy
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import json
import pytest
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QPushButton,QMessageBox
from shiboken6 import isValid
from qt_app.ai_evaluation_dialog import AIBaselineEvaluationDialog
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_library_profile_ui import choose


@pytest.fixture(autouse=True)
def no_execution_or_live_policy(qt_test_scope,monkeypatch):
    import core,core.ai_evaluation as engine
    import qt_app.ai_evaluation_dialog as ui
    import qt_app.gallery as gallery
    def forbidden(*a,**k):pytest.fail('Evaluator/resource execution forbidden in G20A')
    for target in [engine,core]:
        for name in ['AIBaselineEvaluator','PeakResourceSampler','local_ai_resource_snapshot']:
            monkeypatch.setattr(target,name,forbidden)
    monkeypatch.setattr(engine,'_gpu_process_bytes',forbidden)
    monkeypatch.setattr(engine,'_process_rss_bytes',forbidden)
    monkeypatch.setattr(ui,'content_safety_policy',lambda:None)
    monkeypatch.setattr(gallery,'_library_identity_resolver',None)
    monkeypatch.setattr(gallery,'_content_safety_policy',None)


def make(scope,tmp_path):
    path=tmp_path/'synthetic-swatch.png';Image.new('RGB',(64,64),'navy').save(path)
    session={'schema_version':1,'measured_at':'2026-10-29T00:00:00+00:00','sample_count':1,'model_count':2,'offline_only':True,'writes_performed':False,'models':[]}
    for number,kind in enumerate(['plain_language','sdxl_tags']):
        output={'plain_language':'Synthetic raw caption marker.'} if number==0 else {'tags':[{'tag':'synthetic_tag_marker','confidence':0.98,'category':'general'}]}
        session['models'].append({'model_id':f'synthetic:model-{number}','display_name':f'Synthetic Model {number+1}','kind':kind,'model_revision':'a'*40,'configuration_fingerprint':'b'*64,'device':{'kind':'fixture','name':'Fabricated Device'},'resources':{'peak':{'process_rss_bytes':1024**2,'gpu_process_bytes':2*1024**2}},'samples':[{'sample_number':1,'seconds':1.25+number,'output':output}]})
    settings=SimpleNamespace(gallery_blur_unknown=False)
    dialog=scope.show(AIBaselineEvaluationDialog([path],session,settings),size=(1480,880))
    assert dialog.width()<=1920 and dialog.height()<=1080
    return dialog,path,settings


def state(dialog):
    return (dialog.current_index,dialog.paths,deepcopy(dialog.session),deepcopy(dialog.reviews),deepcopy(dialog.sample_ratings),dialog.output.toPlainText(),dialog.content_rating.currentData(),dialog.quality.currentData(),dialog.safety.currentData(),tuple(k for k,v in dialog.hallucination_checks.items() if v.isChecked()),dialog.decision.currentData(),dialog.review_status.text())


def set_check(control):
    if not control.isChecked():control.setFocus();QTest.keyClick(control,Qt.Key_Space)


def rate(dialog,quality=3):
    choose(dialog.quality,quality);choose(dialog.safety,1);set_check(dialog.hallucination_checks['none'])


def close_button(dialog):return dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)


def read(dialog,library):
    guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    return guide,library[1][0]


def cleared(dialog):
    assert dialog.paths==() and dialog.session=={} and dialog.models==() and dialog.items==()
    assert dialog.reviews=={} and dialog.sample_ratings=={} and dialog.output.toPlainText()==''


def test_ai_review_article_exact_source_qualified_body():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    j=json.loads((Path(__file__).resolve().parents[1]/'resources/learning/bundled_topics.json').read_text(encoding='utf-8'))
    a=next(a for a in j['topics'] if a['topic_id']=='learning:ai-baseline-review')
    assert a['body']==SECTION_HELP['ai-baseline-review'] and a['review_state']=='reviewed-source'
    assert LEARNING_CONTEXT_TOPICS['ai-baseline-review']==a['topic_id'] and a['license']=='CC-BY-SA-4.0'
    for phrase in ['same observation','not make the summary anonymous','Next Unrated','Unsure / not classified','explicitly retry Close']:
        assert phrase in a['body']


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('entry',['button','f1'])
def test_visible_ai_review_read_return_complete_and_copy_aggregate(qt_test_scope,library,tmp_path,monkeypatch,theme,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);dialog,path,settings=make(qt_test_scope,tmp_path);original=path.read_bytes();sentinel=tmp_path/'synthetic.tags.json';sentinel.write_bytes(b'{"confirmed":"retained","raw":"exact"}');settings_before=vars(settings).copy();copied=[]
    monkeypatch.setattr(qt_test_scope.app.clipboard(),'setText',copied.append)
    group=theme+'-ai-review';assert not dialog.copy_button.isEnabled()
    if entry=='f1':capture(dialog,group,'01_incomplete_review')
    choose(dialog.content_rating,1);rate(dialog)
    set_check(dialog.hallucination_checks['identity']);assert not dialog.hallucination_checks['none'].isChecked()
    set_check(dialog.hallucination_checks['none']);assert not dialog.hallucination_checks['identity'].isChecked()
    assert '1 of 2' in dialog.review_status.text() and not dialog.copy_button.isEnabled()
    QTest.mouseClick(dialog.next_unrated_button,Qt.LeftButton);assert dialog.current_index==1 and dialog.quality.currentData()==0
    QTest.mouseClick(dialog.previous_button,Qt.LeftButton);assert dialog.current_index==0 and dialog.quality.currentData()==3 and dialog.content_rating.currentData()=='general'
    choose(dialog.decision,1);before=state(dialog)
    if entry=='f1':
        dialog.activateWindow();dialog.output.setFocus();wait_for(dialog.output.hasFocus);QTest.keyClick(dialog.output,Qt.Key_F1)
    else:QTest.mouseClick(dialog.help_button,Qt.LeftButton)
    wait_for(lambda:dialog.help_button._help_dialog is not None)
    if entry=='f1':capture(dialog.help_button._help_dialog,group,'02_exact_review_guide')
    guide,reading=read(dialog,library);reader=reading._reader
    assert reading._context=='ai-baseline-review' and reading._current.topic.topic_id=='learning:ai-baseline-review'
    if entry=='f1':capture(reader,group,'03_qualified_review_article')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Summary');QTest.keyClick(reader.find_text,Qt.Key_Return);assert 'Match ' in reader.find_status.text()
    if entry=='f1':capture(reader,group,'04_find_summary_authority')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible());reading.close();guide.close()
    assert state(dialog)==before and not copied
    if entry=='f1':capture(dialog,group,'05_review_retained')
    QTest.mouseClick(dialog.next_unrated_button,Qt.LeftButton);assert dialog.current_index==1;rate(dialog,4)
    assert dialog.copy_button.isEnabled() and '2 of 2' in dialog.review_status.text()
    QTest.mouseClick(dialog.copy_button,Qt.LeftButton);assert len(copied)==1;payload=json.loads(copied[0])
    assert payload['decision']=='narrow_follow_up' and payload['sample_content_rating_distribution']=={'general':1}
    assert [m['quality_mean'] for m in payload['models']]==[3,4]
    assert payload['models'][0]['cold_first_seconds']==payload['models'][0]['warm_median_seconds']==1.25
    assert payload['models'][0]['peak_gpu_process_mib']==2 and payload['models'][0]['model_revision']=='a'*40
    for raw in [str(path),path.name,'Synthetic raw caption marker.','synthetic_tag_marker']:assert raw not in copied[0]
    assert 'summary copied' in dialog._window_status_footer.notice.text().casefold()
    if entry=='f1':capture(dialog,group,'06_aggregate_copy_dispatched')
    assert path.read_bytes()==original and sentinel.read_bytes()==b'{"confirmed":"retained","raw":"exact"}' and vars(settings)==settings_before
    QTest.mouseClick(close_button(dialog),Qt.LeftButton);assert not dialog.isVisible();cleared(dialog)


@pytest.mark.parametrize('route',['button','close','reject','escape','accept','done'])
def test_ai_review_note_refusal_precedes_sensitive_cleanup(qt_test_scope,library,tmp_path,monkeypatch,route):
    dialog,path,_=make(qt_test_scope,tmp_path);rate(dialog);before=state(dialog);calls=[];discard=dialog.discard_sensitive_state
    def tracked_discard():calls.append('clear');discard()
    monkeypatch.setattr(dialog,'discard_sensitive_state',tracked_discard)
    QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide,reading=read(dialog,library);reading._reader.close()
    QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Synthetic review note only')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    def finish():
        if route=='button':QTest.mouseClick(close_button(dialog),Qt.LeftButton)
        elif route=='escape':dialog.activateWindow();dialog.output.setFocus();QTest.keyClick(dialog.output,Qt.Key_Escape)
        elif route=='done':dialog.done(7)
        else:getattr(dialog,route)()
    finish();assert dialog.isVisible() and state(dialog)==before and not calls
    save=library[0].save_note;monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic review-note refusal')))
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);finish()
    assert dialog.isVisible() and state(dialog)==before and not calls and reading.note.toPlainText()=='Synthetic review note only'
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
    finish();assert not dialog.isVisible() and calls;cleared(dialog)
    assert library[0].note('learning:ai-baseline-review')=='Synthetic review note only'


@pytest.mark.parametrize('theme',['dark','light'])
def test_ai_review_privacy_hide_refocus_and_explicit_purge(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);dialog,path,settings=make(qt_test_scope,tmp_path);settings.gallery_blur_unknown=True;dialog.preview.refresh_protection()
    QTest.mouseClick(dialog.preview.reveal_button,Qt.LeftButton);assert dialog.preview._temporarily_revealed
    rate(dialog);before=state(dialog)
    child=qt_test_scope.show(QDialog(dialog),size=(240,120));child.activateWindow();wait_for(child.isActiveWindow)
    dialog.prepare_for_privacy_capture();assert dialog._privacy_hidden and 'hidden for privacy capture' in dialog.output.toPlainText()
    assert not dialog.preview._temporarily_revealed and 'blur' in dialog.preview.protection_status.text().casefold()
    capture(dialog,theme+'-privacy','01_output_hidden')
    child.close();dialog.activateWindow();wait_for(lambda:dialog.isActiveWindow() and not dialog._privacy_hidden)
    assert state(dialog)==before and not dialog.preview._temporarily_revealed
    capture(dialog,theme+'-privacy','02_refocus_restored')
    # Existing explicit privacy purge stays unconditional,even with a dirty reading note.
    QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide,reading=read(dialog,library);reading._reader.close()
    QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Synthetic retained note')
    dialog.discard_sensitive_state();cleared(dialog)
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
    reading.close();guide.close();dialog.reject();cleared(dialog)


@pytest.mark.parametrize('theme',['dark','light'])
def test_ai_review_close_waits_for_physical_legacy_search_return(qt_test_scope,library,tmp_path,monkeypatch,theme):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);group=theme+'-ai-review-search';entered,release=Event(),Event()
    topics=help_guide_topics([('synthetic:ai-review','Synthetic AI review','## Summary\n\nCopy aggregate evidence.','synthetic:G20A')])
    def held(*a,**k):
        entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic drain')
    monkeypatch.setattr(ui,'bundled_help_topics',lambda:topics);monkeypatch.setattr(ui,'search_help_guides',held)
    dialog,_,_=make(qt_test_scope,tmp_path);rate(dialog);before=state(dialog)
    QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'summary');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);capture(search,group,'01_pending')
        dialog.close();assert dialog.isVisible() and search._task is not None and state(dialog)==before;capture(search,group,'02_close_waits_for_search')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert dialog.isVisible() and state(dialog)==before
        QTest.mouseClick(close_button(dialog),Qt.LeftButton);assert not dialog.isVisible();cleared(dialog)
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
        dialog.reject()


@pytest.mark.parametrize('theme',['dark','light'])
def test_ai_review_incomplete_close_discards_without_copy(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);dialog,_,_=make(qt_test_scope,tmp_path);copied=[];monkeypatch.setattr(qt_test_scope.app.clipboard(),'setText',copied.append)
    assert not dialog.copy_button.isEnabled();QTest.mouseClick(close_button(dialog),Qt.LeftButton)
    assert not copied and not dialog.isVisible();cleared(dialog)
