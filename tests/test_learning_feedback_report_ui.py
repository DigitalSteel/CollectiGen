"""Generated report/privacy reading route; no actual clipboard/providers/Root."""
import json
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox,QPushButton
from shiboken6 import isValid
from core.bug_report import BugReportDraft,prepare_bug_report,load_bug_report
from qt_app import bug_report_dialog as ui
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


@pytest.fixture
def safe(monkeypatch):
    copied=[];monkeypatch.setattr(ui,'private_development_inbox',lambda *_:None)
    monkeypatch.setattr(ui.QApplication,'clipboard',lambda:SimpleNamespace(setText=copied.append))
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    return copied


def prepared():
    return prepare_bug_report(BugReportDraft(summary='Synthetic feedback',current_context='Synthetic observed result',desired_result='Synthetic expected result',steps_or_example='Generated fixture',feedback_type='bug'),{})


def form(scope,tmp_path):
    calls=[]
    def context(include):calls.append(('context',include));return {}
    def settings():calls.append(('settings',));return {'ui_theme':'dark'}
    def screenshot():calls.append(('screenshot',));raise AssertionError('No screenshot provider expected')
    d=ui.BugReportDialog(app_root=tmp_path,context_provider=context,settings_provider=settings,
        screenshot_provider=screenshot,logs_dir=tmp_path/'no-real-logs',summary='Synthetic feedback')
    d.current_context.setPlainText('Generated observed behavior');d.desired_result.setPlainText('Generated expected behavior')
    scope.show(d,size=(900,800));return d,calls


def privacy(scope,tmp_path):
    return scope.show(ui.BugReportPrivacyDialog(prepared(),app_root=tmp_path),size=(1000,800))


def finish_note(lib):
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);assert not lib._note_dirty()


def test_feedback_topic_is_exact_and_source_qualified():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());t=next(x for x in d['topics'] if x['topic_id']=='learning:feedback-report')
    assert t['body']==SECTION_HELP['feedback-report'] and LEARNING_CONTEXT_TOPICS['feedback-report']==t['topic_id']
    for text in ['Copy Report','Save Note','Save Reviewed Report','Finish Saved Report','ZIP creation','Nothing is uploaded','Source scope']:
        assert text.casefold() in t['body'].casefold()


@pytest.mark.parametrize('theme',['dark','light'])
def test_form_f1_find_return_preserves_draft_and_opt_ins(qt_test_scope,library,tmp_path,safe,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,calls=form(qt_test_scope,tmp_path)
    d.current_context.setPlainText('Generated retained draft');d.include_settings.setChecked(True)
    before=(d.summary.text(),d.current_context.toPlainText(),d.include_settings.isChecked());capture(d,theme,'01_feedback_form')
    d.activateWindow();d.summary.setFocus();QTest.keyClick(d,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    guide,lib=reading(d,library);reader=lib._reader;assert lib._context=='feedback-report';capture(guide,theme,'02_exact_feedback_help')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'ZIP');QTest.keyClick(reader.find_text,Qt.Key_Return);assert 'Match ' in reader.find_status.text();capture(reader,theme,'03_find_zip_outcome')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);wait_for(lambda:not isValid(reader) or not reader.isVisible());lib.close();guide.close()
    assert (d.summary.text(),d.current_context.toPlainText(),d.include_settings.isChecked())==before and not calls and not safe
    QTest.mouseClick(d.cancel_button,Qt.LeftButton);assert d.result()==QDialog.Rejected


@pytest.mark.parametrize('route',['review','reject','close','escape','done-accept','done-reject'])
def test_form_note_veto_precedes_providers_and_completion(qt_test_scope,library,tmp_path,safe,route):
    d,calls=form(qt_test_scope,tmp_path);d.summary.clear();finished=[];d.finished.connect(finished.append)
    guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Generated private Learning note')
    if route=='review':QTest.mouseClick(d.review_button,Qt.LeftButton)
    elif route.startswith('done'):d.done(QDialog.Accepted if route=='done-accept' else QDialog.Rejected)
    elif route=='escape':d.activateWindow();QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and not calls and not finished and lib._note_dirty()
    finish_note(lib);assert not calls and not finished
    QTest.mouseClick(d.cancel_button,Qt.LeftButton);assert finished==[QDialog.Rejected] and not calls


