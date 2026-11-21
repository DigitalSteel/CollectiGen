"""Original Other Names controls/review and canonical save; synthetic stores only."""
import ast,traceback
from pathlib import Path
from types import MethodType,SimpleNamespace as NS
import pytest
from PySide6.QtCore import QTimer,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QMessageBox,QPushButton
from qt_app.tag_alias_preflight_dialog import TagAliasPreflightDialog
from test_learning_tag_basic_controls_ui import basics
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_details_factory_ui import Reading
from test_learning_focused_help_ui import capture,wait_for
from test_learning_guided_review_completion_ui import guided_source_font
from test_learning_tag_identity_return_ui import retained_source
from test_tag_creation_performance import _finish_tag_save

ROOT=Path(__file__).resolve().parents[1]
ALIAS='Reviewed other spelling'


@pytest.fixture
def aliases(basics,monkeypatch):
    from core import TagAliasProposal
    o=basics;p=o.p;o.reviews=[];o.review_errors=[];o.context_trace=[]
    # Every synthetic nested review has a bounded cleanup; a failed driver
    # cannot strand later cases in its dialog event loop.
    watchdog=QTimer(p);watchdog.setSingleShot(True)
    def timed_out():
        o.review_errors.append('Synthetic decision driver timed out')
        for d in QApplication.topLevelWidgets():
            if isinstance(d,QDialog) and d.isVisible():QDialog.done(d,QDialog.Rejected)
    watchdog.timeout.connect(timed_out);watchdog.start(12000)
    ns=p._prepare_tag_save.__func__.__globals__;ns.update(TagAliasProposal=TagAliasProposal,TagAliasPreflightDialog=TagAliasPreflightDialog,QTimer=QTimer,QDialog=QDialog)
    owner=next(n for n in ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes()).body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    for name in ('_confirm_alias_additions','_review_tag_alias_removal','_tag_aliases'):
        n=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[n],type_ignores=[]),'original-alias-decision','exec'),ns)
        setattr(p,name,MethodType(ns[name],p))
    original_settle=p._settle_tag_editor_action
    def observed_settle(*,expected_context=None):
        now=p._tag_learning_context()
        result=original_settle(expected_context=expected_context)
        if not result:
            differences=[] if expected_context is None else [(i,str(a)[:180],str(b)[:180]) for i,(a,b) in enumerate(zip(expected_context,now)) if a!=b]
            if expected_context is not None and expected_context[-1]!=now[-1]:
                before={a[0]:a[1:] for a in expected_context[-1]};after={a[0]:a[1:] for a in now[-1]}
                differences=[(key,str(before.get(key))[:150],str(after.get(key))[:150]) for key in before.keys()|after.keys() if before.get(key)!=after.get(key)]
            o.context_trace.append(dict(expected=expected_context is not None,differences=differences,active_modal=type(QApplication.activeModalWidget()).__name__))
        return result
    p._settle_tag_editor_action=observed_settle
    p.tag_aliases.set_remove_guard(p._review_tag_alias_removal)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    o.relationship_before=p._tag_alias_service.workspace.user_store.path.read_bytes()
    o.other_before={k:r.to_dict() for k,r in o.live.tags.items() if k!=o.selected.id}
    o.initial_aliases=p._tag_alias_service.effective_for_tag(o.selected.id).aliases
    assert o.initial_aliases
    try:yield o
    finally:watchdog.stop();watchdog.deleteLater()


def names_tab(o):
    p=o.p;i=next(i for i in range(p.tag_editor_tabs.count()) if p.tag_editor_tabs.tabText(i)=='Relationships')
    QTest.mouseClick(p.tag_editor_tabs.tabBar(),Qt.LeftButton,pos=p.tag_editor_tabs.tabBar().tabRect(i).center());o.scope.app.processEvents()
    QTest.mouseClick(p.tag_relationship_tasks,Qt.LeftButton,pos=p.tag_relationship_tasks.tabRect(0).center());o.scope.app.processEvents()


