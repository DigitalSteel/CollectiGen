"""Generated management controls and fake observations; no installed-resource access."""
import json
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt,QThreadPool
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton,QApplication,QMessageBox
from shiboken6 import isValid
from core.dependencies import DependencyService,OptionalRuntimeImportCheck
from qt_app import capability_manager_dialog as ui,modal_feedback
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


class FakeService(DependencyService):
    def __init__(self,settings=None):
        self.settings=settings or SimpleNamespace(plain_language_model=ui.JOYCAPTION_MODEL,joycaption_quantization='bf16')
        self.checks=0
        self.observation=OptionalRuntimeImportCheck(True,'Generated native-load observation only; no inference.')

    def component(self,name):
        first_wd=next(iter(ui.WD_TAGGER_MODELS));first_joy=next(iter(ui.PLAIN_LANGUAGE_MODELS))
        installed=name in (set(self.WD_PACKAGES)|set(self.JOY_BASE_PACKAGES)|
            {self.JOY_HARDWARE_COMPONENT,self.wd_component_name(first_wd),self.plain_language_component_name(first_joy)})
        return SimpleNamespace(installed=installed,version='generated-1' if installed else '',location='Generated component location' if installed else '')

    def check_wd_runtime_import(self):
        self.checks+=1
        return self.observation


@pytest.fixture
def safe(monkeypatch):
    hosts=[];sent=[];clipboard=[]
    monkeypatch.setattr(QApplication,'clipboard',lambda:SimpleNamespace(setText=clipboard.append))
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    def host(_):hosts.append(True);return lambda **kw:sent.append(kw)
    monkeypatch.setattr(modal_feedback,'_feedback_host',host)
    def forbidden(*a,**k):pytest.fail('Real dependency construction/native check is excluded')
    monkeypatch.setattr(DependencyService,'__init__',forbidden)
    monkeypatch.setattr(DependencyService,'check_wd_runtime_import',forbidden)
    return hosts,sent,clipboard


def show(scope,capability='wd',focused=False):
    service=FakeService();models=ui.WD_TAGGER_MODELS if capability=='wd' else ui.PLAIN_LANGUAGE_MODELS
    identity=list(models)[-1] if focused else next(iter(models))
    d=scope.show(ui.CapabilityManagerDialog(service,capability,focus_model_id=identity),size=(1120,680))
    return d,service,identity


def model_action(d,identity):
    models=ui.WD_TAGGER_MODELS if d.capability=='wd' else ui.PLAIN_LANGUAGE_MODELS
    label=models[identity][0]
    item=next(d.table.topLevelItem(i) for i in range(d.table.topLevelItemCount()) if d.table.topLevelItem(i).text(0)==label)
    d.table.scrollToItem(item)
    return d.table.itemWidget(item,3)


def finish_note(lib):
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    assert not lib._note_dirty()


def test_exact_management_guide_and_existing_article_authority():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    j=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());t=next(t for t in j['topics'] if t['topic_id']=='learning:component-management')
    assert LEARNING_CONTEXT_TOPICS['component-management']==t['topic_id'] and SECTION_HELP['component-management']==t['body']
    for text in ['Save Note','Check Runtime','Check Again','physically return','Setup','Uninstall','native loading','Image Knowledge']:
        assert text in t['body']


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('capability',['wd','joy'])
def test_visible_reading_focus_technical_details_and_one_action(qt_test_scope,library,safe,theme,capability):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,service,identity=show(qt_test_scope,capability,True)
    selected=d.table.currentItem();before=d.technical_text.toPlainText();assert selected is not None and d.requested_action==('','')
    assert len([b for b in d.table.findChildren(QPushButton) if b.isVisibleTo(d) and b.text()=='Repair…'])==1
    group=theme+'-'+capability;capture(d,group,'01_component_scope')
    d.activateWindow();d.table.setFocus();QTest.keyClick(d,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None);capture(d.help_button._help_dialog,group,'02_exact_management_help')
    guide,lib=reading(d,library);assert lib._context=='component-management';reader=lib._reader
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Check Runtime');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert 'Match ' in reader.find_status.text();capture(reader,group,'03_find_runtime_authority')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible());lib.close();guide.close()
    assert d.table.currentItem() is selected and d.technical_text.toPlainText()==before
    QTest.mouseClick(d.technical_toggle,Qt.LeftButton);assert d.technical_text.isVisible()
    capture(d,group,'04_advanced_technical_scope');QTest.mouseClick(d.technical_toggle,Qt.LeftButton)
    assert not d.technical_text.isVisible();finished=[];consumed=[]
    d.finished.connect(finished.append);d.accepted.connect(lambda:consumed.append(d.requested_action))
    action=model_action(d,identity);expected='uninstall_model' if action.text().startswith('Uninstall') else 'install_model'
    QTest.mouseClick(action,Qt.LeftButton)
    assert finished==[QDialog.Accepted] and consumed==[(expected,identity)]
    d._choose('install_runtime');d.accept();d.reject();assert finished==[QDialog.Accepted]
    assert service.checks==0 and not any(safe)


