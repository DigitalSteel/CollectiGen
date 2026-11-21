from __future__ import annotations

from PySide6.QtCore import QEvent, QCoreApplication, QTimer
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QWidget
from shiboken6 import isValid

from tools.qt_test_support import SUPPORTED_VIEWPORT


def test_ingest_visual_wait_requires_exact_completed_selection_and_yields_to_worker():
    from pathlib import Path
    from threading import Thread
    from time import sleep
    from types import SimpleNamespace
    import pytest
    from qt_visual_test import wait_for_ingest_inspection

    target=Path('generated-target.png')
    page=SimpleNamespace(current_path=target,current_record=None,
                         current_report=SimpleNamespace(image=Path('old.png')),
                         _image_inspection_task=object())
    app=SimpleNamespace(processEvents=lambda:None)
    def complete():
        sleep(.02)
        page.current_record=SimpleNamespace(image_path=target)
        page.current_report=SimpleNamespace(image=target)
        page._image_inspection_task=None
    worker=Thread(target=complete)
    worker.start()
    try:
        wait_for_ingest_inspection(app,page,target,'Generated inspection',timeout=1)
        assert page.current_record.image_path==target
        assert page._image_inspection_task is None
    finally:worker.join(timeout=1)
    page.current_record=SimpleNamespace(image_path=Path('stale.png'))
    with pytest.raises(RuntimeError,match='record=stale.png'):
        wait_for_ingest_inspection(app,page,target,'Stale inspection',timeout=.01)


def test_visual_header_check_accepts_native_sizing_and_detects_clipping(qt_test_scope):
    from PySide6.QtWidgets import QHeaderView,QTreeWidget
    from qt_visual_test import inspect

    app=qt_test_scope.app
    app.setStyle("Fusion")
    tree=QTreeWidget()
    tree.setHeaderLabels(("Report area","Proposed records","Meaning"))
    header=tree.header()
    header.setSectionResizeMode(0,QHeaderView.ResizeToContents)
    header.setSectionResizeMode(1,QHeaderView.ResizeToContents)
    header.setSectionResizeMode(2,QHeaderView.Stretch)
    qt_test_scope.show(tree,size=(700,300))
    qt_test_scope.settle()
    assert not [issue for issue in inspect(tree) if "Clipped table header" in issue]
    header.setSectionResizeMode(1,QHeaderView.Interactive)
    header.setMinimumSectionSize(1)
    header.resizeSection(1,1)
    qt_test_scope.settle()
    assert any('"Proposed records"' in issue for issue in inspect(tree)
               if "Clipped table header" in issue)


def test_scope_keeps_preexisting_windows_and_restores_application_globals(qt_test_scope):
    app = qt_test_scope.app
    preexisting = QWidget()
    original_palette = app.palette()
    original_font = app.font()
    original_style = app.style().objectName()
    original_style_sheet = app.styleSheet()

    preexisting.show()
    preexisting.deleteLater()
    with qt_test_scope.__class__(app) as nested:
        nested.settle()
        assert isValid(preexisting)
        palette = QPalette(app.palette())
        palette.setColor(QPalette.Window, QColor("magenta"))
        app.setPalette(palette)
        app.setFont(QFont("Courier New", 13))
        app.setStyle("Fusion")
        app.setStyleSheet("QWidget { color: rgb(255, 0, 255); }")
        owned = nested.show(QWidget())
        assert owned.size().toTuple() == SUPPORTED_VIEWPORT
        assert preexisting.isVisible()

    assert isValid(preexisting)
    assert preexisting.isVisible()
    assert not isValid(owned)
    assert app.palette() == original_palette
    assert app.font() == original_font
    assert app.style().objectName() == original_style
    assert app.styleSheet() == original_style_sheet
    QCoreApplication.sendPostedEvents(preexisting, QEvent.DeferredDelete)
    assert not isValid(preexisting)


