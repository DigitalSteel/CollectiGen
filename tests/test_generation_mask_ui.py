from io import BytesIO

from PIL import Image
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage, QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QGraphicsBlurEffect

from core.generation_masks import MaskPayload
from qt_app import generation_mask_dialog
from qt_app.generation_mask_dialog import GenerationMaskDialog


def source_png():
    output = BytesIO()
    Image.new("RGB", (20, 20), (12, 34, 56)).save(output, format="PNG")
    return output.getvalue()


def reveal(dialog):
    dialog.source_protection.reveal_temporarily()
    assert dialog.canvas.editable


def test_paint_undo_redo_invert_apply_preserves_source(qt_test_scope):
    source = source_png()
    dialog = GenerationMaskDialog(source)
    dialog.show()
    reveal(dialog)
    dialog.canvas.set_scale(10)
    dialog.brush_size.setValue(3)
    QTest.mouseClick(dialog.canvas, Qt.LeftButton, pos=QPoint(80, 80))
    painted = dialog.canvas.mask.copy()
    assert painted.pixelColor(10, 10).red() > 0
    assert dialog.undo_button.isEnabled()
    dialog.undo_button.click()
    assert dialog.canvas.mask.pixelColor(10, 10).red() == 0
    dialog.redo_button.click()
    assert dialog.canvas.mask.pixelColor(10, 10).red() > 0
    dialog.invert_button.click()
    assert dialog.canvas.mask.pixelColor(0, 0).red() == 255
    dialog.invert_button.click()
    assert dialog.canvas.mask.pixelColor(0, 0).red() == 0
    dialog.feather.setValue(4)
    dialog.apply_button.click()
    payload = dialog.result_payload()
    assert dialog.result() == QDialog.Accepted
    assert isinstance(payload, MaskPayload)
    assert payload.width == payload.height == 20 and payload.feather_px == 4
    assert source == source_png()


def test_erase_clear_cancel_keeps_parent_draft_unmodified(qt_test_scope):
    source = source_png()
    draft = {"prompt": "leave me alone"}
    dialog = GenerationMaskDialog(source)
    dialog.show()
    reveal(dialog)
    dialog.canvas.set_scale(10)
    dialog.brush_size.setValue(3)
    QTest.mouseClick(dialog.canvas, Qt.LeftButton, pos=QPoint(80, 80))
    dialog.erase_button.click()
    QTest.mouseClick(dialog.canvas, Qt.LeftButton, pos=QPoint(80, 80))
    assert dialog.canvas.mask.pixelColor(10, 10).red() == 0
    dialog.invert_button.click()
    dialog.clear_button.click()
    assert dialog.canvas.mask.pixelColor(0, 0).red() == 0
    dialog.reject()
    assert dialog.result_payload() is None
    assert draft == {"prompt": "leave me alone"}
    assert source == source_png()


def test_apply_empty_mask_stays_open_with_actionable_status(qt_test_scope):
    dialog = GenerationMaskDialog(source_png())
    reveal(dialog)
    dialog.apply_button.click()
    assert dialog.result_payload() is None
    assert "Paint at least one" in dialog.status.text()


def test_qimage_source_and_saved_mask_reopen_without_source_file(qt_test_scope):
    image = QImage(20, 20, QImage.Format_RGB32)
    image.fill(QColor(12, 34, 56))
    dialog = GenerationMaskDialog(image)
    reveal(dialog)
    dialog.invert_mask()
    dialog.apply_mask()
    payload = dialog.result_payload()
    reopened = GenerationMaskDialog(image, initial_mask_png=payload.mask_png)
    assert reopened.canvas.mask.pixelColor(0, 0).red() == 255
    assert reopened.result_payload() is None


def test_crop_context_outline_padding_and_cancel_are_draft_local(qt_test_scope):
    dialog = GenerationMaskDialog(source_png())
    dialog.show()
    reveal(dialog)
    dialog.canvas.set_scale(10)
    dialog.brush_size.setValue(3)
    QTest.mouseClick(dialog.canvas, Qt.LeftButton, pos=QPoint(80, 80))
    dialog.crop_context.setChecked(True)
    dialog.crop_padding.setValue(2)
    dialog._update_crop_preview()
    assert dialog.canvas.crop_region is not None
    assert dialog.canvas.crop_region[0] <= 8 < dialog.canvas.crop_region[2]
    assert "Generator context" in dialog.crop_preview.text()
    dialog.apply_button.click()
    payload = dialog.result_payload()
    assert payload.operation_version == 2
    assert payload.crop_region == dialog.canvas.crop_region
    cancelled = GenerationMaskDialog(source_png(), initial_mask_png=payload.mask_png)
    cancelled.crop_context.setChecked(True)
    cancelled.reject()
    assert cancelled.result_payload() is None


