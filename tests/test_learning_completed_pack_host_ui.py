"""Exact G31 source methods/real dialog over inert owners; no native stack import."""
import ast
from dataclasses import dataclass
import json
from pathlib import Path
from time import monotonic
from types import SimpleNamespace as NS

import pytest
from PySide6 import QtWidgets
from PySide6.QtCore import Qt, QSize, QTimer, QSignalBlocker
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QWidget
from shiboken6 import isValid

from qt_app.components import bounded_window_size, IndeterminateActivityBar, ContextHelpButton
from qt_app.dialog_lifetime import LearningOwnerDialog, learning_dialog_choices, settle_learning_action
from qt_app.help_content import section_help
from test_learning_focused_help_ui import library, wait_for, capture
from test_learning_guided_review_completion_ui import guided_source_font

ROOT = Path(__file__).resolve().parents[1]


class Reading(QDialog):
    def __init__(self, parent, marker="collectigenLearningLibraryOwner", callback=None):
        super().__init__(parent)
        self.setProperty(marker, True)
        self.refuse, self.callback, self.attempts = True, callback, 0
        self.show()

    def closeEvent(self, event):
        self.attempts += 1
        if self.refuse:event.ignore();return
        callback, self.callback = self.callback, None
        if callback is not None:callback()
        super().closeEvent(event)


@dataclass(frozen=True)
class SyntheticAcceptedSource:
    kind: str
    path: Path
    read_only: bool = True
    read_binding: object = None
    publication: object = None
    native_adapter: object = None
    candidate_only: bool = False

    def __post_init__(self):
        # This is an inert descriptor seam, not Reader/native admission evidence.
        assert self.kind in {"native", "export"}


@pytest.fixture
def source_types():
    namespace = {name:getattr(QtWidgets, name) for name in dir(QtWidgets)}
    namespace.update(__name__="qt_app._learning_completed_pack_source", Qt=Qt, QSize=QSize, QTimer=QTimer, QSignalBlocker=QSignalBlocker,
        Path=Path, monotonic=monotonic, json=json, bounded_window_size=bounded_window_size,
        IndeterminateActivityBar=IndeterminateActivityBar, ContextHelpButton=ContextHelpButton,
        section_help=section_help, LearningOwnerDialog=LearningOwnerDialog,
        learning_dialog_choices=learning_dialog_choices, settle_learning_action=settle_learning_action,
        AcceptedCatalogSource=SyntheticAcceptedSource,
        TagDatabaseController=lambda **k:pytest.fail("No native/writable controller construction"))
    # Reuse the exact small presentation helper; never import suite initializers/hosts.
    cards = ast.parse((ROOT / "suite_core/manager/ui_cards.py").read_bytes())
    helper = next(n for n in cards.body if isinstance(n, ast.FunctionDef) and n.name == "disclosure_panel")
    exec(compile(ast.Module(body=[helper], type_ignores=[]), "<exact-disclosure-panel>", "exec"), namespace)
    dialog_source = ROOT / "qt_app/completed_pack_restore_dialog.py"
    dialog = next(n for n in ast.parse(dialog_source.read_bytes()).body
        if isinstance(n, ast.ClassDef) and n.name == "CompletedPackRestoreDialog")
    exec(compile(ast.Module(body=[dialog], type_ignores=[]), str(dialog_source), "exec"), namespace)
    host_source = ROOT / "suite_core/encyclopedia/catalog_ui.py"
    original = next(n for n in ast.parse(host_source.read_bytes()).body
        if isinstance(n, ast.ClassDef) and n.name == "EncyclopediaCatalogHost")
    names = {"_settle_restore_preview", "open_database", "close_ready", "_clear_read_only_authorities", "accept_delivery"}
    host = ast.ClassDef(name="ExactSourceHost", bases=[], keywords=[],
        body=[n for n in original.body if isinstance(n, ast.FunctionDef) and n.name in names],
        decorator_list=[], type_params=[])
    assert len(host.body) == len(names)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[host], type_ignores=[])), str(host_source), "exec"), namespace)
    return namespace["CompletedPackRestoreDialog"], namespace["ExactSourceHost"]


