"""Anima reading and stale-intent boundaries; controlled tasks and synthetic DTOs only."""
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox

from test_learning_anima_completion_ui import anima, reader
from test_learning_anima_returns_ui import returned_anima, ready, prepared, settle, work, terminal, begin, resources
from test_training_anima_ui import setup


@pytest.mark.parametrize('marker', ['collectigenLearningLibraryOwner', 'collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route', ['_choose', '_load_saved', '_refresh', '_prepare', '_choose_resources',
    'open_resource_preparation', '_retry_resources', '_discard_resources', '_choose_retained',
    'open_retained_review', '_start_run', '_stop', '_recover', '_verify', '_register',
    '_review_anima_return', '_open_anima_setup'])
def test_every_intent_settles_reading_before_its_original_body(returned_anima, monkeypatch, marker, route):
    o=returned_anima;d=o.d;calls=[]
    after='_'+route.lstrip('_')+'_after_reading'
    if route=='_open_anima_setup':d.trainerSetupRequested.connect(lambda:calls.append('setup'))
    else:monkeypatch.setattr(d,after,lambda *a:calls.append(a))
    args=('source_root',) if route=='_choose' else (Path('D:/Synthetic/selected.json'),) if route.startswith('open_') else ()
    r=reader(o,marker);getattr(d,route)(*args)
    assert not calls and not o.tasks and not d._closing
    r.refuse=False;r.close();o.scope.settle(2);assert not calls
    getattr(d,route)(*args);assert len(calls)==1 and not o.tasks


@pytest.mark.parametrize('change', ['service','jobs','qualification','manifest','field','acknowledgement'])
def test_reading_decision_source_change_abandons_original_intent(returned_anima,monkeypatch,change):
    from qt_app import learning_help_search
    o=returned_anima;d=o.d
    def mutate(owner):
        if change=='service':d.service=NS()
        elif change=='jobs':d.jobs=NS()
        elif change=='qualification':d.qualification_path=Path('D:/Synthetic/changed.json')
        elif change=='manifest':d.package.manifest['new']='changed'
        elif change=='field':d.run_name.setText('new-current-choice')
        else:d.acknowledge.setChecked(True)
        return True
    monkeypatch.setattr(learning_help_search,'close_learning_libraries',mutate)
    d.preview_button.click()
    assert not o.tasks and not d._anima_source_held and d.preview_button.isEnabled()
    assert 'earlier request will not replay' in d.review.text()


@pytest.mark.parametrize('route',['directory','retained','resources','discard'])
@pytest.mark.parametrize('late',['source','reader','close'])
def test_nested_picker_and_question_recheck_before_acceptance(returned_anima,monkeypatch,route,late):
    o=returned_anima;d=o.d;before=d.fields['source_root'].text()
    if route=='discard':d._resource_receipt=Path('D:/Synthetic/resources.json')
    def nested(*a,**kw):
        if late=='source':d.run_name.setText('new-current-choice')
        elif late=='reader':reader(o)
        else:d.reject();assert not o.finished
        if route=='directory':return 'D:/Synthetic/replacement'
        if route=='discard':return QMessageBox.Yes
        return ('D:/Synthetic/selected.json','')
    if route=='directory':monkeypatch.setattr(QFileDialog,'getExistingDirectory',nested);d._choose('source_root')
    elif route=='discard':monkeypatch.setattr(QMessageBox,'question',nested);d._discard_resources()
    else:
        monkeypatch.setattr(QFileDialog,'getOpenFileName',nested)
        getattr(d,'_choose_retained' if route=='retained' else '_choose_resources')()
    if late=='close':
        # A nested Close is blocked while the picker owns the intent; choosing a
        # result still requires the current context, and does not close the owner.
        assert not o.finished
    else:assert not o.tasks and d.fields['source_root'].text()==before


@pytest.mark.parametrize('saved',[False,True])
@pytest.mark.parametrize('timing',['sync','late','changed','reading'])
def test_setup_result_is_one_shot_and_never_loads_setup(returned_anima,saved,timing):
    o=returned_anima;d=o.d;d.saved_setup=lambda **kw:setup(Path('D:/Synthetic'))
    d.open_trainer_setup_button.show();d._actions()
    callback=d.trainer_setup_saved if saved else d.trainer_setup_cancelled
    if timing=='sync':d.trainerSetupRequested.connect(callback)
    d.open_trainer_setup_button.click()
    if timing=='changed':d.run_name.setText('new-current-choice')
    if timing=='reading':r=reader(o)
    if timing!='sync':callback()
    text=d.setup_guidance.text();callback();assert d.setup_guidance.text()==text
    assert not o.tasks and not o.finished
    if timing in {'sync','late'}:
        assert d.setup_guidance.isVisible() and ('was saved' if saved else 'not saved') in text
    else:
        assert not d.setup_guidance.isVisible()
        if timing=='reading':r.refuse=False;r.close();o.scope.settle(2);assert not d.setup_guidance.isVisible()


def test_source_edit_during_run_preserves_metadata_and_blocks_new_intents(returned_anima):
    o=returned_anima;d=o.d;t=begin(o,'run');p=d._prepared;v=work(t)
    d.run_name.setText('new-current-choice')
    assert d._prepared is p and d._run_attempted and d._anima_source_held
    terminal(t,'complete',v)
    assert d._anima_returns[-1]['result'] is v and not d._anima_returns[-1]['acknowledged']
    assert d._prepared is p and d.run_name.text()=='new-current-choice'
    assert not d.start_button.isEnabled() and not d.open_button.isEnabled() and d.recover_button.isEnabled()
    d._refresh();d._prepare();d._start_run();assert len(o.tasks)==3


def test_external_parent_edit_during_notification_preserves_known_preparation(returned_anima):
    o=returned_anima;d=o.d;ready(o)
    def edit(_):d.run_name.setText('parent-current-choice')
    d.reviewRetained.connect(edit)
    d.prepare_button.click();v=settle(o)
    assert d._prepared is v[2] and d._anima_source_held and d.run_name.text()=='parent-current-choice'
    assert not d.start_button.isEnabled() and len(o.published)==1
    assert not d.recover_button.isEnabled() and d.open_button.isEnabled()
    d.reviewRetained.disconnect(edit);p=d._prepared
    d.service.open_review=lambda path:(p,None,d.qualification_path)
    d.open_button.click();settle(o)
    assert not d._anima_source_held and d._prepared is p and d.run_name.text()==p.plan.name
    assert len(o.tasks)==3


def test_exact_resource_reopen_resolves_changed_draft_without_recovering_or_replaying(returned_anima):
    o=returned_anima;d=o.d;r,p=resources(o)
    d.open_resource_preparation(r.receipt_path);settle(o)
    d._anima_source_held=True;d.rank.setValue(8);d._actions()
    assert d.open_resources_button.isEnabled() and not d.retry_resources_button.isEnabled()
    d.open_resource_preparation(Path('D:/Synthetic/other/anima-resources.json'));assert len(o.tasks)==1
    d.open_resource_preparation(r.receipt_path);settle(o)
    assert not d._anima_source_held and d.rank.value()==4 and d._resource_preparation is r
    assert len(o.tasks)==2 and not d._run_attempted


def test_held_original_run_cannot_be_replaced_by_direct_retained_entry(returned_anima):
    o=returned_anima;d=o.d;prepared(o);p=d._prepared;d._run_attempted=True;d._actions()
    d.open_retained_review(Path('D:/Synthetic/another/anima-review.json'))
    assert len(o.tasks)==2 and d._prepared is p


def test_stop_is_reading_guarded_and_never_replays_after_reader_close(returned_anima):
    o=returned_anima;d=o.d;begin(o,'run');r=reader(o)
    d.stop_button.click();assert not d._stop_event.is_set()
    r.refuse=False;r.close();o.scope.settle(2);assert not d._stop_event.is_set()
    d.stop_button.click();assert d._stop_event.is_set() and not d.stop_button.isEnabled()


def test_new_reader_and_reentrant_intent_cannot_cross_reading_settlement(returned_anima,monkeypatch):
    from qt_app import learning_help_search
    o=returned_anima
    def nested(owner):
        owner._prepare();owner.reject();reader(o);return True
    with monkeypatch.context() as patch:
        patch.setattr(learning_help_search,'close_learning_libraries',nested)
        o.d.preview_button.click();assert not o.tasks and not o.finished and not o.d._closing
