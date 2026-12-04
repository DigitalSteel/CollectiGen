"""Synthetic, fixed-directory saved-work browsing and explicit transfer."""
import json
from pathlib import Path

import pytest

from core.generation_experiments import build_experiment, save_experiment
from core.generation_planning import GenerationPlan, GenerationPlanStaleError, load_plan, save_plan
from core.generation_recipes import load_recipe, make_manual_recipe, make_recipe, preview_recipe, save_recipe
from core.generation_saved_work import (export_draft_copy, export_selected_saved_work,
    export_reviewed_setup, review_setup_export,
    import_selected_saved_work, list_recent_saved_work, new_draft_path,
    read_recipe_import_evidence, save_named_recipe)


@pytest.mark.parametrize("bad_bytes", [b"{", b"\xff"], ids=["invalid-json", "invalid-encoding"])
@pytest.mark.parametrize("kind", ["drafts", "groups", "prompt_presets"])
def test_saved_work_import_gives_recovery_for_unreadable_transfers(tmp_path, kind, bad_bytes):
    transfer = tmp_path / "transfer.json"
    transfer.write_bytes(bad_bytes)
    workspace = tmp_path / "manager"

    with pytest.raises(ValueError, match="Choose another CollectiGen file or export it again"):
        import_selected_saved_work(workspace, kind, transfer)

    assert not workspace.exists()
    assert transfer.read_bytes() == bad_bytes


def test_saved_work_import_recovers_from_parser_recursion_limit(tmp_path, monkeypatch):
    from core import generation_saved_work

    transfer = tmp_path / "transfer.json"
    transfer.write_bytes(b"{}")
    workspace = tmp_path / "manager"

    def parser_limit(*_args):
        raise RecursionError("JSON nesting exceeds the parser limit")

    monkeypatch.setattr(generation_saved_work, "_load", parser_limit)
    with pytest.raises(ValueError, match="Choose another CollectiGen file or export it again"):
        import_selected_saved_work(workspace, "recipes", transfer)

    assert not workspace.exists()
    assert transfer.read_bytes() == b"{}"


@pytest.mark.parametrize("bad_bytes", [b"{", b"\xff"], ids=["invalid-json", "invalid-encoding"])
def test_setup_import_refuses_unreadable_file_without_changing_saved_work(tmp_path, bad_bytes):
    storage = tmp_path / "manager"
    recipe = make_manual_recipe("Existing setup", [], settings={"steps": 24})
    saved = save_named_recipe(storage, recipe)
    original = saved.read_bytes()
    transfer = tmp_path / "transfer.json"
    transfer.write_bytes(bad_bytes)

    with pytest.raises(ValueError, match="Choose another CollectiGen file or export it again"):
        import_selected_saved_work(storage, "recipes", transfer)

    assert list(saved.parent.iterdir()) == [saved]
    assert saved.read_bytes() == original
    assert transfer.read_bytes() == bad_bytes

    transfer.write_bytes(original)
    imported = Path(import_selected_saved_work(storage, "recipes", transfer))
    assert imported != saved
    assert load_recipe(imported) == load_recipe(saved)


@pytest.mark.parametrize("format", ["collectigen", "swarmui"])
def test_setup_export_rejects_non_boolean_prompt_choice(tmp_path, format):
    recipe = make_manual_recipe("Private setup", [{"kind": "other", "text": "synthetic prompt"}],
                                settings={"steps": 24})
    source = save_named_recipe(tmp_path, recipe)
    review = review_setup_export(tmp_path, source)
    destination = tmp_path / "exported.json"
    with pytest.raises(ValueError, match="explicitly whether to include prompt text"):
        export_reviewed_setup(tmp_path, source, destination, review,
                              format=format, include_prompts="false")
    assert not destination.exists()


def test_setup_export_review_refuses_stale_browser_selection(tmp_path):
    recipe = make_manual_recipe("Reviewed settings", [], settings={"steps": 24})
    source = save_named_recipe(tmp_path, recipe)
    selected, = list_recent_saved_work(tmp_path, "recipes")["items"]
    selected_digest = selected["content_digest"]
    assert review_setup_export(tmp_path, source, selected_digest=selected_digest)["recipe"] == recipe

    edited = {**recipe, "settings": {"steps": 31}}
    source.write_text(json.dumps(edited), encoding="utf-8")
    with pytest.raises(ValueError, match="Refresh the list"):
        review_setup_export(tmp_path, source, selected_digest=selected_digest)
    destination = tmp_path / "exported.json"
    with pytest.raises(ValueError, match="Refresh the list"):
        export_selected_saved_work(tmp_path, "recipes", source, destination, selected_digest=selected_digest)
    assert not destination.exists()
    fresh, = list_recent_saved_work(tmp_path, "recipes")["items"]
    export_selected_saved_work(tmp_path, "recipes", source, destination, selected_digest=fresh["content_digest"])
    assert load_recipe(destination) == edited
    assert load_recipe(source) == edited


