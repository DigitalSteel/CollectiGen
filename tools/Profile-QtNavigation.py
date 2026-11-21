from __future__ import annotations

import argparse
import gc
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.test_evidence import (  # noqa: E402
    build_test_evidence,
    claim_output_directory,
    evidence_identity,
)
from version import VERSION  # noqa: E402


REPORT_SCHEMA_VERSION = 2


def _emit_phase_progress(phase: str, current: int, total: int, *, stream=None) -> None:
    """Print privacy-safe, bounded profiler progress without changing its report."""

    print(
        f"Qt navigation profile: {phase} ({current} of {total})",
        file=sys.stdout if stream is None else stream,
        flush=True,
    )


def _phase_progress(phases, emit=_emit_phase_progress):
    """Return an ordered phase callback with a fixed, honest count."""

    phase_names = tuple(phases)
    current = 0

    def advance(phase: str) -> None:
        nonlocal current
        if current >= len(phase_names) or phase != phase_names[current]:
            raise ValueError(f"Unexpected navigation profiler phase: {phase}")
        current += 1
        emit(phase, current, len(phase_names))

    return advance


def _parse_args(arguments=None):
    parser = argparse.ArgumentParser(
        description=(
            "Profile privacy-safe cold and warm Qt page/tab navigation with "
            "synthetic dataset cardinalities."
        ),
    )
    parser.add_argument("--images", type=int, nargs="+", default=(10_000, 20_000))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--isolated-child", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(arguments)
    if any(value < 0 for value in args.images):
        parser.error("--images values must be non-negative")
    args.images = tuple(dict.fromkeys(args.images))
    args.output = (
        (ROOT / args.output).resolve()
        if not args.output.is_absolute()
        else args.output.resolve()
    )
    return args


def _run_isolated_scales(args) -> int:
    """Profile independent app launches and aggregate their bound evidence."""

    output=claim_output_directory(args.output)
    evidence=build_test_evidence(ROOT,VERSION,Path(__file__))
    report_path=output/"qt_navigation_profile.json"
    report_path.write_text(json.dumps({
        "schema_version":REPORT_SCHEMA_VERSION,
        "status":"running",
        "scales":list(args.images),
        "evidence":evidence,
    },indent=2)+"\n",encoding="utf-8")
    child_reports=[]; child_errors=[]
    total_scales = len(args.images)
    _emit_phase_progress("preparing isolated synthetic scales", 0, total_scales)
    for scale_index, image_count in enumerate(args.images, start=1):
        _emit_phase_progress("profiling isolated synthetic scale", scale_index, total_scales)
        child_output=output/f"scale-{image_count}"
        completed=subprocess.run(
            (
                sys.executable,str(Path(__file__).resolve()),
                "--images",str(image_count),
                "--output",str(child_output),
                "--isolated-child",
            ),
            # Keep each child's bounded phase updates visible during long runs.
            cwd=ROOT,stderr=subprocess.PIPE,text=True,check=False,
        )
        child_report_path=child_output/"qt_navigation_profile.json"
        if child_report_path.exists():
            child_reports.append(json.loads(
                child_report_path.read_text(encoding="utf-8")
            ))
        if completed.returncode:
            child_errors.append({
                "scale_images":image_count,
                "return_code":completed.returncode,
                "stderr":completed.stderr[-2000:],
            })
    check_names=tuple(child_reports[0].get("checks",{})) if child_reports else ()
    checks={
        name:len(child_reports)==len(args.images) and all(
            bool(report.get("checks",{}).get(name)) for report in child_reports
        )
        for name in check_names
    }
    summaries=[report.get("summary",{}) for report in child_reports]
    result={
        "schema_version":REPORT_SCHEMA_VERSION,
        "status":(
            "passed"
            if len(child_reports)==len(args.images)
            and not child_errors
            and bool(checks)
            and all(checks.values())
            else "failed"
        ),
        "scales":list(args.images),
        "summary":{
            "maximum_warm_duration_ms":max(
                (item.get("maximum_warm_duration_ms",0) for item in summaries),
                default=0,
            ),
            "maximum_cold_transition_ms":max(
                (item.get("maximum_cold_transition_ms",0) for item in summaries),
                default=0,
            ),
            "maximum_cold_event_loop_gap_ms":max(
                (item.get("maximum_cold_event_loop_gap_ms",0) for item in summaries),
                default=0,
            ),
        },
        "checks":checks,
        "uncaught_exception_types":[
            value for report in child_reports
            for value in report.get("uncaught_exception_types",())
        ],
        "measurements":[
            value for report in child_reports
            for value in report.get("measurements",())
        ],
        "scheduler_measurements":[
            value for report in child_reports
            for value in report.get("scheduler_measurements",())
        ],
        "harness_cleanup":[
            value for report in child_reports
            for value in report.get("harness_cleanup",())
        ],
        "isolated_scale_reports":[
            str((output/f"scale-{value}"/"qt_navigation_profile.json").relative_to(output))
            for value in args.images
        ],
        "child_errors":child_errors,
        "evidence":evidence,
    }
    if evidence_identity(build_test_evidence(ROOT,VERSION,Path(__file__)))!=evidence_identity(evidence):
        raise RuntimeError("Relevant application or profiler sources changed during navigation profiling.")
    _emit_phase_progress("aggregating isolated scale reports", total_scales, total_scales)
    report_path.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(f"Qt navigation profile: {report_path}")
    print(json.dumps({
        "status":result["status"],
        "summary":result["summary"],
        "checks":checks,
    },indent=2))
    return 0 if result["status"]=="passed" else 1


