from types import SimpleNamespace
from threading import Event
import time

import pytest

from core.background_jobs import BackgroundJobManager
from core.generation_planning import load_plan, save_plan
from core.training_evaluation import create_evaluation, evaluation_cells
from qt_app.training_evaluation_dialog import TrainingEvaluationDialog
from test_training_evaluation import template, lora


@pytest.fixture
def jobs():
    jobs=BackgroundJobManager()
    yield jobs
    jobs.shutdown()


def settle(scope, predicate):
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        scope.settle(2)
        if predicate():return
        time.sleep(.005)
    assert predicate()


def test_create_saved_spec_and_deliberate_cell_dispatch(qt_test_scope,jobs,tmp_path,monkeypatch):
    source=template().revise({'resources':[r.to_dict() for r in template().request.resources]+[lora().to_dict()]})
    dialog=TrainingEvaluationDialog(jobs,SimpleNamespace(history=lambda **_kwargs:[]),lambda:source)
    qt_test_scope.show(dialog,size=(1180,790))
    assert not dialog.generate.isEnabled() and dialog.items.topLevelItemCount()==0
    path=tmp_path/'review.json'
    monkeypatch.setattr('qt_app.training_evaluation_dialog.QFileDialog.getSaveFileName',lambda *a: (str(path),''))
    dialog.prompts.setPlainText('Synthetic cube')
    dialog._use_template();dialog._create()
    settle(qt_test_scope,lambda:dialog._task is None)
    assert path.exists(),dialog.status.text()
    assert len(evaluation_cells(load_plan(path)))==3
    assert dialog.items.topLevelItemCount()==3
    sent=[]; dialog.generationRequested.connect(sent.append)
    dialog.items.topLevelItem(1).setSelected(True)
    dialog.expert_toggle.click()
    assert dialog.generate.isVisible()
    dialog.generate.click()
    assert len(sent)==1 and sent[0].request.seed==42
    assert sent[0].request.resources[-1].weights['model']==.5
    assert not dialog.save_note.isEnabled()


def test_existing_file_is_preserved(qt_test_scope,jobs,tmp_path,monkeypatch):
    path=tmp_path/'existing.json';path.write_text('keep this',encoding='utf8')
    dialog=TrainingEvaluationDialog(jobs,SimpleNamespace(history=lambda **_kwargs:[]),template)
    qt_test_scope.show(dialog,size=(1180,790))
    monkeypatch.setattr('qt_app.training_evaluation_dialog.QFileDialog.getSaveFileName',lambda *a:(str(path),''))
    dialog.prompts.setPlainText('Synthetic cube');dialog._use_template();dialog._create()
    settle(qt_test_scope,lambda:dialog._task is None)
    assert path.read_text(encoding='utf8')=='keep this'
    assert 'preserved' in dialog.status.text() and dialog.session is None


@pytest.mark.parametrize("damaged_plan", [False, True])
def test_refresh_points_to_history_when_all_samples_have_unavailable_jobs(qt_test_scope, jobs, tmp_path, damaged_plan):
    session = create_evaluation(template(), prompts=["cube"], seeds=[42])
    cell, = evaluation_cells(session)
    receipt = {"job_id": "gen-" + "a" * 32, "state": "verified",
               "prepared": {"plan": cell.plan.to_dict()}}
    if damaged_plan:
        receipt["prepared"]["plan"]["digest"] = "0" * 64

    def unavailable(_receipt, **_kwargs):
        assert not damaged_plan
        raise FileNotFoundError("Synthetic missing output")

    service = SimpleNamespace(history=lambda **_kwargs: [receipt], verified_output_paths=unavailable)
    path = tmp_path / "comparison.json"
    digest = save_plan(path, session)
    dialog = TrainingEvaluationDialog(jobs, service, template)
    qt_test_scope.show(dialog, size=(1180, 790))
    dialog._loaded((session, path, digest))
    assert "Queue missing samples" in dialog.no_results.text()
    dialog.refresh.click()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog.no_results.isVisible()
    assert "Review the existing jobs in Generate History" in dialog.no_results.text()
    assert dialog.items.topLevelItem(0).text(2) == "Check in Generate History"
    assert not dialog.preview_button.isVisible()


def test_close_during_result_check_waits_without_late_mutation(qt_test_scope,jobs,tmp_path):
    entered,release=Event(),Event()
    def history(*, should_cancel=None):entered.set();release.wait(4);return []
    session=create_evaluation(template(),prompts=['cube'],seeds=[42])
    path=tmp_path/'session.json';digest=save_plan(path,session)
    dialog=TrainingEvaluationDialog(jobs,SimpleNamespace(history=history),template)
    qt_test_scope.show(dialog,size=(1180,790));dialog._loaded((session,path,digest))
    dialog.refresh_results();settle(qt_test_scope,entered.is_set)
    dialog.reject();assert dialog.isVisible()
    release.set();settle(qt_test_scope,lambda:dialog._task is None)
    assert not dialog.isVisible() and not dialog.results


