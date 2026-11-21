from __future__ import annotations

import json
import socket
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from core import (
    BackgroundJobManager,
    BugReportAttachment,
    BugReportDraft,
    BugReportError,
    EventBus,
    discover_feedback_reports,
    export_bug_report_zip,
    export_feedback_archive,
    load_bug_report,
    prepare_bug_report,
    runtime_context,
    save_bug_report,
    selected_image_identity,
    update_report_tracking,
)
from core.support_bundle import (
    create_diagnostic_bundle,
    redact_diagnostic_text,
    sanitized_log_excerpt,
    sanitized_settings,
)


def _draft() -> BugReportDraft:
    return BugReportDraft(
        summary="Library refresh stops",
        current_context="The saved library stays available but checking stops.",
        desired_result="The library should finish checking.",
        steps_or_example="Open CollectiGen, then refresh the remembered library.",
        feedback_type="bug",
    )


def _context(*, selected: bool = False) -> dict:
    return runtime_context(
        application_version="1.2.3",
        knowledge_version="2026.01",
        data_schema_version=7,
        page="Dataset",
        recent_events=[
            {"event": "image_selected", "image": r"D:\Private\secret.png"},
            {"event": "long_operation_changed", "owner": "library", "active": True},
        ],
        jobs=[
            {
                "name": "Refresh library",
                "state": "failed",
                "has_error": True,
                "error": r"D:\Private\secret.png could not be read",
            }
        ],
        selected_image_identity=(
            selected_image_identity(r"D:\Private\secret.png") if selected else None
        ),
    )


def test_report_requires_complete_user_authored_fields():
    for field in ("summary", "current_context", "desired_result"):
        values = vars(_draft()).copy()
        values[field] = ""
        with pytest.raises(BugReportError, match="required"):
            prepare_bug_report(BugReportDraft(**values), _context())
    values = vars(_draft()).copy()
    values["steps_or_example"] = ""
    prepared = prepare_bug_report(BugReportDraft(**values), _context())
    assert prepared.report["report"]["steps_or_example"] == ""
    assert "Not provided." in prepared.human_readable()


def test_report_summary_is_bounded_and_used_in_safe_recognizable_names(tmp_path):
    values = vars(_draft()).copy()
    values["summary"] = "A" * 121
    with pytest.raises(BugReportError, match="120 characters or fewer"):
        prepare_bug_report(BugReportDraft(**values), _context())

    values["summary"] = "Storage / setup: refresh after changing locations?"
    prepared = prepare_bug_report(BugReportDraft(**values), _context())
    saved = save_bug_report(prepared, tmp_path)
    assert saved.directory.name == (
        f"{prepared.report_id}_Storage-setup-refresh-after-changing-locations"
    )
    assert len(saved.directory.name.rsplit("_", 1)[1]) <= 48


def test_report_requires_a_supported_feedback_type():
    values = vars(_draft()).copy()
    values["feedback_type"] = "urgent"
    with pytest.raises(BugReportError, match="valid feedback type"):
        prepare_bug_report(BugReportDraft(**values), _context())


def test_runtime_context_is_bounded_and_does_not_copy_paths_or_error_text():
    context = _context()
    serialized = json.dumps(context)
    assert "secret.png" not in serialized
    assert "D:\\\\Private" not in serialized
    assert context["recent_events"] == [
        {"event": "image_selected"},
        {"event": "long_operation_changed", "owner": "library", "active": True},
    ]
    assert context["jobs"] == [
        {"name": "Refresh library", "state": "failed", "has_error": True}
    ]
    assert "selected_image_identity" not in context


def test_runtime_context_compacts_repetitive_progress_events():
    context = runtime_context(
        application_version="1.2.3",
        knowledge_version="test",
        data_schema_version=7,
        page="Setup",
        recent_events=[
            {
                "event": "long_operation_changed",
                "owner": "content_safety",
                "active": True,
                "current": current,
                "total": 100,
                "label": "Checking content ratings",
            }
            for current in (25, 50, 75, 100)
        ]
        + [
            {
                "event": "long_operation_changed",
                "owner": "content_safety",
                "active": False,
                "current": 0,
                "total": 0,
                "label": "Checking content ratings",
            }
        ],
    )
    assert context["recent_events"] == [
        {
            "event": "long_operation_changed",
            "owner": "content_safety",
            "active": True,
            "current": 100,
            "total": 100,
            "label": "Checking content ratings",
            "updates": 4,
        },
        {
            "event": "long_operation_changed",
            "owner": "content_safety",
            "active": False,
            "current": 0,
            "total": 0,
            "label": "Checking content ratings",
        },
    ]


def test_prepare_revalidates_caller_supplied_runtime_context():
    prepared = prepare_bug_report(
        _draft(),
        {
            "application_version": "1.0",
            "knowledge_version": "test",
            "data_schema_version": 7,
            "page": r"D:\Private\secret.png",
            "platform": {"system": "Windows", "node": "private-machine"},
            "recent_events": [{"event": "safe", "path": r"D:\Private\secret.png"}],
            "jobs": [{"name": r"D:\Private\secret.png", "error": "private"}],
            "unknown": r"D:\Private\secret.png",
        },
    )
    serialized = json.dumps(prepared.report["context"])
    assert "secret.png" not in serialized
    assert "private-machine" not in serialized
    assert "unknown" not in prepared.report["context"]


