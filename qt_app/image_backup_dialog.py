"""Review and confirm one protected Back Up Image family."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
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
    execute_image_backup,
    find_source_backups,
    inspect_backup,
    preview_image_backup,
)

from .modal_feedback import FeedbackEnabledDialog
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

    def __init__(self, inspections, parent=None):
        super().__init__(parent)
        self.inspections = tuple(inspections)
        self.setWindowTitle("Inspect Back Up Image")
        self.resize(820, 520)
        self._building = False

        layout = QVBoxLayout(self)
        heading = QLabel("Retained protected backup")
        heading.setObjectName("sectionTitle")
        layout.addWidget(heading)
        intro = QLabel(
            "This is a read-only view of a backup that already exists in the saved "
            "protected image backups folder. Nothing is copied, restored or deleted."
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
        finally:
            self._building = False

    @property
    def current_inspection(self) -> BackupInspection:
        index = max(0, self.chooser.currentIndex())
        return self.inspections[index]


def open_image_backup_inspection(parent, settings, source):
    """Reopen the backups whose receipts name this exact source image."""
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
    dialog = ImageBackupInspectionDialog(inspections, parent)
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
