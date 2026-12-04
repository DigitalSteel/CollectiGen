"""Application close retains ownership until all generation children drain."""
from types import SimpleNamespace
from unittest.mock import Mock

from PySide6.QtCore import QObject, Signal

from qt_app.main_window import TagManagerWindow


class _Page(QObject):
    background_work_finished = Signal()

    def __init__(self, *, immediate=False):
        super().__init__()
        self.active = True
        self.requests = 0
        self.immediate = immediate

    def has_active_background_work(self):
        return self.active

    def request_background_shutdown(self):
        self.requests += 1
        if self.immediate:
            self.active = False
            self.background_work_finished.emit()


def _window(page):
    return SimpleNamespace(generation_page=page, close=Mock(),
                           statusBar=Mock(return_value=SimpleNamespace(showMessage=Mock())))


def test_window_waits_for_retained_generation_and_connects_only_once(qt_test_scope):
    page = _Page()
    window = _window(page)
    event = SimpleNamespace(ignore=Mock())
    TagManagerWindow.closeEvent(window, event)
    TagManagerWindow.closeEvent(window, event)
    assert page.requests == 2
    assert event.ignore.call_count == 2
    window.close.assert_not_called()
    page.active = False
    page.background_work_finished.emit()
    qt_test_scope.settle()
    window.close.assert_called_once_with()


def test_immediate_generation_drain_does_not_reenter_close_event(qt_test_scope):
    page = _Page(immediate=True)
    window = _window(page)
    event = SimpleNamespace(ignore=Mock())
    TagManagerWindow.closeEvent(window, event)
    event.ignore.assert_called_once_with()
    window.close.assert_not_called()
    qt_test_scope.settle()
    window.close.assert_called_once_with()


def test_declining_training_close_restores_generation_commands(qt_test_scope):
    page = _Page()
    page.active = False
    page.resume_after_cancelled_shutdown = Mock()
    window = _window(page)
    window.training_page = SimpleNamespace(
        request_background_shutdown=Mock(return_value=False),
        _review=object(), resume_after_cancelled_shutdown=Mock(),
    )
    event = SimpleNamespace(ignore=Mock())
    TagManagerWindow.closeEvent(window, event)
    page.resume_after_cancelled_shutdown.assert_called_once_with()
    window.training_page.resume_after_cancelled_shutdown.assert_called_once_with()
    event.ignore.assert_called_once_with()
    window.close.assert_not_called()
