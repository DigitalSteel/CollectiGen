"""Exact persistent Tag methods with fabricated stores and real Qt signals.

No full KnowledgePage constructor, whole panel, native service or user data.
"""
import ast
from pathlib import Path
from types import MethodType,SimpleNamespace as NS
import weakref
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget,QVBoxLayout,QFormLayout,QLineEdit,QLabel,QDialog,QPushButton,QMessageBox,QApplication
from shiboken6 import isValid,delete
from test_learning_tag_details_factory_ui import source_types,Reading
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def panel(qt_test_scope):
    namespace=source_types();cls=namespace['KnowledgePage'];p=cls()
    tree=ast.parse((Path(__file__).resolve().parents[1]/'qt_app/knowledge_page.py').read_bytes())
    original=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    for name in ['_flush_tag_save','_autosave_tag','_queue_tag_save','_queue_tag_name_save','_queue_tag_notes_save','_save_tag_control_change']:
        method=next(n for n in original.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[method],type_ignores=[]),'exact-persistent-method','exec'),namespace)
        setattr(cls,name,namespace[name])
    root=QWidget();layout=QVBoxLayout(root);layout.addWidget(QLabel('Synthetic field signals and stores; full original Tag panel/native saves are not exercised.'))
    p.setParent(root);layout.addWidget(p);form=QFormLayout(p)
    p.tag_editor_panel=p;p.tag_name=QLineEdit('Synthetic reusable Tag',p);form.addRow('Tag name',p.tag_name)
    p.tag_content_flags=QLineEdit('Synthetic pending field',p);form.addRow('Content flags',p.tag_content_flags)
    p.status=QLabel('Unsaved field');p.status.setWordWrap(True);form.addRow(p.status)
    retry=QPushButton('Finish Field Edit',p);retry.setToolTip('Synthetic control for the original field-finished flush.');form.addRow(retry)
    p.tags=NS(tags={'tag':NS(id='tag',display='Synthetic reusable Tag')});p.categories=NS();p.characters=NS()
    p.category_workspace=NS(session=NS());p.current_tag_id='tag';p._tag_save_pending=False
    p._loading_tag_editor=False;p._active_tag_editor_dialog=None;p._tag_dialog_batch_edit=False
    p._category_staging_active=lambda:False;p._set_tag_save_status=lambda text,**kw:p.status.setText(text)
    for name in namespace['_TagDetailsDialog']._TASK_MARKERS:setattr(p,name,None)
    p._tag_save_timer=QTimer(p);p._tag_save_timer.setSingleShot(True);p._tag_save_timer.setInterval(30)
    p._tag_save_timer.timeout.connect(p._flush_tag_save)
    p.tag_name.textEdited.connect(p._queue_tag_name_save);p.tag_name.editingFinished.connect(p._flush_tag_save)
    p.tag_content_flags.textEdited.connect(p._queue_tag_save);p.tag_content_flags.editingFinished.connect(p._flush_tag_save)
    retry.clicked.connect(p._flush_tag_save)
    calls=[]
    def admitted(*,auto,on_saved=None):
        calls.append((p.current_tag_id,p.tag_name.text(),p.tag_content_flags.text()));p._tag_save_task=object();return True
    p._save_tag=admitted
    qt_test_scope.show(root,size=(1000,420))
    yield NS(p=p,root=root,calls=calls,retry=retry,scope=qt_test_scope,markers=namespace['_TagDetailsDialog']._TASK_MARKERS)
    if isValid(root):
        for reader in root.findChildren(Reading):reader.refuse=False;reader.close()
        delete(root)


def edit(o,value='Retained persistent field'):
    o.p.tag_content_flags.setText(value);o.p.tag_content_flags.textEdited.emit(value)
    assert o.p._tag_save_pending


def test_persistent_refusal_retains_field_stops_timer_and_requires_fresh_flush(panel):
    o=panel;r=Reading(o.root);edit(o);assert o.p._tag_save_timer.isActive()
    o.p._flush_tag_save()
    assert o.p._tag_save_pending and not o.p._tag_save_timer.isActive() and not o.calls
    assert o.p.tag_content_flags.text()=='Retained persistent field'
    assert o.p.status.text().startswith('Edit retained.') and 'Saving changes' not in o.p.status.text()
    r.refuse=False;r.close();QTest.qWait(60);assert not o.calls
    o.p._flush_tag_save();assert len(o.calls)==1 and o.p._tag_save_task is not None


