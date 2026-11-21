"""Exact occurrence cues and original scoped behavior in a prepared source editor."""
from copy import deepcopy

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel,QPushButton

from tests.test_relation_native_editor_ui import native_editor, capture_ui
from tests.test_editor_refinement_observation import coordinated, wait, click_review
from qt_app.tag_identity_review import RetiredImageTagDialog
from suite_core.tests.test_encyclopedia_editing_ui import modal_driver


@pytest.mark.parametrize('action',['add_second','keep','cancel'])
def test_explicit_scope_cue_keyboard_second_owner_and_no_change_routes(
        coordinated, qt_test_scope, action):
    open_editor,image,profile,jobs=coordinated;editor=open_editor()
    before=editor.record.sidecar_path.read_bytes();pixels=image.read_bytes()
    evidence=deepcopy(editor.record.annotation.source)
    def choose(dialog):
        assert dialog.occurrence.currentIndex()==-1
        assert dialog.occurrence.placeholderText()=='Choose an occurrence…'
        label=next(label for label in dialog.findChildren(QLabel) if label.buddy() is dialog.occurrence)
        assert label.text()=='Occurrence to update:'
        intro=next(label for label in dialog.findChildren(QLabel) if label.text().startswith('Keep "white footwear"'))
        assert intro.textFormat()==Qt.PlainText
        assert 'Other occurrences stay unchanged' in dialog.occurrence_scope_notice.text()
        assert 'Other occurrences stay unchanged' in dialog.occurrence.accessibleDescription()
        capture_ui(dialog,'scope-choice-required')
        item=next(dialog.choices.topLevelItem(i) for i in range(dialog.choices.topLevelItemCount())
                  if dialog.choices.topLevelItem(i).data(0,Qt.UserRole)=='boots')
        QTest.mouseClick(dialog.choices.viewport(),Qt.LeftButton,pos=dialog.choices.visualItemRect(item).center())
        QTest.keyClick(dialog.choices,Qt.Key_Space)
        assert not dialog.replace_button.isEnabled()  # A checked detail is not an occurrence decision.
        if action=='cancel':QTest.keyClick(dialog,Qt.Key_Escape);return
        if action=='keep':
            button=next(b for b in dialog.findChildren(QPushButton) if b.text()=='Keep Original')
            QTest.mouseClick(button,Qt.LeftButton);return
        QTest.mouseClick(dialog.occurrence,Qt.LeftButton)
        popup=dialog.occurrence.view();assert popup.isVisible()
        QTest.keyClick(popup,Qt.Key_End);QTest.keyClick(popup,Qt.Key_Return)
        assert dialog.occurrence.currentData().owner_id=='b' and dialog.replace_button.isEnabled()
        capture_ui(dialog,'scope-second-owner')
        QTest.mouseClick(dialog.replace_button,Qt.LeftButton)
    timer,errors=modal_driver(qt_test_scope,RetiredImageTagDialog,choose)
    try:
        click_review(editor,qt_test_scope)
        wait(qt_test_scope,lambda:editor._refinement_observation is not None and not editor._refinement_observation.busy)
        assert not errors,errors
        assert editor.record.sidecar_path.read_bytes()==before and image.read_bytes()==pixels
        if action=='add_second':
            annotation=editor._related_annotation_state()
            assert annotation.objects[0].tags==['white footwear']
            assert annotation.objects[1].tags==['white footwear','white boots']
            assert annotation.source==evidence
            capture_ui(editor,'scope-second-staged')
            QTest.mouseClick(editor.undo_tag_button,Qt.LeftButton);qt_test_scope.settle()
        assert not editor._pending_scoped_tag_additions and editor.close()
    finally:timer.stop()


def test_single_native_occurrence_keeps_original_auto_selection(native_editor,qt_test_scope):
    from core.confirmed_tag_identity import ConfirmedTagIdentityService
    from tests.test_relation_native_snapshot import capture
    open_editor,image,profile=native_editor
    knowledge,categories,semantic,policies,annotation=profile
    snapshot=capture(profile);occurrence=snapshot.occurrences[0]
    entry=ConfirmedTagIdentityService(knowledge).plan(('white footwear',),
        stored_ids=annotation.tag_identities,confirmation=False).entries[0]
    choices=snapshot.plan(occurrence).choices
    dialog=RetiredImageTagDialog(knowledge,categories,entry,refinement_choices=choices,occurrences=(occurrence,))
    qt_test_scope.show(dialog)
    assert dialog.occurrence.currentData()==occurrence and dialog.occurrence.currentIndex()==0
    assert not dialog.replace_button.isEnabled()
    QTest.keyClick(dialog,Qt.Key_Escape)
