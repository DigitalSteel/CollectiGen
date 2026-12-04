"""Synthetic presentation checks for the registry-only resource browser."""
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem

from qt_app.model_resource_browser import ModelResourceBrowser, _card_state_line


pytestmark = pytest.mark.usefixtures("qt_test_scope")


def row(name, role="checkpoint", family="SDXL", locations=(), *, favorite=False, recent=""):
    return SimpleNamespace(
        resource_id=f"id:{name}", role=role, family=family, display_name=name,
        locations=tuple(locations), favorite=favorite, last_used_at=recent,
        cached_status="stored" if locations else "no_location",
    )


def fill_table(browser, rows):
    browser.begin_update()
    browser.table.clear()
    for value in rows:
        item = QTreeWidgetItem((value.display_name,))
        item.setData(0, Qt.UserRole, value)
        browser.table.addTopLevelItem(item)
    browser.show_page(rows)


def test_artwork_views_share_selection_and_protected_icons(qt_test_scope):
    from PySide6.QtGui import QPixmap, QColor
    class Loader:
        protected = True
        def set_rows(self, rows): self.rows = tuple(rows)
        def display_pixmap(self, key):
            if self.protected: return QPixmap()
            image = QPixmap(24, 24); image.fill(QColor("red")); return image
        def label(self, key): return "Protected artwork" if self.protected else "Local artwork"
    browser = ModelResourceBrowser(QTreeWidget()); qt_test_scope.show(browser)
    loader = Loader(); browser.artwork_loader = loader; browser.delegate.artwork_loader = loader
    values = (row("Artwork", locations=(r"D:\Models\model.safetensors",)),)
    browser.set_rows(values); fill_table(browser, values); browser.cards.setCurrentRow(0)
    for mode in ("cards", "thumbnails", "list", "details"):
        browser.view_mode.setCurrentIndex(browser.view_mode.findData(mode)); browser.refresh_artwork()
        assert browser.table.currentItem().data(0, Qt.UserRole) is values[0]
        assert browser.table.currentItem().icon(1).isNull()
    loader.protected = False; browser.refresh_artwork()
    assert not browser.table.currentItem().icon(1).isNull()
    assert browser.delegate.sizeHint(None, None).height() >= 300 or browser.delegate.mode == "thumbnails"


def test_management_adapter_preserves_string_table_authority(qt_test_scope):
    values = (row("One", locations=(r"D:\Models\one.safetensors",)), row("Two", role="lora"))
    for value in values: value.browser_key = ("models", value.resource_id)
    by_id = {value.resource_id: value for value in values}
    table = QTreeWidget(); table.setHeaderLabels(["Model", "Family", "Locations"])
    browser = ModelResourceBrowser(table, table_value_to_row=by_id.get, name_column=0, compact_columns=(0,))
    qt_test_scope.show(browser); browser.set_rows(values)
    browser.begin_update()
    for value in values:
        item = QTreeWidgetItem((value.display_name, value.family, "1")); item.setData(0, Qt.UserRole, value.resource_id)
        table.addTopLevelItem(item)
    browser.show_page(values); browser.cards.setCurrentRow(1)
    assert table.currentItem().data(0, Qt.UserRole) == values[1].resource_id
    table.setCurrentItem(table.topLevelItem(0))
    assert browser.cards.currentItem().data(Qt.UserRole) is values[0]
    browser.view_mode.setCurrentIndex(browser.view_mode.findData("list"))
    assert not table.isColumnHidden(0) and table.isColumnHidden(1)
    assert isinstance(table.currentItem().data(0, Qt.UserRole), str)


def folder_item(tree, key):
    pending = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
    while pending:
        item = pending.pop()
        if item.data(0, Qt.UserRole) == key:
            return item
        pending.extend(item.child(i) for i in range(item.childCount()))
    raise AssertionError(f"Missing synthetic folder {key}")


