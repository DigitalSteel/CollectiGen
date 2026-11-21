"""Local selected-Tag hierarchy in the prepared synthetic Image Editor."""
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.test_relation_native_editor_ui import native_editor, capture_ui
from tests.test_editor_refinement_observation import coordinated, wait
from qt_app.tag_identity_review import RetiredImageTagDialog
from suite_core.tests.test_encyclopedia_editing_ui import modal_driver


def test_detail_primary_and_context_secondary_preserve_selection_and_escape(coordinated, qt_test_scope):
    open_editor,image,profile,jobs=coordinated
    editor=open_editor()
    before=editor.record.sidecar_path.read_bytes();pixels=image.read_bytes()
    assert not editor.refine_selected_tag_button.isEnabled()
    assert not editor.set_context_button.isEnabled()
    assert editor.refine_selected_tag_button.text()=='Review Details…'
    assert editor.refine_selected_tag_button.property('primary') is True
    for button in (editor.set_context_button,editor.remove_selected_tags_button,
                   editor.remove_ignore_selected_tags_button):
        assert not button.property('primary')
    capture_ui(editor,'no-tag-selected')
    first=next(c for c in editor.tag_chips._chips if c.value=='white footwear')
    second=next(c for c in editor.tag_chips._chips if c is not first)
    QTest.mouseClick(first,Qt.LeftButton);qt_test_scope.settle()
    assert editor.refine_selected_tag_button.isEnabled() and editor.set_context_button.isEnabled()
    capture_ui(editor,'single-tag-actions')
    QTest.mouseClick(second,Qt.LeftButton,Qt.ControlModifier);qt_test_scope.settle()
    assert len(editor.tag_chips.selected_values())==2
    assert not editor.refine_selected_tag_button.isEnabled()
    assert editor.set_context_button.isEnabled() and editor.remove_selected_tags_button.isEnabled()
    capture_ui(editor,'multiple-tag-actions')
    QTest.mouseClick(first,Qt.LeftButton);qt_test_scope.settle()
    selected=editor.tag_chips.selected_values()
    def cancel(dialog):
        capture_ui(dialog,'review-before-escape')
        QTest.keyClick(dialog,Qt.Key_Escape)
    timer,errors=modal_driver(qt_test_scope,RetiredImageTagDialog,cancel)
    try:
        QTest.mouseClick(editor.refine_selected_tag_button,Qt.LeftButton)
        wait(qt_test_scope,lambda:editor._refinement_observation is not None and not editor._refinement_observation.busy)
        assert not errors,errors
        assert editor.tag_chips.selected_values()==selected
        assert not editor._pending_scoped_tag_additions and not editor.has_unsaved_changes()
        assert editor.record.sidecar_path.read_bytes()==before and image.read_bytes()==pixels
        capture_ui(editor,'review-cancelled')
        assert editor.close()
    finally:timer.stop()
