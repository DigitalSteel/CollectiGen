"""Synthetic registered Training result to retained Generation plan handoff."""

from threading import Event
from time import monotonic, sleep
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QListWidget, QPushButton, QVBoxLayout, QWidget

from core.background_jobs import BackgroundJobManager
from core.generation_execution import GenerationExecutionService, SwarmLocalAdapter
from qt_app import generation_workflow
from qt_app.generation_dialog import GenerationDialog
from qt_app.generation_page import GenerationPage
from qt_app.training_workflow_controller import TrainingWorkflowController


RESOURCE_ID = 'sha256:' + 'c' * 64


def _until(scope, predicate):
    deadline = monotonic() + 5
    while not predicate() and monotonic() < deadline:
        scope.settle()
        sleep(.005)
    assert predicate()


@pytest.fixture
def workspace(qt_test_scope, monkeypatch, tmp_path):
    jobs = BackgroundJobManager()
    host = QWidget()
    host.state = SimpleNamespace(jobs=jobs,
        settings=SimpleNamespace(library_registry=lambda: None))
    host.navigation = QListWidget(host)
    host.navigation.addItems([str(index) for index in range(8)])
    host.open_swarm_setup = lambda: None
    host.generation_page = GenerationPage(host)
    QVBoxLayout(host).addWidget(host.generation_page)
    qt_test_scope.show(host)
    controller = TrainingWorkflowController(jobs, host)
    monkeypatch.setattr(generation_workflow, 'USER_DATA_DIR', tmp_path)
    monkeypatch.setattr(generation_workflow, 'MODEL_RESOURCES_PATH', tmp_path / 'synthetic-registry.json')
    monkeypatch.setattr(GenerationDialog, 'load_history', lambda self, **_kwargs: None)
    monkeypatch.setattr(GenerationExecutionService, 'submit',
        lambda *_args, **_kwargs: pytest.fail('Generation execution must remain explicit'))
    monkeypatch.setattr(SwarmLocalAdapter, 'probe',
        lambda *_args, **_kwargs: pytest.fail('No generator transport should start'))
    try:
        yield qt_test_scope, host, controller
    finally:
        controller.request_background_shutdown()
        for dialog in tuple(host.generation_page._dialogs):
            dialog.close()
        jobs.shutdown()
        qt_test_scope.settle()


def _lineage(controller, host):
    verified = SimpleNamespace(receipt={
        'output': {'resource_id': RESOURCE_ID},
        'lineage': [{'operation': 'training', 'package_fingerprint': 'd' * 64}],
    })
    controller._lineage(SimpleNamespace(_outcome=SimpleNamespace(
        resource_id=RESOURCE_ID, verified=verified)))
    review, = controller.open_reviews()
    button = next(button for button in review.findChildren(QPushButton)
                  if button.text() == 'Open Generation Plan')
    assert review.parent() is host
    return review, button


def _draft(host):
    generation_workflow.open_generation_workspace(host)
    dialog = host.generation_page.active_workspace()
    assert dialog is host._generation_dialog
    dialog.positive.setPlainText('Retained synthetic prompt')
    return dialog, dialog.plan.to_dict()


def test_registered_training_lora_opens_separate_plan_after_lookup(workspace, monkeypatch):
    scope, host, controller = workspace
    first, first_plan = _draft(host)
    entered, release = Event(), Event()
    def snapshot():
        entered.set()
        assert release.wait(5)
        return {'resources': {RESOURCE_ID: {
            'identity': {'resource_id': RESOURCE_ID}, 'locations': [],
            'declarations': [{'role': 'lora', 'family': 'SDXL', 'authority': 'user_declared'}],
            'lineage': [{'operation': 'training', 'package_fingerprint': 'd' * 64}],
        }}}, 'e' * 64
    monkeypatch.setattr(generation_workflow, 'ModelResourceRegistry',
        lambda _path: SimpleNamespace(snapshot=snapshot))
    review, button = _lineage(controller, host)
    assert host.generation_page._dialogs == [first] and review in controller.open_reviews()
    try:
        button.click()
        assert entered.wait(3)
        assert review in controller.open_reviews()
        assert host.generation_page._dialogs == [first]
        release.set()
        _until(scope, lambda: len(host.generation_page._dialogs) == 2)
        second = host.generation_page.active_workspace()
        assert second is not first and second is host._generation_dialog
        assert review not in controller.open_reviews()
        assert first in host.generation_page._dialogs and first.plan.to_dict() == first_plan
        assert second.plan.request.model_hash == ''
        resource, = second.plan.request.resources
        assert resource.role == 'lora' and resource.source_id == RESOURCE_ID
        assert resource.hashes == {'sha256': 'c' * 64}
        assert resource.provenance['lineage'] == [
            {'operation': 'training', 'package_fingerprint': 'd' * 64}]
        assert second.receipt is None and second._submitted_job_id == ''
    finally:
        release.set()


@pytest.mark.parametrize('case', ['removed', 'role_changed'])
def test_unavailable_registered_training_identity_keeps_lineage_and_draft(
        workspace, monkeypatch, case):
    scope, host, controller = workspace
    first, first_plan = _draft(host)
    record = {'identity': {'resource_id': RESOURCE_ID}, 'locations': [],
        'declarations': [{'role': 'checkpoint', 'family': 'SDXL'}], 'lineage': []}
    resources = {} if case == 'removed' else {RESOURCE_ID: record}
    monkeypatch.setattr(generation_workflow, 'ModelResourceRegistry',
        lambda _path: SimpleNamespace(snapshot=lambda: ({'resources': resources}, 'e' * 64)))
    messages = []
    monkeypatch.setattr(generation_workflow.QMessageBox, 'information',
        lambda _parent, title, message: messages.append((title, message)))
    review, button = _lineage(controller, host)
    button.click()
    _until(scope, lambda: bool(messages))
    assert messages[0][0] == 'Generation planning unavailable'
    assert review in controller.open_reviews() and review.isVisible()
    assert host.generation_page._dialogs == [first]
    assert host._generation_dialog is first and first.plan.to_dict() == first_plan
    assert first.receipt is None and first._submitted_job_id == ''
