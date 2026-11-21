"""Keyboard source component route; not original-host or packaged acceptance."""
from copy import deepcopy
import json
import os
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.test_relation_native_editor_ui import native_editor, capture_ui
from tests.test_editor_refinement_observation import coordinated, wait
from qt_app.tag_identity_review import RetiredImageTagDialog
from suite_core.tests.test_encyclopedia_editing_ui import modal_driver


def tab_to(scope,window,target):
    if scope.app.focusWidget() is None:
        print('ACTIVATION_ASSIST',type(window).__name__,scope.app.platformName(),flush=True)
        window.activateWindow();scope.settle()
    for _ in range(45):
        focus=scope.app.focusWidget()
        if focus is target or focus is not None and target.isAncestorOf(focus):return
        QTest.keyClick(focus or window,Qt.Key_Tab);scope.settle()
    print('FOCUS_NOT_REACHED',target.objectName() or type(target).__name__,
          'current=',scope.app.focusWidget(),flush=True)
    raise AssertionError(f'Keyboard focus did not reach {target.objectName() or type(target).__name__}')


def test_activation_assisted_keyboard_detail_context_undo_save_reopen(coordinated,qt_test_scope,monkeypatch,request):
    from core import ImageRecord
    open_editor,image,profile,jobs=coordinated
    editor=open_editor();sidecar=editor.record.sidecar_path.read_bytes();pixels=image.read_bytes()
    # Failure cleanup must not enter an unhandled discard-confirmation modal.
    monkeypatch.setattr(editor,'_confirm_discard',lambda:True)
    request.addfinalizer(lambda:editor.close())
    original=deepcopy(editor.record.annotation.source)
    geometry=[]
    driver=[None]
    def choose(dialog):
        driver[0].stop()  # Tab-driven event processing must not re-enter this driver.
        tab_to(qt_test_scope,dialog,dialog.occurrence)
        QTest.keyClick(dialog.occurrence,Qt.Key_End);qt_test_scope.settle()
        assert dialog.occurrence.currentData().owner_id=='b'
        tab_to(qt_test_scope,dialog,dialog.occurrence_facts_button)
        QTest.keyClick(dialog.occurrence_facts_button,Qt.Key_Space);qt_test_scope.settle()
        assert dialog.occurrence_facts.isVisible() and dialog.occurrence_facts.isReadOnly()
        tab_to(qt_test_scope,dialog,dialog.occurrence_facts)
        QTest.keyClick(dialog.occurrence_facts,Qt.Key_A,Qt.ControlModifier)
        assert dialog.occurrence_facts.textCursor().selectedText()
        tab_to(qt_test_scope,dialog,dialog.choices)
        QTest.keyClick(dialog.choices,Qt.Key_Home);QTest.keyClick(dialog.choices,Qt.Key_Space)
        assert dialog.replace_button.isEnabled()
        tab_to(qt_test_scope,dialog,dialog.replace_button)
        assert dialog.height()<=1080 and dialog.width()<=1920
        geometry.append({'width':dialog.width(),'height':dialog.height(),
                         'device_pixel_ratio':dialog.devicePixelRatioF(),
                         'scale_requested':os.environ.get('QT_SCALE_FACTOR'),
                         'platform':qt_test_scope.app.platformName()})
        capture_ui(dialog,'keyboard-context-choice')
        QTest.keyClick(dialog.replace_button,Qt.Key_Space)
    def review():
        chip=next(c for c in editor.tag_chips._chips if c.value=='white footwear')
        QTest.mouseClick(chip,Qt.LeftButton);qt_test_scope.settle()
        tab_to(qt_test_scope,editor,editor.refine_selected_tag_button)
        timer,errors=modal_driver(qt_test_scope,RetiredImageTagDialog,choose)
        driver[0]=timer
        try:
            QTest.keyClick(editor.refine_selected_tag_button,Qt.Key_Space)
            wait(qt_test_scope,lambda:editor.undo_tag_button.isEnabled() and not editor._refinement_observation.busy)
            wait(qt_test_scope,lambda:not editor._refinement_observation._preferences.busy)
            assert not errors,errors
        finally:timer.stop()
    review()
    assert editor.record.sidecar_path.read_bytes()==sidecar
    tab_to(qt_test_scope,editor,editor.undo_tag_button)
    QTest.keyClick(editor.undo_tag_button,Qt.Key_Space);qt_test_scope.settle()
    assert not editor.has_unsaved_changes()
    capture_ui(editor,'keyboard-undone')
    review()
    tab_to(qt_test_scope,editor,editor.save_button)
    QTest.keyClick(editor.save_button,Qt.Key_Space);qt_test_scope.settle()
    assert editor.persisted_changes and not editor.isVisible()
    saved=ImageRecord(image)
    assert saved.annotation.objects[0].tags==['white footwear']
    assert saved.annotation.objects[1].tags==['white footwear','white boots']
    assert saved.annotation.source==original and image.read_bytes()==pixels
    reopened=open_editor();assert not reopened.has_unsaved_changes()
    capture_ui(reopened,'keyboard-saved-reopened')
    tab_to(qt_test_scope,reopened,reopened.cancel_button)
    QTest.keyClick(reopened.cancel_button,Qt.Key_Space);qt_test_scope.settle()
    assert not reopened.isVisible()
    if os.environ.get('RELATION_NATIVE_CAPTURE_DIR'):
        root=Path(os.environ['RELATION_NATIVE_CAPTURE_DIR']).resolve()
        assert root.is_relative_to(Path(__file__).resolve().parents[1]/'.tmp')
        (root/'keyboard-geometry.json').write_text(json.dumps(geometry,indent=2)+'\n')