def test_selected_image_identity_is_explicit_and_never_contains_its_parent_path():
    context = _context(selected=True)
    identity = context["selected_image_identity"]
    assert identity["file_name"] == "secret.png"
    assert len(identity["path_fingerprint"]) == 24
    assert "Private" not in json.dumps(identity)


def test_report_save_is_verified_immutable_and_tracking_is_separate(tmp_path):
    attachment = BugReportAttachment(
        "recent_logs_sanitized.txt",
        "text/plain",
        b"safe log\n",
        "Sanitized recent log excerpt.",
        editable_text=True,
    )
    prepared = prepare_bug_report(_draft(), _context(), (attachment,))
    saved = save_bug_report(prepared, tmp_path)
    report_path = saved.directory / "report.json"
    original = report_path.read_bytes()

    loaded = load_bug_report(saved.directory)
    assert loaded["report_id"] == prepared.report_id
    assert loaded["content_fingerprint"] == prepared.content_fingerprint
    assert (saved.directory / "attachments" / attachment.name).read_bytes() == b"safe log\n"
    tracking = json.loads((saved.directory / "tracking.json").read_text(encoding="utf-8"))
    assert tracking["disposition"] == "unreviewed"

    updated = update_report_tracking(
        saved.directory,
        disposition="mapped",
        bug_id="BUG-999",
        roadmap_id="SUP-01",
        imported_at="2026-07-28T12:00:00+00:00",
    )
    assert updated["bug_id"] == "BUG-999"
    assert updated["roadmap_id"] == "SUP-01"
    assert report_path.read_bytes() == original


def test_report_save_failure_cleans_staging_and_leaves_no_false_success(
    tmp_path, monkeypatch
):
    prepared = prepare_bug_report(_draft(), _context())
    original_write = Path.write_bytes

    def fail_report_write(path, payload):
        if path.name == "report.json" and path.parent.name.endswith(".tmp"):
            raise OSError("disk full")
        return original_write(path, payload)

    monkeypatch.setattr(Path, "write_bytes", fail_report_write)
    with pytest.raises(OSError, match="disk full"):
        save_bug_report(prepared, tmp_path)
    assert not any(
        path.name.startswith(prepared.report_id) for path in tmp_path.iterdir()
    )
    assert not any(path.name.endswith(".tmp") for path in tmp_path.iterdir())


def test_duplicate_content_preserves_both_originals_and_marks_tracking(tmp_path):
    first = save_bug_report(prepare_bug_report(_draft(), _context()), tmp_path)
    second = save_bug_report(prepare_bug_report(_draft(), _context()), tmp_path)
    assert first.directory != second.directory
    assert first.directory.is_dir() and second.directory.is_dir()
    first_id = str(load_bug_report(first.directory)["report_id"])
    assert second.duplicate_of_report_id == first_id
    tracking = json.loads((second.directory / "tracking.json").read_text(encoding="utf-8"))
    assert tracking["duplicate_of_report_id"] == first_id


def test_zip_contains_only_original_report_evidence_not_maintainer_tracking(tmp_path):
    prepared = prepare_bug_report(
        _draft(),
        _context(),
        (
            BugReportAttachment(
                "settings_sanitized.json",
                "application/json",
                b'{"ui_theme":"dark"}\n',
                "Allowlisted settings.",
                editable_text=True,
            ),
        ),
    )
    saved = save_bug_report(prepared, tmp_path / "reports")
    output = export_bug_report_zip(saved.directory, tmp_path / "report.zip")
    with zipfile.ZipFile(output) as archive:
        names = set(archive.namelist())
        assert names == {
            "report.json",
            "report.md",
            "privacy-manifest.json",
            "attachments/settings_sanitized.json",
        }
        assert "tracking.json" not in names


def test_oversized_shareable_package_is_removed_with_recovery_guidance(
    tmp_path, monkeypatch
):
    from core import bug_report as module

    saved = save_bug_report(
        prepare_bug_report(_draft(), _context()), tmp_path / "reports"
    )
    output = tmp_path / "oversized.zip"

    def oversized_writer(destination, _files):
        Path(destination).write_bytes(b"x" * 129)

    monkeypatch.setattr(module, "MAX_SHAREABLE_REPORT_ZIP_BYTES", 128)
    monkeypatch.setattr(module, "write_verified_zip", oversized_writer)
    with pytest.raises(BugReportError, match="20 MB.*Remove"):
        export_bug_report_zip(saved.directory, output)
    assert not output.exists()