@pytest.mark.parametrize('route',['copy','save','accept','reject','close','escape','done'])
def test_privacy_note_veto_precedes_copy_save_or_result(qt_test_scope,library,tmp_path,safe,route):
    d=privacy(qt_test_scope,tmp_path);finished=[];d.finished.connect(finished.append)
    guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Generated privacy review note')
    if route=='copy':QTest.mouseClick(d.copy_button,Qt.LeftButton)
    elif route=='save':QTest.mouseClick(d.save_button,Qt.LeftButton)
    elif route=='done':d.done(QDialog.Accepted)
    elif route=='escape':d.activateWindow();QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and not safe and not finished and d.saved_directory is None
    assert not (tmp_path/'feedback').exists();finish_note(lib);assert not finished and not safe
    QTest.mouseClick(d.cancel_button,Qt.LeftButton);assert finished==[QDialog.Rejected]


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('zip_failure',[False,True])
def test_visible_form_privacy_reading_and_saved_result(qt_test_scope,library,tmp_path,monkeypatch,safe,theme,zip_failure):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,calls=form(qt_test_scope,tmp_path);errors=[];seen=[]
    if zip_failure:monkeypatch.setattr(ui,'export_bug_report_zip',lambda *_:(_ for _ in ()).throw(OSError('Generated optional ZIP failure')))
    timer=QTimer(d);timer.setInterval(10)
    def drive():
        p=QApplication.activeModalWidget()
        if not isinstance(p,ui.BugReportPrivacyDialog) or p._report_busy:return
        timer.stop()
        try:
            seen.append(p);guide,lib=reading(p,library);lib._reader.close();lib.close();guide.close()
            capture(p,theme+('-zip-failure' if zip_failure else '-save'),'01_privacy_review')
            QTest.mouseClick(p.save_button,Qt.LeftButton)
            assert p.saved_directory is not None and p._known_saved
        except BaseException as exc:
            errors.append(exc);p.reject()
    timer.timeout.connect(drive);timer.start()
    try:QTest.mouseClick(d.review_button,Qt.LeftButton)
    finally:timer.stop()
    assert not errors,errors
    assert d.result()==QDialog.Accepted and d._known_saved and len(seen)==1
    assert load_bug_report(d.saved_directory)['report']['summary']=='Synthetic feedback'
    assert bool(d.zip_error)==zip_failure and (d.zip_path is None)==zip_failure
    assert calls==[('context',False)] and not safe
    d.accept();d.reject();assert d._delivered


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('zip_failure',[False,True])
def test_save_waits_for_worker_and_preserves_known_save_during_notes(qt_test_scope,library,tmp_path,monkeypatch,safe,theme,zip_failure):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d=privacy(qt_test_scope,tmp_path);entered,release=Event(),Event();write=ui._publish_reviewed_report;calls=[];errors=[];opened=[];finished=[];d.finished.connect(finished.append)
    group=theme+('-pending-zip-failure' if zip_failure else '-pending')
    if zip_failure:monkeypatch.setattr(ui,'export_bug_report_zip',lambda *_:(_ for _ in ()).throw(OSError('Generated optional ZIP failure after report save')))
    def held(*args):
        calls.append(args);result=write(*args);entered.set()
        if not release.wait(10):raise RuntimeError('Generated report wait not released')
        return result
    monkeypatch.setattr(ui,'_publish_reviewed_report',held)
    timer=QTimer(d);timer.setInterval(10)
    def during():
        if not entered.is_set():return
        timer.stop()
        try:
            QTest.qWait(1100);assert d._report_busy and d._work_activity.isVisible() and d._work_activity.active
            assert 'Elapsed' in d._work_phase.text() and 'Total not yet known' in d._work_phase.text()
            assert not d.close() and d.isVisible();d._save();assert len(calls)==1
            capture(d,group,'01_physical_save_wait')
            guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Generated note after physical publication');opened.append((guide,lib))
        except BaseException as exc:errors.append(exc)
        finally:release.set()
    timer.timeout.connect(during);timer.start()
    try:QTest.mouseClick(d.save_button,Qt.LeftButton)
    finally:release.set();timer.stop()
    assert not errors,errors
    assert d._known_saved and d.saved_directory.is_dir() and d.isVisible() and not finished
    assert not d.destination.isEnabled() and not d.attachment_list.isEnabled() and d.save_button.text()=='Finish Saved Report'
    assert bool(d.zip_error)==zip_failure
    from qt_app.components import window_status_footer
    footer=window_status_footer(d)
    wait_for(lambda:'Report saved locally' in footer.context_summary.completeText())
    assert footer.context_summary.isVisible()
    if zip_failure:
        assert 'Optional ZIP failed' in footer.context_summary.completeText()
        assert 'Optional ZIP was not created' in footer.context_summary.toolTip()
    capture(d,group,'02_known_saved_waiting_for_note')
    guide,lib=opened[0];finish_note(lib);lib.close();guide.close();QTest.mouseClick(d.save_button,Qt.LeftButton)
    assert finished==[QDialog.Accepted] and len(calls)==1
    d._save();d.reject();d.done(QDialog.Accepted);assert len(calls)==1 and finished==[QDialog.Accepted]