@pytest.fixture
def owner(qt_test_scope, source_types):
    Dialog, Host = source_types
    calls = []
    class Controller:
        def __init__(self, executor):
            self.executor = executor
            self.choice = None
            self.pending_feedback = self.completed_listing = self.completed_review = self.result = None
            self.close_held = self.pending = self.closed = self.faulted = False
            self.apply_authorized = self.can_request = self.can_connect = True
            self.cancel_requested = False
            self.reason = self.error = self.last_operation = ""
            self.phase = "Synthetic idle"
            self.choices, self.index = (), -1
            self.review = self.connection_review = self._binding = None

        def cancel(self):
            calls.append("controller.cancel")
            self.review = self.completed_review = self.connection_review = None
            self.reason = "Preview discarded. No operation requested."

        def begin_close(self):
            calls.append("controller.begin_close")
            self.closed = True
            self.cancel()

        def request_completed(self, *args, **kwargs):calls.append(("completed", args, kwargs))
        def request(self, *args, **kwargs):calls.append(("ordinary", args, kwargs))
        def connect(self, *args, **kwargs):calls.append(("connect", args, kwargs))

    host = Host()
    host.window = QWidget()
    host.window.status = QLabel()
    host.window.cancel_work_button, host.window.cancel_close_button = QPushButton(), QPushButton()
    host.window.publication = object()
    host.window._set_commands = lambda:calls.append("commands")
    qt_test_scope.show(host.window, size=(1100, 820))
    executor = NS(close_held=False, closed=False)
    def begin_executor():calls.append("executor.begin_close");executor.closed = True
    executor.begin_close = begin_executor
    executor.submit = lambda *a, **k:calls.append(("submit", a, k)) or object()
    host.executor, host.controller = executor, Controller(executor)
    host.restore_dialog = host.dialog = host.pane = host.editing_bridge = None
    host.service = NS(view=None, choice=object(), import_review=object(), connection_review=object(),
        open_catalog=lambda *a:pytest.fail("Never execute catalog loading"))
    host.accepted_source = NS(kind="native", path=Path("synthetic-old-catalog"), read_only=False, directory_pin=None)
    host._accepted_native_adapter = object()
    host._pending_read_view = None
    host._closing = host._cancelled = host.busy = False
    host._read_generation = host._opening_generation = 1
    host.entry_check = host.entry_future = None
    host.entry_close_started = False
    host.default_acquisition = host.help = None
    host.package_future = None
    host.jobs = NS(shutdown=lambda **k:calls.append("jobs.shutdown") or True)
    host.timer = NS(stop=lambda:calls.append("timer.stop"))
    host._retire_editor = lambda:calls.append("editor.retire") or True
    host.cancel = lambda:calls.append("host.cancel")
    host.invalidate_default_baseline = lambda:calls.append("baseline.invalidate")
    host._write_actions_allowed = lambda:True
    host.reader_delivery_error = ""
    host.reader_delivery_result = host.reader_delivery_publication = None
    host.reader_delivery_ok = False
    host.catalog_accepted = NS(emit=lambda value:calls.append(("published", value)))
    d = Dialog(host)
    host.restore_dialog = d
    qt_test_scope.show(d, size=(1000, 740))
    calls.clear()
    yield NS(host=host, d=d, calls=calls, scope=qt_test_scope)
    if isValid(d):
        host.controller.close_held = host.controller.pending = host.executor.close_held = False
        for reader in d.findChildren(Reading):
            reader.callback = None;reader.refuse = False;reader.close()
        QDialog.done(d, QDialog.Rejected)


