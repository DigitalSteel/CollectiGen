"""G47A source reading only; temporary reading state, no images or native trials."""
import json
from pathlib import Path
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox
from core.learning_library import LearningLibrary,bundled_cohort
from qt_app.learning_library_dialog import LearningLibraryDialog
from test_learning_library_dialog_ui import wait_for,capture_optional,apply_test_theme


def test_bundled_related_targets_all_resolve():
    cohort=bundled_cohort();ids={a.topic.topic_id for a in cohort.articles}
    assert all(link in ids for a in cohort.articles for link in a.links)
    for article in cohort.articles:
        if article.topic.topic_id in ['learning:training-txt-profile','learning:projection-batch']:
            assert 'learning:image-data-editor' in article.links
            assert 'learning:image-knowledge' not in article.links



@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('identity',['learning:training-txt-profile','learning:projection-batch'])
def test_repaired_related_route_preserves_note_and_close_guard(qt_test_scope,tmp_path,monkeypatch,theme,identity):
    apply_test_theme(qt_test_scope.app,theme)
    library=LearningLibrary(tmp_path/'reading-only',bundled_cohort())
    dialog=qt_test_scope.show(LearningLibraryDialog(library=library,topic_id=identity),size=(960,680))
    wait_for(lambda:dialog._task is None and dialog._reader is not None)
    assert dialog._current.topic.topic_id==identity
    group=theme+'-'+identity.split(':')[1]
    reader=dialog._reader
    reader.related.setFocus();index=reader.related.findData('learning:image-data-editor');assert index>=0
    QTest.keyClick(reader.related,Qt.Key_Home)
    for _ in range(index):QTest.keyClick(reader.related,Qt.Key_Down)
    assert reader.related.currentData()=='learning:image-data-editor'
    assert 'not installed' not in reader.related.currentText()
    capture_optional(reader,group,'01_source_related_choice')
    QTest.mouseClick(reader.follow,Qt.LeftButton)
    wait_for(lambda:dialog._task is None and dialog._current.topic.topic_id=='learning:image-data-editor')
    assert 'Choose the right field' in dialog._reader.guide.toPlainText()
    assert any(x[0]=='learning:image-data-editor' for x in library.history(20))
    capture_optional(dialog._reader,group,'02_resolved_fact_review')
    # Library notes have independent save authority. A failed save must keep the draft.
    QTest.mouseClick(dialog.notes_button,Qt.LeftButton)
    dialog.note.setFocus();QTest.keyClicks(dialog.note,'Synthetic G47A reading note')
    original=library.save_note
    def fail(*args,**kwargs):raise OSError('Synthetic note write unavailable')
    monkeypatch.setattr(library,'save_note',fail)
    QTest.mouseClick(dialog.save_note_button,Qt.LeftButton)
    wait_for(lambda:dialog._task is None)
    assert dialog.note.toPlainText()=='Synthetic G47A reading note'
    assert library.note('learning:image-data-editor')==''
    # Explicitly cancel the close warning; no discard or successful completion is injected.
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    assert not dialog.close() and dialog.isVisible()
    capture_optional(dialog,group,'03_failed_note_close_refused')
    monkeypatch.setattr(library,'save_note',original)
    QTest.mouseClick(dialog.save_note_button,Qt.LeftButton)
    wait_for(lambda:dialog._task is None and not dialog._note_dirty())
    assert library.note('learning:image-data-editor')=='Synthetic G47A reading note'
    assert dialog.isVisible() # Successful note save does not replay Close.
    QTest.mouseClick(dialog.back_button,Qt.LeftButton)
    wait_for(lambda:dialog._task is None and dialog._current.topic.topic_id==identity)
    assert dialog._reader.related.findData('learning:image-data-editor')>=0
    capture_optional(dialog._reader,group,'04_return_to_source')
    assert dialog.close()
