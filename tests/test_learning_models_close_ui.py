"""Memory-only component evidence for Models reading-before-Close ordering."""
from types import SimpleNamespace

import pytest


@pytest.fixture(params=["base", "workspace"])
def owner(request, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.model_resource_dialog import ModelResourceDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog

    class Base(ModelResourceDialog):
        def _load(self): pass
        def _update_actions(self): pass

    class Workspace(ModelWorkspaceDialog):
        def __init__(self, registry, jobs, family):
            ModelResourceDialog.__init__(self, registry, jobs, family)
        def _load(self): pass
        def _update_actions(self): pass

    app = QApplication.instance() or QApplication([])
    events, cancels = [], []
    d = (Base if request.param == "base" else Workspace)(object(), SimpleNamespace(cancel=cancels.append), "SDXL")
    if request.param == "workspace":
        d._confirm_note_close = lambda: events.append("notes") or True
        for name in ["artwork", "import_plan", "usage", "swarm_onboarding", "swarm_import", "companion", "cache", "relocation", "copy"]:
            setattr(d, f"_request_{name}_close", lambda continuation, name=name: events.append(name) or True)
        d.browser = SimpleNamespace(close_artwork=lambda: events.append("browser"))
        d._close_known_folder_review = lambda: events.append("known folders") or True
        d._stash_notes = lambda: events.append("stash")
        d._note_drafts = {}
    d.show()
    app.processEvents()
    yield SimpleNamespace(dialog=d, app=app, events=events, cancels=cancels, kind=request.param)
    d._task = None
    d._settle_reading = lambda: True
    d.reject()
    d.deleteLater()
    app.processEvents()


@pytest.mark.parametrize("action", ["reject", "accept", "close", "done_rejected", "done_accepted"])
def test_reading_refusal_precedes_all_owner_side_effects(owner, action):
    from PySide6.QtWidgets import QDialog
    d = owner.dialog
    task = SimpleNamespace(job_id="memory")
    d._task = task
    calls = []
    d._settle_reading = lambda: calls.append("reading") or False
    before = d.status.text()
    if action.startswith("done_"):
        d.done(QDialog.Rejected if action == "done_rejected" else QDialog.Accepted)
    else: getattr(d, action)()
    assert calls == ["reading"]
    assert not d._closing and d._task is task
    assert owner.cancels == [] and owner.events == []
    assert d.isVisible() and d.status.text() == before


@pytest.mark.parametrize("action", ["reject", "done_rejected"])
def test_approved_rejected_close_drains_memory_task_then_finishes_once(owner, action):
    from PySide6.QtWidgets import QDialog
    d = owner.dialog
    d._settle_reading = lambda: True
    task = SimpleNamespace(job_id="memory")
    d._task = task
    finished = []
    d.finished.connect(finished.append)
    if action == "reject": d.reject()
    else: d.done(QDialog.Rejected)
    assert d._closing and d._task is task and d.isVisible()
    assert owner.cancels == ["memory"] and finished == []
    d._finish(task, lambda value: pytest.fail("UI followup during Close"), object())
    assert not d.isVisible() and d._task is None and finished == [QDialog.Rejected]
    d._finish(task, lambda value: pytest.fail("duplicate callback"), object())
    assert finished == [QDialog.Rejected]


@pytest.mark.parametrize("action", ["accept", "done_accepted"])
def test_accepted_completion_cannot_hide_busy_owner(owner, action):
    from PySide6.QtWidgets import QDialog
    d = owner.dialog
    d._settle_reading = lambda: True
    d._task = SimpleNamespace(job_id="memory")
    if action == "accept": d.accept()
    else: d.done(QDialog.Accepted)
    assert d.isVisible() and not d._closing
    assert owner.cancels == [] and owner.events == []
    assert "still in progress" in d.status.text()


def test_closing_owner_does_not_start_new_work_or_accept(owner):
    from PySide6.QtWidgets import QDialog
    d = owner.dialog
    d._closing = True
    d._run("Must not start", lambda job: pytest.fail("new work while closing"), lambda value: None)
    assert d._task is None
    d.done(QDialog.Accepted)
    assert d.isVisible() and owner.events == []


def test_real_marked_reader_refusal_keeps_owner_and_job_then_allows_retry(owner):
    from PySide6.QtWidgets import QDialog
    class Reader(QDialog):
        allow_close = False
        def closeEvent(self, event):
            if self.allow_close: event.accept()
            else: event.ignore()
    d = owner.dialog
    child = Reader(d)
    child.setProperty("collectigenLearningLibraryOwner", True)
    child.show()
    d._task = SimpleNamespace(job_id="memory")
    d.reject()
    assert not d._closing and owner.cancels == [] and owner.events == []
    assert child.isVisible() and d.isVisible()
    child.allow_close = True
    d.reject()
    assert d._closing and owner.cancels == ["memory"]
    d._finish(d._task, lambda value: pytest.fail("UI replay"), object())
    assert not d.isVisible() and d.result() == QDialog.Rejected
