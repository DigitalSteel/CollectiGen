"""Synthetic 1080p review of saved training recommendation restoration."""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    from tools.test_evidence import build_test_evidence,claim_output_directory
    output=claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen",TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output/"profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output/"cache"))
    import qt_visual_test as visual
    visual.OUTPUT=output
    from PySide6.QtGui import QFont,QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core.training_configuration import recommended_training_configuration
    from core.training_presets import preview_training_preset
    from qt_app.training_candidate_plan_dialog import (
        TrainingConfigurationDialog,TrainingRecommendationRestoreDialog,TrainingPresetPreviewDialog,
    )
    from qt_app.theme import APP_STYLESHEET,apply_theme
    from version import VERSION
    app=QApplication([])
    for font in ("segoeui.ttf","segoeuib.ttf"):
        QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+font)
    app.setStyle("Fusion"); app.setStyleSheet(APP_STYLESHEET)
    app.setFont(QFont("Segoe UI",10))
    baseline=recommended_training_configuration(target_model_family="SDXL",
        target_model_version="1.0",base_model_id="sha256:"+"a"*64,
        included_count=120,goal_kind="character")
    edited=replace(baseline,repeats=3,epochs=20,batch_size=2,learning_rate=0.0002,
        output_name="synthetic-character",seed=4_294_967_295,
        override_reason="Compare longer exposure on the same reviewed collection.")
    restored=edited.restore_saved_recommendation()
    profile=SimpleNamespace(target_model_family="SDXL",target_model_version="1.0")
    views=[]
    def capture(dialog,name,width=800,height=760):
        try:
            dialog.show()
            views.append(visual.capture(app,dialog,name,width,height))
        finally:
            dialog.close()
    def settings(configuration):
        return TrainingConfigurationDialog(SimpleNamespace(configuration=configuration,
            profile=profile,permission_ready=True,
            goal=SimpleNamespace(kind="character"),
            candidates=tuple(SimpleNamespace(decision="include",role="training") for _ in range(120))
                       +(SimpleNamespace(decision="include",role="holdout"),)))
    for theme in ("dark","light"):
        apply_theme(app,theme)
        capture(settings(baseline),f"handoff_saved_{theme}")
        capture(settings(edited),f"handoff_edited_{theme}")
        capture(TrainingRecommendationRestoreDialog(edited,restored),f"handoff_restore_preview_{theme}",900,600)
        dialog=settings(restored); dialog.tabs.setCurrentIndex(1)
        capture(dialog,f"handoff_restored_advanced_{theme}")
        capture(settings(replace(baseline,recommendations=())),f"handoff_snapshot_unavailable_{theme}")
        exact=replace(edited,learning_rate=0.000000001)
        dialog=settings(exact); dialog.tabs.setCurrentIndex(1)
        capture(dialog,f"handoff_exact_saved_value_{theme}")
        anima=replace(baseline,target_model_family="Anima",target_model_version="Base-v1.0",
            target_resolution=1024,batch_size=4,override_reason="Retained external training setup.")
        preview=preview_training_preset(anima,preset_id="native_default",training_image_count=120,goal_kind="character")
        capture(TrainingPresetPreviewDialog(preview),f"anima_native_preset_{theme}",960,660)
        lower=preview_training_preset(preview.configuration,preset_id="lower_memory",training_image_count=120)
        capture(TrainingPresetPreviewDialog(lower),f"anima_lower_memory_{theme}",960,660)
        dialog=settings(edited); dialog.tabs.setCurrentWidget(dialog.workload_text)
        capture(dialog,f"training_workload_{theme}",860,800)
    report=dict(build_test_evidence(ROOT,VERSION,Path(__file__)),
        scope="training-saved-recommendation",views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(dict(status=report["status"],views=len(views),
        issues={v["name"]:v["issues"] for v in views if v["issues"]})))
    return 0 if report["status"]=="passed" else 1


if __name__=="__main__":
    raise SystemExit(main())
