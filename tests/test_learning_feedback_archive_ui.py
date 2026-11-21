"""Generated Archive reading/export workflow; no actual reports or external host."""
import hashlib
import json
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import zipfile

import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox,QPushButton
from shiboken6 import isValid
from core.bug_report import BugReportDraft,prepare_bug_report,save_bug_report,record_report_export
from qt_app import bug_report_dialog as ui,modal_feedback
from qt_app.components import window_status_footer
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


@pytest.fixture
def safe(monkeypatch):
    copied=[];hosts=[];sent=[]
    monkeypatch.setattr(QApplication,'clipboard',lambda:SimpleNamespace(setText=copied.append))
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    def host(_):hosts.append(True);return lambda **kw:sent.append(kw)
    monkeypatch.setattr(modal_feedback,'_feedback_host',host)
    return copied,hosts,sent


def generated(tmp_path,previous=False,invalid=False):
    root=tmp_path/'feedback'
    def create(summary):
        return save_bug_report(prepare_bug_report(BugReportDraft(summary,
            'Generated observation','Generated expected behavior','Generated example'),{}),root).directory
    new=create('Generated new feedback');old=None
    if previous:
        old=create('Generated previously exported feedback')
        record_report_export(old,package_id='CFA-GENERATED',package_sha256='0'*64,package_kind='bulk')
    if invalid:
        bad=root/'CBR-FFFFFFFFFFFFFFFF_Generated-invalid';bad.mkdir();(bad/'report.json').write_bytes(b'{invalid')
    return root,new,old


def show(scope,tmp_path,previous=False,invalid=False):
    root,new,old=generated(tmp_path,previous,invalid)
    d=scope.show(ui.FeedbackArchiveDialog(root),size=(1000,760))
    wait_for(lambda:d._discovery_loaded and not d._report_busy)
    return d,root,new,old


def original_bytes(*directories):
    return {str(p):p.read_bytes() for directory in directories if directory is not None
        for p in directory.rglob('*') if p.is_file() and p.name!='tracking.json'}


def finish_note(lib):
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    assert not lib._note_dirty()


def test_archive_topic_and_cooperative_feedback_owner():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    cohort=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    t=next(x for x in cohort['topics'] if x['topic_id']=='learning:feedback-archive')
    assert t['body']==SECTION_HELP['feedback-archive']
    assert LEARNING_CONTEXT_TOPICS['feedback-archive']==t['topic_id']
    assert ui.FeedbackArchiveDialog.__mro__.index(ui._FeedbackReadingDialog)<ui.FeedbackArchiveDialog.__mro__.index(modal_feedback.FeedbackEnabledDialog)
    for word in ['Save Note','Retry Loading Reports','Finish Saved Archive','More Status','Previously exported','existing output']:
        assert word.casefold() in t['body'].casefold()


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_archive_reading_selection_export_and_reopen(qt_test_scope,library,tmp_path,safe,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,root,new,old=show(qt_test_scope,tmp_path,True,True)
    assert d.report_list.count()==2 and len(d._selected())==1 and d._feedback_button is not None
    assert any(d.report_list.item(i).text().startswith('Included · ') for i in range(2))
    assert any(d.report_list.item(i).text().startswith('Excluded · ') for i in range(2))
    assert d._invalid and 'excluded' in d.discovery_note.text();before=original_bytes(new,old)
    destination=tmp_path/'reviewed.zip';d.destination.setText(str(destination));capture(d,theme,'01_archive_selection')
    d.activateWindow();d.report_list.setFocus();QTest.keyClick(d,Qt.Key_F1)
    guide,lib=reading(d,library);reader=lib._reader
    assert lib._context=='feedback-archive';capture(guide,theme,'02_exact_archive_help')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'tracking');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert 'Match ' in reader.find_status.text();capture(reader,theme,'03_find_tracking_authority')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible());lib.close();guide.close()
    assert d.destination.text()==str(destination) and len(d._selected())==1
    QTest.mouseClick(d.clear_all_button,Qt.LeftButton);assert not d.export_button.isEnabled()
    QTest.mouseClick(d.select_all_button,Qt.LeftButton);assert len(d._selected())==2
    assert all(d.report_list.item(i).text().startswith('Included · ') for i in range(2))
    capture(d,theme,'04_advanced_selected_scope');finished=[];d.finished.connect(finished.append)
    QTest.mouseClick(d.export_button,Qt.LeftButton)
    assert d.archive_path==destination and finished==[QDialog.Accepted] and not d.tracking_warning
    with zipfile.ZipFile(destination) as z:
        manifest=json.loads(z.read('feedback-archive-manifest.json'));assert manifest['report_count']==2
        assert not any(n.endswith('tracking.json') for n in z.namelist())
        for report in manifest['reports']:
            for entry in report['files']:assert hashlib.sha256(z.read(entry['name'])).hexdigest()==entry['sha256']
    assert original_bytes(new,old)==before
    d.accept();d.reject();assert finished==[QDialog.Accepted]
    reopened=qt_test_scope.show(ui.FeedbackArchiveDialog(root),size=(1000,760));wait_for(lambda:reopened._discovery_loaded)
    assert not reopened._selected() and not reopened.export_button.isEnabled();capture(reopened,theme,'05_reopened_export_history')
    QTest.mouseClick(reopened.cancel_button,Qt.LeftButton);assert not any(safe)


