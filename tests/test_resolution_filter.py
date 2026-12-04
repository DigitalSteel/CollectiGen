from __future__ import annotations

from types import SimpleNamespace

from PySide6.QtWidgets import QApplication

from core.resolution_policy import ResolutionState
from qt_app.resolution_filter import ResolutionFilter


class _Registry:
    def __init__(self, profiles):
        self.profiles = profiles

    def profile_for_path(self, path):
        return self.profiles.get(str(path))


def _filter(profiles=()):
    QApplication.instance() or QApplication([])
    registry = _Registry(dict(profiles))
    state = SimpleNamespace(
        settings=SimpleNamespace(library_registry=lambda: registry),
        jobs=None,
    )
    return ResolutionFilter(state)


def test_resolution_filter_ands_existing_paths_and_keeps_dimensions_unavailable_distinct(tmp_path):
    widget = _filter()
    below, within, missing = (tmp_path / name for name in ("below.png", "within.png", "missing.png"))
    widget.records = {
        below: SimpleNamespace(state=ResolutionState.BELOW_PREFERRED),
        within: SimpleNamespace(state=ResolutionState.WITHIN_PREFERRED),
    }

    widget.combo.setCurrentIndex(widget.combo.findData(ResolutionState.BELOW_PREFERRED.value))
    assert widget.filter_paths((within, below, missing)) == [below]

    widget.combo.setCurrentIndex(widget.combo.findData(ResolutionState.DIMENSIONS_UNAVAILABLE.value))
    assert widget.filter_paths((within, below, missing)) == [missing]


def test_command_menu_keeps_filter_state_counts_and_active_gallery_scope(tmp_path):
    widget=_filter()
    menu=widget.use_command_surface()
    actions=menu.actions()
    below=next(action for action in actions if action.data()==ResolutionState.BELOW_PREFERRED.value)
    assert widget.isHidden() and widget.combo.isHidden()
    below.trigger()
    assert widget.selected_state()==ResolutionState.BELOW_PREFERRED.value
    assert not widget.isHidden()
    assert widget.label.text()=="Resolution: Below Preferred"
    assert below.isChecked() and sum(action.isChecked() for action in actions)==1
    widget.records={tmp_path/"small.png":SimpleNamespace(state=ResolutionState.BELOW_PREFERRED)}
    widget._refresh_combo()
    assert menu.actions()==actions
    assert below.text()=="Below Preferred (1)" and below.isChecked()
    actions[0].trigger()
    assert widget.selected_state()=="" and widget.isHidden()
    assert actions[0].isChecked()
    widget.shutdown(); widget.close()


def test_resolution_filter_auto_inspects_only_non_local_named_paths_and_is_population_noop(tmp_path, monkeypatch):
    safe = tmp_path / "shared.png"
    private = tmp_path / "private.png"
    widget = _filter(((str(safe), SimpleNamespace(role="network_shared")),
                     (str(private), SimpleNamespace(role="local_only"))))
    requested = []
    def start():
        if widget._pending_paths:
            requested.append(tuple(widget._pending_paths))
        widget._pending_paths.clear()
    monkeypatch.setattr(widget, "_start_pending", start)

    widget.observe_population((safe, private))
    widget.observe_population((safe, private))

    assert requested == [(safe,)]


def test_resolution_filter_policy_invalidation_and_timed_recheck_only_queue_work(tmp_path, monkeypatch):
    safe = tmp_path / "shared.png"
    widget = _filter(((str(safe), SimpleNamespace(role="network_shared")),))
    queued=[]
    monkeypatch.setattr(widget, "_start_pending", lambda: queued.append(set(widget._pending_paths)))

    widget.observe_population((safe,))
    widget.records[safe] = SimpleNamespace(state=ResolutionState.WITHIN_PREFERRED)
    widget.invalidate_policy()
    widget.recheck_known()

    assert widget.records == {}
    assert queued[-1] == {safe}


def test_resolution_filter_shutdown_cancels_owned_task():
    widget = _filter()
    task = SimpleNamespace(cancelled=False)
    task.cancel = lambda: setattr(task, "cancelled", True)
    widget._task = task

    widget.shutdown()

    assert task.cancelled
    assert widget._task is None


def test_timed_recheck_does_not_queue_another_scan_while_busy(tmp_path, monkeypatch):
    widget = _filter()
    widget._known_paths = {tmp_path / "synthetic.png"}
    widget._task = object()
    started = []
    monkeypatch.setattr(widget, "_start_pending", lambda: started.append(True))
    widget.recheck_known()
    assert not started
    assert not widget._pending_paths
    widget._task = None
    widget.shutdown()


def test_dataset_clears_finished_dimension_status_without_erasing_other_activity():
    from qt_app.components import PageHeader
    from qt_app.dataset_page import DatasetPage
    QApplication.instance() or QApplication([])
    owner = SimpleNamespace(header=PageHeader("Dataset"))
    DatasetPage._resolution_status_changed(owner, "Checking image dimensions: 73 of 73")
    assert owner.header.status.text().startswith("Checking image dimensions:")
    DatasetPage._resolution_status_changed(owner, "")
    assert owner.header.status.text() == ""
    owner.header.set_status("Preparing training data")
    DatasetPage._resolution_status_changed(owner, "")
    assert owner.header.status.text() == "Preparing training data"
    owner.header.close()


def test_resolution_filter_requeues_a_result_from_an_old_policy(tmp_path, monkeypatch):
    safe = tmp_path / "shared.png"
    widget = _filter(((str(safe), SimpleNamespace(role="network_shared")),))
    widget._known_paths = {safe}
    widget._generation = 1
    widget._policy_generation = 1
    task = object()
    widget._task = task
    started=[]
    monkeypatch.setattr(widget, "_start_pending", lambda: started.append(set(widget._pending_paths)))

    widget._complete(task, (1, 0, 0, (SimpleNamespace(path=safe),), ""))

    assert widget.records == {}
    assert started == [{safe}]


def test_resolution_filter_publishes_only_paths_still_in_current_safe_scope(tmp_path, monkeypatch):
    safe, removed = tmp_path / "safe.png", tmp_path / "removed.png"
    widget = _filter()
    widget._known_paths = {safe}
    widget._generation = 1
    task = object()
    widget._task = task
    published=[]
    import qt_app.resolution_dialog as dialog
    monkeypatch.setattr(dialog, "schedule_automatic_resizing", lambda _parent, records: published.extend(records))

    widget._complete(task, (1, 0, 0, (
        SimpleNamespace(path=safe, state=ResolutionState.WITHIN_PREFERRED),
        SimpleNamespace(path=removed, state=ResolutionState.BELOW_PREFERRED),
    ), ""))

    assert set(widget.records) == {safe}
    assert [record.path for record in published] == [safe]
