"""F12 original appearance controls and verified profile over generated data."""
import ast,json,sys,traceback
from pathlib import Path
from types import MethodType
import pytest
from PySide6.QtCore import QTimer,QSize,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QPushButton,QScrollArea
from test_learning_tag_basic_controls_ui import basics,activate
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_identity_return_ui import retained_source
from test_learning_tag_details_factory_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def appearance(basics,monkeypatch):
    from qt_app.tag_appearance_editor import TagColorWorkspaceDialog
    o=basics;p=o.p;e=p.tag_appearance_editor;o.qt_errors=[]
    monkeypatch.setattr(sys,'excepthook',lambda kind,value,tb:o.qt_errors.append(''.join(traceback.format_exception(kind,value,tb))))
    # Original panel is built before the existing fixture adopts its generated
    # canonical Tags. Bind the same authority to its unchanged appearance actor.
    e.tags=p.tags;e.categories=p.categories
    assert e.store.path.name=='synthetic-appearance.json'
    payload=e.store.snapshot();payload['future_top']={'retain':True}
    payload['tags'][o.selected.id]={'border':'#224466','future_channel':'retain'}
    payload['categories'][o.selected.category]={'accent':'#6688AA','future_channel':'retain'}
    e.store.save(payload);e.refresh_context(tag_id=o.selected.id)
    ns=p._prepare_tag_save.__func__.__globals__
    ns.update(TagColorWorkspaceDialog=TagColorWorkspaceDialog,QApplication=QApplication,QSize=QSize)
    owner=next(n for n in ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes()).body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    for name in ['_open_tag_color_workspace','_discard_unsaved_tag_changes']:
        node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'original-f12-method','exec'),ns);setattr(p,name,MethodType(ns[name],p))
    o.profile=e.store;o.tag_before=o.live.path.read_bytes();o.scope.app.processEvents()
    yield o
    assert not o.qt_errors,o.qt_errors
    assert o.live.path.read_bytes()==o.tag_before and not o.pool.tasks
    retained_source(o)


def button(dialog,label):return next(b for b in dialog.findChildren(QPushButton) if b.text()==label and b.isVisible())


def show_colors(o,d):
    p=o.p;bar=p.tag_editor_tabs.tabBar();index=p.tag_appearance_tab_index
    QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(index).center())
    assert p.tag_editor_tabs.currentIndex()==index
    e=p.tag_appearance_editor;assert e.allowed_scopes==('tag',) and e.scope.currentData()=='tag'
    return e


def edit_color(o,e,channel,value):
    control=e.controls[channel]
    for scroll in e.window().findChildren(QScrollArea):
        if scroll.widget() is o.p.tag_editor_panel:scroll.ensureWidgetVisible(control)
    if control.mode.currentData()!='color':activate(o,control.mode,'color')
    control.color.setFocus();o.scope.app.processEvents()
    control.color.selectAll();QTest.keyClicks(control.color,value);QTest.keyClick(control.color,Qt.Key_Tab)
    o.scope.settle(2)  # The owner is still visible; finish its field event.


def read(o):return json.loads(o.profile.path.read_bytes())


def preserved(o):
    payload=read(o);assert payload['future_top']=={'retain':True}
    assert payload['tags'][o.selected.id]['future_channel']=='retain'
    assert payload['categories'][o.selected.category]['future_channel']=='retain'
    manifests=list((o.profile.path.parent/'backups/tag-appearance').glob('*/recovery.json'))
    assert manifests and all(json.loads(p.read_bytes())['status']=='complete' for p in manifests)
    assert o.live.path.read_bytes()==o.tag_before and not o.pool.tasks
    retained_source(o)


def modal(o,operation):
    p=o.p;errors=[];receipts=[];watch=QTimer(p);watch.setSingleShot(True)
    def timeout():
        errors.append('F12 modal deadline')
        for d in QApplication.topLevelWidgets():
            if isinstance(d,QDialog) and d.isVisible():QDialog.done(d,QDialog.Rejected)
    def drive():
        d=p._active_tag_editor_dialog;d.finished.connect(lambda result:receipts.append(int(result)))
        try:
            d.resize(1100,880);show_colors(o,d)
            p.tag_notes.setPlainText('Pending F12 Tag draft');p._tag_save_timer.stop();p._tag_save_pending=True
            operation(d)
            for reader in d.findChildren(Reading):reader.refuse=False;reader.close()
            button(d,'Discard Tag Draft').click()
            assert p.tag_notes.toPlainText()!='Pending F12 Tag draft'
            button(d,'Close').click()  # Return before any platform pumping.
        except BaseException:errors.append(traceback.format_exc(limit=8));QDialog.done(d,QDialog.Rejected)
    watch.timeout.connect(timeout);QTimer.singleShot(0,drive);watch.start(15000)
    try:p._open_tag_details(o.selected.id,o.source)
    finally:watch.stop()
    assert not errors,errors
    assert receipts==[int(QDialog.Accepted)]
    assert not o.qt_errors,o.qt_errors


def shared(o,operation):
    from qt_app.tag_appearance_editor import TagColorWorkspaceDialog
    errors=[];opened=[]
    def drive():
        d=QApplication.activeModalWidget()
        try:
            assert isinstance(d,TagColorWorkspaceDialog);opened.append(d)
            assert d.editor.allowed_scopes==('category','rules')
            operation(d)
            for reader in d.findChildren(Reading):reader.refuse=False;reader.close()
            button(d,'Close').click()
        except BaseException:errors.append(traceback.format_exc(limit=8));QDialog.done(d,QDialog.Rejected)
    QTimer.singleShot(0,drive);o.p.tag_appearance_editor.manage_global_button.click()
    assert not errors and len(opened)==1,errors


