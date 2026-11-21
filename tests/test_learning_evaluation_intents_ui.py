"""Comparison intent/caller boundaries; no real task,storage or Generate execution."""
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt,Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget,QPushButton,QMessageBox
from shiboken6 import isValid

from core.training_evaluation import create_evaluation,evaluation_cells
from test_training_evaluation import template
from test_learning_evaluation_completion_ui import owner,read
from test_learning_evaluation_outcomes_ui import comparison,start,terminal
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


ROUTES=('template','adopt','create','open','recover','refresh','preview','save','queue','generate','selection')


def prepare(o,route):
    d=o.d;o.handoffs=[]
    d.templateRequested.connect(lambda:o.handoffs.append('template'))
    d.generationRequested.connect(lambda plan:o.handoffs.append(plan))
    if route in ('template','adopt','create'):
        if route=='create':d._template_plan=template();d.prompts.setPlainText('Synthetic cube')
    else:
        o.session=create_evaluation(template(),prompts=['Synthetic cube','Synthetic sphere'],seeds=[42])
        d._loaded((o.session,o.path,'0'*64))
        keys=[c.key for c in evaluation_cells(o.session)]
        d.results={k:[{'job_id':'gen-'+'1'*32,'sha256':'f'*64,'path':'D:/Synthetic/not-read.png'}] for k in keys}
        d._select_keys([keys[0]])
        o.patch.setattr(o.module,'matched_results',lambda *a,**kw:d.results)
    o.patch.setattr(o.module,'_read',lambda *a,**kw:pytest.fail('Original protected pixel reader forbidden'))
    if route in ('recover','generate'):d.expert_toggle.setChecked(True)
    d._update()
    return {'template':d.open_generate,'adopt':d.use_template,'create':d.create,'open':d.open_saved,
        'recover':d.recover_saved,'refresh':d.refresh,'preview':d.preview_button,'save':d.save_note,
        'queue':d.queue_missing,'generate':d.generate,'selection':d.items}[route]


def click(o,route,button):
    if route=='selection':
        item=o.d.items.topLevelItem(1)
        QTest.mouseClick(o.d.items.viewport(),Qt.LeftButton,pos=o.d.items.visualItemRect(item).center())
    else:QTest.mouseClick(button,Qt.LeftButton)


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',ROUTES)
def test_visible_intents_refuse_before_effects_and_require_retry(owner,route,marker):
    o=owner;button=prepare(o,route);before=o.d.evaluation_handoff_context();r=read(o,marker)
    click(o,route,button)
    assert not o.tasks and not o.calls and not o.handoffs and not o.routes
    assert o.d.evaluation_handoff_context()==before
    r.refuse=False;r.close();o.scope.settle(2)
    assert not o.tasks and not o.handoffs and not o.routes
    click(o,route,button)
    if route in ('template','generate'):assert len(o.handoffs)==1 and not o.tasks
    elif route=='adopt':assert o.d._template_plan is not None and not o.tasks
    elif route=='selection':assert o.d._selection()!=list(before[1][8]) and not o.tasks
    else:assert len(o.tasks)==1


@pytest.mark.parametrize('field',['run','required','digest','session','template','service','jobs','provider','results','draft','prompts','seeds','strengths','outcomes'])
def test_source_change_during_reading_holds_without_erasing_known_facts(owner,field):
    from qt_app import learning_help_search as learning
    o=owner;button=prepare(o,'generate');known=(o.session,o.path,'known-digest');o.d._saved_evaluation=known
    def change(d):
        if field=='run':d.run_id='different'
        elif field=='required':d.required_resource='different'
        elif field=='digest':d.digest='different'
        elif field=='session':d.session=d.session.fork()
        elif field=='template':d._template_plan=template()
        elif field=='service':d.service=NS(root=Path('D:/Synthetic'))
        elif field=='jobs':d.jobs=NS(cancel=lambda *_:None)
        elif field=='provider':d.template_provider=lambda:template()
        elif field=='results':next(iter(d.results.values()))[0]['sha256']='e'*64
        elif field=='draft':d.notes.setText('New draft')
        elif field=='prompts':d.prompts.setPlainText('Changed prompt')
        elif field=='seeds':d.seeds.setText('43')
        elif field=='strengths':d.strengths.setText('0.7')
        else:d._evaluation_outcomes=({'kind':'synthetic-prior'},)
        return True
    o.patch.setattr(learning,'close_learning_libraries',change);click(o,'generate',button)
    assert o.d._evaluation_source_held and o.d._saved_evaluation is known
    assert not o.tasks and not o.handoffs and not o.routes and not o.d.generate.isEnabled()


@pytest.mark.parametrize('route',['create','open','recover'])
@pytest.mark.parametrize('late',['reading','source'])
def test_late_picker_choice_rechecks_reading_and_source(owner,route,late):
    o=owner;button=prepare(o,route)
    def choose(*a):
        if late=='reading':read(o)
        else:o.d.run_id='changed-after-picker'
        return str(o.path),''
    name='getSaveFileName' if route=='create' else 'getOpenFileName'
    o.patch.setattr(o.module.QFileDialog,name,choose);click(o,route,button)
    assert not o.tasks and not o.calls and not o.d._closing
    assert o.d._evaluation_source_held==(late=='source')