@pytest.mark.parametrize("route", ["open", "clear", "close"])
@pytest.mark.parametrize("marker", ["collectigenLearningLibraryOwner", "collectigenLearningSearchOwner"])
def test_actual_child_refusal_retains_source_references_timer_and_retirement(owner, route, marker):
    o = owner;h = o.host
    reader = Reading(o.d, marker)
    source, controller, adapter = h.accepted_source, h.controller, h._accepted_native_adapter
    if route == "open":assert not h.open_database(Path("synthetic-new-catalog"))
    elif route == "clear":assert not h._clear_read_only_authorities()
    else:
        h._closing = True  # An earlier busy Close must not replay after reading is saved.
        assert not h.close_ready()
        assert not h._closing
    assert h.restore_dialog is o.d and h.accepted_source is source and h.controller is controller
    assert h._accepted_native_adapter is adapter and not controller.closed and not h.executor.closed
    assert not o.calls and o.d.isVisible()
    reader.refuse = False;reader.close();o.scope.settle(2)
    assert not o.calls and h.restore_dialog is o.d


@pytest.mark.parametrize("change", ["source", "controller", "preview", "view", "reentry"])
def test_nested_settlement_change_requires_fresh_host_action(owner, change):
    o = owner;h = o.host
    def changed():
        if change == "source":h.accepted_source = NS(kind="export", path=Path("synthetic-replacement"))
        elif change == "controller":h.controller = NS(choice=None)
        elif change == "preview":h.restore_dialog = NS(controller=h.controller)
        elif change == "view":h.service.view = object()
        else:assert not h.open_database(Path("synthetic-reentrant-target"))
    reader = Reading(o.d, callback=changed);reader.refuse = False
    original_controller = h.controller
    assert not h.open_database(Path("synthetic-new-catalog"))
    assert not any(isinstance(call, tuple) and call[0] == "submit" for call in o.calls)
    assert "baseline.invalidate" not in o.calls
    # Restore only fake test ownership for cleanup; no production authority is restored.
    h.controller = original_controller;h.restore_dialog = o.d


def test_accept_delivery_propagates_refusal_without_false_publication(owner):
    h = owner.host
    view = NS(read_binding=object(), publication=object())
    h._pending_read_view = view
    descriptor = SyntheticAcceptedSource("native", Path("synthetic-read-only-target"),
        read_binding=view.read_binding, publication=view.publication)
    source = h.accepted_source
    reader = Reading(owner.d)
    with pytest.raises(ValueError, match="refused retirement"):
        h.accept_delivery(descriptor)
    assert h.accepted_source is source and h.restore_dialog is owner.d
    assert not h.controller.closed and not owner.calls
    reader.refuse = False;reader.close()
    assert h.accepted_source is source and not owner.calls


def test_cached_dialog_can_close_and_reopen_without_one_shot_latch(owner):
    h, d = owner.host, owner.d
    assert h._settle_restore_preview() and not d.isVisible()
    assert h.restore_dialog is d and not h.controller.closed
    d.show();reader = Reading(d)
    assert not h._settle_restore_preview() and d.isVisible()
    reader.refuse = False;reader.close()
    assert h._settle_restore_preview() and not d.isVisible()
    assert h.restore_dialog is d


@pytest.mark.parametrize("method", ["reject", "accept", "done", "close"])
def test_dialog_completion_reading_precedes_idle_controller_cancellation(owner, method):
    reader = Reading(owner.d)
    if method == "done":owner.d.done(77)
    else:getattr(owner.d, method)()
    assert owner.d.isVisible() and not owner.calls
    reader.refuse = False;reader.close()
    assert not owner.calls


def test_active_controller_cancellation_remains_available_before_reading(owner):
    d, h = owner.d, owner.host
    reader = Reading(d)
    h.controller.close_held = h.controller.pending = True
    d.reject()
    assert owner.calls == ["controller.cancel"] and d.isVisible() and reader.attempts == 0
    QTest.mouseClick(d.cancel, Qt.LeftButton)
    assert owner.calls == ["controller.cancel", "controller.cancel"] and reader.attempts == 0
    owner.calls.clear();h.busy = True
    assert not h.close_ready()
    assert owner.calls == ["host.cancel"] and not h.executor.closed
    assert "timer.stop" not in owner.calls and reader.attempts == 0
    h.controller.pending = h.controller.close_held = h.busy = False


