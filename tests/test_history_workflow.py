"""Synthetic explicit workflow admission and guarded canonical saved capture."""
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from core.history_configuration import HistoryBindingResult, HistoryConfigurationError
from core.history_workflow import HistoryCaptureOperation, HistoryCaptureCancelled


@pytest.mark.parametrize("statuses, expected", [
    (("not_configured", "disabled"), "legacy"),
    (("configured", "configured"), "capture"),
    (("configured", "disabled"), "held"),
    (("not_configured", "needs_review"), "held"),
])
def test_optional_capture_never_silently_omits_a_participating_member(tmp_path, monkeypatch, statuses, expected):
    from pathlib import Path
    from core.history_workflow import configured_capture
    images = tuple(tmp_path / f"{index}.png" for index in range(2))
    answers = dict(zip(images, statuses))
    configuration = SimpleNamespace(resolve=lambda *, path: HistoryBindingResult(answers[path], "Review source configuration"))
    with monkeypatch.context() as guard:
        guard.setattr(Path, "stat", lambda *a, **k: pytest.fail("Declaration must not read source files"))
        guard.setattr(Path, "open", lambda *a, **k: pytest.fail("Declaration must not read source files"))
        if expected == "held":
            with pytest.raises(HistoryConfigurationError):
                configured_capture(configuration, images, operation_kind="manual_edit")
        else:
            result = configured_capture(configuration, images, operation_kind="manual_edit")
            assert (result is None) == (expected == "legacy")


@pytest.fixture
def capture_rig(tmp_path):
    import json
    from core.history_configuration import HistoryConfigurationService, stage_binding, source_signature
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry
    from core.settings import AppSettings

    library = tmp_path / "source"
    library.mkdir()
    images = tuple(library / f"synthetic-{index}.png" for index in range(3))
    for image in images:
        image.write_bytes(b"synthetic image identity")
    settings = AppSettings()
    settings.set_library_registry(LibraryProfileRegistry([
        LibraryProfile.create("Synthetic", library, stable_id="synthetic-library")]))
    settings.ingest_directory = ""
    settings_path = tmp_path / "settings.json"
    settings.save(settings_path)
    zone = tmp_path / "private"
    value = stage_binding(settings, {}, "library:synthetic-library", zone, zone / "history", private_local=True)
    settings.update_history_storage(value, expected={}, expected_sources=source_signature(settings), path=settings_path)
    configuration = HistoryConfigurationService(settings, settings_path=settings_path)
    return SimpleNamespace(images=images, configuration=configuration, settings=settings,
        settings_path=settings_path, history=zone / "history", json=json)


def test_construction_and_invalid_scope_do_not_touch_history_or_images(monkeypatch, tmp_path):
    from pathlib import Path
    calls = []
    configured = HistoryBindingResult("configured", "synthetic")
    config = SimpleNamespace(resolve=lambda **kw: calls.append(kw) or configured)
    def forbidden(*a, **k): raise AssertionError("No filesystem admission during declaration")
    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", forbidden)
        patch.setattr(Path, "stat", forbidden)
        patch.setattr(Path, "resolve", forbidden)
        operation = HistoryCaptureOperation(config, [tmp_path / "one.png"], operation_kind="manual_edit")
        with pytest.raises(HistoryConfigurationError, match="outside"):
            operation.context_for(tmp_path / "unselected.png")
    assert len(calls) == 1


def test_unconfigured_member_refuses_entire_declaration_before_admission(tmp_path):
    answers = iter((HistoryBindingResult("configured", ""), HistoryBindingResult("disabled", "History disabled")))
    config = SimpleNamespace(resolve=lambda **kw: next(answers))
    with pytest.raises(HistoryConfigurationError, match="disabled"):
        HistoryCaptureOperation(config, [tmp_path / "one.png", tmp_path / "two.png"], operation_kind="batch_edit")


