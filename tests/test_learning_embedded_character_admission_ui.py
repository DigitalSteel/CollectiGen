"""G86C real Character editor over fabricated stores; no native/default/profile IO."""
import ast
from copy import deepcopy
import gc
from pathlib import Path
from types import MethodType, SimpleNamespace as NS
import weakref

import pytest
from PySide6.QtCore import QObject, Signal, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QLabel, QScrollArea, QVBoxLayout, QWidget, QPushButton, QMessageBox
from shiboken6 import isValid, delete

from qt_app.dialog_lifetime import settle_learning_action
from test_learning_focused_help_ui import library, capture, wait_for
from test_learning_guided_review_completion_ui import guided_source_font

ROOT = Path(__file__).resolve().parents[1]


class Signals(QObject):
    complete = Signal(object)
    failed = Signal(str)


class ControlledTask:
    def __init__(self, operation):
        self.operation = operation
        self.signals = Signals()

    def deliver(self):
        value = self.operation()  # Only the fabricated in-memory service below.
        self.signals.complete.emit(value)
        return value


class Guard:
    def __init__(self, root):
        self.root, self.allowed, self.callback, self.calls = root, True, None, 0
        self.source_epoch = 0

    def admit(self):
        self.calls += 1
        callback, self.callback = self.callback, None
        if callback is not None:callback()
        if not self.allowed:return False
        return settle_learning_action(self.root, lambda:(id(self.root), self.source_epoch))


class Reading(QDialog):
    def __init__(self, parent):
        super().__init__(parent);self.setProperty("collectigenLearningLibraryOwner", True)
        self.refuse = True;self.show()
    def closeEvent(self, event):
        if self.refuse:event.ignore()
        else:super().closeEvent(event)


@pytest.fixture
def editor_factory(qt_test_scope, monkeypatch):
    # Intercepts are installed before any original editor is instantiated.
    from core import CharacterDatabase, TagDatabase, CategoryRegistry, CharacterRecordEditService
    from qt_app import character_record_editor as module
    def forbidden(*args, **kwargs):pytest.fail("Unexpected real store/service construction")
    for cls in (CharacterDatabase, TagDatabase, CategoryRegistry, CharacterRecordEditService):
        monkeypatch.setattr(cls, "__init__", forbidden)
    tasks = []
    monkeypatch.setattr(module, "AsyncCallTask", ControlledTask)
    monkeypatch.setattr(module, "start_qt_delivery_task", lambda pool, task, *a, **k:tasks.append(task))
    owners = []

    def make(*, embedded=True, guard_mode="bound"):
        root = QDialog();layout = QVBoxLayout(root)
        layout.addWidget(QLabel("Synthetic stores; original Character editor fields. Full Tag panel/native saves are not exercised."))
        scroll = QScrollArea();scroll.setWidgetResizable(True);layout.addWidget(scroll)
        record = NS(id="synthetic-character", name="Synthetic Character", aliases=["Synthetic alias"],
            sdxl_tags=[], plain_language=["Synthetic reusable description"], identity_type="canonical",
            original_style_tags=[], origin_label="Synthetic original origin", creator="Synthetic original creator",
            tag_associations=[], series_id="", base_character_id="", variant_type="",
            knowledge_tag={"tag_id":"synthetic-character-tag", "status":"reviewed"})
        database = NS(characters={record.id:record}, series={}, outfits={})
        database.entity_tag_id = lambda kind, record_id:"synthetic-character-tag"
        database.character_relationship = lambda *a, **k:NS(represented=False, target_id="", target_ids=())
        database.version_of = lambda *a:("", "")
        database.effective_knowledge_tag = lambda *a:{"tag_id":"", "status":"unreviewed"}
        database.associated_character_ids = lambda *a:()
        database.load = forbidden
        tag = NS(id="synthetic-character-tag", display="Synthetic Character", category="character_identity", aliases=[])
        tags = NS(tags={tag.id:tag})
        categories = NS(category_ids_for_role=lambda role:(role,), effective_semantic_role=lambda category:category)
        writes = []
        def update(record_id, **request):
            assert record_id == record.id
            writes.append(deepcopy(request))
            for name in ("name", "aliases", "sdxl_tags", "plain_language", "identity_type",
                    "original_style_tags", "origin_label", "creator"):
                if name in request:setattr(record, name, deepcopy(request[name]))
            return NS(record=record, synthetic=True)
        service = NS(database=database, source_tag_error=lambda *a, **k:"", outfit_tag_error=lambda *a, **k:"",
            character_id_for_tag=lambda *a:"", update_character=update,
            relationship_suggestions=lambda *a, **k:NS(source_tag_id="", outfit_tag_ids=(), review_notes=()))
        guard = Guard(root)
        kwargs = dict(kind="character", record_id=record.id, embedded=embedded, parent=root)
        if guard_mode == "bound":kwargs["instruction_guard"] = guard.admit
        elif guard_mode == "plain":kwargs["instruction_guard"] = lambda:True
        # guard_mode=absent deliberately leaves the new optional API unspecified.
        d = module.CharacterRecordEditorDialog(service, tags, categories, **kwargs)
        if embedded:scroll.setWidget(d)
        else:scroll.hide()
        saved = [];d.record_saved.connect(lambda *args:saved.append(args))
        qt_test_scope.show(root, size=(1000, 900))
        if not embedded:qt_test_scope.show(d, size=(900, 680))
        o = NS(root=root, scroll=scroll, d=d, module=module, guard=guard, database=database,
            tags=tags, categories=categories, service=service, record=record, writes=writes,
            tasks=tasks, saved=saved, scope=qt_test_scope)
        owners.append(o)
        return o

    yield make
    for o in owners:
        if not isValid(o.d):
            QDialog.done(o.root,QDialog.Rejected)
            continue
        o.d.timer.stop()
        o.d._dirty = False
        o.d._save_task = None
        for reader in o.root.findChildren(Reading):reader.refuse = False;reader.close()
        o.d.dispose()
        # Cleanup is not evidence of production Close or worker retirement.
        QDialog.done(o.d, QDialog.Rejected);QDialog.done(o.root, QDialog.Rejected)


