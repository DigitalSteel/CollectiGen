"""Shared training ownership with generated Qt state and no application data."""
import ast
from copy import deepcopy
import os
from pathlib import Path
from threading import get_ident
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QWidget

from core import paths
from core import training_execution
from core import training_execution_readiness
from core import training_run_index
from core import training_setup_resources
from core import training_setup_selection
from core.training_workflow import TrainingWorkflowService
from qt_app import training_workflow_controller as module
from test_training_execution_setup_dialog import Service as PreparationService, locations, package
from test_training_run_dialog import Service as RunService, jobs, prepared, settle


def shared(scope, jobs, tmp_path, monkeypatch):
    root = tmp_path / 'synthetic-app-state'
    monkeypatch.setattr(paths, 'USER_DATA_DIR', root)
    parent = QWidget()
    scope.show(parent)
    state = SimpleNamespace(jobs=jobs)
    return state, parent, root


def test_factory_keeps_one_shell_owned_controller_without_constructor_io(qt_test_scope, jobs, tmp_path, monkeypatch):
    state, shell, root = shared(qt_test_scope, jobs, tmp_path, monkeypatch)
    alternate_parent = QWidget()
    qt_test_scope.show(alternate_parent)
    def forbidden(*_args, **_kwargs):
        pytest.fail('Shared training construction attempted filesystem I/O')
    with monkeypatch.context() as guarded:
        for name in ('open', 'stat', 'read_bytes', 'read_text', 'mkdir'):
            guarded.setattr(Path, name, forbidden)
        guarded.setattr(os, 'open', forbidden)
        guarded.setattr(os, 'scandir', forbidden)
        guarded.setattr(training_run_index, '_read_optional', forbidden)
        guarded.setattr(training_setup_resources, '_read_json', forbidden)
        guarded.setattr(training_setup_selection, '_read_optional', forbidden)
        first = module.shared_training_workflow(state, shell)
        second = module.shared_training_workflow(state, alternate_parent)
        workflow = first.workflow_factory()
    assert first is second is state._training_workflow_controller
    assert first.parent() is shell
    assert first.jobs is workflow.jobs is jobs
    assert not first.dialogs and not first.has_active_background_work()
    assert not root.exists()


def test_default_services_share_index_and_keep_saved_resolver_lazy(qt_test_scope, jobs, tmp_path, monkeypatch):
    state, shell, root = shared(qt_test_scope, jobs, tmp_path, monkeypatch)
    value = module.shared_training_workflow(state, shell)
    first, second = value.workflow_factory(), value.workflow_factory()
    assert isinstance(value.run_index, training_run_index.TrainingRunIndex)
    assert value.run_index.path == root / 'training-runs.json'
    assert isinstance(value.run_service, training_execution.TrainingExecutionService)
    assert value.run_service.run_index is value.run_index
    assert isinstance(first, TrainingWorkflowService) and first is not second
    assert isinstance(first.readiness, training_execution_readiness.TrainingExecutionReadinessService)
    assert first.readiness is not second.readiness
    assert first.readiness.run_index is second.readiness.run_index is value.run_index
    assert first.preparation_root == second.preparation_root == root / 'training-preparation'
    assert isinstance(value.saved_setup, training_setup_resources.SavedTrainingSetupResolver)
    assert value.saved_setup.selection.path == root / 'training-setup.json'
    assert value.saved_setup.profile_path == training_setup_resources.RUNTIME_PROFILE
    dialog = value.prepare(package(), object(), object())
    assert dialog.saved_setup is value.saved_setup
    assert dialog.service.readiness.run_index is value.run_index
    assert dialog._task is None and dialog.saved_setup_button.isEnabled()
    assert not root.exists()
    value.request_background_shutdown()


def test_saved_setup_load_is_explicit_background_work_for_fresh_preparation_only(qt_test_scope, jobs, tmp_path):
    shell = QWidget()
    qt_test_scope.show(shell)
    callback_threads = []
    request = {**locations(tmp_path), 'run_name': 'new-reviewed-run', 'checkpoint_interval': 3}
    service = PreparationService()
    def saved(*, should_cancel, progress):
        assert not should_cancel()
        callback_threads.append(get_ident())
        progress(1, 1, 'Generated saved setup')
        return deepcopy(request)
    value = module.TrainingWorkflowController(jobs, shell,
        workflow_factory=lambda: service, saved_setup=saved)
    fresh = value.prepare(package(), object(), object())
    assert fresh.saved_setup is saved and not callback_threads and not service.calls
    fresh.saved_setup_button.click()
    settle(qt_test_scope, lambda: fresh._task is None)
    assert len(callback_threads) == 1 and callback_threads[0] != get_ident()
    assert fresh.run_name.text() == request['run_name']
    assert fresh.checkpoint_interval.value() == 3
    assert not service.calls and fresh.preparation is None

    previous = {'sequence': 2, 'step': 3}
    contract = {'continuation': {'contract': {'settings': {'max_train_steps': 8}}},
        'process': {'inputs': [{'purpose': 'native_readiness_receipt', 'slot': '0',
            'path': str(tmp_path / 'original-native.json'), 'sha256': 'a' * 64}]}}
    # Drive the real run-to-resume transition: original software locations stay
    # visible and the new destination name requires another explicit choice.
    run = SimpleNamespace(contract=contract, status=fresh.status)
    value._resume(run, package(), object(), object(), request, previous)
    resumed = next(dialog for dialog in value.dialogs if dialog is not fresh)
    assert isinstance(resumed.service, module._ResumeService)
    assert resumed.saved_setup is None and not resumed.saved_setup_button.isEnabled()
    resumed.saved_setup_button.click()
    resumed._load_saved_setup()
    qt_test_scope.settle()
    assert len(callback_threads) == 1 and not service.calls
    assert resumed.run_name.text() == ''
    for key, expected in locations(tmp_path).items():
        assert getattr(resumed, key).text() == expected
    assert request['run_name'] == 'new-reviewed-run' and previous == {'sequence': 2, 'step': 3}
    value.request_background_shutdown()


