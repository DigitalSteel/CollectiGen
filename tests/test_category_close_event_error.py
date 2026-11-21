"""Actual mixed-source Category dialog;generated callbacks only,no editor/store IO."""
from pathlib import Path
import os
import pytest
from PySide6.QtGui import QCloseEvent,QFont,QFontDatabase
from PySide6.QtWidgets import QLabel,QVBoxLayout
from qt_app import learning_help_search
from qt_app.theme import apply_theme
from test_learning_category_details_completion_ui import actor


@pytest.mark.parametrize('boundary',['reading','readiness','cleanup'])
def test_close_event_error_keeps_refusal_and_owner(qt_test_scope,monkeypatch,boundary):
    with actor(qt_test_scope) as o:
        d=o.d;original=d._can_close
        def fail(*args):raise RuntimeError('Generated '+boundary+' failure')
        try:
            with monkeypatch.context() as m:
                if boundary=='reading':m.setattr(learning_help_search,'close_learning_libraries',fail)
                elif boundary=='readiness':d._can_close=fail
                else:d._completion_delivered=True;d._completion_cleanup=fail;d._cleanup_pending=True
                event=QCloseEvent()
                with pytest.raises(RuntimeError,match='Generated'):d.closeEvent(event)
                assert not event.isAccepted() and d.isVisible() and not o.results
                assert not d._completion_active and d._can_close is (fail if boundary=='readiness' else original)
        finally:
            d._can_close=original;d._completion_delivered=False;d._completion_cleanup=None;d._cleanup_pending=False


def test_existing_pending_cleanup_still_refuses_close(qt_test_scope):
    with actor(qt_test_scope) as o:
        d=o.d;calls=[];d._completion_delivered=True;d._cleanup_pending=True;d._completion_cleanup=lambda:calls.append('cleanup')
        try:
            event=QCloseEvent();d.closeEvent(event)
            assert calls==['cleanup'] and not event.isAccepted() and d.isVisible() and not o.results
        finally:d._completion_delivered=False;d._completion_cleanup=None;d._cleanup_pending=False


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_error_refusal_component(qt_test_scope,theme):
    app=qt_test_scope.app;font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf');assert font>=0;app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10));apply_theme(app,theme,False)
    with actor(qt_test_scope) as o:
        d=o.d;layout=QVBoxLayout(d);label=QLabel('Generated readiness-error fixture. This dialog remains open;no Category is saved.');label.setWordWrap(True);layout.addWidget(label)
        original=d._can_close
        def fail():raise RuntimeError('Generated readiness failure')
        d._can_close=fail
        try:
            event=QCloseEvent()
            with pytest.raises(RuntimeError,match='Generated'):d.closeEvent(event)
            assert not event.isAccepted() and d.isVisible() and not o.results
            app.processEvents()
            if capture_root:=os.environ.get('G71_PARITY_CAPTURES'):
                root=Path(capture_root);root.mkdir(parents=True,exist_ok=True);path=root/(theme+'.png');assert not path.exists();assert d.grab().save(str(path))
        finally:d._can_close=original