@pytest.mark.parametrize('route',['export','feedback','reject','close','escape','done-accept','done-reject'])
def test_archive_note_veto_precedes_validation_export_feedback_and_completion(qt_test_scope,library,tmp_path,safe,route):
    d,root,new,_=show(qt_test_scope,tmp_path);d.destination.clear();finished=[];d.finished.connect(finished.append)
    guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Generated unfinished archive note')
    if route=='export':QTest.mouseClick(d.export_button,Qt.LeftButton)
    elif route=='feedback':QTest.mouseClick(d._feedback_button,Qt.LeftButton)
    elif route.startswith('done'):d.done(QDialog.Accepted if route=='done-accept' else QDialog.Rejected)
    elif route=='escape':d.activateWindow();QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert lib._note_dirty() and d.isVisible() and not finished and not any(safe)
    assert not d.validation_status.text() and d.archive_path is None
    finish_note(lib);assert not any(safe) and not finished and d.archive_path is None
    QTest.mouseClick(d.cancel_button,Qt.LeftButton);assert finished==[QDialog.Rejected]


def test_feedback_dispatch_still_uses_stock_host_after_reading(qt_test_scope,tmp_path,safe):
    d,*_=show(qt_test_scope,tmp_path);QTest.mouseClick(d._feedback_button,Qt.LeftButton)
    assert len(safe[1])==len(safe[2])==1 and safe[2][0]['origin'] is d
    assert safe[2][0]['modal_workflow']=='Collected feedback archive' and not safe[0]
    assert d.isVisible() and d.archive_path is None