@pytest.mark.parametrize('late',['reading','source'])
def test_template_provider_return_is_not_adopted_after_late_change(owner,late):
    o=owner;prepare(o,'adopt')
    def provider():
        if late=='reading':read(o)
        else:o.d.run_id='changed-provider-scope'
        return template()
    o.d.template_provider=provider;o.d._use_template()
    assert o.d._template_plan is None and not o.tasks
    assert o.d._evaluation_source_held==(late=='source')


@pytest.mark.parametrize('operation',['create','recover','observation','batch'])
def test_late_worker_source_change_keeps_known_return_without_handoff(owner,operation):
    o=owner;t=start(o,operation);value=t.work(NS(cancel_requested=False))
    o.d.run_id='different';terminal(t,'complete',value)
    assert o.d._evaluation_source_held and o.d._evaluation_outcomes[-1]['result'] is value
    assert o.d._evaluation_outcomes[-1]['acknowledged'] and not o.routes and not o.finished


def test_old_observation_ack_does_not_replace_a_new_review(owner):
    o=owner;t=start(o,'observation',dirty=True);value=t.work(NS(cancel_requested=False))
    new=create_evaluation(template(),prompts=['Different review'],seeds=[43])
    o.d.session=new;o.d.path=Path('D:/Synthetic/new.json');o.d.digest='new-digest'
    baseline=o.d._observation_baseline;terminal(t,'complete',value)
    assert o.d.session is new and o.d.digest=='new-digest' and o.d._observation_baseline==baseline
    assert o.d._saved_evaluation[2]==value and o.d._evaluation_source_held


def test_reentrant_intent_and_completion_during_reading_do_not_dispatch(owner):
    from qt_app import learning_help_search as learning
    o=owner;prepare(o,'generate');calls=[]
    def reading(d):
        calls.append(True);d._generate();d._queue_missing();d.reject();return True
    o.patch.setattr(learning,'close_learning_libraries',reading);o.d._generate()
    # The original deliberate Generate proceeds; nested requests have no effects.
    assert len(o.handoffs)==1 and not o.tasks and not o.finished and len(calls)==2


def test_save_then_navigation_still_dispatches_after_intent_stack_unwinds(owner):
    o=owner;prepare(o,'open');o.d.notes.setText('Unsaved observation')
    o.patch.setattr(QMessageBox,'question',lambda *a:QMessageBox.Save)
    def complete(task):terminal(task,'complete',task.work(NS(cancel_requested=False)))
    o.Task.on_start=complete;o.d._open()
    assert len(o.tasks)==2 and o.d._task is None and not o.d._evaluation_source_held
    assert len(o.d._evaluation_outcomes)==1 and o.d._evaluation_outcomes[0]['acknowledged']


@pytest.fixture
def caller(owner):
    from qt_app import training_workflow_controller as module,generation_workflow
    from core import generation_execution
    from PySide6.QtWidgets import QWidget
    o=owner;parent=QWidget();o.scope.show(parent,size=(400,200));parent.state=NS(settings=None)
    o.patch.setattr(generation_execution,'GenerationExecutionService',lambda *a:NS(root=Path('D:/Synthetic'),history=lambda:[]))
    o.patch.setattr(generation_workflow,'_host',lambda p:parent)
    o.opened=[]
    o.patch.setattr(generation_workflow,'open_generation_workspace',lambda *a,**kw:o.opened.append(kw))
    o.patch.setattr(module,'CoordinatedCallTask',o.Task)
    c=module.TrainingWorkflowController(NS(cancel=lambda *_:None),parent,
        workflow_factory=lambda:pytest.fail('Original training factory forbidden'),run_service=object())
    d=c.evaluation();o.c=c;o.source=d;o.parent=parent
    o.groups=[]
    class Generate(QWidget):
        training_comparison_return_requested=Signal()
        workspace_closed=Signal()
        def __init__(self):
            super().__init__(parent);self._closed=False;self.plan=template();self.runtime_allowed=True
            self._seed_input_valid=lambda:True
            self.training_comparison_return=QWidget(self)
            self.training_comparison_return_button=QPushButton(self.training_comparison_return)
            self._experiment_dialog=NS(open_exact_group=lambda *a:(o.groups.append(a) or True))
            self.open_experiment=lambda:o.groups.append('opened')
    o.gen=Generate();yield o
    c._shutdown_timer.stop()
    if c._batch_task is not None:c._batch_task.signals.cancelled.emit()
    if isValid(d):d.reject()


