"""Configured preparation history with synthetic bytes and fake AI backends."""
from contextlib import contextmanager
import json
from types import SimpleNamespace

import pytest

from core.ai_interrogation import AIInterrogationService, InterrogationResult, TagPrediction
from core.annotation import ImageAnnotation
from core.batch_preparation import BatchPreparationService
from core.history_configuration import HistoryConfigurationService, source_signature, stage_binding
from core.history_workflow import HistoryCaptureOperation
from core.image_knowledge_history import HistoryWriteInterrupted, ImageKnowledgeHistory
from core.image_record import ImageRecord
from core.library_profiles import LibraryProfile, LibraryProfileRegistry
from core.operation_journal import OperationJournal
from core.preferred_caption_preparation import PreferredCaptionPreparationService
from core.preparation_workflow import PreparationOptions, UnifiedPreparationService
from core.settings import AppSettings
from core.tag_database import TagDatabase


class Backend:
    batch_size = 1

    def __init__(self, model_id="synthetic/tagger", kind="sdxl_tags", after=None):
        self.model_id, self.kind, self.after = model_id, kind, after
        self.calls = 0

    def evidence_identity(self):
        return {"model_id": self.model_id, "model_revision": "synthetic-v1", "kind": self.kind, "prompt": "", "settings": {}}

    def analyze(self, image):
        self.calls += 1
        if self.after:
            self.after(image)
        return InterrogationResult(self.model_id, self.kind,
            tags=[TagPrediction("blue eyes", .99)] if self.kind == "sdxl_tags" else [],
            plain_language="A person with blue eyes." if self.kind == "plain_language" else "",
            model_revision="synthetic-v1", raw_output={"synthetic": True})

    def analyze_many(self, images):
        return [self.analyze(image) for image in images]


@pytest.fixture
def rig(tmp_path):
    library = tmp_path / "source"
    library.mkdir()
    images = tuple(library / f"synthetic-{index}.png" for index in range(3))
    for image in images:
        image.write_bytes(b"synthetic preparation image")
        image.with_suffix(".txt").write_text("blue eyes", encoding="utf-8")
    settings = AppSettings()
    settings.set_library_registry(LibraryProfileRegistry([
        LibraryProfile.create("Synthetic", library, stable_id="synthetic")]))
    settings.ingest_directory = ""
    settings_path = tmp_path / "settings.json"
    settings.save(settings_path)
    zone = tmp_path / "private-history"
    value = stage_binding(settings, {}, "library:synthetic", zone, zone / "history", private_local=True)
    settings.update_history_storage(value, expected={}, expected_sources=source_signature(settings), path=settings_path)
    configuration = HistoryConfigurationService(settings, settings_path=settings_path)
    knowledge = TagDatabase(tmp_path / "tags.json")
    knowledge.add_known_tag("blue eyes", category="appearance")
    return SimpleNamespace(images=images, configuration=configuration, settings_path=settings_path, knowledge=knowledge, root=tmp_path)


def capture(rig, images=None, **kwargs):
    return HistoryCaptureOperation(rig.configuration, images or rig.images, operation_kind="unified_image_preparation", **kwargs)


def options(**kwargs):
    values = dict(read_external_evidence=False, suggest_sdxl_tags=False, suggest_plain_language=False,
                  confirm_safe_tags=False, prepare_preferred_descriptions=False, force_all_ai=True)
    values.update(kwargs)
    return PreparationOptions(**values)


def poison_journal(path, monkeypatch):
    journal = OperationJournal(path)
    def forbidden(*args, **kwargs):
        pytest.fail("Native participation accessed the general legacy journal")
    for name in ("operations", "begin", "append_change", "store_snapshot", "finish", "prune"):
        monkeypatch.setattr(journal, name, forbidden)
    return journal


