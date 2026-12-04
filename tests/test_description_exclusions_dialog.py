from __future__ import annotations

from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from qt_app.description_exclusions_dialog import DescriptionExclusionsDialog


class Settings(SimpleNamespace):
    def __init__(self, values=(), *, fail=False):
        super().__init__(ignored_plain_language_sentences=list(values))
        self.fail = fail
        self.saved = 0

    def save(self):
        self.saved += 1
        if self.fail:
            raise OSError("synthetic settings refusal")


def _app():
    return QApplication.instance() or QApplication([])


def test_empty_state_and_searchable_checked_restore():
    app = _app()
    empty = DescriptionExclusionsDialog(Settings())
    empty.show()
    app.processEvents()
    assert empty.empty_label.isVisible()
    assert "No descriptions" in empty.empty_label.text()
    assert not empty.restore_button.isEnabled()
    empty.close()

    settings = Settings(["Blue sky.", "Warm light."])
    dialog = DescriptionExclusionsDialog(settings)
    dialog.show()
    app.processEvents()
    dialog.ignored_items.topLevelItem(0).setCheckState(0, Qt.Checked)
    dialog.search.setText("warm")
    app.processEvents()
    assert dialog.ignored_items.topLevelItem(0).isHidden() != dialog.ignored_items.topLevelItem(1).isHidden()
    assert dialog.selection_status.text() == "1 checked (1 hidden by search)"
    dialog.check_all_button.click()
    assert dialog.restore_button.isEnabled()
    assert dialog.selection_status.text() == "2 checked (1 hidden by search)"
    dialog.restore_button.click()
    assert dialog.changed
    assert settings.ignored_plain_language_sentences == []
    dialog.close()


def test_restore_failure_keeps_rows_checked_and_settings_unchanged(monkeypatch):
    app = _app()
    settings = Settings(["Synthetic sentence."], fail=True)
    dialog = DescriptionExclusionsDialog(settings)
    item = dialog.ignored_items.topLevelItem(0)
    item.setCheckState(0, Qt.Checked)
    warnings = []
    monkeypatch.setattr(
        "qt_app.description_exclusions_dialog.QMessageBox.warning",
        lambda *_args: warnings.append(True),
    )

    dialog.restore_button.click()
    app.processEvents()

    assert warnings
    assert item.checkState(0) == Qt.Checked
    assert settings.ignored_plain_language_sentences == ["Synthetic sentence."]
    assert not dialog.changed
