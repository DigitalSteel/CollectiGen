from datetime import datetime, timezone
from threading import Event
from time import sleep
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QFileDialog

from core import training_workflow
from core.training_adapter_preview import SdScriptsSdxlLoraPreviewService
from qt_app.training_adapter_preview_dialog import TrainingAdapterPreviewDialog
from suite_core.manager.window import create_window, unconfigured
from training_adapter_fixtures import adapter_package


def wait(predicate):
    for _ in range(350):
        if predicate():
            return
        QTest.qWait(10)
        sleep(0.01)
    assert predicate()


@pytest.mark.parametrize("scenario", ["verified", "changed", "close", "image-close", "superseded-image-close"])
def test_manager_adapter_preview_returns_to_read_only_package(tmp_path, monkeypatch, scenario):
    app = QApplication.instance() or QApplication([])
    original_font = app.font()
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    package, registry, base = adapter_package(
        tmp_path, roles=("training", "validation"),
        update_config={"target_model_family": "SDXL", "output_kind": "lora"},
    )
    root = package.destination
    caption = root / package.verification.manifest["package_plan"]["items"][0]["caption_path"]
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    before.update({registry.path: registry.path.read_bytes(), base: base.read_bytes()})
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(root))

    def deny_execution(*args, **kwargs):
        pytest.fail("Manager preview must never look up a local trainer")

    monkeypatch.setattr(training_workflow, "_assets", deny_execution)
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(
        layout=SimpleNamespace(data_root=tmp_path)))
    window = create_window(unconfigured(datetime.now(timezone.utc)),
                           normal_entry_session=session, krea_registry_path=registry.path)
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    errors = []
    entered, release = Event(), Event()
    observed_cancel = []
    image_close = scenario in ("image-close", "superseded-image-close")
    closing = image_close or scenario == "close"
    finished = []
    finish = TrainingAdapterPreviewDialog._finish

    def retain_task(dialog, task, callback, value):
        finished.append(task)
        finish(dialog, task, callback, value)

    monkeypatch.setattr(TrainingAdapterPreviewDialog, "_finish", retain_task)
    if scenario == "close":
        def hold(_service, _package, _registry, _recipe, *, progress, should_cancel):
            entered.set()
            assert release.wait(6)
            observed_cancel.append(should_cancel())
            raise InterruptedError("Synthetic preview stopped")

        monkeypatch.setattr(SdScriptsSdxlLoraPreviewService, "preview", hold)
    elif image_close:
        from qt_app import training_adapter_preview_dialog

        def hold_image(*args, should_cancel):
            entered.set()
            assert release.wait(6)
            observed_cancel.append(should_cancel())
            raise InterruptedError("Synthetic image check stopped")

        monkeypatch.setattr(training_adapter_preview_dialog, "verified_adapter_image_path", hold_image)

    def check_preview():
        preview = app.activeModalWidget()
        try:
            assert isinstance(preview, TrainingAdapterPreviewDialog)
            if closing:
                if image_close:
                    wait(lambda: preview.preview is not None)
                    preview.images.setCurrentItem(preview.images.topLevelItem(0))
                worker = "_image_task" if image_close else "_task"
                wait(entered.is_set)
                original = getattr(preview, worker)
                if scenario == "superseded-image-close":
                    preview.rank.stepUp()
                    assert preview._image_task is None
                assert not window.close()
                assert window.isVisible() and preview.isVisible()
                assert window._krea_review_dialog.isVisible()
                if scenario != "superseded-image-close":
                    assert getattr(preview, worker) is original
                original.signals.progress.emit(1, 2, "Late progress after Close")
                assert "Stopping the read-only preview" in preview.status.text()
                assert preview.grab().save(str(tmp_path / "preview-closing.png"))
                return
            if scenario == "changed":
                wait(lambda: "package changed" in preview.status.text())
                assert preview.preview is None
            else:
                wait(lambda: preview.preview is not None)
                assert preview.preview.base_status == "identity_verified"
                assert "hero" in preview.goal.text()
            settled_status = preview.status.text()
            assert "package changed" in settled_status if scenario == "changed" else "manual package remains available" in settled_status
            assert finished
            finished[-1].signals.progress.emit(1, 2, "Late progress after result")
            assert preview.status.text() == settled_status
            assert not preview.local_training_button.isEnabled()
            assert preview.grab().save(str(tmp_path / "preview-result.png"))
            preview.findChild(QDialogButtonBox).button(QDialogButtonBox.Close).click()
        except Exception as error:
            errors.append(error)
            if isinstance(preview, TrainingAdapterPreviewDialog):
                preview.reject()
        finally:
            release.set()

    def check_review():
        review = window._krea_review_dialog
        try:
            assert review is not None
            wait(review.adapter_button.isVisible)
            if scenario == "changed":
                caption.write_bytes(before[caption] + b" synthetic change")
                before[caption] = caption.read_bytes()
            QTimer.singleShot(0, check_preview)
            review.adapter_button.click()
            assert not errors, errors
            if closing:
                assert not review.isVisible()
                return
            assert review.isVisible() and review.adapter_button.isEnabled()
            assert package.verification.package_fingerprint in review.sections[0].toPlainText()
        except Exception as error:
            errors.append(error)
        finally:
            if review is not None and review.isVisible():
                review.return_button.click()

    try:
        QTimer.singleShot(0, check_review)
        window.krea_training_review_button.click()
        assert not errors, errors
        if closing:
            wait(lambda: not window.isVisible())
            assert window._krea_review_dialog is None
            assert observed_cancel == [True]
        else:
            assert window.close()
        assert all(p.read_bytes() == data for p, data in before.items())
    finally:
        release.set()
        window.close()
        app.processEvents()
        app.setFont(original_font)
        QFontDatabase.removeApplicationFont(font)
