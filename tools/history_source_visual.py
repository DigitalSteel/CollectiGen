"""Isolated source-correction and exclusion recovery presentation evidence."""
from pathlib import Path
from contextlib import nullcontext
import argparse
import json
import os
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def source_outcome(root, scenario):
    from core.source_correction import SourceCorrectionResult, PAIRED_IMAGE_KNOWLEDGE
    from core.metadata_source_correction import ManagedMetadataCorrectionResult
    if scenario == "metadata_held":
        return ManagedMetadataCorrectionResult("held",
            "Managed Metadata was published, but its saved-history completion needs recovery. Keep the current image and review this exact image before retrying.",
            root / "selected.png")
    return SourceCorrectionResult("held",
        "Training TXT was updated, but the paired Image Knowledge change did not finish. Current data and the private recovery receipt were retained."
        if scenario == "paired_partial" else
        "This exact image has pending saved history. Resolve its recovery before correcting Training TXT.",
        root / "selected.txt", meaning=PAIRED_IMAGE_KNOWLEDGE if scenario == "paired_partial" else "source_only")


def source_plan(root, *, native=True):
    from core import SourceCorrectionPlan, SourceCorrectionChoice, ExternalWriteDecision
    return SourceCorrectionPlan(
        image=root / "selected.png", source_path=root / "selected.txt",
        source_kind="training_txt", value_kind="tag", value="blue eyes",
        disposition="change", detail="Remove this exact value from Training TXT; Image Knowledge stays unchanged.",
        original_text="blue eyes, solo", updated_text="solo",
        choices=(SourceCorrectionChoice("source_only", "Remove only from this Training TXT",
            "Image Knowledge stays unchanged; a future caption export may emit it again.", "source_correction"),),
        write_decision=ExternalWriteDecision.from_values(backup_enabled=False),
        history_operation=SimpleNamespace(operation_id="synthetic-history") if native else None)


def exclusion_page(image):
    from PySide6.QtWidgets import QWidget
    page = QWidget()
    page.dataset = SimpleNamespace(images=[image], index=None)
    page.state = SimpleNamespace(knowledge=None)
    page._projection_exclusion_scope = {"image":str(image), "value":"blue eyes"}
    page._projection_exclusion_guard = None
    return page


def exclusion_interruption(page, image, show_message=None):
    """Exercise the actual Dataset apply/error route with one synthetic outcome."""
    import qt_app.dataset_page as module
    from core.projection_exclusion import TrainingProjectionExclusionResult
    plan = SimpleNamespace(disposition="change", will_write=True, image=image, value="blue eyes")
    result = TrainingProjectionExclusionResult("held",
        "The saved exclusion may already have changed before history completion stopped.", image, "blue eyes", False)
    service = SimpleNamespace(plan=lambda *a, **k:plan, apply=lambda value:result)
    with patch.object(module, "TrainingProjectionExclusionService", return_value=service), \
            patch.object(module.DatasetPage, "_storage_scope_ready", return_value=True), \
            patch.object(module.QMessageBox, "question", return_value=module.QMessageBox.Yes), \
            (patch.object(module.QMessageBox, "information", side_effect=show_message)
             if show_message is not None else nullcontext()):
        module.DatasetPage._apply_projection_exclusion(page, {
            "image":str(image), "value":"blue eyes", "exclude":True})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from tools.test_evidence import claim_output_directory, build_test_evidence
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    from PySide6.QtWidgets import QApplication, QVBoxLayout
    from PySide6.QtGui import QFont, QFontDatabase
    from qt_app.source_correction_dialog import (
        SourceCorrectionResultDialog, SourceCorrectionProtectionDialog, SourceCorrectionPlanDialog)
    from core import AppSettings, ExternalWritePolicy
    from qt_app.components import window_status_footer
    from qt_app.theme import apply_theme
    from version import VERSION
    import qt_visual_test as visual
    visual.OUTPUT = output
    app = QApplication.instance() or QApplication([])
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name) < 0:
            raise RuntimeError("Segoe UI unavailable")
    app.setFont(QFont("Segoe UI", 10)); app.setStyle("Fusion")
    source = output / "Synthetic images"
    page = exclusion_page(source / "selected.png")
    dialogs, views = [], []
    def capture(dialog, name, width=760, height=430):
        for theme in ("light", "dark"):
            apply_theme(app, theme)
            views.append(visual.capture(app, dialog, f"history_source_{name}_{theme}", width, height))
    try:
        for scenario in ("txt_held", "metadata_held", "paired_partial"):
            dialog = SourceCorrectionResultDialog(source_outcome(source, scenario), page)
            dialogs.append(dialog); capture(dialog, scenario); dialog.close()
        QVBoxLayout(page).addStretch(1)
        exclusion_interruption(page, source / "selected.png")
        footer = window_status_footer(page)
        assert "Nothing was overwritten" not in footer.details.toPlainText()
        assert "this exact image's saved history" in footer.details.toPlainText()
        app.processEvents()
        footer.details_button.setChecked(True)
        capture(page, "exclusion_interrupted", 920, 270)
        page.hide()
        settings = AppSettings(external_write_backup_mode="off")
        protection = SourceCorrectionProtectionDialog(
            ExternalWritePolicy.from_settings(settings), settings.library_registry(), page)
        dialogs.append(protection); capture(protection, "protection_off", 760, 430); protection.close()
        preview = SourceCorrectionPlanDialog(source_plan(source), page)
        dialogs.append(preview); capture(preview, "native_plan_off", 880, 720); preview.close()
    finally:
        for dialog in dialogs:dialog.close()
        page.close(); app.processEvents()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status":report["status"], "views":len(views)}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":raise SystemExit(main())