@pytest.mark.parametrize('stage',['prepare','save'])
def test_refused_worker_keeps_draft_and_requires_explicit_retry(qt_test_scope,tmp_path,monkeypatch,safe,stage):
    if stage=='save':
        d=privacy(qt_test_scope,tmp_path);original=ui._publish_reviewed_report;name='_publish_reviewed_report';before=d.report_text
        monkeypatch.setattr(ui,name,lambda *_:(_ for _ in ()).throw(OSError('Generated save refusal before mutation')))
        QTest.mouseClick(d.save_button,Qt.LeftButton);assert not d._known_saved and d.saved_directory is None and d.report_text==before and d.destination.isEnabled()
        monkeypatch.setattr(ui,name,original);QTest.mouseClick(d.save_button,Qt.LeftButton);assert d._known_saved
    else:
        d,calls=form(qt_test_scope,tmp_path);original=ui.prepare_bug_report
        monkeypatch.setattr(ui,'prepare_bug_report',lambda *_:(_ for _ in ()).throw(OSError('Generated preparation refusal')))
        QTest.mouseClick(d.review_button,Qt.LeftButton);assert not d._known_saved and d.summary.text()=='Synthetic feedback' and d.summary.isEnabled() and len(calls)==1
        assert not (tmp_path/'feedback').exists();monkeypatch.setattr(ui,'prepare_bug_report',original)
        QTest.mouseClick(d.cancel_button,Qt.LeftButton);assert d.result()==QDialog.Rejected


def test_copy_uses_only_fake_clipboard_after_review(qt_test_scope,tmp_path,safe):
    d=privacy(qt_test_scope,tmp_path);QTest.mouseClick(d.copy_button,Qt.LeftButton)
    assert len(safe)==1 and 'Synthetic feedback' in safe[0] and d.saved_directory is None


def test_preparation_preserves_generated_destination_choice(qt_test_scope,tmp_path,safe):
    # Fabricated opt-in path only; no private inbox resolver or real content.
    selected=tmp_path/'generated-inbox'
    d=qt_test_scope.show(ui.BugReportPrivacyDialog(prepared(),app_root=tmp_path,
        development_inbox=selected),size=(1000,800))
    d.use_development_inbox.setFocus();QTest.keyClick(d.use_development_inbox,Qt.Key_Space)
    assert d.destination.text()==str(selected) and not d.destination.isEnabled()
    QTest.mouseClick(d.copy_button,Qt.LeftButton)
    assert d.use_development_inbox.isChecked() and d.destination.text()==str(selected)
    assert not d.destination.isEnabled() and not d.browse_button.isEnabled()
    assert not selected.exists() and len(safe)==1


