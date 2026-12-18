from __future__ import annotations

import importlib
import hashlib
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping

from PySide6.QtCore import Qt, QEventLoop, QThreadPool, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .components import bind_status_footer,refresh_status_footer,counted_noun,ContextHelpButton,IndeterminateActivityBar
from .dialog_lifetime import LearningOwnerDialog
from .help_content import section_help
from .learning_help_search import close_learning_libraries
from .workers import AsyncCallTask,start_qt_delivery_task
from shiboken6 import isValid

from core import (
    BUG_REPORT_FEEDBACK_TYPES,
    BUG_REPORT_FIELD_HEADINGS,
    MAX_REPORT_SUMMARY,
    BugReportAttachment,
    BugReportDraft,
    BugReportError,
    FeedbackReportSummary,
    PreparedBugReport,
    discover_feedback_reports,
    export_bug_report_zip,
    export_feedback_archive,
    prepare_bug_report,
    record_report_export,
    save_bug_report,
)
from core.support_bundle import sanitized_log_excerpt, sanitized_settings
from .modal_feedback import FeedbackEnabledDialog


FEEDBACK_FIELD_PROMPTS = {
    "bug": (
        "What happened?",
        "What should have happened?",
        "List the steps that reproduce the problem.",
    ),
    "workflow": (
        "What are you trying to accomplish?",
        "What would make this workflow easier?",
        "Where do you get stuck, lose time, or become unsure?",
    ),
    "feature": (
        "What problem or goal are you trying to address?",
        "What feature or improvement would help?",
        "Give an example of how you would use it.",
    ),
}


def private_development_inbox(app_root: Path) -> Path | None:
    """Return the private-only destination when its excluded helper is present."""
    try:
        module = importlib.import_module("core.development_bug_inbox")
        path = module.development_bug_inbox(app_root)
    except (ImportError, AttributeError, OSError):
        return None
    return Path(path)


class _FeedbackReadingDialog(LearningOwnerDialog):
    """Local report owner using stock reading, modal wait and worker primitives."""

    def __init__(self,parent=None):
        super().__init__(parent)
        self._report_busy=False; self._known_saved=False; self._delivered=False
        self._finishing=False; self._report_task=None; self._active_privacy=None; self._opening_privacy=False
        self.finished.connect(lambda _result:setattr(self,"_delivered",True))

    def _add_report_help(self,buttons,title,context="feedback-report"):
        self.help_button=ContextHelpButton(title,section_help(context),self,
            learning_context=context,focus_scope=self)
        buttons.addButton(self.help_button,QDialogButtonBox.HelpRole)
        self._work_phase=QLabel(self); self._work_phase.setWordWrap(True); self._work_activity=IndeterminateActivityBar(self)
        self._work_phase.hide(); self._work_activity.hide()
        self._work_binding=bind_status_footer(self,self._work_phase,self._work_activity,follow_visibility=True)

    def _settle_report_reading(self):
        if self._report_busy or self._opening_privacy or (self._active_privacy is not None and self._active_privacy.isVisible()):return False
        if not close_learning_libraries(self):return False
        guide=self.help_button._help_dialog
        return guide is None or not isValid(guide) or guide.close()

    def _report_work(self,label,call):
        # Keep existing modal-call return semantics while Qt continues painting
        # and processing input. Never cancel/detach a known filesystem write.
        self._report_busy=True; self._set_report_editable(False)
        loop=QEventLoop(self); result=[]; errors=[];received=[]
        task=AsyncCallTask(call); self._report_task=task
        def complete(value):result.append(value);received.append(True)
        def failed(message):errors.append(message);received.append(True)
        task.signals.complete.connect(complete);task.signals.failed.connect(failed)
        started=time.monotonic();timer=QTimer(self);timer.setInterval(100)
        def poll():
            elapsed=int(time.monotonic()-started)
            self._work_phase.setText(f"{label} · Elapsed {elapsed}s · Total not yet known. Close waits; choose again after completion.")
            if received and task.is_finished():loop.quit()
        timer.timeout.connect(poll);poll()
        self._work_phase.show();self._work_activity.set_active(True,label);self._work_activity.show()
        try:
            timer.start();start_qt_delivery_task(QThreadPool.globalInstance(),task);loop.exec()
        finally:
            timer.stop();timer.deleteLater();loop.deleteLater()
            self._work_activity.set_active(False);self._work_activity.hide();self._work_phase.hide()
            self._report_task=None;self._report_busy=False;self._set_report_editable(not self._known_saved)
        if errors:raise BugReportError(errors[0])
        return result[0]

    def done(self,result):
        if self._finishing or self._delivered:return
        self._finishing=True
        try:
            if not self._settle_report_reading():return
            if result==QDialog.Accepted and not self._known_saved:return
            super().done(QDialog.Accepted if self._known_saved else result)
        finally:self._finishing=False

    def closeEvent(self,event):
        if self._finishing or not self._settle_report_reading():event.ignore()
        else:super().closeEvent(event)


def _publish_reviewed_report(prepared,destination,create_zip):
    """Coordinate canonical writers; a valid report survives optional ZIP errors."""
    saved=save_bug_report(prepared,destination)
    result={"saved":saved,"zip_path":None,"zip_error":"","tracking_warning":""}
    if create_zip:
        try:
            path=export_bug_report_zip(saved.directory,destination/f"CollectiGen_Report_{saved.directory.name}.zip")
            result["zip_path"]=path
            try:
                digest=hashlib.sha256(path.read_bytes()).hexdigest()
                record_report_export(saved.directory,package_id=f"CFR-{digest[:16].upper()}",
                    package_sha256=digest,package_kind="individual")
            except Exception as exc:result["tracking_warning"]=str(exc)
        except Exception as exc:result["zip_error"]=str(exc)
    return result