def add(o,value=ALIAS,decision=None):
    names_tab(o);e=o.p.tag_aliases.input;e.setFocus();QTest.keyClicks(e,value)
    if decision is not None:review(o,**decision)
    o.p.tag_aliases.add_button.click();o.scope.app.processEvents()


def review(o,*,accept=True,blocked=False,reading=False):
    def decide():
        d=QApplication.activeModalWidget()
        try:
            assert isinstance(d,TagAliasPreflightDialog)
            assert d.continue_button.isEnabled()!=blocked
            assert d.plan.action in ('attach','remove')
            o.reviews.append((d.plan.action,tuple(e.status for e in d.plan.entries)))
            if getattr(o,'theme',None):capture(d,o.theme+'-other-names','01_preflight')
            if reading:
                r=Reading(d)
                try:
                    d.continue_button.click();assert d.isVisible() and d.choice=='cancel'
                    assert len(o.pool.tasks)==0
                    r.refuse=False;r.close();o.scope.app.processEvents()
                    assert d.isVisible() and d.choice=='cancel'
                finally:r.refuse=False;r.close()
            if accept:d.continue_button.click()
            else:d.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel).click()
        except BaseException:
            o.review_errors.append(traceback.format_exc(limit=4))
            if isinstance(d,TagAliasPreflightDialog):QDialog.done(d,QDialog.Rejected)
    QTimer.singleShot(0,decide)


