"""Synthetic shared preset views: exact selection, bounded paging and preferences."""
from copy import deepcopy

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from core.generation_prompt_templates import PromptPreset
from core.resource_browser_view import update_view_preferences
from qt_app.prompt_preset_browser import PromptPresetBrowser, draft_preset_descriptor


def presets(count=3, *, prefix="Portrait/Studio"):
    return tuple(draft_preset_descriptor(PromptPreset.from_dict({"schema_version": 1,
        "preset_id": f"p{i:03}", "name": f"{prefix}/Choice {i:03}",
        "positive_prompt": f"soft light {i:03} <wildcard:unresolved>",
        "negative_prompt": "", "settings": {"steps": 24}})) for i in range(count))


class Settings:
    def __init__(self, saved=None, fail=False):
        self.resource_browser_views = deepcopy(saved or {})
        self.fail = fail
        self.calls = []

    def update_resource_browser_view(self, key, changes, *, expected, **kwargs):
        self.calls.append((key, changes, expected, kwargs))
        if self.fail: raise ValueError("Settings changed in another window")
        assert expected == self.resource_browser_views
        self.resource_browser_views = update_view_preferences(expected, key, changes)
        return self.resource_browser_views


def test_four_modes_density_keyboard_activation_keep_exact_preset(qt_test_scope):
    widget = PromptPresetBrowser(); widget.resize(1200, 780); qt_test_scope.show(widget)
    rows = presets(); widget.set_rows(rows)
    opened = []; widget.openRequested.connect(lambda: opened.append(widget.selected_descriptor()))
    widget.browser.cards.setCurrentRow(0); widget.browser.cards.setFocus()
    QTest.keyClick(widget.browser.cards, Qt.Key_Right)
    assert widget.selected_descriptor() == rows[1] and not opened
    for mode in ("thumbnails", "list", "details", "cards"):
        widget.browser.view_mode.setCurrentIndex(widget.browser.view_mode.findData(mode))
        assert widget.selected_descriptor() == rows[1]
        assert widget.browser.cards.currentItem().data(Qt.UserRole) == rows[1]
    for density in (0, 5):
        widget.browser.density.setCurrentIndex(density)
        assert widget.selected_descriptor() == rows[1]
    QTest.keyClick(widget.browser.cards, Qt.Key_Return)
    assert opened == [rows[1]]
    assert "&lt;wildcard:unresolved&gt;" in widget.browser.cards.currentItem().toolTip()


def test_local_paging_search_and_reordering_restore_selection(qt_test_scope):
    widget = PromptPresetBrowser(); qt_test_scope.show(widget)
    rows = presets(105); widget.set_rows(rows)
    assert widget.table.topLevelItemCount() == 100 and widget.next_button.isEnabled()
    widget.next_button.click()
    assert widget.table.topLevelItemCount() == 5 and widget.previous_button.isEnabled()
    widget.browser.cards.setCurrentRow(2)
    assert widget.selected_descriptor() == rows[102]
    widget.search.setText("no match")
    assert widget.selected_descriptor() is None and widget.table.topLevelItemCount() == 0
    widget.search.clear()
    assert widget.selected_descriptor() == rows[102]
    widget.browser.reverse.setChecked(True)
    assert widget.selected_descriptor() == rows[102]
    widget.search.setText("soft light 005")
    assert widget.table.topLevelItemCount() == 1
    assert widget.table.topLevelItem(0).data(0, Qt.UserRole) == rows[5]
    assert "105 total" in widget.browser.summary.text()


def test_logical_group_ancestors_breadcrumb_and_collapsed_navigation(qt_test_scope):
    widget = PromptPresetBrowser(); qt_test_scope.show(widget); widget.set_rows(presets())
    browser = widget.browser
    assert browser._folder_items["portrait"].text(0) == "Portrait (3)"
    assert browser._folder_items[r"portrait\studio"].text(0) == "Studio (3)"
    browser.folders.setCurrentItem(browser._folder_items["portrait"])
    browser.descendants.setChecked(False)
    assert widget.table.topLevelItemCount() == 0
    browser.descendants.setChecked(True)
    browser.folders.setCurrentItem(browser._folder_items[r"portrait\studio"])
    browser.up.click(); assert browser._folder == "portrait"
    browser.navigation_toggle.click()
    assert browser.folders.isHidden() and widget.table.topLevelItemCount() == 3
    browser.breadcrumbs.setCurrentIndex(0)
    assert browser._folder == ""