class _ShellBase:
    """Only the collaborators used by the real closeEvent method."""
    def __init__(self, state):
        self.state = state
        self._scan_worker = self._scan_thread = None
        self.ui_test = True
        self._pending_dataset_page_actions = []
        self.events, self.messages, self.completed = [], [], []

    def statusBar(self):
        return SimpleNamespace(showMessage=self.messages.append)

    def close(self):
        event = QCloseEvent()
        self.events.append(event)
        self.closeEvent(event)
        return event.isAccepted()

    def _finish_knowledge_editor_wait(self):
        self.completed.append('editor-wait-finished')

    def closeEvent(self, event):
        self.completed.append('shell-closed')
        event.accept()


@pytest.fixture
def shell_type():
    # Execute the entire current method unchanged. Importing the full window
    # would load unrelated page graphs; constructing it would read app data.
    source = Path(__file__).resolve().parents[1] / 'qt_app/main_window.py'
    tree = ast.parse(source.read_text(encoding='utf-8'), filename=str(source))
    window = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                  and node.name == 'TagManagerWindow')
    method = next(node for node in window.body if isinstance(node, ast.FunctionDef)
                  and node.name == 'closeEvent')
    wrapper = ast.ClassDef(name='SyntheticShell', bases=[ast.Name(id='_ShellBase', ctx=ast.Load())],
        keywords=[], body=[method], decorator_list=[], type_params=[])
    compiled = ast.fix_missing_locations(ast.Module(body=[wrapper], type_ignores=[]))
    namespace = {'_ShellBase': _ShellBase, 'QCloseEvent': QCloseEvent}
    exec(compile(compiled, str(source), 'exec'), namespace)
    return namespace['SyntheticShell']


def test_real_shell_close_waits_for_shared_training_owner_then_closes_once(qt_test_scope, jobs, tmp_path, monkeypatch, shell_type):
    state, parent, _root = shared(qt_test_scope, jobs, tmp_path, monkeypatch)
    shutdown = []
    state.shutdown_background_jobs = lambda **kwargs: shutdown.append(kwargs)
    value = module.shared_training_workflow(state, parent)
    service = RunService('cancelled')
    service.wait = True
    value.run_service = service
    plan, contract = prepared(tmp_path)
    dialog = value._run(SimpleNamespace(plan=plan, contract=contract), package(), object(), object(), {})
    shell = shell_type(state)
    dialog.start_button.click()
    try:
        settle(qt_test_scope, service.entered.is_set)
        assert not shell.close()
        settle(qt_test_scope, service.cancel_seen.is_set)
        assert value.has_active_background_work() and dialog in value.dialogs
        assert not shutdown and not shell.completed
        assert not shell.close()  # Repeated close must not add another callback.
        assert all(not event.isAccepted() for event in shell.events)
        assert 'retaining its recovery evidence' in shell.messages[-1]
        assert value.prepare(package(), object(), object()) is None
        service.release.set()
        settle(qt_test_scope, lambda: bool(shutdown))
        assert shutdown == [{'wait': True, 'timeout': 2.0}]
        assert shell.completed == ['editor-wait-finished', 'shell-closed']
        assert len(shell.events) == 3 and shell.events[-1].isAccepted()
        value._check_shutdown()
        qt_test_scope.settle()
        assert len(shutdown) == 1
    finally:
        service.release.set()
        settle(qt_test_scope, lambda: not value.has_active_background_work())


@pytest.mark.parametrize('has_controller', [False, True])
def test_shell_with_no_active_training_does_not_invent_a_shutdown_hold(qt_test_scope, jobs, tmp_path, monkeypatch, shell_type, has_controller):
    state, parent, _root = shared(qt_test_scope, jobs, tmp_path, monkeypatch)
    shutdown = []
    state.shutdown_background_jobs = lambda **kwargs: shutdown.append(kwargs)
    if has_controller:
        value = module.shared_training_workflow(state, parent)
        assert not value.has_active_background_work()
    shell = shell_type(state)
    assert shell.close()
    assert shutdown == [{'wait': True, 'timeout': 2.0}]
    assert shell.completed[-1] == 'shell-closed' and not shell.messages