def finish(o,*,removed=None):
    from core import tag_record_save as backend
    assert not o.review_errors,o.review_errors
    assert len(o.pool.tasks)==1,(o.p.tag_save_status.text(),o.context_trace)
    o.pool.tasks[0].run();_finish_tag_save(o.p)
    assert o.p._tag_save_outcome is True and 'needs attention' not in o.p.tag_save_status.text(),o.p.tag_save_status.text()
    assert o.request.mode=='aliases' and o.p.current_tag_id==o.selected.id
    disk,services=backend.load_tag_save_authority(o.live.path,o.request.authorities,rule_pair_admission=o.live.rule_pair_admission)
    record=disk.tags[o.selected.id]
    assert record.display==o.selected.display and record.to_dict()['future_record']==o.selected.to_dict()['future_record']
    assert {k:r.to_dict() for k,r in disk.tags.items() if k!=o.selected.id}==o.other_before
    resolver=services['tag_alias_service']
    if removed:
        assert o.selected.id not in resolver.resolve(removed).owner_ids
        assert removed not in o.p.tag_aliases.values()
        assert o.reviews==[('remove',('ready_remove',))]
    else:
        assert resolver.resolve(ALIAS).owner_ids==(record.id,)
        assert ALIAS in o.p.tag_aliases.values(),tuple(o.p.tag_aliases.values())
        assert o.reviews==[('attach',('ready',))]
    assert len(o.backend_results)==len(o.finishes)==len(o.source._source_refresh_calls)==1
    assert len(o.classifications)==1 and o.classifications[0].change_kind=='tag_aliases'
    assert o.p.tag_model.stable_id(o.p.tag_list.currentIndex())==o.selected.id
    retained_source(o)


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_modal_other_name_review_save_and_close(aliases,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=aliases;p=o.p;o.theme=theme;apply_theme(o.scope.app,theme);errors=[];dialogs=[]
    def drive():
        d=p._active_tag_editor_dialog;dialogs.append(d)
        try:
            d.resize(980,650);d.show();add(o)
            assert len(o.pool.tasks)==0 and o.live.path.read_bytes()==o.initial
            capture(d,theme+'-other-names','00_pending_alias')
            review(o);next(b for b in d.findChildren(QPushButton) if b.text()=='Save Tag' and b.isVisible()).click()
            finish(o)
            from qt_app.components import window_status_footer
            assert p.tag_save_status.text().startswith('Tag saved.'),p.tag_save_status.text()
            try:wait_for(lambda:'Tag saved.' in window_status_footer(d).context_summary.completeText())
            except AssertionError:raise AssertionError((p.tag_save_status.text(),window_status_footer(d).context_summary.completeText(),window_status_footer(d).notice.completeText()))
            capture(d,theme+'-other-names','02_saved_alias')
            next(b for b in d.findChildren(QPushButton) if b.text()=='Close' and b.isVisible()).click()
        except BaseException:
            errors.append(traceback.format_exc(limit=4));QDialog.done(d,QDialog.Rejected)
    timer=QTimer(p);timer.setSingleShot(True);timer.timeout.connect(lambda:QDialog.done(p._active_tag_editor_dialog,QDialog.Rejected) if p._active_tag_editor_dialog is not None else None);timer.start(15000);QTimer.singleShot(0,drive)
    try:p._open_tag_details(o.selected.id,o.source)
    finally:timer.stop();timer.deleteLater()
    assert not errors,errors
    assert dialogs[0].result()==QDialog.Accepted
    retained_source(o)


@pytest.mark.parametrize('reading',[False,True])
def test_original_persistent_alias_review_requires_fresh_decision(aliases,reading):
    o=aliases;add(o,decision=dict(reading=reading));finish(o)


@pytest.mark.parametrize('collision',[False,True])
def test_original_cancelled_or_owned_alias_keeps_proposal_without_write(aliases,collision):
    o=aliases;value=next(r.display for r in o.live.tags.values() if r.id!=o.selected.id) if collision else ALIAS
    add(o,value,decision=dict(accept=False,blocked=collision))
    assert not o.review_errors,o.review_errors
    assert len(o.reviews)==1 and len(o.pool.tasks)==0 and not o.backend_results
    assert o.live.path.read_bytes()==o.initial
    assert o.p._tag_alias_service.workspace.user_store.path.read_bytes()==o.relationship_before
    assert value in o.p.tag_aliases.values() and o.p._tag_save_pending
    retained_source(o)


@pytest.mark.parametrize('known_empty',[False,True])
def test_original_alias_remove_guard_distinguishes_unknown_from_empty(aliases,known_empty):
    o=aliases;names_tab(o);name=o.initial_aliases[0]
    if known_empty:
        # Explicit synthetic cached evidence, no filesystem/catalog reader.
        o.p.state.dataset.index=NS(all_records=lambda:(),evidence_snapshot_token=lambda:('synthetic-empty',1,0),query_evidence_groups=lambda *a,**kw:((),{}))
    review(o,accept=known_empty,blocked=not known_empty)
    button=next(b for b in o.p.tag_aliases.findChildren(QPushButton) if b.accessibleName()==f'Remove alias {name}')
    button.click();o.scope.app.processEvents()
    if known_empty:finish(o,removed=name)
    else:
        assert not o.review_errors and o.reviews==[('remove',('impact_unavailable',))],o.review_errors
        assert name in o.p.tag_aliases.values() and len(o.pool.tasks)==0
        assert o.live.path.read_bytes()==o.initial
        assert o.p._tag_alias_service.workspace.user_store.path.read_bytes()==o.relationship_before
        retained_source(o)


@pytest.mark.parametrize('ingress',['add','enter','focus'])
def test_free_text_completion_is_stable_before_nested_review(aliases,ingress):
    from qt_app.tag_relationship_editor import TokenChipEditor
    from PySide6.QtWidgets import QLineEdit,QVBoxLayout,QWidget
    o=aliases;root=QWidget();layout=QVBoxLayout(root);editor=TokenChipEditor(kind='alias',allow_text=True);other=QLineEdit();layout.addWidget(editor);layout.addWidget(other);events=[]
    def changed(values):
        before=editor.input.text();d=QDialog(root);QTimer.singleShot(0,d.accept);d.exec()
        events.append((tuple(values),before,editor.input.text()))
    editor.changed.connect(changed);root.show();o.scope.app.processEvents()
    try:
        editor.input.setFocus();QTest.keyClicks(editor.input,ALIAS)
        if ingress=='add':editor.add_button.click()
        elif ingress=='enter':QTest.keyClick(editor.input,Qt.Key_Return)
        else:QTest.mouseClick(other,Qt.LeftButton)
        o.scope.app.processEvents()
        assert events==[((ALIAS,),'','')],events
        assert editor.values()==(ALIAS,) and not o.pool.tasks
    finally:root.close();root.deleteLater();o.scope.app.processEvents()
