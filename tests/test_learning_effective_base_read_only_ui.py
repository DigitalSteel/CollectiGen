"""Original derived Base card read-only affordance; no relationship/policy writer."""
import traceback
import pytest
from PySide6.QtCore import Qt,QMimeData,QPoint
from PySide6.QtGui import QDragEnterEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QPushButton
from test_learning_tag_modifier_values_ui import slots,task
from test_learning_tag_basic_controls_ui import basics
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font
from test_learning_tag_identity_return_ui import retained_source


def verify_card(o):
    p=o.p;card=p.tag_effective_base;expected=p._editor_effective_base()[0]
    assert card._read_only_reason and not card.acceptDrops()
    assert not card.add_button.isVisible() and not card.status.isVisible()
    assert card.values()==((expected,) if expected else ())
    assert not p.tag_parent._read_only_reason and p.tag_parent.acceptDrops()
    assert p.tag_parent.add_button.isVisible() and p.tag_parent.add_button.isEnabled()
    assert p.tag_make_category_base.isEnabled()  # Separate original policy action.
    if p.tag_parent._chips:assert p.tag_parent._chips[0].remove_button.isVisible()
    events=[];record_event=events.append;card.changed.connect(record_event)
    try:
        for chip in card._chips:
            assert not chip.draggable and not chip.acceptDrops()
            assert chip.remove_button.isHidden() and not chip.editable and not chip.relationship_label
            chip.setFocus();QTest.keyClick(chip,Qt.Key_Delete);QTest.keyClick(chip,Qt.Key_Backspace)
        # Component defenses supplement the actual visible modal/keyboard path;
        # they do not establish native OS drag qualification.
        mime=QMimeData();mime.setText('Blue')
        event=QDragEnterEvent(QPoint(2,2),Qt.LinkAction,mime,Qt.LeftButton,Qt.NoModifier)
        QApplication.sendEvent(card,event);assert not event.isAccepted()
        assert card._apply(('blue_tag',)) is False
        if expected:card._remove(expected)
        assert not events and card.values()==((expected,) if expected else ())
        p._refresh_tag_inheritance();assert card.values()==((expected,) if expected else ())
        assert all(chip.remove_button.isHidden() and not chip.draggable for chip in card._chips)
    finally:card.changed.disconnect(record_event)
    assert not p._tag_save_pending and not o.pool.tasks and not o.backend_results
    assert o.live.path.read_bytes()==o.initial and o.request.authorities.relationship_default.read_bytes()==o.relations_before
    retained_source(o)


@pytest.mark.parametrize('slots',[{'base':True},{'base':False,'category_base':True},{'base':False}],ids=['explicit','inherited','empty'],indirect=True)
@pytest.mark.parametrize('theme',['light','dark'])
def test_original_effective_base_result_has_no_edit_affordance(slots,theme,guided_source_font):
    from qt_app.theme import apply_theme
    from PySide6.QtCore import QTimer
    o=slots;p=o.p;apply_theme(o.scope.app,theme);errors=[];dialogs=[]
    source_files=(p.categories.default_path,p.categories.user_path,o.live.path,o.request.authorities.relationship_default,o.request.authorities.relationship_user)
    before={path:path.read_bytes() for path in source_files}
    kind=p._editor_effective_base()[2]
    group=theme+'-effective-base-'+('explicit' if p.tag_parent.values() else 'inherited' if p._editor_effective_base()[0] else 'empty')
    def drive():
        d=p._active_tag_editor_dialog;dialogs.append(d)
        try:
            d.resize(1100,880);d.show();task(o);verify_card(o)
            assert p._editor_effective_base()[2]==kind
            capture(d,group,'00_read_only_result')
            next(b for b in d.findChildren(QPushButton) if b.text()=='Close' and b.isVisible()).click()
        except BaseException:errors.append(traceback.format_exc(limit=4));QDialog.done(d,QDialog.Rejected)
    QTimer.singleShot(0,drive);p._open_tag_details(o.selected.id,o.source)
    assert not errors,errors
    assert dialogs[0].result()==QDialog.Accepted
    assert all(path.read_bytes()==raw for path,raw in before.items())
    assert not o.pool.tasks and not o.backend_results
    retained_source(o)


def test_original_persistent_effective_base_stays_read_only_after_refresh(slots):
    o=slots;task(o);verify_card(o);o.p._refresh_tag_composition();verify_card(o)
