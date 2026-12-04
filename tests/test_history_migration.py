"""Exact legacy upgrades participate in native history without raw rollback."""
import json
from types import SimpleNamespace

import pytest

from core.annotation import SCHEMA_VERSION
from core.history_workflow import HistoryCaptureOperation
from core.image_knowledge_history import ImageKnowledgeHistory
from core.image_schema_migration import ImageSchemaMigrationService
from test_history_workflow import capture_rig


@pytest.fixture
def migration_rig(capture_rig):
    rig=capture_rig
    for image in rig.images:
        image.with_suffix(".tags.json").write_text(json.dumps({"schema_version":3,"image":image.name,
            "sdxl_tags":["shirt"],"plain_language":["A synthetic person wearing a shirt."],
            "future_record":{"preserve":[1,2,3]}})+"\n",encoding="utf-8")
    service=ImageSchemaMigrationService()
    operation=HistoryCaptureOperation(rig.configuration,rig.images,operation_kind="image_schema_migration")
    plan=service.preview_many(rig.images)
    before={image:image.with_suffix(".tags.json").read_bytes() for image in rig.images}
    return SimpleNamespace(rig=rig,service=service,operation=operation,plan=plan,before=before)


def test_migration_protects_exact_legacy_bytes_in_private_history(migration_rig):
    t=migration_rig
    result=t.service.apply_many(t.plan,root=t.rig.images[0].parent,history_operation=t.operation)
    assert result.upgraded==3 and not result.failed
    assert not (t.rig.images[0].parent/".tagmanager-backups").exists()
    assert len(result.recovery_manifests)==3
    for item in result.history_coverage:
        image=next(path for path in t.rig.images if str(path)==item["image"])
        context=t.operation.context_for(image)
        head=context.store.current_head(context.entity)
        assert head.version_id==item["version_ids"][0] and head.record_schema==SCHEMA_VERSION
        before=context.store.version(context.entity,head.parent_id)
        assert before.record_schema==3
        assert context.store.payload(context.entity,before.snapshot)==t.before[image]
        assert json.loads(image.with_suffix(".tags.json").read_bytes())["future_record"]=={"preserve":[1,2,3]}
    for manifest in result.recovery_manifests:
        assert manifest.is_relative_to(t.rig.history)
        payload=json.loads(manifest.read_text(encoding="utf-8"))
        assert payload["files"][0]["status"]=="verified"


def test_migration_commit_failure_preserves_saved_upgrade_and_stops(migration_rig,monkeypatch):
    t=migration_rig;image=t.rig.images[0];context=t.operation.context_for(image)
    commit=context.store.commit
    monkeypatch.setattr(context.store,"commit",lambda *a:(_ for _ in ()).throw(OSError("Synthetic commit interruption")))
    result=t.service.apply_many(t.plan,root=image.parent,history_operation=t.operation)
    assert result.history_interrupted and result.failed==1 and result.upgraded==0
    assert context.store.has_pending(context.entity)
    assert json.loads(image.with_suffix(".tags.json").read_bytes())["schema_version"]==SCHEMA_VERSION
    assert t.rig.images[1].with_suffix(".tags.json").read_bytes()==t.before[t.rig.images[1]]
    monkeypatch.setattr(context.store,"commit",commit)
    ImageKnowledgeHistory(context.store,authority_guard=context.authority_guard).reconcile(context.entity)
    assert not context.store.has_pending(context.entity)
    assert context.store.current_head(context.entity).operation_id==t.operation.operation_id


def test_pending_migration_holds_before_mutable_load_or_backup(migration_rig,monkeypatch):
    import core.image_schema_migration as module
    t=migration_rig;image=t.rig.images[0];context=t.operation.context_for(image)
    context.store.prepare(context.entity,t.before[image],b'{"pending":"synthetic"}',operation_id="pending-first")
    monkeypatch.setattr(module,"ImageRecord",lambda *a,**k:pytest.fail("Pending migration read mutable record"))
    result=t.service.apply_many(t.plan,root=image.parent,history_operation=t.operation)
    assert result.failed==1 and result.history_interrupted and not result.recovery_manifests
    assert image.with_suffix(".tags.json").read_bytes()==t.before[image]