def test_reviewed_export_keeps_existing_files_stale_edits_and_cancel_safe(tmp_path):
    root = tmp_path / "saved"
    recipe = make_manual_recipe("Reviewed", [{"kind": "other", "text": "private literal"}], settings={"steps": 24})
    source = save_named_recipe(root, recipe)
    original = source.read_bytes()
    review = review_setup_export(root, source)
    target = tmp_path / "swarm.json"
    export_reviewed_setup(root, source, target, review, format="swarmui")
    assert json.loads(target.read_bytes())["Reviewed"]["param_map"] == {"steps": "24"}
    assert source.read_bytes() == original
    with pytest.raises(ValueError, match="existing file"):
        export_reviewed_setup(root, source, target, review, format="swarmui")
    assert b"private literal" not in target.read_bytes()
    cancelled = tmp_path / "cancelled.json"
    with pytest.raises(InterruptedError):
        export_reviewed_setup(root, source, cancelled, review, cancelled=lambda: True)
    assert not cancelled.exists()
    source.write_text(json.dumps({**recipe, "name": "Later edit"}), encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        export_reviewed_setup(root, source, cancelled, review)
    assert not cancelled.exists()
    native = tmp_path / "native.json"
    fresh = review_setup_export(root, source)
    export_reviewed_setup(root, source, native, fresh, include_prompts=True)
    assert load_recipe(native) == fresh["recipe"]


def test_reviewed_owner_setup_transfers_between_independent_stores(tmp_path):
    organizer = tmp_path / "organizer"
    manager = tmp_path / "manager"
    setup = make_manual_recipe("Reviewed owner setup", [
        {"kind": "character", "text": "synthetic amber eyes"},
        {"kind": "outfit", "text": "synthetic grey coat"},
    ], settings={"steps": 24})
    saved = save_named_recipe(organizer, setup)
    original = saved.read_bytes()
    review = review_setup_export(organizer, saved)
    selected = tmp_path / "selected-setup.json"
    export_reviewed_setup(organizer, saved, selected, review, include_prompts=True)
    transfer = selected.read_bytes()
    imported = Path(import_selected_saved_work(manager, "recipes", selected))
    assert imported.is_relative_to(manager)
    assert load_recipe(imported) == setup
    assert saved.read_bytes() == original and selected.read_bytes() == transfer

    draft = GenerationPlan.create(None).revise({"positive_prompt": "original draft"})
    unchanged = preview_recipe(load_recipe(imported), draft)["plan"]
    assert unchanged.request.positive_prompt == "original draft"
    reviewed = preview_recipe(load_recipe(imported), draft, include_prompts=True)["plan"]
    assert reviewed.request.positive_prompt == "synthetic amber eyes, synthetic grey coat"
    assert reviewed.request.steps == 24


@pytest.mark.parametrize("format", ["collectigen", "swarmui"])
def test_reviewed_setup_export_refuses_edit_during_translation(tmp_path, monkeypatch, format):
    from core import generation_saved_work as saved

    root = tmp_path / "saved"
    source = save_named_recipe(root, make_manual_recipe("Settings", [], settings={"steps": 24}))
    review = review_setup_export(root, source)
    target = tmp_path / "export.json"
    edited = {**review["recipe"], "settings": {"steps": 31}}
    translate = saved.setup_export_payload

    def translate_then_edit(*args, **kwargs):
        result = translate(*args, **kwargs)
        source.write_text(json.dumps(edited), encoding="utf-8")
        return result

    with monkeypatch.context() as patch:
        patch.setattr(saved, "setup_export_payload", translate_then_edit)
        with pytest.raises(ValueError, match="Review Export Selected again"):
            export_reviewed_setup(root, source, target, review, format=format)

    assert not target.exists()
    assert load_recipe(source) == edited
    export_reviewed_setup(root, source, target, review_setup_export(root, source), format=format)
    exported = json.loads(target.read_bytes())
    if format == "collectigen":
        assert exported["settings"] == {"steps": 31}
    else:
        assert exported["Settings"]["param_map"] == {"steps": "31"}


def test_reviewed_setup_export_uses_original_snapshot_if_caller_review_changes(tmp_path, monkeypatch):
    from core import generation_saved_work as saved

    root = tmp_path / "saved"
    source = save_named_recipe(root, make_manual_recipe("Settings", [], settings={"steps": 24}))
    review = review_setup_export(root, source)
    target = tmp_path / "export.json"
    edited = {**review["recipe"], "settings": {"steps": 31}}
    translate = saved.setup_export_payload

    def translate_then_edit(*args, **kwargs):
        payload = translate(*args, **kwargs)
        source.write_text(json.dumps(edited), encoding="utf-8")
        review.update(review_setup_export(root, source))
        return payload

    monkeypatch.setattr(saved, "setup_export_payload", translate_then_edit)
    with pytest.raises(ValueError, match="Review Export Selected again"):
        export_reviewed_setup(root, source, target, review)
    assert not target.exists()
    assert load_recipe(source) == edited


@pytest.mark.parametrize("format", ["collectigen", "swarmui"])
def test_reviewed_setup_export_reports_competing_destination(tmp_path, monkeypatch, format):
    from core import generation_saved_work as saved

    root = tmp_path / "saved"
    source = save_named_recipe(root, make_manual_recipe("Settings", [], settings={"steps": 24}))
    review = review_setup_export(root, source)
    original = source.read_bytes()
    target = tmp_path / "export.json"
    publish = saved._atomic_create_text

    def competing_create(path, value):
        path.write_bytes(b"Competing export")
        publish(path, value)

    monkeypatch.setattr(saved, "_atomic_create_text", competing_create)
    with pytest.raises(ValueError, match="Choose a new export filename"):
        export_reviewed_setup(root, source, target, review, format=format)
    assert target.read_bytes() == b"Competing export"
    assert source.read_bytes() == original


@pytest.mark.parametrize("format", ["collectigen", "swarmui"])
def test_reviewed_export_stops_after_final_source_review(tmp_path, monkeypatch, format):
    from core import generation_saved_work as saved

    root = tmp_path / "saved"
    source = save_named_recipe(root, make_manual_recipe("Settings", [], settings={"steps": 24}))
    review = review_setup_export(root, source)
    target = tmp_path / "export.json"
    original = source.read_bytes()
    reviews = 0

    def review_then_cancel(*args, **kwargs):
        nonlocal reviews
        result = review_setup_export(*args, **kwargs)
        reviews += 1
        return result

    with monkeypatch.context() as patch:
        patch.setattr(saved, "review_setup_export", review_then_cancel)
        with pytest.raises(InterruptedError, match="nothing was saved"):
            export_reviewed_setup(root, source, target, review, format=format,
                                  cancelled=lambda: reviews >= 2)

    assert source.read_bytes() == original
    assert not target.exists()
    export_reviewed_setup(root, source, target, review, format=format)
    assert target.is_file()


def test_reviewed_export_reports_post_publication_uncertainty_without_deleting(tmp_path, monkeypatch):
    import core.generation_saved_work as saved
    source = save_named_recipe(tmp_path / "saved", make_manual_recipe("Settings", [], settings={"steps": 24}))
    review = review_setup_export(tmp_path / "saved", source)
    target = tmp_path / "uncertain.json"
    real_read = saved._preset_bytes
    monkeypatch.setattr(saved, "_preset_bytes", lambda path, **kwargs:
                        b"different bytes" if Path(path) == target else real_read(path, **kwargs))
    with pytest.raises(OSError, match="file may exist"):
        export_reviewed_setup(tmp_path / "saved", source, target, review)
    assert json.loads(target.read_bytes())["settings"] == {"steps": 24}


def test_named_setup_retry_uses_one_exact_published_operation(tmp_path):
    from core.generation_recipes import load_recipe

    recipe = make_recipe("Retryable setup", GenerationPlan.create(None).revise(
        {"positive_prompt": "blue eyes"}), include_prompts=True,
        include_model=False, include_sampling=False, include_finishing=False)
    operation = "a" * 32
    first = save_named_recipe(tmp_path, recipe, operation_id=operation)
    second = save_named_recipe(tmp_path, recipe, operation_id=operation)
    assert first == second
    assert load_recipe(first) == recipe
    assert len(list((tmp_path / "recipes").glob("*.json"))) == 1
    with pytest.raises(ValueError, match="different data"):
        save_named_recipe(tmp_path, {**recipe, "name": "Changed"}, operation_id=operation)
    with pytest.raises(ValueError, match="operation ID"):
        save_named_recipe(tmp_path, recipe, operation_id="../other")


def test_setup_save_retry_preserves_original_import_evidence_state(tmp_path, monkeypatch):
    import json
    from core import generation_saved_work as saved_work
    from core.generation_planning import GenerationPlanStaleError
    from core.swarm_setup_file_import import read_swarm_setup_file, selected_swarm_setup_evidence

    source = tmp_path / "source.json"
    source.write_text(json.dumps({"Preset": {"title": "Preset", "param_map": {"steps": "24"}}}),
                      encoding="utf-8")
    evidence = selected_swarm_setup_evidence(read_swarm_setup_file(source), "Preset")
    recipe = make_manual_recipe("Setup", [], settings={"steps": 24})
    manual_id, imported_id = "a" * 32, "b" * 32
    write_recipe = saved_work.save_recipe

    def overlapping_save(path, value):
        with pytest.raises(GenerationPlanStaleError, match="save or recovery is active"):
            save_named_recipe(tmp_path, recipe, operation_id=manual_id, import_evidence=evidence)
        return write_recipe(path, value)

    with monkeypatch.context() as patch:
        patch.setattr(saved_work, "save_recipe", overlapping_save)
        manual = save_named_recipe(tmp_path, recipe, operation_id=manual_id)
    with pytest.raises(ValueError, match="different local import details"):
        save_named_recipe(tmp_path, recipe, operation_id=manual_id, import_evidence=evidence)
    assert read_recipe_import_evidence(tmp_path, manual) is None

    def interrupted(*_args):
        raise OSError("Interrupted before recipe publication")

    with monkeypatch.context() as patch:
        patch.setattr(saved_work, "save_recipe", interrupted)
        with pytest.raises(OSError, match="Interrupted"):
            save_named_recipe(tmp_path, recipe, operation_id=imported_id, import_evidence=evidence)
    pending = tmp_path / "recipe_import_evidence" / f"{imported_id}.json"
    retained = pending.read_bytes()
    with pytest.raises(ValueError, match="different local import details"):
        save_named_recipe(tmp_path, recipe, operation_id=imported_id)
    assert not (tmp_path / "recipes" / pending.name).exists()
    imported = save_named_recipe(tmp_path, recipe, operation_id=imported_id, import_evidence=evidence)
    assert pending.read_bytes() == retained
    assert read_recipe_import_evidence(tmp_path, imported)["import"] == evidence


def test_swarm_import_details_are_selected_only_bound_and_excluded_from_native_export(
        tmp_path):
    import json
    from core.swarm_setup_file_import import (read_swarm_setup_file,
        selected_swarm_setup_evidence)

    source = tmp_path / "source.json"
    selected = {"title": "Portrait", "description": "Synthetic source",
        "param_map": {"prompt": "<lora:source:1>", "steps": "24", "model": "unbound.safetensors"},
        "future_field": {"meaning": "kept inertly"}}
    source.write_text(json.dumps({"Portrait": selected, "Unchosen": {
        "title": "Unchosen", "param_map": {"prompt": "private other preset"}}}), encoding="utf-8")
    review = read_swarm_setup_file(source)
    evidence = selected_swarm_setup_evidence(review, "Portrait")
    recipe = make_manual_recipe("Edited portrait", [{"kind": "style", "text": "authored portrait"}],
                                settings={"steps": 24})
    operation = "e" * 32
    saved = save_named_recipe(tmp_path, recipe, operation_id=operation,
                              import_evidence=evidence)
    source.unlink()
    receipt = read_recipe_import_evidence(tmp_path, saved)
    assert receipt["import"]["selected_row"] == selected
    assert "private other preset" not in str(receipt)
    assert receipt["import"]["mapped"]["prompt_state"] == "held"
    assert load_recipe(saved)["prompt_parts"] == [{"kind": "style", "text": "authored portrait"}]
    assert save_named_recipe(tmp_path, recipe, operation_id=operation,
                             import_evidence=evidence) == saved
    assert len(list((tmp_path / "recipes").glob("*.json"))) == 1
    exported = tmp_path / "native-export.json"
    export_selected_saved_work(tmp_path, "recipes", saved, exported)
    assert load_recipe(exported) == recipe
    assert "future_field" not in exported.read_text(encoding="utf-8")
    assert not (tmp_path / "recipe_import_evidence" / exported.name).exists()
    evidence_path = tmp_path / "recipe_import_evidence" / saved.name
    original_evidence = evidence_path.read_bytes()
    selected_digest = list_recent_saved_work(tmp_path, "recipes")["items"][0]["content_digest"]
    replacement_root = tmp_path / "replacement"
    replacement = save_named_recipe(replacement_root, {**recipe, "name": "Different setup"},
                                    operation_id=operation, import_evidence=evidence)
    original_recipe = saved.read_bytes()
    saved.write_bytes(replacement.read_bytes())
    evidence_path.write_bytes((replacement_root / "recipe_import_evidence" / saved.name).read_bytes())
    assert read_recipe_import_evidence(tmp_path, saved)
    with pytest.raises(ValueError, match="Refresh the list"):
        read_recipe_import_evidence(tmp_path, saved, selected_digest=selected_digest)
    fresh_digest = list_recent_saved_work(tmp_path, "recipes")["items"][0]["content_digest"]
    assert read_recipe_import_evidence(tmp_path, saved, selected_digest=fresh_digest)
    saved.write_bytes(original_recipe)
    evidence_path.write_bytes(original_evidence)
    changed = json.loads(original_evidence)
    changed["import"]["selected_row"]["param_map"]["model"] = "changed.safetensors"
    evidence_path.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(ValueError, match="held-field review differs"):
        read_recipe_import_evidence(tmp_path, saved)
    assert list_recent_saved_work(tmp_path, "recipes")["items"][0]["available"]
    evidence_path.write_bytes(original_evidence)
    saved.write_text(saved.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(ValueError, match="do not match"):
        read_recipe_import_evidence(tmp_path, saved)


def test_exact_swarm_resource_choice_reopens_only_while_bound_to_saved_setup(tmp_path):
    from core.annotation import GenerationResource
    from core.generation_recipes import portable_recipe_resource
    from core.swarm_setup_file_import import (read_swarm_setup_file,
        selected_swarm_setup_evidence)

    source = tmp_path / "source.json"
    source.write_text(json.dumps({"One": {"title": "One", "param_map": {
        "model": "source-name.safetensors"}}}), encoding="utf-8")
    exact = GenerationResource(id="sha256:" + "a" * 64, role="checkpoint",
        name="Exact", hashes={"sha256": "a" * 64}, compatibility=["SDXL"])
    recipe = make_manual_recipe("One", [],
        resources=[portable_recipe_resource(exact, display_label="Exact")],
        settings={"model": "", "model_hash": "a" * 64})
    evidence = selected_swarm_setup_evidence(read_swarm_setup_file(source), "One",
        resolved_resources=[{"field": "model", "source_value": "source-name.safetensors",
                             "role": "checkpoint", "resource_id": exact.id,
                             "sha256": "a" * 64}])
    saved = save_named_recipe(tmp_path, recipe, operation_id="d" * 32,
                              import_evidence=evidence)
    assert read_recipe_import_evidence(tmp_path, saved)["import"] == evidence
    receipt_path = tmp_path / "recipe_import_evidence" / saved.name
    selected, = list_recent_saved_work(tmp_path, "recipes")["items"]
    replacement = save_named_recipe(tmp_path, dict(recipe, name="Replacement"), operation_id="f" * 32,
                                    import_evidence=evidence)
    original_recipe, original_receipt = saved.read_bytes(), receipt_path.read_bytes()
    saved.write_bytes(replacement.read_bytes())
    receipt_path.write_bytes(receipt_path.with_name(replacement.name).read_bytes())
    assert read_recipe_import_evidence(tmp_path, saved)["import"] == evidence
    with pytest.raises(ValueError, match="selected setup changed"):
        read_recipe_import_evidence(tmp_path, saved, selected_digest=selected["content_digest"])
    saved.write_bytes(original_recipe)
    receipt_path.write_bytes(original_receipt)
    tampered = json.loads(receipt_path.read_text(encoding="utf-8"))
    tampered["import"]["resolved_resources"][0]["sha256"] = "b" * 64
    receipt_path.write_text(json.dumps(tampered), encoding="utf-8")
    with pytest.raises(ValueError, match="not in the saved setup"):
        read_recipe_import_evidence(tmp_path, saved)


def test_swarm_import_evidence_publication_retry_does_not_duplicate_setup(tmp_path, monkeypatch):
    import json
    from core import generation_saved_work as saved_work
    from core.swarm_setup_file_import import (read_swarm_setup_file,
        selected_swarm_setup_evidence)

    source = tmp_path / "source.json"
    source.write_text(json.dumps({"One": {"title": "One", "param_map": {"steps": "20"}}}),
                      encoding="utf-8")
    evidence = selected_swarm_setup_evidence(read_swarm_setup_file(source), "One")
    recipe = make_manual_recipe("One", [], settings={"steps": 20})
    operation = "f" * 32
    real_save = saved_work.save_recipe
    attempts = []

    def fail_once(path, value):
        attempts.append(path)
        if len(attempts) == 1:
            raise OSError("synthetic interruption before setup publication")
        return real_save(path, value)

    monkeypatch.setattr(saved_work, "save_recipe", fail_once)
    with pytest.raises(OSError, match="synthetic interruption"):
        save_named_recipe(tmp_path, recipe, operation_id=operation,
                          import_evidence=evidence)
    assert not (tmp_path / "recipes" / f"{operation}.json").exists()
    assert (tmp_path / "recipe_import_evidence" / f"{operation}.json").exists()
    saved = save_named_recipe(tmp_path, recipe, operation_id=operation,
                              import_evidence=evidence)
    assert read_recipe_import_evidence(tmp_path, saved)["import"] == evidence
    assert len(list((tmp_path / "recipes").glob("*.json"))) == 1


def test_composed_swarm_details_reopen_without_source_and_native_export_omits_them(tmp_path):
    from core.swarm_setup_file_import import (composed_swarm_setup_evidence,
        read_swarm_setup_file)

    source = tmp_path / "source.json"
    source.write_text(json.dumps({
        "Character": {"title": "Character", "param_map": {
            "prompt": "silver hair", "steps": "24", "model": "unbound-model"}},
        "Style": {"title": "Style", "param_map": {
            "prompt": "cinematic lighting", "steps": "30", "loras": "unbound-style"}},
    }), encoding="utf-8")
    evidence = composed_swarm_setup_evidence(
        read_swarm_setup_file(source), ("Character", "Style"), {"steps": "Style"},
    )
    recipe = make_manual_recipe("Character + Style", [
        {"kind": "other", "text": "silver hair, cinematic lighting"},
    ], settings={"steps": 30})
    saved = save_named_recipe(tmp_path, recipe, operation_id="c" * 32,
                              import_evidence=evidence)
    source.unlink()
    reopened = read_recipe_import_evidence(tmp_path, saved)["import"]
    assert [item["key"] for item in reopened["selected_presets"]] == ["Character", "Style"]
    assert reopened["choices"] == {"steps": "Style"}
    exported = tmp_path / "native-composition.json"
    export_selected_saved_work(tmp_path, "recipes", saved, exported)
    assert load_recipe(exported) == recipe
    assert "unbound-model" not in exported.read_text(encoding="utf-8")
    assert "unbound-style" not in exported.read_text(encoding="utf-8")


def test_manual_prompt_only_setup_is_discoverable_in_saved_browser(tmp_path):
    recipe = make_manual_recipe("Rainy portrait", [{"kind": "scene", "text": "rain"}])
    saved = save_named_recipe(tmp_path, recipe)
    assert read_recipe_import_evidence(tmp_path, saved) is None
    rows = list_recent_saved_work(tmp_path, "recipes")["items"]
    assert len(rows) == 1
    assert rows[0]["name"] == "Rainy portrait"
    assert "prompt templates included" in rows[0]["summary"]
    assert list_recent_saved_work(tmp_path, "recipes", query="Rainy portrait")["items"]


def _prompt_preset(text="Original", **extra):
    from core.generation_prompt_templates import PromptPreset
    return PromptPreset.from_dict({"schema_version": 1, "preset_id": "portrait", "name": "Portrait",
        "positive_prompt": text, "negative_prompt": "", "settings": {}, **extra})


def test_preset_browser_projection_is_bounded_plain_and_preserves_source():
    from core.generation_saved_work import prompt_preset_browser_metadata
    preset = _prompt_preset("<wildcard:unresolved>\n" + "x" * 700, settings={"steps": 24},
        artwork="https://example.invalid/never-read.png", future_note={"raw": "retained"})
    original = preset.to_dict()
    view = prompt_preset_browser_metadata(preset)
    assert len(view["prompt_preview"]) <= 241 and view["prompt_preview"].endswith("…")
    assert "<wildcard:unresolved>" in view["prompt_preview"]
    assert view["settings_summary"] == "Steps 24" and view["source"] == "Local preset"
    assert "artwork" not in view and preset.to_dict() == original


def test_preset_search_uses_validated_bounded_preview_across_pages(tmp_path):
    from core.generation_saved_work import PromptPresetCollection
    store = PromptPresetCollection(tmp_path)
    for number in range(5):
        value = _prompt_preset(f"soft-window-{number}", preset_id=f"p{number}", name=f"Portrait/Choice {number}")
        store.apply(store.preview_save(value), confirmed=True)
    offset = 0; matches = []
    while True:
        page = list_recent_saved_work(tmp_path, "prompt_presets", limit=1, scan_limit=2, offset=offset, query="soft-window-4")
        assert len(page["items"]) <= 1
        matches.extend(page["items"])
        if page["next_offset"] is None: break
        offset = page["next_offset"]
    assert [row["preset_id"] for row in matches] == ["p4"]
    assert matches[0]["browser"]["prompt_preview"] == "soft-window-4" and matches[0]["size_bytes"] > 0


def test_preset_collection_update_copy_and_stale_review(tmp_path):
    from core.generation_saved_work import PromptPresetCollection
    store = PromptPresetCollection(tmp_path)
    created = store.apply(store.preview_save(_prompt_preset(future_note={"kept": True})), confirmed=True)
    loaded = store.load(created["item_id"])
    review = store.preview_save(_prompt_preset("Edited"), action="update", expected_digest=loaded["storage_digest"])
    assert review["after"]["future_note"] == {"kept": True}
    updated = store.apply(review, confirmed=True)
    assert store.load("portrait")["preset"].positive_prompt == "Edited"
    with pytest.raises(ValueError, match="changed after review"):
        store.apply(review, confirmed=True)
    copy = store.apply(store.preview_save(store.load("portrait")["preset"], action="copy"), confirmed=True)
    page = list_recent_saved_work(tmp_path, "prompt_presets")
    assert copy["item_id"] != "portrait" and len(page["items"]) == 2
    assert page["skipped"] == 0 and all(item["exportable"] for item in page["items"])
    with pytest.raises(ValueError, match="Confirm"):
        store.apply(store.preview_save(_prompt_preset(), action="update", expected_digest=updated["storage_digest"]))


def test_interrupted_preset_update_reconciles_without_overwriting_later_edits(tmp_path, monkeypatch):
    import core.generation_saved_work as saved
    store = saved.PromptPresetCollection(tmp_path)
    store.apply(store.preview_save(_prompt_preset()), confirmed=True)
    review = store.preview_save(_prompt_preset("Updated"), action="update", expected_digest=store.load("portrait")["storage_digest"])
    original = saved.atomic_verified_bytes
    def crash_after_write(*args, **kwargs):
        original(*args, **kwargs)
        raise OSError("synthetic interruption")
    monkeypatch.setattr(saved, "atomic_verified_bytes", crash_after_write)
    with pytest.raises(OSError): store.apply(review, confirmed=True)
    pending = store.pending_operations("portrait")
    assert len(pending) == 1 and "Updated" not in str(pending)
    operation = pending[0]["operation_id"]
    with pytest.raises(InterruptedError, match="cancelled before writing"):
        store.recover(operation, confirmed=True, cancelled=lambda: True)
    assert store.pending_operations("portrait") == pending
    assert store.recover(operation, confirmed=True)["state"] == "saved"
    assert store.pending_operations() == []
    monkeypatch.setattr(saved, "atomic_verified_bytes", original)
    store.apply(store.preview_save(_prompt_preset("Later edit"), action="update",
        expected_digest=store.load("portrait")["storage_digest"]), confirmed=True)
    with pytest.raises(ValueError, match="later edits"):
        store.recover(operation, confirmed=True)
    assert store.load("portrait")["preset"].positive_prompt == "Later edit"


def test_interrupted_new_preset_releases_only_exact_unwritten_intent(tmp_path, monkeypatch):
    import core.generation_saved_work as saved
    store = saved.PromptPresetCollection(tmp_path)
    original = saved._atomic_create_text
    def fail_target(path, text):
        if path == store._path("portrait"): raise OSError("synthetic publication failure")
        return original(path, text)
    monkeypatch.setattr(saved, "_atomic_create_text", fail_target)
    with pytest.raises(OSError): store.apply(store.preview_save(_prompt_preset()), confirmed=True)
    row = store.pending_operations("portrait")[0]
    with pytest.raises(InterruptedError, match="cancelled before writing"):
        store.recover(row["operation_id"], confirmed=True, cancelled=lambda: True)
    assert store.pending_operations("portrait") == [row]
    assert store.recover(row["operation_id"], confirmed=True)["state"] == "not_written"
    assert not store._path("portrait").exists() and store.pending_operations() == []


def test_prompt_preset_transfer_is_no_clobber_and_future_is_visible_unavailable(tmp_path):
    from core.generation_saved_work import PromptPresetCollection
    from core.generation_prompt_templates import PromptPreset
    store = PromptPresetCollection(tmp_path / "one")
    store.apply(store.preview_save(_prompt_preset()), confirmed=True)
    target = tmp_path / "export.json"
    export_selected_saved_work(tmp_path / "one", "prompt_presets", store._path("portrait"), target)
    copied = import_selected_saved_work(tmp_path / "two", "prompt_presets", target)
    assert Path(copied).exists()
    with pytest.raises(ValueError, match="new export"):
        export_selected_saved_work(tmp_path / "one", "prompt_presets", store._path("portrait"), target)
    future = PromptPreset.from_dict({**_prompt_preset().to_dict(), "schema_version": 99, "preset_id": "future", "import_semantics": ["future format"]})
    store.apply(store.preview_save(future), confirmed=True)
    row = next(row for row in list_recent_saved_work(tmp_path / "one", "prompt_presets")["items"] if row.get("preset_id") == "future")
    assert not row["available"] and row["exportable"]
    future_export = tmp_path / "future-export.json"
    export_selected_saved_work(tmp_path / "one", "prompt_presets", store._path("future"), future_export)
    assert json.loads(future_export.read_text(encoding="utf-8")) == future.to_dict()


def test_prompt_preset_export_preserves_competing_destination_and_allows_retry(tmp_path, monkeypatch):
    from core import generation_saved_work as saved

    store = saved.PromptPresetCollection(tmp_path)
    preset = _prompt_preset()
    store.apply(store.preview_save(preset), confirmed=True)
    row, = list_recent_saved_work(tmp_path, "prompt_presets")["items"]
    source = Path(row["path"])
    original = source.read_bytes()
    target = tmp_path / "export.json"
    publish = saved._atomic_create_text

    def competing_create(path, value):
        path.write_bytes(b"Competing export")
        publish(path, value)

    with monkeypatch.context() as patch:
        patch.setattr(saved, "_atomic_create_text", competing_create)
        with pytest.raises(ValueError, match="Choose a new export filename"):
            export_selected_saved_work(tmp_path, "prompt_presets", source, target,
                                       selected_digest=row["content_digest"])

    retry = tmp_path / "retry.json"
    export_selected_saved_work(tmp_path, "prompt_presets", source, retry,
                               selected_digest=row["content_digest"])
    assert target.read_bytes() == b"Competing export"
    assert source.read_bytes() == original
    assert json.loads(retry.read_bytes()) == preset.to_dict()


def test_prompt_preset_export_preserves_file_when_readback_is_uncertain(tmp_path, monkeypatch):
    from core import generation_saved_work as saved

    store = saved.PromptPresetCollection(tmp_path)
    preset = _prompt_preset()
    store.apply(store.preview_save(preset), confirmed=True)
    row, = list_recent_saved_work(tmp_path, "prompt_presets")["items"]
    source = Path(row["path"])
    original = source.read_bytes()
    target = tmp_path / "uncertain.json"
    read = saved._preset_bytes
    monkeypatch.setattr(saved, "_preset_bytes", lambda path, **kwargs:
                        b"different bytes" if Path(path) == target else read(path, **kwargs))

    with pytest.raises(OSError, match="file may exist"):
        export_selected_saved_work(tmp_path, "prompt_presets", source, target,
                                   selected_digest=row["content_digest"])

    assert source.read_bytes() == original
    assert json.loads(target.read_bytes()) == preset.to_dict()


def test_prompt_preset_export_refuses_changed_selection_then_allows_refresh(tmp_path):
    from core.generation_saved_work import PromptPresetCollection

    store = PromptPresetCollection(tmp_path)
    store.apply(store.preview_save(_prompt_preset()), confirmed=True)
    old, = list_recent_saved_work(tmp_path, "prompt_presets")["items"]
    updated = _prompt_preset("Changed since selection")
    store._path("portrait").write_text(json.dumps(updated.to_dict()), encoding="utf-8")
    target = tmp_path / "export.json"

    with pytest.raises(ValueError, match="selected prompt preset changed"):
        export_selected_saved_work(tmp_path, "prompt_presets", old["path"], target,
                                   selected_digest=old["content_digest"])
    assert not target.exists()

    fresh, = list_recent_saved_work(tmp_path, "prompt_presets")["items"]
    export_selected_saved_work(tmp_path, "prompt_presets", fresh["path"], target,
                               selected_digest=fresh["content_digest"])
    assert json.loads(target.read_text(encoding="utf-8")) == updated.to_dict()


@pytest.mark.parametrize("journal", [[], {"schema_version": 1, "operation_id": "b" * 32}])
def test_malformed_recovery_is_reported_without_modification(tmp_path, journal):
    from core.generation_saved_work import PromptPresetCollection
    store = PromptPresetCollection(tmp_path)
    store.recovery.mkdir(parents=True)
    operation = "a" * 32
    marker = store._path("portrait").with_suffix(".pending.json")
    marker.write_text(json.dumps({"operation_id": operation}), encoding="utf-8")
    journal_path = store._journal(operation)
    journal_path.write_text(json.dumps(journal), encoding="utf-8")
    original = journal_path.read_bytes()
    with pytest.raises(ValueError, match="malformed"):
        store.pending_operations()
    assert journal_path.read_bytes() == original and marker.exists()


def _fixtures(root):
    group = build_experiment(GenerationPlan.create(None).revise({"seed": 9}),
        axis="seed", values=(11, 12), name="Lighting choices")
    groups = root / "experiments"; groups.mkdir(parents=True)
    group_path = groups / (group["id"] + ".json")
    save_experiment(group_path, group)
    recipe = make_recipe("Soft color setup", GenerationPlan.create(None).revise({
        "model": "synthetic.safetensors", "model_hash": "a" * 64, "steps": 24}))
    recipes = root / "recipes"; recipes.mkdir()
    recipe_path = recipes / "setup.json"
    save_recipe(recipe_path, recipe)
    return group_path, recipe_path


def test_saved_setup_list_pins_exact_recipe_for_selection(tmp_path):
    from core.generation_recipes import recipe_storage_digest

    recipe = make_manual_recipe("Reviewed settings", [], settings={"steps": 24})
    path = save_named_recipe(tmp_path, recipe)
    item, = list_recent_saved_work(tmp_path, "recipes")["items"]
    assert item["content_digest"] == recipe_storage_digest(recipe)

    updated = {**recipe, "settings": {"steps": 31}}
    path.write_text(json.dumps(updated), encoding="utf-8")
    current, = list_recent_saved_work(tmp_path, "recipes")["items"]

    assert current["path"] == item["path"]
    assert current["content_digest"] == recipe_storage_digest(updated)
    assert current["content_digest"] != item["content_digest"]


def test_named_recent_groups_and_recipes_with_invalid_entries(tmp_path):
    group_path, recipe_path = _fixtures(tmp_path)
    (group_path.parent / "bad.json").write_text("not json", encoding="utf-8")
    (recipe_path.parent / "notes.txt").write_text("ignore", encoding="utf-8")
    groups = list_recent_saved_work(tmp_path, "groups")
    recipes = list_recent_saved_work(tmp_path, "recipes")
    assert any(row["name"] == "Lighting choices" and row["available"] for row in groups["items"])
    assert any(not row["available"] and "Unavailable" in row["name"] for row in groups["items"])
    assert recipes["items"][0]["name"] == "Soft color setup"
    assert recipes["skipped"] == 1
    assert all(Path(item["path"]).parent in {group_path.parent, recipe_path.parent}
               for item in groups["items"] + recipes["items"])


def test_explicit_import_export_no_clobber_and_no_arbitrary_scan(tmp_path):
    source_root = tmp_path / "source"; target_root = tmp_path / "target"
    group_path, recipe_path = _fixtures(source_root)
    assert list_recent_saved_work(target_root, "groups")["items"] == []
    imported_group = Path(import_selected_saved_work(target_root, "groups", group_path))
    imported_recipe = Path(import_selected_saved_work(target_root, "recipes", recipe_path))
    assert imported_group.parent == target_root / "experiments"
    assert imported_recipe.parent == target_root / "recipes"
    assert list_recent_saved_work(target_root, "groups")["items"][0]["name"] == "Lighting choices"
    assert list_recent_saved_work(target_root, "recipes")["items"][0]["name"] == "Soft color setup"
    exported = tmp_path / "exported.json"
    assert Path(export_selected_saved_work(target_root, "groups", imported_group, exported)) == exported
    assert json.loads(exported.read_text(encoding="utf-8"))["name"] == "Lighting choices"
    with pytest.raises(ValueError, match="existing file"):
        export_selected_saved_work(target_root, "groups", imported_group, exported)
    with pytest.raises(ValueError, match="generation workspace"):
        export_selected_saved_work(target_root, "groups", group_path, tmp_path / "wrong.json")
    with pytest.raises(ValueError, match="already exists"):
        import_selected_saved_work(target_root, "groups", group_path)


def test_saved_work_refuses_alternate_stream_selection_and_draft_copy(tmp_path):
    group_path, _ = _fixtures(tmp_path)
    before = group_path.read_bytes()
    stream = group_path.with_name(f"{group_path.name}:alternate.json")
    output = tmp_path / "copy.json"
    with pytest.raises(ValueError, match="generation workspace"):
        export_selected_saved_work(tmp_path, "groups", stream, output)
    with pytest.raises(ValueError, match="regular file"):
        import_selected_saved_work(tmp_path, "groups", stream)
    with pytest.raises(ValueError, match="regular file"):
        export_selected_saved_work(tmp_path, "groups", group_path, output.with_name("copy.json:alternate.json"))
    with pytest.raises(ValueError, match="regular file"):
        export_draft_copy(output.with_name("copy.json:alternate.json"), GenerationPlan.create(None))
    assert not output.exists()
    assert group_path.read_bytes() == before


def test_reviewed_setup_export_refuses_alternate_stream_destination(tmp_path):
    source = save_named_recipe(tmp_path, make_manual_recipe("Settings", [], settings={"steps": 24}))
    review = review_setup_export(tmp_path, source)
    before = source.read_bytes()
    with pytest.raises(ValueError, match="regular file"):
        export_reviewed_setup(tmp_path, source, source.with_name(source.name + ":alternate.json"), review)
    assert source.read_bytes() == before


def test_group_export_refuses_changed_selection_then_allows_refresh(tmp_path):
    path, _ = _fixtures(tmp_path)
    old, = list_recent_saved_work(tmp_path, "groups")["items"]
    changed = json.loads(path.read_bytes())
    changed["name"] = "Updated alternatives"
    path.write_text(json.dumps(changed), encoding="utf-8")
    target = tmp_path / "export.json"

    with pytest.raises(ValueError, match="selected group changed"):
        export_selected_saved_work(tmp_path, "groups", path, target,
                                   selected_digest=old["content_digest"])
    assert not target.exists()

    fresh, = list_recent_saved_work(tmp_path, "groups")["items"]
    export_selected_saved_work(tmp_path, "groups", path, target,
                               selected_digest=fresh["content_digest"])
    assert json.loads(target.read_bytes())["name"] == changed["name"]


def test_setup_save_refuses_file_created_after_initial_target_check(tmp_path, monkeypatch):
    recipe = make_manual_recipe("My setup", [], settings={"steps": 24})
    operation = "e" * 32
    target = tmp_path / "recipes" / f"{operation}.json"
    competing_bytes = b"Other saved work"
    exists = Path.exists

    def competing_create(path):
        if path == target and not exists(path):
            path.write_bytes(competing_bytes)
            return False
        return exists(path)

    monkeypatch.setattr(Path, "exists", competing_create)
    with pytest.raises(ValueError, match="preserve the existing recipe"):
        save_named_recipe(tmp_path, recipe, operation_id=operation)
    assert target.read_bytes() == competing_bytes


def test_ordinary_setup_save_refuses_existing_import_details(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from core import generation_saved_work

    identifier = "d" * 32
    monkeypatch.setattr(generation_saved_work, "uuid4", lambda: SimpleNamespace(hex=identifier))
    evidence = tmp_path / "recipe_import_evidence" / f"{identifier}.json"
    evidence.parent.mkdir()
    evidence.write_bytes(b"existing import evidence")
    recipe = make_manual_recipe("New setup", [], settings={"steps": 24})

    with pytest.raises(ValueError, match="different local import details"):
        save_named_recipe(tmp_path, recipe)

    assert evidence.read_bytes() == b"existing import evidence"
    assert not (tmp_path / "recipes" / evidence.name).exists()


def test_save_named_recipe_uses_managed_directory_without_replacement(tmp_path):
    recipe = make_recipe("Named colors", GenerationPlan.create(None).revise({
        "model": "synthetic.safetensors", "model_hash": "a" * 64}))
    first = save_named_recipe(tmp_path, recipe)
    second = save_named_recipe(tmp_path, recipe)
    assert first != second
    assert first.parent == second.parent == tmp_path / "recipes"
    assert len(list_recent_saved_work(tmp_path, "recipes")["items"]) == 2


def test_group_export_preserves_a_destination_created_during_publication(tmp_path, monkeypatch):
    from core import generation_saved_work as saved
    group_path, _ = _fixtures(tmp_path / "workspace")
    original_create = saved._atomic_create_text
    destination = tmp_path / "export.json"
    def competing_create(path, value):
        path.write_text("Existing work", encoding="utf-8")
        original_create(path, value)
    monkeypatch.setattr(saved, "_atomic_create_text", competing_create)
    with pytest.raises(ValueError, match="preserved"):
        export_selected_saved_work(tmp_path / "workspace", "groups", group_path, destination)
    assert destination.read_text(encoding="utf-8") == "Existing work"


def test_draft_export_publishes_only_the_portable_plan(tmp_path):
    workspace = tmp_path / "workspace"
    source = new_draft_path(workspace)
    plan = GenerationPlan.create(None).revise({"positive_prompt": "synthetic cup"})
    save_plan(source, plan)
    source_bytes = source.read_bytes()
    output = tmp_path / "exports"
    output.mkdir()
    target = output / "draft.json"

    assert export_selected_saved_work(workspace, "drafts", source, target) == str(target)
    assert load_plan(target).digest == plan.digest
    assert list(output.iterdir()) == [target]
    assert source.read_bytes() == source_bytes


def test_draft_export_requires_fresh_selection_after_source_changes(tmp_path):
    workspace = tmp_path / "workspace"
    source = new_draft_path(workspace)
    original = GenerationPlan.create(None)
    selected_digest = save_plan(source, original)
    replacement = original.revise({"positive_prompt": "changed synthetic draft"})
    replacement_digest = save_plan(source, replacement, expected_digest=selected_digest)
    target = tmp_path / "export.json"

    with pytest.raises(ValueError, match="Refresh the list"):
        export_selected_saved_work(workspace, "drafts", source, target, selected_digest=selected_digest)
    assert not target.exists()
    assert load_plan(source).digest == replacement.digest
    export_selected_saved_work(workspace, "drafts", source, target, selected_digest=replacement_digest)
    assert load_plan(target).digest == replacement.digest


def test_draft_export_preserves_a_destination_created_during_publication(tmp_path, monkeypatch):
    from core import generation_saved_work as saved

    workspace = tmp_path / "workspace"
    source = new_draft_path(workspace)
    save_plan(source, GenerationPlan.create(None))
    target = tmp_path / "export.json"
    publish = saved._atomic_create_text

    def competing_create(path, value):
        path.write_text("Existing work", encoding="utf-8")
        publish(path, value)

    monkeypatch.setattr(saved, "_atomic_create_text", competing_create)
    with pytest.raises(ValueError, match="preserved"):
        export_selected_saved_work(workspace, "drafts", source, target)
    assert target.read_text(encoding="utf-8") == "Existing work"


def test_draft_import_preserves_a_destination_created_during_publication(tmp_path, monkeypatch):
    from core import generation_saved_work as saved

    source = tmp_path / "portable.json"
    save_plan(source, GenerationPlan.create(None))
    original = source.read_bytes()
    publish = saved._atomic_create_text

    def competing_create(path, value):
        path.write_bytes(original)
        publish(path, value)

    monkeypatch.setattr(saved, "_atomic_create_text", competing_create)
    workspace = tmp_path / "workspace"
    with pytest.raises(ValueError, match="preserved"):
        import_selected_saved_work(workspace, "drafts", source)
    assert [path.read_bytes() for path in (workspace / "drafts").iterdir()] == [original]
    assert source.read_bytes() == original

def test_saved_work_scan_is_bounded_and_cancellable(tmp_path):
    group_path, _recipe_path = _fixtures(tmp_path)
    with pytest.raises(InterruptedError, match="cancelled"):
        list_recent_saved_work(tmp_path, "groups", cancelled=lambda: True)
    with pytest.raises(InterruptedError, match="cancelled"):
        import_selected_saved_work(tmp_path, "groups", group_path, cancelled=lambda: True)
    for number in range(4):
        (group_path.parent / f"unused-{number}.txt").write_text("x", encoding="utf-8")
    listed = list_recent_saved_work(tmp_path, "groups", limit=1, scan_limit=2)
    assert listed["truncated"]
    with pytest.raises(ValueError, match="bounded"):
        list_recent_saved_work(tmp_path, "groups", limit=0)


def test_folder_pages_reach_items_beyond_40_and_256_and_search_later_page(tmp_path):
    groups = tmp_path / "experiments"; groups.mkdir()
    for number in range(300):
        (groups / f"saved-{number:03}.json").write_text("invalid", encoding="utf-8")
    target = groups / "needle-older.json"
    target.write_text("invalid", encoding="utf-8")
    seen = set(); offset = 0; pages = 0
    while True:
        page = list_recent_saved_work(tmp_path, "groups", offset=offset, limit=40, scan_limit=64)
        assert len(page["items"]) <= 40
        paths = {row["path"] for row in page["items"]}
        assert not seen.intersection(paths)
        seen.update(paths); pages += 1
        if page["next_offset"] is None:
            break
        assert page["next_offset"] > offset
        offset = page["next_offset"]
    assert pages >= 8 and len(seen) == 301 and str(target) in seen
    offset = 0; matching_pages = []
    while True:
        page = list_recent_saved_work(tmp_path, "groups", offset=offset, query="saved",
                                      limit=40, scan_limit=64)
        assert len(page["items"]) <= 40
        matching_pages.extend(row["path"] for row in page["items"])
        if page["next_offset"] is None:
            break
        offset = page["next_offset"]
    assert len(matching_pages) == 301 and len(set(matching_pages)) == 301
    offset = 0; matches = []
    while True:
        page = list_recent_saved_work(tmp_path, "groups", offset=offset, query="needle",
                                      limit=40, scan_limit=64)
        assert len(page["items"]) <= 40
        matches.extend(row["path"] for row in page["items"])
        if page["next_offset"] is None:
            break
        offset = page["next_offset"]
    assert matches == [str(target)]


def test_draft_slots_use_canonical_plan_load_save_and_no_clobber(tmp_path):
    plan = GenerationPlan.create(None).revise({"positive_prompt": "synthetic portrait"})
    first = new_draft_path(tmp_path)
    second = new_draft_path(tmp_path)
    assert first != second and first.parent == second.parent == tmp_path / "drafts"
    assert not first.parent.exists()
    save_plan(first, plan)
    page = list_recent_saved_work(tmp_path, "drafts")
    assert len(page["items"]) == 1 and page["items"][0]["available"]
    imported = Path(import_selected_saved_work(tmp_path, "drafts", first))
    assert imported != first and load_plan(imported).digest == plan.digest
    with pytest.raises(GenerationPlanStaleError, match="Replacing an existing"):
        save_plan(imported, GenerationPlan.create(None))
    exported = tmp_path / "exported-draft.json"
    export_selected_saved_work(tmp_path, "drafts", imported, exported)
    assert load_plan(exported).digest == plan.digest


def test_saved_draft_browser_shows_exact_checkpoint_without_registry_access(tmp_path):
    from core.annotation import GenerationResource

    digest = "a" * 64
    identity = "sha256:" + digest
    resource = GenerationResource(id=identity, role="checkpoint", name="Registered Checkpoint",
        hashes={"sha256": digest}, compatibility=["SDXL"])
    context = {"resource_display_labels": [{"resource_id": identity, "role": "checkpoint",
        "family": "SDXL", "label": "My SDXL checkpoint"}]}
    plan = GenerationPlan.create(None).revise({"positive_prompt": "synthetic portrait",
        "model_hash": digest, "resources": [resource.to_dict()], "target_context": context})
    save_plan(new_draft_path(tmp_path), plan)
    page = list_recent_saved_work(tmp_path, "drafts")
    assert page["items"][0]["summary"] == "Resume request · My SDXL checkpoint"
    assert list_recent_saved_work(tmp_path, "drafts", query="My SDXL checkpoint")["items"]

    bad_context = {"resource_display_labels": [{**context["resource_display_labels"][0],
        "label": r"D:\\private\\model.safetensors"}]}
    unsafe = plan.revise({"target_context": bad_context})
    save_plan(new_draft_path(tmp_path), unsafe)
    summaries = {item["summary"] for item in list_recent_saved_work(tmp_path, "drafts")["items"]}
    assert "Resume request · Checkpoint selected" in summaries
    assert all("private" not in item for item in summaries)

    mismatched = plan.revise({"model_hash": "b" * 64})
    save_plan(new_draft_path(tmp_path), mismatched)
    summaries = {item["summary"] for item in list_recent_saved_work(tmp_path, "drafts")["items"]}
    assert "Resume request · Model reference needs review" in summaries
