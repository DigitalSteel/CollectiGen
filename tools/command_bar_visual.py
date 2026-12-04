"""Focused synthetic visual gate for the shared command bar and command search."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
RUNNER = Path(__file__).resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Importing the established runner once configures its isolated UI roots before
# any application module is loaded and exposes its capture/layout helpers.
import qt_visual_test as visual
from PySide6.QtGui import QFont, QFontDatabase, QFontMetrics
from PySide6.QtWidgets import QApplication

from qt_app.command_bar import CommandSearchDialog, UiCommand
from tools.test_evidence import (
    build_test_evidence,
    claim_output_directory,
    evidence_identity,
    file_sha256,
)
from version import VERSION


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.casefold()).strip("_")


def _write_report(output: Path, report: dict) -> None:
    (output / "report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8",
    )


def _finalize_inventory(report: dict) -> None:
    actual = [screen["name"] for screen in report["screens"]]
    report["exact_screen_inventory"] = actual
    report["missing_screens"] = sorted(set(report["requested_screens"]) - set(actual))
    report["unexpected_screens"] = sorted(set(actual) - set(report["requested_screens"]))
    report["layout_issues"] = [
        {"screen": screen["name"], "issues": screen["issues"]}
        for screen in report["screens"] if screen["issues"]
    ]
    report["issue_count"] = sum(
        len(item["issues"]) for item in report["layout_issues"]
    )


def _configure_application(report: dict):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(visual.APP_STYLESHEET)
    if os.name == "nt" and app.platformName() == "offscreen":
        font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        font_files = [font_root / name for name in ("segoeui.ttf", "segoeuib.ttf")]
        for font_path in font_files:
            if QFontDatabase.addApplicationFont(str(font_path)) < 0:
                raise RuntimeError(f"Visual font could not be loaded: {font_path.name}")
        app.setFont(QFont("Segoe UI", 10))
        if not QFontMetrics(app.font()).inFontUcs4(ord("A")):
            raise RuntimeError("Visual font cannot render ordinary interface text.")
        report["rendering_font"] = {
            "family": "Segoe UI",
            "point_size": 10,
            "files_sha256": {
                path.name: file_sha256(path) for path in font_files
            },
        }
    return app


def _navigate(app, window, index: int) -> None:
    window.navigation.setCurrentRow(index)
    visual.settle(app, 160)
    window.command_controller.refresh()
    visual.settle(app, 50)
    if window.stack.currentIndex() != index:
        raise RuntimeError(
            f"Workspace navigation did not settle at index {index}: "
            f"current={window.stack.currentIndex()}."
        )


def _groups(bar) -> tuple[str, ...]:
    return tuple(bar.tabs.tabText(index) for index in range(bar.tabs.count()))


def _select_group(app, bar, group: str) -> None:
    index = next(
        (index for index in range(bar.tabs.count()) if bar.tabs.tabText(index) == group),
        -1,
    )
    if index < 0:
        raise RuntimeError(f"Command group disappeared before capture: {group}")
    bar.tabs.setCurrentIndex(index)
    visual.settle(app, 35)
    if bar._group != group:
        raise RuntimeError(f"Command group did not activate: {group}")


def _capture(app, report: dict, window, name: str, width: int, height: int) -> None:
    report["screens"].append(visual.capture(app, window, name, width, height))


def _build_group_plan(app, window, report: dict):
    plan = []
    shared_sources = {}
    for index, workspace in enumerate(window.PAGE_NAMES):
        _navigate(app, window, index)
        groups = _groups(window.command_bar)
        if not groups:
            raise RuntimeError(f"{workspace} has no command groups.")
        report["workspace_groups"][workspace] = list(groups)
        for group in groups:
            if group in {"File", "Help"}:
                shared_sources.setdefault(group, index)
                continue
            plan.append((
                index,
                group,
                f"1080p_command_bar_{_slug(workspace)}_{_slug(group)}_dark",
            ))
    if set(shared_sources) != {"File", "Help"}:
        raise RuntimeError(
            f"Shared File/Help groups are incomplete: {sorted(shared_sources)}"
        )
    plan.extend((
        (shared_sources["File"], "File", "1080p_command_bar_shared_file_dark"),
        (shared_sources["Help"], "Help", "1080p_command_bar_shared_help_dark"),
    ))
    return plan


def _capture_workspace_groups(app, window, report: dict, plan) -> None:
    visual.apply_theme(app, "dark", False)
    for index, group, name in plan:
        _navigate(app, window, index)
        _select_group(app, window.command_bar, group)
        _capture(app, report, window, name, 1920, 1040)


def _capture_dataset_overflow(app, window, report: dict) -> None:
    _navigate(app, window, 2)
    bar = window.command_bar
    candidate = None
    for group in _groups(bar):
        if group in {"File", "Help"}:
            continue
        _select_group(app, bar, group)
        width = sum(button.sizeHint().width() for _command, button in bar._buttons)
        if candidate is None or width > candidate[0]:
            candidate = (width, group)
    if candidate is None:
        raise RuntimeError("Dataset has no workspace-specific command group.")
    _select_group(app, bar, candidate[1])
    _capture(app, report, window, "narrow1024_dataset_command_overflow_dark", 1024, 760)
    active = [command for command in bar._commands if command.group == bar._group]
    visible = [
        command.label for command, button in bar._buttons if button.isVisible()
    ]
    overflow = [action.text() for action in bar.overflow_menu.actions() if not action.isSeparator()]
    if bar.overflow.isVisible() != bool(overflow):
        raise RuntimeError(
            f"Dataset {bar._group} overflow visibility disagrees with its menu: "
            f"visible={bar.overflow.isVisible()}, actions={overflow!r}."
        )
    if Counter(visible + overflow) != Counter(command.label for command in active):
        raise RuntimeError(
            "Dataset narrow command row lost or duplicated commands: "
            f"active={[command.label for command in active]!r}, "
            f"visible={visible!r}, overflow={overflow!r}."
        )
    report["dataset_narrow_inventory"] = {
        "group": bar._group,
        "commands": [command.label for command in active],
        "visible": visible,
        "overflow": overflow,
    }


def _capture_resolution_filters(app, window, report: dict) -> None:
    for index,workspace in ((1,"ingest"),(2,"dataset")):
        _navigate(app,window,index)
        resolution=window.stack.currentWidget().resolution_filter
        resolution.combo.setCurrentIndex(1)
        for group in ("Resolution","Home"):
            _select_group(app,window.command_bar,group)
            _capture(app,report,window,f"1080p_{workspace}_resolution_active_{group.lower()}",1920,1040)
        resolution.combo.setCurrentIndex(0)


def _capture_synthetic_search_states(app, window, report: dict) -> None:
    reason = "Select an image before using this supporting command."
    commands = [
        UiCommand(
            "dataset-review", "Review Settings", "Prepare",
            callback=lambda: None, context="Dataset", enabled=lambda: False,
            reason=reason,
        ),
        UiCommand(
            "setup-review", "Review Settings", "Settings",
            callback=lambda: None, context="Setup", reveal=True,
        ),
    ]
    dialog = CommandSearchDialog(commands, "Dataset", window, query="reveiw")
    dialog.show()
    visual.settle(app, 60)
    if dialog.results.count() != 2:
        raise RuntimeError(
            f"Typo/duplicate search expected two results, got {dialog.results.count()}."
        )
    if reason != dialog.detail.text() or dialog.open_button.isEnabled():
        raise RuntimeError("Disabled duplicate result lost its explanation or refusal.")
    _capture(
        app, report, dialog,
        "command_search_typo_duplicate_disabled_dark", 760, 520,
    )
    dialog.search.setText("no command has these words")
    visual.settle(app, 45)
    if dialog.results.count() or dialog.open_button.isEnabled():
        raise RuntimeError("No-match command search retained an actionable result.")
    _capture(app, report, dialog, "command_search_no_match_dark", 760, 520)
    dialog.reject()
    visual.settle(app, 25)


def _capture_setup_reveal(app, window, report: dict) -> None:
    _navigate(app, window, 6)
    controller = window.command_controller
    controller.open_search(query="Minimum generated tokens")
    visual.settle(app, 80)
    dialog = controller._search_dialog
    if dialog is None or dialog.results.count() != 1:
        count = 0 if dialog is None else dialog.results.count()
        raise RuntimeError(f"Setup advanced search expected one result, got {count}.")
    if "Minimum generated tokens" not in dialog.results.currentItem().text():
        raise RuntimeError("Setup advanced search selected the wrong destination.")
    _capture(
        app, report, dialog,
        "1080p_command_search_setup_advanced_result_dark", 800, 560,
    )
    dialog.activate_current()
    visual.settle(app, 140)
    setup = window.setup_page
    if (
        window.stack.currentIndex() != 6
        or not setup.joy_min_tokens.isVisible()
        or not setup.joy_min_tokens.hasFocus()
    ):
        raise RuntimeError("Setup advanced search did not reveal and focus its editor.")
    _capture(
        app, report, window,
        "1080p_command_search_setup_advanced_revealed_dark", 1920, 1040,
    )


def _capture_theme_representatives(app, window, report: dict) -> None:
    visual.apply_theme(app, "light", False)
    _navigate(app, window, 0)
    group = next(group for group in _groups(window.command_bar) if group not in {"File", "Help"})
    _select_group(app, window.command_bar, group)
    _capture(app, report, window, "1080p_command_bar_light_representative", 1920, 1040)

    visual.apply_theme(app, "dark", True)
    window.command_controller.open_search(query="memory")
    visual.settle(app, 70)
    dialog = window.command_controller._search_dialog
    if dialog is None or not dialog.results.count():
        raise RuntimeError("Color-blind command search did not expose any results.")
    _capture(
        app, report, dialog,
        "1080p_command_search_dark_color_blind", 800, 560,
    )
    dialog.reject()
    visual.settle(app, 25)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Capture the focused CollectiGen command-bar visual gate.",
    )
    parser.add_argument(
        "--output", type=Path, default=visual.OUTPUT,
        help=(
            "Write report and captures to an unused directory. The default is "
            "a unique directory under logs/qt_ui_visuals."
        ),
    )
    options = parser.parse_args()
    output = (
        (ROOT / options.output).resolve()
        if not options.output.is_absolute() else options.output.resolve()
    )
    if output != visual.OUTPUT:
        raise RuntimeError(
            "Output resolution disagreed with the shared visual configuration: "
            f"{output} != {visual.OUTPUT}."
    )
    claim_output_directory(output)
    print(f"Command-bar visual output: {output}", flush=True)
    visual.assert_test_paths_isolated()

    started = time.perf_counter()
    report = {
        "schema_version": 2,
        "status": "running",
        "scope": "command_bar",
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "synthetic_fixture": True,
        "privacy_safe": True,
        "requested_screens": [],
        "exact_screen_inventory": [],
        "workspace_groups": {},
        "screens": [],
        **build_test_evidence(ROOT, VERSION, RUNNER),
    }
    _write_report(output, report)
    app = _configure_application(report)
    window = None
    try:
        window = visual.TagManagerWindow()
        visual.apply_theme(app, "dark", False)
        window.show()
        visual.settle(app, 120)

        group_plan = _build_group_plan(app, window, report)
        report["requested_screens"] = [name for _index, _group, name in group_plan] + [
            "narrow1024_dataset_command_overflow_dark",
            "command_search_typo_duplicate_disabled_dark",
            "command_search_no_match_dark",
            "1080p_command_search_setup_advanced_result_dark",
            "1080p_command_search_setup_advanced_revealed_dark",
            "1080p_command_bar_light_representative",
            "1080p_command_search_dark_color_blind",
            "1080p_ingest_resolution_active_resolution",
            "1080p_ingest_resolution_active_home",
            "1080p_dataset_resolution_active_resolution",
            "1080p_dataset_resolution_active_home",
        ]
        _write_report(output, report)

        _capture_workspace_groups(app, window, report, group_plan)
        _capture_dataset_overflow(app, window, report)
        _capture_resolution_filters(app, window, report)
        _capture_synthetic_search_states(app, window, report)
        _capture_setup_reveal(app, window, report)
        _capture_theme_representatives(app, window, report)

        ending_evidence = build_test_evidence(ROOT, VERSION, RUNNER)
        report["ending_source_fingerprint_sha256"] = ending_evidence[
            "source_fingerprint_sha256"
        ]
        report["ending_runner_sha256"] = ending_evidence["runner_sha256"]
        if evidence_identity(report) != evidence_identity(ending_evidence):
            raise RuntimeError(
                "Visual source, runner, environment, or application version "
                "changed during capture; rerun against stable inputs."
            )

        _finalize_inventory(report)
        actual = report["exact_screen_inventory"]
        report["elapsed_seconds"] = round(time.perf_counter() - started, 3)
        report["status"] = "passed" if (
            not report["issue_count"]
            and not report["missing_screens"]
            and not report["unexpected_screens"]
            and len(actual) == len(set(actual))
        ) else "failed"
        _write_report(output, report)
        (output / "progress.json").write_text(
            json.dumps({
                "status": report["status"],
                "captures": len(actual),
                "issues": report["issue_count"],
                "elapsed_seconds": report["elapsed_seconds"],
            }, indent=2) + "\n",
            encoding="utf-8",
        )
        if report["status"] != "passed":
            raise RuntimeError("Command-bar visual gate reported incomplete or invalid views.")
    except Exception as exc:
        _finalize_inventory(report)
        report["status"] = "failed"
        report["error"] = f"{type(exc).__name__}: {exc}"
        report["elapsed_seconds"] = round(time.perf_counter() - started, 3)
        _write_report(output, report)
        (output / "progress.json").write_text(
            json.dumps({"status": "failed", "error": report["error"]}, indent=2) + "\n",
            encoding="utf-8",
        )
        raise
    finally:
        if window is not None:
            try:
                visual.drain_visual_background_work(app)
                window.close()
                visual.settle(app, 40)
            finally:
                visual.assert_test_paths_isolated()

    print(
        f"Command-bar visual gate: {report['status']}; "
        f"{len(report['screens'])} captures; {report['issue_count']} layout issues; "
        f"{output}",
        flush=True,
    )


if __name__ == "__main__":
    main()
