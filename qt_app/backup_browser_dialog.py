"""Read-only browser over the saved protected image backups root.

The browser is the post-restart entry point that does not require the current
image to exist or to be selected first. It lists only direct child folders of
the configured protected root, attributes each retained folder through its own
receipt, filters by source identity and verifies one selected version with the
same logic used by the per-image inspection. It never writes, restores, deletes
or indexes anything.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from core.external_write_policy import ExternalWritePolicy
from core.image_backup import (
    BackupInspection,
    ImageBackupRefusal,
    RetainedBackupListing,
    RetainedBackupSummary,
    RetainedIngestHandoff,
    UnverifiableBackupFolder,
    compare_current_image_bytes,
    filter_retained_backups,
    inspect_backup,
    list_retained_backups,
    retained_image_bytes,
)

from .image_backup_dialog import (
    INTEGRITY_TEXT,
    MEMBER_STATE_TEXT,
    SOURCE_TEXT,
    _size_label,
)
from .modal_feedback import FeedbackEnabledDialog
from .retained_image_preview import (
    RetainedPreviewUnavailable,
    decode_current_thumbnail,
    decode_retained_thumbnail,
)
from .status_notifications import FooterMessageBox as QMessageBox


def _policy(settings) -> tuple[ExternalWritePolicy, object]:
    policy = ExternalWritePolicy.from_settings(settings)
    registry = settings.library_registry() if hasattr(settings, "library_registry") else None
    return policy, registry


class BackupBrowserDialog(FeedbackEnabledDialog):
    """One read-only list of the saved root, with per-version verification."""

    feedback_workflow = "Protected Backups"

    def __init__(
        self, listing: RetainedBackupListing, parent=None, *,
        admitted_source=None, allow_ingest_recovery: bool = False,
        ingest_target=None,
    ):
        super().__init__(parent)
        self.listing = listing
        self.allow_ingest_recovery = bool(allow_ingest_recovery) and ingest_target is not None
        self.ingest_target = Path(ingest_target).absolute() if ingest_target is not None else None
        self.recovery_handoff: RetainedIngestHandoff | None = None
        self.admitted_current = (
            Path(admitted_source).expanduser().absolute()
            if admitted_source is not None else None
        )
        self.current_inspection: BackupInspection | None = None
        self.current_summary: RetainedBackupSummary | None = None
        self.current_unverifiable: UnverifiableBackupFolder | None = None
        self._visible: list[RetainedBackupSummary] = []
        self._building = False
        self._current_shown = False

        self.setWindowTitle("Protected Image Backups")
        self.resize(980, 640)
        layout = QVBoxLayout(self)

        heading = QLabel("Protected image backups")
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)
        intro = QLabel(
            "Read-only. Search by source path or file name, then select one "
            "retained version to verify it against its receipt and see each "
            "retained file. Nothing is copied, restored, deleted or indexed."
        )
        intro.setWordWrap(True)
        intro.setObjectName("mutedLabel")
        layout.addWidget(intro)

        self.root_label = QLabel(f"<b>Protected backups folder:</b> {listing.root}")
        self.root_label.setWordWrap(True)
        self.root_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.root_label)

        search_row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter by source path or file name")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._refresh_rows)
        search_row.addWidget(self.search, 1)
        layout.addLayout(search_row)
        self.count_label = QLabel()
        self.count_label.setObjectName("mutedLabel")
        layout.addWidget(self.count_label)

        self.versions = QTableWidget(0, 5)
        self.versions.setHorizontalHeaderLabels(
            ("Source identity", "Backed up", "Files", "Retained size", "Current source")
        )
        self.versions.verticalHeader().setVisible(False)
        self.versions.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.versions.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.versions.setSelectionMode(QAbstractItemView.SingleSelection)
        self.versions.setSortingEnabled(False)
        self.versions.horizontalHeader().setStretchLastSection(False)
        self.versions.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.versions.itemSelectionChanged.connect(self._on_version_selected)
        layout.addWidget(self.versions, 2)

        unverified_title = QLabel("Unverifiable records (not trusted, never opened)")
        unverified_title.setObjectName("mutedLabel")
        layout.addWidget(unverified_title)
        self.unverified = QTableWidget(0, 2)
        self.unverified.setHorizontalHeaderLabels(("Folder", "Why it cannot be verified"))
        self.unverified.verticalHeader().setVisible(False)
        self.unverified.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.unverified.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.unverified.setSelectionMode(QAbstractItemView.SingleSelection)
        self.unverified.horizontalHeader().setStretchLastSection(True)
        self.unverified.itemSelectionChanged.connect(self._on_unverified_selected)
        layout.addWidget(self.unverified, 1)

        self.folder_label = QLabel()
        self.folder_label.setWordWrap(True)
        self.folder_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.folder_label)
        self.source_label = QLabel()
        self.source_label.setWordWrap(True)
        self.source_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.source_label)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.source_status_label = QLabel()
        self.source_status_label.setWordWrap(True)
        self.source_status_label.setObjectName("mutedLabel")
        layout.addWidget(self.source_status_label)
        self.issue_label = QLabel()
        self.issue_label.setWordWrap(True)
        layout.addWidget(self.issue_label)

        self.family = QTableWidget(0, 5)
        self.family.setHorizontalHeaderLabels(
            ("Owned file", "Retained size", "Retained SHA-256", "Retained state", "Current bytes")
        )
        self.family.verticalHeader().setVisible(False)
        self.family.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.family.setSelectionMode(QAbstractItemView.NoSelection)
        self.family.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.family, 2)

        compare_toolbar = QHBoxLayout()
        self.choose_current = QPushButton("Choose current image…")
        self.choose_current.setToolTip(
            "Pick the current file of this source to compare it side by side with "
            "the retained version. The chosen file must be the source the receipt "
            "recorded; it is read once, bounded, and never written."
        )
        self.choose_current.setAccessibleName("Choose the current image to compare")
        self.choose_current.clicked.connect(self._choose_current)
        compare_toolbar.addWidget(self.choose_current, 0)
        self.compare_label = QLabel(
            "Select a verified version, then compare it with the current image."
        )
        self.compare_label.setObjectName("mutedLabel")
        self.compare_label.setWordWrap(True)
        self.compare_label.setAccessibleName("Current and retained comparison")
        compare_toolbar.addWidget(self.compare_label, 1)
        layout.addLayout(compare_toolbar)

        compare_row = QHBoxLayout()
        current_column = QVBoxLayout()
        current_caption = QLabel("Current image")
        current_caption.setObjectName("mutedLabel")
        current_column.addWidget(current_caption)
        self.current_preview = QLabel("No current image selected.")
        self.current_preview.setObjectName("currentImagePreview")
        self.current_preview.setAlignment(Qt.AlignCenter)
        self.current_preview.setMinimumSize(240, 180)
        self.current_preview.setWordWrap(True)
        self.current_preview.setAccessibleName("Current image preview")
        current_column.addWidget(self.current_preview, 1)
        self.current_status = QLabel()
        self.current_status.setObjectName("mutedLabel")
        self.current_status.setWordWrap(True)
        self.current_status.setAccessibleName("Current image comparison status")
        current_column.addWidget(self.current_status, 0)
        compare_row.addLayout(current_column, 1)

        retained_column = QVBoxLayout()
        retained_caption = QLabel("Retained version pixels")
        retained_caption.setObjectName("mutedLabel")
        retained_column.addWidget(retained_caption)
        self.preview = QLabel("Select a verified version to preview the retained image.")
        self.preview.setObjectName("retainedImagePreview")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(240, 180)
        self.preview.setWordWrap(True)
        self.preview.setAccessibleName("Retained image preview")
        retained_column.addWidget(self.preview, 1)
        self.preview_status = QLabel()
        self.preview_status.setObjectName("mutedLabel")
        self.preview_status.setWordWrap(True)
        self.preview_status.setAccessibleName("Retained image preview status")
        retained_column.addWidget(self.preview_status, 0)
        compare_row.addLayout(retained_column, 1)
        layout.addLayout(compare_row)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        self.send_to_ingest = QPushButton("Copy Verified Version to Ingest…")
        self.send_to_ingest.setToolTip(
            "Copy this verified retained family into Ingest as a new item. "
            "The original, the protected backup and existing Ingest items are "
            "not changed, and nothing is written until the normal Add Images "
            "review confirms the exact copy."
        )
        self.send_to_ingest.setAccessibleName("Copy verified retained version to Ingest")
        self.send_to_ingest.setEnabled(False)
        self.send_to_ingest.clicked.connect(self._offer_ingest_recovery)
        buttons.addButton(self.send_to_ingest, QDialogButtonBox.ActionRole)
        self.send_to_ingest.setVisible(bool(self.allow_ingest_recovery))
        layout.addWidget(buttons)

        self._populate_unverified()
        self._refresh_rows()

    # -- listing ---------------------------------------------------------

    def set_filter(self, text: str) -> None:
        self.search.setText(text)

    def _refresh_rows(self, *_args) -> None:
        if self._building:
            return
        self._building = True
        try:
            self._visible = list(filter_retained_backups(self.listing, self.search.text()))
            self.versions.setRowCount(len(self._visible))
            for row, item in enumerate(self._visible):
                self.versions.setItem(row, 0, QTableWidgetItem(str(item.source)))
                self.versions.setItem(row, 1, QTableWidgetItem(item.created_at or "unknown"))
                self.versions.setItem(
                    row, 2, QTableWidgetItem(f"{item.member_count:,}")
                )
                self.versions.setItem(row, 3, QTableWidgetItem(_size_label(item.total_bytes)))
                self.versions.setItem(
                    row, 4,
                    QTableWidgetItem("Present" if item.source_present else "Missing"),
                )
            total = len(self.listing.backups)
            shown = len(self._visible)
            unverified = len(self.listing.unverifiable)
            self.count_label.setText(
                f"{shown:,} of {total:,} retained backup{'s' if total != 1 else ''} shown · "
                f"{unverified:,} unverifiable folder{'s' if unverified != 1 else ''}"
            )
            if self._visible:
                self.versions.clearSelection()
                self._clear_detail(
                    "Select one retained version to verify it against its receipt."
                )
            else:
                self._clear_detail(
                    "No protected backup in the saved folder matches this filter."
                    if total
                    else "No protected backups are recorded in the saved folder."
                )
        finally:
            self._building = False

    def _populate_unverified(self) -> None:
        self.unverified.setRowCount(len(self.listing.unverifiable))
        for row, item in enumerate(self.listing.unverifiable):
            self.unverified.setItem(row, 0, QTableWidgetItem(item.destination.name))
            self.unverified.setItem(row, 1, QTableWidgetItem(item.reason))
        self.unverified.setVisible(bool(self.listing.unverifiable))

    # -- selection -------------------------------------------------------

    def _selected_summary(self) -> RetainedBackupSummary | None:
        rows = self.versions.selectionModel().selectedRows() if self.versions.selectionModel() else []
        if not rows:
            return None
        index = rows[0].row()
        if 0 <= index < len(self._visible):
            return self._visible[index]
        return None

    def _on_version_selected(self) -> None:
        if self._building:
            return
        summary = self._selected_summary()
        if summary is None:
            return
        self.current_unverifiable = None
        self.current_summary = summary
        try:
            inspection = inspect_backup(summary.destination, root=self.listing.root)
        except (ImageBackupRefusal, OSError, RuntimeError) as exc:
            self.current_inspection = None
            self._show_refused(summary, str(exc))
            return
        self.current_inspection = inspection
        self._show_inspection(summary, inspection)

    def _on_unverified_selected(self) -> None:
        rows = (
            self.unverified.selectionModel().selectedRows()
            if self.unverified.selectionModel() else []
        )
        if not rows:
            return
        index = rows[0].row()
        if not (0 <= index < len(self.listing.unverifiable)):
            return
        item = self.listing.unverifiable[index]
        self.current_unverifiable = item
        self.current_inspection = None
        self.current_summary = None
        self.versions.clearSelection()
        self._clear_detail(
            f"<b>Unverifiable record:</b> {item.destination.name}<br>{item.reason}"
        )

    # -- detail ----------------------------------------------------------

    def _set_preview_message(self, message: str) -> None:
        self.preview.setPixmap(QPixmap())
        self.preview.setText("Preview unavailable")
        self.preview_status.setText(message)
        self.preview.setAccessibleDescription(message)

    def _show_retained_preview(self, inspection: BackupInspection) -> None:
        """Decode only the selected verified retained image, on demand."""
        if not inspection.verified:
            self._set_preview_message(
                "Preview unavailable: this retained version is not verified."
            )
            return
        try:
            retained = retained_image_bytes(inspection)
        except ImageBackupRefusal as exc:
            self._set_preview_message(f"Preview unavailable: {exc}")
            return
        try:
            image = decode_retained_thumbnail(retained.data)
        except RetainedPreviewUnavailable as exc:
            self._set_preview_message(f"Preview unavailable: {exc}")
            return
        pixmap = QPixmap.fromImage(image)
        if pixmap.isNull():
            self._set_preview_message(
                "Preview unavailable: the retained image could not be decoded."
            )
            return
        self.preview.setPixmap(pixmap)
        self.preview.setText("")
        self.preview.setAccessibleDescription(
            f"Thumbnail of the verified retained copy of {inspection.source.name}."
        )
        if inspection.source_state == "missing":
            note = "the current source file is missing, so this is the only copy shown"
        elif inspection.source_state == "changed":
            note = "the current source file differs, so these are the saved pixels"
        else:
            note = "decoded from the backup, not from the current file"
        self.preview_status.setText(f"Verified retained image · {note}.")

    # -- current-vs-retained comparison ---------------------------------

    def _set_current_message(self, headline: str, message: str) -> None:
        self.current_preview.setPixmap(QPixmap())
        self.current_preview.setText(headline)
        self.current_status.setText(message)
        self.current_preview.setAccessibleDescription(message)
        self._current_shown = False

    def _reset_current_panel(self) -> None:
        if self.admitted_current is None:
            self._set_current_message(
                "No current image selected",
                "Choose the current image file to compare it with this retained "
                "version.",
            )
        else:
            self._set_current_message(
                "Waiting for a version",
                f"Current file ready: {self.admitted_current.name}. Select a "
                "retained version to compare it.",
            )
        self.compare_label.setText(
            "Select a verified version, then compare it with the current image."
        )

    def _show_current_comparison(self, inspection: BackupInspection) -> None:
        """Show the admitted current file beside the retained pixels, read-only."""
        if not inspection.verified:
            self._set_current_message(
                "Comparison unavailable",
                "Current unavailable: this retained version is not verified, so "
                "nothing is compared.",
            )
            self.compare_label.setText(
                "Comparison unavailable: the retained version is not verified."
            )
            return
        if self.admitted_current is None:
            self._reset_current_panel()
            self.compare_label.setText(
                "Current image not selected. Use “Choose current image…” to "
                "compare it with this retained version."
            )
            return
        try:
            current = compare_current_image_bytes(
                inspection, admitted_source=self.admitted_current,
            )
        except ImageBackupRefusal as exc:
            self._set_current_message("Current unavailable", f"Current unavailable: {exc}")
            self.compare_label.setText(f"Retained version shown alone · {exc}")
            return
        try:
            image = decode_current_thumbnail(current.data)
        except RetainedPreviewUnavailable as exc:
            self._set_current_message("Current unavailable", f"Current unavailable: {exc}")
            self.compare_label.setText(f"Retained version shown alone · {exc}")
            return
        pixmap = QPixmap.fromImage(image)
        if pixmap.isNull():
            reason = "the current image could not be decoded."
            self._set_current_message("Current unavailable", f"Current unavailable: {reason}")
            self.compare_label.setText(f"Retained version shown alone · {reason}")
            return
        self.current_preview.setPixmap(pixmap)
        self.current_preview.setText("")
        relation = (
            "same bytes as the retained version"
            if current.identical_to_retained
            else "different bytes from the retained version"
        )
        self.current_status.setText(f"Current image: {current.path.name} · {relation}.")
        self.current_preview.setAccessibleDescription(
            f"Thumbnail of the admitted current source image {current.path.name}."
        )
        self._current_shown = True
        self._set_compare_verdict(current, image)

    def _set_compare_verdict(self, current, image) -> None:
        if current.identical_to_retained:
            verdict = "Same bytes: the current file matches this retained version."
        else:
            verdict = (
                "Different bytes: the current file differs from this retained version."
            )
        retained_pixmap = self.preview.pixmap()
        if retained_pixmap is not None and not retained_pixmap.isNull():
            if retained_pixmap.toImage() == image:
                verdict += " The two previews look identical at thumbnail size."
            else:
                verdict += " The two previews look different."
        self.compare_label.setText(verdict)

    def _choose_current(self) -> None:
        if self.current_inspection is None:
            self.compare_label.setText(
                "Select a retained version first, then choose the current image."
            )
            return
        start = str(self.admitted_current or self.current_inspection.source)
        path, _selected = QFileDialog.getOpenFileName(
            self,
            "Choose the current image to compare",
            start,
            "Images (*.png *.jpg *.jpeg *.webp);;All files (*)",
        )
        if path:
            self.admit_current_source(path)

    def admit_current_source(self, path) -> bool:
        """Bind the current side to one explicitly chosen file and re-compare."""
        self.admitted_current = (
            Path(path).expanduser().absolute() if path is not None else None
        )
        if self.current_inspection is not None:
            self._show_current_comparison(self.current_inspection)
        return self._current_shown

    def _refresh_recovery_button(self) -> None:
        if not hasattr(self, "send_to_ingest"):
            return
        inspection = self.current_inspection
        ready = bool(
            self.allow_ingest_recovery
            and inspection is not None
            and inspection.verified
        )
        self.send_to_ingest.setEnabled(ready)

    def _offer_ingest_recovery(self) -> None:
        """Confirm one verified retained family as a new Ingest item.

        No file is copied here. The verified handoff is returned to Ingest,
        which runs the ordinary Add Images preview, sealing and copy route.
        """
        inspection = self.current_inspection
        if inspection is None or not inspection.verified:
            QMessageBox.information(
                self, "Copy retained version into Ingest",
                "Select one verified retained version first. Nothing was copied.",
            )
            return
        try:
            handoff = RetainedIngestHandoff.from_inspection(inspection)
        except ImageBackupRefusal as exc:
            QMessageBox.warning(self, "Copy retained version into Ingest", str(exc))
            return
        answer = QMessageBox.question(
            self, "Copy this verified retained version into Ingest?",
            "Copy the verified retained family into Ingest as a new item?\n\n"
            f"Source identity: {handoff.source}\n"
            f"Retained version: {handoff.destination}\n"
            f"Family: {len(handoff.family):,} file(s), {_size_label(handoff.total_bytes)}\n"
            f"Ingest destination: {self.ingest_target}\n\n"
            "The current source file, the protected backup and every existing "
            "Ingest item stay unchanged. Nothing is written yet: the ordinary "
            "Add Images review opens next and still has to confirm the exact copy.",
        )
        if answer != QMessageBox.Yes:
            return
        self.recovery_handoff = handoff
        self.accept()

    def _clear_detail(self, message: str) -> None:
        self._refresh_recovery_button()
        self.folder_label.setText("")
        self.source_label.setText("")
        self.status_label.setText(message)
        self.source_status_label.setText("")
        self.issue_label.setText("")
        self.issue_label.setVisible(False)
        self.family.setRowCount(0)
        self._set_preview_message("Select one verified version to preview its retained image.")
        self._reset_current_panel()

    def _show_refused(self, summary: RetainedBackupSummary, reason: str) -> None:
        self._refresh_recovery_button()
        self.folder_label.setText(f"<b>Retained folder:</b> {summary.destination}")
        self.source_label.setText(f"<b>Source identity:</b> {summary.source}")
        self.status_label.setText(
            f"Unverifiable: this retained folder was not inspected. {reason}"
        )
        self.source_status_label.setText("")
        self.issue_label.setText("")
        self.issue_label.setVisible(False)
        self.family.setRowCount(0)
        self._set_preview_message("Preview unavailable: this retained folder was not inspected.")
        self._set_current_message(
            "Current unavailable",
            "Current unavailable: this retained folder was not inspected.",
        )
        self.compare_label.setText(
            "Comparison unavailable: this retained folder was not inspected."
        )

    def _show_inspection(
        self, summary: RetainedBackupSummary, item: BackupInspection,
    ) -> None:
        self._refresh_recovery_button()
        self.folder_label.setText(f"<b>Retained folder:</b> {item.destination}")
        self.source_label.setText(f"<b>Source identity:</b> {item.source}")
        status = INTEGRITY_TEXT.get(item.integrity, item.integrity)
        if item.verified:
            status = f"{status} · {_size_label(item.total_bytes)} retained"
        else:
            status = f"{status} Review it yourself before relying on it."
        self.status_label.setText(status)
        self.source_status_label.setText(
            SOURCE_TEXT.get(item.source_state, item.source_state)
        )
        self.issue_label.setText("\n".join(f"• {issue}" for issue in item.issues))
        self.issue_label.setVisible(bool(item.issues))
        self.family.setRowCount(len(item.members))
        for row, member in enumerate(item.members):
            self.family.setItem(row, 0, QTableWidgetItem(member.name))
            self.family.setItem(row, 1, QTableWidgetItem(_size_label(member.size)))
            self.family.setItem(row, 2, QTableWidgetItem(member.sha256[:16] + "…"))
            self.family.setItem(
                row, 3, QTableWidgetItem(MEMBER_STATE_TEXT.get(member.state, member.state))
            )
            if member.current_size is None:
                current = "Missing"
            elif member.current_sha256 == member.sha256:
                current = "Same bytes"
            else:
                current = "Different bytes"
            self.family.setItem(row, 4, QTableWidgetItem(current))
        self._show_retained_preview(item)
        self._show_current_comparison(item)

    # -- test helpers ----------------------------------------------------

    def current_state(self) -> tuple[bool, str]:
        pixmap = self.current_preview.pixmap()
        shown = pixmap is not None and not pixmap.isNull()
        return shown, self.current_status.text()

    def current_accessible_state(self) -> tuple[str, str]:
        return (
            self.current_preview.accessibleName(),
            self.current_preview.accessibleDescription(),
        )

    def compare_verdict(self) -> str:
        return self.compare_label.text()

    def current_center_color(self) -> tuple[int, int, int]:
        pixmap = self.current_preview.pixmap()
        image = pixmap.toImage()
        return image.pixelColor(image.width() // 2, image.height() // 2).getRgb()[:3]

    def retained_center_color(self) -> tuple[int, int, int]:
        pixmap = self.preview.pixmap()
        image = pixmap.toImage()
        return image.pixelColor(image.width() // 2, image.height() // 2).getRgb()[:3]

    def preview_state(self) -> tuple[bool, str]:
        pixmap = self.preview.pixmap()
        shown = pixmap is not None and not pixmap.isNull()
        return shown, self.preview_status.text()

    def preview_accessible_state(self) -> tuple[str, str]:
        return self.preview.accessibleName(), self.preview.accessibleDescription()

    def visible_sources(self) -> list[str]:
        return [str(item.source) for item in self._visible]

    def visible_sizes(self) -> list[int]:
        return [item.total_bytes for item in self._visible]


def open_backup_browser(
    parent, settings, *, source_filter: str = "", admitted_source=None,
    allow_ingest_recovery: bool = False, ingest_target=None,
) -> BackupInspection | RetainedIngestHandoff | None:
    """Open the one read-only browser over the configured protected root.

    ``admitted_source`` is the explicitly selected local image, when the caller
    has one. The browser never takes the current path from a receipt: without an
    admitted file the user must pick the current image, and that choice is
    verified against the receipt before any comparison pixels are shown.

    With ``allow_ingest_recovery`` the caller may offer one verified retained
    family for the ordinary Ingest copy route. The browser itself still writes
    nothing: closing with a confirmed handoff returns it, and the caller runs
    the normal Add Images preview and copy.
    """
    policy, registry = _policy(settings)
    try:
        listing = list_retained_backups(policy, registry)
    except (ImageBackupRefusal, OSError, RuntimeError) as exc:
        QMessageBox.warning(parent, "Protected Image Backups", str(exc))
        return None
    dialog = BackupBrowserDialog(
        listing, parent, admitted_source=admitted_source,
        allow_ingest_recovery=allow_ingest_recovery, ingest_target=ingest_target,
    )
    if source_filter:
        dialog.set_filter(source_filter)
    try:
        dialog.exec()
        return dialog.recovery_handoff or dialog.current_inspection
    finally:
        dialog.close()
