"""Review an exact Anima Base DiT-only LoRA run through shared job ownership."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import re
from threading import Event
from uuid import uuid4

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractSpinBox, QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
    QSpinBox, QDoubleSpinBox, QStackedWidget, QTabBar, QToolButton, QVBoxLayout, QWidget)

from core.training_anima import (AnimaSettings, AnimaTrainingService,
    AnimaSelection, AnimaPreview, AnimaPrepared, AnimaResourcePreparation,
    AnimaCacheReview, AnimaVerifiedResult, DEFAULT_QUALIFICATION, OUTPUT_NAME, anima_optimizer_steps)
from core.training_process import TrainingProcessPlan, TrainingProcessResult
from .components import bind_status_footer, refresh_status_footer
from .modal_feedback import FeedbackEnabledDialog
from .workers import CoordinatedCallTask

ISSUE_MESSAGES = {
    "selected_anima_resource_boundary_held": "A selected model path overlaps a protected library, backup or managed-resource folder. Choose a permitted standalone model location in Models before preparing this run.",
    "anima_resource_preparation_changed": "The retained model preparation or storage policy changed. Reopen its exact review, finish recovery, or explicitly discard it before preparing again.",
    "anima_runtime_not_qualified": "Native Anima qualification is missing or changed. Complete and verify the separate generated-data trial before ordinary training.",
    "trainer_runtime_prerequisites_unavailable": "The selected trainer environment does not match the pinned kohya runtime profile. Review exact software locations in Setup.",
    "trainer_source_or_runtime_changed": "The selected trainer source, Python base, or software inventory changed. Recheck Setup and prepare a fresh selection.",
    "selected_anima_resource_unavailable": "Register the exact Anima base, Qwen text encoder and VAE under their roles in Models & Guidance.",
    "embedded_llm_adapter_unverified": "The Anima base lacks the required embedded LLM adapter layout. Select the approved Base v1.0 bytes.",
    "package_unavailable_or_changed": "The selected package is unavailable or changed. Reopen and verify the original package.",
    "package_anima_base_profile_mismatch": "The package target or resolution differs from Anima Base v1.0. Review a new package.",
    "package_training_settings_mismatch": "The package repeats, batch, accumulation, seed or learning rate differs from this run. Review a new package.",
    "package_optimizer_steps_mismatch": "Optimizer steps differ from the immutable package exposure request. Review a new package.",
    "package_training_settings_unavailable": "The package training settings are incomplete. Rebuild the package from a reviewed plan.",
}

ANIMA_RETURN_KINDS={
    'Loading saved local trainer':'setup','Checking exact Anima readiness':'readiness',
    'Preparing exact Anima run':'prepare','Opening retained model preparation':'resources-open',
    'Recovering exact model preparation':'resources-recover','Closing exact model preparation':'discard',
    'Opening retained Anima review':'retained-open','Running Anima training':'run',
    'Checking retained Anima launch and process':'launch-check','Checking retained Anima recovery':'recover',
    'Verifying stopped Anima output':'verify','Registering verified Anima LoRA':'register'}


def anima_service_for_owner(registry, owner=None):
    """Carry the shell's model boundaries into new and retained training reviews."""
    from .model_companion_workflow import resource_boundaries
    settings = None
    current = owner
    while current is not None:
        settings = getattr(current, "settings", None)
        if settings is None: settings = getattr(getattr(current, "state", None), "settings", None)
        if settings is not None: break
        current = current.parent() if callable(getattr(current, "parent", None)) else None
    protected, managed = resource_boundaries(registry.snapshot()[0], settings)
    return AnimaTrainingService(registry, protected_roots=protected, managed_roots=managed)


def anima_package_settings(package):
    """Derive the Anima adapter proposal from a verified package."""
    if not getattr(package, "valid", False) or type(getattr(package, "manifest", None)) is not dict:
        raise ValueError("Choose a current verified Anima package.")
    manifest = package.manifest
    config, counts = manifest.get("training_configuration"), manifest.get("counts")
    if type(config) is not dict or type(counts) is not dict:
        raise ValueError("The Anima package configuration is unavailable.")
    target = config.get("target", {})
    if (type(target) is not dict or str(target.get("model_family", "")).casefold() != "anima"
            or str(target.get("model_version", "")).casefold() not in {"base v1.0", "base-v1.0", "base-1.0", "1.0"}):
        raise ValueError("This package does not target Anima Base v1.0.")
    image, weighting, optimization = (config.get(name, {}) for name in
        ("image_preparation", "weighting", "optimization_request"))
    if not all(type(row) is dict for row in (image, weighting, optimization)):
        raise ValueError("The Anima package settings are incomplete.")
    training, repeats, epochs = counts.get("training"), weighting.get("repeats"), weighting.get("epochs")
    batch, accumulation = optimization.get("batch_size"), optimization.get("gradient_accumulation")
    if any(type(value) is not int or value < 1 for value in (training, repeats, epochs, batch, accumulation)):
        raise ValueError("The package exposure count is unavailable.")
    steps_per_epoch, steps = anima_optimizer_steps(
        training, repeats, epochs, batch, accumulation)
    if not 1 <= steps <= 2000:
        raise ValueError("The package requests more than 2,000 optimizer steps; revise its settings before Anima preparation.")
    settings = AnimaSettings(max_steps=steps, resolution=image.get("target_resolution"),
        rank=4, seed=optimization.get("seed"),
        learning_rate=float(optimization.get("learning_rate")), timeout_seconds=28800,
        batch_size=batch, gradient_accumulation=accumulation, repeats=repeats)
    settings.validate()
    explanation = (f"Package: {training:,} training images × {repeats:,} repeats "
        f"at batch {batch:,} yield {training * repeats:,} batches per epoch. "
        f"Accumulation {accumulation:,} rounds within each epoch to {steps_per_epoch:,} "
        f"optimizer {'step' if steps_per_epoch == 1 else 'steps'} per epoch "
        f"× {epochs:,} epochs = {steps:,} requested steps. "
        "The adapter preserves those package values, seed, learning rate and resolution. "
        "LoRA rank 4 and an 8-hour deadline are adapter proposals. Change package settings by reviewing a new package.")
    return settings, explanation


