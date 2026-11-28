"""Review and confirm one protected Back Up Image family."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from core.external_write_policy import ExternalWritePolicy
from core.image_backup import (
    BackupInspection,
    ImageBackupPlan,
    ImageBackupRefusal,
    ImageBackupResult,
    compare_current_image_bytes,
    execute_image_backup,
    find_source_backups,
    inspect_backup,
    preview_image_backup,
    retained_image_bytes,
)

from .modal_feedback import FeedbackEnabledDialog
from .retained_image_preview import (
    RetainedPreviewUnavailable,
    comparison_verdict_text,
    decode_current_thumbnail,
    decode_retained_thumbnail,
)
from .status_notifications import FooterMessageBox as QMessageBox


def _size_label(value: int) -> str:
    amount = float(value)
    for unit in ("B", "KB", "MB", "GB"):
        if amount < 1024 or unit == "GB":
            return f"{amount:,.0f} {unit}" if unit == "B" else f"{amount:,.1f} {unit}"
        amount /= 1024
    return f"{value:,} B"


class ImageBackupDialog(FeedbackEnabledDialog):
    """Show the exact source family and destination before any copy runs."""

    feedback_workflow = "Back Up Image"

    def __init__(self, plan: ImageBackupPlan, parent=None):
        super().__init__(parent)
        self.plan = plan
        self.setWindowTitle("Back Up This Image")
        self.resize(760, 460)

        layout = QVBoxLayout(self)
        heading = QLabel("Back up one image and its owned companions")
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)
        intro = QLabel(
            "The original image, its managed Tag sidecar and its Training TXT are "
            "copied to the protected image backups folder. Originals are only read. "
            "This never overwrites an existing backup."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        source = QLabel(f"<b>Source:</b> {plan.source}")
        source.setWordWrap(True)
        source.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(source)
        destination = QLabel(f"<b>Destination:</b> {plan.destination}")
        destination.setWordWrap(True)
        destination.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(destination)
        root = QLabel(f"<b>Protected backups folder:</b> {plan.root}")
        root.setWordWrap(True)
        root.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(root)

        family = QTableWidget(len(plan.members), 3)
        family.setHorizontalHeaderLabels(("Owned file", "Size", "SHA-256"))
        family.verticalHeader().setVisible(False)
        family.setEditTriggers(QAbstractItemView.NoEditTriggers)
        family.setSelectionMode(QAbstractItemView.NoSelection)
        family.horizontalHeader().setStretchLastSection(True)
        for row, member in enumerate(plan.members):
            family.setItem(row, 0, QTableWidgetItem(member.name))
            family.setItem(row, 1, QTableWidgetItem(_size_label(member.size)))
            family.setItem(row, 2, QTableWidgetItem(member.sha256[:16] + "…"))
        layout.addWidget(family, 1)

        total = QLabel(
            f"{len(plan.members)} file{'s' if len(plan.members) != 1 else ''} · "
            f"{_size_label(plan.total_bytes)} · destination is unused"
        )
        total.setObjectName("mutedLabel")
        layout.addWidget(total)
        layout.addStretch(0)

        buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.confirm_button = buttons.addButton(
            "Back Up This Image", QDialogButtonBox.AcceptRole,
        )
        self.confirm_button.setProperty("primary", True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @property
    def confirmed_fingerprint(self) -> str:
        return self.plan.fingerprint if self.result() == QDialog.Accepted else ""


def _policy(settings) -> tuple[ExternalWritePolicy, object]:
    policy = ExternalWritePolicy.from_settings(settings)
    registry = settings.library_registry() if hasattr(settings, "library_registry") else None
    return policy, registry


def open_image_backup(
    parent, settings, source: str | Path,
) -> ImageBackupResult | None:
    """Preview one explicit image and run only the exact confirmed copy."""
    policy, registry = _policy(settings)
    try:
        plan = preview_image_backup(Path(source), policy, registry)
    except (ImageBackupRefusal, OSError, RuntimeError) as exc:
        QMessageBox.warning(parent, "Back Up Image", str(exc))
        return None

    dialog = ImageBackupDialog(plan, parent)
    try:
        if dialog.exec() != QDialog.Accepted:
            return None
        result = execute_image_backup(
            plan, confirmation=dialog.confirmed_fingerprint,
        )
    except (ImageBackupRefusal, OSError, RuntimeError) as exc:
        QMessageBox.critical(parent, "Back Up Image", str(exc))
        return None
    finally:
        dialog.close()

    QMessageBox.information(
        parent,
        "Back Up Image",
        "Verified backup complete.\n\n"
        f"{result.member_count} file{'s' if result.member_count != 1 else ''} "
        f"({_size_label(result.total_bytes)}) are retained in:\n{result.destination}\n\n"
        "The original image and its companions were not changed. "
        "Reopen this backup any time with Inspect This Image's Backup….",
    )
    return result


def back_up_one_image(
    parent, settings, paths,
) -> ImageBackupResult | None:
    """Menu entry point: exactly one selected image, never a selection set."""
    values = [Path(value) for value in paths if value]
    if len(values) != 1:
        QMessageBox.information(
            parent,
            "Back Up Image",
            "Back Up Image works on exactly one image at a time. "
            "Select one image and try again. Nothing was written.",
        )
        return None
    return open_image_backup(parent, settings, values[0])


INTEGRITY_TEXT = {
    "verified": "Verified: the retained files match this backup's receipt exactly.",
    "changed": "Changed: the retained bytes no longer match this backup's receipt.",
    "incomplete": "Incomplete: files recorded by the receipt are missing.",
}
SOURCE_TEXT = {
    "unchanged": "The current image and its companions match the retained bytes.",
    "changed": "The current image or one of its companions differs from the retained bytes.",
    "missing": "The current image or one of its companions is no longer at its original location.",
}
MEMBER_STATE_TEXT = {
    "identical": "Same bytes",
    "changed": "Different bytes",
    "unreadable": "Not readable",
}


class ImageBackupInspectionDialog(FeedbackEnabledDialog):
    """Read-only view of one retained protected backup, chosen by its receipt."""

    feedback_workflow = "Inspect Back Up Image"

    def __init__(self, inspections, parent=None, *, admitted_current=None):
        super().__init__(parent)
        self.inspections = tuple(inspections)
        self.admitted_current = (
            Path(admitted_current).expanduser().absolute()
            if admitted_current is not None else None
        )
        self.setWindowTitle("Inspect Back Up Image")
        self.resize(980, 720)
        self._building = False
        self._retained_image = None
        self._current_image = None

        layout = QVBoxLayout(self)
        heading = QLabel("Retained protected backup")
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)
        intro = QLabel(
            "This is a read-only view of a backup that already exists in the saved "
            "protected image backups folder. The selected retained version is "
            "previewed beside the current image. Nothing is copied, restored or "
            "deleted."
        )
        intro.setWordWrap(True)
        intro.setObjectName("mutedLabel")
        layout.addWidget(intro)

        self.chooser = QComboBox()
        for item in self.inspections:
            self.chooser.addItem(
                f"{item.created_at or 'unknown time'} · {item.destination.name}"
            )
        self.chooser.setVisible(len(self.inspections) > 1)
        self.chooser.currentIndexChanged.connect(self._refresh)
        layout.addWidget(self.chooser)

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

        self.compare_label = QLabel(
            "The selected retained version is shown beside the current image. "
            "Nothing is copied, restored or written."
        )
        self.compare_label.setObjectName("mutedLabel")
        self.compare_label.setWordWrap(True)
        self.compare_label.setAccessibleName(
            "Selected retained version and current image comparison"
        )
        layout.addWidget(self.compare_label)

        compare_row = QHBoxLayout()
        current_column = QVBoxLayout()
        self.current_caption = QLabel("Current image")
        self.current_caption.setObjectName("mutedLabel")
        self.current_caption.setWordWrap(True)
        current_column.addWidget(self.current_caption)
        self.current_preview = QLabel("No current image selected.")
        self.current_preview.setObjectName("currentImagePreview")
        self.current_preview.setAlignment(Qt.AlignCenter)
        self.current_preview.setMinimumSize(240, 160)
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
        self.retained_caption = QLabel("Selected retained version")
        self.retained_caption.setObjectName("mutedLabel")
        self.retained_caption.setWordWrap(True)
        self.retained_caption.setAccessibleName("Selected retained version identity")
        retained_column.addWidget(self.retained_caption)
        self.retained_preview = QLabel(
            "Select a retained version to preview its own pixels."
        )
        self.retained_preview.setObjectName("retainedImagePreview")
        self.retained_preview.setAlignment(Qt.AlignCenter)
        self.retained_preview.setMinimumSize(240, 160)
        self.retained_preview.setWordWrap(True)
        self.retained_preview.setAccessibleName("Selected retained version preview")
        retained_column.addWidget(self.retained_preview, 1)
        self.retained_status = QLabel()
        self.retained_status.setObjectName("mutedLabel")
        self.retained_status.setWordWrap(True)
        self.retained_status.setAccessibleName(
            "Selected retained version preview status"
        )
        retained_column.addWidget(self.retained_status, 0)
        compare_row.addLayout(retained_column, 1)
        layout.addLayout(compare_row)

        self.family = QTableWidget(0, 5)
        self.family.setHorizontalHeaderLabels(
            ("Owned file", "Retained size", "Retained SHA-256", "Retained state", "Current bytes")
        )
        self.family.verticalHeader().setVisible(False)
        self.family.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.family.setSelectionMode(QAbstractItemView.NoSelection)
        self.family.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.family, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._refresh()

    def _refresh(self, *_args) -> None:
        if self._building or not self.inspections:
            return
        self._building = True
        try:
            item = self.current_inspection
            self.folder_label.setText(f"<b>Retained folder:</b> {item.destination}")
            self.source_label.setText(
                f"<b>Source identity:</b> {item.source}"
            )
            self.status_label.setText(INTEGRITY_TEXT.get(item.integrity, item.integrity))
            hint = "" if item.verified else " Review it yourself before relying on it."
            self.status_label.setText(self.status_label.text() + hint)
            self.source_status_label.setText(SOURCE_TEXT.get(item.source_state, item.source_state))
            self.issue_label.setText(
                "\n".join(f"• {issue}" for issue in item.issues)
            )
            self.issue_label.setVisible(bool(item.issues))
            self.family.setRowCount(len(item.members))
            for row, member in enumerate(item.members):
                self.family.setItem(row, 0, QTableWidgetItem(member.name))
                self.family.setItem(row, 1, QTableWidgetItem(_size_label(member.size)))
                self.family.setItem(row, 2, QTableWidgetItem(member.sha256[:16] + "…"))
                self.family.setItem(
                    row, 3, QTableWidgetItem(MEMBER_STATE_TEXT.get(member.state, member.state))
                )
                current = (
                    "Missing"
                    if member.current_size is None
                    else "Same bytes"
                    if member.current_sha256 == member.sha256
                    else "Different bytes"
                )
                self.family.setItem(row, 4, QTableWidgetItem(current))
            self._show_retained_preview(item)
            current, refused = self._show_current_preview(item)
            self._update_compare_label(item, current, refused)
        finally:
            self._building = False

    # -- read-only selected-version versus current comparison ------------

    @staticmethod
    def _version_label(item: BackupInspection) -> str:
        return f"{item.created_at or 'unknown time'} · {item.destination.name}"

    @staticmethod
    def _set_side_message(preview, status, headline: str, message: str) -> None:
        preview.setPixmap(QPixmap())
        preview.setText(headline)
        status.setText(message)
        preview.setAccessibleDescription(message)

    def _show_retained_preview(self, item: BackupInspection) -> None:
        """Decode only the selected verified retained image, on demand."""
        label = self._version_label(item)
        self.retained_caption.setText("Selected retained version · " + label)
        self._retained_image = None
        if not item.verified:
            self._set_side_message(
                self.retained_preview, self.retained_status, "Preview unavailable",
                "Preview unavailable: this retained version is not verified.",
            )
            return
        try:
            retained = retained_image_bytes(item)
        except ImageBackupRefusal as exc:
            self._set_side_message(
                self.retained_preview, self.retained_status, "Preview unavailable",
                f"Preview unavailable: {exc}",
            )
            return
        try:
            image = decode_retained_thumbnail(retained.data)
        except RetainedPreviewUnavailable as exc:
            self._set_side_message(
                self.retained_preview, self.retained_status, "Preview unavailable",
                f"Preview unavailable: {exc}",
            )
            return
        pixmap = QPixmap.fromImage(image)
        if pixmap.isNull():
            self._set_side_message(
                self.retained_preview, self.retained_status, "Preview unavailable",
                "Preview unavailable: the retained image could not be decoded.",
            )
            return
        self.retained_preview.setPixmap(pixmap)
        self.retained_preview.setText("")
        self.retained_preview.setAccessibleDescription(
            f"Thumbnail of retained version {label}, decoded from the protected "
            "backup and never from the current file."
        )
        if item.source_state == "missing":
            note = "the current source file is missing, so this is the only copy shown"
        elif item.source_state == "changed":
            note = "the current source file differs, so these are the saved pixels"
        else:
            note = "decoded from the backup, not from the current file"
        self.retained_status.setText(f"Verified retained image · {note}.")
        self._retained_image = image

    def _show_current_preview(self, item: BackupInspection):
        """Decode the explicitly admitted current file beside the retained pixels."""
        self._current_image = None
        if self.admitted_current is None:
            self.current_caption.setText("Current image · not selected")
            self._set_side_message(
                self.current_preview, self.current_status, "No current image selected",
                "No current image was admitted, so nothing is compared against "
                "this retained version.",
            )
            return None, ""
        self.current_caption.setText("Current image · " + self.admitted_current.name)
        if not item.verified:
            self._set_side_message(
                self.current_preview, self.current_status, "Comparison unavailable",
                "Current unavailable: this retained version is not verified, so "
                "nothing is compared.",
            )
            return None, "the selected retained version is not verified."
        try:
            current = compare_current_image_bytes(
                item, admitted_source=self.admitted_current,
            )
        except ImageBackupRefusal as exc:
            self._set_side_message(
                self.current_preview, self.current_status, "Current unavailable",
                f"Current unavailable: {exc}",
            )
            return None, str(exc)
        try:
            image = decode_current_thumbnail(current.data)
        except RetainedPreviewUnavailable as exc:
            self._set_side_message(
                self.current_preview, self.current_status, "Current unavailable",
                f"Current unavailable: {exc}",
            )
            return None, str(exc)
        pixmap = QPixmap.fromImage(image)
        if pixmap.isNull():
            reason = "the current image could not be decoded."
            self._set_side_message(
                self.current_preview, self.current_status, "Current unavailable",
                f"Current unavailable: {reason}",
            )
            return None, reason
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
        self._current_image = image
        return current, ""

    def _update_compare_label(self, item: BackupInspection, current, refused: str) -> None:
        if self._retained_image is None:
            self.compare_label.setText(
                "Comparison unavailable: the selected retained version cannot be "
                "shown, so the current image is not substituted for it."
            )
            return
        if refused:
            self.compare_label.setText(f"Retained version shown alone · {refused}")
            return
        if current is None:
            self.compare_label.setText(
                "Current image not selected · the retained version is shown alone."
            )
            return
        self.compare_label.setText(
            comparison_verdict_text(
                identical_to_retained=current.identical_to_retained,
                retained_image=self._retained_image,
                current_image=self._current_image,
            )
        )

    # -- test helpers ----------------------------------------------------

    def retained_preview_state(self) -> tuple[bool, str, str]:
        pixmap = self.retained_preview.pixmap()
        shown = pixmap is not None and not pixmap.isNull()
        return shown, self.retained_caption.text(), self.retained_status.text()

    def current_preview_state(self) -> tuple[bool, str, str]:
        pixmap = self.current_preview.pixmap()
        shown = pixmap is not None and not pixmap.isNull()
        return shown, self.current_caption.text(), self.current_status.text()

    def comparison_verdict(self) -> str:
        return self.compare_label.text()

    def retained_center_color(self) -> tuple[int, int, int]:
        image = self.retained_preview.pixmap().toImage()
        return image.pixelColor(image.width() // 2, image.height() // 2).getRgb()[:3]

    def current_center_color(self) -> tuple[int, int, int]:
        image = self.current_preview.pixmap().toImage()
        return image.pixelColor(image.width() // 2, image.height() // 2).getRgb()[:3]

    @property
    def current_inspection(self) -> BackupInspection:
        index = max(0, self.chooser.currentIndex())
        return self.inspections[index]


def open_image_backup_inspection(parent, settings, source):
    """Reopen the backups whose receipts name this exact source image.

    ``source`` is the image the user explicitly selected for this contextual
    inspection, so it is also the admitted current side of the read-only
    comparison. The current path is never taken from a backup receipt.
    """
    policy, registry = _policy(settings)
    try:
        inspections = find_source_backups(source, policy, registry)
    except (ImageBackupRefusal, OSError, RuntimeError) as exc:
        QMessageBox.warning(parent, "Inspect Back Up Image", str(exc))
        return None
    if not inspections:
        QMessageBox.information(
            parent,
            "Inspect Back Up Image",
            "No protected backup of this exact image is recorded in the saved "
            "protected image backups folder. Nothing was read or changed.",
        )
        return None
    dialog = ImageBackupInspectionDialog(
        inspections, parent, admitted_current=source,
    )
    try:
        dialog.exec()
        return dialog.current_inspection
    finally:
        dialog.close()


def inspect_one_image_backup(parent, settings, paths):
    """Menu entry point: inspect the retained backup of exactly one image."""
    values = [Path(value) for value in paths if value]
    if len(values) != 1:
        QMessageBox.information(
            parent,
            "Inspect Back Up Image",
            "Inspect This Image's Backup works on exactly one image at a time. "
            "Select one image and try again. Nothing was read or changed.",
        )
        return None
    return open_image_backup_inspection(parent, settings, values[0])
