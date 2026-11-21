"""Private renderer parity with shipped Organizer 0.4.16; generated data only."""
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt

from test_learning_image_tag_scoped_ui import owner, Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.mark.parametrize('owner', ['removal'], indirect=True)
@pytest.mark.parametrize('statuses,cancelled', [
    (('changed', 'already_absent'), False),
    (('changed', 'failed'), False),
    (('changed', 'not_processed'), True),
    (('changed', 'interrupted'), False),
])
def test_saved_rows_replace_preview_before_return(owner, statuses, cancelled):
    o=owner;d=o.d
    items=tuple(NS(image=Path('synthetic-result-'+str(i)+'.png'), status=status,
        removed_values=('Synthetic Tag',) if status=='changed' else (),
        error='Synthetic review reason' if status not in ('changed','already_absent') else '')
        for i,status in enumerate(statuses))
    result=NS(operation_id='synthetic-operation',history_operation_id='synthetic-history',
        items=items,changed=1,already_absent=statuses.count('already_absent'),
        failed=statuses.count('failed'),not_processed=statuses.count('not_processed'),
        cancelled=cancelled,history_interrupted='interrupted' in statuses,
        complete=statuses==('changed','already_absent'))
    o.state.result=result
    d._apply();attempt=d._active_attempt;reader=Reading(d)
    o.manager.finish();attempt.poll();o.scope.settle(2)
    labels={'changed':'Removed','already_absent':'Already absent','failed':'Failed',
        'not_processed':'Not processed','interrupted':'Review recovery'}
    assert [d.details.topLevelItem(i).text(1) for i in range(2)]==[labels[s] for s in statuses]
    assert [d.details.topLevelItem(i).data(0,Qt.UserRole) for i in range(2)]==[str(x.image) for x in items]
    assert d.details.currentItem() is not None
    assert d.details.currentItem().text(1) in d.selected_details.toPlainText()
    assert [x.text() for x in d.count_values]==['2','1',str(result.already_absent),str(1-result.already_absent)]
    assert d.result is result and d._history_target=='synthetic-history'
    assert not o.finished and reader.isVisible() and d.isVisible()
    assert o.calls==['apply'] and len(o.history)==1
    assert not d.remove_button.isVisible()
    assert d.completed is result.complete


@pytest.mark.parametrize('owner', ['removal'], indirect=True)
@pytest.mark.parametrize('theme', ['light','dark'])
def test_completed_result_rows_visible_with_original_learning_owner(owner,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme)
    d.resize(1920,1080)
    d._apply();attempt=d._active_attempt
    reader=Reading(d);reader.hide() # retain owner without covering the component capture
    o.manager.finish();attempt.poll();o.scope.settle(2)
    assert d.details.topLevelItem(0).text(1)=='Removed'
    assert 'Removed' in d.selected_details.toPlainText()
    assert d.result is o.state.result and not o.finished
    capture(d,'private-removal-'+theme,'completed-result-readable-1080p')