@pytest.mark.parametrize('route',['action','check','feedback','accept','done','reject','close','escape'])
def test_note_veto_precedes_action_check_feedback_and_result(qt_test_scope,library,safe,route):
    d,service,identity=show(qt_test_scope);guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Generated management note')
    finished=[];d.finished.connect(finished.append)
    if route=='action':QTest.mouseClick(model_action(d,identity),Qt.LeftButton)
    elif route=='check':QTest.mouseClick(d.runtime_check_button,Qt.LeftButton)
    elif route=='feedback':QTest.mouseClick(d._feedback_button,Qt.LeftButton)
    elif route=='done':d.done(QDialog.Accepted)
    elif route=='escape':d.activateWindow();QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and lib._note_dirty() and not finished and d.requested_action==('','')
    assert service.checks==0 and not any(safe)
    finish_note(lib);assert not finished and service.checks==0 and d.requested_action==('','')
    lib.close();guide.close();QTest.mouseClick(d.close_button,Qt.LeftButton);assert finished==[QDialog.Rejected]


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('failure',[False,True])
def test_delayed_fake_check_waits_for_physical_return_and_retains_reading(qt_test_scope,library,monkeypatch,safe,theme,failure):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,service,identity=show(qt_test_scope)
    entered,release=Event(),Event();original=service.check_wd_runtime_import
    def held():
        entered.set();assert release.wait(10)
        if failure:raise OSError('Generated native-load check refusal')
        return original()
    monkeypatch.setattr(service,'check_wd_runtime_import',held)
    QTest.mouseClick(d.runtime_check_button,Qt.LeftButton);wait_for(entered.is_set)
    try:
        QTest.qWait(1100);task=d.runtime_check_task
        assert task is not None and d._check_activity.active and 'Elapsed 1' in d._check_phase.text()
        assert not d.table.isEnabled() and not d.close() and d.requested_action==('','')
        d._choose('install_runtime');d._request_feedback();assert not any(safe) and d.runtime_check_task is task
        capture(d,theme+'-check-'+str(failure),'01_physical_check_wait')
        guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Generated note during check')
        # Signal delivery alone cannot release ownership before callable return.
        task.signals.complete.emit(service.observation);QTest.qWait(20)
        assert d.runtime_check_task is task and d.runtime_check is None and not task.is_finished()
    finally:release.set()
    wait_for(lambda:d.runtime_check_task is None)
    assert d.isVisible() and lib._note_dirty() and d.requested_action==('','') and d.table.isEnabled()
    assert ('did not finish' in d.runtime_check_status.text()) if failure else d.runtime_check is service.observation
    capture(d,theme+'-check-'+str(failure),'02_returned_observation')
    finished=[];d.finished.connect(finished.append);QTest.mouseClick(model_action(d,identity),Qt.LeftButton)
    assert not finished and d.requested_action==('','')
    finish_note(lib);lib.close();guide.close();QTest.mouseClick(model_action(d,identity),Qt.LeftButton)
    assert finished==[QDialog.Accepted] and service.checks==(0 if failure else 1) and not any(safe)


