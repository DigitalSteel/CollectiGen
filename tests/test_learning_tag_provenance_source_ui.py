"""F15 provenance-only original viewer; generated records, never library data."""
import ast,json,sys,traceback
from pathlib import Path
from types import MethodType
import pytest
from PySide6.QtCore import Qt,QTimer,QSize
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QLabel,QTextEdit,QVBoxLayout,QPushButton
from test_learning_tag_basic_controls_ui import basics
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_identity_return_ui import retained_source
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def provenance(basics,monkeypatch,request):
    from qt_app.components import bounded_window_size
    o=basics;p=o.p;o.qt_errors=[]
    monkeypatch.setattr(sys,'excepthook',lambda kind,value,tb:o.qt_errors.append(''.join(traceback.format_exception(kind,value,tb))))
    ns=p._prepare_tag_save.__func__.__globals__
    ns.update(QDialog=QDialog,QDialogButtonBox=QDialogButtonBox,QLabel=QLabel,QTextEdit=QTextEdit,QVBoxLayout=QVBoxLayout,QSize=QSize,Qt=Qt,bounded_window_size=bounded_window_size)
    cls=next(n for n in ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes()).body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    node=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='view_tag_provenance')
    exec(compile(ast.Module(body=[node],type_ignores=[]),'original-provenance-viewer','exec'),ns);p.view_tag_provenance=MethodType(ns['view_tag_provenance'],p)
    # The original builder initially connected its deliberately inert placeholder.
    # Rebind that one button to the exact original owning method, no new button.
    o.details=next(b for b in p.tag_editor_panel.findChildren(QPushButton) if b.text()=='View Details…')
    o.details.clicked.disconnect();o.details.clicked.connect(p.view_tag_provenance)
    o.before=o.live.path.read_bytes()
    yield o
    assert not o.qt_errors,o.qt_errors
    assert o.live.path.read_bytes()==o.before and not o.pool.tasks
    retained_source(o)


def button(d,label):return next(b for b in d.findChildren(QPushButton) if b.text()==label and b.isVisible())


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('kind',['empty','records'])
def test_original_provenance_is_direct_plain_read_only_and_keeps_drafts(provenance,kind,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=provenance;p=o.p;apply_theme(o.scope.app,theme);errors=[];views=[]
    record=o.selected
    record.provenance=[] if kind=='empty' else [{'source':'synthetic_<b>untrusted</b>','future_source':{'keep':[1,{'exact':True}]}},{'source':'synthetic_other','raw_unknown':'<img src="not-a-resource">'}]
    record.ordering.provenance=[];record.content_sensitivity.provenance=[]
    expected='\n'.join(json.dumps(x,ensure_ascii=False,sort_keys=True) for x in record.provenance) if record.provenance else 'No recorded provenance.'
    watch=QTimer(p);watch.setSingleShot(True)
    def timeout():
        errors.append('Provenance source modal deadline')
        for d in QApplication.topLevelWidgets():
            if isinstance(d,QDialog) and d.isVisible():QDialog.done(d,QDialog.Rejected)
    def parent_drive():
        parent=p._active_tag_editor_dialog
        try:
            parent.resize(1100,880)
            index=next(i for i in range(p.tag_editor_tabs.count()) if 'Safety' in p.tag_editor_tabs.tabText(i))
            QTest.mouseClick(p.tag_editor_tabs.tabBar(),Qt.LeftButton,pos=p.tag_editor_tabs.tabBar().tabRect(index).center())
            p.tag_notes.setPlainText('Pending provenance Tag draft');p._tag_save_timer.stop();p._tag_save_pending=True
            # Use the original projection for the generated record, then retain
            # the separate pending Tag note; no database writer runs.
            p._load_tag_record_into_editor(record,changing_record=False,load_examples=False,update_status=False)
            p.tag_notes.setPlainText('Pending provenance Tag draft');p._tag_save_timer.stop();p._tag_save_pending=True
            def view_drive():
                d=QApplication.activeModalWidget()
                try:
                    assert d is not parent and d.parentWidget() is parent and d.windowTitle()=='Knowledge provenance'
                    views.append(d);text=d.findChild(QTextEdit)
                    assert text.isReadOnly() and text.toPlainText()==expected
                    summary=d.findChildren(QLabel)[0];assert summary.textFormat()==Qt.PlainText and not summary.openExternalLinks()
                    if kind=='records':assert 'future_source' in text.toPlainText() and '<img' not in text.toHtml()
                    text.setFocus();QTest.keyClicks(text,'attempted edit');assert text.toPlainText()==expected
                    assert not any('Show Details' in b.text() for b in d.findChildren(QPushButton))
                    capture(d,theme+'-'+kind,'00_direct_read_only_provenance')
                    button(d,'Close').click()
                except BaseException:errors.append(traceback.format_exc(limit=7));QDialog.done(d,QDialog.Rejected)
            QTimer.singleShot(0,view_drive);QTest.mouseClick(o.details,Qt.LeftButton)
            assert len(views)==1 and p.tag_notes.toPlainText()=='Pending provenance Tag draft'
            assert o.live.path.read_bytes()==o.before and not o.pool.tasks
            button(parent,'Discard Tag Draft').click();button(parent,'Close').click()
        except BaseException:errors.append(traceback.format_exc(limit=7));QDialog.done(parent,QDialog.Rejected)
    watch.timeout.connect(timeout);QTimer.singleShot(0,parent_drive);watch.start(15000)
    try:p._open_tag_details(o.selected.id,o.source)
    finally:watch.stop()
    assert not errors,errors
    assert len(views)==1 and not o.qt_errors
