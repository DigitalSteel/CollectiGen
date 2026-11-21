"""Generated checklist notices and signal receivers; no store, Root or Dataset."""
from types import SimpleNamespace as NS
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox,QPushButton,QLabel,QScrollArea
from shiboken6 import isValid
from core.downstream_updates import IdentityCleanupNotice,ProjectionUpdateNotice
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


def forbid_store(monkeypatch):
    from core.downstream_updates import DownstreamUpdateStore
    def forbidden(*a,**k):raise AssertionError('Actual reminder store forbidden in G41A')
    monkeypatch.setattr(DownstreamUpdateStore,'__init__',forbidden)


@pytest.fixture(autouse=True)
def no_store(monkeypatch):forbid_store(monkeypatch)


def notices(count=12):
    return (IdentityCleanupNotice(active=True,recovery_available=True,stable_ids=('generated-blue',),source_names=('generated old blue',),change_labels=('Generated identity change',),audit_state='audited',remaining_count=3,held_count=1),
            ProjectionUpdateNotice(active=True,affected_tag_ids=('generated-blue',),changed_category_ids=('generated-category',),captions_pending=True,metadata_pending=True,organization_pending=True,cached_affected_image_count=count,change_labels=('Generated output-order change',),updated_at='generated-revision'))


def make(scope):
    from qt_app.downstream_review_dialog import DownstreamReviewDialog
    identity,projection=notices();d=DownstreamReviewDialog(identity,projection);scope.show(d,size=(940,780));events=[];d.requested.connect(lambda t,s:events.append(('review',t,s)));d.dismissal_requested.connect(lambda t,r:events.append(('dismiss',t,r)));return NS(d=d,scope=scope,identity=identity,projection=projection,events=events)


@pytest.fixture
def owner(qt_test_scope):
    o=make(qt_test_scope);yield o
    if isValid(o.d):
        for c in o.d.findChildren(Reading):c.refuse=False;c.close()
        o.d._settle_learning_reading();o.d.close()


class Reading(QDialog):
    def __init__(self,parent,marker):super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.show()
    def closeEvent(self,e):
        if self.refuse:e.ignore()
        else:super().closeEvent(e)


def state(d):return (d.summary.text(),tuple(d.actions),tuple(d.dismiss_actions),tuple(x.text() for x in d.body.findChildren(QLabel)))


def click_row(d,button):
    scroll=d.findChild(QScrollArea);bar=scroll.verticalScrollBar();bar.setFocus();QApplication.processEvents();QTest.keyClick(bar,Qt.Key_End);QApplication.processEvents();QTest.keyClick(bar,Qt.Key_End)
    assert scroll.viewport().rect().contains(button.mapTo(scroll.viewport(),button.rect().center()))
    QTest.mouseClick(button,Qt.LeftButton)


def test_exact_related_updates_topic_and_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());t=next(t for t in c['topics'] if t['topic_id']=='learning:related-updates')
    assert t['body']==SECTION_HELP['related-updates'] and LEARNING_CONTEXT_TOPICS['related-updates']==t['topic_id']
    assert set(t['links'])<={x['topic_id'] for x in c['topics']}
    for phrase in ['different authorities','unknown count is not zero','does not update files','exact saved reminder revision','not an immediate restore','does not replay']:assert phrase in t['body']


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_checklist_f1_library_find_return(owner,library,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d;before=state(d);assert len(d.findChildren(QShortcut))==1
    capture(d,theme+'-related-guide','01_pending_checklist')
    bar=d.findChild(QScrollArea).verticalScrollBar();bar.setFocus();owner.scope.app.processEvents();QTest.keyClick(bar,Qt.Key_End);owner.scope.app.processEvents();QTest.keyClick(bar,Qt.Key_End);assert bar.value()==bar.maximum();capture(d,theme+'-related-guide','01b_bottom_recovery_and_actions');QTest.keyClick(bar,Qt.Key_Home)
    d.activateWindow();d.actions['identity'].setFocus();wait_for(d.actions['identity'].hasFocus);QTest.keyClick(d.actions['identity'],Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None);g=d.help_button._help_dialog;capture(g,theme+'-related-guide','02_exact_guide')
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton);wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None);l=library[1][-1];assert l._context=='related-updates';r=l._reader
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'does not update files');QTest.keyClick(r.find_text,Qt.Key_Return);assert 'Match ' in r.find_status.text();capture(r,theme+'-related-guide','03_find_dismissal_boundary');QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);l.close();g.close();assert state(d)==before and not owner.events;capture(d,theme+'-related-guide','04_unchanged_return')


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['identity','captions','metadata','organization','identity_recovery','dismiss_captions','dismiss_metadata','dismiss_organization','done','close','escape'])
def test_reading_refuses_every_handoff_and_result(owner,marker,route):
    d=owner.d;before=state(d);c=Reading(d,marker);finished=[];d.finished.connect(finished.append)
    def act():
        if route.startswith('dismiss_'):click_row(d,d.dismiss_actions[route.removeprefix('dismiss_')])
        elif route=='done':d.done(QDialog.Rejected)
        elif route=='close':d.close()
        elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
        else:click_row(d,d.actions[route])
    act();assert not owner.events and not finished and d.isVisible() and c.isVisible()
    c.refuse=False;c.close();QTest.qWait(25);assert not owner.events and not finished and state(d)==before
    act()
    if route in ['done','close','escape']:assert finished==[QDialog.Rejected]
    elif route.startswith('dismiss_'):assert owner.events==[('dismiss',route.removeprefix('dismiss_'),'generated-revision')]
    else:
        target,scope=owner.events[0][1:];assert target==route
        expected=owner.projection.handoff_scope(route) if route in owner.projection.pending_targets else owner.identity.handoff_scope()|{'start_audit':route=='identity'}
        assert owner.events==[('review',route,expected)]


