"""Synthetic artwork assignment, protected presentation, and recovery flows."""
from __future__ import annotations

import hashlib
import base64
from copy import deepcopy
import json
import os
from pathlib import Path
import time
from types import SimpleNamespace
from threading import Event

import pytest
from PIL import Image

from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
from core.model_artwork import ModelArtworkService


def wait(app, predicate):
    deadline = time.monotonic() + 12
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    app.processEvents()
    assert predicate()


@pytest.fixture
def ui(monkeypatch, tmp_path, qt_test_scope):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from qt_app.model_artwork_dialog import ModelArtworkDialog
    app = qt_test_scope.app
    jobs = BackgroundJobManager()
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    model = tmp_path / "model.safetensors"
    model.write_bytes(len(header).to_bytes(8, "little") + header + b"1234")
    identity = registry.register(inspect_model_resource(model), role="lora", family="SDXL", expected_registry=registry.snapshot()[1])
    source = tmp_path / "artwork.png"
    Image.new("RGB", (640, 400), (28, 128, 180)).save(source)
    service = ModelArtworkService(registry)
    dialogs = []
    settings = SimpleNamespace(gallery_blur_unknown=True)
    def open_dialog(**kwargs):
        dialog = ModelArtworkDialog(kwargs.pop("service", service), jobs, kwargs.pop("identity", identity), settings=settings, **kwargs)
        dialogs.append(dialog)
        qt_test_scope.show(dialog, size=(dialog.width(), dialog.height()))
        wait(app, lambda: dialog._task is None and bool(dialog._revision))
        return dialog
    yield SimpleNamespace(app=app, jobs=jobs, registry=registry, identity=identity, source=source,
                          service=service, settings=settings, open=open_dialog, tmp=tmp_path, dialogs=dialogs, scope=qt_test_scope)
    for dialog in dialogs: dialog.reject()
    jobs.shutdown(); app.processEvents()


def reviewed(ui, dialog):
    dialog.preview_path(ui.source)
    wait(ui.app, lambda: dialog._task is None)
    assert dialog._review is not None, dialog.status.text()


def applied(ui, dialog):
    reviewed(ui, dialog); dialog.apply.click()
    wait(ui.app, lambda: dialog._task is None)
    assert dialog.has_changed, dialog.status.text()
    return dialog._descriptor


@pytest.fixture
def swarm_ui(ui):
    from core.model_workspace import ModelWorkspace
    from core.swarm_model_import import SwarmModelImport
    from core.swarm_model_artwork import SwarmModelArtwork, MAX_ARTWORK_RESPONSE_BYTES
    from tests.test_swarm_model_import import _Paths, _model_bytes
    install = ui.tmp / "Swarm"
    selected = install / "Models" / "sdlorafolder" / "nested" / "chosen.safetensors"
    selected.parent.mkdir(parents=True); selected.write_bytes(_model_bytes())
    identity = ui.registry.register(inspect_model_resource(selected), role="lora", family="SDXL",
        expected_registry=ui.registry.snapshot()[1])
    assert identity == ui.identity
    class Transport:
        def __init__(self):
            self.calls = []
            self.model = {"local": True, "name": "nested/chosen.safetensors",
                "preview_image": "data:image/png;base64," + base64.b64encode(ui.source.read_bytes()).decode("ascii")}
        def post(self, route, payload, *, max_bytes):
            assert route == "DescribeModel" and max_bytes == MAX_ARTWORK_RESPONSE_BYTES
            self.calls.append((route, deepcopy(payload)))
            return {"model": deepcopy(self.model)}
    transport = Transport(); paths = _Paths(install, transport)
    inventory_reads = []; original_read = paths.read
    def read():
        inventory_reads.append(True); return original_read()
    paths.read = read
    importer = SwarmModelImport(ModelWorkspace(ui.registry), paths)
    services = []
    def factory(artwork, snapshot):
        service = SwarmModelArtwork(artwork, importer); services.append(service); return service
    def open_dialog(**kwargs):
        return ui.open(registry=ui.registry, swarm_service_factory=factory, **kwargs)
    return SimpleNamespace(selected=selected, transport=transport, paths=paths, importer=importer,
        services=services, factory=factory, open=open_dialog, inventory_reads=inventory_reads)