def _active_work_owners(window) -> list[str]:
    owners = set(getattr(window, "_long_operation_events", {}))
    for job in window.state.jobs.active():
        owners.add(
            "tag_encyclopedia_preparation"
            if job.name=="Preparing Tag Encyclopedia"
            else "review_center_preparation"
            if job.name=="Preparing Review Center"
            else "automation_conflict_projection"
            if job.name=="Loading diagnostic conflict rules"
            else str(job.resource)
        )
    return sorted(owners)


def _wait_for(predicate,event_loop_type,timer_type,*,timeout_seconds: float) -> None:
    if predicate():
        return
    loop=event_loop_type()
    timed_out={"value":False}
    poll=timer_type(); poll.setInterval(25)
    poll.timeout.connect(lambda:loop.quit() if predicate() else None)
    timeout=timer_type(); timeout.setSingleShot(True)
    def stop_for_timeout():
        timed_out["value"]=True; loop.quit()
    timeout.timeout.connect(stop_for_timeout)
    poll.start(); timeout.start(round(max(0.1,float(timeout_seconds))*1000))
    loop.exec(); poll.stop(); timeout.stop()
    if timed_out["value"] and not predicate():
        raise TimeoutError("The synthetic navigation transition did not finish in time.")


def main(arguments=None):
    args = _parse_args(arguments)
    if len(args.images)>1 and not args.isolated_child:
        return _run_isolated_scales(args)
    output = claim_output_directory(args.output)
    original_excepthook = sys.excepthook
    try:
        return _profile_navigation(args, output)
    except BaseException as error:
        # The output belongs to this invocation. Preserve its provenance and
        # any partial evidence, but never leave a Python failure marked running.
        report_path = output / "qt_navigation_profile.json"
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            report = {"schema_version": REPORT_SCHEMA_VERSION}
        report.update(status="failed", error_type=type(error).__name__)
        try:
            report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        except OSError:
            # Retain the original exception even if its receipt cannot be saved.
            pass
        raise
    finally:
        sys.excepthook = original_excepthook


def _capture_uncaught(types, original_hook):
    def capture(exception_type, exception, traceback):
        types.append(exception_type.__name__)
        original_hook(exception_type, exception, traceback)
    return capture