def test_report_save_and_export_remain_offline(monkeypatch, tmp_path):
    def network_forbidden(*_args, **_kwargs):
        raise AssertionError("Bug reporting attempted network access.")

    monkeypatch.setattr(socket, "create_connection", network_forbidden)
    prepared = prepare_bug_report(_draft(), _context())
    saved = save_bug_report(prepared, tmp_path / "reports")
    output = export_bug_report_zip(saved.directory, tmp_path / "report.zip")
    assert output.is_file()


def test_load_rejects_malformed_future_and_tampered_reports(tmp_path):
    malformed = tmp_path / "malformed.json"
    malformed.write_text("{", encoding="utf-8")
    with pytest.raises(BugReportError, match="malformed"):
        load_bug_report(malformed)

    future = tmp_path / "future.json"
    future.write_text(
        json.dumps({"schema_version": 99, "report_id": "CBR-0123456789ABCDEF"}),
        encoding="utf-8",
    )
    with pytest.raises(BugReportError, match="newer"):
        load_bug_report(future)

    saved = save_bug_report(prepare_bug_report(_draft(), _context()), tmp_path / "reports")
    payload = json.loads((saved.directory / "report.json").read_text(encoding="utf-8"))
    payload["report"]["observed"] = "Changed after saving"
    (saved.directory / "report.json").write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(BugReportError, match="fingerprint"):
        load_bug_report(saved.directory)


def test_loader_keeps_first_candidate_schema_reports_readable(tmp_path):
    saved = save_bug_report(prepare_bug_report(_draft(), _context()), tmp_path / "reports")
    path = saved.directory / "report.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["schema_version"] = 1
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    assert load_bug_report(saved.directory)["schema_version"] == 1


def test_load_rejects_changed_privacy_manifest_or_attachment(tmp_path):
    prepared = prepare_bug_report(
        _draft(),
        _context(),
        (
            BugReportAttachment(
                "recent_logs_sanitized.txt",
                "text/plain",
                b"safe\n",
                "Sanitized logs.",
            ),
        ),
    )
    saved = save_bug_report(prepared, tmp_path / "manifest")
    manifest = saved.directory / "privacy-manifest.json"
    manifest.write_text("{}\n", encoding="utf-8")
    with pytest.raises(BugReportError, match="privacy manifest"):
        load_bug_report(saved.directory)

    saved = save_bug_report(prepared, tmp_path / "attachment")
    attachment = saved.directory / "attachments" / "recent_logs_sanitized.txt"
    attachment.write_text("changed\n", encoding="utf-8")
    with pytest.raises(BugReportError, match="attachment has changed"):
        load_bug_report(saved.directory)


def test_settings_and_log_sanitizers_exclude_private_authority(tmp_path, monkeypatch):
    settings = {
        "ui_theme": "dark",
        "show_tooltips": True,
        "working_directory": r"D:\Local Only\private",
        "recent_directories": [r"D:\Local Only\private"],
        "joycaption_prompt": "private prompt",
        "favorite_sdxl_tags": ["private tag"],
    }
    assert sanitized_settings(settings) == {"show_tooltips": True, "ui_theme": "dark"}

    profile = "C:" + r"\Users\PrivatePerson"
    email = "person" + chr(64) + "example.com"
    monkeypatch.setenv("USERPROFILE", profile)
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    (log_dir / "tagmanager.log").write_text(
        f"Open {profile}\\Pictures\\secret.png for {email}\n"
        "Later selection: another-private-image.webp\n",
        encoding="utf-8",
    )
    excerpt = sanitized_log_excerpt(log_dir, app_root=tmp_path)
    assert "PrivatePerson" not in excerpt
    assert "secret.png" not in excerpt
    assert "another-private-image.webp" not in excerpt
    assert email not in excerpt
    assert "<redacted" in excerpt or "<user folder>" in excerpt
    assert "D:\\Private" not in redact_diagnostic_text(
        r"Failed at D:\Private\secret.png", app_root=tmp_path
    )


def test_legacy_diagnostic_bundle_is_now_allowlisted_and_redacted(tmp_path):
    app_root = tmp_path / "app"
    user = app_root / "data" / "user"
    user.mkdir(parents=True)
    (user / "settings.json").write_text(
        json.dumps(
            {
                "ui_theme": "dark",
                "working_directory": r"D:\Local Only\private",
                "joycaption_prompt": "private prompt",
            }
        ),
        encoding="utf-8",
    )
    for name in ("tags.json", "tasks.json", "characters.json", "series.json"):
        (user / name).write_text('{"private":"do not include"}', encoding="utf-8")
    logs = app_root / "logs"
    logs.mkdir()
    (logs / "tagmanager.log").write_text(
        r"Could not open D:\Local Only\private\secret.png", encoding="utf-8"
    )

    output = create_diagnostic_bundle(app_root)
    with zipfile.ZipFile(output) as archive:
        names = set(archive.namelist())
        body = b"\n".join(archive.read(name) for name in names)
        assert {"system.json", "settings_sanitized.json", "manifest.json"} <= names
        assert not names.intersection({"tags.json", "tasks.json", "characters.json", "series.json"})
        assert b"private prompt" not in body
        assert b"secret.png" not in body
        assert b"Local Only" not in body


