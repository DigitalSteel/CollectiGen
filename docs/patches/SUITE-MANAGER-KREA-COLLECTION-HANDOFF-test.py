"""Canonical collection export into the read-only Manager Krea report."""
from datetime import datetime, timezone
import hashlib
import json
from time import monotonic

from PIL import Image
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QFileDialog

from core.collection_training_version import (
    apply_collection_training_export,
    capture_collection_training_version,
    prepare_collection_training_export,
)
from core.concept_groups import ConceptGroupStore
from core.export_profile import ExportProfile
from core.federated_dataset import LibraryImageIdentity
from core.image_record import ImageRecord
from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
from core.tag_database import TagDatabase
from core.training_candidate_selection import (
    TrainingCandidateSelectionService, TrainingGoal, TrainingPermissionDisposition,
)
from suite_core.manager.krea_training_review import KreaTrainingReviewDialog
from suite_core.manager.window import create_window, unconfigured


def test_collection_export_to_read_only_krea_report(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    base = tmp_path / "fixture.safetensors"
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    base.write_bytes(len(header).to_bytes(8, "little") + header + b"1234")
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    base_id = registry.register(inspect_model_resource(base), role="checkpoint", family="Krea 2",
                                expected_registry=registry.snapshot()[1])

    collection = ConceptGroupStore(tmp_path / "collections.json")
    group = collection.create("Fixture", expected_revision=collection.snapshot()[1])
    paths = [tmp_path / "one.png", tmp_path / "two.png"]
    identities = {path: LibraryImageIdentity("synthetic", path.name) for path in paths}
    for index, path in enumerate(paths):
        Image.new("RGB", (768 + index, 896), (30 + index, 50, 70)).save(path)
        record = ImageRecord(path)
        record.annotation.sdxl_tags = ["hero", f"pose_{index}"]
        record.modified = True
        record.save_sidecar(force=True)
    collection.add_members(group["id"], [
        {"library_id": "synthetic", "relative_path": path.name,
         "image_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
         "provenance": {"synthetic": True}}
        for path in paths
    ], expected_revision=collection.snapshot()[1])
    selection = TrainingCandidateSelectionService(TagDatabase(tmp_path / "tags.json"))
    plan = selection.plan(paths, TrainingGoal("Teach hero", kind="character",
        target_model_family="Krea 2", base_model_id=base_id),
        identities=identities, profile=ExportProfile(target_model_family="Krea 2"))
    plan = selection.apply_permission_disposition(
        plan, TrainingPermissionDisposition("proceed", "Synthetic fixture only.", True))
    version = capture_collection_training_version(collection, group["id"], plan)
    package = tmp_path / "package"
    prepared = prepare_collection_training_export(version, collection, group["id"], plan, package)
    assert prepared.package_plan.ready, prepared.package_plan.issues
    result = apply_collection_training_export(prepared, collection, prepared.package_plan.decision.execution())
    verified = result.package_result.verification
    assert verified and verified.valid, result.package_result.issues
    binding = verified.manifest["collection_version"]
    assert binding["version_id"] == version.version_id
    assert binding["candidate_plan_fingerprint"] == plan.to_manifest_dict()["plan_fingerprint"]
    collection.edit(group["id"], "Renamed after export", "", expected_revision=collection.snapshot()[1])
    original = {path.relative_to(package): path.read_bytes() for path in package.rglob("*") if path.is_file()}

    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    window = create_window(unconfigured(datetime.now(timezone.utc)), krea_registry_path=registry.path)
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    app.processEvents()
    button = window.krea_training_review_button
    assert button.isVisible() and button.isEnabled()
    capture = tmp_path / "captures"
    capture.mkdir()
    assert window.grab().save(str(capture / "applications.png"))
    try:
        monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: "")
        QTest.mouseClick(button, Qt.LeftButton)
        assert not window.findChildren(KreaTrainingReviewDialog)
        empty = tmp_path / "empty-package"
        empty.mkdir()

        def review_selected(destination, *, valid):
            monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(destination))
            deadline = monotonic() + 15
            observed = {}
            errors = []

            def inspect():
                dialog = app.activeModalWidget()
                if (isinstance(dialog, KreaTrainingReviewDialog)
                        and not dialog.status.text().startswith("Checking")):
                    try:
                        observed["status"] = dialog.status.text()
                        observed["readiness"] = dialog.sections[0].toPlainText()
                        observed["tabs_enabled"] = dialog.tabs.isEnabled()
                        observed["dataset_visible"] = dialog.dataset_button.isVisible()
                        screen = "valid-report.png" if valid else "invalid-report.png"
                        assert dialog.grab().save(str(capture / screen))
                        QTest.mouseClick(dialog.return_button, Qt.LeftButton)
                        assert not dialog.isVisible()
                    except Exception as error:
                        errors.append(error)
                        dialog.close()
                elif monotonic() < deadline:
                    QTimer.singleShot(20, inspect)
                elif isinstance(dialog, KreaTrainingReviewDialog):
                    errors.append(AssertionError(dialog.status.text()))
                    dialog.close()

            QTimer.singleShot(0, inspect)
            QTest.mouseClick(button, Qt.LeftButton)
            assert not errors, errors
            assert window.navigation.currentRow() == window.page_rows["Applications"]
            assert button.isVisible() and button.isEnabled()
            return observed

        rejected = review_selected(empty, valid=False)
        assert not rejected["tabs_enabled"]
        assert "could not be verified" in rejected["status"]
        accepted = review_selected(package, valid=True)
        assert accepted["tabs_enabled"] and not accepted["dataset_visible"]
        assert "Exact registered base bytes verified" in accepted["status"]
        assert "Training readiness is unverified" in accepted["status"]
        assert f"Package fingerprint: {verified.package_fingerprint}" in accepted["readiness"]
        assert f"Collection version: {version.version_id}" in accepted["readiness"]
        assert f"Candidate plan: {binding['candidate_plan_fingerprint']}" in accepted["readiness"]
        assert f"Registered base: {base_id}" in accepted["readiness"]
        assert {path.relative_to(package): path.read_bytes()
                for path in package.rglob("*") if path.is_file()} == original
        assert window.close()
    finally:
        window.close()
        app.processEvents()