def test_task_creation_failure_and_pool_refusal_require_explicit_retry(qt_test_scope,monkeypatch,safe):
    d,service,_=show(qt_test_scope);original=ui.AsyncCallTask
    def fail(_):raise RuntimeError('Generated task construction refusal')
    monkeypatch.setattr(ui,'AsyncCallTask',fail);QTest.mouseClick(d.runtime_check_button,Qt.LeftButton)
    assert d.runtime_check_task is None and service.checks==0 and 'did not finish' in d.runtime_check_status.text()
    monkeypatch.setattr(ui,'AsyncCallTask',original);pool=ui.QThreadPool
    monkeypatch.setattr(ui,'QThreadPool',SimpleNamespace(globalInstance=lambda:SimpleNamespace(tryStart=lambda *a:False)))
    QTest.mouseClick(d.runtime_check_button,Qt.LeftButton);assert d.runtime_check_task is None and service.checks==0
    monkeypatch.setattr(ui,'QThreadPool',pool);QTest.mouseClick(d.runtime_check_button,Qt.LeftButton)
    wait_for(lambda:d.runtime_check_task is None);assert service.checks==1 and d.runtime_check is service.observation
    QTest.mouseClick(d.close_button,Qt.LeftButton);assert d.requested_action==('','') and not any(safe)


def test_dispatch_exception_retains_custody_until_confirmed_physical_return(qt_test_scope,monkeypatch,safe):
    d,service,_=show(qt_test_scope);entered,release=Event(),Event();original=service.check_wd_runtime_import;pool=QThreadPool.globalInstance()
    def held():entered.set();assert release.wait(10);return original()
    service.check_wd_runtime_import=held
    def ambiguous(task):
        assert pool.tryStart(task)
        raise RuntimeError('Generated exception after accepted dispatch')
    monkeypatch.setattr(ui,'QThreadPool',SimpleNamespace(globalInstance=lambda:SimpleNamespace(tryStart=ambiguous)))
    QTest.mouseClick(d.runtime_check_button,Qt.LeftButton)
    try:
        wait_for(entered.is_set);assert 'could not be confirmed' in d.runtime_check_status.text()
        assert d.runtime_check_task is not None and not d.close() and service.checks==0
        d._choose('install_runtime');assert d.requested_action==('','')
    finally:release.set()
    wait_for(lambda:d.runtime_check_task is None);assert d.runtime_check is service.observation and service.checks==1
    QTest.mouseClick(d.close_button,Qt.LeftButton);assert not any(safe)


def test_failed_note_save_and_physical_search_refuse_choice_until_retry(qt_test_scope,library,monkeypatch,safe):
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    d,service,identity=show(qt_test_scope);guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Generated manager note')
    original=library[0].save_note
    monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('Generated note refusal')))
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    QTest.mouseClick(model_action(d,identity),Qt.LeftButton);assert lib._note_dirty() and d.requested_action==('','')
    monkeypatch.setattr(library[0],'save_note',original);finish_note(lib);lib.close()
    entered,release=Event(),Event();topics=help_guide_topics([('synthetic:manager','Generated manager','## Manager\n\nReview.','synthetic:G26A')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated search return')
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'Manager');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        QTest.mouseClick(model_action(d,identity),Qt.LeftButton);assert d.requested_action==('','')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert d.requested_action==('','')
        QTest.mouseClick(model_action(d,identity),Qt.LeftButton);assert d.result()==QDialog.Accepted and service.checks==0 and not any(safe)
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


def test_stock_feedback_and_empty_acceptance_preserve_existing_authority(qt_test_scope,safe):
    d,service,_=show(qt_test_scope);finished=[];d.finished.connect(finished.append)
    d.accept();assert not finished and d.requested_action==('','')
    QTest.mouseClick(d._feedback_button,Qt.LeftButton);assert len(safe[0])==len(safe[1])==1
    assert safe[1][0]['origin'] is d and safe[1][0]['modal_workflow']=='Installed AI component management'
    QTest.mouseClick(d.close_button,Qt.LeftButton);assert finished==[QDialog.Rejected] and service.checks==0 and not safe[2]


@pytest.mark.parametrize('name',[
    'test_capability_manager_lists_each_model_with_one_plain_language_action',
    'test_focused_component_manager_selects_the_requested_model',
    'test_installed_ai_tag_runtime_offers_visible_repair_without_losing_uninstall',
    'test_ai_tag_runtime_check_reports_native_failure_beside_repair',
    'test_description_manager_keeps_installed_runtime_removable_without_gpu',
])
def test_original_manager_cases_with_fabricated_service(qt_test_scope,monkeypatch,tmp_path,safe,name):
    import test_dependency_removal as legacy
    # Existing cases construct a real service whose constructor runs recovery.
    # Reuse only these five bodies with an explicit fabricated constructor.
    monkeypatch.setattr(legacy,'DependencyService',FakeService)
    getattr(legacy,name)(monkeypatch,tmp_path)
