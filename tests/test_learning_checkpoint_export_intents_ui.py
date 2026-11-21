"""Reading before checkpoint intentions; native picker and all producers intercepted."""
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog,QWidget

from test_learning_checkpoint_export_outcomes_ui import checkpoint
from test_learning_checkpoint_export_completion_ui import owner,read
from test_learning_checkpoint_shutdown_ui import owner as controller_owner
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


def prepare(o,route):
    d=o.d;d.export=o.value;d.revision='a'*64
    d.resource_id='' if route=='register' else 'sha256:'+'c'*64
    d._update()
    if route in ('evaluate','validate'):d.optional_toggle.setChecked(True)
    return {'export':d.export_button,'review':d.review_button,'register':d.register_button,
            'generate':d.generate_button,'evaluate':d.evaluation_button,'validate':d.validation_button}[route]


@pytest.mark.parametrize('route',['export','generate'])
def test_original_intent_reading_witness(owner,route):
    o=owner;button=prepare(o,route);read(o);QTest.mouseClick(button,Qt.LeftButton)
    assert not o.picked and not o.tasks and not o.routes


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['export','review','register','generate','evaluate','validate'])
def test_visible_intent_refuses_before_mutation_and_requires_retry(owner,marker,route):
    o=owner;button=prepare(o,route);before=(o.d.export,o.d.revision,o.d.resource_id);r=read(o,marker)
    QTest.mouseClick(button,Qt.LeftButton)
    assert (o.d.export,o.d.revision,o.d.resource_id)==before
    assert not o.picked and not o.tasks and not o.routes and not o.calls
    r.refuse=False;r.close();o.scope.settle(2);assert not o.tasks and not o.routes
    QTest.mouseClick(button,Qt.LeftButton)
    if route in ('export','review','register'):
        assert len(o.tasks)==1 and not o.routes and len(o.picked)==int(route=='export')
    else:
        assert len(o.routes)==1 and not o.tasks
        if route=='validate':
            assert o.routes[0][1][0]==o.d.previous and o.routes[0][1][1] is o.value
            o.routes[0][1][0]['step']=99;assert o.d.previous['step']==1
        else:assert o.routes[0][1]==o.d.resource_id


@pytest.mark.parametrize('changed',['plan','plan-content','contract','previous','registry','jobs','export','revision','resource','parent'])
def test_source_change_during_reading_holds_action_without_erasing_known_fact(owner,monkeypatch,changed):
    from qt_app import learning_help_search as helper
    o=owner;prepare(o,'generate');known=({'kind':'export','result':o.value},);o.d._checkpoint_outcomes=known
    def settle(d):
        if changed=='plan':d.plan=NS(run_id='different')
        elif changed=='plan-content':d.plan.run_id='different'
        elif changed=='contract':d.contract['synthetic']='different'
        elif changed=='previous':d.previous['step']=2
        elif changed=='registry':d.registry=object()
        elif changed=='jobs':d.jobs=NS(cancel=o.cancelled.append)
        elif changed=='export':d.export=NS(path=o.value.path,sha256='d'*64)
        elif changed=='revision':d.revision='d'*64
        elif changed=='resource':d.resource_id='sha256:'+'d'*64
        else:
            host=QWidget();o.scope.show(host,size=(320,180));d.setParent(host,Qt.Dialog)
        return True
    monkeypatch.setattr(helper,'close_learning_libraries',settle);o.d._generate()
    assert o.d._checkpoint_source_held and o.d._checkpoint_outcomes is known
    assert not o.routes and not o.tasks and not o.picked and not o.calls
    assert 'Close and reopen' in o.d.status.text()
    o.d._review();assert not o.tasks  # A fresh intent cannot silently clear the source hold.


def test_late_picker_reading_refuses_and_old_path_is_not_replayed(owner,monkeypatch):
    o=owner;prepare(o,'export');before=(o.d.export,o.d.revision,o.d.resource_id)
    original=QFileDialog.getSaveFileName
    def choose(*a,**k):o.picked.append(True);read(o);return str(o.value.path),''
    monkeypatch.setattr(QFileDialog,'getSaveFileName',choose);o.d._export()
    assert (o.d.export,o.d.revision,o.d.resource_id)==before and not o.tasks
    o.readers[-1].refuse=False;o.readers[-1].close();o.scope.settle(2);assert not o.tasks
    monkeypatch.setattr(QFileDialog,'getSaveFileName',original);o.d._export()
    assert len(o.picked)==2 and len(o.tasks)==1


def test_source_change_in_picker_holds_before_clearing_known_export(owner,monkeypatch):
    o=owner;prepare(o,'export')
    def choose(*a,**k):o.d.previous['step']=99;return str(o.value.path),''
    monkeypatch.setattr(QFileDialog,'getSaveFileName',choose);o.d._export()
    assert o.d._checkpoint_source_held and o.d.export is o.value and not o.tasks


