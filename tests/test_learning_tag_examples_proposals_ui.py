"""F15 generated cached examples and proposal entry, no live data/application."""
import ast,hashlib,json,sys,traceback
from pathlib import Path
from types import MethodType,SimpleNamespace as NS
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QColor,QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton,QScrollArea
from test_learning_tag_basic_controls_ui import basics
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery,ControlledTask
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_identity_return_ui import retained_source
from test_learning_tag_details_factory_ui import Reading
from test_learning_focused_help_ui import capture,wait_for
from test_learning_guided_review_completion_ui import guided_source_font

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def example_flow(basics,tmp_path,monkeypatch):
    from core.dataset_index import DatasetIndex
    from core.evidence_query import EvidenceQueryService
    from core.review_queue import ReviewTaskDatabase
    from core.tag_meaning_evidence import TAG_MEANING_TASK_TYPE
    from core.tag_broader_discovery import TAG_BROADER_PROPOSAL_TASK_TYPE
    from core.tag_collection import normalize_tag
    from qt_app import gallery
    o=basics;p=o.p;o.qt_errors=[];o.query_tasks=[];o.progress=[];o.edits=[];o.datasets=[];o.reviews=[];o.flushes=[];o.messages=[]
    monkeypatch.setattr(sys,'excepthook',lambda typ,value,tb:o.qt_errors.append(''.join(traceback.format_exception(typ,value,tb))))
    monkeypatch.setattr(gallery,'_content_safety_policy',None);monkeypatch.setattr(gallery,'_library_identity_resolver',None)
    o.root_data=tmp_path/'generated-evidence';o.root_data.mkdir();o.index=DatasetIndex(o.root_data,tmp_path/'generated-cache')
    assert o.index.root.resolve().is_relative_to(tmp_path.resolve()) and o.index.path.resolve().is_relative_to(tmp_path.resolve())
    o.paths=[]
    for name,color,tags in [('display','#447799',[o.selected.display]),('alias','#AA7744',[o.selected.aliases[0]]),('unrelated','#778855',['Different synthetic tag'])]:
        path=o.root_data/(name+'.png');pixels=QImage(96,72,QImage.Format_RGB32);pixels.fill(QColor(color));assert pixels.save(str(path));o.paths.append(path);o.index.put(path,tags)
    o.image_before={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in o.paths}
    p.state.dataset=NS(index=o.index);p._evidence_queries=EvidenceQueryService();p._background_jobs=None;p._tag_gallery_generation=0;p._tag_gallery_task=None
    class QueryTask(ControlledTask):
        def __init__(self,operation):super().__init__(operation);self.cancelled=False
        def cancel(self):self.cancelled=True
    class Coordinated(QueryTask):
        def __init__(self,manager,title,operation,**kwargs):
            assert manager is p._background_jobs and kwargs['resource']=='cpu'
            super().__init__(lambda:operation(NS(id='generated-query',checkpoint=lambda:True)))
        def start(self):o.query_tasks.append(self)
    o.manager=NS(update=lambda *args:o.progress.append(args));o.QueryTask=QueryTask
    p.pool=NS(start=lambda task:o.query_tasks.append(task));p.gallery_status.configure=lambda path,card:None
    p.tag_gallery.edit_requested.connect(o.edits.append);p.show_dataset_tag=NS(emit=o.datasets.append)
    p.review_meaning_proposals_requested=NS(emit=lambda value:o.reviews.append(('meaning',value)))
    p.review_broader_proposals_requested=NS(emit=lambda value:o.reviews.append(('broader',value)))
    ns=p._prepare_tag_save.__func__.__globals__
    ns.update(AsyncCallTask=QueryTask,CoordinatedCallTask=Coordinated,normalize_tag=normalize_tag,TAG_MEANING_TASK_TYPE=TAG_MEANING_TASK_TYPE,TAG_BROADER_PROPOSAL_TASK_TYPE=TAG_BROADER_PROPOSAL_TASK_TYPE)
    cls=next(n for n in ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes()).body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    names=['_tag_names','_load_tag_examples','_tag_examples_loaded','_tag_examples_failed','_pending_meaning_proposals','_update_tag_meaning_review_path','_review_current_tag_meanings','_pending_broader_proposals','_update_tag_broader_review_path','_review_current_tag_broader']
    for name in names:
        node=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'original-f15-source','exec'),ns);setattr(p,name,MethodType(ns[name],p))
    for button_name,method in [('tag_meaning_review_button','_review_current_tag_meanings'),('tag_broader_review_button','_review_current_tag_broader')]:
        control=getattr(p,button_name);control.clicked.disconnect();control.clicked.connect(getattr(p,method))
    monkeypatch.setattr(ns['QMessageBox'],'information',lambda *args:o.messages.append((args[1],args[2])),raising=False)
    o.queue=ReviewTaskDatabase(tmp_path/'generated-review-queue.json');p.state.reviews=o.queue;o.pending={}
    for kind,task_type in [('meaning',TAG_MEANING_TASK_TYPE),('broader',TAG_BROADER_PROPOSAL_TASK_TYPE)]:
        tasks=[]
        for label,tag_id,status,stamp in [('new',o.selected.id,'pending','2026-01-02'),('old',o.selected.id,'pending','2026-01-01'),('resolved',o.selected.id,'resolved','2025-01-01'),('wrong-tag','other-generated-tag','pending','2024-01-01')]:
            task=o.queue.add_task(task_type=task_type,title='Generated attributed '+kind+' '+label,details={'tag_id':tag_id,'source':'generated fixture','unknown':{'keep':True}});task.status=status;task.created_at=stamp;tasks.append(task)
        o.pending[kind]=tasks[1].id
    o.queue.save();o.queue_before=o.queue.path.read_bytes();o.tasks_before={k:v.to_dict() for k,v in o.queue.tasks.items()};o.tag_before=o.live.path.read_bytes();p._tag_save_timer.stop()
    yield o
    assert not o.qt_errors,o.qt_errors
    assert o.live.path.read_bytes()==o.tag_before and p._tag_save_task is None
    assert o.queue.path.read_bytes()==o.queue_before
    for path,digest in o.image_before.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    retained_source(o)