def test_scope_disposes_registered_and_owned_window_child_timers(qt_test_scope):
    with qt_test_scope.__class__(qt_test_scope.app) as nested:
        parentless_timer = nested.own_timer(QTimer())
        parentless_timer.start(10)
        window = nested.show(QWidget())
        child_timer = QTimer(window)
        child_timer.start(10)
        assert parentless_timer.isActive() and child_timer.isActive()
    assert not isValid(parentless_timer)
    assert not isValid(window)
    assert not isValid(child_timer)


def test_scope_waits_for_deferred_close_before_deleting_owner(qt_test_scope):
    from PySide6.QtWidgets import QWidget

    observed = {"completed": False, "alive_at_completion": False}

    class DeferredWindow(QWidget):
        def __init__(self):
            super().__init__()
            self._ready = False
            self._completion = QTimer(self)
            self._completion.setSingleShot(True)
            self._completion.timeout.connect(self._complete)

        def _complete(self):
            observed["alive_at_completion"] = isValid(self)
            observed["completed"] = True
            self._ready = True
            self.close()

        def closeEvent(self, event):
            if not self._ready:
                self._completion.start(20)
                event.ignore()
                return
            super().closeEvent(event)

    with qt_test_scope.__class__(qt_test_scope.app) as nested:
        window = nested.show(DeferredWindow(), size=(400, 200))
    assert observed == {"completed": True, "alive_at_completion": True}
    assert not isValid(window)


def test_scope_deletes_owned_roots_without_draining_native_child_windows(qt_test_scope,monkeypatch):
    from PySide6.QtWidgets import QComboBox,QDialog,QMenu
    from shiboken6 import getCppPointer

    preexisting=QWidget()
    drained=[]
    send=QCoreApplication.sendPostedEvents
    def record(receiver=None,event_type=0):
        if event_type==QEvent.DeferredDelete and receiver is not None:
            drained.append(getCppPointer(receiver)[0])
        return send(receiver,event_type)
    monkeypatch.setattr(QCoreApplication,'sendPostedEvents',staticmethod(record))
    with qt_test_scope.__class__(qt_test_scope.app) as nested:
        root=QWidget()
        combo=QComboBox(root)
        popup=combo.view().window()
        menu=QMenu(root)
        dialog=QDialog(root)
        nested.show(dialog,size=(300,200))
        existing_combo=QComboBox(preexisting)
        existing_popup=existing_combo.view().window()
        explicit_dialog=nested.show(QDialog(preexisting),size=(300,200))
        orphan=QWidget()
        assert popup.isWindow() and popup.parent() is not None
        assert existing_popup.isWindow() and existing_popup.parent() is not None
        root_id=getCppPointer(root)[0]
        expected_roots={root_id,getCppPointer(explicit_dialog)[0],getCppPointer(orphan)[0]}
        child_ids={getCppPointer(item)[0] for item in (popup,menu,dialog,existing_popup)}
    assert len(drained)==len(expected_roots) and set(drained)==expected_roots
    assert not child_ids.intersection(drained)
    assert all(not isValid(item) for item in (root,combo,popup,menu,dialog,explicit_dialog,orphan))
    assert all(isValid(item) for item in (preexisting,existing_combo,existing_popup))


def test_scope_closes_application_owner_before_parentless_control_regardless_of_top_level_order(qt_test_scope):
    from PySide6.QtWidgets import QLineEdit
    from tools.qt_test_support import QtTestScope

    class OrderedApplication:
        def __init__(self, app, reverse):
            self.app = app
            self.reverse = reverse

        def topLevelWidgets(self):
            widgets = self.app.topLevelWidgets()
            return list(reversed(widgets)) if self.reverse else widgets

        def __getattr__(self, name):
            return getattr(self.app, name)

    for reverse in (False, True):
        closed = []
        with QtTestScope(OrderedApplication(qt_test_scope.app, reverse)):
            control = QLineEdit()

            class Owner(QWidget):
                def closeEvent(self, event):
                    closed.append(isValid(control))
                    super().closeEvent(event)

            owner = Owner()
            owner.show()
            control.show()
        assert closed == [True]
        assert not isValid(owner)
        assert not isValid(control)