def test_saved_plan_reopens_without_access_to_generate(qt_test_scope,jobs,tmp_path,monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    session=create_evaluation(template(),prompts=['cube'],seeds=[42, 43])
    path=tmp_path/'session.json';save_plan(path,session)
    saved_bytes=path.read_bytes()
    dialog=TrainingEvaluationDialog(jobs,SimpleNamespace(history=lambda **_kwargs:[]),lambda:None)
    qt_test_scope.show(dialog,size=(1180,790))
    monkeypatch.setattr('qt_app.training_evaluation_dialog.QFileDialog.getOpenFileName',lambda *a:(str(path),''))
    dialog.open_saved.click()
    settle(qt_test_scope,lambda:dialog._task is None)
    assert dialog.session.to_dict()==session.to_dict()
    assert not dialog.spec.isVisible()
    assert not dialog.open_generate.isVisible()
    assert dialog.open_saved.text()=="Open Another Comparison…"
    assert dialog._template_plan is None
    assert dialog.no_results.isVisible()
    assert not dialog.preview_panel.isVisible()
    assert not dialog.note_panel.isVisible()
    assert not dialog.preview_button.isVisible()
    assert not dialog.generate.isVisible()
    row=dialog.items.topLevelItem(1)
    QTest.mouseClick(dialog.items.viewport(), Qt.LeftButton, pos=dialog.items.visualItemRect(row).center())
    assert not dialog.generate.isVisible()
    dialog.expert_toggle.click()
    assert dialog.generate.isVisible() and dialog.generate.isEnabled()
    assert not dialog.preview_button.isEnabled()
    sent=[]
    dialog.generationRequested.connect(sent.append)
    dialog.generate.click()
    assert sent==[dialog.cells[1].plan]
    assert sent[0].request.seed==43 and sent[0].request.positive_prompt=="cube"
    assert path.read_bytes()==saved_bytes


def test_run_scoped_open_keeps_exact_run_and_selected_lora(qt_test_scope,jobs,tmp_path,monkeypatch):
    chosen=lora()
    own=create_evaluation(template(),prompts=['cube'],seeds=[42],loras=[chosen],run_id='a'*32)
    foreign=create_evaluation(template(),prompts=['cube'],seeds=[42],loras=[chosen],run_id='b'*32)
    missing=create_evaluation(template(),prompts=['cube'],seeds=[42],run_id='a'*32)
    paths=[]
    for name,session in [('own',own),('foreign',foreign),('missing',missing)]:
        path=tmp_path/f'{name}.json';save_plan(path,session);paths.append(path)
    selected=[paths[0]]
    monkeypatch.setattr('qt_app.training_evaluation_dialog.QFileDialog.getOpenFileName',
        lambda *a:(str(selected[0]),''))
    dialog=TrainingEvaluationDialog(jobs,SimpleNamespace(history=lambda **_kwargs:[]),lambda:None,run_id='a'*32)
    dialog.required_resource=chosen.id
    qt_test_scope.show(dialog,size=(1180,790))
    dialog._open();settle(qt_test_scope,lambda:dialog._task is None)
    assert dialog.session.to_dict()==own.to_dict()
    selected[0]=paths[1]
    dialog._open();settle(qt_test_scope,lambda:dialog._task is None)
    assert 'another training run' in dialog.status.text()
    assert dialog.session.to_dict()==own.to_dict()
    selected[0]=paths[2]
    dialog._open();settle(qt_test_scope,lambda:dialog._task is None)
    assert 'does not include the selected training LoRA' in dialog.status.text()
    assert dialog.session.to_dict()==own.to_dict()


@pytest.mark.parametrize('mismatch', ['run', 'lora'])
def test_scoped_recover_refuses_foreign_before_mutation(qt_test_scope,jobs,tmp_path,monkeypatch,mismatch):
    session=create_evaluation(template(),prompts=['cube'],seeds=[42],
        run_id='b'*32 if mismatch=='run' else 'a'*32)
    path=tmp_path/'foreign.json';save_plan(path,session)
    monkeypatch.setattr('qt_app.training_evaluation_dialog.QFileDialog.getOpenFileName',
        lambda *a:(str(path),''))
    called=[]
    monkeypatch.setattr('qt_app.training_evaluation_dialog.recover_plan',
        lambda *a:called.append('recovered'))
    dialog=TrainingEvaluationDialog(jobs,SimpleNamespace(history=lambda **_kwargs:[]),lambda:None,run_id='a'*32)
    dialog.required_resource=lora().id
    qt_test_scope.show(dialog,size=(1180,790))
    dialog._recover();settle(qt_test_scope,lambda:dialog._task is None)
    assert ('another training run' if mismatch=='run' else 'does not include the selected training LoRA') in dialog.status.text()
    assert not called and dialog.session is None


def observation_dialog(scope,jobs,tmp_path):
    session=create_evaluation(template(),prompts=['cube','sphere'],seeds=[42])
    path=tmp_path/'session.json';digest=save_plan(path,session)
    dialog=TrainingEvaluationDialog(jobs,SimpleNamespace(history=lambda **_kwargs:[],root=tmp_path/'generation'),template)
    scope.show(dialog,size=(1180,790));dialog._loaded((session,path,digest))
    key=dialog.cells[0].key
    dialog.results={key:[{'job_id':'gen-'+'c'*32,'sha256':'d'*64,'path':'synthetic.png','comparable':True}]}
    dialog.items.topLevelItem(0).setSelected(True)
    dialog.notes.setText('Unsaved observation')
    assert dialog.preview_panel.isVisible() and dialog.note_panel.isVisible()
    assert not dialog.no_results.isVisible()
    return dialog


@pytest.mark.parametrize("replacement_job", ["c", "e"])
def test_observation_does_not_follow_replacement_output(qt_test_scope, jobs, tmp_path, replacement_job):
    from core.training_evaluation import KEY, review_cell

    dialog = observation_dialog(qt_test_scope, jobs, tmp_path)
    key = dialog.cells[0].key
    dialog.notes.clear()
    dialog.session = review_cell(dialog.session, key, job_id="gen-" + "c" * 32,
                                 output_sha256="d" * 64, favorite=True, notes="Original image")
    dialog.results[key] = [{"job_id": "gen-" + replacement_job * 32, "sha256": "f" * 64,
                            "path": "replacement.png", "comparable": True}]
    dialog.items.setCurrentItem(dialog.items.topLevelItem(1))
    dialog.items.setCurrentItem(dialog.items.topLevelItem(0))
    assert dialog.note_panel.isVisible()
    assert dialog.notes.text() == "" and not dialog.favorite.isChecked()
    assert dialog.session.target_context[KEY]["reviews"][key]["notes"] == "Original image"


def test_two_image_preview_waits_for_both_decodes(qt_test_scope,jobs,tmp_path,monkeypatch):
    from hashlib import sha256
    from PIL import Image
    from PySide6.QtGui import QImage
    from qt_app import training_evaluation_dialog as ui

    session=create_evaluation(template(),prompts=['cube','sphere'],seeds=[42])
    path=tmp_path/'comparison.json'
    digest=save_plan(path,session)
    original=path.read_bytes()
    dialog=TrainingEvaluationDialog(jobs,SimpleNamespace(),template)
    qt_test_scope.show(dialog,size=(1180,790))
    dialog._loaded((session,path,digest))
    for index,(cell,color) in enumerate(zip(dialog.cells,('blue','red'))):
        output=tmp_path/f'{color}.png'
        Image.new('RGB',(32,32),color).save(output)
        dialog.results[cell.key]=[dict(path=str(output),sha256=sha256(output.read_bytes()).hexdigest(),
                                      job_id='gen-'+str(index)*32,comparable=True)]
        dialog.items.topLevelItem(index).setSelected(True)
    monkeypatch.setattr(ui,'matched_results',lambda *args,**kwargs:dialog.results)
    second=(tmp_path/'red.png').read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr(ui,'QImage',SimpleNamespace(
            fromData=lambda raw: QImage() if raw==second else QImage.fromData(raw)))
        dialog.preview_button.click()
        settle(qt_test_scope,lambda:dialog._task is None)
    assert 'cannot be decoded' in dialog.status.text()
    assert not any(view.isVisible() for view in dialog.previews)
    assert dialog.preview_button.isEnabled()
    dialog.preview_button.click()
    settle(qt_test_scope,lambda:dialog._task is None)
    assert all(view.isVisible() for view in dialog.previews)
    assert path.read_bytes()==original


def test_unsaved_observation_blocks_selection_refresh_open_and_close(qt_test_scope,jobs,tmp_path,monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    dialog=observation_dialog(qt_test_scope,jobs,tmp_path)
    asked=[]
    monkeypatch.setattr(QMessageBox,'question',lambda *a:asked.append(a[1]) or QMessageBox.Cancel)
    monkeypatch.setattr('qt_app.training_evaluation_dialog.QFileDialog.getOpenFileName',
        lambda *a:pytest.fail('File picker must not open over unsaved observation'))
    dialog.items.setCurrentItem(dialog.items.topLevelItem(1))
    assert dialog._selection()==[dialog.cells[0].key]
    dialog.refresh_results();dialog._open();dialog.reject()
    assert dialog.isVisible() and dialog._task is None
    assert dialog.notes.text()=='Unsaved observation' and len(asked)>=4
    monkeypatch.setattr(QMessageBox,'question',lambda *a:QMessageBox.Discard)
    dialog.reject();assert not dialog.isVisible()


def test_failed_observation_save_preserves_editor_and_saved_values_reload(qt_test_scope,jobs,tmp_path,monkeypatch):
    from core.training_evaluation import review_cell, KEY
    from PySide6.QtWidgets import QMessageBox
    dialog=observation_dialog(qt_test_scope,jobs,tmp_path)
    monkeypatch.setattr('qt_app.training_evaluation_dialog.matched_results',lambda *a,**kw:dialog.results)
    def fail(*a,**kw):raise ValueError('Saved comparison changed; reopen before saving')
    monkeypatch.setattr('qt_app.training_evaluation_dialog.save_plan',fail)
    dialog._save_note();settle(qt_test_scope,lambda:dialog._task is None)
    assert dialog.notes.text()=='Unsaved observation' and 'changed' in dialog.status.text()
    assert not dialog.session.target_context[KEY]['reviews']
    monkeypatch.setattr(QMessageBox,'question',lambda *a:QMessageBox.Discard)
    dialog.session=review_cell(dialog.session,dialog.cells[0].key,job_id='gen-'+'c'*32,
        output_sha256='d'*64,favorite=True,notes='Saved observation')
    dialog.items.setCurrentItem(dialog.items.topLevelItem(1))
    dialog.items.setCurrentItem(dialog.items.topLevelItem(0))
    assert dialog.notes.text()=='Saved observation' and dialog.favorite.isChecked()


def test_template_is_explicit_and_frozen_and_queue_requires_separate_dispatch(qt_test_scope,jobs,tmp_path):
    source=[template()]
    dialog=TrainingEvaluationDialog(jobs,SimpleNamespace(history=lambda **_kwargs:[],root=tmp_path),lambda:source[0])
    qt_test_scope.show(dialog,size=(1180,790))
    assert not dialog.create.isEnabled()
    dialog._use_template();assert dialog.create.isEnabled()
    assert '512 × 512' in dialog.template_details.text() and 'Synthetic base' in dialog.template_details.text()
    source[0]=source[0].revise({'steps':25})
    assert dialog._template_plan.request.steps==20
    session=create_evaluation(dialog._template_plan,prompts=['cube'],seeds=[42])
    path=tmp_path/'session.json';digest=save_plan(path,session)
    dialog._loaded((session,path,digest))
    assert not dialog.open_generate.isVisible() and not dialog.create.isEnabled()
    sent=[];dialog.batchRequested.connect(sent.append)
    dialog._queue_missing();settle(qt_test_scope,lambda:dialog._task is None)
    assert len(sent)==1 and sent[0][1].exists()
    assert sent[0][0]['candidates'][0]['state']=='pending'


def test_save_before_switch_keeps_original_cell_and_continues_selection(qt_test_scope,jobs,tmp_path,monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from core.training_evaluation import KEY
    from core.generation_planning import load_plan
    dialog=observation_dialog(qt_test_scope,jobs,tmp_path)
    original=dialog.cells[0].key;target=dialog.cells[1].key
    monkeypatch.setattr(QMessageBox,'question',lambda *a:QMessageBox.Save)
    monkeypatch.setattr('qt_app.training_evaluation_dialog.matched_results',lambda *a,**kw:dialog.results)
    dialog.items.setCurrentItem(dialog.items.topLevelItem(1))
    settle(qt_test_scope,lambda:dialog._task is None)
    assert dialog.session.target_context[KEY]['reviews'][original]['notes']=='Unsaved observation'
    saved=load_plan(dialog.path).target_context[KEY]['reviews']
    assert saved[original]['notes']=='Unsaved observation' and target not in saved
    assert not dialog._evaluation_source_held
    assert dialog._selection()==[target] and dialog.notes.text()==''
    assert not dialog.has_unsaved_changes()


@pytest.mark.parametrize('shell_close',[False,True])
def test_saved_close_continuation_only_follows_explicit_shell_request(qt_test_scope,jobs,tmp_path,monkeypatch,shell_close):
    from PySide6.QtWidgets import QMessageBox
    dialog=observation_dialog(qt_test_scope,jobs,tmp_path)
    emitted=[];dialog.editorCloseReady.connect(lambda:emitted.append('saved shell close'))
    monkeypatch.setattr(QMessageBox,'question',lambda *a:QMessageBox.Save)
    monkeypatch.setattr('qt_app.training_evaluation_dialog.matched_results',lambda *a,**kw:dialog.results)
    (dialog.request_shell_close if shell_close else dialog.reject)()
    settle(qt_test_scope,lambda:dialog._task is None)
    assert not dialog.isVisible()
    assert bool(emitted)==shell_close
