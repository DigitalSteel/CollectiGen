from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QHeaderView, QHBoxLayout, QLabel, QPushButton,
    QProgressBar, QSizePolicy, QTextBrowser, QTextEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)

from core.ai_interrogation import configured_plain_language_backend
from core.library_storage import LibraryStorageInspector
from core.preferred_caption_preparation import PreferredCaptionPreparationService
from core.preparation_policy_impact import (
    PreparationImpactItem, PreparationPolicyImpact, PreparationPolicyImpactService,
)
from .components import bind_status_footer, bounded_window_size, compact_button, counted_noun, set_progress_bar
from .modal_feedback import FeedbackEnabledDialog
from .workers import CoordinatedCallTask


@dataclass(frozen=True)
class PreparationImpactContext:
    images: tuple[Path, ...]
    jobs: object
    service: object
    is_current: Callable[[], bool]
    owner: object = None


def _caption_configuration(settings):
    keys=(
        "plain_language_model", "ai_models_directory", "joycaption_prompt",
        "joycaption_max_new_tokens", "joycaption_min_new_tokens",
        "joycaption_num_beams", "joycaption_length_penalty", "joycaption_do_sample",
        "joycaption_temperature", "joycaption_top_k", "joycaption_top_p",
        "joycaption_repetition_penalty", "joycaption_no_repeat_ngram_size",
        "joycaption_gpu_index", "joycaption_quantization",
    )
    return tuple(getattr(settings,key,None) for key in keys)


def preparation_impact_context(page) -> PreparationImpactContext:
    """Freeze a contextual read without loading models or creating a journal."""
    images = tuple(dict.fromkeys(Path(p) for p in page.preparation_paths()))
    settings = copy.copy(page.settings)
    configuration = _caption_configuration(settings)
    ignored = tuple(settings.ignored_plain_language_sentences)
    dataset = getattr(page, "dataset", None)
    generation = getattr(page, "_dataset_scope_generation", None)
    root = getattr(page, "root", None)

    def current():
        return (
            not getattr(page, "_shutdown_requested", False)
            and getattr(page, "dataset", None) is dataset
            and getattr(page, "_dataset_scope_generation", None) == generation
            and getattr(page, "root", None) == root
            and tuple(dict.fromkeys(Path(p) for p in page.preparation_paths())) == images
            and _caption_configuration(page.settings) == configuration
            and tuple(page.settings.ignored_plain_language_sentences) == ignored
        )

    def availability(path):
        provider = getattr(dataset, "storage_availability", None)
        value = provider(path) if callable(provider) else None
        if value is not None and not value.ready_for_write:
            return f"{value.label}: {value.detail}"
        # Check local file-family state before any content read. This does not
        # hydrate placeholders or treat a cached library status as file proof.
        value = LibraryStorageInspector().inspect_image(path)
        if not value.ready_for_write:
            return f"{value.label}: {value.detail}"
        return ""

    identity_cache=[]

    def identity(_record):
        # Resolve only inside an explicitly requested Description assessment.
        # Evidence-only/Tag-only work stays usable with missing captioner setup.
        if not identity_cache:
            identity_cache.append(configured_plain_language_backend(settings).evidence_identity())
        return identity_cache[0]

    preferred = PreferredCaptionPreparationService(None, identity, ignored_plain_language=ignored)
    service = PreparationPolicyImpactService(preferred, availability=availability)
    return PreparationImpactContext(images, page.state.jobs, service, current, page)


