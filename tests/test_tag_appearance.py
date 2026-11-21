from __future__ import annotations

import json
import hashlib
import time

import pytest

import core.tag_appearance as appearance_module
from core import (
    TagAppearanceError,
    TagAppearanceProfileStore,
    TagAppearanceResolver,
    TagAppearanceValidationError,
    contrast_ratio,
    default_tag_appearance_payload,
    new_sensitivity_rule,
    set_style_value,
    validate_tag_appearance_payload,
)


THEME = {
    "accent": "#777777",
    "border": "#8899AA",
    "background": "#FFFFFF",
    "text": "#20242A",
}


def test_resolver_layers_channels_independently_and_reports_sources(tmp_path):
    store = TagAppearanceProfileStore(tmp_path / "tag_appearance.json")
    payload = default_tag_appearance_payload()
    payload["categories"] = {
        "people": {"accent": "#112233", "background": "#F0F0F0"}
    }
    rule = new_sensitivity_rule("explicit")
    rule["style"] = {"text": "#FF0000", "border": "#445566"}
    payload["rules"] = [rule]
    payload["tags"] = {"tag.person": {"background": "#FFFFEE"}}
    store.save(payload)
    resolver = TagAppearanceResolver(store)

    resolved = resolver.resolve(
        tag_id="tag.person",
        category_id="people",
        semantic_accent="#ABCDEF",
        sensitivity="explicit",
        theme=THEME,
        theme_key="light",
    )

    assert resolved.accent.color == "#112233"
    assert resolved.accent.source == "Category preference"
    assert resolved.border.color == "#445566"
    assert resolved.border.source.startswith("Conditional rule")
    assert resolved.background.color == "#FFFFEE"
    assert resolved.background.source == "SDXL Tag override"
    assert resolved.text.color == "#FF0000"
    assert resolved.text.source.startswith("Conditional rule")


def test_rules_match_only_the_current_exact_reviewed_sensitivity(tmp_path):
    store = TagAppearanceProfileStore(tmp_path / "tag_appearance.json")
    payload = default_tag_appearance_payload()
    rule = new_sensitivity_rule("explicit")
    rule["style"] = {"text": "#FF0000"}
    payload["rules"] = [rule]
    store.save(payload)
    resolver = TagAppearanceResolver(store)

    general = resolver.resolve(
        tag_id="tag.person",
        category_id="people",
        semantic_accent="#ABCDEF",
        sensitivity="general",
        theme=THEME,
    )
    explicit = resolver.resolve(
        tag_id="tag.person",
        category_id="people",
        semantic_accent="#ABCDEF",
        sensitivity="explicit",
        theme=THEME,
    )

    assert general.text.color == THEME["text"]
    assert explicit.text.color == "#FF0000"


def test_safe_automatic_text_and_high_contrast_substitution(tmp_path):
    store = TagAppearanceProfileStore(tmp_path / "tag_appearance.json")
    payload = default_tag_appearance_payload()
    payload["tags"] = {
        "tag.person": {"background": "#111111", "text": "auto"},
        "tag.warning": {"background": "#FFFFFF", "text": "#EEEEEE"},
    }
    store.save(payload)
    resolver = TagAppearanceResolver(store)

    automatic = resolver.resolve(
        tag_id="tag.person",
        category_id="people",
        semantic_accent="#ABCDEF",
        sensitivity="",
        theme=THEME,
    )
    unsafe = resolver.resolve(
        tag_id="tag.warning",
        category_id="people",
        semantic_accent="#ABCDEF",
        sensitivity="",
        theme=THEME,
        high_contrast=True,
    )

    assert automatic.text.color == "#FFFFFF"
    assert not automatic.contrast_warning
    assert "safe automatic text" in automatic.text.source
    assert unsafe.safety_substituted
    assert unsafe.text.color == "#000000"
    assert unsafe.contrast_ratio >= 4.5
    assert contrast_ratio(unsafe.text.color, unsafe.background.color) >= 4.5


def test_profile_validation_rejects_unknown_or_duplicate_rule_conditions():
    payload = default_tag_appearance_payload()
    first = new_sensitivity_rule("explicit")
    second = new_sensitivity_rule("explicit")
    payload["rules"] = [first, second]
    with pytest.raises(TagAppearanceValidationError, match="already exists"):
        validate_tag_appearance_payload(payload)

    payload["rules"] = [{
        "id": "rule.one",
        "enabled": True,
        "condition": {"kind": "expression", "value": "anything"},
        "style": {"text": "#FF0000"},
    }]
    with pytest.raises(TagAppearanceValidationError, match="exact reviewed sensitivity"):
        validate_tag_appearance_payload(payload)


def test_verified_save_preserves_unknown_fields_and_rejects_stale_state(tmp_path):
    path = tmp_path / "tag_appearance.json"
    path.write_text(json.dumps({
        "schema_version": 1,
        "revision": 3,
        "future_top": {"keep": True},
        "categories": {"people": {"future_channel": "keep"}},
        "tags": {},
        "rules": [],
    }), encoding="utf-8")
    store = TagAppearanceProfileStore(path)
    candidate = set_style_value(
        store.snapshot(), "categories", "people", "background", "#123456"
    )
    backup = store.save(candidate, expected_revision=3)
    saved = json.loads(path.read_text(encoding="utf-8"))

    assert backup is not None
    assert saved["revision"] == 4
    assert saved["future_top"] == {"keep": True}
    assert saved["categories"]["people"]["future_channel"] == "keep"
    assert saved["categories"]["people"]["background"] == "#123456"
    assert (backup / "recovery.json").exists()

    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(TagAppearanceError, match="changed after this editor opened"):
        store.save(set_style_value(store.snapshot(), "tags", "tag.one", "text", "#000000"))


