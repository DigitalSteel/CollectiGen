"""Shared picker readability with synthetic metadata and no Knowledge writer."""
from types import SimpleNamespace as NS
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog
from qt_app.tag_relationship_editor import TagReferencePickerDialog
from test_learning_focused_help_ui import capture,wait_for
from test_learning_guided_review_completion_ui import guided_source_font

def knowledge(long=False):
    from core.tag_database import TagRecord
    values=[TagRecord('window','Synthetic window',category='scene'),
        TagRecord('landscape','Synthetic landscape',category='scene'),
        TagRecord('excluded','Excluded identity',category='other')]
    if long:values[0].display='Synthetic window with a deliberately very long descriptive name '*6
    return NS(tags={r.id:r for r in values},identity_names=lambda record:(record.display,))

@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('role',['context-owner','generic'])
def test_names_use_available_width_without_changing_choice(qt_test_scope,theme,role,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme)
    d=TagReferencePickerDialog(knowledge(),None,
        title='Choose Context Owner Tag' if role=='context-owner' else 'Choose SDXL Tag',
        exclude_ids=('excluded',),category_ids=('scene',))
    qt_test_scope.show(d,size=(760,560));finished=[];d.finished.connect(finished.append)
    try:
        assert not d.allow_identity_creation and d.identity_service is None
        assert not d.create_exact_button.isVisible()
        assert d.model.rowCount()==2
        metrics=QFontMetrics(d.results.font())
        for i in range(d.model.rowCount()):
            label=d.model.index(i,0).data()
            assert metrics.horizontalAdvance(label)+20<=d.results.columnWidth(0)
        assert d.results.columnWidth(1)>=250
        assert d.results.horizontalScrollBar().maximum()==0
        capture(d,theme+'-'+role,'01_readable_names')
        original=d.results.columnWidth(0);selected=d.selected_tag_id()
        d.resize(1000,560);qt_test_scope.app.processEvents()
        assert d.results.columnWidth(0)>original+200 and d.selected_tag_id()==selected
        d.results.header().resizeSection(1,220);qt_test_scope.app.processEvents()
        assert d.results.columnWidth(1)==220 and d.selected_tag_id()==selected
        d.resize(760,560);qt_test_scope.app.processEvents()
        QTest.keyClicks(d.search,'landscape');wait_for(lambda:d.model.rowCount()==1)
        assert d.selected_tag_id()=='landscape' and d.choose_button.isEnabled()
        capture(d,theme+'-'+role,'02_filtered_choice')
        QTest.mouseClick(d.choose_button,Qt.LeftButton)
        assert finished==[QDialog.Accepted] and d.selected_tag_id()=='landscape'
    finally:d.close()

@pytest.mark.parametrize('theme',['light','dark'])
def test_long_name_retains_full_accessible_identity(qt_test_scope,theme,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme);k=knowledge(long=True)
    d=TagReferencePickerDialog(k,None,exclude_ids=('excluded','landscape'))
    qt_test_scope.show(d,size=(760,560))
    try:
        index=d.model.index(0,0)
        assert index.data()==k.tags['window'].display
        assert k.tags['window'].display in index.data(Qt.AccessibleTextRole)
        assert 'window' in index.data(Qt.ToolTipRole)
        assert d.results.horizontalScrollBar().maximum()==0
        assert d.selected_tag_id()=='window'
        d.reject();assert d.result()==QDialog.Rejected
    finally:d.close()
