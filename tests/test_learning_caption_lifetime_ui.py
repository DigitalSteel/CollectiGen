"""Synthetic caption-review lifetime; no captioner,Setup or private data."""
from copy import deepcopy
from threading import Event
from types import SimpleNamespace
import pytest
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget,QDialog,QDialogButtonBox,QMessageBox
from shiboken6 import isValid
from qt_app.joy_quality_dialog import JoyCaptionQualityDialog
from test_learning_focused_help_ui import library,wait_for,capture

@pytest.fixture(autouse=True)
def explicit_policy(qt_test_scope,monkeypatch):
    import qt_app.joy_quality_dialog as ui
    import qt_app.gallery as gallery
    monkeypatch.setattr(ui,'content_safety_policy',lambda:None)
    monkeypatch.setattr(gallery,'_library_identity_resolver',None)
    monkeypatch.setattr(gallery,'_content_safety_policy',None)
    import core,core.ai_evaluation as engine
    def forbidden(*a,**k):pytest.fail('Model/resource execution forbidden in G21A')
    for target in (core,engine):
        for name in ('AIBaselineEvaluator','PeakResourceSampler','local_ai_resource_snapshot'):
            monkeypatch.setattr(target,name,forbidden)
    for name in ('_gpu_process_bytes','_process_rss_bytes'):monkeypatch.setattr(engine,name,forbidden)

def make(scope,tmp_path,kind='memory_mode'):
    parent=scope.show(QWidget(),size=(250,140));paths=[]
    for i in range(2):
        p=tmp_path/f'synthetic-{i}.png';Image.new('RGB',(48,48),'navy').save(p);paths.append(p)
    variants=['bf16','nf4'] if kind=='memory_mode' else ['tokens_256','tokens_100']
    comparison={'comparison_kind':kind,'variants':variants,'variant_labels':{variants[0]:('Full BF16' if kind=='memory_mode' else 'Up to 256 tokens'),variants[1]:('4-bit NF4' if kind=='memory_mode' else 'Up to 100 tokens')},'configuration':{'generation':{'num_beams':4,'max_new_tokens':256},'compared_token_limits':[256,100]},'samples':[{'captions':{v:('A navy square fills the image.' if j==0 else 'The image shows a solid blue square.') for j,v in enumerate(variants)}} for i in range(2)]}
    dialog=scope.show(JoyCaptionQualityDialog(paths,comparison,SimpleNamespace(gallery_blur_unknown=False),parent,mode_orders=[variants,list(reversed(variants))]),size=(1260,760))
    return dialog,parent,comparison,paths

def cleared(d):
    assert d.paths==() and d.samples==() and d.mode_orders==() and d.revealed==set()
    assert all(t.toPlainText()=='' for t in d.caption_texts)
    assert d.preview.path is None and not d._privacy_hidden

