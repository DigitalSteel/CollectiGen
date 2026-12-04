"""Held-out review: no implicit GPU work, candidate refusal, report/recovery states."""
from __future__ import annotations

import hashlib
from pathlib import Path
import threading
from types import SimpleNamespace

from core.training_process import TrainingProcessResult
from core.training_validation import TrainingValidationOutcome
from qt_app.training_validation_dialog import TrainingValidationDialog
from test_training_run_dialog import prepared, jobs, settle


def _report():
    return {'values': [{'stable_id': 'synthetic-a', 'mse_by_timestep': [0.5, 0.75]},
                       {'stable_id': 'synthetic-b', 'mse_by_timestep': [0.25, 1.0]}],
        'mean_mse': 0.625, 'elapsed_seconds': 3.5, 'peak_cuda_memory_bytes': 1048576}


def _dialog(qt_test_scope, jobs, tmp_path, monkeypatch, *, qualified):
    import qt_app.training_validation_dialog as module
    plan, contract = prepared(tmp_path)
    contract['review']['images']['roles']['validation'] = 2
    contract['process']['inventories'] = [
        {'purpose': purpose, 'root': str(tmp_path / purpose),
         'manifest_path': str(tmp_path / purpose / 'manifest.json')}
        for purpose in ('source_inventory', 'environment_inventory',
                        'python_base_inventory', 'package_inventory')]
    selected = ({'anchor_sha256': 'a' * 64}, SimpleNamespace(path=tmp_path / 'synthetic.safetensors'))
    request = {'cases': [{'seed': 123, 'stable_id': 'synthetic-a'},
                         {'seed': 456, 'stable_id': 'synthetic-b'}],
        'qualification': 'product'}
    monkeypatch.setattr(module, 'request_for_checkpoint_export', lambda *a, **k: request)
    monkeypatch.setattr(module, 'qualified_profile', lambda: {'profile': 'synthetic'} if qualified else None)
    monkeypatch.setattr(module, '_qualification_matches_request', lambda *a: None)
    class Service:
        calls = []
        def prepare(self, *a, **k):
            self.calls.append('prepare')
            return SimpleNamespace(plan=SimpleNamespace(fingerprint='f' * 64, destination=tmp_path),
                candidate=False, request=request, review_path=tmp_path / 'review.json',
                review_sha256='d' * 64)
        def execute(self, prepared, jobs, *, confirmed_fingerprint, should_cancel):
            self.calls.append('execute')
            assert confirmed_fingerprint == prepared.plan.fingerprint
            return TrainingValidationOutcome('complete', 'Synthetic measurement complete.',
                TrainingProcessResult('exited_unverified', tmp_path, '', 0, True, 'e' * 64), _report())
        def recover(self, prepared):
            self.calls.append('recover')
            return TrainingValidationOutcome('complete', 'Retained synthetic measurement rechecked.',
                TrainingProcessResult('exited_unverified', tmp_path, '', 0, True, 'e' * 64), _report())
    service = Service()
    dialog = TrainingValidationDialog(plan, contract, selected, jobs,
        evaluation_root=tmp_path, service=service)
    qt_test_scope.show(dialog)
    return dialog, service


def test_unqualified_readiness_exposes_scope_without_start(qt_test_scope, jobs, tmp_path, monkeypatch):
    dialog, service = _dialog(qt_test_scope, jobs, tmp_path, monkeypatch, qualified=False)
    assert not dialog.start_button.isEnabled()
    dialog.check_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    assert '2 exact Validation' in dialog.detail.text()
    assert 'no independent native qualification' in dialog.status.text()
    assert not dialog.prepare_button.isEnabled() and not dialog.start_button.isEnabled()
    assert not service.calls


def test_explicit_review_start_report_and_reopen(qt_test_scope, jobs, tmp_path, monkeypatch):
    dialog, service = _dialog(qt_test_scope, jobs, tmp_path, monkeypatch, qualified=True)
    retained = []
    dialog.reviewRetained.connect(retained.append)
    dialog.check_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog.prepare_button.isEnabled() and service.calls == []
    dialog.prepare_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    assert service.calls == ['prepare'] and dialog.start_button.isEnabled()
    assert len(retained) == 1 and retained[0]['outcome'] is None
    assert 'Retained review:' in dialog.status.text()
    dialog.start_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    assert service.calls == ['prepare', 'execute']
    assert dialog.table.rowCount() == 2 and dialog.chart.values == (0.375, 0.875)
    assert 'not image quality' in dialog.summary.text()
    assert retained[-1]['outcome'].status == 'complete'
    dialog.recover_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    assert service.calls[-1] == 'recover' and 'rechecked' in dialog.status.text()


def test_candidate_review_never_enables_product_start(qt_test_scope, jobs, tmp_path, monkeypatch):
    dialog, service = _dialog(qt_test_scope, jobs, tmp_path, monkeypatch, qualified=True)
    dialog._prepared = SimpleNamespace(candidate=True, request={'qualification': 'candidate_only'})
    dialog._phase = 'prepared'; dialog._update()
    assert not dialog.start_button.isEnabled()
    dialog.start_button.click()
    assert not service.calls


def test_qualified_evaluator_for_other_selection_does_not_enable_prepare(
        qt_test_scope, jobs, tmp_path, monkeypatch):
    import qt_app.training_validation_dialog as module
    dialog, service = _dialog(qt_test_scope, jobs, tmp_path, monkeypatch, qualified=True)
    def mismatch(*args):
        raise module.TrainingValidationError('validation_native_qualification_not_for_selection')
    monkeypatch.setattr(module, '_qualification_matches_request', mismatch)
    dialog.check_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    assert 'does not cover this selected base' in dialog.status.text()
    assert not dialog.prepare_button.isEnabled() and not dialog.start_button.isEnabled()
    assert not service.calls


