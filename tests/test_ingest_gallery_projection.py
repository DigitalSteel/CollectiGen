from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core.ingest_gallery_projection import IngestGalleryProjection,RevisionDict


def _page(count=10_000):
    from core.ingest_attention import IngestAttentionReport
    from qt_app.ingest_page import IngestPage
    paths=[Path("synthetic-incoming")/f"image-{i:05}.png" for i in range(count)]
    page=SimpleNamespace(
        images=paths,_state_cache=RevisionDict(),_known_record_paths=set(),
        _attention_report=IngestAttentionReport(Path("synthetic-incoming")),
        state_filter=SimpleNamespace(currentData=lambda:"all"),selected=set(),
        page=0,settings=SimpleNamespace(gallery_page_size=96),
    )
    page._state_for=Mock(side_effect=lambda path: page._state_cache.get(path,("review",)))
    page._stage_for=Mock(return_value="unprepared")
    page._available_paths=lambda:IngestPage._available_paths(page)
    return page


def test_one_ordering_for_one_hundred_paging_and_selection_actions():
    from qt_app.ingest_page import IngestPage
    page=_page()
    initial=page._available_paths()[0]
    projection=page._gallery_order_projection[1]
    callbacks=[]
    for i in range(100):
        started=perf_counter()
        page.page=i%100
        shown=IngestPage.visible_paths(page)
        page.selected={shown[-1],shown[0]}
        assert IngestPage.selected_paths(page)==[shown[0],shown[-1]]
        assert page._available_paths()[0] is initial
        assert IngestPage._ordering_projection(page) is projection
        callbacks.append(perf_counter()-started)
    assert page._state_for.call_count==10_000
    assert page._stage_for.call_count==10_000
    assert len(shown)<=96
    assert max(callbacks)<0.250


def test_same_size_state_change_inventory_replacement_and_known_state_invalidate():
    from qt_app.ingest_page import IngestPage
    page=_page(3)
    before=IngestPage._ordering_projection(page)
    page._state_cache[page.images[-1]]=("problem",)
    changed=IngestPage._ordering_projection(page)
    assert changed is not before
    assert changed.paths("all","all")[0]==page.images[-1]
    page._state_cache[page.images[-1]]=("review",)
    assert IngestPage._ordering_projection(page).paths("all","all")==page.images
    before=IngestPage._ordering_projection(page)
    page.images=[Path("replacement.png"),*page.images[1:]]
    assert IngestPage._ordering_projection(page) is not before
    before=IngestPage._ordering_projection(page)
    page._known_record_paths={page.images[0]}
    assert IngestPage._ordering_projection(page) is not before
    before=IngestPage._ordering_projection(page)
    page._state_cache.clear()
    assert IngestPage._ordering_projection(page) is not before


def test_group_counts_and_selected_inventory_order_are_exact():
    paths=[Path("z.png"),Path("a.png"),Path("b.png")]
    states={paths[0]:"reviewed",paths[1]:"problem",paths[2]:"review"}
    stages={paths[0]:"complete",paths[1]:"partial",paths[2]:"unprepared"}
    result=IngestGalleryProjection(paths,lambda p:(states[p],),stages.__getitem__)
    assert result.paths("all","all")==[paths[1],paths[2],paths[0]]
    assert result.paths("partial","problem")==[paths[1]]
    assert result.paths("complete","review")==[]
    assert dict(result.stage_counts)=={"complete":1,"partial":1,"unprepared":1}
    assert result.selected({paths[0],paths[1],Path("missing.png")})==paths[:2]