@pytest.mark.parametrize("batch_size", [1, 2])
def test_native_all_stages_share_exact_group_and_private_committed_receipts(rig, monkeypatch, batch_size):
    operation = capture(rig)
    one, two = Backend("synthetic/one"), Backend("synthetic/two")
    one.batch_size = two.batch_size = batch_size
    captioner = Backend("synthetic/captioner", "plain_language")
    legacy = poison_journal(rig.root / "general-legacy.jsonl", monkeypatch)
    preferred = PreferredCaptionPreparationService(legacy, lambda rec: captioner.evidence_identity())
    monkeypatch.setattr(preferred, "recover_interrupted", lambda: pytest.fail("Unscoped recovery"))
    service = UnifiedPreparationService(rig.knowledge, AIInterrogationService(), journal=legacy, preferred_caption_service=preferred)
    run = service.run(rig.images, options(read_external_evidence=True, suggest_sdxl_tags=True,
        suggest_plain_language=True, confirm_safe_tags=True, prepare_preferred_descriptions=True),
        tag_backends=(one, two), description_backend=captioner, history_operation=operation)
    assert not run.errors and not run.history_interrupted, run.errors
    assert run.history_operation_id == operation.operation_id and not run.operation_id and not run.resumed
    assert run.safe_tags_applied == 3 and run.preferred_descriptions_applied == 3
    assert not legacy.path.exists() and not legacy.snapshot_root.exists()
    assert [item["status"] for item in run.history_coverage] == ["complete"] * 3
    for image, receipt in zip(rig.images, run.history_coverage):
        context = operation.context_for(image)
        versions = context.store.query(context.entity, operation_id=operation.operation_id, limit=50).versions
        committed = [version for version in versions if version.origin == "save"]
        assert len(committed) >= 6
        assert set(receipt["version_ids"]) == {version.version_id for version in committed}
        record = ImageRecord(image)
        assert record.annotation.all_structured_tags() == ["blue eyes"]
        assert record.annotation.plain_language == ["A person with blue eyes."]
        assert len(record.annotation.ai_evidence) == 3
        assert image.with_suffix(".txt").read_text() == "blue eyes"


def test_cancelled_native_run_reports_committed_and_unprocessed_without_reenrollment(rig):
    cancelled = [False]
    operation = capture(rig, cancelled=lambda: cancelled[0])
    def progress(*args):
        cancelled[0] = True
    run = UnifiedPreparationService(rig.knowledge, AIInterrogationService()).run(
        rig.images, options(read_external_evidence=True), progress=progress,
        should_cancel=lambda: cancelled[0], history_operation=operation)
    assert run.cancelled and not run.resumed
    assert [row["status"] for row in run.history_coverage] == ["complete", "unprocessed", "unprocessed"]
    assert len(run.history_coverage[0]["version_ids"]) == 1
    assert not any(image.with_suffix(".tags.json").exists() for image in rig.images[1:])
    assert "resume" not in " ".join(run.summary_lines()).lower()


def test_configuration_revoked_during_inference_blocks_save_without_losing_prior_receipt(rig):
    operation = capture(rig, rig.images[:1])
    def revoke(image):
        value = json.loads(rig.settings_path.read_text(encoding="utf-8"))
        next(iter(value["history_storage"]["bindings"].values()))["enabled"] = False
        rig.settings_path.write_text(json.dumps(value), encoding="utf-8")
    run = UnifiedPreparationService(rig.knowledge, AIInterrogationService()).run(
        rig.images[:1], options(read_external_evidence=True, suggest_plain_language=True),
        description_backend=Backend(kind="plain_language", after=revoke), history_operation=operation)
    assert run.history_interrupted and run.errors
    assert run.history_coverage[0]["status"] == "held"
    assert len(run.history_coverage[0]["version_ids"]) == 1
    assert not ImageRecord(rig.images[0]).annotation.ai_evidence


@pytest.mark.parametrize("stage", ["external", "single-ai", "many-ai", "preferred"])
def test_native_postwrite_history_failure_keeps_current_and_requires_scoped_recovery(rig, monkeypatch, stage):
    image = rig.images[0]
    operation = capture(rig, (image,))
    backend = Backend(kind="plain_language")
    preferred = None
    if stage == "preferred":
        AIInterrogationService().analyze_batch([image], backend)
        preferred = PreferredCaptionPreparationService(OperationJournal(rig.root / "legacy.jsonl"), lambda rec: backend.evidence_identity())
        monkeypatch.setattr(preferred, "_restore", lambda *a, **k: pytest.fail("Native interrupted save was rolled back"))
    context = operation.context_for(image)
    original_commit = context.store.commit
    def fail_commit(intent):
        raise OSError("synthetic history completion failure")
    monkeypatch.setattr(context.store, "commit", fail_commit)
    if stage == "many-ai":
        backend.batch_size = 2
    run = UnifiedPreparationService(rig.knowledge, AIInterrogationService(), preferred_caption_service=preferred).run(
        [image], options(read_external_evidence=stage == "external", suggest_plain_language="ai" in stage,
                         prepare_preferred_descriptions=stage == "preferred"),
        description_backend=backend, history_operation=operation)
    assert run.history_interrupted and run.errors
    assert run.history_coverage[0]["status"] == "interrupted"
    assert not run.history_coverage[0]["version_ids"]
    current = image.with_suffix(".tags.json").read_bytes()
    assert context.store.has_pending(context.entity)
    monkeypatch.setattr(context.store, "commit", original_commit)
    # A new run cannot silently reconcile and retarget the unfinished capture.
    blocked = UnifiedPreparationService(rig.knowledge, AIInterrogationService()).run(
        [image], options(read_external_evidence=True), history_operation=operation)
    assert blocked.history_interrupted and context.store.has_pending(context.entity)
    assert image.with_suffix(".tags.json").read_bytes() == current
    ImageKnowledgeHistory(context.store, authority_guard=context.authority_guard).reconcile(context.entity)
    assert not context.store.has_pending(context.entity)
    assert context.store.current_head(context.entity).operation_id == operation.operation_id


