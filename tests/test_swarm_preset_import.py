"""Synthetic pinned preset import, correction and source-change boundaries."""
from copy import deepcopy

import pytest

from core.generation_prompt_templates import PromptPreset, preview_preset_application
from core.generation_saved_work import PromptPresetCollection
from core.swarm_preset_import import PINNED_REVISION, SwarmPresetImportService


def projection(params=None):
    return {"schema_version": 1, "source_revision": PINNED_REVISION,
        "server_fingerprint": "a" * 64, "account_fingerprint": "b" * 64,
        "presets": [{"author": "synthetic-author", "title": "Quality/Portrait",
            "description": "Synthetic source", "preview_image": "Output/not-fetched.png", "is_starred": True,
            "param_map": params or {"prompt": "blue cube", "steps": "20", "cfgscale": "4.5"}}]}


def service(tmp_path, source=None):
    source = source or projection()
    calls = []
    def reader(**kwargs):
        calls.append(kwargs)
        return deepcopy(source)
    return SwarmPresetImportService(PromptPresetCollection(tmp_path), reader), source, calls


def test_source_read_requires_disclosed_consent_and_import_is_reviewed(tmp_path):
    importer, _, calls = service(tmp_path)
    with pytest.raises(ValueError, match="disclosed"):
        importer.read()
    assert calls == []
    source = importer.read(consent=True)
    row = importer.candidates(source)[0]
    review = importer.preview(source, [row["source_key"]])
    assert review["operations"][0]["before"] is None
    assert review["operations"][0]["after"]["settings"] == {"steps": 20, "cfg_scale": 4.5}
    with pytest.raises(ValueError, match="Confirm"):
        importer.apply(review)
    outcome = importer.apply(review, confirmed=True)
    assert outcome["state"] == "completed" and len(calls) == 2
    saved = importer.collection.load(outcome["outcomes"][0]["item_id"])["preset"]
    assert saved.name == "Quality/Portrait" and saved.preset_id.startswith("swarm_")
    assert saved.extra_fields["swarm_import"]["source"]["preview_image"] == "Output/not-fetched.png"


def test_same_source_after_local_correction_noops_changed_source_requires_explicit_update(tmp_path):
    importer, source, _ = service(tmp_path)
    snapshot = importer.read(consent=True); key = importer.candidates(snapshot)[0]["source_key"]
    item = importer.apply(importer.preview(snapshot, [key]), confirmed=True)["outcomes"][0]["item_id"]
    loaded = importer.collection.load(item)
    edited = PromptPreset.from_dict({**loaded["preset"].to_dict(), "name": "My friendly name", "positive_prompt": "local correction", "local_note": "keep"})
    importer.collection.apply(importer.collection.preview_save(edited, action="update", expected_digest=loaded["storage_digest"]), confirmed=True)
    repeated = importer.preview(importer.read(consent=True), [key], actions={key: "update"})
    assert repeated["operations"][0]["action"] == "keep_local"
    assert importer.apply(repeated, confirmed=True)["outcomes"][0]["state"] == "unchanged"
    source["presets"][0]["param_map"]["prompt"] = "changed source"
    fresh = importer.read(consent=True)
    assert importer.preview(fresh, [key])["operations"][0]["action"] == "keep_local"
    update = importer.preview(fresh, [key], actions={key: "update"})
    assert update["operations"][0]["after"]["name"] == "My friendly name"
    assert update["operations"][0]["after"]["local_note"] == "keep"
    importer.apply(update, confirmed=True)
    assert importer.collection.load(item)["preset"].positive_prompt == "changed source"
    copied = importer.apply(importer.preview(importer.read(consent=True), [key], actions={key: "copy"}), confirmed=True)
    assert copied["outcomes"][0]["item_id"] != item


@pytest.mark.parametrize("action", ["keep_local", "update", "copy"])
def test_explicit_action_creates_missing_destination(tmp_path, action):
    importer, _, _ = service(tmp_path)
    snapshot = importer.read(consent=True)
    key = importer.candidates(snapshot)[0]["source_key"]
    review = importer.preview(snapshot, [key], actions={key: action})
    assert review["operations"][0]["action"] == ("copy" if action == "copy" else "create")
    outcome = importer.apply(review, confirmed=True)
    assert outcome["outcomes"][0]["state"] == "saved"


@pytest.mark.parametrize("change", ["account", "source", "version"])
def test_changed_source_context_cannot_publish_review(tmp_path, change):
    importer, source, _ = service(tmp_path)
    snapshot = importer.read(consent=True); key = importer.candidates(snapshot)[0]["source_key"]
    review = importer.preview(snapshot, [key])
    if change == "account": source["account_fingerprint"] = "c" * 64
    elif change == "source": source["presets"][0]["param_map"]["prompt"] = "different"
    else: source["source_revision"] = "d" * 40
    with pytest.raises(ValueError): importer.apply(review, confirmed=True)
    assert not importer.collection.directory.exists()