def branch(o,mode):o.p._background_jobs=o.manager if mode=='coordinated' else None
def same_queue(o):assert {k:v.to_dict() for k,v in o.queue.tasks.items()}==o.tasks_before
def button(d,text):return next(b for b in d.findChildren(QPushButton) if b.text()==text and b.isVisible())


@pytest.mark.parametrize('mode',['async','coordinated'])
@pytest.mark.parametrize('theme',['light','dark'])
def test_generated_examples_are_read_only_until_explicit_gallery_action(example_flow,mode,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=example_flow;p=o.p;apply_theme(o.scope.app,theme);branch(o,mode)
    p.tag_notes.setPlainText('Pending examples Tag draft');p._tag_save_timer.stop();p._tag_save_pending=True
    p._load_tag_examples(o.selected);assert len(o.query_tasks)==1 and not o.edits and not o.datasets
    o.query_tasks[0].run();wait_for(lambda:len(p.tag_gallery.cards)==2)
    assert set(map(str,p.tag_gallery.visible_paths()))==set(map(str,o.paths[:2]))
    assert p._tag_gallery_task is None and not o.edits and not o.datasets and not o.reviews
    assert p.tag_notes.toPlainText()=='Pending examples Tag draft'
    o.scope.show(o.root,size=(1600,900));wait_for(lambda:all(card.preview.pixmap() is not None and not card.preview.pixmap().isNull() for card in p.tag_gallery.cards.values()))
    capture(o.root,theme+'-'+mode,'00_generated_cached_examples')
    QTest.mouseClick(p.tag_gallery.open_dataset,Qt.LeftButton);assert o.datasets==[p.tag_name.text().strip()]
    card=next(iter(p.tag_gallery.cards.values()));QTest.mouseDClick(card.preview,Qt.LeftButton)
    assert o.edits==[str(card.path)] and p._tag_save_task is None
    same_queue(o)


@pytest.mark.parametrize('outcome',['success','error'])
@pytest.mark.parametrize('change',['generation','tag','removed'])
def test_stale_example_delivery_does_not_touch_current_gallery(example_flow,outcome,change):
    o=example_flow;p=o.p;p._load_tag_examples(o.selected);task=p._tag_gallery_task
    before=(p.tag_gallery.context_label.text(),p.tag_gallery.status.text(),p.tag_gallery.visible_paths())
    if change=='generation':p._tag_gallery_generation+=1
    elif change=='tag':p.current_tag_id=next(key for key in p.tags.tags if key!=o.selected.id)
    else:p.tags.tags.pop(p.current_tag_id)
    if outcome=='success':task.signals.complete.emit(tuple(map(str,o.paths[:2])))
    else:task.signals.failed.emit('Stale generated error')
    assert before==(p.tag_gallery.context_label.text(),p.tag_gallery.status.text(),p.tag_gallery.visible_paths())
    assert p._tag_gallery_task is task and not o.edits and not o.reviews


@pytest.mark.parametrize('mode',['async','coordinated'])
def test_current_example_failure_remains_explicit(example_flow,mode,guided_source_font):
    o=example_flow;p=o.p;branch(o,mode);p._load_tag_examples(o.selected)
    o.query_tasks[-1].signals.failed.emit('Generated evidence temporarily unavailable')
    assert 'Generated evidence temporarily unavailable' in p.tag_gallery.status.text() and p._tag_gallery_task is None
    capture(o.root,'failure-'+mode,'00_current_query_error')


def test_missing_index_stays_unavailable_without_dispatch(example_flow,guided_source_font):
    o=example_flow;p=o.p;p.state.dataset=None;p._load_tag_examples(o.selected)
    assert not o.query_tasks and not p.tag_gallery.visible_paths() and p._tag_gallery_task is None
    assert 'Open a library' in p.tag_gallery.status.text()
    capture(o.root,'unavailable','00_missing_generated_index')


def proposal_modal(o,kind,drive):
    p=o.p;errors=[];watch=QTimer(p);watch.setSingleShot(True)
    p._flush_tag_save=lambda **kwargs:o.flushes.append(p._tag_save_pending)
    control=p.tag_meaning_review_button if kind=='meaning' else p.tag_broader_review_button
    update=p._update_tag_meaning_review_path if kind=='meaning' else p._update_tag_broader_review_path
    def timeout():
        errors.append('F15 proposal entry deadline')
        if p._active_tag_editor_dialog is not None:QDialog.done(p._active_tag_editor_dialog,QDialog.Rejected)
    def run():
        d=p._active_tag_editor_dialog
        try:
            d.resize(1100,880);update(p.current_tag_id)
            p.tag_notes.setPlainText('Pending proposal Tag draft');p._tag_save_timer.stop();p._tag_save_pending=True
            if kind=='broader':
                index=next(i for i in range(p.tag_editor_tabs.count()) if p.tag_editor_tabs.tabText(i)=='Relationships')
                bar=p.tag_editor_tabs.tabBar();QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(index).center());o.scope.app.processEvents()
                tasks=p.tag_relationship_tasks
                index=next(i for i in range(tasks.count()) if tasks.tabText(i).replace('&&','&')=='Base & Composition')
                QTest.mouseClick(tasks,Qt.LeftButton,pos=tasks.tabRect(index).center());o.scope.app.processEvents()
            for scroll in d.findChildren(QScrollArea):
                if scroll.widget() is p.tag_editor_panel:scroll.ensureWidgetVisible(control)
            drive(d,control)
            for reader in d.findChildren(Reading):reader.refuse=False;reader.close()
            button(d,'Discard Tag Draft').click();button(d,'Close').click()
        except BaseException:errors.append(traceback.format_exc(limit=7));QDialog.done(d,QDialog.Rejected)
    watch.timeout.connect(timeout);QTimer.singleShot(0,run);watch.start(15000)
    try:p._open_tag_details(o.selected.id,o.source)
    finally:watch.stop()
    assert not errors,errors