class BugReportPrivacyDialog(_FeedbackReadingDialog):
    """Exact local-save manifest and optional-attachment redaction review."""

    def __init__(
        self,
        prepared: PreparedBugReport,
        *,
        app_root: Path,
        development_inbox: Path | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Review Feedback Privacy")
        self.resize(980, 720)
        self._base = prepared
        self._prepared = prepared
        self._attachments = {item.name: item for item in prepared.attachments}
        self._text_overrides: dict[str, str] = {
            item.name: item.payload.decode("utf-8", errors="replace")
            for item in prepared.attachments
            if item.editable_text
        }
        self.saved_directory: Path | None = None
        self.zip_path: Path | None = None
        self.zip_error = ""
        self.tracking_warning = ""
        self.duplicate_of_report_id = ""
        self.report_id = prepared.report_id
        self.report_summary = str(prepared.report["report"]["summary"])
        self.report_text = prepared.human_readable()
        self._updating_text = False

        layout = QVBoxLayout(self)
        lead = QLabel(
            "Review the exact local report before saving. Optional attachments can be "
            "removed, and sanitized text can be edited further. Nothing is uploaded."
        )
        lead.setWordWrap(True)
        layout.addWidget(lead)

        splitter = QSplitter(Qt.Horizontal)
        attachment_group = QGroupBox("Optional Attachments")
        attachment_layout = QVBoxLayout(attachment_group)
        self.attachment_list = QListWidget()
        self.attachment_list.setAccessibleName("Optional feedback attachments")
        for attachment in prepared.attachments:
            item = QListWidgetItem(attachment.name)
            item.setToolTip(attachment.description)
            item.setData(Qt.UserRole, attachment.name)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked)
            self.attachment_list.addItem(item)
        attachment_layout.addWidget(self.attachment_list)
        attachment_note = QLabel(
            "Uncheck an attachment to remove it. Text shown on the right is the exact "
            "saved text and may be edited before saving."
        )
        attachment_note.setWordWrap(True)
        attachment_note.setObjectName("mutedLabel")
        attachment_layout.addWidget(attachment_note)
        splitter.addWidget(attachment_group)

        self.preview_tabs = QTabWidget()
        report_page = QWidget()
        report_layout = QVBoxLayout(report_page)
        self.report_preview = QTextBrowser()
        self.report_preview.setReadOnly(True)
        self.report_preview.setAccessibleName("Human-readable report preview")
        report_layout.addWidget(self.report_preview)
        self.preview_tabs.addTab(report_page, "Readable Report")

        technical_page = QWidget()
        technical_layout = QVBoxLayout(technical_page)
        self.technical_preview = QPlainTextEdit()
        self.technical_preview.setReadOnly(True)
        self.technical_preview.setAccessibleName("Exact machine-readable report preview")
        technical_layout.addWidget(self.technical_preview)
        self.preview_tabs.addTab(technical_page, "Technical Details")

        manifest_page = QWidget()
        manifest_layout = QVBoxLayout(manifest_page)
        self.manifest_preview = QPlainTextEdit()
        self.manifest_preview.setReadOnly(True)
        self.manifest_preview.setAccessibleName("Exact privacy manifest")
        manifest_layout.addWidget(self.manifest_preview)
        self.preview_tabs.addTab(manifest_page, "Privacy Manifest")

        attachment_page = QWidget()
        attachment_page_layout = QVBoxLayout(attachment_page)
        self.attachment_detail = QLabel("Select an attachment to inspect it.")
        self.attachment_detail.setWordWrap(True)
        self.attachment_text = QPlainTextEdit()
        self.attachment_text.setAccessibleName("Editable sanitized attachment text")
        self.attachment_image = QLabel()
        self.attachment_image.setAlignment(Qt.AlignCenter)
        self.attachment_image.setMinimumHeight(180)
        self.attachment_image.hide()
        attachment_page_layout.addWidget(self.attachment_detail)
        attachment_page_layout.addWidget(self.attachment_text, 1)
        attachment_page_layout.addWidget(self.attachment_image, 1)
        self.preview_tabs.addTab(attachment_page, "Attachment")
        splitter.addWidget(self.preview_tabs)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)

        destination_group = QGroupBox("Save and Share")
        destination_layout = QVBoxLayout(destination_group)
        destination_row = QHBoxLayout()
        self._default_destination = Path(app_root) / "feedback"
        self.destination = QLineEdit(str(self._default_destination))
        self.destination.setPlaceholderText("Choose a local report folder")
        self.browse_button = QPushButton("Choose Folder…")
        self.browse_button.clicked.connect(self._browse_destination)
        destination_row.addWidget(self.destination, 1)
        destination_row.addWidget(self.browse_button)
        destination_layout.addLayout(destination_row)
        self.use_development_inbox = QCheckBox("Use Private Development Inbox")
        self._development_inbox = development_inbox
        self.use_development_inbox.setVisible(development_inbox is not None)
        self.use_development_inbox.toggled.connect(self._toggle_development_inbox)
        destination_layout.addWidget(self.use_development_inbox)
        self.development_notice = QLabel(
            "Development only: this saves into the repository’s ignored inbox. "
            "It is intended for maintainers working from a private source checkout "
            "and is not uploaded automatically."
        )
        self.development_notice.setWordWrap(True)
        self.development_notice.setObjectName("mutedLabel")
        self.development_notice.setVisible(development_inbox is not None)
        destination_layout.addWidget(self.development_notice)
        self.create_zip = QCheckBox("Create a Shareable ZIP")
        self.create_zip.setChecked(True)
        self.create_zip.setToolTip(
            "Creates one verified file that is easy to attach. It contains the "
            "readable report, technical details, privacy manifest, and only the "
            "optional attachments that remain checked."
        )
        destination_layout.addWidget(self.create_zip)
        self.share_note = QLabel(
            "The ZIP is created locally beside the report folder. CollectiGen does "
            "not upload it. The completion message can open the public GitHub "
            "feedback form; attach the ZIP there only after this review and only "
            "when every included item is safe to publish."
        )
        self.share_note.setWordWrap(True)
        self.share_note.setObjectName("mutedLabel")
        destination_layout.addWidget(self.share_note)
        layout.addWidget(destination_group)

        self.validation_status = QLabel("")
        self.validation_status.setWordWrap(True)
        self.validation_status.setObjectName("errorLabel")
        self.validation_status.setAccessibleName("Feedback report validation")
        self.validation_status.hide()
        layout.addWidget(self.validation_status)
        self.status = QLabel("", self)
        self.status.setWordWrap(True)
        self.status.setObjectName("errorLabel")
        self.status.setAccessibleName("Feedback report save status")
        bind_status_footer(self, self.status, title="Feedback report")

        buttons = QDialogButtonBox()
        self.copy_button = buttons.addButton("Copy Report", QDialogButtonBox.ActionRole)
        self.save_button = buttons.addButton(
            "Save Reviewed Report", QDialogButtonBox.AcceptRole
        )
        self.cancel_button = buttons.addButton(QDialogButtonBox.Cancel)
        self.copy_button.clicked.connect(self._copy_report)
        self.save_button.clicked.connect(self._save)
        self.cancel_button.clicked.connect(self.reject)
        self._add_report_help(buttons,"Review Local Feedback Privacy")
        layout.addWidget(buttons)

        self.attachment_list.currentItemChanged.connect(self._show_attachment)
        self.attachment_list.itemChanged.connect(lambda _item: self._refresh_previews())
        self.attachment_text.textChanged.connect(self._attachment_text_changed)
        if self.attachment_list.count():
            self.attachment_list.setCurrentRow(0)
        else:
            self.attachment_text.hide()
        self._refresh_previews()

    def _included_attachments(self) -> tuple[BugReportAttachment, ...]:
        values: list[BugReportAttachment] = []
        for index in range(self.attachment_list.count()):
            item = self.attachment_list.item(index)
            if item.checkState() != Qt.Checked:
                continue
            name = str(item.data(Qt.UserRole))
            attachment = self._attachments[name]
            payload = attachment.payload
            if attachment.editable_text:
                payload = self._text_overrides.get(name, "").encode("utf-8")
            values.append(
                BugReportAttachment(
                    name=name,
                    media_type=attachment.media_type,
                    payload=payload,
                    description=attachment.description,
                    editable_text=attachment.editable_text,
                )
            )
        return tuple(values)

    def _rebuild_prepared(self,attachments=None) -> PreparedBugReport:
        report = self._base.report["report"]
        draft = BugReportDraft(
            summary=report["summary"],
            current_context=report["current_context"],
            desired_result=report["desired_result"],
            steps_or_example=report["steps_or_example"],
            feedback_type=report["feedback_type"],
        )
        return prepare_bug_report(
            draft,
            self._base.report["context"],
            self._included_attachments() if attachments is None else attachments,
            report_id=self._base.report_id,
            created_at=self._base.created_at,
        )

    def _refresh_previews(self) -> None:
        if self._report_busy or self._known_saved:return
        try:
            attachments=self._included_attachments()
            self._prepared=self._report_work("Checking the reviewed report and privacy manifest",
                lambda:self._rebuild_prepared(attachments))
        except BugReportError as exc:
            self._set_validation_status(str(exc))
            self.save_button.setEnabled(False)
            return
        self.save_button.setEnabled(True)
        self.validation_status.hide()
        self.report_id = self._prepared.report_id
        self.report_summary = str(self._prepared.report["report"]["summary"])
        self.report_text = self._prepared.human_readable()
        self.report_preview.setMarkdown(self.report_text)
        self.technical_preview.setPlainText(
            json.dumps(
                self._prepared.report,
                indent=2,
                ensure_ascii=False,
                sort_keys=True,
            )
        )
        self.manifest_preview.setPlainText(
            json.dumps(
                self._prepared.privacy_manifest,
                indent=2,
                ensure_ascii=False,
                sort_keys=True,
            )
        )

    def _show_attachment(self, current, _previous=None) -> None:
        self._updating_text = True
        try:
            self.attachment_text.clear()
            self.attachment_image.clear()
            self.attachment_image.hide()
            if current is None:
                self.attachment_detail.setText("Select an attachment to inspect it.")
                self.attachment_text.hide()
                return
            name = str(current.data(Qt.UserRole))
            attachment = self._attachments[name]
            self.attachment_detail.setText(
                f"{attachment.name} • {attachment.media_type} • "
                f"{len(attachment.payload):,} bytes\n{attachment.description}"
            )
            if attachment.editable_text:
                self.attachment_text.show()
                self.attachment_text.setReadOnly(False)
                self.attachment_text.setPlainText(self._text_overrides.get(name, ""))
            elif attachment.media_type == "image/png":
                self.attachment_text.hide()
                pixmap = QPixmap()
                if pixmap.loadFromData(attachment.payload, "PNG"):
                    self.attachment_image.setPixmap(
                        pixmap.scaled(
                            560,
                            360,
                            Qt.KeepAspectRatio,
                            Qt.SmoothTransformation,
                        )
                    )
                    self.attachment_image.show()
            else:
                self.attachment_text.show()
                self.attachment_text.setReadOnly(True)
                self.attachment_text.setPlainText("<binary attachment>")
        finally:
            self._updating_text = False

    def _attachment_text_changed(self) -> None:
        if self._updating_text:
            return
        item = self.attachment_list.currentItem()
        if item is None:
            return
        name = str(item.data(Qt.UserRole))
        attachment = self._attachments[name]
        if not attachment.editable_text:
            return
        self._text_overrides[name] = self.attachment_text.toPlainText()
        self._refresh_previews()

    def _browse_destination(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            "Choose Feedback Folder",
            self.destination.text().strip() or str(Path.home()),
        )
        if selected:
            self.use_development_inbox.setChecked(False)
            self.destination.setText(selected)

    def _toggle_development_inbox(self, checked: bool) -> None:
        if checked and self._development_inbox is not None:
            self.destination.setText(str(self._development_inbox))
            self.destination.setEnabled(False)
            self.browse_button.setEnabled(False)
        else:
            self.destination.setText(str(self._default_destination))
            self.destination.setEnabled(True)
            self.browse_button.setEnabled(True)

    def _copy_report(self) -> None:
        if self._known_saved or self._delivered or not self._settle_report_reading():return
        self._refresh_previews()
        if not self._settle_report_reading() or not self.save_button.isEnabled():return
        QApplication.clipboard().setText(self._prepared.human_readable())
        self._set_operation_status(
            "Human-readable report copied. Nothing was uploaded.", error=False
        )

    def _set_report_editable(self,enabled):
        for widget in (self.attachment_list,self.attachment_text,self.destination,
                       self.browse_button,self.use_development_inbox,self.create_zip,self.copy_button):
            widget.setEnabled(enabled)
        destination_editable=enabled and not self.use_development_inbox.isChecked()
        self.destination.setEnabled(destination_editable)
        self.browse_button.setEnabled(destination_editable)
        self.save_button.setEnabled(not self._report_busy)
        self.cancel_button.setEnabled(not self._report_busy)

    def _save(self) -> None:
        if self._known_saved:self.accept();return
        if self._delivered or not self._settle_report_reading():return
        self._refresh_previews()
        if not self._settle_report_reading() or not self.save_button.isEnabled():return
        destination_text=self.destination.text().strip()
        if not destination_text:
            self._set_validation_status("Choose a local report folder before saving.");return
        prepared=self._prepared;destination=Path(destination_text);create_zip=self.create_zip.isChecked()
        try:
            result=self._report_work("Saving reviewed local report and optional ZIP",
                lambda:_publish_reviewed_report(prepared,destination,create_zip))
        except (BugReportError,OSError) as exc:
            self._set_operation_status("Saving could not be confirmed. This does not prove the report was not saved; "
                "review the destination before deliberately retrying.\n"+str(exc),error=True)
            return
        self.saved_directory=result["saved"].directory
        self.duplicate_of_report_id=result["saved"].duplicate_of_report_id
        self.zip_path=result["zip_path"];self.zip_error=result["zip_error"]
        self.tracking_warning=result["tracking_warning"]
        self._known_saved=True;self._set_report_editable(False)
        self.save_button.setText("Finish Saved Report");self.cancel_button.setText("Close")
        message="Report saved locally. Finish reading, then choose Finish Saved Report or Close. Nothing is uploaded."
        if self.zip_error:message+=" Optional ZIP was not created: "+self.zip_error
        if self.tracking_warning:message+=" ZIP was created; export history could not be recorded: "+self.tracking_warning
        summary="Report saved locally."
        if self.zip_error:summary+=" Optional ZIP failed; open More Status for details."
        elif self.tracking_warning:summary+=" Export history failed; open More Status for details."
        self.status.setProperty("footerSummary",summary)
        self._set_operation_status(message,error=False)
        self.accept()

    def _set_validation_status(self, text: str) -> None:
        self.status.setText(text)
        self.status.hide()
        self.validation_status.setText(text)
        self.validation_status.show()

    def _set_operation_status(self, text: str, *, error: bool) -> None:
        self.validation_status.hide()
        self.status.setObjectName("errorLabel" if error else "mutedLabel")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.setText(text)
        self.status.show()
        refresh_status_footer(self)