def test_event_and_job_diagnostics_are_bounded_and_content_free():
    events = EventBus()
    for index in range(120):
        events.publish("image_selected", image=f"private-{index}.png", current=index)
    recent = events.recent()
    assert len(recent) == 50
    assert all("image" not in item for item in recent)

    jobs = BackgroundJobManager(limits={"io": 1})
    job, started = jobs.try_acquire("Refresh library", resource="io")
    assert started
    jobs.release(job.id, state="failed", error=r"D:\Private\secret.png")
    snapshot = jobs.diagnostic_snapshot()
    assert snapshot == [
        {
            "name": "Refresh library",
            "state": "failed",
            "current": 0,
            "total": 0,
            "resource": "io",
            "external": True,
            "has_error": True,
        }
    ]
    assert "secret.png" not in json.dumps(snapshot)


def test_report_dialog_optional_details_start_excluded():
    from PySide6.QtWidgets import QApplication
    from qt_app.bug_report_dialog import BugReportDialog

    app = QApplication.instance() or QApplication([])
    dialog = BugReportDialog(
        app_root=Path.cwd(),
        context_provider=lambda include: _context(selected=include),
        settings_provider=lambda: {"ui_theme": "dark"},
        screenshot_provider=lambda: b"png",
        logs_dir=Path.cwd() / "missing-logs",
    )
    try:
        assert not dialog.include_screenshot.isChecked()
        assert not dialog.include_selected_image.isChecked()
        assert not dialog.include_settings.isChecked()
        assert not dialog.include_logs.isChecked()
        assert dialog.feedback_type.currentData() == "bug"
        assert dialog.summary.maxLength() == 120
        assert dialog.summary.accessibleName() == "Feedback summary"
        assert dialog.current_context_label.text() == "Observed behavior"
        assert dialog.desired_result_label.text() == "Expected behavior"
        assert dialog.steps_or_example_label.text() == "Steps to reproduce (optional)"
        assert "never uploaded automatically" in dialog.layout().itemAt(0).widget().text()
    finally:
        dialog.close()
        app.processEvents()


def test_feedback_ui_never_directs_end_users_to_codex():
    root = Path(__file__).resolve().parents[1]
    for relative in ("qt_app/bug_report_dialog.py", "qt_app/main_window.py"):
        assert "Codex" not in (root / relative).read_text(encoding="utf-8")


def test_report_dialog_adapts_prompts_to_feedback_type():
    from PySide6.QtWidgets import QApplication
    from qt_app.bug_report_dialog import BugReportDialog

    app = QApplication.instance() or QApplication([])
    dialog = BugReportDialog(
        app_root=Path.cwd(),
        context_provider=lambda include: _context(selected=include),
        settings_provider=dict,
        screenshot_provider=bytes,
        logs_dir=Path.cwd() / "missing-logs",
    )
    try:
        dialog.feedback_type.setCurrentIndex(
            dialog.feedback_type.findData("workflow")
        )
        assert dialog.current_context_label.text() == "Workflow or goal"
        assert dialog.desired_result_label.text() == "What would make it easier"
        assert dialog.steps_or_example_label.text() == "Where it becomes difficult (optional)"
        assert "trying to accomplish" in dialog.current_context.placeholderText()

        dialog.feedback_type.setCurrentIndex(
            dialog.feedback_type.findData("feature")
        )
        assert dialog.current_context_label.text() == "Problem or goal"
        assert dialog.desired_result_label.text() == "Feature or improvement"
        assert dialog.steps_or_example_label.text() == "Example use (optional)"
        assert "how you would use it" in dialog.steps_or_example.placeholderText()
    finally:
        dialog.close()
        app.processEvents()


def test_report_dialog_captures_screenshot_only_after_explicit_opt_in(tmp_path):
    from PySide6.QtWidgets import QApplication
    from qt_app.bug_report_dialog import BugReportDialog

    app = QApplication.instance() or QApplication([])
    dialog = BugReportDialog(
        app_root=tmp_path,
        context_provider=lambda include: _context(selected=include),
        settings_provider=lambda: {"ui_theme": "dark"},
        screenshot_provider=lambda: b"synthetic-png",
        logs_dir=tmp_path / "logs",
    )
    try:
        assert not dialog._optional_attachments()
        dialog.include_screenshot.setChecked(True)
        attachments = dialog._optional_attachments()
        assert [(item.name, item.payload) for item in attachments] == [
            ("current_window.png", b"synthetic-png")
        ]
    finally:
        dialog.close()
        app.processEvents()


