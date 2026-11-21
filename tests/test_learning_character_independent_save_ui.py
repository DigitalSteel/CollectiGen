"""F08 original embedded editor + typed bundle saves; generated authorities only."""
import ast,json,traceback
from pathlib import Path
from types import MethodType
import pytest
from PySide6.QtCore import QTimer,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton,QScrollArea,QTreeWidgetItem
from test_learning_tag_basic_controls_ui import basics
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_focused_help_ui import capture,wait_for
from test_learning_guided_review_completion_ui import guided_source_font
from test_learning_tag_identity_return_ui import retained_source
from test_learning_tag_details_factory_ui import Reading

ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture
def character_flow(basics,tmp_path,monkeypatch,request):
    from core import CharacterDatabase,CharacterRecordEditService
    from qt_app import character_record_editor as module
    o=basics;p=o.p;o.kind=getattr(request,'param','character');o.character_tasks=[];o.character_results=[]
    directory=tmp_path/'typed-f08'/'knowledge';assert directory.resolve().is_relative_to(tmp_path.resolve())
    database=CharacterDatabase(directory,recover_interrupted=False)
    link={'tag_id':o.selected.id,'status':'reviewed','basis':'manual_review'}
    if o.kind=='series':record=database.add_series(o.selected.display,knowledge_tag=link)
    elif o.kind=='character':record=database.add_character(o.selected.display,identity_type='canonical',creator='Original creator',knowledge_tag=link)
    else:record=database.add_outfit(o.selected.display,notes='Original outfit notes',knowledge_tag=link)
    database.save();o.character_id=record.id;o.character_database=database
    assert database.default_relationship_path.resolve().is_relative_to(tmp_path.resolve())
    o.character_before=database._file_snapshot();p.characters=database
    p._character_editor_factory=module.CharacterRecordEditorDialog;p.tag_identity_inline_editor=None;p._tag_identity_inline_key=None
    monkeypatch.setattr(module,'start_qt_delivery_task',lambda pool,task:o.character_tasks.append(task))
    tree=ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes());owner=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage');ns=p._prepare_tag_save.__func__.__globals__
    ns.update(CharacterRecordEditService=CharacterRecordEditService,CharacterRecordEditorDialog=module.CharacterRecordEditorDialog,QTreeWidgetItem=QTreeWidgetItem,Qt=Qt)
    o.warnings=[];monkeypatch.setattr(ns['QMessageBox'],'warning',lambda *args:o.warnings.append(args[1:]) or None)
    names=['_refresh_tag_identity','_set_tag_identity_inline_editor','_inline_character_record_saved','_flush_inline_character_editor','_character_source_tag_label','_character_identity_tag_label','_character_outfit_tag_label','_discard_unsaved_tag_changes']
    for name in names:
        node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'original-f08-parent','exec'),ns);setattr(p,name,MethodType(ns[name],p))
    p._reload_modifier_roles=lambda:None
    # Retain the actual service and its verified transaction result, not a fake writer.
    original=module.CharacterRecordEditorDialog._save_request_in_background
    def background(editor,values):
        result=original(editor,values);o.character_results.append(result);return result
    monkeypatch.setattr(module.CharacterRecordEditorDialog,'_save_request_in_background',background)
    yield o
    if p.tag_identity_inline_editor is not None:p.tag_identity_inline_editor.dispose()

def select_character(o):
    p=o.p;bar=p.tag_editor_tabs.tabBar();i=p.tag_identity_tab_index
    assert p.tag_editor_tabs.isTabVisible(i)
    QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(i).center());o.scope.app.processEvents()
    d=p.tag_identity_inline_editor;assert d is not None and d.isVisible() and d.embedded
    return d

def edit(o,d,text='Reviewed reusable fact'):
    if o.kind=='series':
        field=d.style_tags.input;field.setFocus();QTest.keyClicks(field,text);QTest.keyClick(field,Qt.Key_Return)
    else:
        field=d.creator if o.kind=='character' else d.notes
        for scroll in d.window().findChildren(QScrollArea):
            if scroll.widget() is o.p.tag_editor_panel:scroll.ensureWidgetVisible(field)
        field.setFocus();field.selectAll();QTest.keyClicks(field,text)
        o.scope.app.processEvents()
    d.timer.stop()
    return field

def stored(o):
    from core import CharacterDatabase
    db=CharacterDatabase(o.character_database.data_dir,recover_interrupted=False)
    records=db.series if o.kind=='series' else db.characters if o.kind=='character' else db.outfits
    return records[o.character_id]

def value(o,record):return record.original_style_tags if o.kind=='series' else record.creator if o.kind=='character' else record.notes

def button(d,label):return next(b for b in d.findChildren(QPushButton) if b.text()==label and b.isVisible())

def modal(o,drive):
    p=o.p;errors=[];dialogs=[]
    watchdog=QTimer(p);watchdog.setSingleShot(True)
    def timeout():
        errors.append('Original F08 modal timed out')
        if p._active_tag_editor_dialog is not None:QDialog.done(p._active_tag_editor_dialog,QDialog.Rejected)
    watchdog.timeout.connect(timeout);watchdog.start(20000)
    def run():
        d=p._active_tag_editor_dialog;dialogs.append(d)
        try:d.resize(1100,880);d.show();drive(d)
        except BaseException:errors.append(traceback.format_exc(limit=5));QDialog.done(d,QDialog.Rejected)
    QTimer.singleShot(0,run)
    try:p._open_tag_details(o.selected.id,o.source)
    finally:watchdog.stop()
    assert not errors,errors
    assert dialogs[0].result()==QDialog.Accepted
    assert o.live.path.read_bytes()==o.initial and not o.pool.tasks
    retained_source(o)

