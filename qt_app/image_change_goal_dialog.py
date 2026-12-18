"""One source-image goal choice; the existing workspaces own every effect."""
from __future__ import annotations

from pathlib import Path
from contextlib import contextmanager

from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QRadioButton, QVBoxLayout,
)
from shiboken6 import isValid
from .components import ContextHelpButton
from .help_content import section_help
from .status_notifications import FooterMessageBox as QMessageBox


class ImageChangeGoalDialog(QDialog):
    _CHOICES = (
        ("faithful", "Make it larger without redrawing it",
         "Resize existing pixels. This cannot recover missing detail."),
        ("detail", "Enlarge with an AI detail model",
         "A local ESRGAN upscaler may invent fine detail. It is not a general blur, noise, or damage repair tool; a compatible model is required."),
        ("close", "Make a close variation",
         "Start a new image from this one with a lower-change starting strength. Details may still change."),
        ("transform", "Change the image substantially",
         "Start a new image with a higher-change starting strength. Identity, text, pose, and style may change."),
    )

    def __init__(self, source: Path, parent=None):
        super().__init__(parent)
        self._source = source
        self._goal_index = 0
        self._reading_intent = False
        self._result_delivered = False
        self.setWindowTitle("Choose What to Do with This Image")
        self.resize(660, 430)
        layout = QVBoxLayout(self)
        heading = QLabel("What would you like to do with this image?")
        heading.setObjectName("sectionTitle")
        heading_row = QHBoxLayout()
        heading_row.addWidget(heading, 1)
        self.help_button = ContextHelpButton('Choose an Image Change Goal',
            section_help('image-change-goal'), self,
            learning_context='image-change-goal', focus_scope=self)
        heading_row.addWidget(self.help_button)
        layout.addLayout(heading_row)
        scope = QLabel(f"Inspected image: {source.name}")
        scope.setTextFormat(Qt.PlainText)
        scope.setWordWrap(True)
        layout.addWidget(scope)
        self.choices = QButtonGroup(self)
        self.buttons = {}
        for index, (key, title, explanation) in enumerate(self._CHOICES):
            button = QRadioButton(title)
            button.setAccessibleDescription(explanation)
            self.choices.addButton(button, index)
            self.buttons[key] = button
            layout.addWidget(button)
            detail = QLabel(explanation)
            detail.setWordWrap(True)
            detail.setContentsMargins(24, 0, 0, 5)
            layout.addWidget(detail)
        self.buttons["faithful"].setChecked(True)
        self.choices.idToggled.connect(self._choice_changed)
        assurance = QLabel(
            "Continue opens a separate review; it does not change this image or start a job. "
            "Original pixels and reviewed Image Knowledge stay unchanged."
        )
        assurance.setWordWrap(True)
        layout.addWidget(assurance)
        self.reading_status = QLabel('')
        self.reading_status.setTextFormat(Qt.PlainText)
        self.reading_status.setWordWrap(True)
        layout.addWidget(self.reading_status)
        layout.addStretch(1)
        self.actions = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.continue_button = self.actions.addButton("Continue", QDialogButtonBox.AcceptRole)
        self.actions.accepted.connect(self.accept)
        self.actions.rejected.connect(self.reject)
        layout.addWidget(self.actions)

    def selected_intent(self) -> str:
        checked = self.choices.checkedId()
        return self._CHOICES[checked][0]

    def _reading_context(self):
        buttons = tuple(self.buttons.items())
        return ((self._source, self.parentWidget(), self.choices, self.actions,
                self.continue_button, *(button for _, button in buttons)),
            (self._goal_index, self.choices.checkedId() if isValid(self.choices) else None, self._result_delivered,
                tuple(key for key, _ in buttons), self._CHOICES,
                tuple((self.choices.id(button), button.isChecked())
                    if isValid(self.choices) and isValid(button) else ('deleted', None)
                    for _, button in buttons)))

    @contextmanager
    def _settle_reading(self):
        if not isValid(self) or self._reading_intent or self._result_delivered:
            yield False
            return
        self._reading_intent = True
        try:
            context = self._reading_context()
            from .learning_help_search import close_learning_libraries
            if not close_learning_libraries(self):
                if isValid(self):
                    self.reading_status.setText('Finish or save independent reading, then choose the action again. Your selected goal stays unchanged.')
                yield False
                return
            if not isValid(self):
                yield False
                return
            try:
                current = self._reading_context()
                matches = (len(context[0]) == len(current[0])
                    and all(a is b for a, b in zip(context[0], current[0]))
                    and context[1] == current[1])
            except RuntimeError:
                matches = False
            if not matches:
                self.reading_status.setText('The image choice changed while reading was settled. Review the current goal and choose the action again.')
            yield matches
        finally:
            self._reading_intent = False

    def _choice_changed(self, index, checked):
        if not checked:return
        proposed = self.choices.button(index)
        previous = self.choices.button(self._goal_index)
        if previous is None:return
        with QSignalBlocker(self.choices):previous.setChecked(True)
        with self._settle_reading() as ready:
            if not ready:return
            if proposed is None or self.choices.button(index) is not proposed:return
            with QSignalBlocker(self.choices):proposed.setChecked(True)
            self._goal_index = index
            self.reading_status.clear()

    def done(self, result):
        with self._settle_reading() as ready:
            if not ready:return
            if result == QDialog.Accepted:
                if not isValid(self.choices) or any(not isValid(button) for button in self.buttons.values()):return
                index = self.choices.checkedId()
                if (index != self._goal_index or not 0 <= index < len(self._CHOICES)
                        or self.choices.button(index) is not self.buttons.get(self._CHOICES[index][0])):
                    self.reading_status.setText('Review a valid image-change goal before continuing.')
                    return
            self._result_delivered = True
            QDialog.done(self, result)


def choose_image_change_goal(parent, source: Path) -> str | None:
    dialog = ImageChangeGoalDialog(Path(source), parent)
    return dialog.selected_intent() if dialog.exec() == QDialog.Accepted else None


def open_image_change_goal(parent, source: Path) -> None:
    """Route one reviewed choice to its existing, separate authority."""
    source = Path(source)
    if not source.is_file():
        QMessageBox.information(parent, "Inspected image unavailable",
            "This image is no longer at its inspected location. Refresh the gallery and choose an available image.")
        return
    intent = choose_image_change_goal(parent, source)
    if intent is not None and not source.is_file():
        QMessageBox.information(parent, "Inspected image unavailable",
            "This image changed location while you were choosing a goal. Refresh the gallery and choose it again.")
        return
    if intent in {"faithful", "detail"}:
        from .resolution_dialog import open_resolution_workspace
        open_resolution_workspace(parent, paths=(source,),
            initial_method="lanczos" if intent == "faithful" else "esrgan")
    elif intent in {"close", "transform"}:
        from .generation_workflow import open_generation_workspace
        open_generation_workspace(parent, paths=(source,), remix=True,
            initial_image_intent=intent)
