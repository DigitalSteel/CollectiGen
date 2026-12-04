"""Synthetic library-refresh consumers use the same bounded capture contract."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core.dataset_manager import DatasetManager
from core.image_record import ImageRecord
from test_history_initialization import history_rig,Metadata


def test_dataset_refresh_worker_captures_exact_current_inventory(history_rig,monkeypatch):
    from qt_app.workers import DatasetRefreshWorker
    rig=history_rig
    monkeypatch.setattr("core.image_authority_initialization.MetadataSyncService",Metadata)
    rig.settings.auto_run_wd_on_managed_images=False
    rig.settings.auto_run_joy_on_managed_images=False
    rig.settings.auto_import_source_evidence=False
    worker=DatasetRefreshWorker(DatasetManager(),rig.images[0].parent,True,
        settings=rig.settings,history_configuration=rig.config)
    results=[]; errors=[]
    worker.authority_initialization_complete.connect(results.append)
    worker.failed.connect(errors.append)
    worker.run()
    assert not errors and len(results)==1
    assert results[0].created==3 and results[0].failed==0
    assert {entry["image"] for entry in results[0].history_coverage}=={str(image) for image in rig.images}
    assert all(entry["version_ids"] for entry in results[0].history_coverage)


def test_dataset_refresh_external_scope_never_broadens_capture(history_rig,monkeypatch):
    from qt_app.workers import DatasetRefreshWorker
    rig=history_rig
    monkeypatch.setattr("core.image_authority_initialization.MetadataSyncService",Metadata)
    worker=DatasetRefreshWorker(DatasetManager(),rig.images[0].parent,True,
        settings=rig.settings,history_configuration=rig.config,
        managed_paths=rig.images[:1],refresh_external_evidence=True,run_automatic_ai=False)
    results=[]; errors=[]
    worker.authority_initialization_complete.connect(results.append)
    worker.failed.connect(errors.append)
    worker.run()
    assert not errors and results[0].total==1 and results[0].created==1
    assert not rig.images[1].with_suffix(".tags.json").exists()
    assert results[0].history_coverage[0]["image"]==str(rig.images[0])


def test_native_worker_rejects_a_legacy_checkpoint_before_saved_writes(history_rig,monkeypatch):
    from qt_app.workers import DatasetRefreshWorker
    rig=history_rig
    monkeypatch.setattr("core.image_authority_initialization.MetadataSyncService",Metadata)
    checkpoint=Mock()
    worker=DatasetRefreshWorker(DatasetManager(),rig.images[0].parent,True,
        settings=rig.settings,history_configuration=rig.config,
        external_evidence_checkpoint_service=checkpoint,
        external_evidence_checkpoint_session=SimpleNamespace(completed_paths=set(rig.images),current_paths=()),
        managed_paths=rig.images,refresh_external_evidence=True,run_automatic_ai=False)
    errors=[]; worker.failed.connect(errors.append); worker.run()
    assert errors and "legacy checkpoint" in errors[0]
    assert all(not image.with_suffix(".tags.json").exists() for image in rig.images)
    checkpoint.checkpoint.assert_not_called()


def _refresh_window(rig,monkeypatch):
    from core import AppSettings,FederatedDatasetManager
    from core.library_profiles import LibraryProfile,LibraryProfileRegistry
    from core.history_configuration import HistoryConfigurationService,stage_binding,source_signature
    source=rig.images[0].parent
    profile=LibraryProfile.create("Synthetic library",source,stable_id="synthetic")
    settings=AppSettings(); settings.set_library_registry(LibraryProfileRegistry((profile,)),active_library_id=profile.stable_id)
    settings_path=rig.root/"library-settings.json"; settings.save(settings_path)
    zone=rig.root/"library-private"
    binding=stage_binding(settings,{},"library:synthetic",zone,zone/"history",private_local=True)
    settings.update_history_storage(binding,expected={},expected_sources=source_signature(settings),path=settings_path)
    configuration=HistoryConfigurationService(settings,settings_path=settings_path)
    dataset=FederatedDatasetManager(settings.library_registry(),preferred_library_id=profile.stable_id)
    manager=dataset.manager(profile.stable_id); manager.root=source; manager.images=list(rig.images)
    monkeypatch.setattr(dataset,"storage_availability",lambda path:SimpleNamespace(ready_for_write=True))
    state=SimpleNamespace(dataset=dataset,history_configuration=configuration,knowledge=None,
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock())
    return SimpleNamespace(settings=settings,state=state,_scan_thread=None,
        _library_scan_active=False,_last_library_outcome="",_update_recommended=Mock(),
        _start_next_library_refresh=Mock(),_refresh_library_scope_label=Mock(),choose_library=Mock())


def test_native_external_refresh_skips_legacy_checkpoint_before_worker(history_rig,monkeypatch):
    from core.external_evidence_import import ExternalEvidenceImportPlanningService
    from qt_app import main_window as module
    rig=history_rig; window=_refresh_window(rig,monkeypatch)
    plan=ExternalEvidenceImportPlanningService().build(rig.images[:1],scope_label="Exact synthetic selection",mode="all")
    monkeypatch.setattr(module,"ExternalEvidenceImportCheckpointService",Mock(side_effect=AssertionError("Native legacy checkpoint")))
    module.TagManagerWindow.refresh_library(window,external_evidence_plan=plan)
    assert window._library_refresh_paths_by_id=={"synthetic":[rig.images[0]]}
    assert window._library_refresh_evidence_checkpoint_session is None
    assert window._library_refresh_history_configuration is window.state.history_configuration
    window._start_next_library_refresh.assert_called_once()


def test_changed_history_configuration_holds_before_checkpoint_or_job(history_rig,monkeypatch):
    from core.external_evidence_import import ExternalEvidenceImportPlanningService
    from qt_app import main_window as module
    from core.history_configuration import HistoryBindingResult
    rig=history_rig; window=_refresh_window(rig,monkeypatch)
    plan=ExternalEvidenceImportPlanningService().build(rig.images[:1],scope_label="Exact synthetic selection",mode="all")
    window.state.history_configuration=SimpleNamespace(resolve=lambda **kw:HistoryBindingResult("needs_review","Review changed source"))
    monkeypatch.setattr(module.QMessageBox,"information",Mock())
    module.TagManagerWindow.refresh_library(window,external_evidence_plan=plan)
    window.state.begin_long_operation.assert_not_called()
    window._start_next_library_refresh.assert_not_called()
    assert "history" in module.QMessageBox.information.call_args.args[1].lower()