def test_folder_filter_is_lexical_recursive_and_deduplicated(qt_test_scope):
    browser = ModelResourceBrowser(QTreeWidget())
    qt_test_scope.show(browser)
    a = row("A", locations=(r"C:\Models\a.safetensors", r"C:\Models\sub\a.safetensors"))
    b = row("B", role="lora", locations=(r"C:\Models\sub\b.safetensors",))
    c = row("C", role="vae", locations=(r"C:\Models2\c.safetensors",))
    browser.set_rows((a, b, c))
    models = folder_item(browser.folders, r"c:\models")
    assert models.text(0).endswith("(2)")
    browser.folders.setCurrentItem(models)
    assert browser.visible_rows() == (a, b)
    browser.folders.setCurrentItem(folder_item(browser.folders, r"c:\models\sub"))
    assert browser.visible_rows() == (a, b)
    browser.reset_filters()
    assert browser.visible_rows() == (a, b, c)


def test_focused_picker_chrome_preserves_folder_scope_and_view_preferences(qt_test_scope):
    browser = ModelResourceBrowser(QTreeWidget())
    qt_test_scope.show(browser)
    a = row("A", locations=(r"C:\Models\a.safetensors",))
    b = row("B", locations=(r"C:\Other\b.safetensors",))
    browser.set_rows((a, b))
    browser.folders.setCurrentItem(folder_item(browser.folders, r"c:\models"))
    before = browser._preferences()
    assert browser.visible_rows() == (a,)
    browser.set_picker_chrome_visible(False)
    assert not browser.presentation_controls.isVisible()
    assert not browser.folder_navigation.isVisible()
    assert not browser.folders.isVisible()
    assert browser.active_folder_scope()[0] == r"c:\models"
    assert browser.visible_rows() == (a,)
    assert browser._preferences() == before
    browser.set_picker_chrome_visible(True)
    assert browser.presentation_controls.isVisible()
    assert browser.folder_navigation.isVisible()
    assert browser.folders.isVisible()
    browser.clear_folder_scope()
    assert browser.visible_rows() == (a, b)


def test_cards_and_list_share_exact_selection_and_bound_render(qt_test_scope):
    browser = ModelResourceBrowser(QTreeWidget())
    qt_test_scope.show(browser)
    values = tuple(row(f"Resource {i:03}", role="lora", family="Flux",
                       locations=(rf"D:\Models\{i:03}.safetensors",)) for i in range(105))
    browser.set_rows(values)
    fill_table(browser, values[:100])
    assert browser.cards.count() == 100
    browser.cards.setCurrentRow(3)
    assert browser.table.currentItem().data(0, Qt.UserRole) is values[3]
    browser.view_mode.setCurrentIndex(browser.view_mode.findData("list"))
    assert browser.stack.currentWidget() is browser.table
    browser.table.setCurrentItem(browser.table.topLevelItem(6))
    browser.view_mode.setCurrentIndex(browser.view_mode.findData("cards"))
    assert browser.cards.currentItem().data(Qt.UserRole) is values[6]
    fill_table(browser, values[:100])
    assert browser.table.currentItem().data(0, Qt.UserRole) is values[6]
    assert browser.cards.currentItem().data(Qt.UserRole) is values[6]


def test_close_cancels_pending_selection_scroll(qt_test_scope, monkeypatch):
    browser = ModelResourceBrowser(QTreeWidget()); qt_test_scope.show(browser)
    values = (row("Selected model"),)
    browser.set_rows(values); fill_table(browser, values); browser.cards.setCurrentRow(0)
    qt_test_scope.settle()
    calls = []
    monkeypatch.setattr(browser.cards, "scrollToItem", lambda *_: calls.append(True))
    browser._restore_scroll(None)
    browser.close_artwork(); browser.hide(); qt_test_scope.settle()
    assert calls == []


def test_paging_after_selected_card_layout_keeps_current_identity_valid(qt_test_scope):
    browser = ModelResourceBrowser(QTreeWidget()); qt_test_scope.show(browser, size=(1200, 940))
    values = tuple(row(f"Paged {index:03}") for index in range(103))
    browser.set_rows(values)
    for cycle in range(20):
        fill_table(browser, values[:100]); browser.cards.setCurrentRow(97)
        browser.cards.scrollToItem(browser.cards.currentItem())
        browser.density.setCurrentIndex(cycle % browser.density.count())
        browser.view_mode.setCurrentIndex(browser.view_mode.findData("thumbnails" if cycle % 2 else "cards"))
        # A second page replaces a selected row while view layout/scroll work is queued.
        fill_table(browser, values[100:]); browser.cards.setCurrentRow(2)
        assert browser.table.currentItem().data(0, Qt.UserRole) is values[102]
        fill_table(browser, ()); qt_test_scope.settle()
        assert browser.cards.count() == 0 and browser.cards.currentItem() is None
        fill_table(browser, values[:100]); browser.cards.setCurrentRow(0); qt_test_scope.settle()
        assert browser.table.currentItem().data(0, Qt.UserRole) is values[0]


