"""Original Effective Base card fits content; synthetic stores, no policy write."""
import traceback
import pytest
from PySide6.QtCore import QPoint,QTimer
from PySide6.QtWidgets import QDialog,QLabel,QPushButton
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


def verify_layout(o):
    p=o.p;card=p.tag_effective_base_card;editor=p.tag_effective_base;action=p.tag_make_category_base
    assert card.isVisible() and card.height()>=card.layout().minimumSize().height()
    title=next(w for w in card.findChildren(QLabel) if w.text()=='Effective Base SDXL Tag')
    for w in [title,editor,p.tag_base_effective,action]:
        assert w.isVisible()
        rect=w.rect().translated(w.mapTo(card,QPoint(0,0)))
        assert card.rect().contains(rect),(type(w).__name__,rect,card.rect())
        assert w.height()>=w.minimumSizeHint().height(),(type(w).__name__,w.height(),w.minimumSizeHint().height())
    assert title.mapTo(card,QPoint(0,title.height())).y()<=editor.mapTo(card,QPoint(0,0)).y()
    assert editor.mapTo(card,QPoint(0,editor.height())).y()<=action.mapTo(card,QPoint(0,0)).y()
    assert p.tag_parent.mapTo(card.parentWidget(),QPoint(0,0)).y()>=card.geometry().bottom()
    if not editor.values():
        empty=next(w for w in editor.findChildren(QLabel) if w.text()=='Not set')
        assert empty.isVisible() and empty.height()>=empty.sizeHint().height()
        assert card.rect().contains(empty.rect().translated(empty.mapTo(card,QPoint(0,0))))
    assert editor._read_only_reason and not editor.acceptDrops()
    assert all(chip.remove_button.isHidden() and not chip.draggable for chip in editor._chips)
    assert p.tag_parent.add_button.isVisible() and p.tag_parent.add_button.isEnabled() and action.isEnabled()
    assert not p._tag_save_pending and not o.pool.tasks and not o.backend_results
    retained_source(o)


@pytest.mark.parametrize('slots',[{'base':False},{'base':True},{'base':False,'category_base':True}],ids=['empty','explicit','inherited'],indirect=True)
@pytest.mark.parametrize('theme',['light','dark'])
def test_original_effective_base_card_fits_result_and_action(slots,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=slots;p=o.p;apply_theme(o.scope.app,theme);errors=[];dialogs=[]
    source_files=(p.categories.default_path,p.categories.user_path,o.live.path,o.request.authorities.relationship_default,o.request.authorities.relationship_user)
    before={path:path.read_bytes() for path in source_files}
    group=theme+'-'+('explicit' if p.tag_parent.values() else 'inherited' if p._editor_effective_base()[0] else 'empty')
    def drive():
        d=p._active_tag_editor_dialog;dialogs.append(d)
        try:
            d.resize(1100,880);d.show();task(o);verify_layout(o)
            d.resize(1000,800);task(o);verify_layout(o)
            p._refresh_tag_composition();task(o);verify_layout(o)
            d.resize(1100,880);task(o);verify_layout(o)
            capture(d,group,'00_readable_effective_base')
            next(b for b in d.findChildren(QPushButton) if b.text()=='Close' and b.isVisible()).click()
        except BaseException:errors.append(traceback.format_exc(limit=4));QDialog.done(d,QDialog.Rejected)
    QTimer.singleShot(0,drive);p._open_tag_details(o.selected.id,o.source)
    assert not errors,errors
    assert dialogs[0].result()==QDialog.Accepted
    assert all(path.read_bytes()==raw for path,raw in before.items())
    assert not o.pool.tasks and not o.backend_results
    retained_source(o)