def test_retained_parent_close_clears_supplied_captions(qt_test_scope,tmp_path):
    d,parent,comparison,paths=make(qt_test_scope,tmp_path);before=deepcopy(comparison);images=[p.read_bytes() for p in paths]
    QTest.mouseClick(d.reveal_button,Qt.LeftButton)
    QTest.mouseClick(d.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
    assert isValid(d) and d.parentWidget() is parent and not d.isVisible()
    cleared(d)
    assert comparison==before and [p.read_bytes() for p in paths]==images


def snapshot(d):
    return (d.current_index,d.paths,deepcopy(d.samples),d.mode_orders,set(d.revealed),tuple(t.toPlainText() for t in d.caption_texts),tuple(g.title() for g in d.caption_groups),d.configuration.text(),d.sample_status.text())

def finish(d,route):
    if route=='button':QTest.mouseClick(d.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
    elif route=='escape':d.activateWindow();d.caption_texts[0].setFocus();QTest.keyClick(d.caption_texts[0],Qt.Key_Escape)
    elif route=='done':d.done(7)
    else:getattr(d,route)()

@pytest.mark.parametrize('kind',['memory_mode','token_limit'])
@pytest.mark.parametrize('route',['button','close','reject','accept','done','escape'])
def test_all_result_routes_clear_retained_parent(qt_test_scope,tmp_path,kind,route):
    d,parent,comparison,paths=make(qt_test_scope,tmp_path,kind);before=deepcopy(comparison)
    QTest.mouseClick(d.reveal_button,Qt.LeftButton);finish(d,route)
    assert isValid(d) and d.parentWidget() is parent and not d.isVisible();cleared(d)
    d._refresh();d._move(1);d._reveal_current();d.prepare_for_privacy_capture();d.discard_sensitive_state();cleared(d)
    assert comparison==before

@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('kind',['memory_mode','token_limit'])
def test_blinded_navigation_reveal_and_close(qt_test_scope,library,tmp_path,theme,kind):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,_,comparison,paths=make(qt_test_scope,tmp_path,kind);before=deepcopy(comparison);images=[p.read_bytes() for p in paths];group=theme+'-'+kind
    capture(d,group,'01_blinded')
    QTest.mouseClick(d.reveal_button,Qt.LeftButton);revealed=snapshot(d);assert not d.reveal_button.isEnabled()
    capture(d,group,'02_revealed')
    QTest.mouseClick(d.next_button,Qt.LeftButton);assert d.current_index==1 and d.reveal_button.isEnabled() and d.caption_groups[0].title()=='Caption A'
    QTest.mouseClick(d.previous_button,Qt.LeftButton);assert snapshot(d)==revealed
    finish(d,'button');cleared(d);assert comparison==before and [p.read_bytes() for p in paths]==images

@pytest.mark.parametrize('theme',['dark','light'])
def test_note_refusal_before_clear_and_failed_save(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from qt_app.learning_help_search import show_learning_library
    apply_theme(qt_test_scope.app,theme,False);d,_,_,_=make(qt_test_scope,tmp_path);QTest.mouseClick(d.reveal_button,Qt.LeftButton);before=snapshot(d)
    reading=show_learning_library(d,topic_id='learning:performance');wait_for(lambda:reading._task is None and reading._reader is not None);reading._reader.close()
    QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Synthetic caption-lifetime note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    for route in ('close','reject','done','accept'):
        finish(d,route);assert d.isVisible() and snapshot(d)==before
    save=library[0].save_note;monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic save refusal')))
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);finish(d,'close');assert d.isVisible() and snapshot(d)==before
    capture(reading,theme+'-note','01_failed_save_refuses_owner_close')
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
    finish(d,'close');assert not d.isVisible();cleared(d);assert library[0].note('learning:performance')=='Synthetic caption-lifetime note'

@pytest.mark.parametrize('theme',['dark','light'])
def test_privacy_reset_and_unconditional_explicit_discard(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    from qt_app.learning_help_search import show_learning_library
    apply_theme(qt_test_scope.app,theme,False);d,_,_,_=make(qt_test_scope,tmp_path);d.settings.gallery_blur_unknown=True;d.preview.refresh_protection();QTest.mouseClick(d.preview.reveal_button,Qt.LeftButton);assert d.preview._temporarily_revealed
    QTest.mouseClick(d.reveal_button,Qt.LeftButton);before=snapshot(d)
    child=qt_test_scope.show(QDialog(d),size=(240,120));child.activateWindow();wait_for(child.isActiveWindow)
    d.prepare_for_privacy_capture();assert d._privacy_hidden and not d.preview._temporarily_revealed and all('hidden for privacy' in t.toPlainText() for t in d.caption_texts)
    capture(d,theme+'-privacy','01_masked')
    child.close();d.activateWindow();wait_for(lambda:d.isActiveWindow() and not d._privacy_hidden);assert snapshot(d)==before and not d.preview._temporarily_revealed
    capture(d,theme+'-privacy','02_refocus_restored')
    reading=show_learning_library(d,topic_id='learning:performance');wait_for(lambda:reading._task is None and reading._reader is not None);reading._reader.close();QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Synthetic purge note')
    d.discard_sensitive_state();cleared(d);d.prepare_for_privacy_capture();d._refresh();cleared(d)
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);finish(d,'close');cleared(d)

@pytest.mark.parametrize('theme',['dark','light'])
def test_physical_search_return_precedes_clear(qt_test_scope,library,tmp_path,monkeypatch,theme):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);entered,release=Event(),Event()
    topics=help_guide_topics([('synthetic:caption','Synthetic captions','## Captions\n\nReview before closing.','synthetic:G21A')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic drain')
    monkeypatch.setattr(ui,'search_help_guides',held);d,_,_,_=make(qt_test_scope,tmp_path);before=snapshot(d);search=ui.LearningHelpSearchDialog(d,topics=topics);search.show()
    try:
        QTest.keyClicks(search.query,'caption');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        finish(d,'close');assert d.isVisible() and search._task is not None and snapshot(d)==before;capture(search,theme+'-search','01_owner_close_waits')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert d.isVisible() and snapshot(d)==before
        finish(d,'close');assert not d.isVisible();cleared(d)
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
        d.reject()