def test_contextual_card_retains_exact_identity_and_shows_qualified_state(qt_test_scope):
    browser = ModelResourceBrowser(QTreeWidget(), contextual=True)
    qt_test_scope.show(browser)
    value = row("Compatible LoRA", role="lora", locations=(r"D:\Models\lora.safetensors",))
    value.context_compatibility = "compatible"
    value.context_evidence = "tested_adapter"
    browser.set_rows((value,))
    fill_table(browser, (value,))
    assert "compatible" in browser.cards.item(0).toolTip().casefold()
    assert browser.cards.item(0).data(Qt.UserRole) is value


def test_contextual_unknown_is_visible_in_card_tooltip_and_accessibility(qt_test_scope):
    browser = ModelResourceBrowser(QTreeWidget(), contextual=True)
    qt_test_scope.show(browser)
    value = row("Unassessed LoRA", role="lora", locations=(r"D:\Models\unknown.safetensors",))
    value.context_compatibility = "unknown"
    value.context_evidence = ""
    browser.set_rows((value,))
    fill_table(browser, (value,))
    item = browser.cards.item(0)
    assert "Compatibility unknown" in item.toolTip()
    assert "Compatibility unknown" in item.data(Qt.AccessibleTextRole)
    assert _card_state_line(value, True).startswith("Compatibility unknown")
    assert "Compatible" not in item.toolTip()


def test_sort_and_busy_controls_are_metadata_only(qt_test_scope):
    browser = ModelResourceBrowser(QTreeWidget())
    qt_test_scope.show(browser)
    a = row("Zeta", family="A", recent="2025-01-01")
    b = row("Alpha", family="Z", recent="2026-01-01")
    browser.set_rows((a, b))
    browser.sort_order.setCurrentIndex(browser.sort_order.findData("name"))
    assert browser.visible_rows() == (b, a)
    browser.sort_order.setCurrentIndex(browser.sort_order.findData("family"))
    assert browser.visible_rows() == (a, b)
    browser.sort_order.setCurrentIndex(browser.sort_order.findData("recent"))
    assert browser.visible_rows() == (b, a)
    browser.set_busy(True)
    assert not browser.cards.isEnabled() and not browser.folders.isEnabled()
    browser.set_busy(False)
    assert browser.cards.isEnabled() and browser.folders.isEnabled()


def test_missing_location_card_keyboard_choice_and_sort_keep_identity(qt_test_scope):
    browser = ModelResourceBrowser(QTreeWidget())
    browser.resize(1100, 780)
    qt_test_scope.show(browser)
    missing = row("Zeta", role="vae")
    stored = row("Alpha", role="lora", locations=(r"D:\Models\alpha.safetensors",))
    browser.set_rows((missing, stored))
    fill_table(browser, browser.visible_rows())
    assert browser.cards.count() == 2
    assert browser.cards.item(0).data(Qt.AccessibleTextRole).endswith("no_location")
    browser.cards.setFocus()
    browser.cards.setCurrentRow(0)
    assert browser.table.currentItem().data(0, Qt.UserRole) is missing
    QTest.keyClick(browser.cards, Qt.Key_Right)
    assert browser.cards.currentItem().data(Qt.UserRole) is stored
    assert browser.table.currentItem().data(0, Qt.UserRole) is stored
    browser.sort_order.setCurrentIndex(browser.sort_order.findData("name"))
    fill_table(browser, browser.visible_rows())
    assert browser.cards.currentItem().data(Qt.UserRole) is stored
    assert browser.table.currentItem().data(0, Qt.UserRole) is stored


