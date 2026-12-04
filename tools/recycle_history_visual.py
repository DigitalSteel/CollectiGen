"""Synthetic native Recycle recovery through the owning page and shared History UI."""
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
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output/"profile"),TAG_MANAGER_UI_TEST_CACHE_DIR=str(output/"cache"))
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont,QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core.background_jobs import BackgroundJobManager
    from qt_app.recycle_bin_dialog import RecycleBinDialog
    from qt_app.theme import APP_STYLESHEET,apply_theme
    from tools.history_domains_visual import organization_fixture
    from version import VERSION
    import qt_visual_test as visual
    visual.OUTPUT=output
    app=QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    for name in ("segoeui.ttf","segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+name)<0:
            raise RuntimeError("Segoe UI unavailable")
    app.setFont(QFont("Segoe UI",10));app.setStyleSheet(APP_STYLESHEET)
    jobs=BackgroundJobManager();owners=[];views=[]
    def settle(window):
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            app.processEvents()
            if getattr(window,"_task",None) is None:
                app.processEvents();return
            time.sleep(.005)
        raise RuntimeError("Synthetic Recycle history job did not settle")
    def capture(window,name,size=(1540,930)):
        window.show();settle(window)
        views.append(visual.capture(app,window,name,*size))
    def compare(window,*,reload=False):
        panel=window.active_panel
        if reload:
            panel.reload_button.click();settle(window)
        assert not panel._selected
        assert panel.tree.topLevelItemCount()==1,panel.status.text()
        panel.tree.topLevelItem(0).setCheckState(0,Qt.Checked)
        panel.compare_button.click();settle(window)
        return panel
    def apply(window,panel):
        assert panel._comparison.ready,panel.detail.toPlainText()
        if panel._comparison.needs_confirmation:panel.confirm.setChecked(True)
        panel.apply_button.click();settle(window)
        assert "complete: 1" in panel.status.text(),panel.status.text()
    try:
        for theme in ("dark","light"):
            apply_theme(app,theme)
            _,service=organization_fixture(output/("native-"+theme))
            original=Path(service.settings.ingest_directory)/"Coastal watercolor study.png"
            # Different original and proposed locations make route consequences visible.
            moved=service.moves.move(original,original.parent/"Reviewed originals")
            image=next(Path(member["to"]) for member in moved.files if Path(member["from"])==original)
            record=service.apply_recycle(service.preview_recycle(image),boundary_confirmed=True)
            state=SimpleNamespace(settings=service.settings,recycle=service,jobs=jobs,
                begin_long_operation=lambda *a,**k:(True,""),finish_long_operation=lambda *a:None,
                update_long_operation=lambda *a:None,request_long_operation_cancel=lambda *a:None)
            owner=RecycleBinDialog(state);owners.append(owner)
            owner.focus_record_ids((record.id,))
            capture(owner,"recycle_native_entry_"+theme,(1180,760))
            assert not owner.records.selectionModel().selectedRows()
            owner.records.selectRow(0);owner.route_selected_ingest();settle(owner)
            window=owner._history_dialogs[0]
            capture(window,"recycle_native_exact_scope_"+theme)
            panel=compare(window)
            capture(window,"recycle_native_route_comparison_"+theme)
            apply(window,panel)
            capture(window,"recycle_native_route_result_"+theme)
            panel=compare(window,reload=True)
            capture(window,"recycle_native_return_comparison_"+theme)
            apply(window,panel)
            capture(window,"recycle_native_return_result_"+theme)
            panel=compare(window,reload=True)
            capture(window,"recycle_native_placement_comparison_"+theme)
            # Exact compared state is invalidated by a synthetic foreign occupant.
            original.write_bytes(b"Unrelated synthetic occupant")
            panel.compare_button.click();settle(window)
            assert panel._comparison is not None and not panel._comparison.ready
            assert not panel.apply_button.isEnabled()
            capture(window,"recycle_native_collision_held_"+theme)
            window.reject();owner.hide()
    finally:
        for owner in owners:
            owner.reject();settle(owner)
        jobs.shutdown();app.processEvents()
    report=dict(build_test_evidence(ROOT,VERSION,Path(__file__)),views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":report["status"],"views":len(views),
        "issues":{row["name"]:row["issues"] for row in views if row["issues"]}}))
    return 0 if report["status"]=="passed" else 1


if __name__=="__main__":raise SystemExit(main())