def swarm_choices(ui, swarm, dialog):
    dialog.source_kind.setCurrentIndex(dialog.source_kind.findData("swarm"))
    dialog.swarm_path.setCurrentIndex(dialog.swarm_path.findData(str(swarm.selected)))
    dialog.find_swarm.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.swarm_source.count() == 2, dialog.status.text()
    dialog.swarm_source.setCurrentIndex(1)


def swarm_reviewed(ui, swarm, dialog):
    swarm_choices(ui, swarm, dialog)
    dialog.read_swarm.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._mode == "swarm" and dialog._review is not None, dialog.status.text()


def test_swarm_explicit_match_read_apply_cached_reopen_and_removal(ui, swarm_ui, monkeypatch):
    swarm = swarm_ui; dialog = swarm.open()
    before = ui.registry.path.read_bytes()
    assert not swarm.services and not swarm.inventory_reads and not swarm.transport.calls
    assert dialog.source_kind.currentData() == "local" and not dialog.swarm_controls.isVisible()
    dialog.source_kind.setCurrentIndex(1)
    assert not swarm.services and not dialog.find_swarm.isEnabled() and not dialog.read_swarm.isEnabled()
    swarm_choices(ui, swarm, dialog)
    assert swarm.inventory_reads and not swarm.transport.calls
    assert ui.registry.path.read_bytes() == before and dialog._review is None
    dialog.read_swarm.click(); wait(ui.app, lambda: dialog._task is None)
    assert len(swarm.transport.calls) == 1 and ui.registry.path.read_bytes() == before
    assert dialog.preview._requires_blur and dialog.preview.path is not None
    assert "synthetic-server" in dialog.source.toPlainText() and "640 × 400" in dialog.source.toPlainText()
    dialog.preview.toggle_temporary_reveal(); assert dialog.preview._temporarily_revealed
    dialog.read_swarm.click(); wait(ui.app, lambda: dialog._task is None)
    assert not dialog.preview._temporarily_revealed
    dialog.apply.click(); wait(ui.app, lambda: dialog._task is None)
    descriptor = dialog._descriptor
    assert descriptor["schema_version"] == 2 and descriptor["source"]["kind"] == "swarm_inline"
    assert "path" not in descriptor["source"] and "None" not in dialog.source.toPlainText()
    dialog.reject(); calls = len(swarm.transport.calls)
    monkeypatch.setattr(swarm.paths, "read", lambda: pytest.fail("Cached reopen must not contact Swarm"))
    reopened = swarm.open(service=ModelArtworkService(ui.registry))
    assert reopened._descriptor == descriptor and reopened.preview._requires_blur
    assert "SwarmUI" in reopened.source.toPlainText() and len(swarm.transport.calls) == calls
    reopened.remove.click(); reopened.apply.click(); wait(ui.app, lambda: reopened._task is None)
    assert ui.service.read(ui.identity)[0] is None and ui.service.resolve(descriptor).png_bytes
    assert len(swarm.transport.calls) == calls


def test_swarm_source_switch_and_path_choice_discard_review_not_saved_artwork(ui, swarm_ui):
    dialog = swarm_ui.open(); descriptor = applied(ui, dialog)
    swarm_reviewed(ui, swarm_ui, dialog)
    assert "replaces" in dialog.consequences.text()
    dialog.source_kind.setCurrentIndex(0)
    assert dialog._review is None and not dialog.apply.isEnabled() and dialog.choose.isVisible()
    assert ui.service.read(ui.identity)[0] == descriptor
    swarm_reviewed(ui, swarm_ui, dialog)
    dialog.swarm_source.setCurrentIndex(0)
    assert dialog._review is None and not dialog.apply.isEnabled()
    swarm_reviewed(ui, swarm_ui, dialog)
    dialog.swarm_path.setCurrentIndex(0)
    assert dialog._review is None and dialog.swarm_source.count() == 1
    assert not dialog.read_swarm.isEnabled() and ui.service.read(ui.identity)[0] == descriptor


