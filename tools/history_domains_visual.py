"""Synthetic connected Collection and retained-copy History views at 1080p."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def collection_fixture(root):
    from core.settings import AppSettings
    from core.concept_groups import ConceptGroupStore
    from core.structured_history_configuration import StructuredHistoryConfigurationService, stage_binding, authority_signature
    from core.structured_history_workflow import collection_history_factory
    from core.collection_history_browser import CollectionHistoryBrowser
    settings = AppSettings()
    path = root / "profile" / "settings.json"
    settings.save(path)
    value = stage_binding(settings, {}, path, root / "Private history", root / "Private history" / "Collections",
        domains=("collections",), private_local=True)
    settings.update_structured_history_storage(value, expected={}, expected_authority=authority_signature(settings, path), path=path)
    configuration = StructuredHistoryConfigurationService(settings, settings_path=path)
    store = ConceptGroupStore(path.parent / "concept_groups.json", history_factory=collection_history_factory(configuration))
    group = store.create("Watercolor landscape studies", "A focused collection of coastal and forest studies.", expected_revision=store.snapshot()[1])
    from core.federated_dataset import LibraryImageIdentity
    image = root / "library" / "Coastal watercolor.png"
    image.parent.mkdir()
    image.write_bytes(b"Synthetic Collection membership proof")
    identity = LibraryImageIdentity("synthetic", image.name)
    dataset = SimpleNamespace(scope_library_ids=("synthetic",),
        path_for_identity=lambda selected: image if selected == identity else None,
        identity_for_path=lambda selected: identity if Path(selected) == image else None)
    browser = CollectionHistoryBrowser(configuration, store, group["id"], dataset, scope_current=lambda: True)
    original = browser.page().versions[0]
    store.add_members(group["id"], (dict(library_id="synthetic", relative_path=image.name,
        image_sha256=hashlib.sha256(image.read_bytes()).hexdigest()),), expected_revision=store.snapshot()[1])
    store.edit(group["id"], "Watercolor landscape studies — selected images",
        "A later description with unrelated collection name changes retained.", expected_revision=store.snapshot()[1])
    return browser, original, store, dataset


def organization_fixture(root):
    from core.settings import AppSettings
    from core.history_configuration import HistoryConfigurationService, stage_binding, source_signature
    from core.history_workflow import configured_capture
    from core.history_moves import HistoryMoveCoordinator
    from core.image_record import ImageRecord
    from core.edit_service import MoveHistoryService
    from core.recycle_bin import RecycleBinService
    from core.organization_history import OrganizationHistoryService
    from core.organization_history_browser import OrganizationHistoryBrowser
    source = root / "Ingest"
    recycle_root = root / "Recycle"
    source.mkdir(parents=True)
    recycle_root.mkdir()
    settings = AppSettings(ingest_directory=str(source), recycle_directory=str(recycle_root))
    path = root / "settings.json"
    settings.save(path)
    value = stage_binding(settings, {}, "ingest", root / "Private history", root / "Private history" / "Images", private_local=True)
    settings.update_history_storage(value, expected={}, expected_sources=source_signature(settings), path=path)
    config = HistoryConfigurationService(settings, settings_path=path)
    image = source / "Coastal watercolor study.png"
    image.write_bytes(b"Synthetic family; image pixels are not decoded")
    operation = configured_capture(config, (image,), operation_kind="manual_edit")
    record = ImageRecord(image, history_context=operation.context_for(image))
    record.annotation.plain_language = ["A synthetic watercolor study beside the sea."]
    record.save_sidecar(force=True)
    image.with_suffix(".txt").write_text("Synthetic training caption", encoding="utf-8")
    moves = MoveHistoryService(root / "moves.json", history_coordinator=HistoryMoveCoordinator(config))
    recycle = RecycleBinService(settings, moves, root / "recycle-index")
    copied = moves.copy(image, source / "Imported copies", group_id="synthetic-import-batch")
    browser = OrganizationHistoryBrowser(OrganizationHistoryService(moves), operation_targets=(copied.operation_id,))
    return browser, recycle


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from tools.test_evidence import build_test_evidence, claim_output_directory
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"), TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core.background_jobs import BackgroundJobManager
    from qt_app.collection_history_panel import CollectionHistoryPanel
    from qt_app.history_domain_panel import OrganizationHistoryPanel
    from qt_app.history_workspace_dialog import HistoryWorkspaceDialog
    from qt_app.concept_group_dialog import ConceptGroupDialog
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from version import VERSION
    import qt_visual_test as visual
    visual.OUTPUT = output
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name) < 0:
            raise RuntimeError("Segoe UI unavailable")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(APP_STYLESHEET)
    jobs = BackgroundJobManager()
    windows, views = [], []
    def settle(window):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            app.processEvents()
            if getattr(window, "_task", None) is None and getattr(window, "_pending", None) is None:
                app.processEvents()
                return
            time.sleep(.005)
        raise RuntimeError("Synthetic history job did not settle")
    def capture(window, name, size=(1540, 930)):
        window.show()
        settle(window)
        views.append(visual.capture(app, window, name, *size))
    try:
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            browser, original, store, dataset = collection_fixture(output / ("collections-" + theme))
            window = HistoryWorkspaceDialog(jobs, domains=(("collections", "Training Collection",
                lambda jobs, parent: CollectionHistoryPanel(browser, jobs, parent)),))
            windows.append(window)
            capture(window, "collection_history_versions_" + theme)
            panel = window.active_panel
            for index in range(panel.versions.topLevelItemCount()):
                item = panel.versions.topLevelItem(index)
                if item.data(0, Qt.UserRole) == original:
                    panel.versions.setCurrentItem(item)
                    break
            settle(window)
            panel.fields["description"].setChecked(True)
            panel.compare_button.click()
            capture(window, "collection_history_conflict_" + theme)
            panel.overwrite.setChecked(True)
            panel.compare_button.click()
            capture(window, "collection_history_reviewed_" + theme)
            assert panel.apply_button.isEnabled(), panel.status.text()
            panel.apply_button.click()
            capture(window, "collection_history_result_" + theme)
            from core.concept_groups import ConceptGroupStore
            off = ConceptGroupStore(store.path)
            off.edit(browser.group_id, "Watercolor studies updated while capture was Off",
                "Current saved details after a missing interval.", expected_revision=off.snapshot()[1])
            panel.observe_button.click()
            capture(window, "collection_history_observation_" + theme)
            assert panel._observation.plan.mode == "gap", panel.status.text()
            assert not panel.record_button.isEnabled()
            panel.confirm_observation.setChecked(True)
            capture(window, "collection_history_observation_reviewed_" + theme)
            raw = store.path.read_bytes()
            panel.record_button.click()
            capture(window, "collection_history_observation_result_" + theme)
            assert store.path.read_bytes() == raw
            window.hide()
            parent = ConceptGroupDialog(jobs, store, dataset, history_opener=lambda *_args: None)
            windows.append(parent)
            capture(parent, "collection_history_entry_" + theme, (1040, 760))
            parent.hide()
            organization, _recycle = organization_fixture(output / ("organization-" + theme))
            window = HistoryWorkspaceDialog(jobs, domains=(("organization", "File organization",
                lambda jobs, parent: OrganizationHistoryPanel(organization, jobs, parent)),))
            windows.append(window)
            capture(window, "organization_history_copy_" + theme)
            panel = window.active_panel
            assert panel.tree.topLevelItemCount() == 1, panel.status.text()
            panel.tree.topLevelItem(0).setCheckState(0, Qt.Checked)
            app.processEvents()
            panel.compare_button.click()
            capture(window, "organization_history_copy_recycle_review_" + theme)
            assert panel._comparison.ready, panel.detail.toPlainText()
            if panel.confirm.isVisible():
                panel.confirm.setChecked(True)
            panel.apply_button.click()
            capture(window, "organization_history_copy_recycle_result_" + theme)
            assert "complete: 1" in panel.status.text(), panel.status.text()
            window.hide()
            from qt_app.recycle_bin_dialog import RecycleBinDialog
            recycle_window = RecycleBinDialog(SimpleNamespace(settings=_recycle.settings, recycle=_recycle))
            windows.append(recycle_window)
            records = tuple(value.id for value in _recycle.store.records())
            assert records
            recycle_window.focus_record_ids(records)
            capture(recycle_window, "recycle_exact_completion_" + theme, (1180, 760))
            assert not recycle_window.records.selectionModel().selectedRows()
            recycle_window.hide()
    finally:
        for window in windows:
            window.reject()
            settle(window)
        jobs.shutdown()
        app.processEvents()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views), "issues": {row["name"]: row["issues"] for row in views if row["issues"]}}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
