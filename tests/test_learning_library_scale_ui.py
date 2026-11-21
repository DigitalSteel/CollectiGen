"""Current stock Learning Library scale with explicit synthetic reading state."""
from pathlib import Path
import json,os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox
from threading import Event
from test_learning_category_creation_ui import source_app
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_saved_work_guidance_ui import browser
from test_learning_model_file_review_ui import open_library


@pytest.mark.parametrize('theme',['dark','light'])
def test_library_return_minimum_measurement(source_app,qt_test_scope,tmp_path,monkeypatch,library,theme):
    from qt_app.theme import apply_theme
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        apply_theme(qt_test_scope.app,theme,False)
        guide,lib=open_library(o.d,library);reader=lib._reader
        lib.resize(900,500);qt_test_scope.settle(3);while_reading=[lib.width(),lib.height(),lib.minimumSizeHint().height()]
        reader.close();qt_test_scope.settle(3)
        lib.resize(900,500);qt_test_scope.settle(3)
        rows=[]
        for i in range(lib.layout().count()):
            item=lib.layout().itemAt(i);w=item.widget()
            rows.append(dict(index=i,type=type(w).__name__ if w else 'layout',name=w.accessibleName() if w else '',visible=w.isVisible() if w else True,minimum=item.minimumSize().height(),hint=item.sizeHint().height(),geometry=item.geometry().height()))
        states={}
        for name in ['default','source','note','return']:
            if name=='source':lib.details_button.click()
            if name=='note':lib.notes_button.click()
            if name=='return':lib.notes_button.click()
            qt_test_scope.settle(3);lib.resize(900,500);qt_test_scope.settle(3)
            states[name]=dict(actual=[lib.width(),lib.height()],minimum=lib.minimumSizeHint().height(),preview=lib.preview.isVisible(),source=lib.guide_details.isVisible(),note=lib.note.isVisible())
        for name in ['busy','busy-note','busy-source']:
            if name=='busy-note':lib.notes_button.click()
            if name=='busy-source':lib.details_button.click()
            lib._task=object();lib._active_scope='Synthetic search progress';lib._elapsed.start();lib._set_busy(True);lib._update_activity()
            qt_test_scope.settle(3);lib.resize(900,500);qt_test_scope.settle(3)
            states[name]=dict(actual=[lib.width(),lib.height()],minimum=lib.minimumSizeHint().height())
            lib._task=None;lib._set_busy(False);lib._update_activity()
        value=dict(dpr=lib.devicePixelRatioF(),while_reading=while_reading,actual=[lib.width(),lib.height()],minimum=[lib.minimumSizeHint().width(),lib.minimumSizeHint().height()],layout_minimum=lib.layout().minimumSize().height(),rows=rows,states=states)
        out=Path(os.environ.get('LRN_SCALE_EVIDENCE_DIR',str(tmp_path/'library-scale-measurement')));out.mkdir(parents=True,exist_ok=True);(out/('measurement-'+theme+'.json')).write_text(json.dumps(value,indent=2)+'\n')
        assert all(state['actual']==[900,500] and state['minimum']<=500 for state in states.values())
        lib.close();guide.close()


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_library_panels_and_progress_fit_source_1080(source_app,qt_test_scope,tmp_path,monkeypatch,library,theme):
    from qt_app.theme import apply_theme
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        apply_theme(qt_test_scope.app,theme,False);guide,lib=open_library(o.d,library)
        lib._reader.close();qt_test_scope.settle(3)
        choices=lambda:(lib.query.text(),lib.scope.currentText(),lib.kind.currentData(),lib.reading_view.currentData(),lib.context_button.isChecked())
        before=choices();ids=(id(lib.note),id(lib.guide_details),id(lib.preview))
        for state in ['default','source','note','return','busy','busy-note','busy-source']:
            if state in ['source','busy-source']:QTest.mouseClick(lib.details_button,Qt.LeftButton)
            if state in ['note','busy-note']:QTest.mouseClick(lib.notes_button,Qt.LeftButton)
            if state=='return':QTest.mouseClick(lib.notes_button,Qt.LeftButton)
            busy=state.startswith('busy')
            try:
                if busy:
                    lib._task=object();lib._active_scope='Synthetic read-only progress';lib._elapsed.start();lib._set_busy(True);lib._update_activity()
                qt_test_scope.settle(3);lib.resize(900,500);qt_test_scope.settle(3)
                assert lib.size().width()==900 and lib.size().height()==500
                assert lib.width()*lib.devicePixelRatioF()<=1920 and lib.height()*lib.devicePixelRatioF()<=1080
                assert lib.buttons.isVisible() and all(not w.isVisible() for w in lib._reading_filter_controls)==busy
                assert choices()==before and ids==(id(lib.note),id(lib.guide_details),id(lib.preview))
                if state in ['default','return','busy']:assert lib.preview.isVisible()
                if state in ['source','busy-source']:assert lib.guide_details.isVisible() and not lib.preview.isVisible()
                if state in ['note','busy-note']:assert lib.note.isVisible() and not lib.preview.isVisible()
                capture(lib,theme+'-library-scale',state)
                if state=='source':
                    QTest.keyClick(lib.guide_details,Qt.Key_End,Qt.ControlModifier);qt_test_scope.settle(2)
                    assert lib.guide_details.verticalScrollBar().value()==lib.guide_details.verticalScrollBar().maximum()
                    capture(lib,theme+'-library-scale','source_end')
            finally:
                if busy:lib._task=None;lib._set_busy(False);lib._update_activity()
        lib.close();guide.close()


def test_private_note_save_retains_panel_and_filter_choices(qt_test_scope,tmp_path,monkeypatch,library):
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        guide,lib=open_library(o.d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton)
        QTest.keyClicks(lib.note,'Synthetic note retained through compact layout')
        original=lib.library.save_note;entered=Event();release=Event()
        def save(*a,**kw):
            entered.set();assert release.wait(5);return original(*a,**kw)
        monkeypatch.setattr(lib.library,'save_note',save);monkeypatch.setattr(QMessageBox,'warning',lambda *a:QMessageBox.Cancel)
        before=(lib.scope.currentText(),lib.kind.currentData(),lib.reading_view.currentData(),lib.context_button.isChecked())
        try:
            QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:entered.is_set() and lib._task is not None)
            assert all(not w.isVisible() for w in lib._reading_filter_controls)
            assert lib.note.isVisible() and lib.note.toPlainText()=='Synthetic note retained through compact layout'
            lib.close();assert lib.isVisible() and lib._task is not None
        finally:release.set()
        wait_for(lambda:lib._task is None)
        assert lib.library.note('learning:saved-generation-work')=='Synthetic note retained through compact layout'
        # Close may finish after the physical note save;it cannot cancel the write.
        guide.close()