@pytest.mark.parametrize('late',['reading','source','stale'])
def test_delayed_template_open_never_hides_changed_or_refusing_source(caller,late):
    o=caller;d=o.source;d._open_template();callback=o.opened[-1]['on_opened']
    if late=='reading':
        r=ReadingForCaller(d,'collectigenLearningLibraryOwner');o.readers.append(r)
    elif late=='source':d.run_id='different'
    else:d._open_template()
    callback(o.gen)
    assert d.isVisible() and getattr(o.gen,'_training_comparison_return_owner',None) is None
    if late=='reading':r.refuse=False;r.close()
    callback(o.gen);assert d.isVisible()  # No stale callback replay after refusal.


from test_learning_evaluation_completion_ui import Reading as ReadingForCaller


def test_template_return_settles_generate_and_comparison_reading(caller):
    o=caller;d=o.source;d._open_template();o.opened[-1]['on_opened'](o.gen)
    assert not d.isVisible()
    r=ReadingForCaller(o.gen,'collectigenLearningLibraryOwner');o.readers.append(r)
    o.gen.training_comparison_return_requested.emit();assert not d.isVisible()
    r.refuse=False;r.close();r2=ReadingForCaller(d,'collectigenLearningSearchOwner');o.readers.append(r2)
    o.gen.training_comparison_return_requested.emit();assert not d.isVisible()
    r2.refuse=False;r2.close();o.gen.training_comparison_return_requested.emit();assert d.isVisible()


@pytest.mark.parametrize('late',['before-return','before-opened','source'])
def test_saved_batch_late_parent_callbacks_do_not_open_or_replay(caller,late):
    from core.paths import USER_DATA_DIR
    o=caller;d=o.source;selection=({'id':'synthetic-group'},USER_DATA_DIR/'generation'/'experiments'/'synthetic.json','b'*64)
    o.c._open_evaluation_batch(d,selection);t=o.tasks[-1]
    if late=='before-return':
        r=ReadingForCaller(d,'collectigenLearningLibraryOwner');o.readers.append(r)
    elif late=='source':d.run_id='different'
    t.signals.complete.emit(template())
    if late!='before-opened':assert not o.opened and not o.groups
    else:
        callback=o.opened[-1]['on_opened'];r=ReadingForCaller(d,'collectigenLearningLibraryOwner');o.readers.append(r)
        callback(o.gen);assert not o.groups
        r.refuse=False;r.close();callback(o.gen);assert not o.groups


def test_saved_batch_opens_exact_group_once_without_submission(caller):
    from core.paths import USER_DATA_DIR
    o=caller;d=o.source;path=USER_DATA_DIR/'generation'/'experiments'/'synthetic.json'
    o.c._open_evaluation_batch(d,({'id':'synthetic-group'},path,'b'*64))
    t=o.tasks[-1];plan=template();t.signals.complete.emit(plan)
    assert len(o.opened)==1 and o.opened[0]['force_new'] and o.opened[0]['initial_plan'] is plan
    callback=o.opened[0]['on_opened'];callback(o.gen);callback(o.gen)
    assert o.groups==['opened',(path.absolute(),'b'*64,'synthetic-group')]
    assert not o.calls


def test_return_reading_reentry_does_not_repeat_navigation(caller):
    from qt_app import learning_help_search as learning
    o=caller;d=o.source;d._open_template();o.opened[-1]['on_opened'](o.gen)
    calls=[]
    def settle(current):
        calls.append(current)
        if current is o.gen:o.gen.training_comparison_return_requested.emit()
        return True
    o.patch.setattr(learning,'close_learning_libraries',settle)
    o.gen.training_comparison_return_requested.emit()
    assert calls==[o.gen,d] and d.isVisible()


def test_parent_sample_dispatch_requires_current_reading_permission(caller):
    o=caller;d=o.source;r=ReadingForCaller(d,'collectigenLearningLibraryOwner');o.readers.append(r)
    plan=template();d.generationRequested.emit(plan);assert not o.opened
    r.refuse=False;r.close();assert not o.opened
    d.generationRequested.emit(plan)
    assert o.opened==[{'force_new':True,'initial_plan':plan}]


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_exact_source_hold_and_reading_refusal(owner,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;prepare(o,'adopt');o.d._use_template();o.d.prompts.setPlainText('Synthetic cube');apply_theme(o.scope.app,theme)
    r=read(o);QTest.mouseClick(o.d.create,Qt.LeftButton)
    capture(o.d,theme+'-comparison-intents','01_reading_refused')
    r.refuse=False;r.close()
    def choose(*a):o.d.run_id='different';return str(o.path),''
    o.patch.setattr(o.module.QFileDialog,'getSaveFileName',choose)
    QTest.mouseClick(o.d.create,Qt.LeftButton)
    assert o.d._evaluation_source_held and not o.tasks and not o.d.cancel.isVisible()
    assert 'actions are paused' in o.d.summary.text() and 'Enter fixed' not in o.d.summary.text()
    capture(o.d,theme+'-comparison-intents','02_source_held')


def test_fixed_fields_wait_for_original_task_without_losing_draft(owner):
    o=owner;start(o,'create')
    assert o.d.prompts.toPlainText()=='Synthetic cube'
    assert not any(c.isEnabled() for c in (o.d.prompts,o.d.seeds,o.d.strengths))
    assert o.d.cancel.isVisible()