def test_select_page_returns_after_unchecking_an_image(qt_test_scope, tmp_path, monkeypatch):
    from PySide6.QtCore import QTimer, Qt
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QMenu
    from PySide6.QtTest import QTest
    from core.settings import AppSettings
    from qt_app import main_window

    profile = tmp_path / "profile"
    monkeypatch.setattr(main_window, "USER_DATA_DIR", profile)
    incoming = tmp_path / "incoming"
    incoming.mkdir()
    image = QImage(16, 16, QImage.Format_RGB32)
    image.fill(QColor("blue"))
    for index in range(13):
        assert image.save(str(incoming / f"sample-{index:02}.png"))
    settings = AppSettings()
    settings.ingest_directory = str(incoming)
    settings.gallery_page_size = 12
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.gallery_hidden_ratings = []
    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, genuinely_new_profile=False), size=(1920, 1080))

    def wait(predicate):
        deadline = perf_counter() + 25
        while not predicate() and perf_counter() < deadline:
            QTest.qWait(20)
        assert predicate(), (page.isVisible(), len(page.images), len(page.cards), page.settings.gallery_page_size,
                             tuple(getattr(page, "_gallery_page_paths", ())), page.count.text())

    navigation = window.navigation
    entry = next(navigation.item(index) for index in range(navigation.count())
                 if navigation.item(index).text() == "Ingest")
    navigation.scrollToItem(entry)
    QTest.mouseClick(navigation.viewport(), Qt.LeftButton, pos=navigation.visualItemRect(entry).center())
    page = window.ingest_page
    scan = next(button for command, button in window.command_bar._buttons
                if command.source is page.refresh_button)
    wait(lambda: scan.isVisible() and scan.isEnabled())
    QTest.mouseClick(scan, Qt.LeftButton)
    wait(lambda: page.select_page_button.isVisible() and len(page.cards) == 12)
    wait(lambda: not page.has_active_background_work() and page._state_scan_task is None
         and page._scan_task is None and window._scan_thread is None)
    wait(lambda: page.review_panel.isVisible())
    inspector_details = (page.inspect_tabs, page.editor_hint, page.inspector_actions)
    assert page.image_name.text() == "Select an incoming image"
    assert not any(widget.isVisible() for widget in inspector_details)
    first_card = next(iter(page.cards.values()))
    assert first_card.mark.isVisible() and not first_card.mark.isChecked()
    assert ", unchecked for batch actions" in first_card.accessibleName()
    window.activateWindow()
    first_card.mark.setFocus(Qt.TabFocusReason)
    qt_test_scope.app.processEvents()
    assert first_card.mark.hasFocus()
    QTest.keyClick(first_card.mark, Qt.Key_Space)
    assert page.selected == {first_card.path} and page.current_path is None
    assert page.preparation_controls.action_button.text() == "Prepare Selected (1)"
    assert ", checked for batch actions" in first_card.accessibleName()
    QTest.keyClick(first_card.mark, Qt.Key_Space)
    assert not page.selected and not first_card.mark.isChecked()
    assert page.preparation_controls.action_button.text() == "Prepare Unprepared Images (13)"
    assert first_card.mark.isVisible() and first_card.mark.hasFocus()
    assert ", unchecked for batch actions" in first_card.accessibleName()

    QTest.mouseClick(page.select_page_button, Qt.LeftButton)
    assert len(page.selected) == 12 and not page.select_page_button.isVisible()
    selection_before_paging = set(page.selected)
    window.activateWindow()
    page.next.setFocus(Qt.TabFocusReason)
    qt_test_scope.app.processEvents()
    assert qt_test_scope.app.focusWidget() is page.next
    QTest.keyClick(qt_test_scope.app.focusWidget(), Qt.Key_Space)
    assert page.page_label.text() == "Page 2 of 2"
    assert not page.select_all_button.isVisible() and not page.select_page_button.isVisible()
    assert qt_test_scope.app.focusWidget() is page.previous
    QTest.keyClick(qt_test_scope.app.focusWidget(), Qt.Key_Space)
    assert page.page_label.text() == "Page 1 of 2"
    assert qt_test_scope.app.focusWidget() is page.next
    assert page.selected == selection_before_paging

    summary = page.preparation_controls.summary
    assert page.width() >= 1050 and summary.isVisible() and summary.wordWrap()
    qt_test_scope.app.processEvents()
    assert summary.height() >= summary.heightForWidth(summary.width())
    assert page.select_all_button.isVisible()
    card = next(iter(page.cards.values()))
    wait(lambda: card.mark.isVisible() and card.mark.isChecked())
    card.mark.setFocus()
    QTest.keyClick(card.mark, Qt.Key_Space)
    wait(lambda: len(page.selected) == 11 and page.select_all_button.isVisible())
    assert not page.select_page_button.isVisible()
    QTest.mouseClick(page.select_all_button, Qt.LeftButton)
    assert len(page.selected) == 13
    assert not page.select_page_button.isVisible() and not page.select_all_button.isVisible()
    assert page.clear_selection_button.isVisible()
    assert page.current_path is None and not any(widget.isVisible() for widget in inspector_details)

    # A single unchecked image on this page needs only its checkbox.
    card.mark.setFocus()
    QTest.keyClick(card.mark, Qt.Key_Space)
    assert len(page.selected) == 12
    assert not page.select_page_button.isVisible() and not page.select_all_button.isVisible()
    QTest.keyClick(card.mark, Qt.Key_Space)
    assert len(page.selected) == 13

    card.setFocus()
    QTest.keyClick(card, Qt.Key_Space)
    wait(lambda: page.current_path == card.path and all(widget.isVisible() for widget in inspector_details))
    assert page.image_name.text() == card.path.name
    assert len(page.selected) == 13
    assert ", active image, checked for batch actions" in card.accessibleName()
    wait(lambda: page._image_inspection_task is None)
    other = next(item for item in page.cards.values() if item is not card)
    QTest.mouseClick(other.mark, Qt.LeftButton)
    checked = set(page.selected)
    assert len(checked) == 12 and other.path not in checked
    assert page.current_path == card.path
    menus = []

    def choose_inspect():
        popup = qt_test_scope.app.activePopupWidget()
        if isinstance(popup, QMenu):
            menus.extend(action.text() for action in popup.actions())
            action = next((item for item in popup.actions() if item.text() == "Inspect and Keep Selection"), None)
            if action is not None:
                QTest.mouseClick(popup, Qt.LeftButton, pos=popup.actionGeometry(action).center())
            else:
                popup.close()

    other.setFocus()
    QTimer.singleShot(100, choose_inspect)
    QTest.keyClick(other, Qt.Key_F10, Qt.ShiftModifier)
    assert "Inspect and Keep Selection" in menus
    wait(lambda: page.current_path == other.path and page._image_inspection_task is None)
    assert page.selected == checked and not other.mark.isChecked()
    assert ", active image, unchecked for batch actions" in other.accessibleName()
    QTest.keyClick(other, Qt.Key_Space)
    assert page.selected == {other.path} and other.mark.isChecked()
    other_path = card.path
    page.search.setFocus()
    QTest.keyClicks(page.search, other_path.name)
    QTest.keyClick(page.search, Qt.Key_Return)
    wait(lambda: page.current_path is None and page.review_panel.isVisible()
         and not any(widget.isVisible() for widget in inspector_details))
    assert page.image_name.text() == "Select an incoming image"
    wait(lambda: page.page_label.text() == "Page 1 of 1")
    if page.clear_selection_button.isVisible():
        QTest.mouseClick(page.clear_selection_button, Qt.LeftButton)
    assert not page.select_all_button.isVisible() and not page.select_page_button.isVisible()
    assert page.preparation_controls.action_button.text() == "Prepare Unprepared Images (1)"
    wait(lambda: not page.has_active_background_work() and page._state_scan_task is None
         and page._scan_task is None and window._scan_thread is None)
    assert window.close()


@pytest.mark.parametrize("mutate",[
    lambda d:d.__setitem__("a",2),lambda d:d.__delitem__("a"),
    lambda d:d.clear(),lambda d:d.pop("a"),lambda d:d.popitem(),
    lambda d:d.update(a=2),lambda d:d.setdefault("b",2),lambda d:d.__ior__({"a":2}),
])
def test_all_mapping_mutations_advance_revision(mutate):
    values=RevisionDict(a=1)
    mutate(values)
    assert values.revision>0
