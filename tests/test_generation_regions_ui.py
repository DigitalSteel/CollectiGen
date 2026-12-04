"""Synthetic rectangular prompt editor decisions, without source images."""
import pytest

from PySide6.QtWidgets import QDialog
from PySide6.QtCore import QRectF

from core.generation_regions import empty_region_spec, render_region_prompt
from qt_app.generation_regions_dialog import GenerationRegionsDialog, PercentSpinBox, RegionSketch


def _fill(entry, *, prompt, x, y, width, height, strength=100):
    entry["prompt"].setPlainText(prompt)
    for key, value in dict(x=x, y=y, width=width, height=height,
                           strength=strength).items():
        entry["fields"][key].setValue(value)


def test_sketch_preserves_portrait_and_landscape_geometry_and_percent_precision(qt_test_scope):
    for width, height in ((1024, 768), (512, 1024)):
        sketch = RegionSketch(width, height)
        sketch.resize(500, 300)
        canvas = sketch.canvas_rect()
        assert abs(canvas.width() / canvas.height() - width / height) < 1e-9
        assert abs(canvas.center().x() - QRectF(sketch.rect()).center().x()) < 1e-9
        assert abs(canvas.center().y() - QRectF(sketch.rect()).center().y()) < 1e-9
        box = sketch.region_rect({"x": .25, "y": .1, "width": .5, "height": .6})
        assert abs((box.x() - canvas.x()) / canvas.width() - .25) < 1e-9
        assert abs((box.y() - canvas.y()) / canvas.height() - .1) < 1e-9
        assert abs(box.width() / canvas.width() - .5) < 1e-9
        assert abs(box.height() / canvas.height() - .6) < 1e-9
    spin = PercentSpinBox(); spin.setRange(0, 100); spin.setDecimals(6); spin.setSuffix(" %")
    spin.setValue(5.125001)
    assert spin.text() == "5.125001 %"
    spin.setValue(5)
    assert spin.text() == "5 %"
    assert spin.decimals() == 6


def test_dialog_add_preview_apply_and_remove_all(qt_test_scope):
    dialog = GenerationRegionsDialog(None, global_prompt="A synthetic landscape",
        width=512, height=512)
    assert dialog.apply_button.isEnabled()
    assert not dialog.entries[0]["remove"].isEnabled()
    dialog.add_button.click()
    assert not dialog.apply_button.isEnabled()
    _fill(dialog.entries[0], prompt="blue sky", x=0, y=0, width=50, height=100)
    assert dialog.apply_button.isEnabled()
    assert "<region:0.0,0.0,0.5,1.0,1.0>blue sky<region:end>" in dialog.preview.toPlainText()
    dialog.add_button.click()
    _fill(dialog.entries[1], prompt="red earth", x=50, y=0, width=50, height=100)
    assert dialog.apply_button.isEnabled()
    dialog.entries[0]["remove"].click()
    assert dialog.entries[0]["prompt"].toPlainText() == "red earth"
    assert not dialog.entries[1]["active"]
    dialog.clear_button.click()
    assert dialog.preview.toPlainText() == "A synthetic landscape"
    dialog.apply_button.click()
    assert dialog.result() == QDialog.Accepted
    assert dialog.accepted_spec["regions"] == []


def test_dialog_blocks_overlap_markup_and_stale_canvas_until_review(qt_test_scope):
    spec = empty_region_spec(512, 512)
    spec["regions"] = [dict(x=0, y=0, width=.5, height=1, strength=1, prompt="left"),
                       dict(x=.5, y=0, width=.5, height=1, strength=1, prompt="right")]
    dialog = GenerationRegionsDialog(None, global_prompt="Synthetic scene", width=768,
        height=512, spec=spec)
    assert not dialog.apply_button.isEnabled()
    assert "Canvas size changed" in dialog.status.text()
    dialog.rebase_button.click()
    assert dialog.apply_button.isEnabled()
    dialog.entries[1]["fields"]["x"].setValue(40)
    assert not dialog.apply_button.isEnabled()
    assert "overlap" in dialog.status.text()
    dialog.entries[1]["fields"]["x"].setValue(50)
    dialog.entries[1]["prompt"].setPlainText("embedding:forbidden")
    assert not dialog.apply_button.isEnabled()
    dialog.entries[1]["prompt"].setPlainText("right")
    dialog.apply_button.click()
    assert dialog.accepted_spec["base_canvas"] == {"width": 768, "height": 512}
    assert render_region_prompt("Synthetic scene", dialog.accepted_spec,
                                width=768, height=512).count("<region:") == 4
    clear_dialog = GenerationRegionsDialog(None, global_prompt="Synthetic scene", width=768,
        height=512, spec=spec)
    clear_dialog.clear_button.click()
    assert clear_dialog.apply_button.isEnabled()
    clear_dialog.apply_button.click()
    assert clear_dialog.accepted_spec["regions"] == []


def test_dialog_rejects_invalid_saved_region(qt_test_scope):
    spec = empty_region_spec(512, 512)
    spec["regions"] = [dict(x=.8, y=.1, width=.5, height=.5,
                            strength=1, prompt="invalid")]
    with pytest.raises(ValueError, match="beyond"):
        GenerationRegionsDialog(None, global_prompt="Scene", width=512, height=512, spec=spec)
    spec["base_canvas"] = None
    with pytest.raises(ValueError, match="canvas is invalid"):
        GenerationRegionsDialog(None, global_prompt="Scene", width=512, height=512, spec=spec)
    spec["base_canvas"] = {"width": 512, "height": 512, "unknown": True}
    with pytest.raises(ValueError, match="canvas fields"):
        GenerationRegionsDialog(None, global_prompt="Scene", width=512, height=512, spec=spec)
