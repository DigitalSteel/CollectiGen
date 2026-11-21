from __future__ import annotations

import copy
import json
import os
from dataclasses import replace

import pytest

from core.tag_database import TagDatabase
from core.automation_rule_conversion import RuleConversionAdmissionError, RulePairAdmission
from core.tag_record_save import (
    TagDetailsSaveRequest,
    TagRecordSaveRequest,
    TagSaveAuthorities,
    save_tag_details,
    save_tag_record,
    source_stamp,
)


def _write_authority(tmp_path, payload):
    path = tmp_path / "tags.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path, path.read_bytes()


def _request(path, expected_bytes, record, *, created=False):
    return TagRecordSaveRequest(
        path=path,
        expected_bytes=expected_bytes,
        record_json=json.dumps(record, ensure_ascii=False),
        created=created,
    )


def _authority_payload():
    return {
        "schema_version": TagDatabase.SCHEMA_VERSION,
        "tags": [
            {
                "id": "edited",
                "display": "Original Tag",
                "category": "test",
                "future_record_field": {"preserve": ["exact", {"nested": True}]},
            },
            {
                "id": "untouched",
                "display": "Untouched Tag",
                "category": "test",
                "future_record_field": {"unmodified": [1, 2, 3]},
            },
            {"id": "blue", "display": "Blue", "category": "modifier_color"},
        ],
        "merge_rules": [],
        "future_root_field": {"preserve": {"unknown": True}},
    }


def _details_authorities(tmp_path):
    defaults = tmp_path / "defaults"
    user = tmp_path / "user"
    defaults.mkdir()
    user.mkdir()
    category_default = defaults / "categories.json"
    category_user = user / "categories.json"
    modifiers = defaults / "modifiers.json"
    concepts = defaults / "concepts.json"
    relationship_default = defaults / "relationships.json"
    relationship_user = user / "relationships.json"
    category_default.write_text(
        json.dumps({"schema_version": 6, "categories": [
            {"id": "test", "name": "Test"},
            {
                "id": "modifier_color",
                "name": "Color",
                "semantic_role": "modifier_color",
            },
        ]}) + "\n",
        encoding="utf-8",
    )
    category_user.write_text('{"schema_version": 6, "categories": []}\n', encoding="utf-8")
    modifiers.write_text('{"groups": {}}\n', encoding="utf-8")
    concepts.write_text('{"concepts": []}\n', encoding="utf-8")
    relationship_default.write_text('{"schema_version": 1, "relationships": []}\n', encoding="utf-8")
    relationship_user.write_text('{"schema_version": 1, "relationships": []}\n', encoding="utf-8")
    source_paths = (category_default, category_user, modifiers, concepts)
    return TagSaveAuthorities(
        category_default,
        category_user,
        modifiers,
        concepts,
        relationship_default,
        relationship_user,
        relationship_default.read_bytes(),
        relationship_user.read_bytes(),
        tuple((path, source_stamp(path)) for path in source_paths),
    )


def _details_request(tmp_path, path, expected_bytes, record, *, mode="record", changes=None):
    return TagDetailsSaveRequest(
        _request(path, expected_bytes, record),
        _details_authorities(tmp_path),
        mode,
        json.dumps(changes or {}),
    )