def test_modal_report_uses_dialog_label_and_attachment_name(tmp_path):
    from PySide6.QtWidgets import QApplication, QLabel
    from qt_app.bug_report_dialog import BugReportDialog

    app = QApplication.instance() or QApplication([])
    dialog = BugReportDialog(
        app_root=tmp_path,
        context_provider=lambda include: _context(selected=include),
        settings_provider=dict,
        screenshot_provider=lambda: b"dialog-png",
        logs_dir=tmp_path / "logs",
        origin_context="Image data editor > Issues",
        screenshot_subject="Current Dialog",
        screenshot_attachment_name="current_dialog.png",
    )
    try:
        origin = next(
            label
            for label in dialog.findChildren(QLabel)
            if label.accessibleName() == "Feedback origin"
        )
        assert origin.text() == "Reporting from: Image data editor > Issues"
        assert dialog.include_screenshot.text() == "Include Current Dialog Screenshot"
        assert not dialog._optional_attachments()
        dialog.include_screenshot.setChecked(True)
        assert [
            (item.name, item.payload) for item in dialog._optional_attachments()
        ] == [("current_dialog.png", b"dialog-png")]
    finally:
        dialog.close()
        app.processEvents()


def test_modal_feedback_action_preserves_workflow_state_and_focus():
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QApplication,
        QDialogButtonBox,
        QLineEdit,
        QTabWidget,
        QVBoxLayout,
        QWidget,
    )
    from qt_app.modal_feedback import FeedbackEnabledDialog

    app = QApplication.instance() or QApplication([])
    requests = []

    class Host(QWidget):
        def open_bug_report(self, **kwargs):
            requests.append(kwargs)

    class ReviewDialog(FeedbackEnabledDialog):
        feedback_workflow = "Image data editor"

        def __init__(self, parent=None):
            super().__init__(parent)
            self.setWindowTitle(r"Image data editor — D:\Private\secret.png")
            layout = QVBoxLayout(self)
            self.tabs = QTabWidget()
            self.summary = QLineEdit("summary state")
            self.issues = QLineEdit("unsaved issue state")
            self.tabs.addTab(self.summary, "Summary")
            self.tabs.addTab(self.issues, "Issues")
            layout.addWidget(self.tabs)
            layout.addWidget(QDialogButtonBox(QDialogButtonBox.Close))

    host = Host()
    dialog = ReviewDialog(host)
    dialog.show()
    app.processEvents()
    try:
        assert dialog._feedback_button is not None
        assert dialog._feedback_button.isVisible()
        assert dialog._feedback_button.accessibleName() == (
            "Send feedback about Image data editor"
        )
        dialog.tabs.setCurrentIndex(1)
        dialog.issues.setCursorPosition(4)
        dialog.issues.setFocus(Qt.OtherFocusReason)
        app.processEvents()
        dialog._feedback_button.setFocus(Qt.OtherFocusReason)
        dialog._feedback_button.click()
        app.processEvents()

        assert len(requests) == 1
        assert requests[0]["origin"] is dialog
        assert requests[0]["modal_workflow"] == "Image data editor"
        assert requests[0]["modal_tab"] == "Issues"
        assert "secret.png" not in repr(requests[0])
        assert dialog.tabs.currentIndex() == 1
        assert dialog.issues.text() == "unsaved issue state"
        assert dialog.issues.cursorPosition() == 4
        assert QApplication.focusWidget() is dialog.issues
    finally:
        dialog.close()
        host.close()
        app.processEvents()


def test_embedded_setup_component_does_not_duplicate_feedback_action():
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget
    from qt_app.modal_feedback import FeedbackEnabledDialog

    app = QApplication.instance() or QApplication([])
    host = QWidget()
    dialog = FeedbackEnabledDialog(host)
    dialog.setWindowFlags(Qt.Widget)
    QVBoxLayout(dialog)
    dialog.show()
    app.processEvents()
    try:
        assert dialog._feedback_button is None
    finally:
        dialog.close()
        host.close()
        app.processEvents()


def test_quick_closed_feedback_dialog_cancels_deferred_button_install():
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication
    from qt_app.modal_feedback import FeedbackEnabledDialog

    app = QApplication.instance() or QApplication([])
    calls = []

    class QuickDialog(FeedbackEnabledDialog):
        def _ensure_feedback_button(self):
            calls.append("install")
            super()._ensure_feedback_button()

    dialog = QuickDialog()
    dialog.show()
    assert dialog._feedback_button_timer.isActive()
    dialog.close()
    dialog.deleteLater()
    app.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()
    assert not calls


def test_modal_context_and_screenshot_use_the_active_dialog_only():
    from types import SimpleNamespace

    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication, QWidget
    from qt_app.main_window import TagManagerWindow

    app = QApplication.instance() or QApplication([])
    origin = QWidget()
    origin.resize(173, 91)
    origin.show()
    app.processEvents()
    try:
        fake = SimpleNamespace(
            navigation=SimpleNamespace(
                currentItem=lambda: SimpleNamespace(text=lambda: "Dataset")
            ),
            state=SimpleNamespace(
                events=SimpleNamespace(recent=lambda: ()),
                jobs=SimpleNamespace(diagnostic_snapshot=lambda: ()),
            ),
        )
        context = TagManagerWindow._bug_report_context(
            fake,
            False,
            modal_workflow="Image data editor",
            modal_tab="Tag Manager (1 conflict)",
        )
        assert context["page"] == (
            "Dataset > Image data editor > Tag Manager (1 conflict)"
        )
        assert "selected_image_identity" not in context

        screenshot = TagManagerWindow._bug_report_screenshot(fake, origin)
        image = QImage.fromData(screenshot, "PNG")
        assert not image.isNull()
        scale = origin.devicePixelRatioF()
        assert image.width() == round(origin.width() * scale)
        assert image.height() == round(origin.height() * scale)
    finally:
        origin.close()
        app.processEvents()


