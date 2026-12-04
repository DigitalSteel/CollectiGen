"""Synthetic, isolated layout evidence for the shared gallery filter panel."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools import command_bar_visual as gate
from PySide6.QtGui import QColor, QPixmap
from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
from core.resolution_policy import ResolutionState
from tools.test_evidence import build_test_evidence, claim_output_directory, evidence_identity
from version import VERSION


def main():
    visual=gate.visual
    output=visual.OUTPUT
    claim_output_directory(output)
    visual.assert_test_paths_isolated()
    report={"scope":"gallery_filters","synthetic_fixture":True,"privacy_safe":True,
            "started_at":datetime.now(timezone.utc).isoformat(),"screens":[],
            **build_test_evidence(ROOT,VERSION,Path(__file__))}
    app=gate._configure_application(report)
    window=visual.TagManagerWindow()
    visual._ACTIVE_VISUAL_WINDOW=window
    visual.apply_theme(app,"dark",False)
    window.resize(1920,1040); window.show()
    paths=[]
    for index,color in enumerate(("#205072","#386641","#6d597a")):
        path=output/f"sample-{index}.png"
        pixmap=QPixmap(360,240); pixmap.fill(QColor(color))
        assert pixmap.save(str(path),"PNG")
        paths.append(path)
    try:
        for index,name in ((1,"ingest"),(2,"dataset")):
            gate._navigate(app,window,index)
            page=window.stack.currentWidget()
            if index==1:
                page.images=paths
                page._state_cache={p:(None,("reviewed" if n==2 else "incomplete","green","Synthetic fixture","Synthetic fixture"),("",""),stage)
                                   for n,(p,stage) in enumerate(zip(paths,("unprepared","partial","complete")))}
            else:
                profile=LibraryProfile.create("Synthetic filter library",output,LibraryRole.NETWORK_SHARED)
                registry=LibraryProfileRegistry((profile,))
                window.settings.set_library_registry(registry,active_library_id=profile.stable_id)
                window.state.dataset.configure(registry,preferred_library_id=profile.stable_id)
                manager=window.state.dataset.manager(profile.stable_id)
                manager.root=output; manager.images=list(paths)
                window.state.dataset.set_library_availability(profile.stable_id,"current")
                page.set_dataset(window.state.dataset)
            page.resolution_filter.records={p:SimpleNamespace(state=ResolutionState.BELOW_PREFERRED) for p in paths}
            page.resolution_filter._refresh_combo()
            for stage_index in range(3):
                page.stage_tabs.setCurrentIndex(stage_index)
                page.search.setText("sample")
                page.resolution_filter.combo.setCurrentIndex(page.resolution_filter.combo.findData(ResolutionState.BELOW_PREFERRED.value))
                if index==2:
                    visual.set_dataset_layout_scope(page,paths)
                else:
                    page._filter_search_timer.stop()
                page.render_page()
                for group in (("Home","Resolution") if stage_index==2 else ("Home",)):
                    gate._select_group(app,window.command_bar,group)
                    report["screens"].append(visual.capture(app,window,f"1080p_{name}_{stage_index}_{group.lower()}",1920,1040))
                assert page.resolution_filter.combo.isVisible()
                assert page.filter_panel._chips["Resolution"].isVisible()
            page.clear_filters()
            if index==2:
                visual.set_dataset_layout_scope(page,paths); page.render_page()
            report["screens"].append(visual.capture(app,window,f"1080p_{name}_cleared",1920,1040))
            report["screens"].append(visual.capture(app,window,f"1024p_{name}_cleared",1024,768))
        ending=build_test_evidence(ROOT,VERSION,Path(__file__))
        assert evidence_identity(report)==evidence_identity(ending),"Source changed during capture"
        report["issue_count"]=sum(len(s["issues"]) for s in report["screens"])
        report["status"]="passed" if report["issue_count"]==0 else "failed"
    finally:
        visual.drain_visual_background_work(app)
        window.close(); visual.settle(app,40)
        visual.assert_test_paths_isolated()
        (output/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(f"{report['status']}: {len(report['screens'])} captures; {report['issue_count']} issues; {output}")
    return int(report["status"]!="passed")


if __name__=="__main__":
    raise SystemExit(main())