def test_none_or_foreign_context_never_falls_back_to_untracked_save(rig):
    for bad in (None, SimpleNamespace(operation_id="foreign")):
        operation = SimpleNamespace(operation_id="selected", context_for=lambda image: bad)
        run = UnifiedPreparationService(rig.knowledge, AIInterrogationService()).run(
            rig.images[:1], options(read_external_evidence=True), history_operation=operation)
        assert run.history_interrupted and not rig.images[0].with_suffix(".tags.json").exists()


def test_native_scope_rejects_unselected_before_source_inspection(rig, monkeypatch):
    operation = capture(rig, rig.images[:1])
    monkeypatch.setattr(BatchPreparationService, "assess", lambda *a, **k: pytest.fail("Unselected source inspected"))
    run = UnifiedPreparationService(rig.knowledge, AIInterrogationService()).run(
        rig.images[1:], options(read_external_evidence=True), history_operation=operation)
    assert run.history_interrupted and run.errors


def test_storage_failure_before_write_never_publishes_or_promotes_current(rig, monkeypatch):
    image = rig.images[0]
    operation = capture(rig, [image])
    context = operation.context_for(image)
    monkeypatch.setattr(context.store, "snapshot", lambda *a, **k: (_ for _ in ()).throw(OSError("synthetic storage unavailable")))
    run = UnifiedPreparationService(rig.knowledge, AIInterrogationService()).run(
        [image], options(read_external_evidence=True), history_operation=operation)
    assert run.errors and run.history_coverage[0]["status"] == "held"
    assert not run.history_coverage[0]["version_ids"]
    assert not image.with_suffix(".tags.json").exists()


def test_low_level_native_batch_suppresses_prewrite_callback(rig):
    operation = capture(rig, rig.images[:1])
    item = BatchPreparationService(rig.knowledge).assess(rig.images[0])
    def forbidden(*args):
        pytest.fail("Native save used legacy prewrite snapshot callback")
    assert BatchPreparationService.apply(item, prepare_from_txt=True, remember_evidence=True,
        fill_gaps_from_metadata=False, knowledge=rig.knowledge, mutation_callback=forbidden,
        history_operation=operation)


@pytest.mark.parametrize("batch_size", [1, 3])
def test_ai_partial_failure_retains_committed_counts_and_exact_unprocessed_members(rig, monkeypatch, batch_size):
    operation = capture(rig)
    context = operation.context_for(rig.images[1])
    commit = context.store.commit
    def fail_second(intent):
        if intent.entity == context.entity:
            raise OSError("synthetic second-image completion failure")
        return commit(intent)
    monkeypatch.setattr(context.store, "commit", fail_second)
    backend = Backend(kind="plain_language")
    backend.batch_size = batch_size
    run = UnifiedPreparationService(rig.knowledge, AIInterrogationService()).run(
        rig.images, options(suggest_plain_language=True), description_backend=backend, history_operation=operation)
    assert run.history_interrupted and run.description_model_passes == 1
    assert [item["status"] for item in run.history_coverage] == ["complete", "interrupted", "unprocessed"]
    assert len(run.history_coverage[0]["version_ids"]) == 1
    assert not rig.images[2].with_suffix(".tags.json").exists()


def test_final_native_save_checks_pending_under_lock_without_locking_inference(rig, monkeypatch):
    image = rig.images[0]
    operation = capture(rig, [image])
    context = operation.context_for(image)
    depth = [0]
    guard = rig.configuration.write_guard
    @contextmanager
    def tracked_guard(*args, **kwargs):
        with guard(*args, **kwargs):
            depth[0] += 1
            try:
                yield
            finally:
                depth[0] -= 1
    monkeypatch.setattr(rig.configuration, "write_guard", tracked_guard)
    def concurrent_prepare(path):
        assert depth[0] == 0, "Settings/history admission was held across AI inference"
        context.store.prepare(context.entity, None, b'{"schema_version":6,"image":"synthetic-0.png"}', operation_id="other-explicit-operation")
    run = UnifiedPreparationService(rig.knowledge, AIInterrogationService()).run(
        [image], options(suggest_plain_language=True),
        description_backend=Backend(kind="plain_language", after=concurrent_prepare), history_operation=operation)
    assert run.history_interrupted and context.store.has_pending(context.entity)
    assert not image.with_suffix(".tags.json").exists()


