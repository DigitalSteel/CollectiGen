"""Choose the source of one canonical Generation Setup draft."""
from __future__ import annotations

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QRadioButton, QVBoxLayout,
)
from shiboken6 import isValid

from .components import BoundedSearchableComboBox, ContextHelpButton
from .help_content import section_help


class GenerationSetupSourceDialog(QDialog):
    """Keep the first decision small; exact identities are an optional route."""

    def __init__(self, characters, parent=None):
        super().__init__(parent)
        self._choice_kind = "manual"
        self._choosing_source = False
        self._completing = False
        self._result_delivered = False
        self._accepted_choice = None
        self._source_returns = ()
        self.setWindowTitle("Create a Generation Setup")
        self.resize(620, 360)
        layout = QVBoxLayout(self)
        heading_row = QHBoxLayout()
        heading = QLabel("Choose a starting point")
        heading.setObjectName("sectionTitle")
        heading_row.addWidget(heading, 1)
        self.help_button = ContextHelpButton(
            "Generation Setup Source", section_help("generation-setup-source"), self,
            learning_context="generation-setup-source", focus_scope=self,
        )
        heading_row.addWidget(self.help_button)
        layout.addLayout(heading_row)
        intro = QLabel(
            "Write a reusable setup yourself, or start with suggested details "
            "from images tagged with a known Character or Outfit. "
            "Suggestions are optional and reviewed before saving. "
            "Continue opens the next editor; nothing is saved or generated here."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.manual = QRadioButton("Write a setup manually")
        self.character = QRadioButton("Suggest from a Character")
        self.outfit = QRadioButton("Suggest from an Outfit")
        self.manual.setChecked(True)
        for option in (self.manual, self.character, self.outfit):
            layout.addWidget(option)
            option.toggled.connect(lambda checked: checked and self._update_choice())
        self.identity = BoundedSearchableComboBox(
            placeholder="Type to find a known Character or Outfit…", max_visible=12,
        )
        self.identity.setAccessibleName("Character or Outfit for suggested setup")
        self.identity.currentIndexChanged.connect(self._update_continue)
        self.identity.lineEdit().textChanged.connect(self._update_continue)
        layout.addWidget(self.identity)
        self.note = QLabel()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        layout.addStretch(1)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText("Continue")
        self.buttons.button(QDialogButtonBox.Ok).setProperty("primary", True)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self._characters = None if callable(characters) else characters
        self._load_characters = characters if callable(characters) else None
        self._identity_error = False
        self._update_choice()

    def _update_choice(self):
        if self._result_delivered or self._choosing_source or self._completing:
            return
        kind = self.source_kind
        self._choosing_source = True
        try:
            if not self._settle_reading():
                self._restore_choice()
                return
            provider = self._load_characters
            if (kind != "manual" and self._characters is None
                    and provider is not None and not self._identity_error):
                try:
                    value = provider()
                    self._source_returns = (*self._source_returns, (provider, value))
                    if self._load_characters is provider:
                        self._characters = value
                except (OSError, ValueError):
                    if self._load_characters is provider:
                        self._identity_error = True
            if (not isValid(self) or self._load_characters is not provider
                    or self.source_kind != kind or not self._settle_reading()):
                self._restore_choice()
                return
            self._populate_choice(kind)
            self._choice_kind = kind
        finally:
            self._choosing_source = False

    def _context(self):
        return (id(self._characters), id(self._load_characters), self._identity_error,
                self._choice_kind, self.source_kind, self.identity.currentData(),
                self.identity.currentText(), self._result_delivered)

    def _settle_reading(self):
        from .learning_help_search import close_learning_libraries
        if not isValid(self) or self._result_delivered: return False
        context = self._context()
        return close_learning_libraries(self) and isValid(self) and self._context() == context

    def _restore_choice(self):
        if not isValid(self) or self._result_delivered: return
        options = {"manual": self.manual, "character": self.character, "outfit": self.outfit}
        blockers = [QSignalBlocker(option) for option in options.values()]
        options[self._choice_kind].setChecked(True)
        del blockers
        self._update_continue()

    def _populate_choice(self, kind):
        if self._characters is None or kind == "manual":
            records = {}
        elif kind == "character":
            records = self._characters.characters
        else:
            records = self._characters.outfits
        self.identity.clear()
        self.identity.addItem("Choose a Character…" if kind == "character" else
                              "Choose an Outfit…", "")
        for record in sorted(records.values(), key=lambda item: (item.name.casefold(), item.id)):
            label = (self._characters.character_label(record.id) or record.name
                     if kind == "character" else record.name)
            self.identity.addItem(label, record.id, search_terms=record.aliases)
        self.identity.setVisible(kind != "manual")
        if kind == "manual":
            note = "You can add prompts, LoRAs, models and settings without an image source."
        elif self._identity_error:
            note = "Character and Outfit choices could not be read. You can still write a setup manually."
        elif not records:
            note = ("No known Character or Outfit of this type yet. Add one in Tag Encyclopedia, "
                    "or write a setup manually.")
        else:
            note = "Choose an exact identity; image-wide details are suggestions, not confirmed traits."
        self.note.setText(note)
        self._update_continue()

    def _update_continue(self):
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(self._ready())

    def _ready(self):
        kind = self.source_kind
        if kind == "manual": return True
        if self._characters is None: return False
        records = self._characters.characters if kind == "character" else self._characters.outfits
        return (bool(self.identity.currentData()) and self.identity.currentData() in records
                and self.identity.currentText() == self.identity.itemText(self.identity.currentIndex()))

    def done(self, result):
        if (not isValid(self) or self._result_delivered or self._completing
                or self._choosing_source): return
        if result == QDialog.Accepted and not self._completion_ready(): return
        self._completing = True
        try:
            if not self._settle_reading():
                self._restore_choice()
                return
            if result == QDialog.Accepted:
                if not self._completion_ready(): return
                self._accepted_choice = (self.source_kind, self.selected_identity, self._characters)
            self._result_delivered = True
            QDialog.done(self, result)
        finally:
            self._completing = False

    def _completion_ready(self):
        if self._ready(): return True
        self._update_continue()
        self.note.setText("Choose a current Character or Outfit from the list, or write a setup manually.")
        return False

    @property
    def source_kind(self):
        if self._accepted_choice is not None: return self._accepted_choice[0]
        return "character" if self.character.isChecked() else (
            "outfit" if self.outfit.isChecked() else "manual"
        )

    @property
    def selected_identity(self):
        if self._accepted_choice is not None: return self._accepted_choice[1]
        return self.identity.currentData() if self.source_kind != "manual" else None

    @property
    def characters(self):
        if self._accepted_choice is not None: return self._accepted_choice[2]
        return self._characters
