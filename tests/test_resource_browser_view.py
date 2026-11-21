"""Pure descriptors/preferences: no filesystem, model loading or network."""
from dataclasses import replace
import json
from types import SimpleNamespace

import pytest

from core.resource_browser_view import (
    BrowserViewPreferences, folder_key, load_view_preferences, normalize_view_preferences,
    order_visible, project_rows, resource_key, update_view_preferences,
)


def descriptor(name, *, kind="models", folders=(), family="SDXL", author="", size=0):
    return SimpleNamespace(resource_kind=kind, resource_id=name, role="lora", family=family,
        display_name=name, locations=tuple(folders), favorite=False, author=author, size_bytes=size)


def test_versioned_preferences_preserve_unknown_fields_and_other_scopes():
    source = {"schema_version": 1, "future": {"keep": True}, "views": {
        "models": {"mode": "cards", "future_view": [1, 2]}, "presets": {"density": 4}, "future_scope": {"x": 7}}}
    updated = update_view_preferences(source, "models", {"mode": "details", "density": 1})
    assert updated["future"] == source["future"]
    assert updated["views"]["presets"] == source["views"]["presets"]
    assert updated["views"]["future_scope"] == source["views"]["future_scope"]
    assert updated["views"]["models"]["future_view"] == [1, 2]
    assert source["views"]["models"]["mode"] == "cards"
    assert load_view_preferences(updated).mode == "details"
    assert load_view_preferences({}) == BrowserViewPreferences()


def test_management_view_roundtrip_is_independent_of_selector_and_presets():
    source = {"schema_version": 1, "future": {"keep": True}, "views": {
        "models": {"mode": "list", "density": 1},
        "presets": {"mode": "thumbnails", "density": 4},
        "models_management": {"mode": "cards", "future_view": "retained"}}}
    updated = update_view_preferences(source, "models_management", {"mode": "details", "density": 3})
    reopened = json.loads(json.dumps(updated))
    assert load_view_preferences(reopened, "models_management").mode == "details"
    assert load_view_preferences(reopened, "models_management").density == 3
    assert reopened["views"]["models"] == source["views"]["models"]
    assert reopened["views"]["presets"] == source["views"]["presets"]
    assert reopened["views"]["models_management"]["future_view"] == "retained"
    assert reopened["future"] == source["future"]
    assert source["views"]["models_management"]["mode"] == "cards"
    selected = update_view_preferences(reopened, "models", {"mode": "cards"})
    assert selected["views"]["models_management"] == reopened["views"]["models_management"]


@pytest.mark.parametrize("explicit", [False, True])
def test_management_preference_scope_does_not_create_a_resource_namespace(explicit):
    row = descriptor("model-id", kind="models" if explicit else "models_management")
    if explicit:
        row.browser_key = ("models_management", "model-id")
    with pytest.raises(ValueError, match="namespace"):
        resource_key(row)


@pytest.mark.parametrize("saved", [None, [], {"schema_version": 2}, {"schema_version": True},
    {"schema_version": 1, "views": []}, {"schema_version": 1, "views": {"models": {"mode": "future"}}}])
def test_future_or_malformed_preferences_hold_instead_of_silent_rewrite(saved):
    with pytest.raises(ValueError): load_view_preferences(saved)
    with pytest.raises(ValueError): update_view_preferences(saved, "models", {"mode": "cards"})


@pytest.mark.parametrize("changes", [{"density": True}, {"density": 6}, {"max_depth": -1},
    {"reverse": 1}, {"include_descendants": "yes"}, {"sort_key": "execution_frequency"}])
def test_normalization_rejects_ambiguous_preferences(changes):
    with pytest.raises(ValueError): normalize_view_preferences(changes)


def test_preference_updates_cannot_store_search_paths_or_prompts():
    with pytest.raises(ValueError): update_view_preferences({}, "models", {"search": "private query"})
    with pytest.raises(ValueError): update_view_preferences({}, "unknown", {})


def test_folder_projection_has_exact_boundaries_depth_and_no_duplicate_rows():
    values = (descriptor("A", folders=(r"C:\Models\a.safetensors", r"C:\Models\sub\a.safetensors")),
        descriptor("B", folders=(r"C:\Models\sub\deep\b.safetensors",)),
        descriptor("C", folders=(r"C:\Models2\c.safetensors",)))
    views = project_rows(values)
    prefs = BrowserViewPreferences()
    assert order_visible(views, prefs, folder=folder_key(r"C:\Models")) == tuple(resource_key(row) for row in values[:2])
    assert order_visible(views, replace(prefs, max_depth=1), folder=folder_key(r"C:\Models")) == (resource_key(values[0]),)
    assert order_visible(views, replace(prefs, include_descendants=False), folder=folder_key(r"C:\Models")) == (resource_key(values[0]),)


def test_sort_reverse_query_and_missing_metadata_are_deterministic():
    values = (descriptor("Zebra", author="A", size=8), descriptor("Alpha", author="B", size=4))
    views = project_rows(values)
    prefs = BrowserViewPreferences(sort_key="name")
    assert order_visible(views, prefs) == (resource_key(values[1]), resource_key(values[0]))
    assert order_visible(views, replace(prefs, reverse=True)) == tuple(resource_key(row) for row in values)
    assert order_visible(views, replace(prefs, sort_key="size")) == tuple(resource_key(row) for row in values)
    assert order_visible(views, prefs, query="zebra") == (resource_key(values[0]),)
    assert views[0].version == "" and views[0].storage_state == "Unknown"


def test_model_and_preset_namespaces_never_share_selection_identity():
    model = descriptor("same-id")
    preset = descriptor("same-id", kind="presets")
    assert project_rows((model, preset))[0].key != project_rows((model, preset))[1].key
    preset.browser_key = ("presets", "training", "same-id", "revision-1")
    preset.browser_folders = ("Training/Characters",)
    views = project_rows((preset,))
    assert order_visible(views, BrowserViewPreferences(), folder="Training") == (preset.browser_key,)
    preset.browser_key = ("unqualified", "same-id")
    with pytest.raises(ValueError, match="namespace"): project_rows((preset,))


def test_row_projection_holds_ambiguous_identity_and_oversized_scope():
    row = descriptor("same")
    with pytest.raises(ValueError, match="distinct"): project_rows((row, row))
    with pytest.raises(ValueError, match="20,000"): project_rows(descriptor(str(i)) for i in range(20001))
    row.locations = tuple(f"C:/model/{i}/file" for i in range(257))
    with pytest.raises(ValueError, match="bounded"): project_rows((row,))


@pytest.mark.parametrize("name, expected", [("Portrait/Studio/Soft", r"Portrait\Studio"),
    (" Landscape / Bright ", "Landscape"), ("Plain", "Ungrouped"),
    ("../Unsafe", "Ungrouped"), ("C:/path/title", "Ungrouped"),
    ("A//Title", "Ungrouped"), (r"A\B/Title", "Ungrouped")])
def test_preset_groups_are_logical_names_not_paths(name, expected):
    from core.resource_browser_view import preset_name_group
    assert preset_name_group(name) == expected


def test_navigation_visibility_is_boolean_and_bounded_preview_is_searchable():
    with pytest.raises(ValueError): normalize_view_preferences({"navigation_visible": 1})
    assert not load_view_preferences(update_view_preferences({}, "presets", {"navigation_visible": False}), "presets").navigation_visible
    value = descriptor("Portrait", kind="presets")
    value.search_text = "soft window light Steps: 24"
    assert order_visible(project_rows((value,)), BrowserViewPreferences(), query="WINDOW") == (resource_key(value),)