@pytest.mark.parametrize('change',['store','record','field','parent','dialog','task'])
def test_persistent_settlement_drift_refuses_before_submission(panel,change):
    o=panel;edit(o)
    class Drift(QDialog):
        def closeEvent(self,event):
            if change=='store':o.p.tags=NS(tags={})
            elif change=='record':o.p.tags.tags['tag'].display='Changed record'
            elif change=='field':o.p.tag_name.setText('Changed during settlement')
            elif change=='parent':o.p.setParent(None)
            elif change=='dialog':o.p._active_tag_editor_dialog=QDialog(o.root)
            else:o.p._tag_save_task=object()
            event.accept()
    r=Drift(o.root);r.setProperty('collectigenLearningLibraryOwner',True);r.show()
    o.p._flush_tag_save()
    assert not o.calls and o.p._tag_save_pending and not o.p._tag_save_timer.isActive()
    if change=='parent':o.p.setParent(o.root)


@pytest.mark.parametrize('marker',['_tag_save_task','_modifier_policy_save_task','_tag_identity_setup_task'])
def test_original_active_marker_refuses_persistent_fresh_intent(panel,marker):
    o=panel;edit(o);setattr(o.p,marker,object());o.p._flush_tag_save()
    assert not o.calls and o.p._tag_save_pending


def test_reentry_and_deleted_panel_do_not_admit(panel):
    o=panel;edit(o)
    class Reenter(QDialog):
        def closeEvent(self,event):o.p._flush_tag_save();event.accept()
    r=Reenter(o.root);r.setProperty('collectigenLearningLibraryOwner',True);r.show()
    # Shared preflight busy rejects nested attempts; outer clean settlement can
    # complete once. No source writes are performed by the fake admission sink.
    o.p._flush_tag_save();assert len(o.calls)==1
    o.p._tag_save_task=None;o.p.tag_editor_panel=QWidget(o.root);delete(o.p.tag_editor_panel)
    assert not o.p._settle_tag_editor_action()


def test_persistent_batch_mode_does_not_create_new_autosave(panel):
    o=panel;o.p._tag_dialog_batch_edit=True;edit(o)
    o.p._flush_tag_save();assert not o.calls and o.p._tag_save_pending
    o.p._flush_tag_save(force=True);assert len(o.calls)==1


def test_previous_snapshot_refuses_changed_choice(panel):
    o=panel;context=o.p._tag_learning_context();o.p.tag_name.setText('Changed after confirmation')
    assert not o.p._settle_tag_editor_action(expected_context=context)
    assert not o.calls


@pytest.mark.parametrize('theme',['light','dark'])
def test_persistent_note_failure_saved_note_and_deliberate_flush(panel,library,guided_source_font,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from qt_app.components import ContextHelpButton
    from qt_app.help_content import section_help
    o=panel;apply_theme(o.scope.app,theme)
    help=ContextHelpButton('Tag Details',section_help('tag-details'),o.p,learning_context='tag-details',focus_scope=o.p)
    help.show_help();guide=help._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    lib=library[1][-1];lib._reader.close();lib.notes_button.click();lib.note.setPlainText('Synthetic persistent-panel note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    edit(o);o.p._flush_tag_save();assert not o.calls
    lib.hide();guide.hide();capture(o.root,theme+'-persistent-tag-admission','01_refused_field');guide.show();lib.show()
    save=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic note save unavailable')
    monkeypatch.setattr(library[0],'save_note',fail);lib.save_note_button.click();wait_for(lambda:lib._task is None)
    o.p._flush_tag_save();assert not o.calls and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',save);lib.save_note_button.click();wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note(lib._current.topic.topic_id)=='Synthetic persistent-panel note'
    lib.close();guide.close();QTest.qWait(60);assert not o.calls
    QTest.mouseClick(o.retry,Qt.LeftButton);assert len(o.calls)==1
    # A pending fake task is not a completed save or physical retirement.
    o.p.status.setText('Synthetic admission accepted; actual saved/readback remains unqualified.')
    capture(o.root,theme+'-persistent-tag-admission','02_explicit_flush_admitted')


def test_panel_deleted_during_reading_refuses_without_touching_dead_status(panel):
    o=panel;edit(o)
    class Remove(QDialog):
        def closeEvent(self,event):delete(o.p);event.accept()
    r=Remove(o.root);r.setProperty('collectigenLearningLibraryOwner',True);r.show()
    o.p._flush_tag_save()
    assert not o.calls and not isValid(o.p)