def test_tracking_task_start_failure_keeps_acknowledged_archive(qt_test_scope,tmp_path,monkeypatch,safe):
    d,*_=show(qt_test_scope,tmp_path);work=d._report_work
    def fail_tracking(label,call):
        if label.startswith('Recording export history'):raise RuntimeError('Generated tracking task start refusal')
        return work(label,call)
    monkeypatch.setattr(d,'_report_work',fail_tracking)
    d._export()
    assert d._known_saved and zipfile.is_zipfile(d.archive_path) and d.result()==QDialog.Accepted
    assert 'task start refusal' in d.tracking_warning and not any(safe)


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('phase',['discovery','export','tracking'])
def test_physical_work_keeps_input_guarded_and_known_archive_once(qt_test_scope,library,tmp_path,monkeypatch,safe,theme,phase):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);root,new,_=generated(tmp_path);before=original_bytes(new)
    entered,release=Event(),Event();calls=[];opened=[];errors=[]
    name={'discovery':'discover_feedback_reports','export':'export_feedback_archive','tracking':'_record_archive_exports'}[phase]
    original=getattr(ui,name)
    def held(*args):
        calls.append(args);entered.set()
        if not release.wait(10):raise RuntimeError('Generated physical wait was not released')
        return original(*args)
    monkeypatch.setattr(ui,name,held)
    d=ui.FeedbackArchiveDialog(root);d.destination.setText(str(tmp_path/'delayed.zip'))
    timer=QTimer(d);timer.setInterval(10)
    def during():
        if not entered.is_set():return
        timer.stop()
        try:
            QTest.qWait(1100);assert d._report_busy and d._work_activity.active and 'Elapsed' in d._work_phase.text()
            assert not d.close() and not d.destination.isEnabled();d._export();d._request_feedback()
            assert len(calls)==1 and not any(safe)
            assert d._known_saved==(phase=='tracking')
            if phase!='tracking':assert not d.status.isVisible()
            if phase=='tracking':assert zipfile.is_zipfile(d.archive_path)
            capture(d,theme+'-'+phase,'01_physical_archive_work')
            guide,lib=reading(d,library);lib._reader.close()
            if phase!='discovery':lib.note.setPlainText('Generated note while accepted archive work completes');opened.append((guide,lib))
            else:lib.close();guide.close()
        except BaseException as exc:errors.append(exc)
        finally:release.set()
    timer.timeout.connect(during);timer.start()
    try:
        qt_test_scope.show(d,size=(1000,760))
        wait_for(lambda:d._discovery_loaded and not d._report_busy)
        if phase!='discovery':QTest.mouseClick(d.export_button,Qt.LeftButton)
    finally:release.set();timer.stop()
    assert not errors,errors
    if phase=='discovery':
        assert len(calls)==1 and not d._known_saved;QTest.mouseClick(d.cancel_button,Qt.LeftButton)
    else:
        assert d._known_saved and d.isVisible() and d.export_button.text()=='Finish Saved Archive'
        footer=window_status_footer(d);wait_for(lambda:'Archive saved locally' in footer.context_summary.completeText())
        capture(d,theme+'-'+phase,'02_known_archive_waiting_for_note')
        finished=[];d.finished.connect(finished.append);guide,lib=opened[0];finish_note(lib);lib.close();guide.close()
        QTest.mouseClick(d.export_button,Qt.LeftButton);assert finished==[QDialog.Accepted]
        d._export();d.reject();assert len(calls)==1 and finished==[QDialog.Accepted]
    assert original_bytes(new)==before and not any(safe)


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('fault',[OSError,RuntimeError])
def test_tracking_failure_keeps_known_archive_and_warning(qt_test_scope,library,tmp_path,monkeypatch,safe,theme,fault):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,root,new,_=show(qt_test_scope,tmp_path);before=original_bytes(new)
    calls=[];write=ui.export_feedback_archive
    def exported(*a):
        calls.append(a);result=write(*a)
        # Open real reading controls during accepted work;its note guards Finish.
        return result
    monkeypatch.setattr(ui,'export_feedback_archive',exported)
    monkeypatch.setattr(ui,'record_report_export',lambda *a,**k:(_ for _ in ()).throw(fault('Generated export history refusal')))
    original=ui._record_archive_exports;opened=[]
    def note_when_known():
        if not d._known_saved or not d._report_busy:return
        timer.stop();guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Generated archive tracking note');opened.append((guide,lib))
    # Hold tracking long enough for visible reading,without replaying any write.
    entered,release=Event(),Event()
    def held(*a):entered.set();assert release.wait(10);return original(*a)
    monkeypatch.setattr(ui,'_record_archive_exports',held)
    timer=QTimer(d);timer.setInterval(10)
    def drive():
        if entered.is_set():
            try:note_when_known()
            finally:release.set()
    timer.timeout.connect(drive);timer.start()
    try:QTest.mouseClick(d.export_button,Qt.LeftButton)
    finally:release.set();timer.stop()
    assert opened and d._known_saved and zipfile.is_zipfile(d.archive_path) and d.tracking_warning
    footer=window_status_footer(d);wait_for(lambda:'Export history failed' in footer.context_summary.completeText())
    QTest.mouseClick(footer.details_button,Qt.LeftButton)
    wait_for(lambda:d.status.isVisible());assert 'Generated export history refusal' in d.status.text()
    capture(d,theme+'-'+fault.__name__,'01_known_archive_tracking_warning')
    guide,lib=opened[0];finish_note(lib);lib.close();guide.close();QTest.mouseClick(d.cancel_button,Qt.LeftButton)
    assert d.result()==QDialog.Accepted and len(calls)==1 and original_bytes(new)==before and not any(safe)