def edit(o, value):
    o.d.origin_label.setText(value)
    o.d.origin_label.textEdited.emit(value)  # Original field signal/queue-save connection.
    assert o.d._dirty


def test_parent_guard_deletion_does_not_touch_deleted_qt_widgets_or_submit(editor_factory):
    o=editor_factory();edit(o,'Pending when synthetic parent removes editor')
    o.guard.callback=lambda:delete(o.d)
    o.d._autosave()
    assert not isValid(o.d) and not o.tasks and not o.writes and o.d._dirty


def test_parent_guard_error_preserves_original_validation_and_fails_closed(editor_factory):
    o=editor_factory();edit(o,'Pending parent exception')
    o.d._last_error='Original independent validation detail'
    def fail():raise RuntimeError('Synthetic parent reading error')
    o.guard.callback=fail
    o.d._autosave()
    assert not o.tasks and not o.writes and o.d._dirty and not o.d.timer.isActive()
    assert o.d._last_error=='Original independent validation detail'
    assert o.d._instruction_parent_error=='Synthetic parent reading error'


@pytest.mark.parametrize('newer_notice',[False,True])
def test_known_save_clears_only_resolved_parent_reading_notice(editor_factory,newer_notice):
    o=editor_factory();reader=Reading(o.root);edit(o,'Kept while parent reading refuses')
    o.d._autosave();footer=o.root._window_status_footer
    assert 'Finish or save independent reading' in footer.details.toPlainText()
    if newer_notice:footer.show_message('Unrelated original operation needs recovery')
    reader.refuse=False;reader.close()
    o.d.flush_pending();o.tasks[0].deliver()
    assert footer.details.toPlainText()==('Unrelated original operation needs recovery' if newer_notice else '')


def test_parent_refusal_retains_real_field_dirty_error_and_requires_explicit_retry(editor_factory):
    o = editor_factory();o.guard.allowed = False
    edit(o, "Retained refused origin")
    o.d._last_error = "Retained original validation detail"
    o.d._autosave()
    assert o.d._dirty and not o.d.timer.isActive() and o.d._save_task is None
    assert o.d.origin_label.text() == "Retained refused origin" and not o.tasks and not o.writes
    assert o.d._last_error == "Retained original validation detail"
    o.guard.allowed = True
    QTest.qWait(o.d.timer.interval() + 30)
    assert not o.tasks and not o.writes
    assert not o.d.flush_pending()
    assert len(o.tasks) == 1 and o.d._save_task is o.tasks[0]
    o.tasks[0].deliver()
    assert o.record.origin_label == "Retained refused origin" and o.d.saved and len(o.saved) == 1