@pytest.mark.parametrize('theme',['dark','light'])
def test_real_note_refusal_then_explicit_dismissal(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d;g,l=reading(d,library);l._reader.close();l.note.setPlainText('Generated reminder reading note');monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);capture(l,theme+'-related-note','01_unsaved_note');click_row(d,d.dismiss_actions['metadata']);assert not owner.events and d.isVisible()
    QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None and not l._note_dirty());l.close();g.close();QTest.qWait(25);assert not owner.events
    def receipt(target,revision):
        assert (target,revision)==('metadata','generated-revision');d.refresh(owner.identity,ProjectionUpdateNotice(captions_pending=True,organization_pending=True,updated_at=revision));d.summary.setText('Generated receiver retired only the Metadata reminder; no files updated.')
    d.dismissal_requested.connect(receipt);click_row(d,d.dismiss_actions['metadata']);assert owner.events==[('dismiss','metadata','generated-revision')] and 'metadata' not in d.actions;capture(d,theme+'-related-note','02_fake_receiver_completion')


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_search_refuses_recovery_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    apply_theme(owner.scope.app,theme,False);d=owner.d;monkeypatch.setattr(helper,'bundled_help_topics',lambda:help_guide_topics([('generated:related','Generated reminder','## Review\n\nScope.','synthetic:G41A')]));entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated cancellation')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog;QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'reminder');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100);assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();capture(search,theme+'-related-search','01_delayed_search');click_row(d,d.actions['identity_recovery']);assert not owner.events;release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(25);assert not owner.events;g.close();click_row(d,d.actions['identity_recovery']);assert len(owner.events)==1 and owner.events[0][2]['start_audit'] is False;capture(d,theme+'-related-search','02_explicit_recovery_request')
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('theme',['dark','light'])
def test_counts_empty_recovery_and_refresh(owner,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d
    assert list(d.actions)==['identity','captions','metadata','organization','identity_recovery'] and list(d.dismiss_actions)==['captions','metadata','organization']
    for count,phrase in [(None,'not known yet'),(0,'No matching images'),(12000,'12,000 matching images')]:
        identity,projection=notices(count);d.refresh(identity,projection);owner.scope.app.processEvents();assert any(phrase in x.text() for x in d.findChildren(QLabel))
        if count is None:capture(d,theme+'-related-advanced','01_unknown_count_and_recovery')
        if count==0:capture(d,theme+'-related-advanced','02_zero_is_not_current')
    d.refresh(IdentityCleanupNotice(recovery_available=True),ProjectionUpdateNotice());owner.scope.app.processEvents();assert d.summary.text()=='No saved update reminders remain.' and list(d.actions)==['identity_recovery'] and not d.dismiss_actions;capture(d,theme+'-related-advanced','03_recovery_only')
    d.refresh(IdentityCleanupNotice(),ProjectionUpdateNotice());owner.scope.app.processEvents();assert not d.actions and not d.intro.isVisible();capture(d,theme+'-related-advanced','04_no_reminders');assert not owner.events


def test_plain_guide_settles_before_signal_and_done(owner):
    d=owner.d;QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog;click_row(d,d.actions['captions']);assert len(owner.events)==1 and (not isValid(g) or not g.isVisible());QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog;d.done(QDialog.Rejected);assert not d.isVisible() and (not isValid(g) or not g.isVisible())
