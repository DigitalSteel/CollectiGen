"""Complete synthetic Image Knowledge -> Tag creation -> editor return gate."""
from __future__ import annotations

import gc
import json
import time
import weakref
from pathlib import Path
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.usefixtures("qt_test_scope")


def _wait_for_completion(pending, timeout_ms=30000):
    from PySide6.QtCore import QEventLoop, QTimer
    if not pending():
        return
    loop = QEventLoop()
    poll = QTimer(); poll.setInterval(5)
    poll.timeout.connect(lambda: loop.quit() if not pending() else None)
    timeout = QTimer(); timeout.setSingleShot(True)
    timeout.timeout.connect(loop.quit)
    poll.start(); timeout.start(timeout_ms)
    try:
        loop.exec()
    finally:
        poll.stop(); timeout.stop()
    assert not pending(), "The synthetic workflow exceeded its completion deadline."


class CachedImageIndex:
    def __init__(self, root, names):
        self.records = tuple(SimpleNamespace(
            path=root / f"image-{index:05d}.png",
            tags=(names[index % 56], names[(index + 11) % 56]),
            tag_sources={name: ("Confirmed Image Knowledge",)
                         for name in (names[index % 56], names[(index + 11) % 56])},
            sidecar_exists=True,
        ) for index in range(10000))
        self.all_records_calls = 0

    def all_records(self):
        self.all_records_calls += 1
        return self.records


def test_six_tag_creations_keep_complete_flow_responsive(monkeypatch, tmp_path):
    from PySide6.QtCore import QThreadPool, QTimer
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QPushButton
    from core import AppSettings, ImageRecord
    from core.background_jobs import BackgroundJobManager
    from qt_app.main_window import TagManagerWindow
    import qt_app.image_data_editor as editor_module
    from test_knowledge_workbench import _knowledge_page
    from tools.test_evidence import build_test_evidence
    from version import VERSION

    app = QApplication.instance() or QApplication([])
    page, _, module = _knowledge_page(monkeypatch, tmp_path, tag_count=20000)
    save_pool = QThreadPool(); page.pool = save_pool
    manager = BackgroundJobManager(); page._background_jobs = manager
    page.tags._app_tag_semantic_service = page._tag_semantic_service
    page.tags._app_relationship_workspace = page._tag_semantic_service.workspace
    monkeypatch.setattr(editor_module, "DEFAULTS_DIR", module.DEFAULTS_DIR)
    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", module.CATEGORIES_PATH)
    context = editor_module.prepare_image_data_editor_context(page.tags, page.characters)
    assert context.related_tag_service.semantic_relationships is page._tag_semantic_service
    image = tmp_path / "generated-image.png"; image.write_bytes(b"synthetic fixture")
    record = ImageRecord(image)
    names = [f"workbench tag {index:04d}" for index in range(63)]
    record.annotation.sdxl_tags = names[:56]
    record.annotation.source["candidate_findings"] = [
        {"kind":"tag", "value":name, "sources":["Synthetic AI Tags"]}
        for name in names[56:]
    ]
    preview = QImage(64, 64, QImage.Format_RGB32)
    preview.fill(0xFF506070)
    editor = editor_module.ImageDataEditor(
        record, settings=AppSettings(), knowledge=page.tags,
        characters=page.characters, allow_ai=False, image_knowledge_only=True,
        preview_image=preview,
        prepared_context=context, preparation_complete=True,
    )
    del context  # Production consumes this one-shot construction snapshot.
    editor.prose.setPlainText("Keep this unsaved description")
    page.show(); editor.show(); app.processEvents()
    index = CachedImageIndex(tmp_path / "cached", names)
    page.state.dataset.index = index
    window = SimpleNamespace(_ensure_page=lambda _:None, knowledge_page=page)
    flows = []; collections = []; collection_start = {}

    def observe_collection(phase, info):
        generation = info["generation"]
        if phase == "start":
            collection_start[generation] = time.perf_counter()
        elif generation in collection_start:
            collections.append({"generation":generation,
                "seconds":time.perf_counter()-collection_start.pop(generation),
                "collected":info["collected"]})

    def create(dialog):
        buttons = dialog.findChild(QDialogButtonBox)
        button = next(button for button in buttons.findChildren(QPushButton)
                      if button.text() == "Create SDXL Tag")
        button.click()
        _wait_for_completion(lambda: page._tag_save_task is not None, 60000)
        return dialog.result()

    monkeypatch.setattr(QDialog, "exec", create)
    gc.callbacks.append(observe_collection)
    try:
        for step in range(6):
            previous = weakref.ref(page.tags.tags["workbench_tag_19999"])
            predecessor = page.category_workspace.session
            name = f"workflow created tag {step}"
            started = time.perf_counter(); ticks = [started]
            timer = QTimer(); timer.setInterval(10)
            timer.timeout.connect(lambda ticks=ticks:ticks.append(time.perf_counter()))
            timer.start()
            try:
                TagManagerWindow.create_system_tag(window,name,editor)
                _wait_for_completion(lambda:getattr(page,"_category_refresh_pending",False))
                app.processEvents(); ticks.append(time.perf_counter())
            finally:
                timer.stop(); timer.timeout.disconnect()
            flows.append({"step":step,"seconds":time.perf_counter()-started,
                "max_event_gap_seconds":max(b-a for a,b in zip(ticks,ticks[1:])),
                "unchanged_record_reused":previous() is page.tags.tags["workbench_tag_19999"],
                "predecessor_retired":predecessor.ownership_state == "retired"})
            assert page.tags.find(name) is not None and name in editor.current_tags
            assert editor.prose.toPlainText() == "Keep this unsaved description"
            assert record.annotation.sdxl_tags == names[:56]
            assert not record.sidecar_path.exists()
            assert not index.all_records_calls
    finally:
        gc.callbacks.remove(observe_collection)
        report = {"fixture":{"tags":20000,"cached_images":10000,
            "confirmed":56,"pending":7,"consecutive_flows":6},
            "wait_strategy":"native Qt event loop", "budget_seconds":0.25,
            "flows":flows, "collections":collections}
        report.update(build_test_evidence(Path(__file__).resolve().parents[1], VERSION, Path(__file__)))
        (tmp_path / "tag-workflow-responsiveness.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8")
        editor._confirm_discard = lambda: True; editor.close()
        save_pool.waitForDone(30000)
        page.request_background_shutdown(); manager.shutdown(wait=True,timeout=30)
        page.close(); app.processEvents()
    assert len(flows) == 6
    assert all(flow["predecessor_retired"] for flow in flows), flows
    assert all(flow["unchanged_record_reused"] for flow in flows), flows
    assert max(flow["max_event_gap_seconds"] for flow in flows) < 0.25, flows
