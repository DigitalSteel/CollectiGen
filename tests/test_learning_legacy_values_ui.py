"""Legacy-list reading and save completion with synthetic stores; no native Root."""
import json
from threading import Event
from pathlib import Path
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QPushButton,QMessageBox
from shiboken6 import isValid
from qt_app import automation_page as ui
from test_learning_focused_help_ui import library,wait_for,capture


def make(scope,callback):
    return scope.show(ui.ReusableValueEditorDialog(None,name='color',values=['red','blue'],consumers='Synthetic rule',save_callback=callback),size=(800,550))


def state(d):
    return (d.name_input.text(),d.values_input.text(),d.scope_toggle.isChecked(),d.save_failed,d._saving,d._saved_once,d._list_completed)


def reading(d,fixture):
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:fixture[1] and fixture[1][-1]._task is None and fixture[1][-1]._reader is not None)
    return guide,fixture[1][-1]


def test_exact_legacy_guide_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    data=json.loads(Path('resources/learning/bundled_topics.json').read_text(encoding='utf-8'))
    article=next(a for a in data['topics'] if a['topic_id']=='learning:automation-legacy-values')
    assert article['body']==SECTION_HELP['automation-legacy-values']
    assert LEARNING_CONTEXT_TOPICS['automation-legacy-values']==article['topic_id']
    for text in ['Save List','Finish Saved List','Save Note','no Reload','empty override','does not update rules','origin changed']:assert text in article['body']


@pytest.mark.parametrize('theme',['dark','light'])
def test_help_find_return_keeps_list_draft(qt_test_scope,library,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);calls=[];d=make(qt_test_scope,lambda *a:calls.append(a));capture(d,theme,'01_list_entry')
    QTest.mouseClick(d.scope_toggle,Qt.LeftButton);d.values_input.setText('red, blue, green');before=state(d);capture(d,theme,'02_scope_and_advanced_values')
    d.activateWindow();d.values_input.setFocus();QTest.keyClick(d,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None);capture(d.help_button._help_dialog,theme,'03_exact_guide')
    guide,lib=reading(d,library);assert lib._context=='automation-legacy-values';reader=lib._reader
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Save');QTest.keyClick(reader.find_text,Qt.Key_Return);assert 'Match ' in reader.find_status.text();capture(reader,theme,'04_find_list_help')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);wait_for(lambda:not isValid(reader) or not reader.isVisible());lib.close();guide.close();assert state(d)==before and not calls
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert calls==[('color',['red','blue','green'])] and d.result()==QDialog.Accepted


@pytest.mark.parametrize('route',['save','accept','done','reject','close','escape'])
def test_note_veto_precedes_callback_and_failure_flags(qt_test_scope,library,monkeypatch,route):
    calls=[];d=make(qt_test_scope,lambda *a:calls.append(a));guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Synthetic list note');before=state(d)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    if route=='save':QTest.mouseClick(d.save_button,Qt.LeftButton)
    elif route=='done':d.done(QDialog.Accepted)
    elif route=='escape':d.activateWindow();QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and state(d)==before and not calls
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);assert not calls
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(calls)==1 and not d.isVisible()


@pytest.mark.parametrize('returned',[None,False,0])
def test_falsey_callback_return_is_saved_and_direct_accept_uses_writer(qt_test_scope,returned):
    calls=[]
    def save(*a):calls.append(a);return returned
    d=make(qt_test_scope,save);d.done(QDialog.Accepted)
    assert len(calls)==1 and d._saved_once and d.result()==QDialog.Accepted and not d.save_failed
    d.accept();d.done(QDialog.Accepted);assert len(calls)==1


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('finish',['save','close','reject','done'])
def test_late_reading_known_saved_locks_and_finishes_once(qt_test_scope,library,monkeypatch,theme,finish):
    from qt_app.learning_help_search import show_learning_library
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);calls=[];finished=[];opened=[]
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    def save(*args):
        calls.append(args);d.close();d.reject();d.accept();d.done(7);assert d.isVisible() and d._saving
        lib=show_learning_library(d,context='automation-legacy-values');wait_for(lambda:lib._task is None and lib._reader is not None);lib._reader.close();lib.note.setPlainText('Synthetic late note');opened.append(lib)
    d=make(qt_test_scope,save);d.finished.connect(finished.append);QTest.mouseClick(d.save_button,Qt.LeftButton)
    assert d.isVisible() and d._saved_once and not d._saving and not finished
    assert not d.name_input.isEnabled() and not d.values_input.isEnabled() and d.save_button.text()=='Finish Saved List'
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(calls)==1 and not finished
    lib=opened[0];QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    # Inspect each top-level reading/editor surface in its own bounds.
    lib.close()
    if finish=='save':capture(d,theme,'05_known_saved_locked')
    if finish=='save':QTest.mouseClick(d.save_button,Qt.LeftButton)
    elif finish=='done':d.done(QDialog.Rejected)
    else:getattr(d,finish)()
    assert not d.isVisible() and finished==[QDialog.Accepted] and len(calls)==1


