"""G104 exact synthetic raw details and independent reading; no Swarm access."""
import json
from types import SimpleNamespace as NS
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox,QPlainTextEdit,QPushButton

from test_learning_swarm_transfer_guidance_ui import owner
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_evaluation_completion_ui import Reading
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font


def open_details(o):
    from qt_app.dialog_lifetime import LearningOwnerDialog
    evidence={'unknown_field':{'exact':[None,False,17,'Synthetic Unicode: \u96ea']},'description':'<b>Literal evidence</b> https://invalid.example/not-fetched'}
    preview=NS(proposed=evidence,action='append')
    o.d._preview=preview
    o.d._update_actions()
    o.d.raw_details.click()
    popup=next(d for d in o.d.findChildren(LearningOwnerDialog) if d.windowTitle()=='Raw Selected Swarm Metadata')
    raw=popup.findChild(QPlainTextEdit)
    assert raw.isReadOnly()
    assert raw.toPlainText()==json.dumps(evidence,ensure_ascii=False,indent=2,sort_keys=True)
    assert json.loads(raw.toPlainText())==evidence
    return popup,raw,preview


@pytest.mark.parametrize('owner',['metadata'],indirect=True)
def test_raw_detail_close_and_parent_return_wait_for_independent_reading(owner):
    o=owner;popup,raw,preview=open_details(o)
    original=raw.toPlainText()
    reader=Reading(popup,'collectigenLearningLibraryOwner')
    next(b for b in popup.findChildren(QPushButton) if b.text()=='Close').click()
    assert popup.isVisible() and not o.results
    assert not o.d.close() and not o.d._closing and popup.isVisible()
    reader.refuse=False;reader.close()
    assert popup.isVisible() and not o.results
    assert raw.toPlainText()==original and o.d._preview is preview
    next(b for b in popup.findChildren(QPushButton) if b.text()=='Close').click()
    assert not popup.isVisible() and o.d.isVisible() and not o.results
    assert o.d._preview is preview and not o.d.has_changed and not o.forbidden
    o.d.reject();assert o.results==[QDialog.Rejected]


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('owner',['metadata'],indirect=True)
def test_visible_raw_details_f1_note_failure_readback_and_original_return(owner,library,guided_source_font,monkeypatch,theme):
    from qt_app.theme import apply_theme
    o=owner;apply_theme(o.scope.app,theme)
    popup,raw,preview=open_details(o)
    group=theme+'-raw-metadata'
    capture(popup,group,'01_exact_raw_source')
    popup.activateWindow();popup.help_button.setFocus();wait_for(popup.help_button.hasFocus)
    QTest.keyClick(popup.help_button,Qt.Key_F1)
    wait_for(lambda:popup.help_button._help_dialog is not None and popup.help_button._help_dialog.isVisible())
    popup.help_button._help_dialog.close()
    guide,lib=read(popup,library)
    assert lib._context=='swarm-model-metadata'
    scroll(lib._reader.guide,lib._reader,group,'02_full_applicable_guide')
    lib._reader.close();lib.notes_button.click()
    note='Synthetic raw metadata reading note'
    lib.note.setPlainText(note)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    save=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic note store unavailable')
    monkeypatch.setattr(library[0],'save_note',fail)
    lib.save_note_button.click();wait_for(lambda:lib._task is None)
    close=next(b for b in popup.findChildren(QPushButton) if b.text()=='Close')
    close.click()
    assert popup.isVisible() and lib._note_dirty() and not o.results and o.d._preview is preview
    monkeypatch.setattr(library[0],'save_note',save)
    lib.save_note_button.click();wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note(lib._current.topic.topic_id)==note
    capture(lib,group,'03_saved_independent_note')
    lib.close();guide.close()
    assert popup.isVisible() and not o.results
    close.click()
    assert not popup.isVisible() and o.d.isVisible() and o.d._preview is preview
    assert not o.d.has_changed and not o.forbidden
    capture(o.d,group,'04_original_owner_return')