@pytest.mark.parametrize('theme',['dark','light'])
def test_unavailable_metadata_requires_deliberate_retry_and_empty_state(qt_test_scope,tmp_path,monkeypatch,safe,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);root=tmp_path/'empty-feedback';original=ui.discover_feedback_reports;calls=[]
    def fail(*a):calls.append(a);raise OSError('Generated report metadata unavailable')
    monkeypatch.setattr(ui,'discover_feedback_reports',fail);d=qt_test_scope.show(ui.FeedbackArchiveDialog(root),size=(1000,760))
    wait_for(lambda:d.retry_button.isVisible() and not d._report_busy)
    assert not d._discovery_loaded and not d.export_button.isEnabled();capture(d,theme+'-retry','01_metadata_unavailable')
    monkeypatch.setattr(ui,'discover_feedback_reports',original);assert len(calls)==1 and not d._discovery_loaded
    QTest.mouseClick(d.retry_button,Qt.LeftButton);assert d._discovery_loaded and not d._selected() and not d.export_button.isEnabled()
    capture(d,theme+'-retry','02_empty_report_scope');QTest.mouseClick(d.cancel_button,Qt.LeftButton);assert not any(safe)


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('reason',['tampered','destination'])
def test_export_refusal_preserves_review_and_explicit_retry(qt_test_scope,tmp_path,safe,theme,reason):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,root,new,_=show(qt_test_scope,tmp_path);before=(new/'report.md').read_bytes()
    if reason=='tampered':(new/'report.md').write_bytes(b'Generated changed review')
    else:d.destination.setText(str(new/'report.md'))
    QTest.mouseClick(d.export_button,Qt.LeftButton)
    assert not d._known_saved and d.archive_path is None and d.destination.isEnabled() and d._selected()
    assert 'could not be confirmed' in d.status.text();capture(d,theme+'-'+reason,'01_archive_refusal_retains_review')
    if reason=='tampered':(new/'report.md').write_bytes(before)
    else:assert (new/'report.md').read_bytes()==before
    d.destination.setText(str(tmp_path/'corrected.zip'));QTest.mouseClick(d.export_button,Qt.LeftButton)
    assert d._known_saved and zipfile.is_zipfile(d.archive_path) and (new/'report.md').read_bytes()==before and not any(safe)


def test_failed_note_and_physical_search_return_require_retry(qt_test_scope,library,tmp_path,monkeypatch,safe):
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    d,*_=show(qt_test_scope,tmp_path);guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Generated archive note')
    original=library[0].save_note;monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('Generated note save refusal')))
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);QTest.mouseClick(d.export_button,Qt.LeftButton)
    assert lib._note_dirty() and d.archive_path is None
    monkeypatch.setattr(library[0],'save_note',original);finish_note(lib);lib.close()
    entered,release=Event(),Event();topics=help_guide_topics([('synthetic:archive','Generated archive','## Archive\n\nReview.','synthetic:B1')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated physical search return')
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'Archive');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        QTest.mouseClick(d.export_button,Qt.LeftButton);assert d.archive_path is None
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert d.archive_path is None
        QTest.mouseClick(d.export_button,Qt.LeftButton);assert d._known_saved and not any(safe)
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