def test_failed_callback_retains_correction_and_reading_veto_preserves_failure(qt_test_scope,library,monkeypatch):
    calls=[]
    def save(*a):
        calls.append(a)
        if len(calls)==1:raise ValueError('Synthetic collision: choose a different name')
    d=make(qt_test_scope,save);QTest.mouseClick(d.save_button,Qt.LeftButton);assert d.save_failed and not d._saved_once and not d._saving and d.name_input.isEnabled()
    guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Synthetic recovery note');before=state(d);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);d.accept();assert state(d)==before and len(calls)==1
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);lib.close();guide.close();d.name_input.setText('shade');d.accept();assert len(calls)==2 and d._saved_once


@pytest.mark.parametrize('theme',['dark','light'])
def test_failed_note_and_physical_search_drain_require_retry(qt_test_scope,library,monkeypatch,theme):
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    calls=[];d=make(qt_test_scope,lambda *a:calls.append(a));guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Synthetic note');original=library[0].save_note
    monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('Synthetic note failure')));QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);d.accept();assert not calls and not d.save_failed
    capture(lib,theme+'-reading','01_failed_note_retained')
    monkeypatch.setattr(library[0],'save_note',original);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);lib.close()
    entered,release=Event(),Event();topics=help_guide_topics([('synthetic:list','Synthetic list','## Save\n\nReview.','synthetic:G24B1')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search drain')
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'Save');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);before=state(d);d.accept();assert state(d)==before and not calls
        capture(search,theme+'-reading','02_physical_search_return')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not calls;d.accept();assert len(calls)==1
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('theme',['dark','light'])
def test_lightweight_page_collision_save_and_reopen(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from test_automation_ownership import _page
    from qt_app.theme import apply_theme
    defaults=tmp_path/'defaults';defaults.mkdir()
    for name in ['automation_rules','categories','relationships','conflicts','modifiers','concepts']:(defaults/(name+'.json')).write_text('{}',encoding='utf-8')
    monkeypatch.setattr(ui,'DEFAULTS_DIR',defaults);apply_theme(qt_test_scope.app,theme,False)
    app,page,_=_page(monkeypatch,tmp_path);qt_test_scope.show(page,size=(1100,900))
    page.repository.set_variable('fabric_test',['linen']);page.repository.set_variable('finish_test',['matte']);page.refresh()
    sections=page.settings_navigation.section_list;item=next(sections.item(i) for i in range(sections.count()) if sections.item(i).text()=='Reusable Tags');sections.scrollToItem(item);QTest.mouseClick(sections.viewport(),Qt.LeftButton,pos=sections.visualItemRect(item).center())
    tabs=page.value_sections;index=next(i for i in range(tabs.count()) if 'Legacy Compatibility' in tabs.tabText(i));QTest.mouseClick(tabs.tabBar(),Qt.LeftButton,pos=tabs.tabBar().tabRect(index).center());qt_test_scope.settle(2)
    def select(name):
        item=next(page.value_tree.topLevelItem(i) for i in range(page.value_tree.topLevelItemCount()) if page.value_tree.topLevelItem(i).data(0,Qt.UserRole)[2]==name)
        page.value_tree.scrollToItem(item);QTest.mouseClick(page.value_tree.viewport(),Qt.LeftButton,pos=page.value_tree.visualItemRect(item).center())
    select('fabric_test');original=page.repository.user.path.read_bytes();default_bytes=(defaults/'automation_rules.json').read_bytes();errors=[]
    def open_and_drive(action):
        def drive():
            d=QApplication.activeModalWidget()
            try:assert isinstance(d,ui.ReusableValueEditorDialog);action(d)
            except BaseException as exc:
                errors.append(exc)
                if d:d.reject()
        QTimer.singleShot(20,drive);assert page.edit_value_button.isVisible();QTest.mouseClick(page.edit_value_button,Qt.LeftButton);assert not errors,errors
    def correct(d):
        d.name_input.setText('finish_test');d.values_input.setText('silk');QTest.mouseClick(d.save_button,Qt.LeftButton)
        assert d.isVisible() and d.save_failed and 'already exist' in d.error.text();assert page.repository.user.path.read_bytes()==original;capture(d,theme+'-page','01_collision_correction')
        d.name_input.setText('fabric_test');guide,lib=reading(d,library);lib._reader.close();lib.close();guide.close();QTest.mouseClick(d.save_button,Qt.LeftButton)
    open_and_drive(correct);assert page.selected_variable()[2]=='fabric_test'
    page.repository.load();assert page.repository.combined()['variables']['fabric_test']==['silk'] and page.repository.combined()['variables']['finish_test']==['matte'];assert (defaults/'automation_rules.json').read_bytes()==default_bytes
    capture(page,theme+'-page','02_saved_inventory')
    def reopen(d):
        assert d.name_input.text()=='fabric_test' and d.values_input.text()=='silk';capture(d,theme+'-page','03_saved_reopen');d.reject()
    open_and_drive(reopen)


@pytest.mark.parametrize('case',['create','rename_default','changed','missing','lost_ack'])
@pytest.mark.parametrize('theme',['dark','light'])
def test_canonical_temporary_list_guard_and_explicit_reopen(qt_test_scope,library,tmp_path,case,theme):
    # The shared reading fixture also pins the normal synthetic Segoe UI font.
    from core import AutomationRuleRepository
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    defaults=tmp_path/'defaults.json';user=tmp_path/'user.json'
    defaults.write_text(json.dumps({'variables':{} if case=='missing' else {'color':['red']}}),encoding='utf-8')
    user.write_text(json.dumps({'variables':{'other':['kept'],**({'color':['red']} if case=='missing' else {})}}),encoding='utf-8')
    default_bytes=defaults.read_bytes();repo=AutomationRuleRepository(defaults,user)
    origin='User' if case=='missing' else 'Default';expected=['red'];calls=[]
    def save(name,values):
        calls.append((name,values))
        if case=='create':repo.set_variable(name,values)
        else:repo.edit_variable(origin,'color',name,values,expected_values=expected)
        if case=='lost_ack':raise RuntimeError('Synthetic acknowledgement lost after verified publication')
    d=make(qt_test_scope,save);d.name_input.setText('shade');d.values_input.setText('blue')
    if case in {'changed','missing'}:
        newer=AutomationRuleRepository(defaults,user)
        if case=='changed':newer.override_variable('color',['green'])
        else:newer.edit_variable('User','color','current_color',['green'],expected_values=['red'])
        before=user.read_bytes()
    d.accept()
    if case in {'changed','missing','lost_ack'}:
        assert d.isVisible() and d.save_failed and not d._saved_once and d.values_input.text()=='blue'
        assert 'Cancel and reopen' in d.save_status.text()
        capture(d,theme+'-recovery','01_'+case+'_retained')
        if case in {'changed','missing'}:assert user.read_bytes()==before
        else:
            persisted=user.read_bytes();assert repo.combined()['variables']['shade']==['blue']
            d.accept();assert user.read_bytes()==persisted and len(calls)==2
            capture(d,theme+'-recovery','02_'+case+'_retry_guard')
        d.reject();assert d.result()==QDialog.Rejected
        current=AutomationRuleRepository(defaults,user)
        assert current.combined()['variables']['other']==['kept']
        if case=='lost_ack':assert current.combined()['variables']['shade']==['blue']
        if case=='changed':assert current.combined()['variables']['color']==['green']
    else:
        assert d._saved_once and d.result()==QDialog.Accepted and len(calls)==1
        current=AutomationRuleRepository(defaults,user)
        assert current.combined()['variables']['shade']==['blue'] and current.combined()['variables']['other']==['kept']
        if case=='rename_default':assert current.combined()['variables']['color']==[]
    assert defaults.read_bytes()==default_bytes