@pytest.mark.parametrize('theme',['light','dark'])
def test_inline_profile_save_survives_tag_discard(appearance,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=appearance;apply_theme(o.scope.app,theme)
    def drive(d):
        e=o.p.tag_appearance_editor;edit_color(o,e,'border','#446688')
        assert read(o)['tags'][o.selected.id]['border']=='#446688' and 'Saved' in e.status.text(),dict(status=e.status.text(),notice=str(getattr(d,'_collectigen_learning_notice',None)),field=e.controls['border'].color.text(),focus=e.controls['border'].color.hasFocus())
        assert o.p.tag_notes.toPlainText()=='Pending F12 Tag draft'
        capture(d,theme+'-inline','00_saved_independent_profile');preserved(o)
    modal(o,drive)
    assert read(o)['tags'][o.selected.id]['border']=='#446688';preserved(o)


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_shared_category_and_rules_workflow(appearance,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=appearance;apply_theme(o.scope.app,theme)
    def drive(parent):
        def global_drive(d):
            e=d.editor;assert e.scope.currentData()=='category'
            edit_color(o,e,'accent','#336699')
            assert read(o)['categories'][o.selected.category]['accent']=='#336699'
            capture(d,theme+'-shared','00_saved_category')
            activate(o,e.scope,'rules');e.add_rule.click();assert e.rule_list.count()==1
            edit_color(o,e,'border','#667788')
            assert read(o)['rules'][0]['style']['border']=='#667788'
            capture(d,theme+'-shared','01_saved_rule');preserved(o)
        shared(o,global_drive)
        assert o.p.tag_notes.toPlainText()=='Pending F12 Tag draft'
    modal(o,drive)
    assert read(o)['rules'][0]['style']['border']=='#667788';preserved(o)


@pytest.mark.parametrize('scope',['inline','global'])
def test_reading_refusal_keeps_profile_and_never_replays(appearance,scope):
    o=appearance
    def check(d,e,channel):
        before=o.profile.path.read_bytes();reader=Reading(d)
        edit_color(o,e,channel,'#446688')
        assert o.profile.path.read_bytes()==before and e._pending_candidate is None
        reader.refuse=False;reader.close();assert o.profile.path.read_bytes()==before
        d.activateWindow();QTest.mouseClick(e.controls[channel].color,Qt.LeftButton)
        edit_color(o,e,channel,'#446688')
        changed=o.profile.path.read_bytes()!=before
        assert changed and 'Saved' in e.status.text(),dict(status=e.status.text(),notice=str(getattr(d,'_collectigen_learning_notice',None)),field=e.controls[channel].color.text(),focus=e.controls[channel].color.hasFocus())
    def drive(d):
        if scope=='inline':check(d,o.p.tag_appearance_editor,'border')
        else:shared(o,lambda child:check(child,child.editor,'accent'))
    modal(o,drive);preserved(o)


@pytest.mark.parametrize('failure',['stale','malformed','invalid'])
def test_profile_refusal_preserves_bytes_and_pending_tag(appearance,failure,guided_source_font):
    o=appearance
    def drive(d):
        e=o.p.tag_appearance_editor
        if failure=='stale':o.profile.path.write_bytes(o.profile.path.read_bytes()+b'\n')
        elif failure=='malformed':o.profile.path.write_bytes(b'{malformed synthetic profile');o.profile.load()
        before=o.profile.path.read_bytes();edit_color(o,e,'border','invalid' if failure=='invalid' else '#446688')
        assert o.profile.path.read_bytes()==before and o.p.tag_notes.toPlainText()=='Pending F12 Tag draft'
        if failure=='invalid':assert e.validation_status.isVisible() and e._pending_candidate is None
        else:assert 'Not saved' in e.status.text() and e._pending_candidate is not None and e.retry.isVisible()
        capture(d,'refusal-'+failure,'00_preserved_after_refusal')
    modal(o,drive)


def test_shared_entry_refuses_before_opening_and_never_replays(appearance):
    o=appearance
    def drive(d):
        before=o.profile.path.read_bytes();reader=Reading(d)
        o.p.tag_appearance_editor.manage_global_button.click()
        assert QApplication.activeModalWidget() is d and o.profile.path.read_bytes()==before
        reader.refuse=False;reader.close()
        assert QApplication.activeModalWidget() is d and o.profile.path.read_bytes()==before
    modal(o,drive)


@pytest.mark.parametrize('drift',['source','choice'])
def test_reading_time_drift_refuses_profile_commit(appearance,monkeypatch,drift):
    from qt_app import learning_help_search
    o=appearance
    def drive(d):
        e=o.p.tag_appearance_editor;before=o.profile.path.read_bytes();reader=Reading(d)
        def changed(owner):
            reader.refuse=False;reader.close()
            if drift=='source':e.tag_id='changed-synthetic-target'
            else:e.controls['border'].color.setText('#778899')
            return True
        with monkeypatch.context() as patch:
            patch.setattr(learning_help_search,'close_learning_libraries',changed)
            edit_color(o,e,'border','#446688')
        assert o.profile.path.read_bytes()==before and e._pending_candidate is None
    modal(o,drive);preserved(o)