def test_preferences_save_only_preset_presentation_and_restore(qt_test_scope):
    original = {"schema_version": 1, "future": "kept", "views": {"models": {"mode": "list"}}}
    settings = Settings(original)
    widget = PromptPresetBrowser(settings=settings, settings_path="synthetic-settings.json")
    widget.browser.view_mode.setCurrentIndex(widget.browser.view_mode.findData("details"))
    widget.browser.density.setCurrentIndex(5); widget.browser.navigation_toggle.click()
    widget.search.setText("never persisted")
    assert settings.resource_browser_views["views"]["models"] == original["views"]["models"]
    assert settings.resource_browser_views["future"] == "kept"
    assert "never persisted" not in str(settings.calls)
    assert all(call[0] == "presets" and call[3] == {"path": "synthetic-settings.json"} for call in settings.calls)
    reopened = PromptPresetBrowser(settings=settings)
    assert reopened.browser.view_mode.currentData() == "details"
    assert reopened.browser.density.currentData() == 5 and reopened.browser.folders.isHidden()


def test_stale_or_future_preferences_preserve_saved_data_and_window_usability(qt_test_scope):
    for settings in (Settings(fail=True), Settings({"schema_version": 99, "future": "preserved"})):
        before = deepcopy(settings.resource_browser_views)
        widget = PromptPresetBrowser(settings=settings); widget.set_rows(presets())
        widget.browser.view_mode.setCurrentIndex(widget.browser.view_mode.findData("list"))
        widget.browser.density.setCurrentIndex(5)
        assert settings.resource_browser_views == before
        assert widget.notice.text() and len(settings.calls) <= 1
        widget.select_resource("p001")
        assert widget.selected_descriptor().preset_id == "p001"


def test_real_preference_transaction_keeps_other_settings_and_reopens(qt_test_scope, tmp_path):
    from core.settings import AppSettings
    path = tmp_path / "settings.json"
    settings = AppSettings(); settings.save(path)
    widget = PromptPresetBrowser(settings=settings, settings_path=path)
    other = AppSettings.load(path); other.show_tooltips = False; other.save(path)
    widget.browser.view_mode.setCurrentIndex(widget.browser.view_mode.findData("details"))
    restored = AppSettings.load(path)
    assert not restored.show_tooltips
    assert restored.resource_browser_views["views"]["presets"]["mode"] == "details"
    reopened = PromptPresetBrowser(settings=restored, settings_path=path)
    assert reopened.browser.view_mode.currentData() == "details"


def test_collection_scope_keeps_external_paging_and_search_explicit(qt_test_scope):
    widget = PromptPresetBrowser(scope="collection"); widget.set_rows(presets(), page_number=2, has_previous=True, has_next=True)
    page_events = []; searches = []
    widget.pageRequested.connect(page_events.append); widget.searchRequested.connect(searches.append)
    assert "3 loaded" in widget.browser.summary.text() and "this page" in widget.browser.summary.text()
    widget.next_button.click(); assert page_events == [1]
    widget.search.setText("pending")
    assert widget.table.topLevelItemCount() == 3 and not widget.next_button.isEnabled()
    assert searches == []
    widget.search_button.click(); assert searches == ["pending"]
    widget.set_busy(True)
    assert not widget.browser.view_mode.isEnabled() and not widget.search_button.isEnabled()
    widget.set_busy(False)
    assert "Collection page 2" in widget.browser.summary.text()


def test_hostile_markup_stays_literal_in_cards_details_and_logical_groups(qt_test_scope):
    from PySide6.QtGui import QTextDocument

    class NoResourceDocument(QTextDocument):
        def loadResource(self, kind, url):
            raise AssertionError("A plain tooltip must never request an image or other resource")

    name = '<img src=preview.png>/Choice <b>name'
    prompt = '<img src="file:///synthetic-never-read.png"><b>literal</b> & words'
    row = draft_preset_descriptor(PromptPreset("hostile", name, prompt, ""))
    widget = PromptPresetBrowser(); widget.set_rows((row,))
    card = widget.browser.cards.item(0); details = widget.table.topLevelItem(0)
    assert card.text() == name and details.text(0) == name and details.text(1) == prompt
    group = widget.browser._folder_items["<img src=preview.png>"]
    assert group.text(0) == "<img src=preview.png> (1)"
    for tooltip, literal in ((card.toolTip(), prompt), (details.toolTip(0), name),
                             (details.toolTip(1), prompt), (group.toolTip(0), "<img src=preview.png>")):
        assert "<img" not in tooltip and "&lt;img" in tooltip
        document = NoResourceDocument(); document.setHtml(tooltip)
        assert literal in document.toPlainText().replace("\u200b", "")
        assert "\ufffc" not in document.toPlainText()
