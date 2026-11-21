"""Exercise the in-dialog draft picker against a file changed after selection."""
from PySide6.QtWidgets import QDialog
from core.generation_planning import load_plan_with_digest, save_plan
from qt_app import generation_saved_work_dialog
from tests.test_generation_dialog import _dialog, app


def test_resume_draft_refuses_changed_bytes_and_allows_fresh_selection(app, tmp_path, monkeypatch):
    dialog = _dialog(tmp_path)
    original = dialog.plan.digest
    dialog._draft_saved_digest = original
    target = tmp_path / "saved.json"
    save_plan(target, dialog.plan)
    _, reviewed = load_plan_with_digest(target)
    target.write_bytes(target.read_bytes() + b" ")
    raw = target.read_bytes()

    class Browser:
        selected_path = target
        selected_digest = reviewed

        def __init__(self, *args, **kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

        def has_active_background_work(self):
            return False

    monkeypatch.setattr(generation_saved_work_dialog, "SavedGenerationWorkDialog", Browser)
    loaded = []

    def run(key, read, done):
        assert key == "load"
        try:
            loaded.append(read())
        except ValueError as error:
            dialog.status.setText(str(error))

    monkeypatch.setattr(dialog, "_run", run)
    try:
        dialog.resume_saved_draft()
        assert not loaded
        assert "Refresh and choose it again" in dialog.status.text()
        assert dialog.plan.digest == original and target.read_bytes() == raw
        Browser.selected_digest = load_plan_with_digest(target)[1]
        dialog.resume_saved_draft()
        assert loaded[0][1] == Browser.selected_digest
    finally:
        dialog.reject()
