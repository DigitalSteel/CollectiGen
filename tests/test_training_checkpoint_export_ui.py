"""Checkpoint action scope and asynchronous export/registration reviews."""
from types import SimpleNamespace
from pathlib import Path

from qt_app.training_checkpoint_export_dialog import TrainingCheckpointExportDialog
from qt_app.training_run_dialog import TrainingRunDialog
from test_training_run_dialog import prepared,Service,jobs,settle


def test_checkpoint_export_waits_for_stopped_run_and_exact_selection(qt_test_scope,jobs,tmp_path):
    plan,contract=prepared(tmp_path);service=Service('cancelled')
    dialog=TrainingRunDialog(plan,contract,jobs,object(),expected_registry='a'*64,service=service)
    qt_test_scope.show(dialog)
    sent=[];dialog.checkpointExportRequested.connect(sent.append)
    assert not dialog.export_checkpoint_button.isEnabled()
    dialog.start_button.click();settle(qt_test_scope,lambda:dialog._task is None)
    assert dialog.export_checkpoint_button.isEnabled()
    dialog.export_checkpoint_button.click()
    assert len(sent)==1 and sent[0]==dialog.checkpoint_picker.currentData()
    sent[0]['step']=99
    assert dialog.checkpoint_picker.currentData()['step']!=99


def test_export_then_explicit_registry_review_and_registration(qt_test_scope,jobs,tmp_path,monkeypatch):
    import qt_app.training_checkpoint_export_dialog as module
    plan,contract=prepared(tmp_path)
    registry=SimpleNamespace(snapshot=lambda:({'resources':{}},'a'*64))
    dialog=TrainingCheckpointExportDialog(plan,contract,{'step':1,'epoch':1},registry,jobs)
    qt_test_scope.show(dialog)
    output=tmp_path/'export.safetensors'
    monkeypatch.setattr(module.QFileDialog,'getSaveFileName',lambda *a:(str(output),''))
    calls=[]
    monkeypatch.setattr(module,'export_checkpoint',lambda *a,**kw:SimpleNamespace(path=output,sha256='b'*64))
    monkeypatch.setattr(module,'register_checkpoint_export',lambda *a,**kw:(calls.append(kw) or 'sha256:'+'b'*64))
    assert not dialog.register_button.isEnabled()
    validations=[];dialog.validationRequested.connect(validations.append)
    comparisons=[];dialog.evaluationRequested.connect(comparisons.append)
    assert not dialog.validation_button.isEnabled() and not dialog.evaluation_button.isEnabled()
    dialog.export_button.click();settle(qt_test_scope,lambda:dialog._task is None)
    assert dialog.review_button.isEnabled() and not dialog.register_button.isEnabled() and not calls
    dialog.validation_button.click()
    assert validations[0][0]==dialog.previous and validations[0][1] is dialog.export
    validations[0][0]['step']=99
    assert dialog.previous['step']==1
    dialog.review_button.click();settle(qt_test_scope,lambda:dialog._task is None)
    assert dialog.register_button.isEnabled() and not calls
    dialog.register_button.click();settle(qt_test_scope,lambda:dialog._task is None)
    assert calls[0]['expected_registry']=='a'*64 and dialog.generate_button.isEnabled()
    dialog.evaluation_button.click()
    assert comparisons==['sha256:'+'b'*64]