@pytest.mark.parametrize("payload,status", [(None, "unavailable"), ("https://example.invalid/preview.png", "unsupported")])
def test_swarm_typed_unavailable_preserves_prior_artwork_and_offers_local(ui, swarm_ui, payload, status):
    dialog = swarm_ui.open(); descriptor = applied(ui, dialog)
    swarm_ui.transport.model["preview_image"] = payload
    swarm_choices(ui, swarm_ui, dialog); dialog.read_swarm.click(); wait(ui.app, lambda: dialog._task is None)
    assert status in dialog.status.text() and "local image" in dialog.status.text()
    assert dialog._review is None and not dialog.apply.isEnabled()
    assert ui.service.read(ui.identity)[0] == descriptor
    dialog.source_kind.setCurrentIndex(0); assert dialog.choose.isEnabled()


def test_swarm_stale_review_requires_fresh_read_and_keeps_concurrent_notes(ui, swarm_ui):
    dialog = swarm_ui.open(); swarm_reviewed(ui, swarm_ui, dialog)
    snapshot, token = ui.registry.snapshot()
    snapshot["resources"][ui.identity].setdefault("user", {})["notes"] = "Concurrent note"
    ui.registry._save(snapshot, token)
    dialog.apply.click(); wait(ui.app, lambda: dialog._task is None)
    assert not dialog.has_changed and dialog._review is None and ui.service.read(ui.identity)[0] is None
    dialog.reload(); wait(ui.app, lambda: dialog._task is None)
    swarm_reviewed(ui, swarm_ui, dialog)
    swarm_ui.transport.model["preview_image"] = None
    dialog.apply.click(); wait(ui.app, lambda: dialog._task is None)
    assert ui.service.read(ui.identity)[0] is None and dialog._review is None
    assert ui.registry.snapshot()[0]["resources"][ui.identity]["user"]["notes"] == "Concurrent note"


def test_swarm_receipt_recovery_reopens_without_source_access(ui, swarm_ui, monkeypatch):
    dialog = swarm_ui.open(); swarm_reviewed(ui, swarm_ui, dialog)
    with monkeypatch.context() as patch:
        patch.setattr(ui.service, "_publish", lambda *a, **kw: (_ for _ in ()).throw(OSError("Synthetic interruption")))
        dialog.apply.click(); wait(ui.app, lambda: dialog._task is None)
    operation = dialog._operation_id; assert operation
    receipt = ui.service.root / operation / "receipt.json"; dialog.reject()
    monkeypatch.setattr(swarm_ui.paths, "read", lambda: pytest.fail("Recovery must not contact Swarm"))
    reopened = swarm_ui.open(service=ModelArtworkService(ui.registry))
    reopened.open_recovery_path(receipt); wait(ui.app, lambda: reopened._task is None)
    assert reopened._review.status == "ready" and "SwarmUI" in reopened.source.toPlainText()
    reopened.apply.click(); wait(ui.app, lambda: reopened._task is None)
    assert reopened.has_changed and reopened._descriptor["operation_id"] == operation


def test_swarm_parent_close_cancels_explicit_preview(ui, swarm_ui, monkeypatch):
    dialog = swarm_ui.open(); swarm_choices(ui, swarm_ui, dialog)
    entered, release, cancelled = Event(), Event(), Event(); closed = []
    def blocked(*args, should_cancel=None, **kwargs):
        entered.set(); release.wait(5)
        if should_cancel(): cancelled.set()
        raise InterruptedError("Synthetic preview cancellation")
    monkeypatch.setattr(swarm_ui.services[-1], "preview", blocked)
    dialog.read_swarm.click(); wait(ui.app, entered.is_set)
    assert not dialog.request_parent_close(lambda: closed.append(True)) and dialog.isVisible()
    release.set(); wait(ui.app, lambda: dialog._task is None)
    assert cancelled.is_set() and closed == [True] and not dialog.isVisible()
    assert not dialog.has_changed and ui.service.read(ui.identity)[0] is None