def test_unsupported_fields_remain_inert_and_simple_composition_is_exact(tmp_path):
    importer, _, _ = service(tmp_path, projection({"prompt": "prefix {value} suffix", "negativeprompt": "literal",
        "steps": "25", "seed": "-1", "width": "9000", "cfgscale": "NaN", "model": "unresolved", "loras": "one,two"}))
    preset = importer.candidates(importer.read(consent=True))[0]["preset"]
    assert preset.settings == {"steps": 25}
    assert set(preset.extra_fields["import_semantics"]["held_fields"]) == {"seed", "width", "cfgscale", "model", "loras"}
    result = preview_preset_application(preset, {"positive_prompt": " exact ", "model": "kept"},
        positive_mode="compose", negative_mode="keep", setting_keys=["steps"], acknowledged_omissions=True)
    assert result["proposed_request"]["positive_prompt"] == "prefix  exact  suffix"
    assert result["proposed_request"]["model"] == "kept"


def test_duplicate_identity_and_dynamic_prompt_are_visible_holds(tmp_path):
    importer, source, _ = service(tmp_path)
    source["presets"].append(deepcopy(source["presets"][0]))
    rows = importer.candidates(importer.read(consent=True))
    assert all(row["preset"] is None and "Duplicate" in row["held"][0] for row in rows)
    source["presets"] = source["presets"][:1]
    source["presets"][0]["param_map"]["prompt"] = "{value} {value}"
    row = importer.candidates(importer.read(consent=True))[0]
    assert row["preset"] is not None and row["held"] == ["prompt"]
    with pytest.raises(ValueError):
        preview_preset_application(row["preset"], {}, positive_mode="replace", negative_mode="keep", acknowledged_omissions=True)


def test_batch_interruption_retains_completed_child_receipt(tmp_path, monkeypatch):
    importer, source, _ = service(tmp_path)
    source["presets"].append({**deepcopy(source["presets"][0]), "title": "Second"})
    snapshot = importer.read(consent=True)
    keys = [row["source_key"] for row in importer.candidates(snapshot)]
    original = importer.collection.apply
    calls = []
    def fail_second(*args, **kwargs):
        calls.append(True)
        if len(calls) == 2: raise OSError("synthetic failure")
        return original(*args, **kwargs)
    monkeypatch.setattr(importer.collection, "apply", fail_second)
    result = importer.apply(importer.preview(snapshot, keys), confirmed=True)
    assert result["state"] == "partial" and len(result["outcomes"]) == 1
    assert importer.collection.load(result["outcomes"][0]["item_id"])["preset"].name == "Quality/Portrait"


@pytest.mark.parametrize("target", ["after", "provenance", "action", "title", "copy_id"])
def test_recomputed_review_digest_does_not_authorize_changed_content(tmp_path, target):
    from core.generation_saved_work import _preset_digest
    from core.swarm_preset_import import _digest
    importer, _, _ = service(tmp_path)
    snapshot = importer.read(consent=True)
    key = importer.candidates(snapshot)[0]["source_key"]
    review = importer.preview(snapshot, [key], actions={key: "copy"} if target == "copy_id" else {})
    operation = review["operations"][0]
    if target == "after":
        operation["after"]["positive_prompt"] = "not reviewed source"
        operation["review"]["after"]["positive_prompt"] = "not reviewed source"
    elif target == "provenance":
        operation["review"]["after"]["swarm_import"]["source_digest"] = "e" * 64
    elif target == "action":
        operation["action"] = "keep_local"
    elif target == "title":
        operation["title"] = "misleading display"
    else:
        operation["review"]["item_id"] = "existing-name"
        operation["review"]["after"]["preset_id"] = "existing-name"
    operation["review"]["review_digest"] = _preset_digest({k: v for k, v in operation["review"].items() if k != "review_digest"})
    review["review_digest"] = _digest({k: v for k, v in review.items() if k != "review_digest"})
    with pytest.raises(ValueError): importer.apply(review, confirmed=True)
    assert not importer.collection.directory.exists()


@pytest.mark.parametrize("change", ["account", "source"])
def test_midbatch_source_change_stops_before_next_write(tmp_path, monkeypatch, change):
    importer, source, _ = service(tmp_path)
    source["presets"].append({**deepcopy(source["presets"][0]), "title": "Second"})
    snapshot = importer.read(consent=True)
    keys = [row["source_key"] for row in importer.candidates(snapshot)]
    original = importer.collection.apply
    calls = []
    def change_after_first(*args, **kwargs):
        result = original(*args, **kwargs)
        calls.append(True)
        if change == "account": source["account_fingerprint"] = "c" * 64
        else: source["presets"][1]["param_map"]["prompt"] = "changed"
        return result
    monkeypatch.setattr(importer.collection, "apply", change_after_first)
    outcome = importer.apply(importer.preview(snapshot, keys), confirmed=True)
    assert outcome["state"] == "partial" and len(calls) == len(outcome["outcomes"]) == 1


@pytest.mark.parametrize("text", ["__wildcard__", "(weighted)", "(weighted:1.2)", "[a:b:0.5]", "a BREAK b", "a AND b", "embedding:resource", "<wc:source>", "<preset:name>", "<setvar[x]:y>", "{value} {value}", "escaped\\text", "$&"])
def test_unqualified_prompt_grammar_is_retained_but_held(tmp_path, text):
    importer, _, _ = service(tmp_path, projection({"prompt": text, "steps": "20"}))
    row = importer.candidates(importer.read(consent=True))[0]
    assert row["preset"].positive_prompt == text and row["held"] == ["prompt"]
