"""In-dialog saved-setup selection must carry the browser's reviewed digest."""
from types import SimpleNamespace

from PySide6.QtWidgets import QDialog
from core.generation_recipes import make_manual_recipe, recipe_storage_digest, save_recipe
from qt_app import generation_saved_work_dialog
from tests.test_generation_dialog import _dialog, app


def test_generate_picker_refuses_changed_setup_and_allows_fresh_review(app, tmp_path, monkeypatch):
    dialog = _dialog(tmp_path)
    original = dialog.plan.digest
    dialog._draft_saved_digest = original
    path = tmp_path / "setup.json"
    reviewed = make_manual_recipe("Saved settings", [], settings={"steps": 24})
    changed = {**reviewed, "settings": {"steps": 31}}
    save_recipe(path, changed)
    retained = path.read_bytes()

    class Browser:
        selected_path = path
        selected_digest = recipe_storage_digest(reviewed)
        background_work_finished = SimpleNamespace(connect=lambda callback: None)

        def __init__(self, *args, **kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    monkeypatch.setattr(generation_saved_work_dialog, "SavedGenerationWorkDialog", Browser)
    prepared = []

    def run(name, prepare, done):
        assert name == "load-recipe"
        try:
            prepared.append(prepare())
        except ValueError as error:
            dialog.status.setText(str(error))

    monkeypatch.setattr(dialog, "_run", run)
    try:
        dialog.load_recipe_button.click()
        assert not prepared
        assert "Reopen the list and review it again" in dialog.status.text()
        assert dialog.plan.digest == original and path.read_bytes() == retained
        Browser.selected_digest = recipe_storage_digest(changed)
        dialog.load_recipe_button.click()
        assert prepared[0][0]["settings"]["steps"] == 31
    finally:
        dialog.reject()
