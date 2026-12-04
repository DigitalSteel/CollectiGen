"""Isolated 1080p Ingest entry and exact saved-preparation history evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    from tools.test_evidence import claim_output_directory,build_test_evidence
    output=claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen",TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output/"profile"),TAG_MANAGER_UI_TEST_CACHE_DIR=str(output/"cache"))
    import qt_visual_test as visual
    from PIL import Image
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QFont,QFontDatabase
    from core.history_configuration import HistoryConfigurationService,stage_binding,source_signature
    from core.history_workflow import configured_capture
    from core.image_record import ImageRecord
    from core.settings import DEFAULT_SETTINGS_PATH
    from qt_app.main_window import TagManagerWindow
    from qt_app.theme import APP_STYLESHEET,apply_theme
    from version import VERSION
    visual.OUTPUT=output
    visual.assert_test_paths_isolated()
    app=QApplication.instance() or QApplication([])
    app.setStyle("Fusion"); app.setStyleSheet(APP_STYLESHEET)
    for name in ("segoeui.ttf","segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+name)<0:raise RuntimeError("Segoe UI unavailable")
    app.setFont(QFont("Segoe UI",10))
    report=dict(build_test_evidence(ROOT,VERSION,Path(__file__)),scope="ingest_history",
        synthetic_fixture=True,privacy_safe=True,views=[])
    owners=(ROOT/"qt_app/ingest_page.py",Path(__file__))
    hashes=lambda:{str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in owners}
    report["owned_source_hashes"]=hashes()
    window=TagManagerWindow()
    dialog=None
    def wait(ready):
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            app.processEvents()
            if ready():return
            time.sleep(.01)
        raise RuntimeError("Synthetic Ingest history did not settle")
    try:
        window.resize(1920,1040); window.show()
        window._ensure_page(1)
        page=window.ingest_page
        source=output/"Synthetic incoming images"; source.mkdir()
        image=source/"Harbor study.png"; Image.new("RGB",(640,420),"#355b76").save(image)
        other=source/"Forest study.png"; Image.new("RGB",(640,420),"#41644c").save(other)
        window.settings.ingest_directory=str(source)
        recycle_root=output/"Synthetic Recycle"; recycle_root.mkdir()
        window.settings.recycle_directory=str(recycle_root)
        window.settings.auto_run_wd_on_managed_images=False
        window.settings.auto_run_joy_on_managed_images=False
        window.settings.save()
        zone=output/"Private history"
        binding=stage_binding(window.settings,{},"ingest",zone,zone/"History",private_local=True)
        window.settings.update_history_storage(binding,expected={},expected_sources=source_signature(window.settings))
        configuration=HistoryConfigurationService(window.settings,settings_path=DEFAULT_SETTINGS_PATH)
        operation=configured_capture(configuration,(image,),operation_kind="Image preparation",reason="Synthetic Description preparation")
        record=ImageRecord(image)
        record.annotation.plain_language=["A harbor under a blue afternoon sky."]
        record.save_sidecar(force=True)
        record.history_context=operation.context_for(image)
        record.annotation.plain_language=["A harbor under a warm evening sky."]
        record.save_sidecar(force=True)
        forest=ImageRecord(other); forest.annotation.plain_language=["A forest in morning light."]
        forest.save_sidecar(force=True)
        page.images=[image,other]; page.selected={other}
        page._loaded_folder=str(source); page.render_page()
        window.navigation.setCurrentRow(1)
        wait(lambda:not page.has_active_background_work() and page._scan_task is None)
        page.stage_tabs.setCurrentIndex(1)
        page._unified_preparation_history_id=operation.operation_id
        page._unified_preparation_paths=[image]
        page.preparation_controls.set_undo_available(True)
        page.selected={other}; page.render_page()
        for theme in ("dark","light"):
            apply_theme(app,theme)
            report["views"].append(visual.capture(app,window,"ingest_history_entry_"+theme,1920,1040))
        page.undo_preparation()
        dialog=page._history_dialogs[-1]
        wait(lambda:dialog._task is None)
        assert dialog.active_panel.browser.operation_target==operation.operation_id
        assert tuple(member.image for member in dialog.active_panel.browser.members)==(image.absolute(),)
        assert page.selected=={other}
        for theme in ("dark","light"):
            apply_theme(app,theme)
            report["views"].append(visual.capture(app,dialog,"ingest_exact_preparation_history_"+theme,1760,960))
        dialog.close(); wait(lambda:dialog._task is None)
        from core.edit_service import MoveHistoryService
        from core.history_moves import HistoryMoveCoordinator
        from core.recycle_bin import RecycleBinService
        from qt_app.ingest_page import _organization_result
        from PySide6.QtCore import Qt
        moves=MoveHistoryService(output/"moves.json",history_coordinator=HistoryMoveCoordinator(configuration))
        window.state.moves=moves
        window.state.recycle=RecycleBinService(window.settings,moves,output/"recycle-records")
        copied=moves.copy(image,source/"Added copies",group_id="synthetic-add-batch")
        page.images=[image,other,Path(copied.files[0]["to"])]; page.selected={other}
        page._remember_organization_result(_organization_result("synthetic-add-batch",(copied,),action="add"))
        page.render_page()
        for theme in ("dark","light"):
            apply_theme(app,theme)
            report["views"].append(visual.capture(app,window,"ingest_add_history_completion_"+theme,1920,1040))
        page.undo_file_move(); dialog=page._history_dialogs[-1]
        wait(lambda:dialog._task is None)
        panel=dialog.active_panel
        panel.tree.topLevelItem(0).setCheckState(0,Qt.Checked)
        app.processEvents(); panel.compare_button.click(); wait(lambda:dialog._task is None)
        for theme in ("dark","light"):
            apply_theme(app,theme)
            report["views"].append(visual.capture(app,dialog,"ingest_add_history_comparison_"+theme,1540,930))
        dialog.reject(); wait(lambda:dialog._task is None); dialog=None
        library=output/"Synthetic Library";library.mkdir()
        window.settings.select_library_root(str(library))
        window.settings.save()
        window.state.dataset.configure(
            window.settings.library_registry(),
            preferred_library_id=window.settings.active_library_id,
            scope_library_ids=window.settings.library_scope_ids,
        )
        window._refresh_library_scope_label()
        moved=moves.move(other,library,group_id="synthetic-library-move")
        destination=Path(moved.files[0]["to"])
        page.images=[path for path in page.images if path!=other]
        page.selected.discard(other)
        page._remember_organization_result(_organization_result("synthetic-library-move",(moved,)))
        page._completed_library_paths=(destination,)
        page._set_move_undo_available()
        page.render_page()
        assert page.view_completed_in_dataset.isVisible()
        for theme in ("dark","light"):
            apply_theme(app,theme)
            report["views"].append(visual.capture(app,window,"ingest_library_move_result_"+theme,1920,1040))
        report["selection_preserved"]=True
        report["owned_source_identity_stable"]=hashes()==report["owned_source_hashes"]
        report["issues"]=[issue for view in report["views"] for issue in view.get("issues",[])]
        report["passed"]=not report["issues"] and report["owned_source_identity_stable"]
        (output/"report.json").write_text(json.dumps(report,indent=2,default=str),encoding="utf-8")
        print(json.dumps({"passed":report["passed"],"views":len(report["views"]),"issues":report["issues"],"report":str(output/"report.json")}))
        return 0 if report["passed"] else 1
    finally:
        if dialog is not None:
            dialog.reject(); wait(lambda:dialog._task is None)
        window.close()
        wait(lambda:not window.isVisible())
        app.processEvents()


if __name__=="__main__":raise SystemExit(main())