@pytest.mark.parametrize('character_flow',['series','character','outfit'],indirect=True)
@pytest.mark.parametrize('theme',['light','dark'])
def test_original_embedded_save_survives_tag_discard(character_flow,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=character_flow;p=o.p;apply_theme(o.scope.app,theme)
    def drive(dialog):
        child=select_character(o);edit(o,child)
        # The normal timer initiates the source task, while delivery is held.
        child.timer.start(1);wait_for(lambda:len(o.character_tasks)==1)
        assert child._save_task is o.character_tasks[0] and 'Saving' in child.status.text()
        assert o.character_database._file_snapshot()==o.character_before
        if o.kind=='character':
            capture(dialog,theme+'-character','00_saving')
            # Exercise original Close while logical work is held; suppress only
            # the stock informational warning so the component test can continue.
            button(dialog,'Close').click();o.scope.app.processEvents()
            assert dialog.isVisible() and child._save_task is o.character_tasks[0]
            assert o.character_database._file_snapshot()==o.character_before
        o.character_tasks[0].run();o.scope.app.processEvents()
        assert child._save_task is None and child.saved and not child._dirty,child.status.text()
        assert 'Saved typed Character Knowledge' in child.status.text()
        result=o.character_results[0];assert result.backup_directory.is_dir()
        assert value(o,stored(o))==(['Reviewed reusable fact'] if o.kind=='series' else 'Reviewed reusable fact')
        assert p.tag_identity_inline_editor is child and p.tag_identity_tree.topLevelItemCount()==1
        p.tag_notes.setPlainText('Pending Tag draft to discard');assert p._tag_save_pending
        button(dialog,'Discard Tag Draft').click();o.scope.app.processEvents()
        assert not p._tag_save_pending and p.tag_notes.toPlainText()==o.selected.notes
        assert value(o,stored(o))==(['Reviewed reusable fact'] if o.kind=='series' else 'Reviewed reusable fact')
        select_character(o);capture(dialog,theme+'-'+o.kind,'01_saved_after_tag_discard')
        button(dialog,'Close').click()
    modal(o,drive)

def test_parent_reading_refusal_retains_character_draft(character_flow,guided_source_font):
    o=character_flow
    def drive(dialog):
        child=select_character(o);reader=Reading(dialog);edit(o,child,'Held fact')
        child.timer.start(1);wait_for(lambda:child._dirty and not child.timer.isActive())
        assert not o.character_tasks and 'Edit retained' in child.status.text()
        reader.refuse=False;reader.close();QTest.qWait(20)
        assert not o.character_tasks and child._dirty
        edit(o,child,'Saved deliberate retry');child.timer.start(1);wait_for(lambda:len(o.character_tasks)==1)
        o.character_tasks[0].run();o.scope.app.processEvents();assert value(o,stored(o))=='Saved deliberate retry'
        button(dialog,'Close').click()
    modal(o,drive)

def test_invalid_character_draft_does_not_overwrite_store(character_flow):
    o=character_flow
    def drive(dialog):
        child=select_character(o)
        # Shared hidden identity is not a user-edit affordance; this is only a
        # component validation negative, separate from visible field evidence.
        child.name.clear();edit(o,child,'Invalid name remains unsaved')
        child.timer.start(1);wait_for(lambda:len(o.character_tasks)==1)
        o.character_tasks[0].run();o.scope.app.processEvents()
        assert child._dirty and 'Not saved' in child.status.text() and not o.character_results
        assert o.character_database._file_snapshot()==o.character_before
        child.name.setText(o.selected.display);edit(o,child,'Corrected fact')
        child.timer.start(1);wait_for(lambda:len(o.character_tasks)==2)
        o.character_tasks[-1].run();o.scope.app.processEvents();assert value(o,stored(o))=='Corrected fact'
        button(dialog,'Close').click()
    modal(o,drive)

def test_stale_character_store_is_not_overwritten(character_flow):
    o=character_flow
    def drive(dialog):
        child=select_character(o);edit(o,child,'Stale unsaved fact')
        path=o.character_database.characters_path;payload=json.loads(path.read_bytes());payload['f08_external_marker']='newer synthetic revision';path.write_text(json.dumps(payload)+'\n',encoding='utf-8');newer=path.read_bytes()
        child.timer.start(1);wait_for(lambda:len(o.character_tasks)==1)
        o.character_tasks[0].run();o.scope.app.processEvents()
        assert child._dirty and 'changed after' in child.status.text() and path.read_bytes()==newer
        assert not o.character_results and value(o,stored(o))=='Original creator'
        # End only this synthetic modal after proving refusal. No stale retry,
        # reset or replacement is performed; native Close refusal is separate.
        QDialog.done(dialog,QDialog.Accepted)
    modal(o,drive)