class PreparationImpactDialog(FeedbackEnabledDialog):
    """Read-only current-evidence assessment; execution remains in Prepare."""

    feedback_workflow = "Preparation policy impact"
    PAGE_SIZE = 100
    LABELS = {
        "eligible": "Eligible now", "review": "Needs review",
        "unchanged": "Already current", "unavailable": "Unavailable",
        "not_assessed": "Not assessed",
    }

    def __init__(self, context, options, *, is_current=None, parent=None):
        super().__init__(parent)
        self.context = context
        self.options = options
        self.is_current = is_current or context.is_current
        self.report = None
        self._task = None
        self._closed = False
        self._impact_active = None
        self._impact_returns = []
        self._impact_pending_result = None
        self._impact_pending_readers = ()
        self._impact_reading_busy = False
        self._impact_intent_busy = False
        self._impact_finishing = False
        self._impact_original_view = False
        self._impact_original_report = None
        self._impact_owner = context.owner
        self._impact_notify = getattr(context.owner, "_notify_background_work_finished", None)
        self._impact_sources = self._source_refs()
        self._impact_images = tuple(context.images)
        self.page = 0
        if context.owner is not None:
            context.owner._preparation_impact_dialog=self
        self.setWindowTitle("Preparation Impact")
        self.resize(900, 650)
        layout = QVBoxLayout(self)
        self.heading = QLabel(f"Check preparation for {counted_noun(len(context.images), 'image')}")
        self.heading.setWordWrap(True)
        self.heading.setObjectName("sectionTitle")
        from .components import ContextHelpButton
        from .help_content import section_help
        title_row = QHBoxLayout()
        title_row.addWidget(self.heading, 1)
        self.help_button = ContextHelpButton(
            "Preparation Impact", section_help("preparation-impact"), self,
            learning_context="preparation-impact", focus_scope=self,
        )
        title_row.addWidget(self.help_button)
        layout.addLayout(title_row)
        note = QLabel(
            "These counts describe current Description evidence. New AI results "
            "are unknown until generated. Starting preparation checks the images again."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        self.steps_toggle=compact_button(QPushButton("Show Planned Steps"))
        self.steps_toggle.setCheckable(True)
        self.steps_toggle.setSizePolicy(QSizePolicy.Maximum,QSizePolicy.Fixed)
        self.steps = QLabel()
        self.steps.setWordWrap(True)
        self.steps.setTextFormat(Qt.PlainText)
        self.steps.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.steps.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Maximum)
        self.steps.hide()
        self.steps_toggle.toggled.connect(self._toggle_steps)
        self.status = QLabel("Checking current evidence…")
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.PlainText)
        self.status.setAccessibleName("Preparation impact status")
        layout.addWidget(self.status)
        self.original_details = QTextBrowser()
        self.original_details.setAccessibleName("Original assessment diagnostics, read-only")
        self.original_details.setMaximumHeight(130)
        self.original_details.hide()
        layout.addWidget(self.original_details)
        self.outcome_filter=QComboBox()
        self.outcome_filter.setAccessibleName("Filter current Description outcomes")
        self.outcome_filter.addItem("All Images", "")
        for key,label in self.LABELS.items():
            self.outcome_filter.addItem(label,key)
        self._impact_filter_index = self.outcome_filter.currentIndex()
        self.outcome_filter.currentIndexChanged.connect(self._filter_changed)
        controls = QHBoxLayout()
        controls.addWidget(self.outcome_filter, 1)
        controls.addWidget(self.steps_toggle)
        layout.addLayout(controls)
        layout.addWidget(self.steps)
        self._visible_items=()
        self.rows = QTreeWidget()
        self.rows.setHeaderLabels(("Image", "Current Description", "Reason"))
        self.rows.setRootIsDecorated(False)
        self.rows.setUniformRowHeights(True)
        self.rows.setAccessibleName("Exact preparation scope and current outcomes")
        header = self.rows.header()
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setStretchLastSection(True)
        self.rows.setColumnWidth(0, 210)
        self.rows.setColumnWidth(1, 145)
        layout.addWidget(self.rows, 1)
        self.selected_reason = QTextEdit()
        self.selected_reason.setAccessibleName("Selected image reason")
        self.selected_reason.setReadOnly(True)
        self.selected_reason.setTabChangesFocus(True)
        self.selected_reason.setMaximumHeight(96)
        self.selected_reason.hide()
        layout.addWidget(self.selected_reason)
        self.rows.currentItemChanged.connect(self._show_selected_reason)
        paging = QHBoxLayout()
        self.previous = QPushButton("Previous")
        self.next = QPushButton("Next")
        self.page_label = QLabel()
        self.page_label.setWordWrap(True)
        self.page_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.previous.clicked.connect(lambda: self._move(-1))
        self.next.clicked.connect(lambda: self._move(1))
        paging.addWidget(self.previous)
        paging.addWidget(self.next)
        paging.addWidget(self.page_label, 1)
        layout.addLayout(paging)
        self.progress = QProgressBar()
        layout.addWidget(self.progress)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.check_button = self.buttons.addButton("Check Current Evidence", QDialogButtonBox.ActionRole)
        self.check_button.clicked.connect(self._start)
        self.check_button.hide()
        self.review_button = self.buttons.addButton("Review Original Assessment", QDialogButtonBox.ActionRole)
        self.review_button.clicked.connect(self._review_original)
        self.review_button.hide()
        self.close_button = self.buttons.button(QDialogButtonBox.Close)
        self.close_button.setText("Cancel Check")
        self.buttons.rejected.connect(self.reject)
        bind_status_footer(self, self.progress)
        layout.addWidget(self.buttons)
        # Enter in this read-only child never submits the parent operation.
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
            button.setDefault(False)
        self.close_button.setFocus()
        self._render()
        for control in (self.outcome_filter, self.steps_toggle, self.previous, self.next):
            control.installEventFilter(self)
        QTimer.singleShot(0, self._start)

    def showEvent(self, event):
        super().showEvent(event)
        if screen := self.screen():
            self.resize(bounded_window_size(screen.availableGeometry(), QSize(900, 650)))

    def _start(self):
        if (self._closed or self._task is not None or self._impact_intent_busy
                or self._impact_reading_busy or self._impact_finishing):
            return
        self._impact_intent_busy = True
        try:
            if not self._finish_reading():
                self.check_button.show()
                return
            if not self._source_current():
                self._failed("The scope or configuration changed. Close and reopen Prepare Images.")
                return
            self._reset_original_view()
            context, options, service, jobs, owner, predicate = self._impact_sources
            preview = service.preview
            row = {"sources": self._impact_sources, "images": self._impact_images,
                   "returned": {}, "cancel_attempted": False, "cancel": jobs.cancel,
                   "start_error": "", "terminal": "", "outer_error": "", "presentation_error": ""}

            def work(job):
                try:
                    value = preview(
                        row["images"], options, progress=job.update,
                        should_cancel=lambda: not job.checkpoint(),
                    )
                    row["returned"]["value"] = value
                    return value
                except Exception as exc:
                    row["returned"]["error"] = str(exc)
                    raise

            task = CoordinatedCallTask(
                jobs, "Checking preparation impact", work, resource="io",
            )
            row["task"] = task
            self._impact_active = row
            self._task = task
            self.report = None
            self._visible_items = ()
            self.steps.clear()
            self._render()
            self.check_button.hide()
            self.progress.show()
            self.close_button.setText("Cancel Check")
            self.status.setText("Checking current evidence. This does not prepare or change images.")
            set_progress_bar(self.progress, unknown_text="Checking current evidence…")
            task.signals.progress.connect(lambda *args: self._progress(*args) if self._task is task else None)
            task.signals.complete.connect(lambda _value: self._impact_terminal(task, "complete"))
            task.signals.failed.connect(lambda error: self._impact_terminal(task, "failed", error))
            task.signals.cancelled.connect(lambda: self._impact_terminal(task, "cancelled"))
            try:
                task.start()
            except Exception as exc:
                row["start_error"] = str(exc)
                if self._task is task:
                    self.status.setText("Check startup is unconfirmed. Keep this window open until the original task settles. " + str(exc)[:500])
        except Exception as exc:
            # Construction failed before any task was submitted. An existing
            # task, if any, must never be fabricated as finished here.
            if self._task is None:
                self._failed("The check could not be constructed. " + str(exc)[:500])
        finally:
            self._impact_intent_busy = False
            self._sync_review_action()

    def _source_refs(self):
        return (self.context, self.options, self.context.service, self.context.jobs,
                self.context.owner, self.is_current)

    def _source_current(self):
        try:
            def unchanged():
                return (all(a is b for a, b in zip(self._impact_sources, self._source_refs()))
                        and tuple(self.context.images) == self._impact_images)
            return unchanged() and bool(self._impact_sources[-1]()) and unchanged()
        except Exception:
            return False

    @staticmethod
    def _checked_report(value, images):
        if (type(value) is not PreparationPolicyImpact or type(value.images) is not tuple
                or value.images != images or type(value.steps) is not tuple
                or any(type(step) is not str for step in value.steps)
                or type(value.items) is not tuple or type(value.cancelled) is not bool):
            raise ValueError("The original assessment did not return a valid exact-scope report.")
        if value.cancelled:
            if value.items:
                raise ValueError("A cancelled assessment cannot present partial counts as complete.")
            return value
        if len(value.items) != len(images):
            raise ValueError("The original assessment did not cover every image in scope.")
        if any(type(item) is not PreparationImpactItem or not isinstance(item.image, Path)
               or item.status not in PreparationImpactDialog.LABELS or type(item.detail) is not str
               for item in value.items) or tuple(item.image for item in value.items) != images:
            raise ValueError("The original assessment contains invalid or mismatched image outcomes.")
        return value

    def _impact_terminal(self, task, terminal, error=""):
        row = self._impact_active
        if row is None or row["task"] is not task or self._task is not task or self._impact_finishing:
            return
        self._impact_finishing = True
        row["terminal"] = terminal
        row["outer_error"] = str(error)
        self._impact_returns.append(row)
        self._impact_active = None
        self._task = None
        try:
            try:
                if "value" in row["returned"]:
                    row["checked_report"] = self._checked_report(row["returned"]["value"], row["images"])
                if terminal != "complete" or "error" in row["returned"] or "checked_report" not in row:
                    raise ValueError(row["returned"].get("error") or error or
                                     ("Check cancelled. Nothing changed." if terminal == "cancelled" else
                                      "No captured complete assessment is available."))
                if self._impact_reading_busy or not self._source_current():
                    raise ValueError("The scope or configuration changed. The original assessment was retained, not adopted.")
                self._ready(row["checked_report"])
                row["presented"] = self.report is row["checked_report"]
            except Exception as exc:
                row["presentation_error"] = str(exc)
                try:
                    self._failed(str(exc))
                except Exception as display_error:
                    row["display_error"] = str(display_error)
                    self.report = None
                    self._visible_items = ()
                    self.status.setText("The original assessment is retained, but its display failed. Back to Options is available.")
        finally:
            self._impact_finishing = False
            pending = self._impact_pending_result
            self._impact_pending_result = None
            if pending is not None:
                # A reader opened after Close is a new decision, never an
                # invitation to replay the earlier completion request.
                if self._impact_intent_busy:
                    self._impact_pending_result = pending
                else:
                    self._settle_return(pending)
            if not self._closed:
                self._notify_owner()
                self._sync_review_action()

    def _settle_return(self, result):
        new_reader = any(c not in self._impact_pending_readers for c in self._reading_windows())
        self._impact_pending_readers = ()
        if self._readers() or new_reader or self._impact_reading_busy:
            self.status.setText("The check settled. Finish independent reading, then choose Back to Options again.")
        else:
            self.done(result)

    def _progress(self, current, total, detail):
        if not self._closed:
            set_progress_bar(self.progress, current, total, detail=detail)

    def _toggle_steps(self, checked):
        if not self._view_intent():
            self.steps_toggle.blockSignals(True)
            self.steps_toggle.setChecked(not checked)
            self.steps_toggle.blockSignals(False)
            return
        self.steps.setVisible(checked)
        self.steps_toggle.setText("Hide Planned Steps" if checked else "Show Planned Steps")

    def _ready(self, report):
        if self._closed:
            return
        self._task = None
        if not self._impact_finishing:
            self._notify_owner()
        if not self._source_current() or tuple(report.images) != self._impact_images:
            self._failed("The scope or configuration changed. This result was discarded.")
            return
        if report.cancelled:
            self._failed("Check cancelled. Nothing changed.")
            return
        self._reset_original_view()
        self.report = report
        self.steps.setText("\n".join(report.steps))
        self.status.setText("Current Descriptions: " + " • ".join(
            f"{label}: {report.count(key):,}" for key, label in self.LABELS.items()
            if report.count(key)
        ))
        self.progress.hide()
        self.close_button.setText("Back to Options")
        self._filter_changed()

    def _failed(self, message):
        if self._closed:
            return
        self._task = None
        if not self._impact_finishing:
            self._notify_owner()
        self.report = None
        self._reset_original_view()
        self._visible_items=()
        self.steps.clear()
        self.status.setText(str(message))
        self.progress.hide()
        self.close_button.setText("Back to Options")
        self.check_button.setVisible(self._source_current())
        self._render()

    def _move(self, delta):
        if not self._view_intent():
            return
        self.page += delta
        self._render()

    def _filter_changed(self):
        if not self._impact_finishing and not self._view_intent():
            self.outcome_filter.blockSignals(True)
            self.outcome_filter.setCurrentIndex(self._impact_filter_index)
            self.outcome_filter.blockSignals(False)
            return
        self._impact_filter_index = self.outcome_filter.currentIndex()
        self._apply_filter()

    def _apply_filter(self):
        status=self.outcome_filter.currentData()
        report = self._impact_original_report if self._impact_original_view else self.report
        items=report.items if report is not None else ()
        self._visible_items=tuple(item for item in items if not status or item.status==status)
        self.page=0
        self._render()

    def _render(self):
        items = self._visible_items
        pages = max(1, (len(items) + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        self.page = max(0, min(self.page, pages - 1))
        start = self.page * self.PAGE_SIZE
        self.rows.clear()
        for item in items[start:start + self.PAGE_SIZE]:
            row = QTreeWidgetItem((item.image.name, self.LABELS[item.status], item.detail))
            row.setToolTip(0, str(item.image))
            row.setData(0, Qt.UserRole, str(item.image))
            row.setToolTip(2, item.detail)
            self.rows.addTopLevelItem(row)
        self.previous.setEnabled(self.page > 0)
        self.next.setEnabled(self.page + 1 < pages)
        self.previous.setVisible(pages > 1)
        self.next.setVisible(pages > 1)
        report = self._impact_original_report if self._impact_original_view else self.report
        self.page_label.setVisible(report is not None)
        if report is not None:
            scope = counted_noun(len(report.images), "image")
            matches = counted_noun(len(items), "match", "matches")
            if pages > 1:
                end = min(start + self.PAGE_SIZE, len(items))
                span = f"{start + 1:,}–{end:,}" if end > start + 1 else f"{end:,}"
                matches = f"{span} of {matches}"
            self.page_label.setText(f"{matches} • {scope} in scope")

    def _show_selected_reason(self, item, _previous):
        self.selected_reason.setPlainText(item.text(2) if item is not None else "")
        self.selected_reason.setVisible(item is not None)

    def _reading_windows(self):
        from shiboken6 import isValid
        return tuple(c for c in self.findChildren(QDialog) if isValid(c)
                     and (c.property("collectigenLearningLibraryOwner")
                          or c.property("collectigenLearningSearchOwner")))

    def _readers(self):
        return tuple(c for c in self._reading_windows() if c.isVisible())

    def _finish_reading(self):
        if self._impact_reading_busy:
            return False
        from .learning_help_search import close_learning_libraries
        before = self._reading_windows()
        self._impact_reading_busy = True
        try:
            try:
                ready = bool(close_learning_libraries(self)) and not any(c not in before for c in self._reading_windows())
            except Exception:
                ready = False
        finally:
            self._impact_reading_busy = False
        if not ready:
            self._impact_pending_result = None
            self._impact_pending_readers = ()
            self.status.setText("Finish or save independent reading, then choose the action again. Closing a reader will not replay it.")
        return ready

    def _view_intent(self, *, original=False):
        if self._closed or self._impact_reading_busy or self._impact_intent_busy:
            return False
        before = self._source_refs()
        if not self._finish_reading():
            return False
        if not all(a is b for a, b in zip(before, self._source_refs())):
            self.status.setText("The source changed during reading. Choose Back to Options and reopen the current review.")
            return False
        if not (original or self._impact_original_view) and not self._source_current():
            self._failed("The scope or configuration changed. The original assessment was retained; reopen Prepare Images for current counts.")
            return False
        return True

    def _sync_review_action(self):
        if self._closed:
            return
        self.review_button.setVisible(bool(self._impact_returns))
        self.review_button.setEnabled(bool(self._impact_returns) and self._task is None
            and not self._impact_finishing and not self._impact_reading_busy and not self._impact_intent_busy)
        primary = self._task is None and self.close_button.text() == "Back to Options"
        if bool(self.close_button.property("primary")) != primary:
            self.close_button.setProperty("primary", primary)
            self.close_button.style().unpolish(self.close_button)
            self.close_button.style().polish(self.close_button)

    def _reset_original_view(self):
        self._impact_original_view = False
        self._impact_original_report = None
        self.original_details.clear()
        self.original_details.hide()
        self.heading.setText(f"Check preparation for {counted_noun(len(self._impact_images), 'image')}")

    def _review_original(self):
        if (not self._impact_returns or self._task is not None or self._impact_finishing
                or self._closed or self._impact_intent_busy or self._impact_reading_busy):
            return
        row = self._impact_returns[-1]
        if not self._view_intent(original=True):
            return
        if self._task is not None or not self._impact_returns or self._impact_returns[-1] is not row:
            self.status.setText("The assessment changed during reading. Choose Review Original Assessment again.")
            return
        self._impact_intent_busy = True
        try:
            self._show_original(row)
            row["inspection_presented"] = True
        except Exception as exc:
            row["inspection_error"] = str(exc)
            row["inspection_presented"] = False
            self.report = None
            self._impact_original_view = False
            self._impact_original_report = None
            self._visible_items = ()
            self.rows.clear()
            self.steps.clear()
            self.original_details.hide()
            self.status.setText("Original evidence is retained, but its review could not be displayed. Back to Options remains available.")
        finally:
            self._impact_intent_busy = False
            self._sync_review_action()

    def _show_original(self, row):
        # Render captured facts only. Never call preview, an old callback or
        # the parent operation in order to inspect a retained assessment.
        report = row.get("checked_report")
        self.report = None
        self._impact_original_view = True
        self._impact_original_report = report if report is not None and not report.cancelled else None
        self.heading.setText(f"Original assessment for {counted_noun(len(row['images']), 'image')}")
        lines = ["Original assessment — read-only", "Viewing this evidence does not repeat a check or start preparation.",
                 "Original task outcome: " + row["terminal"]]
        if self._impact_original_report is None:
            lines.append("No complete checked image counts are available; this diagnostic is not a completed assessment.")
        else:
            counts = " • ".join(f"{label}: {report.count(key):,}" for key, label in self.LABELS.items() if report.count(key))
            lines.append("Original current-evidence counts: " + (counts or "No images in the original scope."))
        diagnostics = [row["returned"].get("error", "")]
        diagnostics.extend(str(row.get(key, "")) for key in
                ("start_error", "outer_error", "presentation_error", "display_error", "close_display_error", "inspection_error"))
        for detail in dict.fromkeys(diagnostics):
            if detail: lines.append(detail)
        self.original_details.setPlainText("\n".join(lines))
        self.original_details.show()
        self.steps.setText("\n".join(report.steps) if report is not None else "")
        self._apply_filter()
        self.progress.hide()
        self.close_button.setText("Back to Options")
        self.check_button.setVisible(self._source_current())
        self.status.setText("Original evidence is shown, not current counts for a changed scope. Choose Check Current Evidence if available, or Back to Options.")

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick, QEvent.KeyPress, QEvent.Wheel):
            if self._readers():
                self._finish_reading()
                event.accept()
                return True
        return super().eventFilter(watched, event)

    def accept(self):
        self.done(QDialog.Accepted)

    def reject(self):
        self.done(QDialog.Rejected)

    def closeEvent(self, event):
        event.ignore()
        self.reject()

    def done(self, result):
        if self._closed or self._impact_reading_busy or self._impact_intent_busy or self._impact_finishing:
            return
        before = self._source_refs()
        self._impact_intent_busy = True
        try:
            if not self._finish_reading():
                return
            if not all(a is b for a, b in zip(before, self._source_refs())):
                self._impact_pending_result = None
                self.status.setText("The source changed during reading. The earlier return request was abandoned; choose Back to Options again.")
                return
            if self._task is not None:
                self._impact_pending_result = result
                self._impact_pending_readers = self._reading_windows()
                row = self._impact_active
                if row is not None and not row["cancel_attempted"] and self._task.job_id:
                    row["cancel_attempted"] = True
                    try:
                        row["cancel"](self._task.job_id)
                    except Exception as exc:
                        row["cancel_error"] = str(exc)
                        self.status.setText("The stop request failed. The original check remains owned. " + str(exc)[:500])
                        return
                self.status.setText("Stopping the check at its next safe boundary. Keep this window open until it settles.")
                return
        finally:
            self._impact_intent_busy = False
            if self._task is None and self._impact_pending_result is not None:
                pending = self._impact_pending_result
                self._impact_pending_result = None
                self._settle_return(pending)
        self._closed = True
        self.report=None
        self._visible_items=()
        try:
            self.rows.clear()
        except Exception as exc:
            if self._impact_returns:
                self._impact_returns[-1]["close_display_error"] = str(exc)
        owner=self._impact_owner
        if owner is not None and getattr(owner,"_preparation_impact_dialog",None) is self:
            owner._preparation_impact_dialog=None
        self._notify_owner()
        super().done(result)

    def _notify_owner(self):
        notify=self._impact_notify
        if callable(notify):
            QTimer.singleShot(0,notify)