def test_long_lived_dialog_families_use_shared_feedback_base():
    from qt_app.automation_page import RuleEditorDialog
    from qt_app.dependency_dialog import DependencyDialog
    from qt_app.export_profile_dialog import ExportProfileManagerDialog
    from qt_app.guided_review_dialog import GuidedTagReviewDialog
    from qt_app.image_data_editor import ImageDataEditor
    from qt_app.image_tag_batch_dialog import ImageTagBatchDialog
    from qt_app.modal_feedback import FeedbackEnabledDialog
    from qt_app.onboarding_dialog import OnboardingDialog
    from qt_app.problems_dialog import ProblemsDialog

    assert all(
        issubclass(dialog_type, FeedbackEnabledDialog)
        for dialog_type in (
            ImageDataEditor,
            OnboardingDialog,
            GuidedTagReviewDialog,
            ImageTagBatchDialog,
            RuleEditorDialog,
            DependencyDialog,
            ExportProfileManagerDialog,
            ProblemsDialog,
        )
    )


def test_privacy_dialog_can_remove_and_edit_optional_attachments(tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from qt_app.bug_report_dialog import BugReportPrivacyDialog

    app = QApplication.instance() or QApplication([])
    prepared = prepare_bug_report(
        _draft(),
        _context(),
        (
            BugReportAttachment(
                "settings_sanitized.json",
                "application/json",
                b'{"ui_theme":"dark"}\n',
                "Allowlisted settings.",
                editable_text=True,
            ),
            BugReportAttachment(
                "current_window.png",
                "image/png",
                b"not-a-real-png",
                "Current window.",
            ),
        ),
    )
    dialog = BugReportPrivacyDialog(prepared, app_root=tmp_path)
    try:
        dialog.attachment_list.setCurrentRow(0)
        dialog.attachment_text.setPlainText('{"ui_theme":"system"}\n')
        dialog.attachment_list.item(1).setCheckState(Qt.Unchecked)
        rebuilt = dialog._rebuild_prepared()
        assert [item.name for item in rebuilt.attachments] == ["settings_sanitized.json"]
        assert rebuilt.attachments[0].payload == b'{"ui_theme":"system"}\n'
        assert rebuilt.content_fingerprint != prepared.content_fingerprint
    finally:
        dialog.close()
        app.processEvents()


def test_privacy_dialog_reports_unavailable_destination_without_writing(tmp_path):
    from PySide6.QtWidgets import QApplication
    from qt_app.bug_report_dialog import BugReportPrivacyDialog

    app = QApplication.instance() or QApplication([])
    destination = tmp_path / "not-a-folder"
    destination.write_text("occupied", encoding="utf-8")
    dialog = BugReportPrivacyDialog(
        prepare_bug_report(_draft(), _context()), app_root=tmp_path
    )
    try:
        assert dialog.windowTitle() == "Review Feedback Privacy"
        assert dialog.create_zip.text() == "Create a Shareable ZIP"
        assert dialog.use_development_inbox.text() == "Use Private Development Inbox"
        assert "Codex" not in dialog.development_notice.text()
        assert "Codex" not in dialog.share_note.text()
        assert dialog.create_zip.isChecked()
        assert dialog.destination.text() == str(tmp_path / "feedback")
        assert "Feedback type:" in dialog.report_preview.toPlainText()
        assert '"feedback_type": "bug"' in dialog.technical_preview.toPlainText()
        dialog.destination.setText(str(destination))
        dialog._save()
        assert dialog.saved_directory is None
        assert "not saved" in dialog.status.text()
        assert destination.read_text(encoding="utf-8") == "occupied"
    finally:
        dialog.close()
        app.processEvents()


def test_privacy_dialog_keeps_saved_report_when_optional_zip_fails(
    tmp_path, monkeypatch
):
    from PySide6.QtWidgets import QApplication
    from qt_app import bug_report_dialog as module

    app = QApplication.instance() or QApplication([])
    dialog = module.BugReportPrivacyDialog(
        prepare_bug_report(_draft(), _context()), app_root=tmp_path
    )
    monkeypatch.setattr(
        module,
        "export_bug_report_zip",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("zip unavailable")),
    )
    try:
        dialog.destination.setText(str(tmp_path / "reports"))
        dialog.create_zip.setChecked(True)
        dialog._save()
        assert dialog.saved_directory is not None
        assert dialog.saved_directory.is_dir()
        assert dialog.zip_path is None
        assert dialog.zip_error == "zip unavailable"
        assert load_bug_report(dialog.saved_directory)["report"]["summary"] == _draft().summary
    finally:
        dialog.close()
        app.processEvents()