def _profile_navigation(args, output):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ["TAG_MANAGER_UI_TEST"] = "1"
    os.environ["TAG_MANAGER_PROFILE_NAVIGATION"] = "1"
    os.environ["TAG_MANAGER_UI_TEST_USER_DATA_DIR"] = str(output / "test_user")
    os.environ["TAG_MANAGER_UI_TEST_CACHE_DIR"] = str(output / "test_cache")

    # Qt and application imports must follow the isolated UI-test environment.
    from PySide6.QtCore import QEventLoop, QThreadPool, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QTabWidget

    from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
    from qt_app import TagManagerWindow

    evidence = build_test_evidence(ROOT, VERSION, Path(__file__))
    report_path = output / "qt_navigation_profile.json"
    report_path.write_text(
        json.dumps(
            {
                "schema_version": REPORT_SCHEMA_VERSION,
                "status": "running",
                "evidence": evidence,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    app = QApplication.instance() or QApplication([])
    measurements = []
    scheduler_measurements=[]
    harness_cleanup=[]
    uncaught_exception_types=[]
    original_excepthook=sys.excepthook
    sys.excepthook=_capture_uncaught(uncaught_exception_types,original_excepthook)

    for image_count in args.images:
        advance_phase = _phase_progress((
            "creating synthetic navigation session",
            "measuring cold top-level navigation",
            "measuring warm navigation under contention",
            "measuring representative tab navigation",
            "cleaning up synthetic navigation session",
        ))
        advance_phase("creating synthetic navigation session")
        user_root = output / f"synthetic-{image_count}"
        user_root.mkdir()
        started = time.perf_counter()
        window = TagManagerWindow(genuinely_new_profile=False)
        startup_ms = (time.perf_counter() - started) * 1000
        window.show()
        app.processEvents()

        profile = LibraryProfile.create(
            "Synthetic performance library",
            user_root,
            LibraryRole.LOCAL_ONLY,
            stable_id=f"navigation-scale-{image_count}",
        )
        registry = LibraryProfileRegistry((profile,))
        window.settings.set_library_registry(
            registry,
            active_library_id=profile.stable_id,
        )
        window.state.dataset.configure(
            registry,
            preferred_library_id=profile.stable_id,
        )
        manager = window.state.dataset.manager(profile.stable_id)
        manager.root = user_root
        manager.images = [user_root / f"image-{index:05d}.png" for index in range(image_count)]
        window.state.dataset.set_library_availability(profile.stable_id, "current")

        heartbeat = {
            "last":time.perf_counter(),"largest":0.0,"work_snapshot":[],
        }

        def heartbeat_tick():
            now = time.perf_counter()
            gap=now-heartbeat["last"]
            if gap>heartbeat["largest"]:
                heartbeat["largest"]=gap
                heartbeat["work_snapshot"]=[
                    {
                        "name":job.name,
                        "current":job.current,
                        "total":job.total,
                        "message":job.message,
                    }
                    for job in window.state.jobs.active()
                ]
            heartbeat["last"] = now

        timer = QTimer(window)
        timer.setInterval(10)
        timer.timeout.connect(heartbeat_tick)
        timer.start()
        QTest.qWait(25)

        def measure(*, role, cold, phase, action):
            heartbeat["last"] = time.perf_counter()
            heartbeat["largest"] = 0.0
            heartbeat["work_snapshot"] = []
            owners_before = _active_work_owners(window)
            began = time.perf_counter()
            action()
            app.processEvents()
            elapsed = (time.perf_counter() - began) * 1000
            QTest.qWait(12)
            measurements.append(
                {
                    "scale_images": image_count,
                    "role": role,
                    "cold": bool(cold),
                    "callback_phase": phase,
                    "duration_ms": round(elapsed, 3),
                    "event_loop_gap_ms": round(heartbeat["largest"] * 1000, 3),
                    "largest_gap_work_snapshot":list(heartbeat["work_snapshot"]),
                    "active_work_owners_before": owners_before,
                    "active_work_owners_after": _active_work_owners(window),
                }
            )

        measurements.append(
            {
                "scale_images": image_count,
                "role": "Dashboard",
                "cold": True,
                "callback_phase": "window_and_dashboard_construction",
                "duration_ms": round(startup_ms, 3),
                "event_loop_gap_ms": None,
                "active_work_owners_before": [],
                "active_work_owners_after": _active_work_owners(window),
            }
        )

        attributes = {
            1: "ingest_page",
            2: "dataset_page",
            3: "review_page",
            4: "knowledge_page",
            5: "automation_page",
            6: "setup_page",
        }
        advance_phase("measuring cold top-level navigation")
        for index, attribute in attributes.items():
            measure(
                role=window.PAGE_NAMES[index],
                cold=not hasattr(window, attribute),
                phase="top_level_transition",
                action=lambda index=index: window.navigation.setCurrentRow(index),
            )
            if index==2 and not hasattr(window,"dataset_page"):
                measure(
                    role="Dataset",
                    cold=True,
                    phase="background_preparation_and_ui_completion",
                    action=lambda: _wait_for(
                        lambda: hasattr(window,"dataset_page"),QEventLoop,QTimer,
                        timeout_seconds=60,
                    ),
                )
            if index==5 and window.automation_page._conflict_projection is None:
                measure(
                    role="Rules & Automation",
                    cold=True,
                    phase="background_preparation_and_ui_completion",
                    action=lambda: _wait_for(
                        lambda: window.automation_page._conflict_projection is not None,
                        QEventLoop,QTimer,timeout_seconds=60,
                    ),
                )
            if index==4 and not hasattr(window,"knowledge_page"):
                measure(
                    role="Tag Encyclopedia",
                    cold=True,
                    phase="background_preparation_and_ui_completion",
                    action=lambda: _wait_for(
                        lambda: hasattr(window,"knowledge_page"),QEventLoop,QTimer,
                        timeout_seconds=60,
                    ),
                )
            if index==3 and not hasattr(window,"review_page"):
                measure(
                    role="Review Center",
                    cold=True,
                    phase="background_preparation_and_ui_completion",
                    action=lambda: _wait_for(
                        lambda: hasattr(window,"review_page"),QEventLoop,QTimer,
                        timeout_seconds=60,
                    ),
                )

        contention_release=threading.Event()
        def synthetic_contention(job):
            while job.checkpoint() and not contention_release.is_set():
                sum(value*value for value in range(2_000))
                time.sleep(0.001)
        contention_job=window.state.jobs.submit(
            "Synthetic background contention",synthetic_contention,
            resource="cpu",key=f"perf01:contention:{image_count}",priority=-10,
        )
        _wait_for(
            lambda:contention_job.state=="running",QEventLoop,QTimer,
            timeout_seconds=2,
        )
        scheduler_before_warm=window.state.jobs.scheduler_snapshot()

        advance_phase("measuring warm navigation under contention")
        measure(
            role="Dashboard",
            cold=False,
            phase="foreground_navigation_under_background_work",
            action=lambda: window.navigation.setCurrentRow(0),
        )
        for index in attributes:
            measure(
                role=window.PAGE_NAMES[index],
                cold=False,
                phase="foreground_navigation_under_background_work",
                action=lambda index=index: window.navigation.setCurrentRow(index),
            )
        scheduler_after_warm=window.state.jobs.scheduler_snapshot()

        # Select one representative, widest tab workspace from each page. Tab
        # labels are static product UI roles; no user content is recorded.
        advance_phase("measuring representative tab navigation")
        for index, attribute in attributes.items():
            page = getattr(window, attribute)
            candidates = [tabs for tabs in page.findChildren(QTabWidget) if tabs.count() > 1]
            if not candidates:
                continue
            tabs = max(candidates, key=lambda value: value.count())
            origin = tabs.currentIndex()
            target = next((value for value in range(tabs.count()) if value != origin), None)
            if target is None:
                continue
            tab_role = f"{window.PAGE_NAMES[index]} / {tabs.tabText(target)}"
            measure(
                role=tab_role,
                cold=True,
                phase="representative_tab_transition",
                action=lambda tabs=tabs, target=target: tabs.setCurrentIndex(target),
            )
            tabs.setCurrentIndex(origin)
            app.processEvents()
            measure(
                role=tab_role,
                cold=False,
                phase="representative_tab_transition",
                action=lambda tabs=tabs, target=target: tabs.setCurrentIndex(target),
            )

        scheduler_measurements.append({
            "scale_images":image_count,
            "before_warm_navigation":scheduler_before_warm,
            "after_warm_navigation":scheduler_after_warm,
            "final":window.state.jobs.scheduler_snapshot(),
            "materialized_dataset_cards":len(
                getattr(getattr(window,"dataset_page",None),"cards",{})
            ),
        })
        cancellation_started=time.perf_counter()
        contention_release.set(); window.state.jobs.cancel(contention_job.id)
        _wait_for(
            lambda:contention_job.state=="cancelled",QEventLoop,QTimer,
            timeout_seconds=2,
        )
        scheduler_measurements[-1]["contention_cancellation_ms"]=round(
            (time.perf_counter()-cancellation_started)*1000,3,
        )

        timer.stop()
        window.close()
        scheduler_measurements[-1]["active_job_names_before_shutdown"]=[
            job.name for job in window.state.jobs.active()
        ]
        shutdown_drained=window.state.jobs.shutdown(wait=True,timeout=10.0)
        scheduler_measurements[-1]["shutdown_drained"]=shutdown_drained
        scheduler_measurements[-1]["active_job_names_after_shutdown"]=[
            job.name for job in window.state.jobs.active()
        ]
        scheduler_measurements[-1]["qt_pool_drained"]=(
            QThreadPool.globalInstance().waitForDone(10_000)
        )
        app.processEvents()
        window.deleteLater()
        QTest.qWait(1)
        app.processEvents()
        # Each cardinality represents an independent application session. Drop
        # closure and widget references before the next one so cyclic cleanup
        # cannot be charged to a later product transition.
        advance_phase("cleaning up synthetic navigation session")
        cleanup_started=time.perf_counter()
        measure=None; candidates=None; tabs=None; page=None; timer=None
        manager=None; registry=None; profile=None; window=None
        collected=gc.collect()
        harness_cleanup.append({
            "scale_images":image_count,
            "collected_objects":collected,
            "duration_ms":round((time.perf_counter()-cleanup_started)*1000,3),
        })

    sys.excepthook=original_excepthook
    warm = [
        item
        for item in measurements
        if not item["cold"] and item["duration_ms"] is not None
    ]
    cold_transitions = [
        item
        for item in measurements
        if item["cold"] and item["callback_phase"] != "window_and_dashboard_construction"
    ]
    ordinary_cold=[
        item for item in cold_transitions
        if item["callback_phase"]!="background_preparation_and_ui_completion"
    ]
    prepared_cold=[
        item for item in cold_transitions
        if item["callback_phase"]=="background_preparation_and_ui_completion"
    ]
    checks = {
        "all_warm_handlers_below_200ms": all(item["duration_ms"] < 200 for item in warm),
        "all_warm_event_loop_gaps_below_250ms": all(
            item["event_loop_gap_ms"] is not None
            and item["event_loop_gap_ms"]<250 for item in warm
        ),
        "all_cold_event_loop_gaps_below_250ms": all(
            item["event_loop_gap_ms"] is not None
            and item["event_loop_gap_ms"]<250
            for item in cold_transitions
        ),
        "ordinary_cold_callbacks_below_1000ms": all(
            item["duration_ms"]<1_000 for item in ordinary_cold
        ),
        "long_cold_work_has_named_owner_and_responsive_shell": all(
            bool(item["active_work_owners_before"])
            and item["event_loop_gap_ms"]<250
            for item in prepared_cold
        ),
        "no_uncaught_python_or_qt_exceptions":not uncaught_exception_types,
        "scheduler_threads_queues_and_history_are_bounded":all(
            item["final"]["maximum_threads"]
            <=sum(item["final"]["limits"].values())
            and item["final"]["maximum_pending"]<=item["final"]["queue_limit"]
            and item["final"]["terminal_history"]<=item["final"]["history_limit"]
            and item["shutdown_drained"]
            and item["qt_pool_drained"]
            for item in scheduler_measurements
        ),
        "warm_top_level_navigation_did_not_resubmit_work":all(
            item["before_warm_navigation"]["requests"]
            ==item["after_warm_navigation"]["requests"]
            for item in scheduler_measurements
        ),
        "dataset_cards_stay_page_bounded":all(
            item["materialized_dataset_cards"]<=50
            for item in scheduler_measurements
        ),
        "background_contention_cancels_below_250ms":all(
            item["contention_cancellation_ms"]<250
            for item in scheduler_measurements
        ),
        "all_top_level_pages_profiled_at_each_scale": all(
            all(
                any(
                    item["scale_images"] == scale and item["role"] == role
                    for item in measurements
                )
                for role in TagManagerWindow.PAGE_NAMES
            )
            for scale in args.images
        ),
        "representative_inner_tabs_profiled": all(
            any(
                item["scale_images"] == scale
                and item["callback_phase"] == "representative_tab_transition"
                for item in measurements
            )
            for scale in args.images
        ),
    }
    result = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "status": "passed" if all(checks.values()) else "failed",
        "scales": list(args.images),
        "summary": {
            "maximum_warm_duration_ms": round(max((item["duration_ms"] for item in warm), default=0), 3),
            "maximum_cold_transition_ms": round(
                max((item["duration_ms"] for item in cold_transitions), default=0), 3
            ),
            "maximum_cold_event_loop_gap_ms": round(
                max((item["event_loop_gap_ms"] for item in cold_transitions), default=0), 3
            ),
        },
        "checks": checks,
        "uncaught_exception_types":uncaught_exception_types,
        "measurements": measurements,
        "scheduler_measurements":scheduler_measurements,
        "harness_cleanup":harness_cleanup,
        "evidence": evidence,
    }
    if evidence_identity(build_test_evidence(ROOT, VERSION, Path(__file__))) != evidence_identity(evidence):
        raise RuntimeError("Relevant application or profiler sources changed during navigation profiling.")
    _emit_phase_progress("writing navigation report", len(args.images), len(args.images))
    report_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Qt navigation profile: {report_path}")
    print(json.dumps({"status": result["status"], "summary": result["summary"], "checks": checks}, indent=2))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
