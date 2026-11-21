"""F15 parent source labels: literal display over generated Tag/image data."""
import json,sys,traceback
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton
from test_learning_tag_basic_controls_ui import basics
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_identity_return_ui import retained_source
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


def button(d,label):return next(b for b in d.findChildren(QPushButton) if b.text()==label and b.isVisible())


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('kind',['empty','markup'])
def test_original_parent_provenance_summary_is_literal_and_keeps_drafts(basics,monkeypatch,kind,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=basics;p=o.p;apply_theme(o.scope.app,theme);errors=[];qt_errors=[];before=o.live.path.read_bytes();record=o.selected
    monkeypatch.setattr(sys,'excepthook',lambda typ,value,tb:qt_errors.append(''.join(traceback.format_exception(typ,value,tb))))
    sources=[] if kind=='empty' else [{'source':'synthetic_<b>literal</b>','future_source':{'keep':[1,{'exact':True}]}},{'source':'raw_&lt;source&gt;','unknown':['retain']}]
    record.provenance=sources;record.ordering.provenance=[];record.content_sensitivity.provenance=[]
    expected_raw='\n'.join(json.dumps(x,ensure_ascii=False,sort_keys=True) for x in sources)
    names=sorted({str(x['source']).replace('_',' ').title() for x in sources})
    expected_label=f'{len(sources):,} record(s) • '+', '.join(names) if sources else 'No recorded provenance'
    watch=QTimer(p);watch.setSingleShot(True)
    def timeout():
        errors.append('F15 parent-summary deadline')
        if p._active_tag_editor_dialog is not None:QDialog.done(p._active_tag_editor_dialog,QDialog.Rejected)
    def drive():
        d=p._active_tag_editor_dialog
        try:
            d.resize(1100,880)
            p._load_tag_record_into_editor(record,changing_record=False,load_examples=False,update_status=False)
            index=next(i for i in range(p.tag_editor_tabs.count()) if 'Safety' in p.tag_editor_tabs.tabText(i))
            bar=p.tag_editor_tabs.tabBar();QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(index).center())
            p.tag_notes.setPlainText('Pending literal-summary Tag draft');p._tag_save_timer.stop();p._tag_save_pending=True
            label=p.tag_provenance
            assert label.isVisible() and label.textFormat()==Qt.PlainText and not label.openExternalLinks()
            assert label.text()==expected_label and p._tag_provenance_details==expected_raw
            if kind=='markup':assert '<B>Literal</B>' in label.text() and 'future_source' in p._tag_provenance_details
            assert button(d,'View Details…').isEnabled()
            capture(d,theme+'-'+kind,'00_literal_parent_summary')
            assert p.tag_notes.toPlainText()=='Pending literal-summary Tag draft'
            assert o.live.path.read_bytes()==before and not o.pool.tasks
            retained_source(o)
            button(d,'Discard Tag Draft').click();button(d,'Close').click()
        except BaseException:errors.append(traceback.format_exc(limit=7));QDialog.done(d,QDialog.Rejected)
    watch.timeout.connect(timeout);QTimer.singleShot(0,drive);watch.start(15000)
    try:p._open_tag_details(o.selected.id,o.source)
    finally:watch.stop()
    assert not errors and not qt_errors,(errors,qt_errors)
    assert o.live.path.read_bytes()==before and not o.pool.tasks
    retained_source(o)