def test_failed_readback_restores_exact_prior_profile(tmp_path, monkeypatch):
    path = tmp_path / "tag_appearance.json"
    store = TagAppearanceProfileStore(path)
    first = set_style_value(
        store.snapshot(), "tags", "tag.one", "background", "#123456"
    )
    store.save(first)
    before = path.read_bytes()
    real_atomic_json = appearance_module._atomic_json

    def corrupt_profile(target, payload):
        real_atomic_json(target, payload)
        if target == path:
            target.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(appearance_module, "_atomic_json", corrupt_profile)
    candidate = set_style_value(
        store.snapshot(), "tags", "tag.one", "text", "#FFFFFF"
    )
    with pytest.raises(TagAppearanceError, match="read-back"):
        store.save(candidate)

    assert path.read_bytes() == before
    manifests = list((tmp_path / "backups" / "tag-appearance").glob("*/recovery.json"))
    assert manifests
    assert any(
        json.loads(manifest.read_text(encoding="utf-8"))["status"] == "rolled_back"
        for manifest in manifests
    )


def test_interrupted_profile_write_recovers_exact_prior_bytes(tmp_path):
    path = tmp_path / "tag_appearance.json"
    prior = default_tag_appearance_payload()
    path.write_text(json.dumps(prior, indent=2) + "\n", encoding="utf-8")
    before = path.read_bytes()
    backup = tmp_path / "backups" / "tag-appearance" / "interrupted"
    backup.mkdir(parents=True)
    (backup / path.name).write_bytes(before)
    path.write_text("{broken", encoding="utf-8")
    manifest = {
        "schema_version": 1,
        "operation": "tag_appearance_profile_write",
        "target": str(path.resolve()),
        "before": path.name,
        "before_sha256": hashlib.sha256(before).hexdigest(),
        "expected_sha256": hashlib.sha256(b"expected new profile").hexdigest(),
        "status": "prepared",
    }
    (backup / "recovery.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )

    store = TagAppearanceProfileStore(path)

    assert path.read_bytes() == before
    assert store.payload == prior
    recovered = json.loads((backup / "recovery.json").read_text(encoding="utf-8"))
    assert recovered["status"] == "rolled_back"


def test_stable_id_references_survive_renames_and_report_deletions(tmp_path):
    store = TagAppearanceProfileStore(tmp_path / "tag_appearance.json")
    payload = default_tag_appearance_payload()
    payload["categories"] = {"category.people": {"accent": "#123456"}}
    payload["tags"] = {"tag.person": {"text": "#654321"}}
    store.save(payload)

    assert store.stale_references(
        tag_ids={"tag.person"}, category_ids={"category.people"}
    ) == ()
    assert store.stale_references(
        tag_ids=set(), category_ids={"category.people"}
    ) == (("tag", "tag.person"),)


def test_profile_export_import_is_deliberate_and_verified(tmp_path):
    source = TagAppearanceProfileStore(tmp_path / "source.json")
    source.save(set_style_value(
        source.snapshot(), "tags", "tag.one", "accent", "#ABCDEF"
    ))
    exported = source.export_to(tmp_path / "exported.json")
    target = TagAppearanceProfileStore(tmp_path / "target.json")
    target.import_payload(json.loads(exported.read_text(encoding="utf-8")))

    assert target.payload["tags"]["tag.one"]["accent"] == "#ABCDEF"
    assert target.revision == 1


def test_twenty_thousand_tag_resolution_is_cached_and_bounded(tmp_path):
    store = TagAppearanceProfileStore(tmp_path / "tag_appearance.json")
    payload = default_tag_appearance_payload()
    payload["categories"] = {"people": {"background": "#F0F0F0"}}
    rule = new_sensitivity_rule("general")
    rule["style"] = {"text": "#111111"}
    payload["rules"] = [rule]
    payload["tags"] = {
        f"tag.{index}": {"accent": "#123456"}
        for index in range(0, 20_000, 997)
    }
    store.save(payload)
    resolver = TagAppearanceResolver(store, cache_limit=25_000)

    started = time.perf_counter()
    for index in range(20_000):
        resolver.resolve(
            tag_id=f"tag.{index}",
            category_id="people",
            semantic_accent="#778899",
            sensitivity="general",
            theme=THEME,
            theme_key="light",
        )
    elapsed = time.perf_counter() - started
    first = resolver.resolve(
        tag_id="tag.1",
        category_id="people",
        semantic_accent="#778899",
        sensitivity="general",
        theme=THEME,
        theme_key="light",
    )
    second = resolver.resolve(
        tag_id="tag.1",
        category_id="people",
        semantic_accent="#778899",
        sensitivity="general",
        theme=THEME,
        theme_key="light",
    )

    assert first is second
    assert len(resolver._cache) == 20_000
    assert elapsed < 2.0
