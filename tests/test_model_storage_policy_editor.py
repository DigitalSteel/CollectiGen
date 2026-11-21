import pytest

from qt_app.model_storage_policy_editor import ModelStoragePolicyEditor


def test_editor_retains_exact_bytes_unknown_fields_and_disabled_choices(qt_test_scope, tmp_path):
    editor = ModelStoragePolicyEditor()
    raw = {"schema_version": 1, "mode": "tiered", "fast_root": str(tmp_path / "fast"),
           "cache_limit_bytes": 123456789012, "minimum_free_bytes": 234567890,
           "default_policy": "keep_fast", "future": {"untouched": True},
           "resource_policies": {"sha256:" + "a" * 64: "archive_only"}}
    editor.load({"storage_policy": raw})
    assert editor.values()["cache_limit_bytes"] == raw["cache_limit_bytes"]
    assert editor.values()["minimum_free_bytes"] == raw["minimum_free_bytes"]
    editor.mode.setCurrentIndex(editor.mode.findData("single"))
    assert editor.tier_fields.isHidden()
    assert editor.values()["fast_root"] == raw["fast_root"]
    editor.mode.setCurrentIndex(editor.mode.findData("tiered"))
    assert not editor.tier_fields.isHidden()
    assert "1 individual" in editor.resource_summary.text()
    assert "future" not in editor.values()  # Merge preserves fields outside edited subset.
    editor.limit.setValue(25.5)
    assert editor.values()["cache_limit_bytes"] == int(25.5 * 2**30)


def test_family_type_policies_use_selectors_and_keep_effective_scope(qt_test_scope):
    editor = ModelStoragePolicyEditor(role_labels={"lora": "LoRA adapter"})
    editor.set_override("family_policies", "Images:SDXL", "keep_fast")
    editor.set_override("role_policies", "lora", "archive_only")
    assert editor.rows.topLevelItemCount() == 2
    row = editor.rows.topLevelItem(1)
    combo = editor.rows.itemWidget(row, 2)
    assert not combo.isEditable()
    combo.setCurrentIndex(combo.findData("on_demand"))
    assert editor.values()["role_policies"] == {"lora": "on_demand"}
    editor.rows.setCurrentItem(row)
    editor.remove_button.click()
    assert editor.values()["role_policies"] == {}
    assert editor.values()["family_policies"] == {"Images:SDXL": "keep_fast"}
    with pytest.raises(ValueError):
        editor.set_override("role_policies", "unsupported", "keep_fast")


def test_unsupported_policy_does_not_replace_editor_draft(qt_test_scope):
    editor = ModelStoragePolicyEditor()
    editor.fast_root.setText("draft")
    with pytest.raises(RuntimeError):
        editor.load({"storage_policy": {"schema_version": 99}})
    assert editor.fast_root.text() == "draft"


def test_least_used_cleanup_is_explicit_off_by_default_and_survives_reopen(qt_test_scope, tmp_path):
    from core.model_resource_registry import ModelResourceRegistry
    from core.model_storage_policy import save_policy
    registry = ModelResourceRegistry(tmp_path / "models.json")
    editor = ModelStoragePolicyEditor()
    assert editor.automatic_cleanup.currentData() == "off"
    assert "automatic_cleanup" not in editor.values()
    editor.mode.setCurrentIndex(editor.mode.findData("tiered"))
    editor.fast_root.setText(str(tmp_path / "fast")); editor.limit.setValue(20)
    editor.automatic_cleanup.setCurrentIndex(editor.automatic_cleanup.findData("least_used"))
    assert editor.values()["automatic_cleanup"] == "least_used"
    assert "Saving this choice deletes nothing" in editor.cleanup_note.text()
    save_policy(registry, editor.values(), expected_registry=registry.snapshot()[1])
    reopened = ModelStoragePolicyEditor(); reopened.load(registry.snapshot()[0]["workspace"])
    assert reopened.automatic_cleanup.currentData() == "least_used"
    reopened.automatic_cleanup.setCurrentIndex(reopened.automatic_cleanup.findData("off"))
    assert reopened.values()["automatic_cleanup"] == "off"
    assert not (tmp_path / "fast").exists()


def test_no_fixed_cap_is_advanced_and_retains_fixed_value_when_reselected(qt_test_scope, tmp_path):
    from core.model_storage_policy import load_policy
    editor = ModelStoragePolicyEditor()
    editor.mode.setCurrentIndex(editor.mode.findData("tiered"))
    editor.fast_root.setText(str(tmp_path / "fast"))
    assert editor.limit.value() == 100 and editor.reserve.value() == 20
    assert editor.advanced.isHidden()
    editor.advanced_button.click()
    assert not editor.advanced.isHidden()
    editor.no_fixed_cap.click()
    assert not editor.limit.isEnabled()
    assert "last positive limit" in editor.capacity_note.text()
    raw = {"schema_version": 2, **editor.values()}
    assert raw["cache_limit_mode"] == "unlimited"
    assert raw["cache_limit_bytes"] == 100 * 2**30
    assert load_policy({"storage_policy": raw}).cache_limit_mode == "unlimited"
    editor.load({"storage_policy": raw})
    editor.no_fixed_cap.click()
    assert editor.limit.isEnabled()
    assert "Choose a positive limit" in editor.capacity_note.text()
    assert editor.values()["cache_limit_mode"] == "fixed"
