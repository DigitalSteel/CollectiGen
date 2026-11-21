"""Read-only owner context; fixture facts are not a visual-region authority."""
from dataclasses import replace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog

from tests.test_relation_native_editor_ui import native_editor, capture_ui
from qt_app.tag_identity_review import RetiredImageTagDialog


@pytest.mark.parametrize('case',['none','identical','different','long','single'])
def test_selected_occurrence_context_is_bounded_literal_and_read_only(native_editor,qt_test_scope,case):
    from core.confirmed_tag_identity import ConfirmedTagIdentityService
    from tests.test_relation_native_snapshot import capture
    open_editor,image,profile=native_editor
    knowledge,categories,semantic,policies,annotation=profile
    snapshot=capture(profile);occurrences=snapshot.occurrences
    if case=='none':occurrences=()
    elif case=='different':
        occurrences=(occurrences[0],replace(occurrences[1],values=occurrences[1].values+('blue sock',)))
    elif case=='long':
        facts=('white footwear','<b>literal fact</b>','x'*400)+tuple(f'fixture fact {i}' for i in range(200))
        occurrences=(replace(occurrences[0],label='<b>Object 1</b>',values=facts),occurrences[1])
    elif case=='single':occurrences=(occurrences[0],)
    entry=ConfirmedTagIdentityService(knowledge).plan(('white footwear',),stored_ids=annotation.tag_identities,confirmation=False).entries[0]
    dialog=RetiredImageTagDialog(knowledge,categories,entry,
        refinement_choices=snapshot.plan(snapshot.occurrences[0]).choices,occurrences=occurrences)
    qt_test_scope.show(dialog,size=(820,700))
    assert dialog.occurrence_facts_summary.textFormat()==Qt.PlainText
    assert dialog.occurrence_owner_guidance.textFormat()==Qt.PlainText
    assert dialog.occurrence_facts.isReadOnly()
    if case!='single':
        assert dialog.occurrence.currentIndex()==-1 and not dialog.replace_button.isEnabled()
        assert 'Choose an occurrence' in dialog.occurrence_facts_summary.text()
        assert not dialog.occurrence_facts_button.isVisible()
        capture_ui(dialog,'owner-context-unselected-'+case)
        if case=='none':
            QTest.keyClick(dialog,Qt.Key_Escape)
            assert dialog.result()==QDialog.DialogCode.Rejected
            return
        QTest.mouseClick(dialog.occurrence,Qt.LeftButton)
        popup=dialog.occurrence.view();QTest.keyClick(popup,Qt.Key_Home);QTest.keyClick(popup,Qt.Key_Return)
        qt_test_scope.settle()
    assert dialog.occurrence.currentData()==occurrences[0]
    assert not dialog.replace_button.isEnabled()  # Context disclosure does not choose a detail.
    summary=dialog.occurrence_facts_summary.text()
    count=len(occurrences[0].values)
    assert f"{count:,} confirmed fact{'s' if count!=1 else ''}" in summary
    if case=='identical':assert 'same facts' in dialog.occurrence_owner_guidance.text()
    else:assert 'not a visual location' in dialog.occurrence_owner_guidance.text()
    if case=='long':
        assert '<b>literal fact</b>' in summary and len(summary)<250
        assert 'fixture fact 199' not in summary
    capture_ui(dialog,'owner-context-summary-'+case)
    QTest.mouseClick(dialog.occurrence_facts_button,Qt.LeftButton);qt_test_scope.settle()
    assert dialog.occurrence_facts.isVisible()
    assert dialog.occurrence_facts.toPlainText()=='\n'.join(occurrences[0].values)
    assert dialog.occurrence_facts.height()<=120
    assert dialog.height()<=1040 and dialog.width()<=1920
    assert dialog.occurrence.currentData()==occurrences[0] and not dialog.replace_button.isEnabled()
    capture_ui(dialog,'owner-context-expanded-'+case)
    if case=='different':
        QTest.mouseClick(dialog.occurrence,Qt.LeftButton)
        popup=dialog.occurrence.view();QTest.keyClick(popup,Qt.Key_End);QTest.keyClick(popup,Qt.Key_Return)
        qt_test_scope.settle()
        assert dialog.occurrence.currentData()==occurrences[1]
        assert dialog.occurrence_facts.toPlainText()=='\n'.join(occurrences[1].values)
        assert 'blue sock' in dialog.occurrence_facts_summary.text()
        assert not dialog.replace_button.isEnabled()
        capture_ui(dialog,'owner-context-expanded-second')
    QTest.keyClick(dialog,Qt.Key_Escape)
    assert dialog.result()==QDialog.DialogCode.Rejected
