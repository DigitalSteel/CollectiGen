"""The Generate source choice does not invent an absent Character or Outfit."""
from types import SimpleNamespace

from PySide6.QtWidgets import QDialogButtonBox

from qt_app.generation_setup_source_dialog import GenerationSetupSourceDialog


def test_empty_character_and_outfit_choices_keep_manual_authoring(qt_test_scope):
    dialog = GenerationSetupSourceDialog(SimpleNamespace(characters={}, outfits={}))
    try:
        assert dialog.manual.isChecked()
        assert dialog.buttons.button(QDialogButtonBox.Ok).isEnabled()
        dialog.character.click()
        assert not dialog.buttons.button(QDialogButtonBox.Ok).isEnabled()
        assert "Tag Encyclopedia" in dialog.note.text()
        dialog.outfit.click()
        assert not dialog.buttons.button(QDialogButtonBox.Ok).isEnabled()
        dialog.manual.click()
        assert dialog.buttons.button(QDialogButtonBox.Ok).isEnabled()
    finally:
        dialog.close()


def test_manual_route_does_not_require_character_store(qt_test_scope):
    calls = []

    def unavailable():
        calls.append(True)
        raise OSError("synthetic unavailable store")

    dialog = GenerationSetupSourceDialog(unavailable)
    try:
        assert not calls
        assert dialog.buttons.button(QDialogButtonBox.Ok).isEnabled()
        dialog.character.click()
        assert calls == [True]
        assert "could not be read" in dialog.note.text()
        assert not dialog.buttons.button(QDialogButtonBox.Ok).isEnabled()
        dialog.manual.click()
        assert dialog.buttons.button(QDialogButtonBox.Ok).isEnabled()
    finally:
        dialog.close()
