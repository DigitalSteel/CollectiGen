"""Manager's version policy view; existing owners still run all package actions."""
from dataclasses import dataclass

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QPushButton, QVBoxLayout,
)


NAMES = {
    'collectigen.suite-manager': 'Suite Manager',
    'collectigen.generate': 'Generate',
    'collectigen.train': 'Train',
    'collectigen.media-organizer': 'Media Organizer',
    'collectigen.tag-encyclopedia': 'Tag Encyclopedia',
}


@dataclass(frozen=True)
class VersionRow:
    installed: str | None
    channel: str | None
    available: str | None
    status: str
    busy: bool
    history_status: str
    saved_work: str = ''
    can_check: bool = True
    can_pin: bool = True
    can_follow: bool = False
    follow_reason: str = ''


class ManageVersionsDialog(QDialog):
    def __init__(self, store, row_for, check, changed, parent=None, *, review=None, history_for=None):
        super().__init__(parent)
        self.setWindowTitle('Manage versions')
        self.resize(560, 430)
        self.store, self.row_for, self.check_component, self.changed = store, row_for, check, changed
        self.history_for = history_for
        self._history_key = None
        self._history_value = None
        layout = QVBoxLayout(self)
        self.component = QComboBox()
        self.component.setAccessibleName('Application')
        for key, name in NAMES.items():
            self.component.addItem(name, key)
        layout.addWidget(self.component)
        self.summary = QLabel()
        self.summary.setTextFormat(Qt.PlainText)
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.summary)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.PlainText)
        layout.addWidget(self.message)
        self.follow = QCheckBox('Follow latest compatible at a safe moment')
        self.follow.setAccessibleName('Follow latest compatible')
        self.follow.setToolTip('Off by default. When checked, an explicit check or an idle Manager '
            'moment may update this app without another prompt, only while it is idle and on the '
            'same signed channel. An exact pin wins. First installs and running apps stay manual.')
        layout.addWidget(self.follow)
        self.follow_note = QLabel()
        self.follow_note.setWordWrap(True)
        self.follow_note.setTextFormat(Qt.PlainText)
        layout.addWidget(self.follow_note)
        self.history_label = QLabel('Version history (read-only)')
        layout.addWidget(self.history_label)
        self.history = QListWidget()
        self.history.setAccessibleName('Version history')
        self.history.setSelectionMode(QAbstractItemView.NoSelection)
        self.history.setWordWrap(True)
        self.history.setMaximumHeight(130)
        layout.addWidget(self.history)
        actions = QHBoxLayout()
        self.pin = QPushButton('Pin installed version')
        self.check = QPushButton('Check for updates')
        self.review = QPushButton('Open update controls…')
        self.review.setVisible(review is not None)
        if review is not None:
            self.review.clicked.connect(lambda: review(self.component.currentData()))
        close = QPushButton('Close')
        for button in (self.pin, self.check, self.review, close):
            button.setAutoDefault(False)
            actions.addWidget(button)
        layout.addLayout(actions)
        self.component.currentIndexChanged.connect(self.select_component)
        self.pin.clicked.connect(self.toggle_pin)
        self.check.clicked.connect(self.request_check)
        self.follow.toggled.connect(self.toggle_follow)
        close.clicked.connect(self.close)
        self.timer = QTimer(self, interval=350)
        self.timer.timeout.connect(self.render)
        self.render()

    def showEvent(self, event):
        super().showEvent(event)
        self.render()
        self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def select_component(self):
        self.message.clear()
        self.render()

    def render(self):
        key = self.component.currentData()
        row = self.row_for(key)
        policy = self.store.read(key)
        lines = [f'Installed: {row.installed or "Not verified"}   |   Track: {row.channel or "Unavailable"}',
                 f'Available: {row.available or "No verified offer"}',
                 'Review the offer in the app’s update controls before replacing any files.' if row.available else '',
                 policy.update_hold or getattr(policy, 'preference_text', '')
                 or 'Follow latest compatible · manual checks',
                 row.status, row.saved_work, row.history_status]
        text = '\n'.join(line for line in lines if line)
        if self.summary.text() != text:
            self.summary.setText(text)
        self.pin.setText('Unpin and follow latest' if policy.pin else 'Pin installed version')
        self.pin.setEnabled(policy.readable and not row.busy and bool(policy.pin or (row.installed and row.can_pin)))
        self.check.setEnabled(row.can_check and not row.busy)
        self.review.setEnabled(row.channel is not None and not row.busy)
        self.follow.blockSignals(True)
        self.follow.setChecked(bool(getattr(policy, 'follow_latest', False)))
        self.follow.blockSignals(False)
        self.follow.setEnabled(policy.readable and not row.busy and row.can_follow)
        self.follow_note.setText(row.follow_reason or (
            'When checked, an explicit check or an idle Manager moment may update this app without '
            'another prompt, only while it is idle and on the same signed channel. An exact pin wins. '
            'First installs and running apps stay manual.'))
        self.render_history(key, row, policy)

    def toggle_follow(self, checked):
        key = self.component.currentData()
        row, policy = self.row_for(key), self.store.read(key)
        if not row.can_follow or row.busy or not policy.readable:
            return
        try:
            self.store.set_follow_latest(key, bool(checked))
            self.message.setText('Following latest compatible. Check for updates when you are ready.'
                if checked else 'Manual checks. Updates wait for your confirmation.')
        except (ValueError, OSError):
            self.message.setText('Could not verify the version preference. Check Manager’s data folder and try again.')
        self.changed(key)
        self.render()

    def render_history(self, key, row, policy):
        cache_key = (key, row.installed, policy.pin if policy.readable else '')
        if self._history_key != cache_key:
            try:
                value = self.history_for(key) if self.history_for is not None else None
            except Exception:
                value = None
            self._history_key, self._history_value = cache_key, value
        value = self._history_value
        self.history.clear()
        if value is None:
            self.history.addItem('Version history is not available in this build.')
            return
        if value.pin_note:
            self.history.addItem(value.pin_note)
        if value.unavailable:
            self.history.addItem(value.unavailable)
        for entry in value.entries:
            if entry.from_version:
                text = f'{entry.from_version} → {entry.to_version} · {entry.source}'
            else:
                text = f'{entry.to_version} · {entry.source}'
            text += (' · Available: ' + (entry.saved_data or 'code-only')) if entry.available else (' · Unavailable: ' + entry.reason)
            item = QListWidgetItem(text)
            item.setToolTip(text)
            self.history.addItem(item)

    def toggle_pin(self):
        key = self.component.currentData()
        row, policy = self.row_for(key), self.store.read(key)
        if row.busy or not policy.readable or not (policy.pin or (row.installed and row.can_pin)):
            return
        try:
            if policy.pin:
                self.store.unpin(key)
                self.message.setText('Now following the current track. Check for updates when you are ready.')
            else:
                self.store.pin(key, row.installed)
                self.message.setText('Pin saved. Other applications keep their own settings.')
        except (ValueError, OSError):
            self.message.setText('Could not verify the version preference. Check Manager’s data folder and try again.')
        self.changed(key)
        self.render()

    def request_check(self):
        key = self.component.currentData()
        row = self.row_for(key)
        if row.can_check and not row.busy:
            self.check_component(key)
        self.render()