def test_swarm_cancel_after_apply_retains_publication_and_close_result(ui, swarm_ui, monkeypatch):
    dialog = swarm_ui.open(); swarm_reviewed(ui, swarm_ui, dialog)
    service = swarm_ui.services[-1]; original = service.apply; entered, release = Event(), Event()
    def blocked(*args, **kwargs):
        result = original(*args, **kwargs); entered.set(); release.wait(5); return result
    monkeypatch.setattr(service, "apply", blocked)
    dialog.apply.click(); wait(ui.app, entered.is_set)
    dialog.reject(); release.set(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.has_changed and not dialog.isVisible() and ui.service.read(ui.identity)[0] is not None


def test_swarm_read_only_and_missing_correspondence_do_not_read_artwork(ui, swarm_ui):
    read_only = swarm_ui.open(read_only=True)
    assert not read_only.source_controls.isVisible() and not swarm_ui.services
    read_only._find_swarm(); read_only._read_swarm()
    assert not swarm_ui.services and not swarm_ui.transport.calls
    dialog = swarm_ui.open(); dialog.source_kind.setCurrentIndex(1)
    dialog.swarm_path.setCurrentIndex(dialog.swarm_path.findData(str(ui.tmp / "model.safetensors")))
    dialog.find_swarm.click(); wait(ui.app, lambda: dialog._task is None)
    assert not dialog.read_swarm.isEnabled() and not swarm_ui.transport.calls
    assert "local image" in dialog.status.text() or "folder" in dialog.status.text().lower()


def test_swarm_artwork_1080p_states(ui, swarm_ui, monkeypatch):
    import qt_visual_test as visual
    from PySide6.QtGui import QFont, QFontDatabase
    from qt_app.theme import apply_theme
    previous_font = ui.app.font()
    if os.name == "nt":
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name))
        ui.app.setFont(QFont("Segoe UI", 10))
    output = Path(os.environ.get("COLLECTIGEN_SWARM_ARTWORK_CAPTURE_DIR", ui.tmp / "swarm-captures"))
    output.mkdir(parents=True, exist_ok=True); monkeypatch.setattr(visual, "OUTPUT", output)
    reports = []
    selected_states = set(filter(None, os.environ.get("COLLECTIGEN_SWARM_ARTWORK_CAPTURE_STATES", "").split(",")))
    def capture(dialog, name):
        if selected_states and name not in selected_states: return
        reports.append(visual.capture(ui.app, dialog, "1080p_swarm_artwork_" + name, 1040, 940))
    try:
        apply_theme(ui.app, "dark", False)
        dialog = swarm_ui.open(); capture(dialog, "local_choice")
        dialog.source_kind.setCurrentIndex(1); capture(dialog, "swarm_unselected")
        swarm_choices(ui, swarm_ui, dialog); capture(dialog, "matching_choices")
        dialog.read_swarm.click(); wait(ui.app, lambda: dialog._task is None)
        for theme in ("dark", "light"):
            apply_theme(ui.app, theme, False); capture(dialog, "protected_review_" + theme)
        dialog.preview.toggle_temporary_reveal(); capture(dialog, "temporary_reveal")
        dialog.apply.click(); wait(ui.app, lambda: dialog._task is None); capture(dialog, "saved_provenance")
        dialog.source_kind.setCurrentIndex(0); reviewed(ui, dialog); capture(dialog, "replacement")
        swarm_ui.transport.model["preview_image"] = None
        swarm_choices(ui, swarm_ui, dialog); dialog.read_swarm.click(); wait(ui.app, lambda: dialog._task is None)
        capture(dialog, "unavailable")
        swarm_ui.transport.model["preview_image"] = "https://example.invalid/preview.png"
        dialog.read_swarm.click(); wait(ui.app, lambda: dialog._task is None); capture(dialog, "unsupported")
        swarm_ui.transport.model["preview_image"] = "data:image/png;base64," + base64.b64encode(ui.source.read_bytes()).decode("ascii")
        # Use a different image to require a publication and leave a real receipt.
        Image.new("RGB", (80, 120), "green").save(ui.source)
        swarm_ui.transport.model["preview_image"] = "data:image/png;base64," + base64.b64encode(ui.source.read_bytes()).decode("ascii")
        dialog.read_swarm.click(); wait(ui.app, lambda: dialog._task is None)
        with monkeypatch.context() as scoped:
            scoped.setattr(ui.service, "_publish", lambda *a, **kw: (_ for _ in ()).throw(OSError("Synthetic interruption")))
            dialog.apply.click(); wait(ui.app, lambda: dialog._task is None)
        assert dialog._operation_id
        dialog.recovery.click(); wait(ui.app, lambda: dialog._task is None); capture(dialog, "recovery")
        dialog.apply.click(); wait(ui.app, lambda: dialog._task is None); dialog.reject()
        reopened = swarm_ui.open(); capture(reopened, "cached_reopen")
        paths = ("qt_app/model_artwork_dialog.py", "qt_app/model_workspace_dialog.py", "core/model_artwork.py", "core/swarm_model_artwork.py")
        (output / "report.json").write_text(json.dumps({"captures": reports, "source_sha256": {
            path: hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in paths}}, indent=2), encoding="utf-8")
        assert all(not row["issues"] for row in reports)
        assert all(row["actual_size"][0] <= 1920 and row["actual_size"][1] <= 1000 for row in reports)
    finally:
        ui.app.setFont(previous_font); apply_theme(ui.app, "dark", False)


