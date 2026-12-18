from __future__ import annotations

from pathlib import Path
from dataclasses import dataclass

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QPushButton,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)

from core.model_resource_registry import ModelResourceRegistry, ResourceRecoveryRequired, inspect_model_resource
from .modal_feedback import FeedbackEnabledDialog
from .components import bind_status_footer
from .workers import CoordinatedCallTask


@dataclass(frozen=True)
class _RecoveryNeeded:
    message: str


class ModelFamilySelector(QComboBox):
    """Canonical family choices, with explicit unknown/custom declarations."""
    textChanged = Signal(str)

    def __init__(self, value="", parent=None):
        super().__init__(parent)
        from core.model_organization import family_options
        self.addItem("Choose Model Family…", "")
        for family in dict.fromkeys((*family_options("Images"), *family_options("Video"))):
            self.addItem(family, family)
        self.addItem("Unknown / not identified", "Unknown")
        self.addItem("Custom family… (advanced)", "__custom__")
        self._last_family = ""
        self.currentIndexChanged.connect(self._changed)
        self.activated.connect(self._custom)
        self.setText(value)
        self.setToolTip("The base model type, such as Anima or SDXL. Your declaration does not verify architecture or adapter compatibility.")

    def text(self):
        value = self.currentData()
        return "" if value in (None, "__custom__") else str(value)

    def setText(self, value):
        value = str(value).strip()
        index = self.findData(value)
        if index < 0:
            self.addItem(value + " (custom)", value)
            index = self.count() - 1
        self.setCurrentIndex(index)

    def clear(self):
        self.setText("")

    def _changed(self, _):
        if self.currentData() != "__custom__": self._last_family = self.text()
        self.textChanged.emit(self.text())

    def _custom(self, _):
        if self.currentData() != "__custom__": return
        value, accepted = QInputDialog.getText(self, "Custom Model Family",
            "Enter a known family name (up to 160 characters). This remains your unverified declaration.")
        self.setText(value if accepted and value.strip() and len(value) <= 160 else self._last_family)