def _record_archive_exports(selected,result):
    errors=[]
    for item in selected:
        try:
            record_report_export(item.directory,package_id=result.archive_id,
                package_sha256=result.sha256,package_kind="bulk")
        except Exception as exc:errors.append(f"{item.report_id}: {exc}")
    return "\n".join(errors)


class FeedbackArchiveDialog(_FeedbackReadingDialog,FeedbackEnabledDialog):
    feedback_workflow = "Collected feedback archive"

    """Select local reports and create one verified, non-destructive archive."""

    def __init__(self, feedback_directory: str | Path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Export Collected Feedback")
        self.resize(900, 660)
        self.feedback_directory = Path(feedback_directory)
        self.archive_path: Path | None = None
        self.tracking_warning = ""
        self._reports,self._invalid=(),()
        self._reports_by_id={}
        self._discovery_started=False;self._discovery_loaded=False

        layout = QVBoxLayout(self)
        lead = QLabel(
            "Choose the reviewed reports to include in one shareable ZIP. "
            "Original report folders are preserved, and nothing is uploaded."
        )
        lead.setWordWrap(True)
        layout.addWidget(lead)

        selection_group = QGroupBox("Collected Feedback Reports")
        selection_layout = QVBoxLayout(selection_group)
        selection_actions = QHBoxLayout()
        self.select_all_button = QPushButton("Select All")
        self.clear_all_button = QPushButton("Clear All")
        self.select_all_button.clicked.connect(lambda: self._set_all(Qt.Checked))
        self.clear_all_button.clicked.connect(lambda: self._set_all(Qt.Unchecked))
        selection_actions.addWidget(self.select_all_button)
        selection_actions.addWidget(self.clear_all_button)
        selection_actions.addStretch(1)
        selection_layout.addLayout(selection_actions)
        self.report_list = QListWidget()
        self.report_list.setAccessibleName("Feedback reports selected for export")
        selection_layout.addWidget(self.report_list,1)
        self.discovery_note=QLabel("Report metadata loads when this review opens.")
        self.discovery_note.setWordWrap(True);selection_layout.addWidget(self.discovery_note)
        self.retry_button=QPushButton("Retry Loading Reports")
        self.retry_button.clicked.connect(self._load_reports);self.retry_button.hide()
        selection_actions.addWidget(self.retry_button)
        layout.addWidget(selection_group, 1)

        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setAccessibleName("Feedback archive selection manifest")
        self.preview.setMaximumHeight(150)
        layout.addWidget(self.preview)

        output_group = QGroupBox("Archive Destination")
        output_layout = QHBoxLayout(output_group)
        default_name = (
            "CollectiGen_Feedback_Archive_"
            f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        )
        self.destination = QLineEdit(
            str(self.feedback_directory / default_name)
        )
        self.choose_button = QPushButton("Choose File…")
        self.choose_button.clicked.connect(self._browse)
        output_layout.addWidget(self.destination, 1)
        output_layout.addWidget(self.choose_button)
        layout.addWidget(output_group)

        self.validation_status = QLabel("")
        self.validation_status.setWordWrap(True)
        self.validation_status.setObjectName("errorLabel")
        self.validation_status.setAccessibleName("Feedback archive validation")
        self.validation_status.hide()
        layout.addWidget(self.validation_status)
        self.status = QLabel("", self)
        self.status.setWordWrap(True)
        self.status.setObjectName("errorLabel")
        self.status.setAccessibleName("Feedback archive export status")
        bind_status_footer(self, self.status, title="Feedback archive")

        buttons = QDialogButtonBox()
        self.export_button = buttons.addButton(
            "Create Reviewed Archive", QDialogButtonBox.AcceptRole
        )
        self.cancel_button = buttons.addButton(QDialogButtonBox.Cancel)
        self.export_button.clicked.connect(self._export)
        self.cancel_button.clicked.connect(self.reject)
        self._add_report_help(buttons,"Review Feedback Archive","feedback-archive")
        layout.addWidget(buttons)
        self.report_list.itemChanged.connect(lambda _item: self._refresh())
        self._refresh()

    def showEvent(self,event):
        super().showEvent(event)
        if not self._discovery_started:
            self._discovery_started=True
            QTimer.singleShot(0,self._load_reports)

    def _request_feedback(self):
        if self._settle_report_reading():super()._request_feedback()

    def _set_report_editable(self,enabled):
        for widget in (self.report_list,self.select_all_button,self.clear_all_button,
                       self.destination,self.choose_button,self.retry_button):
            widget.setEnabled(enabled)
        self.export_button.setEnabled(not self._report_busy and
            (self._known_saved or self._discovery_loaded and bool(self._selected())))
        self.cancel_button.setEnabled(not self._report_busy)

    def _load_reports(self):
        if self._delivered or self._known_saved or self._report_busy:return
        if not self._settle_report_reading():
            self.retry_button.show();return
        self.retry_button.hide()
        self.status.hide();refresh_status_footer(self)
        try:
            found=self._report_work("Loading local feedback report metadata",
                lambda:discover_feedback_reports(self.feedback_directory))
        except BugReportError as exc:
            self.discovery_note.setText("Report metadata is unavailable. Restore access, then choose Retry Loading Reports.")
            self._set_operation_status("Report metadata could not be loaded. Restore access, then choose Retry Loading Reports.\n"+str(exc))
            self.retry_button.show();return
        self._reports,self._invalid=found
        self._reports_by_id={item.report_id:item for item in self._reports}
        self._discovery_loaded=True
        self.report_list.blockSignals(True)
        self.report_list.clear()
        for report in self._reports:
            label = BUG_REPORT_FEEDBACK_TYPES.get(
                report.feedback_type, report.feedback_type
            )
            item = QListWidgetItem(
                f"{report.report_id} • {label} • {report.summary}"
            )
            item.setData(Qt.UserRole, report.report_id)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(
                Qt.Unchecked if report.export_count else Qt.Checked
            )
            if report.export_count:
                item.setText(
                    f"{item.text()} • Previously exported {report.export_count} time(s)"
                )
            item.setToolTip(
                f"Created: {report.created_at or 'Unknown'}\n"
                f"Optional attachments: {report.attachment_count}\n"
                f"Previous exports: {report.export_count}"
            )
            item.setData(Qt.UserRole+1,item.text())
            self.report_list.addItem(item)
        self.report_list.blockSignals(False)
        self.discovery_note.setToolTip("\n".join(self._invalid))
        self._refresh()
        self._set_operation_status(
            "Review the selected reports and choose a new ZIP destination. Nothing is uploaded."
            if self._reports else "Choose Feedback to prepare a report, then close and reopen this review. No archive has been created.")

    def _selected(self) -> tuple[FeedbackReportSummary, ...]:
        selected: list[FeedbackReportSummary] = []
        for index in range(self.report_list.count()):
            item = self.report_list.item(index)
            if item.checkState() == Qt.Checked:
                selected.append(self._reports_by_id[str(item.data(Qt.UserRole))])
        return tuple(selected)

    def _set_all(self, state: Qt.CheckState) -> None:
        if self._report_busy or self._known_saved or not self._discovery_loaded:return
        for index in range(self.report_list.count()):
            self.report_list.item(index).setCheckState(state)
        self._refresh()

    def _refresh(self) -> None:
        selected = self._selected()
        blocked=self.report_list.blockSignals(True)
        try:
            for index in range(self.report_list.count()):
                item=self.report_list.item(index)
                scope="Included" if item.checkState()==Qt.Checked else "Excluded"
                item.setText(f"{scope} · {item.data(Qt.UserRole+1)}")
        finally:self.report_list.blockSignals(blocked)
        if self._discovery_loaded:
            message=f"{len(selected)} of {len(self._reports)} valid reports selected. Previously exported reports start unchecked."
            if not self._reports:message="No valid reports are available. Restore unreadable reports or choose Feedback to prepare one, then reopen this review."
            if self._invalid:message+=f" {counted_noun(len(self._invalid),'unreadable folder')} excluded."
            self.discovery_note.setText(message)
        manifest = {
            "selected_report_count": len(selected),
            "reports": [
                {
                    "report_id": item.report_id,
                    "feedback_type": item.feedback_type,
                    "optional_attachments": item.attachment_count,
                    "previous_exports": item.export_count,
                }
                for item in selected
            ],
            "excluded": [
                "unselected or unreadable report folders",
                "maintainer tracking.json files",
                "existing individual or bulk ZIP exports",
            ],
        }
        self.preview.setPlainText(
            json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True)
        )
        self.export_button.setEnabled(not self._report_busy and
            (self._known_saved or self._discovery_loaded and bool(selected)))

    def _browse(self) -> None:
        if self._known_saved or not self._settle_report_reading():return
        selected, _filter = QFileDialog.getSaveFileName(
            self,
            "Save Feedback Archive",
            self.destination.text().strip(),
            "ZIP archives (*.zip)",
        )
        if selected:
            path = Path(selected)
            if path.suffix.casefold() != ".zip":
                path = path.with_suffix(".zip")
            self.destination.setText(str(path))

    def _export(self) -> None:
        if self._known_saved:self.accept();return
        if self._delivered or not self._settle_report_reading():return
        selected=self._selected();destination=self.destination.text().strip()
        if not self._discovery_loaded or not selected:
            self._set_validation_status("Select at least one currently loaded report.");return
        if not destination:
            self._set_validation_status("Choose a new ZIP destination.");return
        self.status.hide();refresh_status_footer(self)
        try:
            result=self._report_work(f"Creating local archive from {counted_noun(len(selected),'reviewed report')}",
                lambda:export_feedback_archive([item.directory for item in selected],destination))
        except BugReportError as exc:
            self._set_operation_status("Archive creation could not be confirmed. This does not prove that no file exists; review the destination before deliberately retrying.\n"+str(exc))
            return
        self.archive_path=result.path;self._known_saved=True;self._set_report_editable(False)
        self.export_button.setText("Finish Saved Archive");self.cancel_button.setText("Close")
        self._set_operation_status("Archive saved locally. Recording export history;the archive will not be created again.")
        try:
            self.tracking_warning=self._report_work(f"Recording export history for {counted_noun(len(selected),'report')}",
                lambda:_record_archive_exports(selected,result))
        except Exception as exc:self.tracking_warning=str(exc)
        summary="Archive saved locally."
        message="Archive saved locally. Finish reading, then choose Finish Saved Archive or Close. Nothing is uploaded."
        if self.tracking_warning:
            summary+=" Export history failed; open More Status for details."
            message+=" Some reports could not record export history: "+self.tracking_warning
        self.status.setProperty("footerSummary",summary)
        self._set_operation_status(message)
        self.accept()

    def _set_validation_status(self, text: str) -> None:
        self.status.setText(text)
        self.status.hide()
        self.validation_status.setText(text)
        self.validation_status.show()

    def _set_operation_status(self, text: str) -> None:
        self.validation_status.hide()
        self.status.setText(text)
        self.status.show()
        refresh_status_footer(self)