def test_restart_reopens_exact_review_off_ui_without_original_run_or_gpu(
        qt_test_scope, jobs, tmp_path, monkeypatch):
    import qt_app.training_validation_dialog as module
    review = tmp_path / 'saved.validation-review.json'
    receipt_sha = 'a' * 64
    prepared = SimpleNamespace(plan=SimpleNamespace(destination=tmp_path),
        candidate=False, request={'qualification': 'product'})
    ui_thread = threading.get_ident()
    restored = []
    def restore(path, digest):
        restored.append((path, digest, threading.get_ident()))
        return prepared
    monkeypatch.setattr(module, 'restore_prepared', restore)
    class Service:
        def __init__(self): self.calls = []
        def recover(self, value):
            self.calls.append(('recover', value, threading.get_ident()))
            return TrainingValidationOutcome('complete', 'Exact retained report rechecked.',
                TrainingProcessResult('exited_unverified', tmp_path, '', 0, True, 'e' * 64), _report())
        def execute(self, *args, **kwargs):
            raise AssertionError('A restart must not launch GPU evaluation')
    service = Service()
    dialog = TrainingValidationDialog.open_retained(review, receipt_sha, jobs, service=service)
    assert restored == []
    assert dialog.plan is None and dialog.selected is None
    assert not dialog.check_button.isEnabled() and not dialog.start_button.isEnabled()
    qt_test_scope.show(dialog)
    settle(qt_test_scope, lambda: dialog._task is None and bool(restored))
    assert len(restored) == 1 and restored[0][:2] == (review, receipt_sha)
    assert restored[0][2] != ui_thread
    assert service.calls[0][:2] == ('recover', prepared)
    assert service.calls[0][2] != ui_thread
    assert dialog.chart.values == (0.375, 0.875)
    assert dialog.table.rowCount() == 2
    assert 'rechecked' in dialog.status.text()


def test_restart_changed_review_is_visible_recoverable_error(
        qt_test_scope, jobs, tmp_path, monkeypatch):
    import qt_app.training_validation_dialog as module
    def restore(path, digest):
        raise ValueError('validation_review_changed')
    monkeypatch.setattr(module, 'restore_prepared', restore)
    dialog = TrainingValidationDialog.open_retained(tmp_path / 'changed.validation-review.json',
        'b' * 64, jobs)
    qt_test_scope.show(dialog)
    settle(qt_test_scope, lambda: dialog._task is None and
        'validation_review_changed' in dialog.status.text())
    assert dialog.recover_button.isEnabled()
    assert not dialog.start_button.isEnabled()


def test_user_selected_review_captures_bounded_hash_off_ui_then_pins_it(
        qt_test_scope, jobs, tmp_path, monkeypatch):
    import qt_app.training_validation_dialog as module
    review = tmp_path / 'chosen.validation-review.json'
    review.write_bytes(b'synthetic selected review')
    expected = hashlib.sha256(review.read_bytes()).hexdigest()
    prepared = SimpleNamespace(plan=SimpleNamespace(destination=tmp_path),
        candidate=False, request={'qualification': 'product'})
    ui_thread = threading.get_ident()
    read_threads, restored = [], []
    canonical_read = module._read
    def read(path, *, limit):
        read_threads.append(threading.get_ident())
        assert path == review and limit == module.MAX_REQUEST
        return canonical_read(path, limit=limit)
    def restore(path, digest):
        restored.append((path, digest, threading.get_ident()))
        return prepared
    monkeypatch.setattr(module, '_read', read)
    monkeypatch.setattr(module, 'restore_prepared', restore)
    class Service:
        def recover(self, value):
            assert value is prepared
            return TrainingValidationOutcome('complete', 'Chosen review rechecked.',
                TrainingProcessResult('exited_unverified', tmp_path, '', 0, True, 'e' * 64), _report())
        def execute(self, *args, **kwargs):
            raise AssertionError('A selected review must not launch evaluation')
    dialog = TrainingValidationDialog.open_retained(review, jobs=jobs, service=Service())
    qt_test_scope.show(dialog)
    settle(qt_test_scope, lambda: dialog._task is None and bool(restored))
    assert read_threads and all(thread != ui_thread for thread in read_threads)
    assert restored == [(review, expected, restored[0][2])]
    assert restored[0][2] != ui_thread
    assert dialog.retained_review == (review, expected)
    assert dialog.table.rowCount() == 2


def test_user_selected_oversized_review_is_refused_before_restore(
        qt_test_scope, jobs, tmp_path, monkeypatch):
    import qt_app.training_validation_dialog as module
    review = tmp_path / 'oversized.validation-review.json'
    review.write_bytes(b'x' * (module.MAX_REQUEST + 1))
    monkeypatch.setattr(module, 'restore_prepared', lambda *a:
        (_ for _ in ()).throw(AssertionError('An oversized review must not be restored')))
    dialog = TrainingValidationDialog.open_retained(review, jobs=jobs)
    qt_test_scope.show(dialog)
    settle(qt_test_scope, lambda: dialog._task is None and 'size bound' in dialog.status.text())
    assert dialog.recover_button.isEnabled() and not dialog.start_button.isEnabled()