def test_assign_protect_apply_reopen_remove_retains_original_and_cache(ui, monkeypatch):
    original = ui.source.read_bytes(); dialog = ui.open()
    registry_before = ui.registry.path.read_bytes()
    reviewed(ui, dialog)
    assert ui.registry.path.read_bytes() == registry_before
    assert dialog.preview._requires_blur and dialog.preview.path is not None
    dialog.preview.toggle_temporary_reveal()
    assert dialog.preview._temporarily_revealed
    reviewed(ui, dialog)
    assert not dialog.preview._temporarily_revealed
    dialog.apply.click(); wait(ui.app, lambda: dialog._task is None)
    descriptor = dialog._descriptor
    assert descriptor and ui.source.read_bytes() == original
    dialog.reject()
    monkeypatch.setattr(ui.service, "_source", lambda *a, **kw: pytest.fail("Passive reopening must not read original"))
    reopened = ui.open()
    assert reopened._descriptor == descriptor and reopened.preview._requires_blur
    before = ui.registry.path.read_bytes()
    reopened.remove.click()
    assert ui.registry.path.read_bytes() == before and reopened.apply.text() == "Remove Association"
    reopened.apply.click(); wait(ui.app, lambda: reopened._task is None)
    assert ui.service.read(ui.identity)[0] is None
    assert ui.service.resolve(descriptor).png_bytes and ui.source.read_bytes() == original


def test_stale_source_preserves_old_association_and_allows_fresh_review(ui):
    dialog = ui.open(); descriptor = applied(ui, dialog)
    Image.new("RGB", (40, 60), "red").save(ui.source)
    reviewed(ui, dialog)
    Image.new("RGB", (40, 60), "green").save(ui.source)
    dialog.apply.click(); wait(ui.app, lambda: dialog._task is None)
    assert "changed" in dialog.status.text().lower()
    assert ui.service.read(ui.identity)[0] == descriptor
    reviewed(ui, dialog); dialog.apply.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._descriptor != descriptor