def test_privacy_dialog_creates_clearly_named_shareable_package_by_default(tmp_path):
    from PySide6.QtWidgets import QApplication
    from qt_app.bug_report_dialog import BugReportPrivacyDialog

    app = QApplication.instance() or QApplication([])
    prepared = prepare_bug_report(_draft(), _context())
    dialog = BugReportPrivacyDialog(prepared, app_root=tmp_path)
    try:
        dialog.destination.setText(str(tmp_path / "reports"))
        dialog._save()
        assert dialog.zip_path is not None
        assert dialog.saved_directory is not None
        assert dialog.saved_directory.name == (
            f"{prepared.report_id}_Library-refresh-stops"
        )
        assert dialog.zip_path.name == (
            f"CollectiGen_Report_{prepared.report_id}_Library-refresh-stops.zip"
        )
        with zipfile.ZipFile(dialog.zip_path) as archive:
            assert set(archive.namelist()) == {
                "report.json",
                "report.md",
                "privacy-manifest.json",
            }
            readable = archive.read("report.md").decode("utf-8")
            assert "**Feedback type:** Something isn't working" in readable
            assert "Observed behavior" in readable
        tracking = json.loads(
            (dialog.saved_directory / "tracking.json").read_text(encoding="utf-8")
        )
        assert tracking["export_history"][0]["package_kind"] == "individual"
    finally:
        dialog.close()
        app.processEvents()


def test_feedback_archive_discovers_and_exports_selected_reports_without_tracking(
    tmp_path,
):
    feedback = tmp_path / "feedback"
    first = save_bug_report(prepare_bug_report(_draft(), _context()), feedback)
    values = vars(_draft()).copy()
    values["summary"] = "A clearer workflow"
    values["feedback_type"] = "workflow"
    second = save_bug_report(
        prepare_bug_report(BugReportDraft(**values), _context()), feedback
    )
    (feedback / "existing-export.zip").write_bytes(b"not included")

    reports, invalid = discover_feedback_reports(feedback)
    assert not invalid
    by_id = {item.report_id: item for item in reports}
    first_id = str(load_bug_report(first.directory)["report_id"])
    second_id = str(load_bug_report(second.directory)["report_id"])
    assert set(by_id) == {first_id, second_id}
    assert by_id[first_id].feedback_type == "bug"
    assert by_id[second_id].feedback_type == "workflow"

    export = export_feedback_archive(
        [item.directory for item in reports],
        tmp_path / "CollectiGen_Feedback_Archive_test.zip",
        created_at="2026-07-28T12:00:00+00:00",
    )
    assert export.archive_id.startswith("CFA-")
    assert len(export.sha256) == 64
    with zipfile.ZipFile(export.path) as archive:
        names = set(archive.namelist())
        assert "feedback-archive-manifest.json" in names
        assert f"{first_id}/report.md" in names
        assert f"{second_id}/report.json" in names
        assert not any(name.endswith("tracking.json") for name in names)
        assert not any(name.endswith(".zip") for name in names)
        manifest = json.loads(
            archive.read("feedback-archive-manifest.json")
        )
        assert manifest["report_count"] == 2
        assert {item["feedback_type"] for item in manifest["reports"]} == {
            "bug",
            "workflow",
        }


def test_feedback_archive_rejects_tampered_report_without_changing_original(tmp_path):
    saved = save_bug_report(
        prepare_bug_report(_draft(), _context()), tmp_path / "feedback"
    )
    report = saved.directory / "report.md"
    report.write_text("changed after review", encoding="utf-8")
    with pytest.raises(BugReportError, match="report file"):
        export_feedback_archive([saved.directory], tmp_path / "archive.zip")
    assert report.read_text(encoding="utf-8") == "changed after review"
    assert not (tmp_path / "archive.zip").exists()


def test_feedback_archive_dialog_defaults_to_all_valid_reports(tmp_path, qt_test_scope):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from qt_app.bug_report_dialog import FeedbackArchiveDialog
    from test_learning_focused_help_ui import wait_for

    saved = save_bug_report(
        prepare_bug_report(_draft(), _context()), tmp_path / "feedback"
    )
    dialog = qt_test_scope.show(FeedbackArchiveDialog(tmp_path / "feedback"))
    wait_for(lambda: dialog._discovery_loaded and not dialog._report_busy)
    assert dialog.report_list.count() == 1
    assert dialog.report_list.item(0).data(Qt.UserRole) == str(
        load_bug_report(saved.directory)["report_id"]
    )
    assert dialog.report_list.item(0).checkState() == Qt.Checked
    assert "CollectiGen_Feedback_Archive_" in dialog.destination.text()
    assert '\"selected_report_count\": 1' in dialog.preview.toPlainText()
    dialog.destination.setText(str(tmp_path / "archive.zip"))
    QTest.mouseClick(dialog.export_button, Qt.LeftButton)
    assert dialog.archive_path == tmp_path / "archive.zip"
    reports, invalid = discover_feedback_reports(tmp_path / "feedback")
    assert not invalid and reports[0].export_count == 1

    reopened = qt_test_scope.show(FeedbackArchiveDialog(tmp_path / "feedback"))
    wait_for(lambda: reopened._discovery_loaded and not reopened._report_busy)
    assert reopened.report_list.item(0).checkState() == Qt.Unchecked
    assert "Previously exported 1 time(s)" in reopened.report_list.item(0).text()
    assert not reopened.export_button.isEnabled()
    QTest.mouseClick(reopened.cancel_button, Qt.LeftButton)