@pytest.mark.parametrize('kind',['meaning','broader'])
def test_proposal_review_requires_reading_settle_and_explicit_clean_draft(example_flow,kind,guided_source_font):
    o=example_flow;p=o.p
    def drive(d,control):
        assert control.isVisible() and control.isEnabled()
        reader=Reading(d);QTest.mouseClick(control,Qt.LeftButton);assert not o.flushes and not o.reviews
        reader.refuse=False;reader.close();assert not o.flushes and not o.reviews
        QTest.mouseClick(control,Qt.LeftButton);assert o.flushes==[True] and not o.reviews and p._tag_save_pending
        assert 'Wait for' in p.tag_save_status.text();capture(d,'proposal-'+kind,'00_pending_draft_guard')
        button(d,'Discard Tag Draft').click();assert not p._tag_save_pending
        QTest.mouseClick(control,Qt.LeftButton);assert o.reviews==[(kind,o.pending[kind])]
        same_queue(o)
    proposal_modal(o,kind,drive)


@pytest.mark.parametrize('kind',['meaning','broader'])
def test_changed_proposal_queue_does_not_emit_stale_task(example_flow,kind,guided_source_font):
    o=example_flow;p=o.p
    def drive(d,control):
        for task in o.queue.tasks.values():
            if task.task_type==('tag_meaning_proposal' if kind=='meaning' else 'tag_broader_proposal'):task.status='resolved'
        QTest.mouseClick(control,Qt.LeftButton)
        assert o.messages and not o.flushes and not o.reviews
        status=p.tag_meaning_review_status if kind=='meaning' else p.tag_broader_review_status
        assert 'waiting' in status.text() and not control.isEnabled()
        # Restore generated in-memory setup; the source entry never persists it.
        for key,value in o.tasks_before.items():o.queue.tasks[key].status=value['status']
    proposal_modal(o,kind,drive)
