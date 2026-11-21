"""Actual lightweight storage editor; no FolderLocationsWidget, native Root or cache."""
import ast
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox,QMessageBox,QPushButton,QScrollArea,QVBoxLayout
from shiboken6 import isValid

from qt_app.folder_locations import FolderLocationsDialog
from qt_app.model_storage_policy_editor import ModelStoragePolicyEditor
from qt_app.help_content import SECTION_HELP
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_dialog_owner_ui import discard_only_during_failure_cleanup

ROOT=Path(__file__).resolve().parents[1]


def host(scope):
    owner=FolderLocationsDialog();owner.setWindowTitle('Synthetic storage preferences')
    owner.editor=SimpleNamespace(confirm_leave=lambda:True)
    layout=QVBoxLayout(owner);scroll=QScrollArea();scroll.setWidgetResizable(True)
    editor=ModelStoragePolicyEditor(owner);scroll.setWidget(editor);layout.addWidget(scroll)
    buttons=QDialogButtonBox(QDialogButtonBox.Close);buttons.rejected.connect(owner.reject);layout.addWidget(buttons)
    scope.show(owner,size=(900,850));return owner,editor,scroll,buttons


def read(editor):
    guide=editor.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    return guide


def test_storage_article_is_exact_source_reviewed_guide_and_factory_parented():
    cohort=json.loads((ROOT/'resources/learning/bundled_topics.json').read_text())
    a=next(a for a in cohort['topics'] if a['topic_id']=='learning:fast-storage')
    assert int(cohort['revision'])>=5 and a['body']==SECTION_HELP['fast-storage']
    assert a['review_state']=='reviewed-source' and a['contexts']==['fast-storage']
    assert a['license']=='CC-BY-SA-4.0'
    for term in ['Cache capacity','Leave disk space free','No fixed cache cap','Keep Warm','Save Model Settings','Discard Changes','GPU-memory','native execution remain unqualified']:
        assert term in a['body']
    tree=ast.parse((ROOT/'qt_app/folder_locations.py').read_text(encoding='utf-8-sig'))
    calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='ModelStoragePolicyEditor']
    assert len(calls)==1 and ast.unparse(calls[0].args[0])=='self'


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('advanced',[False,True])
@pytest.mark.parametrize('entry',['button','f1'])
def test_storage_real_editor_help_retains_exact_settings_draft(qt_test_scope,library,theme,advanced,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    owner,editor,scroll,buttons=host(qt_test_scope)
    editor.mode.setCurrentIndex(editor.mode.findData('tiered'))
    QTest.keyClicks(editor.fast_root,'D:/synthetic-fast-only');editor.limit.setValue(42);editor.reserve.setValue(7)
    editor.default_policy.setCurrentIndex(editor.default_policy.findData('keep_fast'))
    assert not editor.advanced.isVisible()
    if advanced:
        scroll.ensureWidgetVisible(editor.advanced_button);QTest.mouseClick(editor.advanced_button,Qt.LeftButton)
        assert editor.advanced.isVisible()
        editor.no_fixed_cap.setFocus();QTest.keyClick(editor.no_fixed_cap,Qt.Key_Space)
        assert editor.no_fixed_cap.isChecked()
        assert editor.values()['cache_limit_mode']=='unlimited'
    before=editor.values();scroll.ensureWidgetVisible(editor.help_button);wait_for(editor.help_button.isVisible)
    group=theme+'-storage'
    if entry=='f1':capture(owner,group,'02_advanced_settings' if advanced else '01_default_settings')
    owner.activateWindow();editor.fast_root.setFocus();wait_for(editor.fast_root.hasFocus)
    if entry=='f1':QTest.keyClick(editor.fast_root,Qt.Key_F1)
    else:QTest.mouseClick(editor.help_button,Qt.LeftButton)
    wait_for(lambda:editor.help_button._help_dialog is not None and editor.help_button._help_dialog.isVisible())
    guide=editor.help_button._help_dialog;original=guide.guide.toPlainText()
    if entry=='f1' and not advanced:capture(guide,group,'03_storage_guide')
    read(editor)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    dialog=library[1][0];reader=dialog._reader
    assert dialog._context=='fast-storage' and dialog._current.topic.topic_id=='learning:fast-storage'
    assert dialog.results.count()==1 and dialog.context_button.isChecked()
    assert library[0].history()[0][0]=='learning:fast-storage'
    if entry=='f1' and not advanced:capture(dialog,group,'04_exact_storage_library');capture(reader,group,'05_storage_article')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'reserve')
    assert 'Match ' in reader.find_status.text()
    if entry=='f1' and not advanced:capture(reader,group,'06_find_reserve')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible())
    QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.Close),Qt.LeftButton);wait_for(lambda:not isValid(dialog) or not dialog.isVisible())
    assert guide.guide.toPlainText()==original
    guide.close();assert editor.values()==before and editor.advanced.isVisible()==advanced


@pytest.mark.parametrize('route',['reject','close','accept','done'])
def test_storage_owner_checks_notes_before_settings_confirmation(qt_test_scope,library,monkeypatch,route):
    owner,editor,scroll,buttons=host(qt_test_scope);settings_checks=[]
    owner.editor=SimpleNamespace(confirm_leave=lambda:settings_checks.append('check') or True)
    QTest.mouseClick(editor.help_button,Qt.LeftButton);read(editor)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    dialog=library[1][0];dialog._reader.close()
    QTest.mouseClick(dialog.notes_button,Qt.LeftButton);QTest.keyClicks(dialog.note,'Synthetic storage reading note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    invoke=lambda:getattr(owner,route)(1) if route=='done' else getattr(owner,route)()
    invoke();assert owner.isVisible() and dialog.note.toPlainText()=='Synthetic storage reading note' and not settings_checks
    QTest.mouseClick(dialog.save_note_button,Qt.LeftButton);wait_for(lambda:dialog._task is None)
    assert library[0].note('learning:fast-storage')=='Synthetic storage reading note'
    invoke();assert not owner.isVisible()
    assert settings_checks==(['check'] if route in {'reject','close'} else [])


@pytest.mark.parametrize('route',['reject','close'])
def test_storage_existing_settings_refusal_remains_without_library(qt_test_scope,route):
    owner,editor,scroll,buttons=host(qt_test_scope)
    owner.editor=SimpleNamespace(confirm_leave=lambda:False)
    getattr(owner,route)();assert owner.isVisible()
    owner.editor=SimpleNamespace(confirm_leave=lambda:True)
    getattr(owner,route)();assert not owner.isVisible()