def test_migration_stale_preview_and_revoked_configuration_never_write(migration_rig):
    t=migration_rig;image=t.rig.images[0]
    raw=t.before[image]+b" "
    image.with_suffix(".tags.json").write_bytes(raw)
    stale=t.service.apply_many(t.plan,root=image.parent,history_operation=t.operation)
    assert stale.history_held and not stale.history_interrupted and not stale.recovery_manifests
    assert image.with_suffix(".tags.json").read_bytes()==raw
    payload=json.loads(t.rig.settings_path.read_bytes())
    next(iter(payload["history_storage"]["bindings"].values()))["enabled"]=False
    t.rig.settings_path.write_text(json.dumps(payload),encoding="utf-8")
    retired=t.service.apply_many(t.plan,root=image.parent,history_operation=t.operation)
    assert retired.history_held and not retired.upgraded


def test_migration_cancel_keeps_committed_members_and_checkpoint_failure_is_separate(migration_rig):
    t=migration_rig;stop=[False]
    def checkpoint(*args):
        stop[0]=True
        raise OSError("Synthetic rebuildable index failure")
    result=t.service.apply_many(t.plan,root=t.rig.images[0].parent,history_operation=t.operation,
        should_cancel=lambda:stop[0],on_complete=checkpoint)
    assert result.cancelled and result.upgraded==1 and result.checkpoint_failed==1
    assert not result.history_interrupted and not result.history_held
    assert t.rig.images[1].with_suffix(".tags.json").read_bytes()==t.before[t.rig.images[1]]


def test_unconfigured_factory_preserves_legacy_backup_behavior(migration_rig):
    t=migration_rig;scopes=[]
    def factory(images):scopes.append(images);return None
    result=t.service.apply_many(t.plan,root=t.rig.images[0].parent,history_operation_factory=factory)
    assert result.upgraded==3 and not result.history_operation_ids
    assert scopes==[t.rig.images]
    assert result.backup_directory.is_relative_to(t.rig.images[0].parent/".tagmanager-backups")


@pytest.mark.parametrize("pending",[False,True])
def test_cached_refresh_worker_captures_migration_or_holds_pending(migration_rig,monkeypatch,pending):
    from core.dataset_manager import DatasetManager
    from core.dataset_index import DatasetIndex
    from qt_app.workers import DatasetRefreshWorker
    t=migration_rig;root=t.rig.images[0].parent
    manager=DatasetManager(root=root,images=list(t.rig.images))
    manager.index=DatasetIndex(root,root.parent/"synthetic-index")
    manager.schema_migration_candidates=list(t.rig.images)
    monkeypatch.setattr(manager,"restore_cached",lambda *a,**kw:SimpleNamespace(image_count=3))
    monkeypatch.setattr(manager,"inventory",lambda *a,**kw:pytest.fail("Cached migration broadened into inventory"))
    if pending:
        context=t.operation.context_for(t.rig.images[0])
        context.store.prepare(context.entity,t.before[t.rig.images[0]],b'{"pending":true}',operation_id="pending-cached")
    worker=DatasetRefreshWorker(manager,root,True,restore_cached=True,validate=False,migrate_legacy=True,
        settings=t.rig.settings,history_configuration=t.rig.configuration)
    results,failures,complete=[],[],[]
    worker.schema_migration_complete.connect(results.append)
    worker.failed.connect(failures.append)
    worker.complete.connect(complete.append)
    worker.run()
    assert len(results)==1
    if pending:
        assert failures and not complete and results[0].upgraded==0
        assert t.rig.images[0].with_suffix(".tags.json").read_bytes()==t.before[t.rig.images[0]]
    else:
        assert complete and not failures and results[0].upgraded==3
        assert len(results[0].history_coverage)==3
