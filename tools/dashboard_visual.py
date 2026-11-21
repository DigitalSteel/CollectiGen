"""Isolated synthetic Dashboard layout evidence; no live profile or runtime checks."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    from tools.test_evidence import claim_output_directory,build_test_evidence
    output=claim_output_directory(args.output)
    os.environ.update(
        QT_QPA_PLATFORM="offscreen",TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output/"profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output/"cache"),
    )
    import qt_visual_test as visual
    visual.OUTPUT=output
    from PySide6.QtGui import QFont,QFontDatabase
    from PySide6.QtWidgets import QApplication,QScrollArea
    from core import IdentityCleanupNotice,ProjectionUpdateNotice,LibraryProfileRegistry
    from core.swarm_runtime import SwarmSnapshot
    from qt_app.library_profile_dialog import LibraryScopeDialog
    from qt_app.pages import DashboardPage
    from qt_app.components import PageHeader
    from qt_app.theme import APP_STYLESHEET,apply_theme
    from version import VERSION

    app=QApplication.instance() or QApplication([])
    app.setStyle("Fusion"); app.setStyleSheet(APP_STYLESHEET)
    for name in ("segoeui.ttf","segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+name)<0:
            raise RuntimeError("Segoe UI is required for supported captures")
    app.setFont(QFont("Segoe UI",10))
    page=DashboardPage(); page.show(); views=[]
    scroll=page.findChild(QScrollArea)

    def capture(name,*,bottom=False):
        page.resize(1680,900); visual.settle(app)
        scroll.verticalScrollBar().setValue(
            scroll.verticalScrollBar().maximum() if bottom else 0,
        )
        visual.settle(app)
        view=visual.capture(app,page,name,1680,900)
        if scroll.horizontalScrollBar().maximum():
            view["issues"].append("Dashboard requires horizontal scrolling at 1080p content width")
        views.append(view)

    for theme in ("light","dark"):
        apply_theme(app,theme)
        page.set_setup_attention(())
        page.set_downstream_notice(IdentityCleanupNotice())
        page.set_vocabulary_notice(0); page.clear_overview()
        page.set_library_status("none","No current or saved image-library view")
        page.set_recommendation("Choose included libraries, or start at the stage you need.","Choose Libraries…",True)
        page.set_swarm_status(SwarmSnapshot("not_configured","Not configured","No SwarmUI connection has been enrolled.",False))
        capture("dashboard_empty_"+theme)
        first_library=LibraryScopeDialog(LibraryProfileRegistry(()))
        first_library.show(); visual.settle(app)
        views.append(visual.capture(app,first_library,"first_library_choice_"+theme,680,240))
        first_library.close()
        page.set_setup_attention(("Incoming Images: Ingest cannot load incoming images.","Recycle Bin: recycle actions are unavailable."))
        page.set_downstream_notice(
            IdentityCleanupNotice(active=True,cached_possible_count=4,recovery_available=True),
            ProjectionUpdateNotice(active=True,affected_tag_ids=("synthetic",),cached_affected_image_count=12,captions_pending=True),
        )
        page.set_vocabulary_notice(18)
        page.set_library_status("partial","Saved library view available • current checks paused")
        page.set_recommendation("Completed image records were kept. Resume the remaining included-library checks.","Resume Library Checks",True)
        capture("dashboard_attention_"+theme)
        page.set_setup_attention(())
        page.set_downstream_notice(IdentityCleanupNotice())
        capture("dashboard_tag_names_only_"+theme)
        page.set_vocabulary_notice(0)
        page.set_downstream_notice(IdentityCleanupNotice(recovery_available=True))
        capture("dashboard_tag_recovery_only_"+theme)
        page.set_downstream_notice(IdentityCleanupNotice())
        page.set_library_status("current","Current included-library view")
        page.set_recommendation("7 unreviewed suggestions remain. Several may belong to one image.","Review Suggestions",True)
        page.set_overview(images="120 total",captions="84 images\n70% have caption files",records="105 images\n88% have saved data",tags="30 understood\n90 learned definitions")
        page.set_swarm_status(SwarmSnapshot(
            "ready","Ready","SwarmUI is enrolled for local generation through CollectiGen.",True,
            runtime_version="synthetic-v1",last_health_check="2026-09-17T10:00:00Z",
            control_plane_online=True,work_status_known=True,
        ))
        capture("dashboard_ready_"+theme)
        help_dialog=page.findChild(PageHeader).show_help()
        views.append(visual.capture(app,help_dialog,"dashboard_help_"+theme,980,720))
        help_dialog.close()
    page.set_swarm_status(SwarmSnapshot(
        "busy","Busy","SwarmUI reported active work at the last connection check.",True,
        active_jobs=2,last_health_check="2026-09-17T10:00:00Z",work_status_known=True,
        resource_summary="RAM 12.0/32.0 GiB used; GPU VRAM 6.0/16.0 GiB used.",
        resource_checked_at="2026-09-17T10:00:00Z",
    ))
    page.swarm_details_button.setChecked(True)
    capture("dashboard_busy_details_dark")
    page.set_swarm_status(SwarmSnapshot("offline","Offline","The saved connection could not reach the local service. Review Setup before retrying.",True))
    capture("dashboard_offline_dark")
    page.close(); app.processEvents()
    report=dict(build_test_evidence(ROOT,VERSION,Path(__file__)),views=views,
                status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":report["status"],"views":len(views),
        "issues":{view["name"]:view["issues"] for view in views if view["issues"]}}))
    return 0 if report["status"]=="passed" else 1


if __name__=="__main__":
    raise SystemExit(main())