def test_stale_registry_requires_reload_without_overwriting_model_notes(ui):
    dialog = ui.open(); reviewed(ui, dialog)
    snapshot, token = ui.registry.snapshot()
    snapshot["resources"][ui.identity].setdefault("user", {})["notes"] = "Concurrent note"
    ui.registry._save(snapshot, token)
    dialog.apply.click(); wait(ui.app, lambda: dialog._task is None)
    assert ui.service.read(ui.identity)[0] is None and dialog._review is None
    dialog.reload_button.click(); wait(ui.app, lambda: dialog._task is None)
    applied(ui, dialog)
    assert ui.registry.snapshot()[0]["resources"][ui.identity]["user"]["notes"] == "Concurrent note"


def test_missing_cached_thumbnail_reselects_exact_original(ui):
    dialog = ui.open(); descriptor = applied(ui, dialog)
    cache = ui.service.root / descriptor["operation_id"] / "thumbnail.png"
    cache.unlink()
    dialog.reload(); wait(ui.app, lambda: dialog._task is None)
    assert "unavailable" in dialog.status.text().lower() and dialog.choose.isEnabled()
    repaired = applied(ui, dialog)
    assert repaired["operation_id"] != descriptor["operation_id"]
    assert ui.service.resolve(repaired).png_bytes


def test_interrupted_publication_reopens_owned_receipt_and_recovers(ui, monkeypatch):
    dialog = ui.open(); reviewed(ui, dialog)
    publish = ui.service._publish
    monkeypatch.setattr(ui.service, "_publish", lambda *a, **kw: (_ for _ in ()).throw(OSError("Synthetic interruption")))
    dialog.apply.click(); wait(ui.app, lambda: dialog._task is None)
    operation = dialog._operation_id
    receipt = ui.service.root / operation / "receipt.json"
    assert operation and dialog.recovery_id.text() == str(receipt)
    assert ui.service.read(ui.identity)[0] is None
    dialog.reject(); monkeypatch.setattr(ui.service, "_publish", publish)
    reopened = ui.open(service=ModelArtworkService(ui.registry))
    from PySide6.QtWidgets import QFileDialog
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **kw: (str(receipt), ""))
    reopened.open_recovery.click(); wait(ui.app, lambda: reopened._task is None)
    assert reopened._review.status == "ready"
    reopened.apply.click(); wait(ui.app, lambda: reopened._task is None)
    assert reopened.has_changed and reopened._descriptor["operation_id"] == operation


def test_recovery_rejects_external_receipt_and_other_resource_allows_new_review(ui, monkeypatch):
    dialog = ui.open(); calls = []
    operation = "a" * 32
    monkeypatch.setattr(ui.service, "preview_recovery", lambda value, **kw: calls.append(value) or SimpleNamespace(
        resource_id="sha256:" + "b" * 64, status="ready", message="Other resource"))
    dialog.open_recovery_path(ui.tmp / operation / "receipt.json")
    assert not calls
    dialog.open_recovery_path(ui.service.root / operation / "receipt.json")
    wait(ui.app, lambda: dialog._task is None)
    assert calls == [operation] and dialog._review is None and not dialog.apply.isEnabled()
    dialog.new_review.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.choose.isEnabled() and not dialog._operation_id


def test_read_only_preview_cannot_assign_remove_or_recover(ui):
    dialog = ui.open(read_only=True)
    before = ui.registry.path.read_bytes()
    dialog.preview_path(ui.source); dialog._review_remove(); dialog._apply()
    dialog.open_recovery_path(ui.service.root / ("a" * 32) / "receipt.json")
    assert dialog._task is None and ui.registry.path.read_bytes() == before
    assert not dialog.choose.isVisible() and not dialog.open_recovery.isVisible()