@pytest.mark.parametrize('theme',['dark','light'])
def test_preparation_worker_keeps_input_and_close_guarded(qt_test_scope,tmp_path,monkeypatch,safe,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,calls=form(qt_test_scope,tmp_path)
    entered,release=Event(),Event();original=ui.prepare_bug_report;first=[True];errors=[]
    def held(*a,**k):
        if first[0]:
            first[0]=False;entered.set()
            if not release.wait(10):raise RuntimeError('Generated preparation wait was not released')
        return original(*a,**k)
    monkeypatch.setattr(ui,'prepare_bug_report',held)
    timer=QTimer(d);timer.setInterval(10);cancel=QTimer(d);cancel.setInterval(10)
    def during():
        if not entered.is_set():return
        timer.stop()
        try:
            QTest.qWait(1100);assert d._report_busy and not d.summary.isEnabled() and not d.close()
            assert d._work_activity.active and 'Elapsed' in d._work_phase.text()
            QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
            QTest.keyClicks(guide.find_text,'privacy');assert guide.find_text.text()=='privacy';guide.close()
            capture(d,theme+'-prepare','01_responsive_preparation')
        except BaseException as exc:errors.append(exc)
        finally:release.set()
    def decline():
        p=QApplication.activeModalWidget()
        if isinstance(p,ui.BugReportPrivacyDialog) and not p._report_busy:
            cancel.stop();QTest.mouseClick(p.cancel_button,Qt.LeftButton)
    timer.timeout.connect(during);cancel.timeout.connect(decline);timer.start();cancel.start()
    try:QTest.mouseClick(d.review_button,Qt.LeftButton)
    finally:release.set();timer.stop();cancel.stop()
    assert not errors,errors
    assert not d._known_saved and d.summary.isEnabled() and not (tmp_path/'feedback').exists()


@pytest.mark.parametrize('route',['copy','save'])
def test_note_opened_during_preflight_worker_vetoes_later_mutation(qt_test_scope,library,tmp_path,monkeypatch,safe,route):
    d=privacy(qt_test_scope,tmp_path);entered,release=Event(),Event();original=ui.prepare_bug_report;first=[True];opened=[];errors=[]
    def held(*a,**k):
        if first[0]:
            first[0]=False;entered.set()
            if not release.wait(10):raise RuntimeError('Generated review wait not released')
        return original(*a,**k)
    monkeypatch.setattr(ui,'prepare_bug_report',held)
    timer=QTimer(d);timer.setInterval(10)
    def during():
        if not entered.is_set():return
        timer.stop()
        try:
            guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Generated note during review');opened.append((guide,lib))
        except BaseException as exc:errors.append(exc)
        finally:release.set()
    timer.timeout.connect(during);timer.start()
    try:QTest.mouseClick(d.copy_button if route=='copy' else d.save_button,Qt.LeftButton)
    finally:release.set();timer.stop()
    assert not errors,errors
    assert not safe and not d._known_saved and not (tmp_path/'feedback').exists()
    guide,lib=opened[0];finish_note(lib);lib.close();guide.close();assert not safe and not d._known_saved
    QTest.mouseClick(d.copy_button if route=='copy' else d.save_button,Qt.LeftButton)
    assert len(safe)==1 if route=='copy' else d._known_saved


def test_failed_learning_note_keeps_privacy_draft(qt_test_scope,library,tmp_path,monkeypatch,safe):
    d=privacy(qt_test_scope,tmp_path);guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Generated failing note')
    write=library[0].save_note;monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('Generated note refusal')))
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    before=d.report_text;QTest.mouseClick(d.save_button,Qt.LeftButton)
    assert lib._note_dirty() and d.report_text==before and not d._known_saved and not (tmp_path/'feedback').exists()
    monkeypatch.setattr(library[0],'save_note',write);finish_note(lib);lib.close();guide.close()
    assert not d._known_saved;QTest.mouseClick(d.cancel_button,Qt.LeftButton)


def test_copy_refuses_failed_current_review_validation(qt_test_scope,tmp_path,monkeypatch,safe):
    d=privacy(qt_test_scope,tmp_path);old=d.report_text
    monkeypatch.setattr(ui,'prepare_bug_report',lambda *a,**k:(_ for _ in ()).throw(ui.BugReportError('Generated current privacy review refusal')))
    QTest.mouseClick(d.copy_button,Qt.LeftButton)
    assert not safe and d.report_text==old and not d.save_button.isEnabled()


@pytest.mark.parametrize('fault',['zip','tracking'])
def test_unexpected_optional_failure_retains_known_report(qt_test_scope,tmp_path,monkeypatch,safe,fault):
    d=privacy(qt_test_scope,tmp_path)
    name='export_bug_report_zip' if fault=='zip' else 'record_report_export'
    monkeypatch.setattr(ui,name,lambda *a,**k:(_ for _ in ()).throw(RuntimeError('Generated optional acknowledgement refusal')))
    QTest.mouseClick(d.save_button,Qt.LeftButton)
    assert d._known_saved and d.saved_directory.is_dir()
    assert d.zip_error if fault=='zip' else d.tracking_warning
    assert load_bug_report(d.saved_directory)['report']['summary']=='Synthetic feedback'