class BugReportDialog(_FeedbackReadingDialog):
    """Shared report form used by Help and error/recovery surfaces."""

    def __init__(
        self,
        *,
        app_root: Path,
        context_provider: Callable[[bool], Mapping[str, Any]],
        settings_provider: Callable[[], Mapping[str, Any]],
        screenshot_provider: Callable[[], bytes],
        logs_dir: Path,
        parent=None,
        summary: str = "",
        current_context: str = "",
        feedback_type: str = "bug",
        origin_context: str = "",
        screenshot_subject: str = "Current Window",
        screenshot_attachment_name: str = "current_window.png",
    ):
        super().__init__(parent)
        self.setWindowTitle("Feedback Report")
        self.resize(820, 690)
        self.app_root = Path(app_root)
        self.context_provider = context_provider
        self.settings_provider = settings_provider
        self.screenshot_provider = screenshot_provider
        self.screenshot_attachment_name = screenshot_attachment_name
        self.logs_dir = Path(logs_dir)
        self.saved_directory: Path | None = None
        self.zip_path: Path | None = None
        self.zip_error = ""
        self.tracking_warning = ""
        self.duplicate_of_report_id = ""
        self.report_id = ""
        self.report_summary = ""
        self.report_text = ""

        layout = QVBoxLayout(self)
        lead = QLabel(
            "Describe the problem, then review the exact privacy manifest before "
            "saving. Reports stay local and are never uploaded automatically."
        )
        lead.setWordWrap(True)
        layout.addWidget(lead)
        if origin_context:
            origin = QLabel(f"Reporting from: {origin_context}")
            origin.setObjectName("mutedLabel")
            origin.setAccessibleName("Feedback origin")
            origin.setWordWrap(True)
            layout.addWidget(origin)

        form = QFormLayout()
        self.summary = QLineEdit(summary)
        self.summary.setMaxLength(MAX_REPORT_SUMMARY)
        self.summary.setAccessibleName("Feedback summary")
        self.summary.setToolTip(
            f"Up to {MAX_REPORT_SUMMARY} characters. A shorter, safe version is "
            "included in the report folder and ZIP names."
        )
        self.feedback_type = QComboBox()
        self.feedback_type.setAccessibleName("Feedback type")
        for value, label in BUG_REPORT_FEEDBACK_TYPES.items():
            self.feedback_type.addItem(label, value)
        if feedback_type:
            index = self.feedback_type.findData(feedback_type)
            if index >= 0:
                self.feedback_type.setCurrentIndex(index)
        self.current_context = QPlainTextEdit(current_context)
        self.desired_result = QPlainTextEdit()
        self.steps_or_example = QPlainTextEdit()
        for editor in (
            self.current_context,
            self.desired_result,
            self.steps_or_example,
        ):
            editor.setMaximumHeight(115)
        form.addRow(f"Summary ({MAX_REPORT_SUMMARY} characters max)", self.summary)
        form.addRow("Feedback type", self.feedback_type)
        self.current_context_label = QLabel()
        self.desired_result_label = QLabel()
        self.steps_or_example_label = QLabel()
        form.addRow(self.current_context_label, self.current_context)
        form.addRow(self.desired_result_label, self.desired_result)
        form.addRow(self.steps_or_example_label, self.steps_or_example)
        layout.addLayout(form)
        self.feedback_type.currentIndexChanged.connect(
            self._update_feedback_prompts
        )
        self._update_feedback_prompts()

        optional = QGroupBox("Optional Diagnostic Details")
        optional_layout = QVBoxLayout(optional)
        self.include_screenshot = QCheckBox(
            f"Include {screenshot_subject} Screenshot"
        )
        self.include_selected_image = QCheckBox("Include Selected Image Identity")
        self.include_settings = QCheckBox("Include Sanitized Settings")
        self.include_logs = QCheckBox("Include Sanitized Recent Logs")
        for checkbox in (
            self.include_screenshot,
            self.include_selected_image,
            self.include_settings,
            self.include_logs,
        ):
            optional_layout.addWidget(checkbox)
        optional_note = QLabel(
            "All optional details start excluded. A screenshot can contain visible "
            "image pixels or private text. Before public submission, inspect the exact "
            "screenshot and remove it unless every Questionable or Explicit image stays "
            "fully blurred; opening the image editor may reveal its preview. "
            "Selected image identity contains its filename and a one-way path fingerprint, "
            "never its image bytes or library path. "
            "You can remove or further redact every optional text attachment in the next step."
        )
        optional_note.setWordWrap(True)
        optional_note.setObjectName("mutedLabel")
        optional_layout.addWidget(optional_note)
        layout.addWidget(optional)

        self.validation_status = QLabel("")
        self.validation_status.setWordWrap(True)
        self.validation_status.setObjectName("errorLabel")
        self.validation_status.setAccessibleName("Feedback form validation")
        self.validation_status.hide()
        layout.addWidget(self.validation_status)
        self.status = QLabel("", self)
        self.status.setWordWrap(True)
        self.status.setObjectName("errorLabel")
        self.status.setAccessibleName("Feedback report outcome")
        bind_status_footer(self, self.status, title="Feedback report")
        buttons = QDialogButtonBox()
        self.review_button = buttons.addButton("Review and Save…", QDialogButtonBox.AcceptRole)
        self.cancel_button = buttons.addButton(QDialogButtonBox.Cancel)
        self.review_button.clicked.connect(self._review)
        self.cancel_button.clicked.connect(self.reject)
        self._add_report_help(buttons,"Prepare Local Feedback")
        layout.addWidget(buttons)

    def _update_feedback_prompts(self) -> None:
        feedback_type = str(self.feedback_type.currentData() or "bug")
        headings = BUG_REPORT_FIELD_HEADINGS.get(
            feedback_type, BUG_REPORT_FIELD_HEADINGS["bug"]
        )
        prompts = FEEDBACK_FIELD_PROMPTS.get(
            feedback_type, FEEDBACK_FIELD_PROMPTS["bug"]
        )
        fields = (
            (self.current_context_label, self.current_context),
            (self.desired_result_label, self.desired_result),
            (self.steps_or_example_label, self.steps_or_example),
        )
        for (label, editor), heading, prompt in zip(fields, headings, prompts):
            shown_heading = (
                f"{heading} (optional)"
                if editor is self.steps_or_example
                else heading
            )
            label.setText(shown_heading)
            editor.setAccessibleName(shown_heading)
            editor.setPlaceholderText(prompt)

    def _draft(self) -> BugReportDraft:
        return BugReportDraft(
            summary=self.summary.text(),
            current_context=self.current_context.toPlainText(),
            desired_result=self.desired_result.toPlainText(),
            steps_or_example=self.steps_or_example.toPlainText(),
            feedback_type=str(self.feedback_type.currentData() or ""),
        )

    def _attachment_snapshot(self):
        return {"settings":dict(self.settings_provider()) if self.include_settings.isChecked() else None,
                "screenshot":bytes(self.screenshot_provider() or b"") if self.include_screenshot.isChecked() else None,
                "logs":self.include_logs.isChecked()}

    def _optional_attachments(self,snapshot=None) -> tuple[BugReportAttachment, ...]:
        snapshot=self._attachment_snapshot() if snapshot is None else snapshot
        values: list[BugReportAttachment] = []
        if snapshot["settings"] is not None:
            payload = sanitized_settings(snapshot["settings"])
            values.append(
                BugReportAttachment(
                    "settings_sanitized.json",
                    "application/json",
                    (
                        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True)
                        + "\n"
                    ).encode("utf-8"),
                    "Allowlisted presentation and capability settings; paths, prompts, tags, and recent locations are excluded.",
                    editable_text=True,
                )
            )
        if snapshot["logs"]:
            logs = sanitized_log_excerpt(self.logs_dir, app_root=self.app_root)
            values.append(
                BugReportAttachment(
                    "recent_logs_sanitized.txt",
                    "text/plain",
                    logs.encode("utf-8"),
                    "Bounded recent logs with common account, email, and filesystem paths redacted.",
                    editable_text=True,
                )
            )
        if snapshot["screenshot"] is not None:
            screenshot = snapshot["screenshot"]
            if not screenshot:
                raise BugReportError("The current-window screenshot could not be captured.")
            values.append(
                BugReportAttachment(
                    self.screenshot_attachment_name,
                    "image/png",
                    screenshot,
                    "Current CollectiGen window; may contain visible images, unblurred "
                    "Questionable or Explicit content, or private text. Inspect this exact "
                    "screenshot before public submission.",
                    editable_text=False,
                )
            )
        return tuple(values)

    def _set_report_editable(self,enabled):
        for widget in (self.summary,self.feedback_type,self.current_context,self.desired_result,
                       self.steps_or_example,self.include_settings,self.include_logs,
                       self.include_screenshot,self.include_selected_image):widget.setEnabled(enabled)
        self.review_button.setEnabled(not self._report_busy);self.cancel_button.setEnabled(not self._report_busy)

    def _review(self) -> None:
        if self._known_saved:self.accept();return
        if self._delivered or not self._settle_report_reading():return
        try:
            # These adapters can query Qt; snapshot them on the GUI thread only
            # after reading consent. Filesystem sanitizing/preparation runs below.
            draft=self._draft();context=self.context_provider(self.include_selected_image.isChecked())
            snapshot=self._attachment_snapshot()
            prepared=self._report_work("Preparing the selected local feedback details",
                lambda:prepare_bug_report(draft,context,self._optional_attachments(snapshot)))
        except (BugReportError,OSError) as exc:
            self._set_validation_status(str(exc));return
        if not self._settle_report_reading():return
        self._opening_privacy=True
        try:
            privacy=BugReportPrivacyDialog(prepared,app_root=self.app_root,
                development_inbox=private_development_inbox(self.app_root),parent=self)
            self._active_privacy=privacy
            result=privacy.exec()
        finally:
            self._active_privacy=None;self._opening_privacy=False
        if result!=QDialog.Accepted or privacy.saved_directory is None:
            self._set_operation_status("No report was saved.");return
        for name in ("saved_directory","zip_path","zip_error","tracking_warning",
                     "duplicate_of_report_id","report_id","report_summary","report_text"):
            setattr(self,name,getattr(privacy,name))
        self._known_saved=True;self._set_report_editable(False)
        self.review_button.setText("Finish Saved Report");self.cancel_button.setText("Close")
        self._set_operation_status("Report saved locally. Finish reading before returning;the report will not be saved again.")
        self.accept()

    def _set_validation_status(self, text: str) -> None:
        self.status.setText(text)
        self.status.hide()
        self.validation_status.setText(text)
        self.validation_status.show()

    def _set_operation_status(self, text: str) -> None:
        self.validation_status.hide()
        self.status.setText(text)
        self.status.show()
        refresh_status_footer(self)