def test_cancellation_after_publication_retains_changed_result_on_close(ui, monkeypatch):
    dialog = ui.open(); reviewed(ui, dialog)
    original = ui.service.apply; entered, release = Event(), Event()
    def delayed(*args, **kwargs):
        result = original(*args, **kwargs); entered.set(); release.wait(5); return result
    monkeypatch.setattr(ui.service, "apply", delayed)
    dialog.apply.click(); wait(ui.app, entered.is_set)
    dialog.reject(); assert dialog.isVisible()
    release.set(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.has_changed and not dialog.isVisible()
    assert ui.service.read(ui.identity)[0] is not None


@pytest.mark.parametrize("phase", ["review", "apply"])
def test_recovery_work_receives_cancellation(ui, monkeypatch, phase):
    dialog = ui.open(); entered, release, cancelled = Event(), Event(), Event()
    def work(*args, should_cancel=None, **kwargs):
        assert callable(should_cancel)
        entered.set(); release.wait(5)
        if should_cancel(): cancelled.set()
        raise InterruptedError("Synthetic recovery cancellation")
    dialog._operation_id = "a" * 32
    if phase == "review":
        monkeypatch.setattr(ui.service, "preview_recovery", work); dialog._recover_review()
    else:
        monkeypatch.setattr(ui.service, "recover", work)
        dialog._mode = "recover"; dialog._review = object(); dialog._apply()
    wait(ui.app, entered.is_set); dialog._cancel(); release.set()
    wait(ui.app, lambda: dialog._task is None)
    assert cancelled.is_set() and dialog._operation_id == "a" * 32


def test_deferred_factory_captures_configured_boundaries_and_rechecks(ui, monkeypatch):
    from qt_app.model_artwork_dialog import artwork_service
    import qt_app.model_companion_workflow as workflow
    import core.model_storage_policy as storage
    library, managed, fast = (ui.tmp / name for name in ("library", "managed", "fast"))
    calls = []
    fast_roots = [fast]
    monkeypatch.setattr(workflow, "resource_boundaries", lambda *a: calls.append(True) or ((library,), (managed,)))
    monkeypatch.setattr(storage, "retained_fast_roots", lambda snapshot: tuple(fast_roots))
    service = artwork_service(ui.registry, ui.settings)
    assert not calls
    descriptor, token = service.read(ui.identity)
    assert descriptor is None and calls
    source = ui.tmp / "art-source" / "preview.png"; source.parent.mkdir()
    Image.new("RGB", (20, 20), "blue").save(source)
    review = service.preview_local(ui.identity, source, expected_registry=token)
    assert review.source_path == source
    fast_roots.append(ui.tmp / "new-fast")
    with pytest.raises(RuntimeError, match="changed"):
        service.apply(review, confirmed=True)


def test_page_loader_discards_old_resource_delivery_and_closes(ui):
    from qt_app.model_artwork_dialog import ArtworkPageLoader
    from io import BytesIO
    stream = BytesIO(); Image.new("RGB", (16, 16), "red").save(stream, "PNG")
    entered, release = Event(), Event()
    calls = []
    class Service:
        def resolve(self, descriptor, **kwargs):
            calls.append(descriptor)
            if descriptor == "old": entered.set(); release.wait(5)
            return SimpleNamespace(png_bytes=stream.getvalue())
    loader = ArtworkPageLoader(Service(), ui.jobs, settings=ui.settings)
    old = SimpleNamespace(resource_id="old", artwork_status="recorded", artwork="old")
    new = SimpleNamespace(resource_id="new", artwork_status="recorded", artwork="new")
    loader.set_rows([old]); wait(ui.app, entered.is_set)
    loader.set_rows([new]); release.set()
    wait(ui.app, lambda: loader._task is None and not loader._queue)
    assert set(loader.images) == {"new"} and "old" not in loader.states
    assert loader.display_pixmap("new").isNull() and loader.label("new") == "Protected artwork"
    loader.close(); assert not loader.images and loader._closed


def test_artwork_1080p_states(ui, monkeypatch):
    import qt_visual_test as visual
    from PySide6.QtGui import QFont, QFontDatabase
    from qt_app.theme import apply_theme
    from qt_app.model_selector_dialog import ModelSelectorDialog
    previous_font = ui.app.font()
    if os.name == "nt":
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name))
        ui.app.setFont(QFont("Segoe UI", 10))
    output = Path(os.environ.get("COLLECTIGEN_ARTWORK_CAPTURE_DIR", ui.tmp / "captures"))
    output.mkdir(parents=True, exist_ok=True); monkeypatch.setattr(visual, "OUTPUT", output)
    reports = []
    selected_states = set(filter(None, os.environ.get("COLLECTIGEN_ARTWORK_CAPTURE_STATES", "").split(",")))
    def capture(widget, name, width=1040, height=860):
        if selected_states and name not in selected_states: return
        reports.append(visual.capture(ui.app, widget, "1080p_artwork_" + name, width, height))
    selector = None
    try:
        dialog = ui.open(); reviewed(ui, dialog)
        for theme in ("dark", "light"):
            apply_theme(ui.app, theme, False); capture(dialog, "review_" + theme)
        dialog.preview.toggle_temporary_reveal(); capture(dialog, "temporary_reveal")
        dialog.apply.click(); wait(ui.app, lambda: dialog._task is None)
        dialog.remove.click(); capture(dialog, "remove_review")
        descriptor = dialog._descriptor
        thumbnail = ui.service.root / descriptor["operation_id"] / "thumbnail.png"
        saved = thumbnail.read_bytes(); thumbnail.unlink()
        dialog.reload(); wait(ui.app, lambda: dialog._task is None); capture(dialog, "unavailable")
        assert dialog.apply.text() == "Apply Artwork" and "Remove only" not in dialog.consequences.text()
        thumbnail.write_bytes(saved)
        Image.new("RGB", (160, 100), "green").save(ui.source)
        reviewed(ui, dialog)
        with monkeypatch.context() as scoped:
            scoped.setattr(ui.service, "_publish", lambda *a, **kw: (_ for _ in ()).throw(OSError("Synthetic interruption")))
            dialog.apply.click(); wait(ui.app, lambda: dialog._task is None)
        dialog.recovery.click(); wait(ui.app, lambda: dialog._task is None); capture(dialog, "recovery")
        dialog.reject()
        selector = ModelSelectorDialog(ui.registry, ui.jobs, role="lora", settings=ui.settings)
        ui.scope.show(selector); wait(ui.app, lambda: selector._task is None and selector.browser.artwork_loader._task is None)
        selector.models.setCurrentItem(selector.models.topLevelItem(0))
        for theme in ("dark", "light"):
            apply_theme(ui.app, theme, False)
            for mode in ("cards", "thumbnails", "list", "details"):
                selector.browser.view_mode.setCurrentIndex(selector.browser.view_mode.findData(mode))
                capture(selector, mode + "_protected_" + theme, 1360, 940)
        ui.settings.gallery_blur_unknown = False; selector.browser._check_artwork_protection()
        for mode in ("cards", "thumbnails", "details"):
            selector.browser.view_mode.setCurrentIndex(selector.browser.view_mode.findData(mode))
            capture(selector, mode + "_visible", 1360, 940)
        from qt_app.model_workspace_dialog import ModelWorkspaceDialog
        workspace = ModelWorkspaceDialog(ui.registry, ui.jobs, settings=ui.settings)
        try:
            ui.scope.show(workspace); wait(ui.app, lambda: workspace._task is None and hasattr(workspace, "_settings_snapshot"))
            workspace.models.setCurrentItem(workspace.models.topLevelItem(0))
            capture(workspace, "models_launcher", 1560, 940)
        finally: workspace.reject()
        paths = ("qt_app/model_artwork_dialog.py", "qt_app/model_resource_browser.py", "qt_app/model_selector_dialog.py",
                 "qt_app/model_workspace_dialog.py", "core/model_artwork.py", "core/model_selection.py")
        (output / "report.json").write_text(json.dumps({"captures": reports, "source_sha256": {
            path: hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in paths}}, indent=2), encoding="utf-8")
        assert all(not row["issues"] for row in reports)
        assert all(row["actual_size"][0] <= 1920 and row["actual_size"][1] <= 1000 for row in reports)
    finally:
        if selector is not None: selector.reject()
        ui.app.setFont(previous_font); apply_theme(ui.app, "dark", False)