def test_cancelled_picker_preserves_current_export_and_registration(owner,monkeypatch):
    o=owner;prepare(o,'export');before=(o.d.export,o.d.revision,o.d.resource_id)
    monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**k:('',''));o.d._export()
    assert (o.d.export,o.d.revision,o.d.resource_id)==before and not o.tasks
    assert not o.d._checkpoint_source_held


def test_picker_reentrancy_cannot_start_another_action_or_complete_owner(owner,monkeypatch):
    o=owner;prepare(o,'export');seen=[]
    def choose(*a,**k):
        for action in (o.d._export,o.d._review,o.d._register,o.d._generate,o.d._evaluate,o.d._validate,o.d.reject,o.d.accept):action()
        seen.append((o.d.confirm_shell_close(),o.d.has_refused_shell_close(),o.d.close()))
        return str(o.value.path),''
    monkeypatch.setattr(QFileDialog,'getSaveFileName',choose);o.d._export()
    assert seen==[(False,True,False)] and not o.results and not o.routes and len(o.tasks)==1


def test_reading_failure_drops_nested_intents_and_completion(owner,monkeypatch):
    from qt_app import learning_help_search as helper
    o=owner;prepare(o,'export');calls=[]
    def error(d):
        calls.append(True);d._export();d._generate();d.reject();raise RuntimeError('Synthetic reading error')
    monkeypatch.setattr(helper,'close_learning_libraries',error);o.d._export()
    assert calls==[True] and not o.picked and not o.tasks and not o.results and not o.routes


@pytest.mark.parametrize('route',['generate','evaluate','validate'])
def test_missing_consumer_payload_never_emits(owner,route):
    o=owner;getattr(o.d,'_'+route)();assert not o.routes and not o.tasks


def test_synchronous_generate_open_acknowledgement_completes_once_after_dispatch(owner):
    o=owner;prepare(o,'generate');observed=[]
    def opened(value):
        o.d.accept();observed.append(len(o.results));o.d._generate();o.d._export()
    o.d.generationRequested.connect(opened);o.d._generate()
    assert observed==[0] and o.results==[1] and len(o.routes)==1
    assert not o.picked and not o.tasks


def test_late_reading_refuses_synchronous_generate_completion_without_replaying(owner):
    o=owner;prepare(o,'generate')
    def opened(value):o.d.accept();read(o)
    o.d.generationRequested.connect(opened);o.d._generate()
    assert len(o.routes)==1 and not o.results and o.d.isVisible()
    o.readers[-1].refuse=False;o.readers[-1].close();o.scope.settle(2);assert not o.results
    o.d.accept();assert o.results==[1] and len(o.routes)==1


def test_changed_source_after_generate_confirmation_preserves_new_review(owner):
    o=owner;prepare(o,'generate')
    def opened(value):o.d.accept();o.d.previous['step']=99
    o.d.generationRequested.connect(opened);o.d._generate()
    assert o.d._checkpoint_source_held and not o.results and len(o.routes)==1


def test_asynchronous_generate_confirmation_keeps_original_completion_route(owner):
    o=owner;prepare(o,'generate');o.d._generate();assert len(o.routes)==1 and not o.results
    o.d.accept();assert o.results==[1] and len(o.routes)==1


def test_native_choice_refuses_controller_shutdown_without_losing_owned_choice(controller_owner,monkeypatch):
    o=controller_owner
    def choose(*a,**k):
        assert o.c.request_background_shutdown() and o.c._shutdown_abandoned
        assert not o.c._closing and not o.ready and o.d in o.c.dialogs
        return str(o.value.path),''
    monkeypatch.setattr(QFileDialog,'getSaveFileName',choose);o.d._export()
    assert len(o.tasks)==1 and not o.ready and not o.results and not o.c._closing


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_reading_and_changed_source_holds(owner,monkeypatch,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;prepare(o,'export');apply_theme(o.scope.app,theme);group=theme+'-checkpoint-intents'
    r=read(o);QTest.mouseClick(o.d.export_button,Qt.LeftButton)
    assert not o.picked and not o.tasks;capture(o.d,group,'01_reading_held')
    r.refuse=False;r.close()
    def choose(*a,**k):o.d.previous['step']=99;return str(o.value.path),''
    monkeypatch.setattr(QFileDialog,'getSaveFileName',choose);o.d._export()
    assert o.d._checkpoint_source_held and o.d.export is o.value and not o.tasks
    assert not o.d.export_button.isEnabled();capture(o.d,group,'02_source_held')
    o.d.reject();assert o.results==[0]