def test_all_views_density_and_scroll_preserve_exact_declaration(qt_test_scope):
    table = QTreeWidget(); table.setColumnCount(5)
    browser = ModelResourceBrowser(table); browser.resize(1100, 780)
    qt_test_scope.show(browser)
    values = tuple(row(f"Choice {i:03}") for i in range(100))
    browser.set_rows(values); fill_table(browser, values)
    browser.cards.setCurrentRow(42)
    QTest.qWait(30)
    offset = browser.cards.verticalScrollBar().value()
    changes = []; browser.preference_changed.connect(changes.append)
    for mode in ("thumbnails", "list", "details", "cards"):
        browser.view_mode.setCurrentIndex(browser.view_mode.findData(mode)); QTest.qWait(10)
        assert table.currentItem().data(0, Qt.UserRole) is values[42]
        assert browser.cards.currentItem().data(Qt.UserRole) is values[42]
        if mode in ("list", "details"):
            assert table.isColumnHidden(4) == (mode == "list")
    assert browser.cards.verticalScrollBar().value() == offset
    for size in (0, 5, 2):
        browser.density.setCurrentIndex(size); QTest.qWait(10)
        assert table.currentItem().data(0, Qt.UserRole) is values[42]
    assert set(changes[-1]) == {"mode", "density", "sort_key", "reverse", "include_descendants", "max_depth", "navigation_visible"}


def test_folder_depth_breadcrumbs_reverse_and_reset(qt_test_scope):
    browser = ModelResourceBrowser(QTreeWidget()); qt_test_scope.show(browser)
    values = (row("Root", locations=(r"D:\Models\root.bin",)),
              row("Child", locations=(r"D:\Models\child\child.bin",)),
              row("Deep", locations=(r"D:\Models\child\deep\deep.bin",)))
    browser.set_rows(values)
    browser.folders.setCurrentItem(folder_item(browser.folders, r"d:\models"))
    browser.depth.setCurrentIndex(browser.depth.findData(1))
    assert browser.visible_rows() == values[:2]
    browser.descendants.setChecked(False)
    assert browser.visible_rows() == values[:1] and not browser.depth.isEnabled()
    browser.descendants.setChecked(True)
    browser.folders.setCurrentItem(folder_item(browser.folders, r"d:\models\child\deep"))
    browser.up.click()
    assert browser._folder == r"d:\models\child"
    browser.breadcrumbs.setCurrentIndex(0)
    browser.reverse.setChecked(True)
    assert browser.visible_rows() == tuple(reversed(values))
    browser.reset_filters()
    assert browser.visible_rows() == values and browser.depth.isEnabled()
    assert "3 matching" in browser.summary.text()


def test_folder_tree_limit_retains_rows_and_explains_narrowing(qt_test_scope):
    browser = ModelResourceBrowser(QTreeWidget()); qt_test_scope.show(browser)
    values = tuple(row(str(i), locations=(rf"D:\Models\folder{i}\file.bin",)) for i in range(10001))
    browser.set_rows(values)
    assert browser.visible_rows() == values
    assert browser.folders.topLevelItemCount() == 1
    assert "narrow the search" in browser.summary.text()


def test_preset_categories_use_the_same_browser_without_file_locations(qt_test_scope):
    browser = ModelResourceBrowser(QTreeWidget()); qt_test_scope.show(browser)
    training = row("Character training", role="preset", family="SDXL")
    generation = row("Portrait generation", role="preset", family="Flux")
    for value, category in ((training, "Training/Characters"), (generation, "Generation/Portraits")):
        value.resource_kind = "presets"; value.browser_folders = (category,)
        value.browser_key = ("presets", category, value.resource_id, "revision-1")
    browser.set_rows((training, generation)); fill_table(browser, browser.visible_rows())
    browser.folders.setCurrentItem(folder_item(browser.folders, "training"))
    assert browser.visible_rows() == (training,)
    assert _card_state_line(training, False) == "Saved preset · review before applying"


def test_reordered_selection_remains_visible_after_page_layout(qt_test_scope):
    browser = ModelResourceBrowser(QTreeWidget()); browser.resize(1100, 780)
    qt_test_scope.show(browser)
    values = tuple(row(f"Resource {i:03}") for i in range(100))
    browser.set_rows(values); fill_table(browser, values)
    browser.cards.setCurrentRow(2)
    fill_table(browser, tuple(reversed(values))); QTest.qWait(20)
    current = browser.cards.currentItem()
    assert current.data(Qt.UserRole) is values[2]
    assert browser.cards.viewport().rect().intersects(browser.cards.visualItemRect(current))
