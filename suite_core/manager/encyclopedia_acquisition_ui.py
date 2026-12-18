"""Applications acquisition decisions; the host retains the executor/root owner.

This panel never constructs installation authority. Production integration must
inject the qualified root-bound service; unavailable admission stays visible.
"""
from collections.abc import Callable
from queue import SimpleQueue, Empty
from threading import Event
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QWidget, QLabel, QPushButton, QCheckBox, QHBoxLayout, QPlainTextEdit, QGroupBox, QVBoxLayout, QMessageBox, QSizePolicy, QToolButton, QTextBrowser, QProgressBar

from .ui_cards import compact_action, workspace_layout, workspace_heading, disclosure_panel


class _ReleaseNotes(QTextBrowser):
    def loadResource(self, resource_type, url):
        # Publisher text must never read local images or fetch embedded resources.
        return None


def _primary_action(button, enabled):
    if button.property('primary') != enabled:
        button.setProperty('primary', enabled)
        button.style().unpolish(button); button.style().polish(button); button.update()


class EncyclopediaAcquisitionPanel(QWidget):
    release_channel = 'beta'

    def __init__(self, service, executor, *, parent=None, connection_changed=None, recovery_only=False, return_to_applications=None):
        super().__init__(parent)
        self.service, self.executor = service, executor
        self.connection_changed = connection_changed
        self.return_to_applications = return_to_applications
        self.recovery_only = recovery_only
        self.update_hold: Callable[[], str] = lambda: ''
        # Optional opt-in follow-latest hook. It returns a ForwardDecision from
        # core.manager_forward_update or None. The default is no consent: every
        # update waits for the existing confirmation dialog.
        self.follow_opportunity: Callable[[], object] = lambda: None
        self.follow_armed = False
        # Idle-check settlement: the Manager lifecycle sets this while an idle
        # release check is in flight, so a duplicate idle notification coalesces
        # instead of starting a second stock check.
        self.idle_check_pending = False
        self.idle_check_settled: Callable[[], None] | None = None
        self.future = self.operation = self.reviewed = self.offer = self.installed = None
        self.observation_stale = False
        self.publication_pending = False
        self.reconcile_queued = False
        self.closing = False
        self.cancel = Event()
        self.progress = SimpleQueue()
        self.confirming = False
        self.check_attempted = False
        self.settlement_guidance = None
        self.started_at = None
        layout = workspace_layout(self)
        title = workspace_heading("Tag Encyclopedia")
        from qt_app.navigation_icons import navigation_icon
        heading = QHBoxLayout(); icon = QLabel(); icon.setPixmap(navigation_icon('Tag Encyclopedia').pixmap(32,32))
        heading.addWidget(icon); heading.addWidget(title,1); layout.addLayout(heading)
        scope = QLabel(self.scope_text())
        scope.setWordWrap(True); layout.addWidget(scope)
        self.status = QLabel(self.initial_status_text() if service.install_available else
            "Installation is unavailable in this root. Use the existing reader connection controls.")
        self.status.setWordWrap(True); layout.addWidget(self.status)
        self.status.setTextFormat(Qt.PlainText)
        self.activity = QProgressBar(self)
        self.activity.setObjectName('readerInstallProgress')
        self.activity.setAccessibleName('Reader setup progress')
        self.activity.setRange(0, 0); self.activity.hide()
        layout.addWidget(self.activity)
        self.elapsed = QLabel(self); self.elapsed.hide(); layout.addWidget(self.elapsed)
        self.version_summary = QLabel("No reader selected."); self.version_summary.setWordWrap(True)
        layout.addWidget(self.version_summary)
        self.destination = QLabel(""); self.destination.setWordWrap(True); layout.addWidget(self.destination)
        self.release_notes = _ReleaseNotes(self); self.release_notes.setPlainText("Available reader notes will appear here.")
        self.release_notes.setOpenLinks(False); self.release_notes.setOpenExternalLinks(False)
        self.release_notes.setMinimumHeight(100); self.release_notes.setMaximumHeight(180)
        notes = self.notes_container = disclosure_panel("What's New", self.release_notes); layout.addWidget(notes)
        self.notes_toggle = notes.findChild(QToolButton)
        self.details = QPlainTextEdit("Release checks contact the first-party publisher. Installation requires your confirmation.",self)
        self.details.setReadOnly(True); self.details.setMaximumHeight(160)
        technical = self.details_container = disclosure_panel("Details", self.details); layout.addWidget(technical)
        self.technical = technical.findChild(QToolButton)
        self.technical.toggled.connect(lambda _checked: self.render())
        layout.addStretch()
        row = self.footer = QHBoxLayout()
        self.refresh = compact_action(QPushButton("Check Again"))
        self.install = compact_action(QPushButton("Install"))
        self.stop = compact_action(QPushButton("Cancel"))
        self.retry_save = compact_action(QPushButton("Retry save connection"))
        self.recover = compact_action(QPushButton("Recover installation"))
        self.health_accept = compact_action(QPushButton("Check app status"))
        self.return_action = compact_action(QPushButton('Return to Applications'))
        self.return_action.clicked.connect(lambda: self.return_to_applications() if self.return_to_applications is not None else None)
        self.run_recovery_reader = compact_action(QPushButton('Run reader to finish setup')) if recovery_only else None
        self.health_accept.setToolTip("Check the saved reader's setup. Run the reader and close its window normally; setup finishes automatically when that exact run is confirmed.")
        for button in (self.install, self.refresh, self.stop):
            row.addWidget(button)
        for button in (self.retry_save, self.recover, self.health_accept):
            row.addWidget(button)
        row.addWidget(self.return_action)
        row.addStretch(); layout.insertLayout(5, row)
        QWidget.setTabOrder(self.refresh, self.install)
        QWidget.setTabOrder(self.install, self.stop)
        QWidget.setTabOrder(self.stop, self.return_action)
        QWidget.setTabOrder(self.return_action, self.technical)
        if recovery_only:
            row.insertWidget(3,self.run_recovery_reader)
            self.run_recovery_reader.clicked.connect(lambda:self._start(
                'Running the original reader; close its window normally to finish setup',self.service.run_reader))
        self.recovery_confirm = QCheckBox("Restore the previous app state and connection. Keep catalogs and images.")
        self.recovery_confirm.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        layout.insertWidget(layout.count()-2,self.recovery_confirm)
        self.refresh.clicked.connect(self.refresh_releases)
        self.install.clicked.connect(self.install_reviewed)
        self.stop.clicked.connect(self.request_cancel)
        self.retry_save.clicked.connect(self.retry_connection)
        self.recover.clicked.connect(self.recover_installation)
        self.health_accept.clicked.connect(self.reconcile_launch)
        self.recovery_confirm.toggled.connect(self.render)
        self.timer = QTimer(self); self.timer.setInterval(100)
        self.timer.timeout.connect(self.poll); self.timer.start()
        if recovery_only:
            title.setText('Tag Encyclopedia needs attention')
            scope.setText('Keep this window open while the original update is held. Check its status, then use an available recovery action. Your catalog is not changed by these controls.')
            self.status.setText('Check app status to review the held update. No operation will be repeated automatically.')
            self.status.setTextFormat(Qt.PlainText)
            self.details.setPlainText(service.failure_details)
            notes.hide(); self.version_summary.hide(); self.destination.hide()
            for widget in (self.refresh,self.install,self.stop):
                widget.hide()
            self.health_accept.setToolTip('Check the original held update and its recovery requirements. This does not launch a reader or declare it healthy.')
        self.render()

    @property
    def close_held(self):
        # Completed Future stays retained until its UI result is reconciled.
        return self.confirming or self.future is not None or bool(getattr(self.executor, "close_held", False))

    def scope_text(self):
        return "The Tag Encyclopedia reader lets you browse your tags and categories. Install the reader app here; your catalogs and images stay separate. You choose when to open it."

    def initial_status_text(self):
        return "Choose Find reader to check for the app. App files are downloaded only after you confirm Install."

    def observation_text(self):
        selected = None if self.installed is None else self.installed.selected
        return ("Reader installation has not been checked." if self.installed is None else
            "No reader installed." if selected is None else
            "Installed reader: " + selected.version + (" — setup needs a normal reader close." if self.installed.phase == 'activated' else ""))

    def available_version_label(self):
        return "Available reader: "

    def package_review_name(self):
        return "Reader"

    def application_name(self):
        return "reader"

    def progress_phase_text(self, phase):
        return phase

    def download_progress_text(self, percent, size):
        return f"Downloading {self.application_name()}: {percent}% of {size/(1024*1024):.1f} MB. Installation has not finished."

    def installation_title(self, verb):
        return verb + " Tag Encyclopedia"

    def first_check_label(self):
        return "Find reader"

    def preserved_data_text(self):
        return "Your catalogs and images will not be changed."

    def available_status_text(self, offer):
        return f"Reader {offer.release.software_version} is available. Choose Install or Update to review it."

    def empty_release_status_text(self):
        return ("No installable reader was found on this channel. Check Again later." if self.installed.selected is None else
            "No newer reader was found on this channel.")

    def _start(self, operation, work):
        if self.close_held or self.closing:
            return False
        self.cancel = Event()
        self.operation = operation
        if operation not in ('Checking recovery options', 'Checking cancellation outcome'):
            self.settlement_guidance = None
        self.started_at = monotonic()
        self.status.setText(f"{operation}. Please wait.")
        self.activity.setRange(0, 0)
        self.activity.setVisible(True)
        try:
            self.future = self.executor.submit(work)
        except Exception as error:
            self.operation = None
            self.follow_armed = False
            self.status.setText(
                "Saving could not start. Choose Retry Save; the installed app files are retained."
                if operation == "Saving installed connection" else
                "Recovery could not start. Confirm recovery again, then choose Recover installation. Your installation is unchanged."
                if operation == "Recovering installation" else
                "Could not start. Choose Check Again to retry; your installation is unchanged.")
            self.details.setPlainText(str(error))
            self.render()
            self._settle_idle_check()
            return False
        self.render()
        return True

    def refresh_releases(self, from_idle_check=False):
        if self.recovery_only:
            return False
        if self.close_held or self.closing:
            return False
        self.check_attempted = True
        self.follow_armed = False
        if not from_idle_check and self.idle_check_pending:
            # A user-requested check supersedes the idle one; settle the ledger
            # so a later idle moment can still run.
            self._settle_idle_check()
        self.idle_check_pending = bool(from_idle_check)
        self.offer = self.reviewed = None
        self.observation_stale = self.installed is not None
        return self._start("Refreshing releases", lambda: (self.service.discover(channel=self.release_channel,
            should_cancel=self.cancel.is_set), self.service.observe()))

    def _settle_idle_check(self):
        """Report one idle check as settled; a duplicate pass may run later."""
        if not self.idle_check_pending:
            return
        self.idle_check_pending = False
        callback, self.idle_check_settled = self.idle_check_settled, None
        if callback is not None:
            try:
                callback()
            except Exception:
                pass

    def review_installation(self):
        if self.recovery_only:
            return
        hold = self.update_hold()
        if hold:
            self.follow_armed = False
            self.status.setText(hold)
            self.render()
            return
        if self.offer is not None:
            offer = self.offer
            self._start("Reviewing installation", lambda: self.service.review(
                offer, should_cancel=self.cancel.is_set))

    def install_reviewed(self):
        if self.recovery_only:
            return
        if self.offer is None or self.close_held or self.closing:
            return
        self.reviewed = None
        self.review_installation()

    def _follow_decision(self):
        hook = self.follow_opportunity
        if hook is None:
            return None
        try:
            return hook()
        except Exception:
            return None

    def _arm_follow(self):
        """Start the stock review only when the opt-in decision allows it."""
        decision = self._follow_decision()
        if decision is None or self.offer is None:
            return False
        explanation = getattr(decision, 'explanation', '')
        if not getattr(decision, 'allowed', False):
            if getattr(decision, 'opted_in', False):
                self.status.setText(explanation)
            return False
        self.follow_armed = True
        self.status.setText(explanation + ' Cancel stops before files are replaced.')
        return True

    def _follow_still_allowed(self):
        decision = self._follow_decision()
        return decision is not None and getattr(decision, 'allowed', False)

    def _start_install(self, confirmation):
        self.reviewed = None
        phase_options = ({'phase_progress': lambda value: self.progress.put(('phase', value))}
            if getattr(self.service, 'phase_progress_supported', False) else {})
        self._start("Installing reviewed package", lambda: self.service.install(confirmation,
            confirmed=True, should_cancel=lambda: self.cancel.is_set() or bool(self.update_hold()),
            progress=lambda *values: self.progress.put(values), **phase_options))

    def confirm_installation(self, reviewed):
        offer = reviewed.offer
        current = None if self.installed is None else self.installed.selected
        verb = "Update" if current is not None else "Install"
        box = QMessageBox(self); box.setWindowTitle(self.installation_title(verb))
        box.setIcon(QMessageBox.Question); box.setTextFormat(Qt.PlainText)
        box.setText(f"{verb} {self.application_name()} {offer.release.software_version}?")
        before = "None installed" if current is None else current.version
        consequence = (f"{self.package_review_name()} must be closed before executable replacement." if current is not None else
            f"{self.package_review_name()} will not open automatically.")
        compatibility = ("\n\nCompatibility will be checked before installation. Confirm to download this exact package and install only if compatible."
            if getattr(self.service, "standalone_compatibility", False) else "")
        box.setInformativeText(f"Current {self.application_name()}: {before}\nDownload: {offer.release.artifact.size_bytes / (1024*1024):.1f} MB\n"
            f"\n{self.preserved_data_text()} {consequence}{compatibility}")
        box.setDetailedText(f"Installation folder: {reviewed.destination}\nPackage SHA256: {offer.release.artifact.sha256}")
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No); box.setDefaultButton(QMessageBox.No)
        box.button(QMessageBox.Yes).setText(verb); box.button(QMessageBox.No).setText("Cancel")
        return box.exec() == QMessageBox.Yes

    def retry_connection(self):
        if self.recovery_only and not self.service.can_retry:
            return
        self._start("Saving installed connection", self.service.retry_connection)

    def recover_installation(self):
        if self.recovery_only and not self.service.can_recover:
            return
        if not self.recovery_confirm.isChecked():
            return
        self.recovery_confirm.setChecked(False)
        self._start("Recovering installation", lambda: self.service.recover(confirmed=True))

    def _check_app_status(self):
        return self.service.reconcile_launch()

    def reconcile_launch(self):
        if not self.service.install_available or self.closing:
            return
        if self.close_held:
            self.reconcile_queued = True
            return
        self.reconcile_queued = False
        self._start("Checking app status", self._check_app_status)

    def request_cancel(self):
        self.reconcile_queued = False
        if self.close_held:
            self.cancel.set()
            self.activity.setRange(0, 0)
            self.status.setText("Cancellation requested. Keep this window open while the operation finishes.")
            self.stop.setToolTip("Downloading or preparing files can stop. If publication has started, setup settles safely before closing.")
            self.stop.setEnabled(False)

    def poll(self):
        if self.future is not None and self.started_at is not None:
            self.elapsed.setText(f"Elapsed: {int(monotonic() - self.started_at)} seconds")
        while True:
            try:
                values = self.progress.get_nowait()
            except Empty:
                break
            if not self.cancel.is_set():
                if len(values)==2 and values[0]=='phase':
                    self.activity.setRange(0,0)
                    self.status.setText(self.progress_phase_text(values[1]) + '. Please wait.')
                elif len(values)>=2 and type(values[0]) is int and type(values[1]) is int and 0<=values[0]<=values[1] and values[1]>0:
                    percent=max(0,min(100,round(values[0]*100/values[1])))
                    self.activity.setRange(0,100); self.activity.setValue(percent)
                    self.status.setText(self.download_progress_text(percent, values[1]))
                else:
                    self.activity.setRange(0,0)
                    self.status.setText(f"Downloading {self.application_name()}. Installation has not finished.")
        if self.future is None:
            self.render()
            if self.reconcile_queued and not self.close_held:
                self.reconcile_launch()
            return
        if not self.future.done():
            return
        future, operation = self.future, self.operation
        confirmation = None
        recovery_check = None
        follow_next = False
        refreshed = False
        try:
            result = future.result()
            if self.recovery_only:
                self.publication_pending=result.connection_pending
                self.status.setText(result.reason)
            elif operation in ('Checking recovery options', 'Checking cancellation outcome'):
                self.installed = result
                self.observation_stale = False
                self.publication_pending = result.connection_pending
                cancelled = operation == 'Checking cancellation outcome'
                self.status.setText(('Installation stopped. Review the recovery action below.' if cancelled else
                    'Setup was interrupted. Review the available recovery action below.') if result.pending else
                    f'The {self.application_name()} files are retained. Choose Retry Save to finish connecting the app.' if result.connection_pending else
                    self.pending_setup_guidance() if result.phase == 'activated' else
                    'Installation cancelled. Choose Check Again for a fresh review.' if cancelled else
                    self.settlement_guidance or
                    'The operation did not finish. Choose Check Again for a fresh review; your previous installation is retained.')
            elif operation == "Refreshing releases":
                offers, self.installed = result
                self.observation_stale = False
                self.offer = offers[0] if offers else None
                self.publication_pending = self.installed.connection_pending
                empty = self.empty_release_status_text()
                self.status.setText(empty if self.offer is None else
                    self.available_status_text(self.offer) +
                    (" Compatibility will be checked before installation." if getattr(self.service, "standalone_compatibility", False) else ""))
                if self.offer is None: self.release_notes.setPlainText(f"No available {self.application_name()} notes.")
                else: self.release_notes.setMarkdown(self.offer.release_notes)
                refreshed = True
            elif operation == "Reviewing installation":
                self.reviewed = result
                offer = result.offer
                if hasattr(result, 'installed'):
                    self.installed = result.installed; self.observation_stale = False
                folder = Path(result.destination)
                self.destination.setText('')
                self.destination.setToolTip(str(result.destination))
                self.details.setPlainText(f"{self.package_review_name()} {offer.release.software_version}; {offer.release.artifact.size_bytes:,} bytes. Destination: {result.destination}\nTag: {offer.locator.tag if offer.locator is not None else offer.release.component_id.value + '/v' + offer.release.software_version}\nPublisher key: {offer.release.key_id}\nPackage SHA256: {offer.release.artifact.sha256}\n{offer.release_notes}")
                confirmation = result
            else:
                self.installed = result.installed
                self.observation_stale = False
                self.publication_pending = not result.connection_saved
                self.status.setText(self.installation_status_reason(result))
                self.show_installed_details()
                self.details.appendPlainText('\nStatus: ' + self.installation_details_status(result))
                self.offer = self.reviewed = None
                if result.connection_saved and self.connection_changed is not None:
                    self.connection_changed()
        except Exception as error:
            self.reviewed = None
            from core.component_acquisition import AcquisitionCacheFull, ExactOfferHold
            from release_contract import ReleaseContractError
            from suite_core.discovery.component_staging import StagingHold
            from core.encyclopedia_update_binding import StandaloneReaderCompatibilityHold
            if operation in ("Checking app status", "Refreshing releases"):
                self.observation_stale = self.installed is not None
            if operation == "Checking app status":
                self.status.setText("App status check cancelled. Your saved installation is retained." if isinstance(error,InterruptedError) else
                    f"App status is unavailable. Close {self.application_name()} if it is running, then Check app status.")
            elif isinstance(error, ExactOfferHold) and operation in (
                    "Refreshing releases", "Reviewing installation", "Installing reviewed package"):
                self.offer = None
                self.status.setText(
                    f"{self.package_review_name()} installation is held. The published offer does not match "
                    "the release details approved for this Manager build. Your installation is unchanged."
                )
            elif isinstance(error, InterruptedError) and operation == "Reviewing installation":
                self.status.setText("Review cancelled. Your installation is unchanged.")
            elif isinstance(error, InterruptedError) and operation == "Installing reviewed package":
                self.offer = None
                self.status.setText("Installation stopped. Checking whether setup needs recovery.")
                if not self.recovery_only:
                    recovery_check = 'Checking cancellation outcome'
            elif isinstance(error, AcquisitionCacheFull) and operation == "Installing reviewed package":
                self.offer = None
                self.status.setText("The download cache limit has been reached. Restart Manager to use a fresh cache. Your installation is unchanged.")
            elif (isinstance(error, ReleaseContractError)
                    and str(error).endswith("Retry to fetch a fresh copy.")
                    and operation == "Installing reviewed package"):
                self.offer = None
                self.settlement_guidance = ("The cached package could not be verified. Choose Check Again to review and "
                    "download a fresh copy. Your previous installation is retained.")
                self.status.setText(self.settlement_guidance)
                if not self.recovery_only:
                    recovery_check = 'Checking recovery options'
            elif (isinstance(error, StagingHold) and str(error) == 'artifact_exceeds_cache_capacity'
                    and operation == "Refreshing releases"):
                self.offer = None
                self.status.setText("This release exceeds the download size supported by this Manager. No app files were downloaded. Use a compatible Manager or a smaller qualified release.")
            elif operation == "Refreshing releases":
                self.status.setText("The release check could not finish. Your installation is unchanged. Choose Check Again to retry.")
            elif isinstance(error, StandaloneReaderCompatibilityHold):
                self.status.setText("Compatibility could not be confirmed. This package was not installed. Choose Check Again for a new review.")
                self.offer = None
            else:
                self.status.setText(f"{operation} could not finish. Choose Check Again for a fresh review, or recover a pending installation.")
                if operation in ('Reviewing installation', 'Installing reviewed package'):
                    self.offer = None
                if operation == 'Installing reviewed package' and not self.recovery_only:
                    recovery_check = 'Checking recovery options'
            self.details.setPlainText(f"Operation: {operation}\nDiagnostic: {error}")
        finally:
            self.future = self.operation = None
            self.render()
            self._settle_idle_check()
        if refreshed and self.offer is not None and not self.closing:
            follow_next = self._arm_follow()
        if follow_next and not self.closing and not self.cancel.is_set():
            self.install_reviewed()
            return
        if recovery_check is not None and not self.closing:
            self._start(recovery_check, self.service.observe)
            return
        if confirmation is not None and self.cancel.is_set():
            self.reviewed = None
            self.status.setText("Review cancelled. Your installation is unchanged.")
            self.render()
        elif confirmation is not None and not self.closing:
            if self.follow_armed and self._follow_still_allowed():
                self.follow_armed = False
                self.status.setText('Following latest: installing the reviewed update now. '
                    'Cancel stops before files are replaced.')
                self._start_install(confirmation)
                return
            self.follow_armed = False
            self.confirming = True; self.render()
            confirmation_failed = False
            try:
                accepted = self.confirm_installation(confirmation)
            except Exception as error:
                confirmation_failed = True
                self.reviewed = None
                self.status.setText("The confirmation could not open. Choose the action again for a fresh review.")
                self.details.appendPlainText('\nConfirmation: ' + str(error))
                accepted = False
            finally:
                self.confirming = False
            hold = self.update_hold() if accepted else ''
            if accepted and not hold and not self.closing and not self.cancel.is_set() and self.reviewed is confirmation:
                self._start_install(confirmation)
            else:
                self.reviewed = None
                if not confirmation_failed:
                    self.status.setText(hold or "Installation cancelled. Your installation is unchanged.")
                self.render()

    def installation_details_status(self, result):
        return result.reason

    def installation_status_reason(self, result):
        """Let the host present installation guidance in its own context."""
        installed = result.installed
        if not result.connection_saved:
            return "The reader files are retained. Choose Retry Save to save the connection; installation will not repeat."
        if installed.pending or installed.connection_pending:
            return "Setup needs attention. Check its status or choose an available recovery action."
        if installed.selected is not None and installed.phase == 'activated':
            return "Open the reader from Applications, then close it normally to finish setup. A portable Manager may need an ordinary restart first."
        return result.reason

    def pending_setup_guidance(self):
        return "Open the reader from Applications, then close it normally to finish setup. A portable Manager may need an ordinary restart first."

    def show_installed_details(self):
        if self.installed.selected is None:
            self.details.setPlainText("No managed reader is active. Retained package history remains available; user data was preserved.")
        else:
            self.details.setPlainText(f"Managed reader {self.installed.selected.version}\nDirectory: {self.installed.selected.directory}\nSetup: {'complete' if self.installed.phase == 'healthy' else 'waiting for a confirmed reader run'}. Launch remains explicit; portable Manager may require an ordinary restart for this saved selection.")

    def render(self):
        busy = self.close_held
        self.activity.setVisible(self.future is not None)
        self.elapsed.setVisible(self.future is not None)
        self.destination.hide()
        self.version_summary.setVisible(self.installed is not None or self.offer is not None)
        self.notes_container.setVisible(self.offer is not None)
        self.details_container.setVisible(self.check_attempted or self.installed is not None or self.recovery_only)
        self.return_action.setVisible(not self.recovery_only and self.return_to_applications is not None
            and self.installed is not None and self.installed.selected is not None and not busy and not self.publication_pending)
        self.return_action.setEnabled(not busy and not self.closing)
        _primary_action(self.return_action, self.return_action.isVisible())
        if self.recovery_only:
            ready=not busy and not self.closing
            self.health_accept.setEnabled(ready)
            self.retry_save.setEnabled(ready and self.service.can_retry)
            self.recover.setEnabled(ready and self.service.can_recover and self.recovery_confirm.isChecked())
            self.recovery_confirm.setEnabled(ready and self.service.can_recover)
            self.run_recovery_reader.setEnabled(ready and self.service.can_run_reader)
            return
        admitted = self.service.install_available and not self.closing
        selected = None if self.installed is None else self.installed.selected
        observation = self.observation_text()
        if self.observation_stale:
            observation = "Last observed (may be out of date): " + observation
        self.version_summary.setText(observation)
        if self.offer is not None:
            self.version_summary.setText(self.version_summary.text() + "\n" + self.available_version_label() + self.offer.release.software_version)
        pending = self.installed is not None and self.installed.pending
        launch_pending = self.installed is not None and self.installed.phase == 'activated'
        self.install.setText("Update" if selected is not None else "Install")
        self.install.setVisible(self.offer is not None and not busy and not self.publication_pending and not pending and not launch_pending)
        self.refresh.setEnabled(admitted and not busy)
        self.refresh.setText('Check Again' if self.check_attempted or self.installed is not None else self.first_check_label())
        self.refresh.setVisible(not busy and not self.publication_pending and not pending)
        hold = self.update_hold()
        self.install.setEnabled(admitted and not busy and self.offer is not None and not launch_pending and not hold)
        self.install.setToolTip(hold)
        _primary_action(self.install, self.install.isVisible())
        _primary_action(self.refresh, selected is None and not self.refresh.isHidden() and self.install.isHidden() and self.return_action.isHidden())
        self.stop.setEnabled(busy and not self.cancel.is_set())
        self.stop.setVisible(busy and self.operation in ('Refreshing releases', 'Reviewing installation', 'Installing reviewed package'))
        self.retry_save.setText('Retry Save')
        self.retry_save.setVisible(self.publication_pending and not busy)
        _primary_action(self.retry_save, self.publication_pending and not busy)
        self.retry_save.setEnabled(admitted and not busy and self.publication_pending)
        self.health_accept.setVisible(selected is not None and not busy and (launch_pending or self.technical.isChecked()))
        self.health_accept.setEnabled(admitted and not busy)
        recovery_visible = not busy and (pending or selected is not None and self.technical.isChecked())
        self.recover.setVisible(recovery_visible)
        self.recover.setEnabled(admitted and not busy and self.recovery_confirm.isChecked())
        self.recovery_confirm.setVisible(recovery_visible)
        self.recovery_confirm.setEnabled(admitted and not busy)
        if launch_pending and self.offer is not None and not busy and not self.publication_pending:
            self.status.setText(self.pending_setup_guidance())

    def close_ready(self):
        self.closing = True
        self.reconcile_queued = False
        if self.close_held:
            self.request_cancel()
            self.poll()
        return not self.close_held

    def resume_after_cancelled_close(self):
        self.closing = False
        self.render()