def test_explicit_reuse_keeps_operation_group_without_claiming_legacy_resume(rig):
    operation = capture(rig, rig.images[:1])
    service = UnifiedPreparationService(rig.knowledge, AIInterrogationService())
    first = service.run(rig.images[:1], options(read_external_evidence=True), history_operation=operation)
    second = service.run(rig.images[:1], options(suggest_plain_language=True),
        description_backend=Backend(kind="plain_language"), history_operation=operation)
    assert first.history_operation_id == second.history_operation_id == operation.operation_id
    assert not first.resumed and not second.resumed
    assert set(first.history_coverage[0]["version_ids"]).isdisjoint(second.history_coverage[0]["version_ids"])
    context = operation.context_for(rig.images[0])
    selection = ImageKnowledgeHistory(context.store).operation_selection(context.entity, operation.operation_id)
    assert selection.base_version == second.history_coverage[0]["version_ids"][-1]
    assert context.store.version(context.entity, selection.target_version).origin == "baseline"


def test_preferred_partial_failure_preserves_first_commit_and_never_rolls_back(rig, monkeypatch):
    backend = Backend(kind="plain_language")
    AIInterrogationService().analyze_batch(rig.images, backend)
    preferred = PreferredCaptionPreparationService(OperationJournal(rig.root / "legacy.jsonl"), lambda rec: backend.evidence_identity())
    monkeypatch.setattr(preferred, "_restore", lambda *a, **k: pytest.fail("Untracked preferred rollback"))
    operation = capture(rig)
    context = operation.context_for(rig.images[1])
    commit = context.store.commit
    def fail_second(intent):
        if intent.entity == context.entity:
            raise OSError("synthetic preferred completion failure")
        return commit(intent)
    monkeypatch.setattr(context.store, "commit", fail_second)
    run = UnifiedPreparationService(rig.knowledge, AIInterrogationService(), preferred_caption_service=preferred).run(
        rig.images, options(prepare_preferred_descriptions=True), history_operation=operation)
    assert run.history_interrupted and run.preferred_descriptions_applied == 1
    assert [row["status"] for row in run.history_coverage] == ["complete", "interrupted", "unprocessed"]
    assert ImageRecord(rig.images[1]).annotation.plain_language == ["A person with blue eyes."]
    assert not ImageRecord(rig.images[2]).annotation.plain_language


def test_consensus_failure_reports_evidence_commits_as_partial_not_completed_workflows(rig, monkeypatch):
    for image in rig.images:
        record = ImageRecord(image)
        record.annotation = ImageAnnotation(image.name)
        record.save_sidecar(force=True)
    operation = capture(rig)
    context = operation.context_for(rig.images[0])
    commit, attempts = context.store.commit, {}
    def fail_first_merge(intent):
        attempts[intent.entity.entity_id] = attempts.get(intent.entity.entity_id, 0) + 1
        if intent.entity == context.entity and attempts[intent.entity.entity_id] == 3:
            raise OSError("synthetic consensus completion failure")
        return commit(intent)
    monkeypatch.setattr(context.store, "commit", fail_first_merge)
    run = UnifiedPreparationService(rig.knowledge, AIInterrogationService()).run(
        rig.images, options(suggest_sdxl_tags=True, confirm_safe_tags=True),
        tag_backends=(Backend("synthetic/one"), Backend("synthetic/two")), history_operation=operation)
    assert run.history_interrupted and run.tag_model_passes == 6
    assert [row["status"] for row in run.history_coverage] == ["interrupted", "partial", "partial"]
    assert all(len(row["version_ids"]) == 2 for row in run.history_coverage)
    assert all(not ImageRecord(image).annotation.all_structured_tags() for image in rig.images[1:])


def test_same_group_semantic_noop_does_not_claim_an_earlier_commit_as_new(rig, monkeypatch):
    import core.ai_interrogation as module
    convert = module.result_to_evidence
    def frozen_evidence(*args, **kwargs):
        evidence = convert(*args, **kwargs)
        evidence.created_at = "2026-09-18T00:00:00+00:00"
        return evidence
    monkeypatch.setattr(module, "result_to_evidence", frozen_evidence)
    operation = capture(rig, rig.images[:1])
    service = UnifiedPreparationService(rig.knowledge, AIInterrogationService())
    backend = Backend(kind="plain_language")
    first = service.run(rig.images[:1], options(suggest_plain_language=True), description_backend=backend, history_operation=operation)
    saved = rig.images[0].with_suffix(".tags.json").read_bytes()
    second = service.run(rig.images[:1], options(suggest_plain_language=True), description_backend=backend, history_operation=operation)
    assert len(first.history_coverage[0]["version_ids"]) == 1
    assert not second.history_coverage[0]["version_ids"]
    assert second.history_coverage[0]["status"] == "unchanged"
    assert rig.images[0].with_suffix(".tags.json").read_bytes() == saved
