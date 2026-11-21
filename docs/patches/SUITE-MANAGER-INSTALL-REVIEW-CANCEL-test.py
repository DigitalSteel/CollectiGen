"""Synthetic Organizer review cancellation without contacting GitHub."""

from concurrent.futures import Future
from threading import Event
from types import SimpleNamespace

import pytest

from core.component_acquisition import ComponentOffer
from core.organizer_installation import OrganizerInstallation


@pytest.mark.parametrize("cancel_before", [True, False])
def test_cancel_review_clears_confirmation_before_install_scope(cancel_before):
    service = object.__new__(OrganizerInstallation)
    release = SimpleNamespace(component_id=service.component, manifest_sha256="fixture")
    offer = ComponentOffer(release, "install", "", b"", b"", "", "", None, "", None)
    stop = Event()
    calls = []

    def revalidate(selected, *, should_cancel):
        assert selected is offer
        assert not should_cancel()
        calls.append(selected)
        stop.set()
        assert should_cancel()
        raise InterruptedError("Synthetic metadata read cancelled")

    def deny_scope():
        pytest.fail("Cancelled review must not enter the installation scope")

    service.acquisition = SimpleNamespace(_offers={"fixture": offer}, revalidate_offer=revalidate)
    service._scope = deny_scope
    service._review = object()
    if cancel_before:
        stop.set()

    with pytest.raises(InterruptedError):
        service.review(offer, should_cancel=stop.is_set)
    assert service._review is None
    assert calls == ([] if cancel_before else [offer])


def test_organizer_panel_cancels_review_and_allows_fresh_retry(tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from suite_core.manager.organizer_acquisition_ui import OrganizerAcquisitionPanel

    class Deferred:
        def submit(self, work):
            self.work, self.future = work, Future()
            return self.future

        def settle(self):
            try:
                result = self.work()
            except Exception as error:
                self.future.set_exception(error)
            else:
                self.future.set_result(result)

    offer = SimpleNamespace(locator=None, release_notes="Synthetic signed notes", release=SimpleNamespace(
        software_version="0.4.23-alpha.1", component_id=OrganizerInstallation.component,
        key_id="test", artifact=SimpleNamespace(size_bytes=10, sha256="0" * 64)))
    installed = SimpleNamespace(selected=None, pending=False, phase="absent", connection_pending=False)
    reviewed = SimpleNamespace(offer=offer, destination=tmp_path / "Organizer")
    observed = []

    def review(selected, *, should_cancel):
        assert selected is offer
        observed.append(should_cancel())
        if observed[-1]:
            raise InterruptedError("Synthetic review canceled")
        return reviewed

    def deny_install(*args, **kwargs):
        pytest.fail("Canceled review must not start installation")

    service = SimpleNamespace(install_available=True, launch_available=False, native_owner=None,
        discover=lambda **kwargs: (offer,), observe=lambda: installed, review=review, install=deny_install)
    executor = Deferred()
    app = QApplication.instance() or QApplication([])
    previous_font = app.font()
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    panel = OrganizerAcquisitionPanel(service, executor)
    confirmations = []
    monkeypatch.setattr(panel, "confirm_installation", lambda value: confirmations.append(value) or False)

    def click(button):
        assert button.isVisible() and button.isEnabled()
        QTest.mouseClick(button, Qt.LeftButton)

    panel.resize(1920, 1080)
    panel.show()
    app.processEvents()
    try:
        click(panel.refresh)
        executor.settle()
        panel.poll()
        click(panel.install)
        click(panel.stop)
        assert panel.close_held and not panel.stop.isEnabled()
        executor.settle()
        panel.poll()
        assert "Review cancelled" in panel.status.text()
        assert not panel.close_held and not confirmations
        assert panel.grab().save(str(tmp_path / "cancelled-review.png"))
        click(panel.install)
        executor.settle()
        panel.poll()
        assert observed == [True, False]
        assert confirmations == [reviewed]
        assert not (tmp_path / "Organizer").exists()
    finally:
        panel.timer.stop()
        panel.close()
        app.setFont(previous_font)
        QFontDatabase.removeApplicationFont(font)