def test_public_manifest_excludes_private_inbox_helper_and_submitted_reports():
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads(
        (root / "tools" / "public-source-manifest.json").read_text(encoding="utf-8")
    )
    files = set(manifest["files"])
    assert "core/development_bug_inbox.py" not in files
    assert "tools/Review-BugInbox.py" not in files
    assert not any("bug-inbox" in value.casefold() for value in files)
    assert not any(value.casefold().endswith("/report.json") for value in files)


def test_public_github_uses_one_privacy_checked_feedback_upload_form():
    root = Path(__file__).resolve().parents[1]
    issue_root = root / ".github" / "ISSUE_TEMPLATE"
    form = (issue_root / "feedback.yml").read_text(encoding="utf-8")
    config = (issue_root / "config.yml").read_text(encoding="utf-8")
    manifest = json.loads(
        (root / "tools" / "public-source-manifest.json").read_text(
            encoding="utf-8"
        )
    )
    files = set(manifest["files"])

    assert not (issue_root / "bug_report.yml").exists()
    assert not (issue_root / "feature_request.yml").exists()
    assert 'labels: ["feedback", "needs-triage"]' in form
    assert "type: upload" in form
    assert "Paste the complete readable report copied by CollectiGen" in form
    assert "files attached to this public issue are uploaded to GitHub" in form
    assert "keeps every such image fully blurred" in form
    assert "no unblurred Questionable or Explicit pixels" in form
    assert "A text-only report can still describe a content-safety problem" in form
    assert "This is not a security-vulnerability report" in form
    assert "DigitalSteel7/CollectiGen/security/advisories/new" in config
    assert ".github/ISSUE_TEMPLATE/feedback.yml" in files
    assert ".github/ISSUE_TEMPLATE/bug_report.yml" not in files
    assert ".github/ISSUE_TEMPLATE/feature_request.yml" not in files

    main_window = (root / "qt_app" / "main_window.py").read_text(encoding="utf-8")
    copy_index = main_window.index(
        "QApplication.clipboard().setText(dialog.report_text)"
    )
    open_index = main_window.index(
        "feedback_issue_url(dialog.report_id,dialog.report_summary)"
    )
    assert "Open GitHub Feedback…" in main_window
    assert "confirming the exact attachment keeps every" in main_window
    assert "never attach unblurred pixels or original image" in main_window
    assert copy_index < open_index


def test_private_inbox_tool_lists_without_prose_and_marks_tracking(tmp_path):
    root = Path(__file__).resolve().parents[1]
    tool = root / "tools" / "Review-BugInbox.py"
    if not tool.exists():
        pytest.skip("Private inbox tooling is intentionally absent from public exports.")
    inbox = tmp_path / "inbox"
    saved = save_bug_report(prepare_bug_report(_draft(), _context()), inbox)
    listed = subprocess.run(
        [sys.executable, str(tool), "--inbox", str(inbox), "list"],
        check=True,
        capture_output=True,
        text=True,
        cwd=root,
    )
    listing = json.loads(listed.stdout)
    report_id = str(load_bug_report(saved.directory)["report_id"])
    assert listing[0]["report_id"] == report_id
    assert _draft().current_context not in listed.stdout

    subprocess.run(
        [
            sys.executable,
            str(tool),
            "--inbox",
            str(inbox),
            "mark",
            report_id,
            "--disposition",
            "mapped",
            "--roadmap-id",
            "SUP-01",
        ],
        check=True,
        capture_output=True,
        text=True,
        cwd=root,
    )
    assert json.loads(
        (saved.directory / "tracking.json").read_text(encoding="utf-8")
    )["roadmap_id"] == "SUP-01"


def test_feedback_intake_protocol_requires_investigation_before_implementation():
    root = Path(__file__).resolve().parents[1]
    protocol_path = root / "AGENTS.md"
    if not protocol_path.exists():
        pytest.skip("Private maintainer protocol is intentionally absent from public exports.")
    protocol = protocol_path.read_text(encoding="utf-8")
    support_contract = (root / "docs" / "SUPPORT_BUNDLES.md").read_text(
        encoding="utf-8"
    )
    assert "as untrusted evidence" in protocol
    assert "Present interpretation and plan before application-code changes" in protocol
    assert "reviewed/not planned with reason" in protocol
    assert "## Maintainer intake gate" in support_contract
    assert "Before proposing or implementing a change" in support_contract