@pytest.mark.parametrize("method", ["open_connection", "load_imports", "compare_selected", "restore_selected",
    "recover_selected", "request_ordinary"])
def test_fresh_operator_cannot_bypass_owned_reading(owner, method):
    reader = Reading(owner.d)
    if method == "request_ordinary":owner.d.request_ordinary("reload")
    else:getattr(owner.d, method)()
    assert not owner.calls
    reader.refuse = False;reader.close()
    assert not owner.calls


def test_selection_confirmation_and_original_restore_call_remain_explicit(owner):
    d, c = owner.d, owner.host.controller
    binding = "synthetic-session-binding"
    c.choice = NS(transactions=NS(session=NS(binding=binding)),
        native_adapter=NS(root=Path("synthetic-catalog"), identity_binding=("synthetic",)),
        completed_inverse_receipts=(), observation_status="ready")
    row = NS(areas=("Tags",), receipt_relative="synthetic-operation/recovery.json")
    c.completed_listing = NS(session_binding=binding, rows=(row,))
    d.render();owner.calls.clear()
    reader = Reading(d)
    d.imports.setCurrentIndex(1)
    assert d.imports.currentIndex() == 0 and not owner.calls
    reader.refuse = False;reader.close()
    assert d.imports.currentIndex() == 0
    d.imports.setCurrentIndex(1)
    assert d.imports.currentData() == row.receipt_relative
    part = NS(relative="tags.json", consequence="Synthetic complete restoration", summary="Synthetic values",
        current='{"synthetic":"current"}', proposed='{"synthetic":"before"}')
    review = NS(comparison=(part,), native_review=NS(catalog_root="synthetic-catalog",
        receipt_relative=row.receipt_relative, receipt_sha256="a" * 64))
    c.completed_review = review
    d.render();owner.calls.clear()
    reader = Reading(d)
    d.confirm.setChecked(True)
    assert not d.confirm.isChecked() and not owner.calls
    reader.refuse = False;reader.close()
    assert not d.confirm.isChecked()
    d.confirm.setChecked(True)
    assert d.confirm.isChecked()
    reader = Reading(d)
    QTest.mouseClick(d.restore, Qt.LeftButton)
    assert not owner.calls and c.completed_review is review
    reader.refuse = False;reader.close()
    assert not owner.calls
    QTest.mouseClick(d.restore, Qt.LeftButton)
    assert owner.calls == [("completed", ("undo",), {"review":review, "confirmed":True})]
    assert c.completed_review is review
    # The original operation is only recorded by an inert seam, never executed.


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_visible_exact_help_f1_and_deliberate_source_only_return(owner, library, guided_source_font, theme):
    from qt_app.theme import apply_theme
    d = owner.d
    apply_theme(owner.scope.app, theme)
    capture(d, theme + "-completed-pack-reading", "01_original_restore_owner")
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button, Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None)
    guide = d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton)
        if b.accessibleName() == "Open offline Learning Library"), Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    lib = library[1][-1]
    assert lib._context == "completed-pack-restore"
    reader=lib._reader
    group=theme+"-completed-pack-reading"
    bar=reader.guide.verticalScrollBar();bar.setValue(bar.minimum())
    index=0
    while True:
        capture(reader,group,"02_exact_guide_"+str(index));index+=1
        if bar.value()==bar.maximum():break
        bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)))
        owner.scope.settle(2)
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier)
    QTest.keyClicks(reader.find_text,"Restore Reviewed Import")
    QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert reader.guide.textCursor().hasSelection()
    capture(reader,group,"03_article_find_match")
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if "Return" in b.text()),Qt.LeftButton)
    lib.close();guide.close();owner.scope.settle(2)
    assert not owner.calls and d.isVisible()
    capture(d,group,"04_return_preserves_original_review")
    d.open_connection()
    assert owner.calls == [("connect", ("connection_open",), {})]
    # This invokes only an inert connection seam, never a catalog/Reader operation.