class AnimaTrainingDialog(FeedbackEnabledDialog):
    """Normal training only; no qualification-trial bypass or resource discovery."""
    resourceRegistered = Signal(str)
    reviewRetained = Signal(object)
    trainerSetupRequested = Signal()
    feedback_workflow = "Anima local training"

    def __init__(self, package, registry, jobs, *, saved_setup=None, service=None,
                 qualification_path=None, parent=None):
        super().__init__(parent)
        self.package, self.registry, self.jobs = package, registry, jobs
        self.service = service if service is not None else anima_service_for_owner(registry, parent)
        self.saved_setup = saved_setup
        self.qualification_path = Path(qualification_path or DEFAULT_QUALIFICATION)
        self._selection = self._preview = self._prepared = self._outcome = self._verified = None
        self._cache_review = self._resource_preparation = self._resource_receipt = None
        self._restoring_resources = False
        self._task = None
        self._operation = ""
        self._registered = False
        self._run_attempted = False
        self._closing = False
        self._anima_finish_busy=False
        self._anima_reading_busy=False
        self._anima_result_delivered=False
        self._anima_admission_unconfirmed=False
        self._anima_acknowledgement_held=False
        self._anima_cancel_requested=False
        self._anima_start_errors=()
        self._anima_projection_failures=()
        self._anima_returns=()
        self._anima_active_return=None
        self._anima_retained_entry_pending=None
        self._anima_intent_busy = False
        self._anima_source_held = False
        self._anima_restoring_return = False
        self._anima_setup_handoff = None
        self._anima_setup_result_pending = None
        self._generation = 0
        self._stop_event = Event()
        try:
            defaults, explanation = anima_package_settings(package)
            self._package_issue = ""
        except (TypeError, ValueError) as exc:
            defaults, explanation, self._package_issue = AnimaSettings(), str(exc), str(exc)
        self.setWindowTitle("Prepare Anima Base Training")
        self.resize(940, 760)
        outer = QVBoxLayout(self)
        title = QLabel("Train Anima Base LoRA on this computer")
        title.setObjectName("sectionTitle")
        from .components import ContextHelpButton
        from .help_content import section_help
        heading = QHBoxLayout(); heading.addWidget(title, 1)
        self.help_button = ContextHelpButton('Anima local training', section_help('training-anima'),
            self, learning_context='training-anima', focus_scope=self)
        heading.addWidget(self.help_button); outer.addLayout(heading)
        self.workflow = self._label('')
        self.workflow.setObjectName('anima_workflow_step')
        outer.addWidget(self.workflow)
        intro = QLabel("Check the local setup, review the training settings, then prepare the exact model resources. Starting the GPU run is a separate action.")
        intro.setWordWrap(True); outer.addWidget(intro)
        self.sections = QTabBar()
        for name in ("Local Setup", "Training Settings", "Model Preparation"):
            self.sections.addTab(name)
        self.sections.setAccessibleName("Anima training tasks")
        outer.addWidget(self.sections)
        self.section_pages = QStackedWidget()
        self.sections.currentChanged.connect(self.section_pages.setCurrentIndex)
        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        self.sections.currentChanged.connect(lambda _index: scroll.verticalScrollBar().setValue(0))
        body = QWidget(); form_layout = QVBoxLayout(body)
        form_layout.addWidget(self.section_pages)
        form_layout.addStretch(1)
        scroll.setWidget(body); outer.addWidget(scroll, 1)
        setup_page = QWidget(); setup_layout = QVBoxLayout(setup_page)
        settings_page = QWidget(); settings_layout = QVBoxLayout(settings_page)
        storage_page = QWidget(); storage_page_layout = QVBoxLayout(storage_page)
        for page in (setup_page, settings_page, storage_page):
            self.section_pages.addWidget(page)
        settings_layout.addWidget(self._label(
            "The reviewed package fixes resolution, steps, batch, repeats, seed and learning rate. "
            "Review a new package to change them. Only the run options below can be adjusted here."))
        self.memory_note = self._label(
            "GPU memory: Unknown for this Anima run. The reviewed settings and device capacity are not "
            "a measured peak or a no-OOM guarantee. If a run fails from memory pressure, retain its "
            "review and choose a new package or supported settings before another launch.")
        self.memory_note.setObjectName("anima_memory_guidance")
        self.memory_note.setToolTip(self.memory_note.text())
        self.memory_note.setAccessibleDescription(self.memory_note.toolTip())
        self.memory_note.setText(
            "GPU memory: Unknown for this run. These settings do not guarantee it will fit.")
        saved = QGroupBox("Local trainer Setup")
        saved_layout = QVBoxLayout(saved)
        self.saved_button = QPushButton("Use Saved Training Setup")
        self.saved_button.clicked.connect(self._load_saved)
        saved_layout.addWidget(self.saved_button)
        self.open_trainer_setup_button = QPushButton("Open Trainer Setup…")
        self.open_trainer_setup_button.clicked.connect(self._open_anima_setup)
        self.open_trainer_setup_button.setVisible(callable(saved_setup))
        saved_layout.addWidget(self.open_trainer_setup_button)
        saved_layout.addWidget(self._label("Use a reviewed trainer from Setup, or open Setup to choose one. You can also enter software folders manually below."))
        self.setup_guidance = self._label("")
        self.setup_guidance.setObjectName("anima_setup_guidance")
        self.setup_guidance.hide()
        saved_layout.addWidget(self.setup_guidance)
        setup_layout.addWidget(saved)
        run_locations = QGroupBox("Run destination")
        run_form = QFormLayout(run_locations)
        locations = QGroupBox("Manual trainer software folders")
        location_form = QFormLayout(locations)
        self.fields = {}
        self._choose_buttons = []
        for key, label in (("source_root", "Trainer source"), ("environment_root", "Trainer environment"),
                           ("python_base_root", "Standalone Python base"), ("output_root", "Save runs in")):
            line = QLineEdit(); line.setAccessibleName(label)
            choose = QPushButton("Choose…")
            self._choose_buttons.append(choose)
            choose.clicked.connect(lambda _checked=False, target=key: self._choose(target))
            row = QWidget(); row_layout = QHBoxLayout(row); row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.addWidget(line, 1); row_layout.addWidget(choose)
            (run_form if key == "output_root" else location_form).addRow(label, row)
            self.fields[key] = line
            line.textChanged.connect(self._changed)
        self.run_name = QLineEdit(); self.run_name.setAccessibleName("Anima run name")
        self.run_name.setPlaceholderText("e.g. anima-portrait-01")
        self.run_name.textChanged.connect(self._changed)
        run_form.addRow("New run name", self.run_name)
        setup_layout.addWidget(run_locations)
        self.manual_locations_button = QToolButton()
        self.manual_locations_button.setCheckable(True)
        self.manual_locations_button.setText("Show Manual Trainer Folders")
        self.manual_locations_button.toggled.connect(locations.setVisible)
        self.manual_locations_button.toggled.connect(lambda expanded:
            self.manual_locations_button.setText(
                "Hide Manual Trainer Folders" if expanded else "Show Manual Trainer Folders"))
        setup_layout.addWidget(self.manual_locations_button, 0, Qt.AlignLeft)
        setup_layout.addWidget(locations)
        locations.hide()
        settings_group = QGroupBox("Adjust for this run")
        settings_form = QFormLayout(settings_group)
        fixed_group = QGroupBox("Fixed package settings")
        fixed_form = QFormLayout(fixed_group)
        self.package_note = QLabel(explanation); self.package_note.setWordWrap(True)
        self.package_note.setTextFormat(Qt.PlainText)
        fixed_form.addRow(self.package_note)
        self.steps = QSpinBox(); self.steps.setRange(1, 2000); self.steps.setValue(defaults.max_steps)
        self.steps.setAccessibleName("Maximum optimizer steps")
        self.resolution = QSpinBox(); self.resolution.setRange(256, 512); self.resolution.setSingleStep(128)
        self.resolution.setValue(defaults.resolution)
        self.rank = QSpinBox(); self.rank.setRange(4, 8); self.rank.setSingleStep(4); self.rank.setValue(defaults.rank)
        # QSpinBox is signed-32-bit; this exact integer range is safe in a double.
        self.seed = QDoubleSpinBox(); self.seed.setDecimals(0)
        self.seed.setRange(0, 4_294_967_295); self.seed.setValue(defaults.seed)
        self.learning_rate = QDoubleSpinBox(); self.learning_rate.setDecimals(7)
        self.learning_rate.setRange(0.0000001, 0.0001); self.learning_rate.setSingleStep(0.000001)
        self.learning_rate.setValue(defaults.learning_rate)
        self.deadline = QSpinBox(); self.deadline.setRange(1, 480); self.deadline.setSuffix(" minutes")
        self.deadline.setValue(defaults.timeout_seconds // 60)
        self.batch_size = QSpinBox(); self.batch_size.setRange(1, 1); self.batch_size.setValue(defaults.batch_size)
        self.accumulation = QSpinBox(); self.accumulation.setRange(1, 8)
        self.accumulation.setValue(defaults.gradient_accumulation)
        self.repeats = QSpinBox(); self.repeats.setRange(1, 16); self.repeats.setValue(defaults.repeats)
        for fixed in (self.steps, self.resolution, self.seed, self.learning_rate,
                      self.batch_size, self.accumulation, self.repeats):
            fixed.setReadOnly(True)
            fixed.setButtonSymbols(QAbstractSpinBox.NoButtons)
        for label, widget in (("Optimizer steps", self.steps), ("Image resolution", self.resolution),
                              ("Batch size", self.batch_size), ("Gradient accumulation", self.accumulation),
                              ("Repeats", self.repeats), ("LoRA rank", self.rank), ("Seed", self.seed),
                              ("Learning rate", self.learning_rate), ("Process deadline", self.deadline)):
            widget.setMaximumWidth(260)
            (settings_form if widget in (self.rank, self.deadline) else fixed_form).addRow(label, widget)
            widget.valueChanged.connect(self._changed)
        settings_layout.addWidget(settings_group)
        settings_layout.addWidget(self.memory_note)
        self.fixed_settings_button = QToolButton()
        self.fixed_settings_button.setCheckable(True)
        self.fixed_settings_button.setText("Show Fixed Package Settings")
        self.fixed_settings_button.toggled.connect(fixed_group.setVisible)
        self.fixed_settings_button.toggled.connect(lambda expanded:
            self.fixed_settings_button.setText(
                "Hide Fixed Package Settings" if expanded else "Show Fixed Package Settings"))
        settings_layout.addWidget(self.fixed_settings_button, 0, Qt.AlignLeft)
        settings_layout.addWidget(fixed_group)
        fixed_group.hide()
        self.storage_group = QGroupBox("Model storage")
        storage_layout = QVBoxLayout(self.storage_group)
        storage_layout.addWidget(self._label("Check Readiness reviews storage without copying. Prepare Exact Run may copy the exact model and required companions under your Fast-storage policy. Archive originals stay in place; protected copies remain available through run and result review."))
        self.storage_cleanup_summary = self._label("")
        self.storage_cleanup_summary.hide(); storage_layout.addWidget(self.storage_cleanup_summary)
        self.storage_details = QPlainTextEdit(); self.storage_details.setReadOnly(True)
        self.storage_details.setAccessibleName("Exact training resources and storage preparation")
        self.storage_details.setMaximumHeight(160)
        self.storage_details.setPlainText("No model storage review yet.")
        storage_layout.addWidget(self.storage_details)
        storage_actions = QHBoxLayout()
        self.open_resources_button = QPushButton("Open Preparation…")
        self.open_resources_button.clicked.connect(self._choose_resources)
        self.retry_resources_button = QPushButton("Retry Model Preparation")
        self.retry_resources_button.clicked.connect(self._retry_resources)
        self.discard_resources_button = QPushButton("Discard Preparation…")
        self.discard_resources_button.clicked.connect(self._discard_resources)
        for button in (self.open_resources_button, self.retry_resources_button, self.discard_resources_button):
            storage_actions.addWidget(button)
        storage_layout.addLayout(storage_actions)
        has_storage_review = callable(getattr(self.service, "cache_review", None))
        self.sections.setTabVisible(2, has_storage_review)
        storage_page_layout.addWidget(self.storage_group)
        for layout in (setup_layout, settings_layout, storage_page_layout):
            layout.addStretch(1)
        self.acknowledge = QCheckBox("I reviewed the exact package settings, adapter proposals, and local GPU run")
        self.acknowledge.toggled.connect(self._actions)
        self.review = self._label("Load Setup and check readiness. Qualification is required before ordinary training.")
        self.review.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        outer.addWidget(self.review)
        outer.addWidget(self.acknowledge)
        self.status = self._label(self._package_issue or "No model or GPU work has started.")
        outer.addWidget(self.status)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Close); self.buttons.rejected.connect(self.reject)
        self.preview_button = self._action("Check Readiness", self._refresh)
        self.open_button = self._action("Open Retained Run…", self._choose_retained)
        self.prepare_button = self._action("Prepare Exact Run", self._prepare)
        self.start_button = self._action("Start Reviewed Run", self._start_run)
        self.stop_button = self._action("Stop Run", self._stop)
        self.recover_button = self._action("Check Recovery", self._recover)
        self.review_return_button=self._action('Review Returned Result',self._review_anima_return)
        self.review_return_button.setToolTip('Review the retained result without repeating its operation.')
        self.verify_button = self._action("Verify Stopped Output", self._verify)
        self.register_button = self._action("Register Verified LoRA", self._register)
        outer.addWidget(self.buttons)
        bind_status_footer(self, self.status, title="Anima training")
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
        self._actions()

    @classmethod
    def from_retained_review(cls, review_path, registry, jobs, *, service=None, parent=None):
        """Standalone Training entry: select one exact review, then verify its package off-thread."""
        dialog = cls(None, registry, jobs, service=service, parent=parent)
        dialog.open_retained_review(review_path)
        return dialog

    def _label(self, value):
        label = QLabel(value); label.setWordWrap(True); label.setTextFormat(Qt.PlainText)
        return label

    def _action(self, label, callback, *, primary=False):
        button = QPushButton(label); button.clicked.connect(callback)
        if primary: button.setProperty("primary", True)
        self.buttons.addButton(button, QDialogButtonBox.ActionRole)
        return button

    def _choose(self, key):
        return self._anima_intent(lambda: self._choose_after_reading(key))

    def _choose_after_reading(self, key):
        context = self.anima_handoff_context()
        selected = QFileDialog.getExistingDirectory(self, "Choose " + key.replace("_", " "),
            self.fields[key].text())
        if selected and self.confirm_anima_handoff(context): self.fields[key].setText(selected)

    def _changed(self, *_):
        if self._restoring_resources: return
        self._generation += 1
        if (self._task is not None or self._anima_finish_busy or self._anima_acknowledgement_held
                or self._run_attempted) and not self._anima_restoring_return:
            self._hold_anima_source()
            return
        self._selection = self._preview = self._prepared = self._outcome = self._verified = None
        if self._resource_receipt is None:
            self._cache_review = self._resource_preparation = None
        self._registered = False
        self.acknowledge.setChecked(False)
        self.review.setText("Selection changed. Check readiness again before preparing a run.")
        self._actions()

    def _settings(self):
        value = AnimaSettings(max_steps=self.steps.value(), resolution=self.resolution.value(),
            rank=self.rank.value(), seed=int(self.seed.value()), learning_rate=float(self.learning_rate.value()),
            timeout_seconds=self.deadline.value() * 60, batch_size=self.batch_size.value(),
            gradient_accumulation=self.accumulation.value(), repeats=self.repeats.value())
        value.validate()
        return value

    def _request(self):
        values = {key: Path(line.text().strip()) for key, line in self.fields.items()}
        if any(not path.is_absolute() for path in values.values()):
            raise ValueError("Choose absolute local trainer and output folders.")
        name = self.run_name.text().strip()
        if not name:
            raise ValueError("Choose a new run name.")
        return {**{key: str(path) for key, path in values.items()},
            "python": str(values["environment_root"] / "Scripts/python.exe"), "run_name": name}

    def _task_start(self, label, operation, complete, *, on_failed=None, return_scope=None):
        kind=ANIMA_RETURN_KINDS.get(label)
        if (self._task is not None or self._closing or self._anima_finish_busy
                or self._anima_reading_busy or self._anima_acknowledgement_held
                and kind not in {'retained-open','resources-open','resources-recover','launch-check','recover'}
                or self._anima_result_delivered):
            return
        receipt={'kind':kind,'context':self._anima_return_context(),'scope':return_scope or {},
            'returned':False,'result':None,'delivered_value':None,'terminal_error':'',
            'validated':False,'acknowledged':False,'error':'','callback':complete,
            'review_notification_attempted':False,'registration_notification_attempted':False,
            'resume_context':None}
        def work(job):
            value=operation(job)
            receipt['result']=value;receipt['returned']=True
            return value
        task = CoordinatedCallTask(self.jobs, label, work, resource="io")
        self._task = task
        self._anima_admission_unconfirmed=False
        self._anima_cancel_requested=False
        self._operation = label
        self.status.setText(label + "…")
        from .job_progress import bind_job_progress
        progress_binding = bind_job_progress(self, task, title=label,
            unit="MiB" if label in {"Preparing exact Anima run", "Checking exact Anima readiness", "Recovering exact model preparation"} else "items",
            cancel_button=self.stop_button if label == "Running Anima training" else None)
        self._actions()
        task.signals.complete.connect(lambda result: self._task_done(task, complete, result,receipt=receipt))
        task.signals.failed.connect(lambda error: self._task_done(task, on_failed or self._failed, error,receipt=receipt,terminal_error=error))
        task.signals.cancelled.connect(lambda: self._task_done(task, self._failed,
            'Operation stopped. Retained evidence remains in the run workspace.',receipt=receipt,
            terminal_error='Operation stopped; retained evidence remains available.'))
        try: task.start()
        except Exception as exc:
            if self._task is task:
                self._anima_admission_unconfirmed=True
                self._anima_start_errors=(*self._anima_start_errors,
                    {'task':task,'operation':label,'error':str(exc)})
                self.review.setText('Work startup is unconfirmed. Keep this window open until '
                    'the original work settles. Do not retry;its observer and retained review '
                    'remain owned. '+str(exc)[:200])
                self.status.setText('Startup unconfirmed; original work is still owned.')
                self._actions()

    def _task_done(self, task, complete, result, *, receipt=None, terminal_error=''):
        if task is not self._task: return
        self._task = None
        self._anima_admission_unconfirmed=False
        self._operation = ""
        self._anima_finish_busy=True
        try:
            if receipt is not None and receipt['kind'] is not None:
                receipt['delivered_value']=result;receipt['terminal_error']=str(terminal_error)
                self._anima_returns=(*self._anima_returns,receipt)
                if receipt['returned']:
                    self._acknowledge_anima_return(receipt)
                elif terminal_error:
                    complete(result)
                else:
                    raise ValueError('No actual operation return was observed;signal payload cannot acknowledge this work.')
            else:complete(result)
        except Exception as exc:
            if receipt is not None:receipt['error']=str(exc)
            self._anima_projection_failures=(*self._anima_projection_failures,
                {'delivered_result':result,'error':str(exc)})
            self._anima_acknowledgement_held=True;self._closing=False
            self.review.setText('The delivered result could not be acknowledged. Preserve the '
                'exact retained review and errors;new operations and completion are held. '
                'Nothing was retried. '+str(exc)[:200])
            self.status.setText('Result acknowledgement held; preserve the retained result and errors.')
        finally:
            self._anima_finish_busy=False
            self._actions()
        self._flush_anima_retained_entry()
        if self._closing:
            self.done(QDialog.Rejected)

    def _publish_review(self):
        if self._prepared is not None:
            self._notify_anima_review({"prepared": self._prepared,
                "outcome": self._outcome, "registered": self._registered})

    def _anima_return_context(self):
        try:request=self._request()
        except (TypeError,ValueError):request=None
        try:settings=self._settings()
        except (TypeError,ValueError):settings=None
        return {'refs':(self.package,self.registry,self.service,self._prepared,self._preview,
                    self._selection,self._verified,self.parent(),self.jobs),
            'values':(self._generation,self.qualification_path,self._resource_receipt,
                deepcopy((getattr(self.package,'manifest',None),
                    getattr(self.package,'destination',None),getattr(self.package,'package_fingerprint',None)))),
            'request':request,'settings':settings,'package':self.package,
            'prepared':self._prepared,'preview':self._preview,'verified':self._verified,
            'outcome':self._outcome,'registered':self._registered,'receipt':self._resource_receipt}

    def _anima_return_context_current(self,context):
        try:now=self._anima_return_context()
        except (TypeError,ValueError,AttributeError):return False
        return (all(a is b for a,b in zip(now['refs'],context['refs']))
            and now['values']==context['values'] and now['request']==context['request']
            and now['settings']==context['settings'])

    def _validate_anima_return(self,r):
        kind,value,c=r['kind'],r['result'],r['context']
        package_path=Path(c['package'].destination) if c['package'] is not None else None
        def selection(v):
            if type(v) is not AnimaSelection or package_path is not None and v.package_path!=package_path:
                raise ValueError('The return belongs to another package selection.')
        def preview(v,*,settings=None):
            if (type(v) is not AnimaPreview or v.mode!='normal' or type(v.ready) is not bool
                    or type(v.fingerprint) is not str or not re.fullmatch(r'[0-9a-f]{64}',v.fingerprint)):
                raise ValueError('No product Anima preview returned.')
            selection(v.selection)
            if v.settings!=(c['settings'] if settings is None else settings):
                raise ValueError('The returned settings differ from this exact request.')
        def prepared(v,*,destination=True):
            if type(v) is not AnimaPrepared or type(v.plan) is not TrainingProcessPlan:
                raise ValueError('No typed exact Anima preparation returned.')
            preview(v.preview)
            if v.preview.ready is not True:raise ValueError('The preparation is not ready.')
            request=c['request']
            if destination and request is not None and v.plan.destination!=Path(request['output_root'])/request['run_name']:
                raise ValueError('The preparation returned another run destination.')
        def process(v,p):
            if (type(v) is not TrainingProcessResult or type(p) is not AnimaPrepared
                    or type(p.plan) is not TrainingProcessPlan or v.destination!=p.plan.destination):
                raise ValueError('The return has no matching typed process outcome.')
            if v.status=='exited_unverified' and v.tree_stopped is not True:
                raise ValueError('An exited label is not proof of a stopped process.')
            if v.status=='held' and (v.tree_stopped is not False or v.journal_tip or v.exit_code is not None):
                raise ValueError('The held return does not describe an unsubmitted process.')
        def resources(v,*,restore=False):
            if type(v) is not AnimaResourcePreparation:raise ValueError('No typed resource preparation returned.')
            selection(v.selection)
            if (not restore and v.settings!=c['settings']
                    or c['receipt'] is not None and v.receipt_path!=c['receipt']):
                raise ValueError('The resources belong to another retained request.')
            origin=c['refs'][5]
            if not restore and type(origin) is AnimaSelection and any(
                    getattr(v.selection,k)!=getattr(origin,k) for k in (
                        'package_path','source_path','environment_root','python_base_root',
                        'environment_inventory','python_base_inventory','base_id','qwen_id','vae_id')):
                raise ValueError('The returned resource origin changed.')
        if kind=='setup':
            if type(value) is not dict or not {'source_root','environment_root','python_base_root','output_root','run_name'}<=value.keys():
                raise ValueError('No complete saved Setup returned.')
        elif kind=='readiness':
            selected,p,cache=value;selection(selected);preview(p)
            if p.selection!=selected or cache is not None and (type(cache) is not AnimaCacheReview or cache.selection!=selected or cache.settings!=p.settings):
                raise ValueError('Readiness and resource review disagree.')
        elif kind=='prepare':
            resource,p,run=value
            if resource is not None:resources(resource)
            if p is not None:preview(p)
            if run is not None:
                prepared(run)
                if run.preview!=p:raise ValueError('The preparation uses another preview.')
            elif resource is None:raise ValueError('No retained preparation or resource outcome returned.')
        elif kind in {'resources-open','resources-recover'}:
            resource=value[0];resources(resource,restore=kind=='resources-open')
            p=value[3] if kind=='resources-open' else value[1]
            if p is not None:
                preview(p,settings=resource.settings)
                if p.selection!=resource.selection:raise ValueError('Resource preview belongs to another selection.')
            if kind=='resources-open':
                package=value[1]
                if package.valid is not True or Path(package.destination)!=resource.selection.package_path:
                    raise ValueError('Resource return has another package.')
        elif kind=='discard':
            if type(value) is not str or value not in {'released','not_created','recovery_required','uncertain'}:
                raise ValueError('No recognized preparation-release outcome returned.')
        elif kind=='retained-open':
            run,outcome,qualification,package,_explanation,resource=value
            # A retained review can intentionally restore different run settings.
            if (type(run) is not AnimaPrepared or type(run.plan) is not TrainingProcessPlan
                    or type(run.preview) is not AnimaPreview or run.preview.mode!='normal'
                    or run.preview.ready is not True):
                raise ValueError('No product retained preparation returned.')
            selection(run.preview.selection)
            if run.preparation_root/'anima-review.json'!=r['scope'].get('review_path'):
                raise ValueError('Another retained review returned.')
            if package is not None and (package.valid is not True or Path(package.destination)!=run.preview.selection.package_path
                    or package.package_fingerprint!=run.preview.package_fingerprint):
                raise ValueError('The retained package binding changed.')
            if outcome is not None:process(outcome,run)
            if resource is not None:
                if type(resource) is not AnimaResourcePreparation or resource.selection!=run.preview.selection:
                    raise ValueError('Retained resources belong to another run.')
        elif kind in {'run','recover'}:process(value,c['prepared'])
        elif kind=='launch-check':
            if type(c['prepared']) is not AnimaPrepared:raise ValueError('No exact prepared launch was selected.')
            if value is not None:
                if type(value) is AnimaResourcePreparation:
                    resources(value)
                    if value.selection!=c['prepared'].preview.selection or value.settings!=c['prepared'].preview.settings:
                        raise ValueError('The launch-owner resource binding changed.')
                else:process(value,c['prepared'])
        elif kind=='verify':
            if (type(value) is not AnimaVerifiedResult or value.prepared!=c['prepared']
                    or value.outcome!=c['outcome'] or value.outcome.tree_stopped is not True
                    or value.journal_tip!=value.outcome.journal_tip or value.quality!='unmeasured'
                    or type(value.output_id) is not str or not re.fullmatch(r'sha256:[0-9a-f]{64}',value.output_id)
                    or type(value.tensor_count) is not int or value.tensor_count<1
                    or type(value.outcome.exit_code) is not int or value.outcome.exit_code!=0
                    or value.output_path!=value.prepared.plan.destination/'work'/'output'/OUTPUT_NAME):
                raise ValueError('The verified output belongs to another stopped run.')
        elif kind=='register':
            if type(c['verified']) is not AnimaVerifiedResult or type(value) is not str or value!=c['verified'].output_id:
                raise ValueError('Registration returned another verified model identity.')

    def _anima_fact_payload(self,r):
        kind,value,c=r['kind'],r['result'],r['context']
        if kind=='prepare':p=value[2];outcome=None;registered=False
        elif kind=='retained-open':p=value[0];outcome=value[1];registered=False
        elif kind in {'run','recover','launch-check','register'}:
            p=c['prepared'];registered=kind=='register' or c['registered']
            outcome=c['outcome'] if kind=='register' else value if type(value) is TrainingProcessResult and value.status!='held' else None
        else:return None
        return {'prepared':p,'outcome':outcome,'registered':registered} if p is not None else None

    def _notify_anima_review(self,payload):
        r=self._anima_active_return
        if r is not None:
            if r['review_notification_attempted']:return
            payload=self._anima_fact_payload(r)
            if payload is None:return
            r['review_notification_attempted']=True
            r['review_notification']=payload
        restoring = self._anima_restoring_return
        self._anima_restoring_return = False
        try: self.reviewRetained.emit(payload)
        finally: self._anima_restoring_return = restoring

    def _notify_anima_registration(self,resource_id):
        r=self._anima_active_return
        if r is not None:
            if r['registration_notification_attempted']:return
            r['registration_notification_attempted']=True
        restoring = self._anima_restoring_return
        self._anima_restoring_return = False
        try: self.resourceRegistered.emit(resource_id)
        finally: self._anima_restoring_return = restoring

    def _acknowledge_anima_return(self,r,*,retry=False):
        context=r['resume_context'] if retry else r['context']
        if not self._anima_return_context_current(context):
            raise ValueError('The Anima source changed;the actual return is retained without adoption.')
        self._validate_anima_return(r);r['validated']=True
        self._anima_active_return=r;errors=[]
        if r['kind'] in {'retained-open', 'resources-open'}:
            self._anima_source_held=False
        try:
            self._anima_restoring_return = True
            try:r['callback'](r['result'])
            except Exception as exc:errors.append(str(exc))
            finally:self._anima_restoring_return = False
            # Returned registration/review facts are independent of UI rendering.
            try:
                if r['kind']=='register':self._notify_anima_registration(r['result'])
                payload=self._anima_fact_payload(r)
                if payload is not None:self._notify_anima_review(payload)
            except Exception as exc:errors.append(str(exc))
        finally:
            self._anima_active_return=None
            r['resume_context']=self._anima_return_context()
        if errors:
            r['error']='; '.join(errors);raise RuntimeError(r['error'])
        r['acknowledged']=True;r['error']='';self._anima_acknowledgement_held=False
        if r['terminal_error']:
            self.status.setText(self.status.text()+' Work also reported: '+r['terminal_error'][:300]+'. The actual return is retained; nothing was retried.')

    def _reviewable_anima_return(self):
        if self._anima_source_held: return None
        return next((r for r in reversed(self._anima_returns) if r['returned'] and r['validated']
            and not r['acknowledged'] and r['resume_context'] is not None
            and self._anima_return_context_current(r['resume_context'])),None)

    def _review_anima_return(self):
        return self._anima_intent(self._review_anima_return_after_reading, recovery=True)

    def _review_anima_return_after_reading(self):
        if self._task is not None or self._anima_finish_busy:return
        r=self._reviewable_anima_return()
        if r is None:return
        self._anima_finish_busy=True
        try:self._acknowledge_anima_return(r,retry=True)
        except Exception as exc:
            self._anima_acknowledgement_held=True;self._closing=False
            self.status.setText('Returned result is still held. No operation was repeated. '+str(exc)[:300])
        finally:self._anima_finish_busy=False;self._actions()
        self._flush_anima_retained_entry()

    def _queue_anima_retained_entry(self,path):
        r=self._anima_active_return
        if r is None:raise ValueError('No accepted resource return owns this retained entry.')
        self._anima_retained_entry_pending=(Path(path),r)

    def _flush_anima_retained_entry(self):
        pending=self._anima_retained_entry_pending
        if pending is None:return
        self._anima_retained_entry_pending=None;path,r=pending
        if (not r['acknowledged'] or self._closing or self._anima_source_held or not self._anima_return_context_current(r['resume_context'])
                or not self.confirm_anima_handoff(self.anima_handoff_context())):
            r['acknowledged']=False;self._anima_acknowledgement_held=True;self._closing=False
            self.review.setText('The resource return is retained. Choose Review Returned Result '
                'to reopen its exact run after finishing reading. No preparation was repeated.')
            self._actions();return
        self._open_retained_review_after_reading(path)

    def _failed(self, error):
        message = str(error)[:1000]
        if self._resource_receipt is not None:
            self._show_storage()
            message += " The model preparation remains retained. Retry its recovery or explicitly discard it."
        if self._run_attempted and self._prepared is not None and self._outcome is None:
            message += " Start remains held. Check Recovery to recheck the exact retained review and process before another run."
            self.review.setText(message)
        self.status.setText(message)

    def _open_anima_setup(self):
        def opened():
            self._anima_setup_handoff = self.anima_handoff_context()
            self.trainerSetupRequested.emit()
        return self._anima_intent(opened)

    def trainer_setup_saved(self):
        self._receive_anima_setup_result(True)

    def trainer_setup_cancelled(self):
        self._receive_anima_setup_result(False)

    def _receive_anima_setup_result(self, saved):
        context = self._anima_setup_handoff
        self._anima_setup_handoff = None
        if context is None: return
        if self._anima_intent_busy:
            self._anima_setup_result_pending = (context, saved)
            return
        self._apply_anima_setup_result(context, saved)

    def _apply_anima_setup_result(self, context, saved):
        callback = self._trainer_setup_saved_after_reading if saved else self._trainer_setup_cancelled_after_reading
        self._anima_intent(callback, context=context)

    def _trainer_setup_saved_after_reading(self):
        """Offer an explicit reload after Setup saved, without changing this run."""
        self.setup_guidance.setText(
            "Trainer Setup was saved. Choose Use Saved Training Setup to load it into "
            "this run; your entered run choices are still here."
        )
        self.setup_guidance.show()
        self.review.setText(
            "Current run choices are unchanged. Load the saved Setup explicitly, then check readiness."
        )
        self.status.setText("Setup saved")
        refresh_status_footer(self)
        self._actions()

    def _trainer_setup_cancelled_after_reading(self):
        """Keep this run editable after leaving trainer resources unsaved."""
        self.setup_guidance.setText(
            "Trainer Setup was not saved. Your run choices are still here. "
            "Open Trainer Setup to try again, or show Manual Trainer Folders."
        )
        self.setup_guidance.show()
        self.review.setText(
            "Run choices unchanged. Readiness was not checked."
        )
        self.status.setText("Setup not saved")
        refresh_status_footer(self)
        self._actions()

    def _load_saved(self):
        return self._anima_intent(self._load_saved_after_reading)

    def _load_saved_after_reading(self):
        if not callable(self.saved_setup):
            self._failed("No saved trainer Setup is available. Choose local trainer folders below."); return
        generation = self._generation
        def work(job):
            return self.saved_setup(should_cancel=lambda: job.cancel_requested,
                progress=lambda *_args: None)
        def done(value):
            if generation != self._generation:
                self._failed("Selections changed while Setup loaded; current choices were kept."); return
            required = {"source_root", "environment_root", "python_base_root", "output_root", "run_name"}
            if type(value) is not dict or not required <= value.keys():
                self.setup_guidance.setText(
                    "Saved trainer Setup is incomplete. Open Trainer Setup to repair it, "
                    "then select Use Saved Training Setup again. Your run choices were kept.")
                self.setup_guidance.show()
                self._failed("Saved trainer Setup is incomplete."); return
            pending_output = self.fields["output_root"].text()
            pending_run_name = self.run_name.text()
            for key in self.fields:
                self.fields[key].setText(
                    pending_output if key == "output_root" and pending_output else str(value[key])
                )
            self.run_name.setText(pending_run_name or str(value["run_name"]))
            self.setup_guidance.hide()
            self.review.setText(
                "Local trainer loaded. Check Readiness to review this training package "
                "before preparing a run."
            )
            self.status.setText(
                "Saved trainer loaded; run choices were kept."
            )
        def failed(error):
            self.setup_guidance.setText(
                f"Saved trainer unavailable: {str(error)[:300]}\n"
                "Open Trainer Setup to choose or repair one, then use the saved setup again. "
                "Your run choices were kept.")
            self.setup_guidance.show()
            self._failed("Saved trainer unavailable. Open Trainer Setup in Local Setup.")
        self._task_start("Loading saved local trainer", work, done, on_failed=failed)

    def _refresh(self):
        return self._anima_intent(self._refresh_after_reading)

    def _refresh_after_reading(self):
        if self._package_issue: self._failed(self._package_issue); return
        try:
            request, settings = self._request(), self._settings()
        except (TypeError, ValueError) as exc:
            self._failed(exc); return
        generation = self._generation
        def work(job):
            selection = self.service.prepare_selection(Path(self.package.destination), request,
                Path(request["output_root"]) / (".anima-selection-" + uuid4().hex),
                should_cancel=lambda: job.cancel_requested)
            preview = self.service.preview(selection, settings,
                qualification_path=self.qualification_path,
                should_cancel=lambda: job.cancel_requested)
            cache_review = (self.service.cache_review(selection, settings,
                should_cancel=lambda: job.cancel_requested, progress=self._resource_progress(job))
                if callable(getattr(self.service, "cache_review", None)) else None)
            return selection, preview, cache_review
        def done(value):
            if generation != self._generation:
                self._failed("Selections changed during readiness. Check again."); return
            self._selection, self._preview, self._cache_review = value
            self._show_storage()
            self._prepared = self._outcome = self._verified = None
            if self._preview.ready:
                self.review.setText("Exact package, source, software inventories, selected model bytes, and local qualification match. Review settings and prepare this run. Resume is unsupported; output quality is unmeasured.")
                self.status.setText("Ready for preparation. No GPU work has started.")
            else:
                issues = "\n".join("• " + ISSUE_MESSAGES.get(issue, issue.replace("_", " "))
                    for issue in self._preview.issues)
                self.review.setText("Held:\n" + issues)
                self.status.setText("Anima training is not ready.")
        self._task_start("Checking exact Anima readiness", work, done)

    def _prepare(self):
        return self._anima_intent(self._prepare_after_reading)

    def _prepare_after_reading(self):
        if self._preview is None or not self._preview.ready: return
        try: request, settings = self._request(), self._settings()
        except ValueError as exc: self._failed(exc); return
        generation = self._generation
        copy_resources = self._cache_review is not None and self._resource_preparation is None
        if copy_resources:
            if not self._cache_review.ready: return
            self._resource_receipt = self._selection.environment_inventory.parent / "anima-resources.json"
        def work(job):
            resources = self._resource_preparation
            preview = self._preview
            if copy_resources:
                resources = self.service.prepare_resources(self._cache_review, self._resource_receipt.parent,
                    should_cancel=lambda: job.cancel_requested, progress=self._resource_progress(job))
                if resources.status != "ready": return resources, None, None
                preview = self.service.preview(resources.selection, settings,
                    qualification_path=self.qualification_path, should_cancel=lambda: job.cancel_requested)
                if not preview.ready: return resources, preview, None
            prepared = self.service.prepare(preview, Path(request["output_root"]),
                request["run_name"], qualification_path=self.qualification_path,
                should_cancel=lambda: job.cancel_requested)
            return resources, preview, prepared
        def done(value):
            if generation != self._generation:
                self._failed("Selections changed during preparation. The retained preparation needs review."); return
            resources, preview, prepared = value
            if resources is not None:
                self._resource_preparation = resources
                self._selection = resources.selection
            if preview is not None: self._preview = preview
            self._prepared = prepared
            self._show_storage()
            if prepared is None:
                self.review.setText("Model preparation remains protected. Review the storage result and readiness before preparing the exact run.")
                self.status.setText(resources.message if resources is not None else "Preparation needs review.")
                return
            self.review.setText("Prepared exact run: " + str(prepared.plan.destination) +
                "\nFingerprint: " + prepared.plan.fingerprint +
                "\nRetained review: " + str(prepared.preparation_root / "anima-review.json") +
                "\nStart will use local GPU; no checkpoint resume or output-quality claim is available.")
            self.status.setText("Run prepared. Check the exact destination, settings and consequences before Start.")
            self._publish_review()
        self._task_start("Preparing exact Anima run", work, done)

    def _resource_progress(self, job):
        def report(current, total, message):
            units = max(1, (total + 2**20 - 1) // 2**20) if total else 0
            job.update(units if total and current == total else current // 2**20, units, message)
        return report

    def _show_storage(self):
        capacity = getattr(self._cache_review, "capacity", None)
        victims = getattr(capacity, "victims", ())
        show_cleanup = bool(victims and self._resource_receipt is None)
        self.storage_cleanup_summary.setVisible(show_cleanup)
        self.storage_cleanup_summary.setText(f"Fast copies to remove for this run: {len(victims)}. "
            "Archive originals remain. Review their paths and usage below before preparing." if show_cleanup else "")
        lines = []
        if self._cache_review is not None:
            review = self._cache_review
            lines.extend((review.message, f"New copy bytes: {review.new_bytes:,}"))
            from .model_capacity_review import capacity_review_text
            capacity_text = capacity_review_text(getattr(review, "capacity", None))
            if capacity_text: lines.append(capacity_text)
            for row in review.rows:
                lines.append(f"{row.source} → {row.destination}\n{row.status} · {row.policy} · {row.bytes:,} bytes")
        if self._resource_preparation is not None:
            lines.append(self._resource_preparation.message)
        if self._resource_receipt is not None:
            lines.append("Retained preparation: " + str(self._resource_receipt))
            lines.append("Closing this window retains protection. Discard Preparation explicitly closes this attempt; it never deletes model or output files.")
        self.storage_details.setPlainText("\n\n".join(lines) or "Single-location use. Models stay in place.")
        if self._resource_receipt is not None and self._prepared is None:
            self.sections.setCurrentIndex(2)

    def _choose_resources(self):
        return self._anima_intent(self._choose_resources_after_reading, recovery=True)

    def _choose_resources_after_reading(self):
        context = self.anima_handoff_context()
        path, _ = QFileDialog.getOpenFileName(self, "Open Retained Model Preparation", "",
            "Anima resources (anima-resources.json)")
        if path and self.confirm_anima_handoff(context): self._open_resource_preparation_after_reading(path)

    def open_resource_preparation(self, path):
        return self._anima_intent(lambda: self._open_resource_preparation_after_reading(path), recovery=True)

    def _open_resource_preparation_after_reading(self, path):
        path = Path(path)
        if not path.is_absolute() or self._task is not None: return
        if self._resource_receipt is not None and not (self._anima_source_held
                and self._prepared is None and not self._run_attempted and path == self._resource_receipt): return
        self._resource_receipt = path
        def work(job):
            resources = self.service.open_resources(path, should_cancel=lambda: job.cancel_requested)
            package = self.service.packages.verify(resources.selection.package_path,
                should_cancel=lambda: job.cancel_requested)
            if not package.valid: raise ValueError("The preparation's original package is unavailable or changed.")
            defaults, explanation = anima_package_settings(package)
            preview = (self.service.preview(resources.selection, resources.settings,
                qualification_path=self.qualification_path, should_cancel=lambda: job.cancel_requested)
                if resources.status == "ready" else None)
            return resources, package, explanation, preview
        def done(value):
            resources, package, explanation, preview = value
            self.package, self._package_issue = package, ""
            self.package_note.setText(explanation)
            if getattr(resources, "review_path", None) is not None:
                self._queue_anima_retained_entry(resources.review_path)
                return
            selected, settings = resources.selection, resources.settings
            self._restoring_resources = True
            try:
                for key, value in (("source_root", selected.source_path), ("environment_root", selected.environment_root),
                    ("python_base_root", selected.python_base_root), ("output_root", path.parent.parent)):
                    self.fields[key].setText(str(value))
                self.run_name.setText("anima-" + uuid4().hex[:8])
                for control, value in ((self.steps, settings.max_steps), (self.resolution, settings.resolution),
                    (self.rank, settings.rank), (self.seed, settings.seed), (self.learning_rate, settings.learning_rate),
                    (self.deadline, settings.timeout_seconds // 60), (self.batch_size, settings.batch_size),
                    (self.accumulation, settings.gradient_accumulation), (self.repeats, settings.repeats)):
                    control.setValue(value)
            finally: self._restoring_resources = False
            self._selection, self._preview, self._resource_preparation = selected, preview, resources
            self._show_storage()
            self.review.setText("Retained model preparation reopened. No training was started. Review readiness before preparing the exact run.")
            self.status.setText(resources.message)
        self._task_start("Opening retained model preparation", work, done)

    def _retry_resources(self):
        return self._anima_intent(self._retry_resources_after_reading, recovery=True)

    def _retry_resources_after_reading(self):
        if self._resource_receipt is None or self._task is not None: return
        path = self._resource_receipt
        def work(job):
            resources = self.service.recover_resources(path, should_cancel=lambda: job.cancel_requested,
                progress=self._resource_progress(job))
            preview = (self.service.preview(resources.selection, resources.settings,
                qualification_path=self.qualification_path, should_cancel=lambda: job.cancel_requested)
                if resources.status == "ready" else None)
            return resources, preview
        def done(value):
            resources, preview = value
            if getattr(resources, "review_path", None) is not None:
                self._queue_anima_retained_entry(resources.review_path)
                return
            self._selection, self._resource_preparation, self._preview = resources.selection, resources, preview
            self._show_storage(); self.status.setText(resources.message)
        self._task_start("Recovering exact model preparation", work, done)

    def _discard_resources(self):
        return self._anima_intent(self._discard_resources_after_reading)

    def _discard_resources_after_reading(self):
        if self._resource_receipt is None or self._task is not None: return
        context = self.anima_handoff_context()
        if QMessageBox.question(self, "Discard This Preparation?",
            "Close this preparation so it cannot start or register an output later. Model and output files remain. "
            "Protection is released only when the owner proves no run or result consumer still needs it.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes: return
        if not self.confirm_anima_handoff(context): return
        def work(job):
            return self.service.cache_discard(self._prepared or self._resource_receipt, outcome=self._outcome)
        def done(value):
            status = value if isinstance(value, str) else value.get("status") if isinstance(value, dict) else value.status
            if status in {"released", "not_created"}:
                self._resource_receipt = self._resource_preparation = self._cache_review = None
                self._run_attempted = False
                self._changed()
                self._show_storage()
                self.status.setText("Preparation closed. Model and output files remain; check readiness for a new run.")
            else:
                self.status.setText("Preparation ownership is still uncertain. Files remain protected; review the retained run and recovery.")
        self._task_start("Closing exact model preparation", work, done)

    def _choose_retained(self):
        return self._anima_intent(self._choose_retained_after_reading, recovery=True)

    def _choose_retained_after_reading(self):
        if self._anima_source_held and self._prepared is not None:
            self._open_retained_review_after_reading(self._prepared.preparation_root / 'anima-review.json')
            return
        context = self.anima_handoff_context()
        selected, _filter = QFileDialog.getOpenFileName(self, "Open Retained Anima Run",
            "", "Anima review (anima-review.json)")
        if selected and self.confirm_anima_handoff(context):
            self._open_retained_review_after_reading(Path(selected))

    def open_retained_review(self, path):
        return self._anima_intent(lambda: self._open_retained_review_after_reading(path), recovery=True)

    def _open_retained_review_after_reading(self, path):
        """Review one selected local receipt after restart, without launching."""
        path = Path(path)
        if self._run_attempted and self._needs_anima_recovery(): return
        if self._anima_source_held and self._prepared is not None and path != self._prepared.preparation_root / 'anima-review.json': return
        if not path.is_absolute():
            self._failed("Choose an absolute retained Anima review path."); return
        def work(job):
            prepared, outcome, qualification = self.service.open_review(path)
            verification = None
            explanation = ""
            if self.package is None:
                verification = self.service.packages.verify(
                    prepared.preview.selection.package_path,
                    should_cancel=lambda: job.cancel_requested)
                if (not verification.valid or verification.package_fingerprint !=
                        prepared.preview.package_fingerprint):
                    raise ValueError("The retained run's original package is unavailable or changed.")
                _defaults, explanation = anima_package_settings(verification)
            receipt = getattr(prepared.preview.selection, "execution_receipt", "")
            resources = self.service.open_resources(receipt, should_cancel=lambda: job.cancel_requested) if receipt else None
            return prepared, outcome, qualification, verification, explanation, resources
        def done(value):
            prepared, outcome, qualification, verification, explanation, resources = value
            self._registered=False
            if verification is not None:
                self.package = verification
                self._package_issue = ""
                self.package_note.setText(explanation)
            if prepared.preview.selection.package_path != Path(self.package.destination):
                self._failed("The retained run belongs to a different selected package."); return
            selected, settings = prepared.preview.selection, prepared.preview.settings
            for key, path_value in (("source_root", selected.source_path),
                    ("environment_root", selected.environment_root),
                    ("python_base_root", selected.python_base_root),
                    ("output_root", Path(prepared.plan.root))):
                self.fields[key].setText(str(path_value))
            self.run_name.setText(prepared.plan.name)
            for control, value_ in ((self.steps, settings.max_steps),
                    (self.resolution, settings.resolution), (self.rank, settings.rank),
                    (self.seed, settings.seed), (self.learning_rate, settings.learning_rate),
                    (self.deadline, settings.timeout_seconds // 60),
                    (self.batch_size, settings.batch_size),
                    (self.accumulation, settings.gradient_accumulation),
                    (self.repeats, settings.repeats)):
                control.setValue(value_)
            self.qualification_path = qualification
            self._selection, self._preview, self._prepared = selected, prepared.preview, prepared
            receipt = getattr(selected, "execution_receipt", "")
            self._resource_receipt = Path(receipt) if receipt else None
            self._resource_preparation, self._cache_review = resources, None
            self._show_storage()
            self._outcome, self._verified = outcome, None
            self._run_attempted = outcome is not None or resources is not None and (resources.phase != "bound" or resources.status != "ready")
            if outcome is None and self._run_attempted:
                self.review.setText("The retained execution owner has not proved this run is ready to start. Keep its preparation and check recovery; nothing was restarted.")
                self.status.setText("Execution ownership needs review. Missing process output is not proof of a safe restart.")
            elif outcome is None:
                self.review.setText("Retained preparation reopened. Confirm its exact fingerprint and current qualification before Start: " + prepared.plan.fingerprint)
                self.status.setText("No native run was started for this retained preparation.")
            else:
                self.review.setText("Retained Anima run: " + outcome.status +
                    ". Review recovery or verify a stopped output. Nothing was restarted.")
                self.status.setText(outcome.message[:1000])
            self._publish_review()
        self._task_start("Opening retained Anima review", work, done,return_scope={'review_path':path})

    def _start_run(self):
        return self._anima_intent(self._start_run_after_reading)

    def _start_run_after_reading(self):
        if self._prepared is None or self._run_attempted or not self.acknowledge.isChecked(): return
        self._run_attempted = True
        self._stop_event.clear()
        prepared = self._prepared
        def work(job):
            return self.service.execute(prepared, prepared.plan.fingerprint, self.jobs,
                qualification_path=self.qualification_path,
                should_cancel=lambda: self._stop_event.is_set() or job.cancel_requested)
        def done(outcome):
            if outcome.status == "held":
                self._run_attempted = False; self._outcome = None
                self.review.setText("The GPU was unavailable before submission. The exact preparation remains protected; retry Start when ready.")
                self.status.setText(outcome.message[:1000]); self._publish_review(); return
            self._outcome = outcome
            self.status.setText(outcome.message[:1000])
            if outcome.status == "exited_unverified":
                self.review.setText("The process stopped. Verify the exact output and input receipts before registration.")
            else:
                self.review.setText("The run did not produce a verified model. Retain its workspace; Check Recovery can confirm stopped ownership without restarting training.")
            self._publish_review()
        self._task_start("Running Anima training", work, done)

    def _stop(self):
        return self._anima_intent(self._stop_after_reading, recovery=True, allow_active=True)

    def _stop_after_reading(self):
        self._stop_event.set()
        self.status.setText("Stopping the owned process tree; waiting for a verified stop…")

    def _recover(self):
        return self._anima_intent(self._recover_after_reading, recovery=True)

    def _recover_after_reading(self):
        if self._prepared is None: return
        if self._outcome is None:
            if not self._run_attempted: return
            prepared = self._prepared
            def inspect(job):
                restored, outcome, _qualification = self.service.open_review(
                    prepared.preparation_root / "anima-review.json")
                if (restored.plan.fingerprint != prepared.plan.fingerprint
                        or restored.preparation_root != prepared.preparation_root
                        or restored.preview.selection.package_path != prepared.preview.selection.package_path):
                    raise ValueError("The retained Anima review belongs to another preparation.")
                if outcome is None:
                    receipt = getattr(restored.preview.selection, "execution_receipt", "")
                    if receipt:
                        return self.service.open_resources(receipt, should_cancel=lambda: job.cancel_requested)
                    return None
                if job.cancel_requested:
                    raise InterruptedError("Recovery check cancelled.")
                return self.service.recover(restored, outcome.journal_tip)
            def checked(value):
                if hasattr(value, "phase"):
                    self._resource_preparation = value
                    if value.phase == "bound" and value.status == "ready":
                        self._run_attempted = False
                        self.review.setText("The owner confirms this exact run is unsubmitted. Its preparation remains protected; retry Start when ready.")
                        self.status.setText("Exact unsubmitted preparation restored. No training restarted.")
                    else:
                        self.review.setText("The execution owner has not proved a safe restart or release. Keep the retained preparation and recovery evidence.")
                        self.status.setText("Execution ownership remains uncertain; files stay protected.")
                    self._show_storage(); self._publish_review()
                elif value is None:
                    retained = self._anima_active_return['context']['prepared'] if self._anima_active_return else self._prepared
                    self._selection = self._preview = self._prepared = None
                    self._run_attempted = False
                    self.acknowledge.setChecked(False)
                    self.review.setText("No process reservation was found for this exact retained preparation. Return to Setup, check the selected resources, and prepare a new run name.")
                    self.status.setText("No run launched. The original preparation remains on disk; a new readiness check is required.")
                    self._notify_anima_review({"prepared": retained, "outcome": None, "registered": False})
                else:
                    self._outcome = value
                    self.status.setText(value.message[:1000])
                    self.review.setText("Exact retained process checked. No training was restarted; review the stopped output or preserve this run's recovery state.")
                    self._publish_review()
            self._task_start("Checking retained Anima launch and process", inspect, checked)
            return
        if not self._outcome.journal_tip: return
        def work(job):
            return self.service.recover(self._prepared, self._outcome.journal_tip)
        def done(value):
            self._outcome = value
            self.status.setText(value.message[:1000])
            self.review.setText("Recovery confirmed the process tree stopped. It did not restart training or register an output."
                if value.tree_stopped is True else "Recovery has not confirmed a stopped process tree. Keep this exact run and its recovery evidence; nothing was restarted.")
            self._publish_review()
        self._task_start("Checking retained Anima recovery", work, done)

    def _verify(self):
        return self._anima_intent(self._verify_after_reading)

    def _verify_after_reading(self):
        if self._prepared is None or self._outcome is None: return
        def work(job):
            return self.service.verify_result(self._prepared, self._outcome,
                should_cancel=lambda: job.cancel_requested)
        def done(verified):
            self._verified = verified
            self.status.setText("Exact output and process evidence verified. Registration still requires a separate action.")
            self.review.setText("Verified Anima LoRA: " + verified.output_id +
                "\nDiT tensor count: " + str(verified.tensor_count) +
                "\nOutput quality: unmeasured. The selected package and source files remain unchanged.")
        self._task_start("Verifying stopped Anima output", work, done)

    def _register(self):
        return self._anima_intent(self._register_after_reading)

    def _register_after_reading(self):
        if self._verified is None: return
        def work(job):
            expected = self.registry.snapshot()[1]
            return self.service.register(self._verified, expected,
                qualification_path=self.qualification_path,
                should_cancel=lambda: job.cancel_requested)
        def done(resource_id):
            self._registered = True
            self.status.setText("Verified Anima LoRA registered with exact package and model lineage.")
            self._notify_anima_registration(resource_id)
            self._publish_review()
        self._task_start("Registering verified Anima LoRA", work, done)

    def _actions(self, *_):
        busy = (self._task is not None or self._anima_finish_busy
            or self._anima_reading_busy or self._anima_intent_busy
            or self._anima_source_held or self._anima_acknowledgement_held)
        running = self._task is not None and self._operation == "Running Anima training"
        protected = self._resource_receipt is not None
        try:
            self._request()
            request_complete = True
        except ValueError:
            request_complete = False
        for widget in (*self.fields.values(), *self._choose_buttons, self.run_name,
                       self.rank, self.deadline):
            widget.setEnabled(not busy and not self._run_attempted and not protected)
        self.saved_button.setEnabled(not busy and not self._run_attempted and not protected and callable(self.saved_setup))
        self.open_trainer_setup_button.setEnabled(not busy and not self._run_attempted and not protected and callable(self.saved_setup))
        self.open_button.setEnabled(not busy and not protected)
        self.open_resources_button.setEnabled(not busy and not protected and not self._run_attempted)
        self.retry_resources_button.setEnabled(not busy and protected and not self._run_attempted and self._prepared is None)
        self.discard_resources_button.setEnabled(not busy and protected)
        self.retry_resources_button.setVisible(protected and self._prepared is None)
        self.discard_resources_button.setVisible(protected)
        self.preview_button.setEnabled(not busy and not self._run_attempted and not protected
            and not self._package_issue and request_complete)
        self.preview_button.setToolTip("Check the selected package, trainer and model resources."
            if request_complete else
            "Use Saved Training Setup or enter local trainer folders and a run name first.")
        storage_ready = ((not protected and (self._cache_review is None or self._cache_review.ready))
            or protected and getattr(self._resource_preparation, "status", "") == "ready")
        capacity = getattr(self._cache_review, "capacity", None)
        self.prepare_button.setText("Make Room and Prepare" if not protected and capacity and capacity.victims
            else "Prepare Exact Run")
        self.prepare_button.setEnabled(not busy and not self._run_attempted and storage_ready and bool(getattr(self._preview, "ready", False)))
        self.start_button.setEnabled(not busy and not self._run_attempted and self._prepared is not None and self._outcome is None
            and self.acknowledge.isChecked())
        self.stop_button.setEnabled(running and not self._anima_intent_busy and not self._stop_event.is_set())
        missing_outcome = self._run_attempted and self._prepared is not None and self._outcome is None
        self.recover_button.setEnabled(not busy and (missing_outcome or
            self._outcome is not None and bool(self._outcome.journal_tip)
            and self._outcome.status != "exited_unverified"))
        self.verify_button.setEnabled(not busy and self._outcome is not None
            and self._outcome.status == "exited_unverified" and self._verified is None)
        self.register_button.setEnabled(not busy and self._verified is not None and not self._registered)
        self.prepare_button.setVisible(bool(getattr(self._preview, "ready", False)) and self._prepared is None)
        self.start_button.setVisible(self._prepared is not None and self._outcome is None
            and not self._run_attempted and not running)
        self.stop_button.setVisible(running)
        self.recover_button.setVisible(missing_outcome or
            self._outcome is not None and self._outcome.status != "exited_unverified")
        self.verify_button.setVisible(self._outcome is not None and self._outcome.status == "exited_unverified" and self._verified is None)
        self.register_button.setVisible(self._verified is not None and not self._registered)
        interaction_busy=(self._task is not None or self._anima_finish_busy
            or self._anima_reading_busy or self._anima_intent_busy)
        reviewable=self._reviewable_anima_return() if self._anima_acknowledgement_held else None
        self.review_return_button.setVisible(reviewable is not None)
        self.review_return_button.setEnabled(not interaction_busy and reviewable is not None)
        primary=not interaction_busy and reviewable is not None
        if bool(self.review_return_button.property('primary'))!=primary:
            self.review_return_button.setProperty('primary',primary)
            self.review_return_button.style().unpolish(self.review_return_button)
            self.review_return_button.style().polish(self.review_return_button)
        if self._anima_acknowledgement_held or self._anima_source_held:
            self.open_button.setEnabled(not interaction_busy and not protected)
            self.recover_button.setEnabled(not interaction_busy and self._prepared is not None)
            self.retry_resources_button.setEnabled(not interaction_busy and protected and self._prepared is None)
        self.open_button.setText('Reopen Exact Run' if self._anima_source_held and self._prepared is not None else 'Open Retained Run…')
        self.open_resources_button.setText('Reopen Exact Preparation…' if self._anima_source_held and protected else 'Open Preparation…')
        if self._anima_source_held:
            self.retry_resources_button.setEnabled(False)
            self.recover_button.setEnabled(not interaction_busy and self._prepared is not None
                and (self._run_attempted or self._outcome is not None))
            self.open_resources_button.setEnabled(not interaction_busy and protected
                and self._prepared is None and not self._run_attempted)
            self.open_button.setEnabled(not interaction_busy and
                (not protected or self._prepared is not None and
                    (not self._run_attempted and self._outcome is None or not self._needs_anima_recovery())))
        if self._run_attempted and self._needs_anima_recovery():
            self.open_button.setEnabled(False)  # Preserve the unresolved run before choosing another.
        self._anima_workflow_step(interaction_busy, request_complete)

    def _anima_workflow_step(self, busy, request_complete):
        target = None
        if busy:
            text = 'Current work is owned here. Wait for its result; Close requests a safe stop.'
            if self.stop_button.isEnabled(): target = self.stop_button
        elif self._anima_source_held:
            text = 'Choices changed during owned work. Known run evidence is retained. Check exact recovery or reopen the retained review before continuing.'
            target = (self.recover_button if self.recover_button.isEnabled() else
                self.open_resources_button if self.open_resources_button.isEnabled() else self.open_button)
        elif self.review_return_button.isEnabled():
            text = 'Review the returned result without repeating its operation.'; target = self.review_return_button
        elif self._anima_acknowledgement_held or self._needs_anima_recovery():
            text = 'Keep this exact run. Check Recovery before another launch.'; target = self.recover_button
        elif self._registered:
            text = 'Registration complete. The verified LoRA is in Models & Guidance; image quality remains unmeasured.'
        elif self.register_button.isEnabled():
            text = 'Output verified. Register the LoRA with its package and model lineage.'; target = self.register_button
        elif self.verify_button.isEnabled():
            text = 'The run stopped. Verify its exact output before registration.'; target = self.verify_button
        elif self._prepared is not None:
            text = 'Exact run prepared. Review its fingerprint and settings, then confirm the checkbox before Start.'
            target = self.start_button
        elif self.retry_resources_button.isEnabled():
            text = 'Model preparation is retained. Review Model Preparation and retry its exact recovery.'; target = self.retry_resources_button
        elif self.prepare_button.isEnabled():
            text = 'Readiness checked. Prepare the exact run; this may copy model resources but does not launch training.'; target = self.prepare_button
        elif request_complete:
            text = 'Check the selected package, trainer, qualification and model resources.'; target = self.preview_button
        else:
            text = 'Load a reviewed trainer from Local Setup and choose a run destination and name.'
            target = self.saved_button if self.saved_button.isEnabled() else self.open_trainer_setup_button
        self.workflow.setText(text)
        for button in (self.saved_button, self.open_trainer_setup_button, self.preview_button,
                self.open_button, self.prepare_button, self.start_button, self.stop_button,
                self.recover_button, self.review_return_button, self.verify_button,
                self.register_button, self.retry_resources_button, self.open_resources_button):
            primary = button is target and button.isEnabled()
            if bool(button.property('primary')) != primary:
                button.setProperty('primary', primary)
                button.style().unpolish(button); button.style().polish(button)

    def reject(self):
        self.done(QDialog.Rejected)

    def done(self,result):
        if self._anima_result_delivered or self._anima_reading_busy or self._anima_intent_busy:return
        if not self._finish_anima_reading():return
        if self._task is not None or self._anima_finish_busy:
            if result==QDialog.Rejected:
                self._closing=True
                self._stop_event.set()
                if (self._task is not None and self._operation!='Running Anima training'
                        and self._task.job_id and not self._anima_cancel_requested):
                    self._anima_cancel_requested=True
                    self.jobs.cancel(self._task.job_id)
                self.status.setText('Stopping current work before closing;waiting for the original outcome…')
            else:self.status.setText('Anima work is still owned. Wait,or choose Close to request a safe stop.')
            return
        if self._needs_anima_recovery():
            self._closing=False
            if self._anima_acknowledgement_held:
                self.status.setText('Completion held; preserve the retained result and errors.')
            else:
                self.review.setText('The process outcome is not proven. Keep this exact retained '
                    'review and choose Check Recovery. A status label is not proof of a stopped process.')
                self.status.setText('Completion held; Check Recovery for this exact run.')
            self._actions();return
        self._closing=False
        self._anima_result_delivered=True
        QDialog.done(self,result)

    def _needs_anima_recovery(self):
        if self._anima_acknowledgement_held:return True
        if not self._run_attempted and self._outcome is None:return False
        return (self._prepared is None or type(self._outcome) is not TrainingProcessResult
            or self._outcome.destination!=self._prepared.plan.destination
            or self._outcome.tree_stopped is not True)

    def anima_handoff_context(self):
        """Snapshot current choices without reading files, models or qualification data."""
        return (self._anima_return_context(),
            (self.jobs, self.saved_setup, self._outcome, self._resource_preparation, self._cache_review),
            deepcopy((getattr(self.package, 'manifest', None),
                getattr(self.package, 'destination', None), getattr(self.package, 'package_fingerprint', None))),
            (tuple((key, line.text()) for key, line in self.fields.items()), self.run_name.text(),
                self.acknowledge.isChecked(), self._run_attempted, self._registered))

    def _hold_anima_source(self):
        self._anima_source_held = (self._task is not None or self._prepared is not None
            or self._resource_receipt is not None or self._run_attempted or self._anima_acknowledgement_held)
        self._closing = False
        self.review.setText('Choices changed during owned work. Current edits and known run evidence '
            'are retained. Check exact recovery or reopen the retained review; the earlier action will not replay.'
            if self._anima_source_held else 'Choices changed while deciding this action. Current edits '
            'were kept. Review them and choose the action again; the earlier request will not replay.')
        self.status.setText('Source changed; the earlier action was abandoned.')
        self._actions()

    def confirm_anima_handoff(self, context):
        if not self._finish_anima_reading(): return False
        now = self.anima_handoff_context()
        matches = (self._anima_return_context_current(context[0])
            and all(a is b for a, b in zip(now[1], context[1])) and now[2:] == context[2:])
        if not matches:
            self._hold_anima_source()
            return False
        return not self._anima_result_delivered and not self._closing

    def _anima_intent(self, action, *, context=None, recovery=False, allow_active=False):
        if (self._anima_intent_busy or self._anima_reading_busy or self._anima_finish_busy
                or self._anima_result_delivered or self._closing
                or self._task is not None and not allow_active
                or (self._anima_source_held or self._anima_acknowledgement_held) and not recovery):
            return False
        context = self.anima_handoff_context() if context is None else context
        self._anima_intent_busy = True
        try:
            self._actions()
            if not self.confirm_anima_handoff(context): return False
            action()
            return True
        finally:
            self._anima_intent_busy = False; self._actions()
            pending = self._anima_setup_result_pending
            self._anima_setup_result_pending = None
            if pending is not None: self._apply_anima_setup_result(*pending)

    def _finish_anima_reading(self):
        if self._anima_reading_busy:return False
        from .learning_help_search import close_learning_libraries
        self._anima_reading_busy=True
        try:
            def readers():
                return tuple(c for c in self.findChildren(QDialog)
                    if c.property('collectigenLearningLibraryOwner') or c.property('collectigenLearningSearchOwner'))
            before=readers()
            try:ready=bool(close_learning_libraries(self)) and not any(c not in before for c in readers())
            except Exception:ready=False
        finally:self._anima_reading_busy=False
        if not ready:
            self._closing=False
            self.status.setText('Finish or save independent reading,then choose the Anima action or Close again. '
                'Known work remains retained;closing a reader never replays the earlier request.')
        return ready

    def closeEvent(self, event):
        event.ignore();self.reject()