@pytest.mark.parametrize("change", ["source", "field", "reentry"])
def test_parent_settlement_source_field_drift_or_reentry_refuses_before_writer(editor_factory, change):
    o = editor_factory()
    edit(o, "Original pending origin")
    original_tags = o.d.tags
    def changed():
        if change == "source":o.d.tags = NS(tags={})
        elif change == "field":o.d.origin_label.setText("Changed during parent settlement")
        else:o.d._autosave()
    o.guard.callback = changed
    o.d._autosave()
    assert not o.tasks and not o.writes and o.d._dirty and not o.d.timer.isActive()
    assert o.d._save_task is None
    if change == "field":assert o.d.origin_label.text() == "Changed during parent settlement"
    if change == "reentry":assert o.guard.calls == 1
    o.d.tags = original_tags


def test_dead_weak_bound_parent_never_becomes_standalone_default(editor_factory):
    o = editor_factory()
    reference = weakref.ref(o.guard)
    o.guard = None
    gc.collect()
    assert reference() is None
    edit(o, "Pending after weak parent loss")
    o.d._autosave()
    assert not o.tasks and not o.writes and o.d._dirty and not o.d.timer.isActive()


@pytest.mark.parametrize("guard_mode", ["absent", "plain"])
def test_standalone_default_and_plain_callable_keep_original_save_semantics(editor_factory, guard_mode):
    o = editor_factory(embedded=False, guard_mode=guard_mode)
    edit(o, "Standalone explicit origin")
    assert not o.d.flush_pending() and len(o.tasks) == 1
    o.tasks[0].deliver()
    assert o.record.origin_label == "Standalone explicit origin" and not o.d._dirty
    assert o.d.saved and o.d._save_task is None and len(o.saved) == 1


def test_admitted_result_survives_parent_refusal_and_dirty_follow_on_needs_new_admission(editor_factory):
    o = editor_factory()
    edit(o, "Admitted original origin");o.d._flush()
    first = o.tasks[0]
    edit(o, "Later dirty origin")
    o.guard.allowed = False
    first.deliver()
    assert o.record.origin_label == "Admitted original origin" and len(o.saved) == 1
    assert o.d.saved and o.d.origin_label.text() == "Later dirty origin" and o.d._dirty
    assert o.d._save_task is None and not o.d.timer.isActive() and len(o.tasks) == 1
    first.signals.complete.emit(NS(duplicate=True))
    assert len(o.saved) == 1
    o.guard.allowed = True
    QTest.qWait(o.d.timer.interval() + 30)
    assert len(o.tasks) == 1
    o.d.flush_pending();assert len(o.tasks) == 2
    o.tasks[1].deliver()
    assert o.record.origin_label == "Later dirty origin" and len(o.saved) == 2


def test_active_original_task_and_failed_acknowledgement_never_timer_retry(editor_factory):
    o = editor_factory()
    edit(o, "Admitted origin with unconfirmed acknowledgement");o.d._flush()
    task = o.tasks[0]
    edit(o, "Retained later dirty text")
    o.guard.allowed = False
    o.d._autosave()
    assert o.d._save_task is task and len(o.tasks) == 1
    # No original callable is run: a failure signal cannot establish saved/not-saved facts.
    task.signals.failed.emit("Synthetic writer acknowledgement unavailable")
    assert o.d._dirty and o.d._last_error == "Synthetic writer acknowledgement unavailable"
    o.d._autosave()
    assert not o.d.timer.isActive() and len(o.tasks) == 1
    o.guard.allowed = True
    QTest.qWait(o.d.timer.interval() + 30)
    assert len(o.tasks) == 1 and o.tasks[0] is task and not o.saved


def original_method(classname, name, namespace):
    source = ROOT / "qt_app/knowledge_page.py"
    cls = next(n for n in ast.parse(source.read_bytes()).body if isinstance(n, ast.ClassDef) and n.name == classname)
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == name)
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(source) + ":exact-method", "exec"), namespace)
    return namespace[name], cls