def test_update_preserves_unknown_fields_and_unedited_raw_record_objects(tmp_path):
    payload = _authority_payload()
    path, original = _write_authority(tmp_path, payload)
    updated = copy.deepcopy(payload["tags"][0])
    updated["display"] = "Updated Tag"
    updated["new_future_field"] = ["new", {"still": "opaque"}]

    result = save_tag_record(_request(path, original, updated))

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["tags"] == [updated, *payload["tags"][1:]]
    assert saved["future_root_field"] == payload["future_root_field"]
    assert result.saved_bytes == path.read_bytes()
    manifest = json.loads((result.backup_path / "recovery.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "complete"
    assert (result.backup_path / "0_tags.json").read_bytes() == original


def test_frozen_request_uses_its_original_snapshot_without_touching_live_database(tmp_path):
    payload = _authority_payload()
    path, original = _write_authority(tmp_path, payload)
    live = TagDatabase(path)
    frozen_record = copy.deepcopy(payload["tags"][0])
    frozen_record["display"] = "Saved Frozen Value"
    request = _request(path, original, frozen_record)

    # This is the GUI-owned mutable object that may continue changing after save
    # work has been scheduled. The service must never borrow it.
    live.tags["edited"].display = "Later Unsaved Live Value"
    live.tags["untouched"].extras["live_only"] = {"not": "written"}

    save_tag_record(request)

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["tags"][0] == frozen_record
    assert saved["tags"][1] == payload["tags"][1]
    assert live.tags["edited"].display == "Later Unsaved Live Value"
    assert live.tags["untouched"].extras["live_only"] == {"not": "written"}
    assert live._loaded_bytes == original


def test_stale_loaded_bytes_reject_before_backup_or_write(tmp_path):
    payload = _authority_payload()
    path, original = _write_authority(tmp_path, payload)
    updated = copy.deepcopy(payload["tags"][0])
    updated["display"] = "Local Edit"
    external = copy.deepcopy(payload)
    external["future_root_field"]["external"] = "newer authority"
    path.write_text(json.dumps(external, indent=2) + "\n", encoding="utf-8")
    current = path.read_bytes()

    with pytest.raises(RuntimeError, match="changed after this SDXL Tag was opened"):
        save_tag_record(_request(path, original, updated))

    assert path.read_bytes() == current
    assert not (tmp_path / "backups" / "tag-autosave").exists()


def test_pending_rule_conversion_holds_detached_tag_details_save(tmp_path):
    payload = _authority_payload()
    path, original = _write_authority(tmp_path, payload)
    updated = copy.deepcopy(payload["tags"][0])
    updated["display"] = "Unsaved Correction"
    admission = RulePairAdmission(tmp_path)
    admission.pending_root.mkdir()
    (admission.pending_root / "unknown-pending.json").write_text("{}", encoding="utf-8")

    request=replace(_request(path, original, updated),rule_pair_admission=admission)
    with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
        save_tag_record(request)

    assert path.read_bytes() == original
    assert not (tmp_path / "backups" / "tag-autosave").exists()


@pytest.mark.parametrize("mode",("record","aliases","semantics","modifiers"))
def test_pending_conversion_holds_every_tag_details_mode_before_writes(tmp_path,mode):
    payload=_authority_payload()
    path,original=_write_authority(tmp_path,payload)
    request=_details_request(tmp_path,path,original,payload["tags"][0],mode=mode)
    admission=RulePairAdmission(tmp_path)
    request=replace(request,record=replace(request.record,rule_pair_admission=admission))
    relationship_bytes=request.authorities.relationship_user.read_bytes()
    admission.pending_root.mkdir()
    (admission.pending_root/"unknown-pending.json").write_text("{}",encoding="utf-8")

    with pytest.raises(RuleConversionAdmissionError,match="recovery is pending"):
        save_tag_details(request)

    assert path.read_bytes()==original
    assert request.authorities.relationship_user.read_bytes()==relationship_bytes
    assert not (tmp_path/"backups"/"tag-autosave").exists()


def test_tag_details_rejects_mismatched_rule_pair_binding(tmp_path):
    payload=_authority_payload()
    path,original=_write_authority(tmp_path,payload)
    request=_details_request(tmp_path,path,original,payload["tags"][0])
    request=replace(request,record=replace(
        request.record,rule_pair_admission=RulePairAdmission(tmp_path/"other")))

    with pytest.raises(ValueError,match="does not match its rule-pair binding"):
        save_tag_details(request)
    assert path.read_bytes()==original
    assert not (tmp_path/"backups"/"tag-autosave").exists()


@pytest.mark.parametrize(
    ("record", "created", "payload_update", "message"),
    [
        ({"display": "No identity", "category": "test"}, False, {}, "no stable identity"),
        ({"id": "edited", "display": "Duplicate", "category": "test"}, True, {}, "identity changed"),
        (
            {"id": "retired", "display": "Retired", "category": "test"},
            True,
            {"removed_tag_ids": ["retired"]},
            "identity is retired",
        ),
        (
            {"id": "merged", "display": "Merged", "category": "test"},
            True,
            {"merged_tag_ids": {"merged": "edited"}},
            "identity is retired",
        ),
    ],
)
def test_invalid_or_retired_identities_are_rejected_without_writing(
    tmp_path, record, created, payload_update, message,
):
    payload = _authority_payload()
    payload.update(payload_update)
    path, original = _write_authority(tmp_path, payload)
    error = ValueError if "no stable identity" in message else RuntimeError

    with pytest.raises(error, match=message):
        save_tag_record(_request(path, original, record, created=created))

    assert path.read_bytes() == original
    assert not (tmp_path / "backups" / "tag-autosave").exists()


def test_save_failure_rolls_back_bytes_and_marks_recovery_manifest_restored(
    monkeypatch, tmp_path,
):
    payload = _authority_payload()
    path, original = _write_authority(tmp_path, payload)
    updated = copy.deepcopy(payload["tags"][0])
    updated["display"] = "This Write Must Roll Back"
    real_save = TagDatabase.save

    def save_then_corrupt_readback(database):
        real_save(database)
        corrupted = json.loads(database.path.read_text(encoding="utf-8"))
        corrupted["tags"][0]["display"] = "Corrupted After Save"
        database.path.write_text(json.dumps(corrupted) + "\n", encoding="utf-8")

    monkeypatch.setattr(TagDatabase, "save", save_then_corrupt_readback)

    with pytest.raises(RuntimeError, match="read-back verification"):
        save_tag_record(_request(path, original, updated))

    assert path.read_bytes() == original
    manifests = list((tmp_path / "backups" / "tag-autosave").glob("*/recovery.json"))
    assert len(manifests) == 1
    manifest = json.loads(manifests[0].read_text(encoding="utf-8"))
    assert manifest["status"] == "restored"
    assert (manifests[0].parent / "0_tags.json").read_bytes() == original


@pytest.mark.parametrize(
    ("mode", "changes", "assertion"),
    [
        (
            "aliases",
            {"aliases": ["alternate spelling"]},
            lambda result: result.services["tag_alias_service"].effective_for_tag("edited").aliases == ("alternate spelling",),
        ),
        (
            "semantics",
            {"parent_id": "untouched", "implies": [], "kinds": ["specificity"]},
            lambda result: result.services["tag_semantic_service"].effective_for_tag("edited").parent_id == "untouched",
        ),
        (
            "modifiers",
            {
                "attributes": ["blue"],
                "changes": [{
                    "group": "modifier_color",
                    "previous_value_ids": [],
                    "value_id": "blue",
                    "source": "manual_choice",
                }],
                "base_tag_id": "",
                "fingerprints": {"modifier_color": "missing"},
            },
            lambda result: (
                result.services["modifier_composition_service"] is not None
                and result.services["modifier_composition_service"].effective_for_tag("edited").by_family()["modifier_color"].value_id == "blue"
            ),
        ),
    ],
)
def test_full_tag_details_request_recovers_selected_alias_and_semantic_authority(
    tmp_path, mode, changes, assertion,
):
    payload = _authority_payload()
    authorities = _details_authorities(tmp_path)
    path, original = _write_authority(tmp_path/"user", payload)
    record = copy.deepcopy(payload["tags"][0])

    request=TagDetailsSaveRequest(_request(path,original,record),authorities,mode,json.dumps(changes))
    admission=RulePairAdmission(path.parent)
    request=replace(request,record=replace(request.record,rule_pair_admission=admission))
    result=save_tag_details(request)

    assert result.record_id == "edited"
    assert result.record_change is None
    assert assertion(result)
    assert result.database is not TagDatabase(path)
    assert result.database.rule_pair_admission==admission


def test_full_tag_details_rejects_same_size_same_mtime_category_replacement(tmp_path):
    payload = _authority_payload()
    path, original = _write_authority(tmp_path, payload)
    request = _details_request(tmp_path, path, original, payload["tags"][0])
    category_default = request.authorities.category_default
    before_stat = category_default.stat()
    original_category_bytes = category_default.read_bytes()
    replacement = original_category_bytes.replace(b'"Test"', b'"Best"')
    assert len(replacement) == len(original_category_bytes)
    category_default.write_bytes(replacement)
    os.utime(category_default, ns=(before_stat.st_atime_ns, before_stat.st_mtime_ns))

    with pytest.raises(RuntimeError, match="sources changed during this edit"):
        save_tag_details(request)

    assert path.read_bytes() == original
    assert not (tmp_path / "backups" / "tag-autosave").exists()


def test_relationship_change_after_alias_save_rejects_stale_final_result(monkeypatch, tmp_path):
    import core.tag_record_save as module

    payload = _authority_payload()
    path, original = _write_authority(tmp_path, payload)
    request = _details_request(
        tmp_path,
        path,
        original,
        payload["tags"][0],
        mode="aliases",
        changes={"aliases": ["alternate spelling"]},
    )
    real_load = module.load_tag_save_authority
    loads = 0

    def load_with_intervening_write(*args,**kwargs):
        nonlocal loads
        loads += 1
        if loads == 2:
            request.authorities.relationship_user.write_text(
                '{"schema_version": 1, "relationships": [], "external": true}\n',
                encoding="utf-8",
            )
        return real_load(*args,**kwargs)

    monkeypatch.setattr(module, "load_tag_save_authority", load_with_intervening_write)

    with pytest.raises(RuntimeError, match="saved, then changed before its result"):
        save_tag_details(request)


def test_optional_modifier_service_failure_does_not_block_plain_record_save(
    monkeypatch, tmp_path,
):
    import core.modifier_composition as composition_module

    payload = _authority_payload()
    path, original = _write_authority(tmp_path, payload)
    record = copy.deepcopy(payload["tags"][0])
    record["display"] = "Saved Without Modifier Service"

    class UnavailableModifierCompositionService:
        def __init__(self, *args, **kwargs):
            raise OSError("synthetic optional modifier service failure")

    monkeypatch.setattr(
        composition_module,
        "ModifierCompositionService",
        UnavailableModifierCompositionService,
    )
    request = _details_request(tmp_path, path, original, record)
    admission=RulePairAdmission(tmp_path)
    request=replace(request,record=replace(request.record,rule_pair_admission=admission))
    result = save_tag_details(request)

    assert TagDatabase(path).tags["edited"].display == "Saved Without Modifier Service"
    assert result.record_change is request.record
    assert result.database._loaded_bytes == path.read_bytes()
    assert result.database.rule_pair_admission==admission
    assert result.services["modifier_composition_service"] is None
    assert "synthetic optional modifier service failure" in result.services["modifier_composition_error"]


def test_load_releases_raw_list_slots_without_losing_nested_unknowns_or_provenance(tmp_path):
    payload = _authority_payload()
    payload["tags"][0]["provenance"] = [{
        "source": "reviewed synthetic fixture",
        "nested_receipt": {"review": ["exact", {"version": 1}]},
    }]
    payload["tags"][0]["future_nested"] = {
        "unknown": [{"preserve": True}, ["future", "shape"]],
    }
    path, original = _write_authority(tmp_path, payload)

    database = TagDatabase(path)

    assert path.read_bytes() == original
    assert database._loaded_bytes == original
    assert database.tags["edited"].provenance == payload["tags"][0]["provenance"]
    assert database.tags["edited"].extras["future_nested"] == payload["tags"][0]["future_nested"]

    database.save()

    saved = next(item for item in json.loads(path.read_text(encoding="utf-8"))["tags"] if item["id"] == "edited")
    assert saved["provenance"] == payload["tags"][0]["provenance"]
    assert saved["future_nested"] == payload["tags"][0]["future_nested"]


def test_load_duplicate_stable_ids_keeps_last_record_and_loaded_bytes_exact(tmp_path):
    payload = {
        "schema_version": TagDatabase.SCHEMA_VERSION,
        "tags": [
            {
                "id": "duplicate",
                "display": "First Record",
                "category": "test",
                "future": {"winner": False},
            },
            {
                "id": "duplicate",
                "display": "Last Record",
                "category": "test",
                "provenance": [{"source": "last raw slot"}],
                "future": {"winner": True, "nested": [1, 2]},
            },
        ],
        "merge_rules": [],
    }
    path, original = _write_authority(tmp_path, payload)

    database = TagDatabase(path)

    assert path.read_bytes() == original
    assert database._loaded_bytes == original
    assert tuple(database.tags) == ("duplicate",)
    assert database.tags["duplicate"].display == "Last Record"
    assert database.tags["duplicate"].provenance == [{"source": "last raw slot"}]
    assert database.tags["duplicate"].extras["future"] == {
        "winner": True,
        "nested": [1, 2],
    }
