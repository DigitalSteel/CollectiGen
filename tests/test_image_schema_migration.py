from __future__ import annotations

import json

from core import ImageRecord
from core.annotation import SCHEMA_VERSION
from core.dataset_index import DatasetIndex
from core.dataset_manager import DatasetManager
from core.image_schema_migration import ImageSchemaMigrationService


def _legacy_image(root, name):
    image = root / name
    image.write_bytes(b"synthetic image fixture")
    image.with_suffix(".tags.json").write_text(
        json.dumps(
            {
                "schema_version": 3,
                "image": image.name,
                "sdxl_tags": ["shirt"],
                "plain_language": ["A person wearing a shirt."],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return image


def test_schema_v3_sidecar_upgrades_to_context_ready_v6_with_exact_backup(tmp_path):
    image = tmp_path / "sample.png"
    image.write_bytes(b"synthetic image fixture")
    sidecar = image.with_suffix(".tags.json")
    original = {
        "schema_version": 3,
        "image": image.name,
        "sdxl_tags": ["shirt"],
        "plain_language": ["A person wearing a shirt."],
        "future_record": {"keep": True},
    }
    original_text = json.dumps(original, indent=2) + "\n"
    sidecar.write_text(original_text, encoding="utf-8")

    service = ImageSchemaMigrationService()
    plan = service.preview_many([image])

    assert not plan.issues
    assert len(plan.previews) == 1
    assert plan.previews[0].source_version == 3

    result = service.apply_many(plan, root=tmp_path)

    assert result.detected == 1
    assert result.upgraded == 1
    assert result.failed == 0
    assert result.backup_directory is not None
    backup = result.backup_directory / sidecar.relative_to(tmp_path)
    assert backup.read_text(encoding="utf-8") == original_text
    migrated = json.loads(sidecar.read_text(encoding="utf-8"))
    assert migrated["schema_version"] == SCHEMA_VERSION == 6
    assert migrated["tag_identities"] == {}
    assert migrated["objects"] == []
    assert migrated["contexts"] == []
    assert migrated["sdxl_tags"] == ["shirt"]
    assert migrated["plain_language"] == ["A person wearing a shirt."]
    assert migrated["future_record"] == {"keep": True}
    assert ImageRecord(image).annotation.to_dict()["future_record"] == {"keep": True}


def test_schema_migration_cancels_after_verified_image_and_preserves_partial_work(tmp_path):
    images = [_legacy_image(tmp_path, f"image_{index}.png") for index in range(5)]
    service = ImageSchemaMigrationService()
    plan = service.preview_many(images)
    stop = {"value": False}

    def progress(current, total, name):
        if current == 2:
            stop["value"] = True

    result = service.apply_many(
        plan,
        root=tmp_path,
        progress=progress,
        should_cancel=lambda: stop["value"],
    )

    assert result.cancelled
    assert result.detected == 5
    assert result.upgraded == 2
    assert result.failed == 0
    assert [
        json.loads(image.with_suffix(".tags.json").read_text(encoding="utf-8"))[
            "schema_version"
        ]
        for image in images
    ] == [SCHEMA_VERSION, SCHEMA_VERSION, 3, 3, 3]
    assert result.backup_directory is not None
    assert len(list(result.backup_directory.rglob("*.tags.json"))) == 2


def test_schema_migration_preview_honors_cancel_without_writing(tmp_path):
    images = [_legacy_image(tmp_path, f"preview_{index}.png") for index in range(5)]
    calls = {"value": 0}

    def should_cancel():
        calls["value"] += 1
        return calls["value"] > 3

    plan = ImageSchemaMigrationService().preview_many(
        images, should_cancel=should_cancel,
    )
    result = ImageSchemaMigrationService().apply_many(plan, root=tmp_path)

    assert plan.cancelled
    assert len(plan.previews) == 3
    assert result.cancelled
    assert result.upgraded == 0
    assert not list((tmp_path / ".tagmanager-backups").glob("*"))
    assert all(
        json.loads(image.with_suffix(".tags.json").read_text(encoding="utf-8"))[
            "schema_version"
        ]
        == 3
        for image in images
    )


def test_schema_migration_keeps_verified_successes_when_one_record_fails(
    tmp_path, monkeypatch,
):
    images = [_legacy_image(tmp_path, f"mixed_{index}.png") for index in range(3)]
    failed_sidecar = images[1].with_suffix(".tags.json")
    failed_original = failed_sidecar.read_bytes()
    original_save = ImageRecord.save_sidecar

    def fail_one(self, **kwargs):
        if self.image_path == images[1]:
            raise PermissionError("synthetic read-only record")
        return original_save(self, **kwargs)

    monkeypatch.setattr(ImageRecord, "save_sidecar", fail_one)
    completed = []
    service = ImageSchemaMigrationService()
    result = service.apply_many(
        service.preview_many(images),
        root=tmp_path,
        on_complete=lambda preview, record: completed.append(preview.image),
    )

    assert result.upgraded == 2
    assert result.failed == 1
    assert completed == [images[0], images[2]]
    assert failed_sidecar.read_bytes() == failed_original
    assert json.loads(images[0].with_suffix(".tags.json").read_text())[
        "schema_version"
    ] == SCHEMA_VERSION
    assert json.loads(images[2].with_suffix(".tags.json").read_text())[
        "schema_version"
    ] == SCHEMA_VERSION


def test_schema_migration_checkpoint_rejects_changed_or_corrupt_cache_state(tmp_path):
    image = _legacy_image(tmp_path, "checkpoint.png")
    service = ImageSchemaMigrationService()
    service.apply_many(service.preview_many([image]), root=tmp_path)
    index = DatasetIndex(tmp_path, tmp_path / "cache")
    index.record_schema_migration_completion(
        image, target_version=SCHEMA_VERSION,
    )

    assert index.trusted_schema_migration_images(
        [image], target_version=SCHEMA_VERSION,
    ) == {image}

    payload = json.loads(image.with_suffix(".tags.json").read_text(encoding="utf-8"))
    payload["future_change"] = True
    image.with_suffix(".tags.json").write_text(
        json.dumps(payload), encoding="utf-8",
    )
    assert not index.trusted_schema_migration_images(
        [image], target_version=SCHEMA_VERSION,
    )

    with index.connect() as connection:
        connection.execute(
            "UPDATE image_schema_migration_checkpoints SET sidecar_size='bad'"
        )
        connection.commit()
    assert not index.trusted_schema_migration_images(
        [image], target_version=SCHEMA_VERSION,
    )


def test_refresh_worker_resumes_legacy_migration_without_reopening_completed_headers(
    tmp_path, monkeypatch,
):
    from qt_app.workers import DatasetRefreshWorker

    images = [_legacy_image(tmp_path, f"resume_{index}.png") for index in range(6)]
    manager = DatasetManager(root=tmp_path, images=list(images))
    manager.index = DatasetIndex(tmp_path, tmp_path / "cache")
    manager.schema_migration_candidates = list(images)

    first = DatasetRefreshWorker(manager, tmp_path, True)
    first._managed_rules_fingerprint = "rules"
    first._managed_job_fingerprint = "job"
    phase = {"value": ""}
    outcomes = []
    first.phase.connect(lambda value: phase.__setitem__("value", value))
    first.progress.connect(
        lambda current, total, name: (
            first.cancel()
            if phase["value"] == "Upgrading legacy image records" and current >= 3
            else None
        )
    )
    first.schema_migration_complete.connect(outcomes.append)

    assert not first._migrate_legacy()
    assert outcomes[-1].cancelled and outcomes[-1].upgraded == 3
    assert manager.index.trusted_schema_migration_images(
        images, target_version=SCHEMA_VERSION,
    ) == set(images[:3])
    assert manager.index.trusted_managed_images(
        images, rules_fingerprint="rules", job_fingerprint="job",
    ) == set(images[:3])

    inspected = []
    original_preview = ImageSchemaMigrationService.preview_many

    def capture_preview(self, values, **kwargs):
        values = list(values)
        inspected.append(values)
        return original_preview(self, values, **kwargs)

    monkeypatch.setattr(
        ImageSchemaMigrationService, "preview_many", capture_preview,
    )
    resumed_progress = []
    second = DatasetRefreshWorker(manager, tmp_path, True)
    second._managed_rules_fingerprint = "rules"
    second._managed_job_fingerprint = "job"
    second.progress.connect(
        lambda current, total, name: resumed_progress.append(
            (current, total, name)
        )
    )

    assert second._migrate_legacy()
    assert inspected == [images[3:]]
    assert resumed_progress[0] == (3, 6, "Restored completed upgrades")
    assert manager.index.trusted_schema_migration_images(
        images, target_version=SCHEMA_VERSION,
    ) == set(images)
    assert (
        manager.index.metadata("image_schema_checked_version")
        == str(SCHEMA_VERSION)
    )

    inspected.clear()
    third = DatasetRefreshWorker(manager, tmp_path, True)
    assert third._migrate_legacy()
    assert inspected == [[]]


def test_refresh_worker_rolls_back_incomplete_local_checkpoint(tmp_path, monkeypatch):
    from qt_app.workers import DatasetRefreshWorker

    images = [_legacy_image(tmp_path, f"rollback_{index}.png") for index in range(2)]
    manager = DatasetManager(root=tmp_path, images=list(images))
    manager.index = DatasetIndex(tmp_path, tmp_path / "cache")
    manager.schema_migration_candidates = list(images)
    original_checkpoint = manager.index.record_schema_migration_completion
    calls = {"value": 0}

    def fail_first_checkpoint(image, *, target_version, db=None):
        calls["value"] += 1
        if calls["value"] == 1:
            raise OSError("synthetic local checkpoint failure")
        return original_checkpoint(image, target_version=target_version, db=db)

    monkeypatch.setattr(
        manager.index,
        "record_schema_migration_completion",
        fail_first_checkpoint,
    )
    worker = DatasetRefreshWorker(manager, tmp_path, True)
    worker._managed_rules_fingerprint = "rules"
    worker._managed_job_fingerprint = "job"
    outcomes = []
    worker.schema_migration_complete.connect(outcomes.append)

    assert worker._migrate_legacy()
    assert outcomes[-1].upgraded == 2
    assert outcomes[-1].failed == 1
    assert outcomes[-1].checkpoint_failed == 1
    assert manager.index.trusted_schema_migration_images(
        images, target_version=SCHEMA_VERSION,
    ) == {images[1]}
    assert manager.index.trusted_managed_images(
        images, rules_fingerprint="rules", job_fingerprint="job",
    ) == {images[1]}


def test_refresh_worker_cancel_safely_stops_during_schema_upgrade(
    tmp_path, monkeypatch,
):
    from qt_app.workers import DatasetRefreshWorker

    images = [_legacy_image(tmp_path, f"worker_{index}.png") for index in range(5)]
    cache = tmp_path / "cache"
    monkeypatch.setattr(
        "core.dataset_manager.DatasetIndex",
        lambda root: DatasetIndex(root, cache),
    )
    manager = DatasetManager()
    worker = DatasetRefreshWorker(
        manager, tmp_path, True, migrate_legacy=True,
    )
    phase = {"value": ""}
    cancelled = []
    completed = []
    migrations = []
    worker.phase.connect(lambda value: phase.__setitem__("value", value))
    worker.progress.connect(
        lambda current, total, name: (
            worker.cancel()
            if phase["value"] == "Upgrading legacy image records" and current >= 2
            else None
        )
    )
    worker.cancelled.connect(cancelled.append)
    worker.complete.connect(completed.append)
    worker.schema_migration_complete.connect(migrations.append)

    worker.run()

    assert cancelled and not completed
    assert migrations[-1].cancelled and migrations[-1].upgraded == 2
    assert manager.index is not None
    assert manager.index.trusted_schema_migration_images(
        images, target_version=SCHEMA_VERSION,
    ) == set(images[:2])