def test_actual_inline_factory_passes_parent_guard_and_preserves_original_saved_callback(editor_factory):
    o = editor_factory()
    class Page:
        def _settle_tag_editor_action(self):return o.guard.admit()
        def _inline_character_record_saved(self, kind, record_id):self.saved.append((kind, record_id))
    page = Page();page.saved = []
    page.characters, page.tags, page.categories = o.database, o.tags, o.categories
    page.tag_identity_inline_editor = None;page._tag_identity_inline_key = None
    page.tag_identity_inline_host = QWidget(o.root)
    page.tag_identity_inline_layout = QVBoxLayout(page.tag_identity_inline_host)
    page.tag_identity_status = QLabel(o.root)
    created = [];constructor_calls = []
    def service(*args):constructor_calls.append(args);return o.service
    def factory(*args, **kwargs):
        created.append(kwargs)
        return o.module.CharacterRecordEditorDialog(*args, **kwargs)
    page._character_editor_factory = factory
    method, _ = original_method("KnowledgePage", "_set_tag_identity_inline_editor", {
        "CharacterRecordEditService":service,"CharacterRecordEditorDialog":factory})
    assert MethodType(method, page)(("character", o.record.id))
    assert constructor_calls == [(o.database, o.tags, o.categories)]
    assert created[0]["embedded"] is True
    assert created[0]["instruction_guard"].__self__ is page
    d = page.tag_identity_inline_editor
    d.origin_label.setText("Factory-owned pending origin");d.origin_label.textEdited.emit(d.origin_label.text())
    o.guard.allowed = False;d._autosave();assert not o.tasks and d._dirty
    o.guard.allowed = True;d.flush_pending();assert len(o.tasks) == 1
    o.tasks[0].deliver()
    assert page.saved == [("character", o.record.id)] and d.saved
    d.timer.stop();d.dispose();QDialog.done(d, QDialog.Rejected)


def test_original_tag_details_context_includes_actual_embedded_logical_save_marker(editor_factory):
    o = editor_factory()
    class Page:pass
    page = Page();dialog = QDialog(o.root)
    page._active_tag_editor_dialog = dialog
    page.tag_identity_inline_editor = o.d
    namespace = {"weakref":weakref}
    method, cls = original_method("_TagDetailsDialog", "_tag_context", namespace)
    markers = next(n.value for n in cls.body if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "_TASK_MARKERS" for t in n.targets))
    dialog._TASK_MARKERS = ast.literal_eval(markers)
    dialog._knowledge_page = weakref.ref(page);dialog._tag_owner_reference = dialog._knowledge_page
    edit(o, "Logical marker pending origin");o.d._flush()
    task = o.d._save_task
    context = MethodType(method, dialog)()
    assert context is not None and any(value is task for value in context["tasks"])
    assert context["refs"][0] is dialog._knowledge_page
    o.tasks[0].deliver()
    assert o.d._save_task is None
    after = MethodType(method, dialog)()
    assert not any(value is task for value in after["tasks"])
    # Logical result delivery is explicitly not physical/native retirement proof.
    QDialog.done(dialog, QDialog.Rejected)


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_real_embedded_fields_parent_notes_refusal_save_and_explicit_retry(editor_factory, library,
        guided_source_font, monkeypatch, theme):
    from qt_app.theme import apply_theme
    o = editor_factory();d = o.d
    apply_theme(o.scope.app, theme)
    group = theme + "-real-embedded-character-admission"
    QTest.mouseClick(d.help_button, Qt.LeftButton)
    guide = d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton)
        if b.accessibleName() == "Open offline Learning Library"), Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    lib = library[1][-1]
    assert lib._context == "character-record-editor"
    capture(lib._reader, group, "00_existing_guide_original_editor")
    lib._reader.close();lib.notes_button.click();lib.note.setPlainText("Synthetic embedded Character admission note")
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k:QMessageBox.Cancel)
    edit(o, "Real field retained while parent reading refuses")
    d._autosave()
    assert not o.tasks and d._dirty and not d.timer.isActive()
    o.scroll.ensureWidgetVisible(d.origin_label)
    # Parent viewport only: the separate top-level Library/guide have their own
    # captures. Hide briefly without closing, settling or changing the draft.
    lib.hide();guide.hide()
    capture(o.root, group, "01_original_fields_refused")
    guide.show();lib.show()
    save = library[0].save_note
    def fail(*args, **kwargs):raise OSError("Synthetic notes unavailable")
    monkeypatch.setattr(library[0], "save_note", fail)
    lib.save_note_button.click();wait_for(lambda:lib._task is None)
    assert lib._note_dirty()
    d._autosave();assert not o.tasks and d._dirty
    monkeypatch.setattr(library[0], "save_note", save)
    lib.save_note_button.click();wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note(lib._current.topic.topic_id) == "Synthetic embedded Character admission note"
    capture(lib, group, "02_saved_independent_note")
    lib.close();guide.close()
    QTest.qWait(d.timer.interval() + 30)
    assert not o.tasks and d._dirty
    assert not d.flush_pending() and len(o.tasks) == 1
    o.tasks[0].deliver()
    assert o.record.origin_label == "Real field retained while parent reading refuses" and len(o.saved) == 1
    capture(o.root, group, "03_explicit_retry_delivered")