class ModelResourceDialog(FeedbackEnabledDialog):
    """Explicit model registration/selection through shared IO coordination."""
    feedback_workflow = "Training base model selection"
    PAGE_SIZE = 100

    def __init__(self, registry: ModelResourceRegistry, jobs, family: str, parent=None):
        super().__init__(parent)
        self.registry, self.jobs = registry, jobs
        self.selected_resource_id = ""
        self._task = None
        self._closing = False
        self._inspection = None
        self._snapshot_token = ""
        self._rows = []
        self._page = 0
        self.setWindowTitle("Choose Local Base Model")
        self.resize(820, 610)
        layout = QVBoxLayout(self)
        intro = QLabel("Choose an exact local model for this training plan.")
        intro.setObjectName("sectionTitle")
        layout.addWidget(intro)
        explanation = QLabel("CollectiGen reads the selected file to verify its SHA-256 identity and tensor container. It does not load the model. Family and trainer compatibility remain separate checks.")
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        row = QHBoxLayout()
        self.inspect_button = QPushButton("Inspect File…")
        self.inspect_button.clicked.connect(self._choose_file)
        row.addWidget(self.inspect_button)
        row.addWidget(QLabel("Model Family"))
        self.family = ModelFamilySelector(family)
        self.family.setAccessibleName("Model Family")
        row.addWidget(self.family, 1)
        self.reload_button = QPushButton("Reload")
        self.reload_button.clicked.connect(self._load)
        row.addWidget(self.reload_button)
        layout.addLayout(row)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search registered models by name, family or exact hash")
        self.search.setAccessibleName("Search registered models")
        self.search.textChanged.connect(self._filter_changed)
        self.search.returnPressed.connect(self._filter_changed)
        layout.addWidget(self.search)
        self.count = QLabel("No registered model results yet.")
        layout.addWidget(self.count)
        self.models = QTreeWidget()
        self.models.setHeaderLabels(["Registered Model", "Declared Family", "Locations"])
        self.models.setRootIsDecorated(False)
        self.models.setColumnWidth(0, 340)
        self.models.setColumnWidth(1, 200)
        self.models.itemSelectionChanged.connect(self._selection_changed)
        layout.addWidget(self.models, 1)
        pages = QHBoxLayout()
        self.previous = QPushButton("Previous")
        self.next = QPushButton("Next")
        self.previous.clicked.connect(lambda: self._change_page(-1))
        self.next.clicked.connect(lambda: self._change_page(1))
        pages.addWidget(self.previous)
        pages.addWidget(self.next)
        pages.addStretch(1)
        layout.addLayout(pages)
        self.detail = QLabel("No selected model. Inspect a file or choose a registered entry.")
        self.detail.setWordWrap(True)
        self.detail.setTextFormat(Qt.PlainText)
        self.detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.detail)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.PlainText)
        layout.addWidget(self.status)
        bind_status_footer(self,self.status,title="Model registry")
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.use_button = QPushButton("Verify and Use Model")
        self.use_button.setProperty("primary", True)
        self.use_button.setAutoDefault(False)
        self.use_button.clicked.connect(self._use)
        buttons.addButton(self.use_button, QDialogButtonBox.ActionRole)
        self.recover_button = QPushButton("Recover Registry")
        self.recover_button.setAutoDefault(False)
        self.recover_button.clicked.connect(self._recover)
        buttons.addButton(self.recover_button, QDialogButtonBox.ActionRole)
        self.recover_button.hide()
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.family.textChanged.connect(self._update_actions)
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
        self._update_actions()
        QTimer.singleShot(0, self._load)

    def _run(self, name, callable_, complete, *, unit="items", acknowledge=None):
        if self._closing or getattr(self, "_model_result_delivered", False) or self._task is not None:
            return
        retained = []
        def run(job):
            try:
                result = callable_(job)
            except ResourceRecoveryRequired as exc:
                return _RecoveryNeeded(str(exc))
            if acknowledge is not None:
                retained.append(result)
            return result
        task = CoordinatedCallTask(self.jobs, name, run, resource="io")
        if acknowledge is not None:
            task._registration_return = retained
            task._registration_acknowledge = acknowledge
        self._task = task
        self.status.setText(name)
        from .job_progress import bind_job_progress
        binding = bind_job_progress(self, task, title=name, unit=unit, cancel_button=getattr(self, "cancel_work_button", None))
        task.signals.complete.connect(lambda result: self._finish(task, complete, result))
        task.signals.failed.connect(lambda error: self._finish(task, self._failed, error))
        task.signals.cancelled.connect(lambda: self._finish(task, self._failed, "Stopped at a safe boundary. Reload to see any completed registration."))
        self._update_actions()
        try:
            task.start()
        except Exception as exc:
            binding.finish(task)
            task.cancel()
            self._finish(task, self._failed, f"Could not start work: {exc}. Retry when background capacity is available.")

    def _finish(self, task, complete, result):
        if self._task is not task:
            return
        self._task = None
        returned = getattr(task, "_registration_return", ())
        acknowledgement_error = ""
        if returned:
            # The coordinator may report cancellation after the callable returned.
            # Keep the exact outcome even if its data-only projection fails.
            self._registration_outcome = {"result": returned[0], "error": ""}
            try:
                task._registration_acknowledge(returned[0])
            except Exception as exc:
                acknowledgement_error = f"Registration returned, but its acknowledgement needs review: {exc}. Reload before retrying."
                self._registration_outcome["error"] = acknowledgement_error
        if self._closing:
            super().done(QDialog.Rejected)
            return
        if acknowledgement_error:
            self._failed(acknowledgement_error)
            self._update_actions()
            return
        if isinstance(result, _RecoveryNeeded):
            self._failed(result.message)
            self.recover_button.show()
        else:
            complete(result)
        self._update_actions()

    @staticmethod
    def _progress(job):
        def progress(done, total, label):
            # Qt's integer signals are signed 32-bit; model files often exceed
            # that range in bytes. Publish bounded MiB progress instead.
            units = max(1, (total + 2**20 - 1) // 2**20)
            job.update(units if done == total else done // 2**20, units, label)
        return progress

    def _load(self):
        if self._closing or self._task is not None:
            return
        self._inspection = None
        self.models.clear()
        self.detail.setText("No selected model.")
        def read(job):
            snapshot, token = self.registry.snapshot()
            rows = []
            for resource_id, record in snapshot["resources"].items():
                if job.cancel_requested:
                    raise InterruptedError("Reading registered models was cancelled.")
                declarations = [d for d in record["declarations"] if d.get("role") == "checkpoint"]
                if not declarations:
                    continue
                name = Path(record["locations"][0]["path"]).name if record["locations"] else resource_id
                families = ", ".join(sorted({d["family"] for d in declarations}))
                rows.append((name, families, len(record["locations"]), resource_id, f"{name} {families} {resource_id}".casefold()))
            rows.sort(key=lambda row: (row[0].casefold(), row[3]))
            return rows, token
        self._run("Reading registered model identities", read, self._loaded)

    def _loaded(self, result):
        self._reviewed_base_return = None
        self._rows, self._snapshot_token = result
        self._page = 0
        self.recover_button.hide()
        self.status.setText("Registered identities are cached. Use verifies the exact local bytes again.")
        self._render()

    def _filter_changed(self):
        self._page = 0
        self._render()

    def _change_page(self, delta):
        self._page = max(0, self._page + delta)
        self._render()

    def _render(self):
        query = self.search.text().strip().casefold()
        rows = [row for row in self._rows if not query or query in row[4]]
        self._filtered_count = len(rows)
        self._page = min(self._page, max(0, (len(rows) - 1) // self.PAGE_SIZE))
        start = self._page * self.PAGE_SIZE
        self.models.clear()
        for name, family, count, resource_id, _search_text in rows[start:start + self.PAGE_SIZE]:
            item = QTreeWidgetItem([name, family, str(count)])
            item.setData(0, Qt.UserRole, resource_id)
            item.setToolTip(0, resource_id)
            self.models.addTopLevelItem(item)
        self.count.setText(f"{len(rows):,} registered base model(s) · Showing {min(start + 1, len(rows)):,}–{min(start + self.PAGE_SIZE, len(rows)):,}")
        self.previous.setEnabled(self._page > 0 and self._task is None)
        self.next.setEnabled(start + self.PAGE_SIZE < len(rows) and self._task is None)
        self._update_actions()

    def _selection_changed(self):
        self._inspection = None
        item = self.models.currentItem()
        self.detail.setText(str(item.data(0, Qt.UserRole)) + "\nStored identity; local availability will be rechecked." if item else "No selected model.")
        self._update_actions()

    def _choose_file(self):
        filename, _ = QFileDialog.getOpenFileName(self, "Inspect Local Base Model", "", "Safe tensor model (*.safetensors)")
        if filename:
            self.inspect_path(filename)

    def inspect_path(self, filename):
        self.models.clearSelection()
        self.models.setCurrentItem(None)
        self._inspection = None
        self.detail.setText("Inspecting the selected file; no model has been registered.")
        def inspect(job):
            _, token = self.registry.snapshot()
            result = inspect_model_resource(filename, progress=self._progress(job), should_cancel=lambda: job.cancel_requested)
            return result, token
        self._run("Inspecting selected model", inspect, self._inspected, unit="MiB")

    def _inspected(self, result):
        self._reviewed_base_return = None
        self._inspection, self._snapshot_token = result
        item = self._inspection
        self.detail.setText(f"{item.path.name}\n{item.resource_id}\n{item.size:,} bytes · {item.container['tensor_count']:,} tensor(s) · Container verified\nRegistering stores this local location and your declared family. It does not change the model or prove compatibility.")
        self.status.setText("Ready to register this identity and use it in the training plan.")

    def _use(self):
        if getattr(self, "_reviewed_base_return", None) is not None:
            self._return_reviewed_base()
            return
        if not self._settle_reading(): return
        inspection = self._inspection
        family = self.family.text().strip()
        token = self._snapshot_token
        item = self.models.currentItem()
        resource_id = item.data(0, Qt.UserRole) if item else ""
        verified = []
        def apply(job):
            progress, cancel = self._progress(job), lambda: job.cancel_requested
            if inspection is not None:
                identity = self.registry.register(inspection, role="checkpoint", family=family,
                    expected_registry=token, progress=progress, should_cancel=cancel)
                verified.append(inspection)
                return identity
            result = self.registry.resolve(resource_id, role="checkpoint", family=family, progress=progress, should_cancel=cancel)
            if result.status != "identity_verified":
                raise RuntimeError(result.reason)
            verified.append(result.inspection)
            return result.resource_id
        self._run("Verifying selected base model", apply,
            lambda identity: self._used(identity, verified[0] if verified else None), unit="MiB")

    def _used(self, resource_id, verified=None):
        # Retain the completed result even when reading refuses its return.
        item = self.models.currentItem()
        self._reviewed_base_return = (resource_id, verified, self._inspection,
            self.family.text(), item.data(0, Qt.UserRole) if item else "", None)
        try: revision = self.registry.snapshot()[1]
        except (OSError, ValueError, RuntimeError) as exc:
            self.status.setText(f"Verified result retained, but the registry needs review: {exc}. Reload before returning; nothing was accepted.")
            return
        self._reviewed_base_return = (*self._reviewed_base_return[:-1], revision)
        self._return_reviewed_base()

    def _return_reviewed_base(self):
        reviewed = self._reviewed_base_return
        def current():
            identity, verified, inspection, family, selection, token = reviewed
            item = self.models.currentItem()
            snapshot, revision = self.registry.snapshot()
            if (self._inspection is not inspection or self.family.text() != family
                    or (item.data(0, Qt.UserRole) if item else "") != selection
                    or revision != token or identity not in snapshot["resources"]):
                raise ValueError("The verified model choice changed. Inspect or reload before choosing again")
            if verified is not None:
                from core.model_resource_registry import _current
                _current(verified)
        self._return_model_choice({"selected_resource_id": reviewed[0]}, current)

    def _return_model_choice(self, fields, current):
        if self._closing or getattr(self, "_model_result_delivered", False): return
        if not self._settle_reading():
            self.status.setText("Finish reading, then choose the same action again. Nothing was accepted or restarted.")
            return
        if self._closing or getattr(self, "_model_result_delivered", False): return
        self._pending_model_return = (dict(fields), current)
        self.accept()

    def _finish_model_accept(self):
        if self._closing or self._task is not None or getattr(self, "_model_result_delivered", False): return
        if not self._settle_reading(): return
        if self._closing or self._task is not None or getattr(self, "_model_result_delivered", False): return
        fields, current = getattr(self, "_pending_model_return", None) or ({}, lambda: None)
        try:
            current()
        except (OSError, ValueError, RuntimeError) as exc:
            self._pending_model_return = None
            self.status.setText(f"Return held: {exc}. Reload or review the current choice before returning again.")
            return
        self._pending_model_return = None
        self._model_result_delivered = True
        for name, value in fields.items(): setattr(self, name, value)
        # All veto-capable guards have passed. Consumers read fields synchronously
        # from Accepted/finished, so publish immediately before this single signal.
        QDialog.done(self, QDialog.Accepted)

    def accept(self):
        if self._task is not None:
            if not self._settle_reading(): return
            self.status.setText("Model work is still in progress. Stop it or wait before using this choice.")
            return
        self._finish_model_accept()

    def _recover(self):
        self._run("Recovering model registry", lambda _job: self.registry.recover(), lambda _: self._load())

    def _failed(self, message):
        self._inspection = None
        self.models.clearSelection()
        self.models.setCurrentItem(None)
        self.detail.setText("No verified model is selected.")
        self.status.setText(str(message) + " Reload the registry or use Inspect File… to choose an available copy.")
        self.recover_button.hide()

    def _update_actions(self, *_):
        idle = self._task is None
        self.use_button.setText("Register and Use Model" if self._inspection else "Verify and Use Model")
        self.use_button.setEnabled(idle and bool(self.family.text().strip()) and (self._inspection is not None or self.models.currentItem() is not None))
        for widget in (self.inspect_button, self.reload_button, self.search, self.models, self.family, self.recover_button):
            widget.setEnabled(idle)
        self.previous.setEnabled(idle and self._page > 0)
        self.next.setEnabled(idle and (self._page + 1) * self.PAGE_SIZE < getattr(self, "_filtered_count", 0))

    def _settle_reading(self):
        from .learning_help_search import close_learning_libraries
        return close_learning_libraries(self)

    def showEvent(self, event):
        if getattr(self, "_model_result_delivered", False):
            # Setup may reopen this same reviewed generation dialog after a held
            # handoff. Keep private review/registration evidence, not old returns.
            self._model_result_delivered = False
            self._pending_model_return = None
            for name in ("selected_resource_id", "selected_for_selector_id"):
                if hasattr(self, name): setattr(self, name, "")
            for name in ("selected_import_choice", "selected_companion_choice", "selected_guidance",
                    "selected_guidance_configuration", "selected_generation_configuration"):
                if hasattr(self, name): setattr(self, name, None)
            if hasattr(self, "_generation_handoff_ready"): self._generation_handoff_ready = False
        super().showEvent(event)

    def done(self, result):
        if result == QDialog.Rejected:
            self.reject()
            return
        if result == QDialog.Accepted:
            self.accept()
            return
        if self._closing:
            return
        if not self._settle_reading():
            return
        if self._task is not None:
            self.status.setText("Model work is still in progress. Stop it or wait before using this choice.")
            return
        super().done(result)

    def reject(self):
        if getattr(self, "_model_result_delivered", False): return
        if not self._settle_reading():
            return
        self._pending_model_return = None
        self._closing = True
        if self._task is not None:
            self.jobs.cancel(self._task.job_id)
            self.status.setText("Stopping after the current safe file or registry boundary…")
            return
        super().done(QDialog.Rejected)

    def closeEvent(self, event):
        if not self._settle_reading():
            event.ignore()
            return
        if self._task is not None:
            event.ignore()
            self.reject()
        else:
            super().closeEvent(event)