def test_unrated_source_is_blurred_and_unpaintable_until_local_reveal(qt_test_scope):
    dialog = GenerationMaskDialog(source_png())
    dialog.show()
    dialog.canvas.set_scale(10)
    assert isinstance(dialog.canvas.graphicsEffect(), QGraphicsBlurEffect)
    assert not dialog.canvas.editable
    QTest.mouseClick(dialog.canvas, Qt.LeftButton, pos=QPoint(80, 80))
    assert dialog.canvas.mask.pixelColor(10, 10).red() == 0
    dialog.invert_mask()
    assert dialog.canvas.mask.pixelColor(0, 0).red() == 0
    dialog.apply_mask()
    assert dialog.result_payload() is None
    reveal(dialog)
    QTest.mouseClick(dialog.canvas, Qt.LeftButton, pos=QPoint(80, 80))
    assert dialog.canvas.mask.pixelColor(10, 10).red() > 0
    dialog.prepare_for_privacy_capture()
    assert isinstance(dialog.canvas.graphicsEffect(), QGraphicsBlurEffect)
    assert not dialog.canvas.editable
    reveal(dialog)
    dialog.hide(); dialog.show()
    assert isinstance(dialog.canvas.graphicsEffect(), QGraphicsBlurEffect)
    assert not dialog.canvas.editable
    dialog.reject()


def test_rectangle_ellipse_and_document_roundtrip_preserve_draft(qt_test_scope):
    source = source_png()
    dialog = GenerationMaskDialog(source)
    dialog.show()
    reveal(dialog)
    dialog.canvas.set_scale(10)
    dialog.rectangle_button.click()
    QTest.mousePress(dialog.canvas, Qt.LeftButton, pos=QPoint(20, 20))
    QTest.mouseRelease(dialog.canvas, Qt.LeftButton, pos=QPoint(100, 100))
    assert dialog.canvas.mask.pixelColor(5, 5).red() == 255
    assert dialog.canvas.mask.pixelColor(15, 15).red() == 0
    dialog.ellipse_button.click()
    QTest.mousePress(dialog.canvas, Qt.LeftButton, pos=QPoint(100, 100))
    QTest.mouseRelease(dialog.canvas, Qt.LeftButton, pos=QPoint(190, 190))
    assert dialog.canvas.mask.pixelColor(15, 15).red() == 255
    dialog.feather.setValue(2)
    saved = dialog.export_mask_bytes()
    other = GenerationMaskDialog(source)
    reveal(other)
    other.import_mask_bytes(saved)
    assert other.canvas.mask.pixelColor(5, 5).red() == 255
    assert other.canvas.mask.pixelColor(15, 15).red() == 255
    assert other.feather.value() == 2
    other.undo()
    assert other.canvas.mask.pixelColor(5, 5).red() == 0
    other.redo()
    assert other.canvas.mask.pixelColor(5, 5).red() == 255
    other.apply_mask()
    assert other.result_payload() is not None
    assert source == source_png()


def test_mask_document_import_rejects_different_source_without_change(qt_test_scope):
    first = GenerationMaskDialog(source_png())
    reveal(first)
    first.invert_mask()
    raw = first.export_mask_bytes()
    altered = BytesIO()
    Image.new("RGB", (20, 20), (1, 2, 3)).save(altered, format="PNG")
    second = GenerationMaskDialog(altered.getvalue())
    reveal(second)
    with pytest.raises(ValueError, match="source image no longer matches"):
        second.import_mask_bytes(raw)
    assert second.canvas.mask.pixelColor(0, 0).red() == 0


def test_user_chosen_mask_file_exports_without_overwrite_and_reimports(qt_test_scope, tmp_path, monkeypatch):
    source = source_png()
    path = tmp_path / "paint.cgmask.json"
    first = GenerationMaskDialog(source)
    reveal(first)
    first.invert_mask()
    monkeypatch.setattr(generation_mask_dialog.QFileDialog, "getSaveFileName",
                        lambda *args: (str(path), ""))
    first.choose_export_mask()
    saved = path.read_bytes()
    assert b"collectigen-mask" in saved
    first.choose_export_mask()
    assert path.read_bytes() == saved
    assert "already exists" in first.status.text()
    second = GenerationMaskDialog(source)
    reveal(second)
    monkeypatch.setattr(generation_mask_dialog.QFileDialog, "getOpenFileName",
                        lambda *args: (str(path), ""))
    second.choose_import_mask()
    assert second.canvas.mask.pixelColor(0, 0).red() == 255
    assert "imported" in second.status.text()
