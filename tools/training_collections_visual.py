"""Focused synthetic collection workflow layouts at the supported 1080p size."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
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
    from PIL import Image
    from core.background_jobs import BackgroundJobManager
    from core.concept_groups import ConceptGroupStore,capture_members
    from core.federated_dataset import LibraryImageIdentity
    from qt_app.concept_group_dialog import ConceptGroupDialog
    from qt_app.theme import APP_STYLESHEET,apply_theme
    from version import VERSION
    app=QApplication([])
    for font in ("segoeui.ttf","segoeuib.ttf"):
        QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+font)
    app.setStyle("Fusion"); app.setStyleSheet(APP_STYLESHEET)
    app.setFont(QFont("Segoe UI",10))
    library=output/"library"; library.mkdir()
    paths=[]
    for index in range(3):
        path=library/f"synthetic-study-{index}.png"
        Image.new("RGB",(64,64),(index*70,30,80)).save(path)
        paths.append(path)
    dataset=SimpleNamespace(scope_library_ids=("synthetic",),
        profile=lambda _:SimpleNamespace(name="Synthetic Library"),
        identity_for_path=lambda path:LibraryImageIdentity("synthetic",Path(path).name),
        path_for_identity=lambda identity:library/identity.relative_path)
    jobs=BackgroundJobManager()
    views=[]
    def idle(dialog):
        deadline=time.monotonic()+10
        while dialog._pending is not None and time.monotonic()<deadline:
            app.processEvents(); time.sleep(.01)
        if dialog._pending is not None:
            raise RuntimeError("Synthetic collection operation did not finish")
        app.processEvents()
    def capture(dialog,name):
        dialog.show(); idle(dialog)
        views.append(visual.capture(app,dialog,name,1040,760))
    try:
        for theme in ("dark","light"):
            apply_theme(app,theme)
            store=ConceptGroupStore(output/f"collections-{theme}.json")
            dialog=ConceptGroupDialog(jobs,store,dataset)
            try:
                capture(dialog,f"collections_empty_{theme}")
                dialog.new_button.click()
                dialog.name.setText("Watercolor study — 青")
                dialog.description.setPlainText("A reusable image collection for one training goal.")
                capture(dialog,f"collections_create_{theme}")
                dialog.save_button.click(); idle(dialog)
                capture(dialog,f"collections_saved_empty_{theme}")
                group=dialog._current_group()
            finally:
                dialog.close()
            store.add_members(group["id"],capture_members(paths,dataset),expected_revision=store.snapshot()[1])
            dialog=ConceptGroupDialog(jobs,store,dataset,selected_paths=paths[:2])
            try:
                idle(dialog)
                dialog.members.selectRow(0)
                capture(dialog,f"collections_selected_{theme}")
                dialog.members_tabs.setCurrentIndex(1)
                capture(dialog,f"collections_rules_{theme}")
                dialog.members_tabs.setCurrentIndex(2)
                capture(dialog,f"collections_ignored_{theme}")
                dialog.new_button.click()
                dialog.name.setText("Another study")
                capture(dialog,f"collections_create_add_{theme}")
                dialog.cancel_details_button.click()
                dialog.members_tabs.setCurrentIndex(0)
                dialog.name.setText("An unsaved name")
                capture(dialog,f"collections_unsaved_{theme}")
            finally:
                dialog.close()
    finally:
        jobs.shutdown()
    report=dict(build_test_evidence(ROOT,VERSION,Path(__file__)),scope="training-collections-layout",
        views=views,status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(dict(status=report["status"],views=len(views),
        issues={view["name"]:view["issues"] for view in views if view["issues"]})))
    return 0 if report["status"]=="passed" else 1


if __name__=="__main__":
    raise SystemExit(main())