def test_scope_and_metadata_are_bounded_before_resolution(tmp_path):
    def forbidden(**kw): raise AssertionError("Invalid declaration must not resolve")
    config = SimpleNamespace(resolve=forbidden)
    with pytest.raises(HistoryConfigurationError, match="1000"):
        HistoryCaptureOperation(config, (tmp_path / f"{i}.png" for i in range(1000000)), operation_kind="batch")
    with pytest.raises(HistoryConfigurationError, match="metadata"):
        HistoryCaptureOperation(config, [tmp_path / "one.png"], operation_kind="batch", reason="x" * 2049)
    with pytest.raises(HistoryConfigurationError, match="identity"):
        HistoryCaptureOperation(config, [tmp_path / "one.png"], operation_kind="batch", operation_id="latest")


def test_two_canonical_saves_share_operation_and_retain_distinct_entities(capture_rig):
    from core.image_record import ImageRecord
    rig = capture_rig
    operation = HistoryCaptureOperation(rig.configuration, rig.images[:2], operation_kind="batch_descriptions", reason="Synthetic batch")
    assert not rig.history.exists()
    entities = []
    for image in rig.images[:2]:
        context = operation.context_for(image)
        record = ImageRecord(image, history_context=context)
        record.annotation.plain_language = ["Saved synthetic description"]
        record.save_sidecar(force=True)
        version = context.store.current_head(context.entity)
        assert version.operation_id == operation.operation_id
        assert version.operation_kind == "batch_descriptions" and version.reason == "Synthetic batch"
        entities.append(context.entity.entity_id)
    assert len(set(entities)) == 2
    assert not rig.images[2].with_suffix(".tags.json").exists()


@pytest.mark.parametrize("admit_first", [False, True])
def test_disk_retirement_refuses_new_or_cached_context_without_touching_record(capture_rig, admit_first):
    from core.image_record import ImageRecord
    rig = capture_rig
    image = rig.images[0]
    operation = HistoryCaptureOperation(rig.configuration, [image], operation_kind="manual_edit")
    context = operation.context_for(image) if admit_first else None
    raw = rig.json.loads(rig.settings_path.read_text(encoding="utf-8"))
    next(iter(raw["history_storage"]["bindings"].values()))["enabled"] = False
    rig.settings_path.write_text(rig.json.dumps(raw), encoding="utf-8")
    with pytest.raises(HistoryConfigurationError):
        operation.context_for(image)
    if context is not None:
        with pytest.raises(HistoryConfigurationError):
            ImageRecord(image, history_context=context)
    assert not image.with_suffix(".tags.json").exists()
    if not admit_first:
        assert not rig.history.exists()


def test_cancellation_after_first_item_preserves_it_and_never_admits_next(capture_rig):
    from core.image_record import ImageRecord
    rig = capture_rig
    stop = [False]
    operation = HistoryCaptureOperation(rig.configuration, rig.images, operation_kind="batch", cancelled=lambda: stop[0])
    context = operation.context_for(rig.images[0])
    record = ImageRecord(rig.images[0], history_context=context)
    record.annotation.plain_language = ["First completed"]
    record.save_sidecar(force=True)
    saved = record.sidecar_path.read_bytes()
    stop[0] = True
    with pytest.raises(HistoryCaptureCancelled):
        operation.context_for(rig.images[1])
    record.annotation.plain_language = ["Must not save after cancellation"]
    with pytest.raises(HistoryCaptureCancelled):
        record.save_sidecar(force=True)
    assert record.sidecar_path.read_bytes() == saved
    assert not rig.images[1].with_suffix(".tags.json").exists()


def test_configuration_guard_precedes_any_history_binding(capture_rig, monkeypatch):
    from core.history_versions import HistoryStore
    rig = capture_rig
    active = []
    original_guard = rig.configuration.write_guard
    original_bind = HistoryStore.bind
    @contextmanager
    def guarded(*a, **k):
        with original_guard(*a, **k):
            active.append(True)
            try: yield
            finally: active.pop()
    def bind(store, image):
        assert active, "Settings authority must precede history/image admission"
        return original_bind(store, image)
    monkeypatch.setattr(rig.configuration, "write_guard", guarded)
    monkeypatch.setattr(HistoryStore, "bind", bind)
    HistoryCaptureOperation(rig.configuration, rig.images[:1], operation_kind="manual").context_for(rig.images[0])
    assert not active
