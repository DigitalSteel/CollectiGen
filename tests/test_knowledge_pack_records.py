import json
import time
import zipfile
from pathlib import Path

import pytest

from core.default_sync import sync_promoted_defaults
from core.knowledge_pack import (
    export_knowledge_pack,
    import_knowledge_pack,
    plan_knowledge_pack_import,
)
from core.consumer_policies import (
    EXACT_TAG,RELATIONSHIP_KIND,SEARCH_ORGANIZATION,ConsumerPolicyRecord,
    consumer_policy_record_id,
)


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _root(path: Path) -> Path:
    defaults = path / "data" / "defaults"
    user = path / "data" / "user"
    defaults.mkdir(parents=True)
    user.mkdir(parents=True)
    _write(defaults / "foundation_tags.json", {
        "schema_version": 5,
        "tags": [
            {"id": "blue", "display": "blue", "category": "colors"},
            {"id": "red", "display": "red", "category": "colors"},
            {"id": "purple", "display": "purple", "category": "colors"},
        ],
        "merge_rules": [],
    })
    _write(defaults / "community_tags.json", {"schema_version": 1, "tags": []})
    _write(defaults / "promoted_tags.json", {
        "schema_version": 1,
        "tags": [],
        "merge_rules": [{
            "id": "rule_color_mix",
            "source_tags": ["blue", "red"],
            "target_tag": "purple",
        }],
        "removed_tag_ids": [],
        "merged_tag_ids": {},
    })
    _write(defaults / "categories.json", {
        "schema_version": 5,
        "categories": [{
            "id": "colors", "name": "Colors", "description": "Shipped colors",
            "color": "#112233", "color_policy": "own",
        }],
    })
    _write(defaults / "patterns.json", {
        "schema_version": 1,
        "patterns": [{
            "id": "color_word", "name": "Color word", "regex": "blue|red",
            "category": "colors", "enabled": True,
        }],
    })
    _write(defaults / "series.json", {
        "schema_version": 3,
        "series": [{"id": "main_source", "name": "Main Source"}],
    })
    _write(defaults / "characters.json", {
        "schema_version": 5,
        "characters": [{
            "id": "hero", "name": "Hero", "series_id": "main_source",
            "identity_type": "canonical",
        }],
    })
    _write(defaults / "outfits.json", {
        "schema_version": 3,
        "outfits": [{
            "id": "hero_coat", "name": "Hero Coat",
            "series_id": "main_source", "character_ids": ["hero"],
        }],
    })
    _write(defaults / "relationships.json", {
        "schema_version": 1, "relationships": [],
    })
    sync_promoted_defaults(defaults, user)
    return path


def _make_complete_user_patch(root: Path) -> None:
    user = root / "data" / "user"
    tags = _read(user / "tags.json")
    next(item for item in tags["tags"] if item["id"] == "blue")["notes"] = "Reviewed blue"
    tags["tags"].append({
        "id": "teal", "display": "teal", "category": "personal_colors",
        "future_tag_field": {"kept": True},
    })
    tags["merge_rules"] = [
        item for item in tags["merge_rules"] if item["id"] != "rule_color_mix"
    ]
    tags["merge_rules"].append({
        "id": "rule_teal_blue", "source_tags": ["teal", "blue"],
        "target_tag": "purple", "future_rule_field": "kept",
    })
    tags["disabled_default_merge_rule_ids"] = ["rule_color_mix"]
    _write(user / "tags.json", tags)

    _write(user / "categories.json", {
        "schema_version": 5,
        "categories": [
            {
                "id": "colors", "name": "Colors", "description": "Reviewed colors",
                "color": "#112233", "color_policy": "own",
            },
            {
                "id": "personal_colors", "name": "Personal colors",
                "future_category_field": ["kept"],
            },
        ],
        "disabled_default_ids": [],
    })
    _write(user / "patterns.json", {
        "schema_version": 1,
        "patterns": [{
            "id": "teal_word", "name": "Teal word", "regex": "teal",
            "category": "personal_colors", "future_pattern_field": True,
        }],
        "disabled_default_ids": ["color_word"],
    })

    series = _read(user / "series.json")
    series["series"][0]["original_style_tags"] = ["reviewed style"]
    series["series"].append({
        "id": "side_source", "name": "Side Source", "future_source_field": 7,
    })
    _write(user / "series.json", series)

    characters = _read(user / "characters.json")
    characters["characters"][0]["creator"] = "Reviewed creator"
    characters["characters"].append({
        "id": "side_hero", "name": "Side Hero", "series_id": "side_source",
        "identity_type": "canonical", "future_character_field": {"kept": True},
    })
    _write(user / "characters.json", characters)

    outfits = _read(user / "outfits.json")
    outfits["outfits"][0]["style_tags"] = ["formal"]
    outfits["outfits"].append({
        "id": "side_coat", "name": "Side Coat", "series_id": "side_source",
        "character_ids": ["side_hero"], "future_outfit_field": "kept",
    })
    _write(user / "outfits.json", outfits)


def test_schema_eight_round_trips_every_non_relationship_record_lifecycle(tmp_path):
    source = _root(tmp_path / "source")
    destination = _root(tmp_path / "destination")
    _make_complete_user_patch(source)

    pack = export_knowledge_pack(source, source / "records.zip")
    with zipfile.ZipFile(pack) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        tags_patch = json.loads(archive.read("data/user/tags.json"))
    assert manifest["schema_version"] == 8
    assert tags_patch["record_base_fingerprints"]["tags"]["blue"] != "missing"
    assert tags_patch["record_base_fingerprints"]["tags"]["teal"] == "missing"
    assert tags_patch["disabled_default_merge_rule_ids"] == ["rule_color_mix"]

    plan = plan_knowledge_pack_import(destination, pack)
    assert plan.can_apply
    outcomes = {(item.kind, item.stable_id): item.outcome for item in plan.record_decisions}
    assert outcomes[("tag", "blue")] == "override"
    assert outcomes[("tag", "teal")] == "add"
    assert outcomes[("merge_rule", "rule_color_mix")] == "disable_default"
    assert outcomes[("pattern", "color_word")] == "disable_default"
    assert outcomes[("category", "colors")] == "override"
    assert outcomes[("series", "main_source")] == "override"
    assert outcomes[("character", "hero")] == "override"
    assert outcomes[("outfit", "hero_coat")] == "override"

    result = import_knowledge_pack(destination, pack, plan=plan)
    assert result["tags"]["added"] == 1
    assert result["tags"]["overridden"] == 1
    assert result["merge_rules"]["disabled_defaults"] == 1
    assert result["patterns"]["disabled_defaults"] == 1
    assert result["categories"]["overridden"] == 1
    assert result["series"]["overridden"] == 1
    assert result["characters"]["overridden"] == 1
    assert result["outfits"]["overridden"] == 1
    assert result["backup"]["path"]

    tags = _read(destination / "data" / "user" / "tags.json")
    assert next(item for item in tags["tags"] if item["id"] == "teal")[
        "future_tag_field"
    ] == {"kept": True}
    assert tags["disabled_default_merge_rule_ids"] == ["rule_color_mix"]
    assert all(item["id"] != "rule_color_mix" for item in tags["merge_rules"])
    categories = _read(destination / "data" / "user" / "categories.json")
    assert next(
        item for item in categories["categories"] if item["id"] == "personal_colors"
    )["future_category_field"] == ["kept"]

    repeated = plan_knowledge_pack_import(destination, pack)
    assert repeated.can_apply
    assert repeated.record_decisions
    assert {item.outcome for item in repeated.record_decisions} == {"already_present"}
    unchanged = import_knowledge_pack(destination, pack, plan=repeated)
    assert unchanged["backup"]["path"] == ""


def test_record_patch_holds_when_default_base_or_local_override_diverged(tmp_path):
    source = _root(tmp_path / "source")
    changed_default = _root(tmp_path / "changed-default")
    local_override = _root(tmp_path / "local-override")
    _write(source / "data" / "user" / "categories.json", {
        "schema_version": 5,
        "categories": [{
            "id": "colors", "name": "Colors", "description": "Pack review",
            "color": "#112233", "color_policy": "own",
        }],
        "disabled_default_ids": [],
    })
    pack = export_knowledge_pack(source, source / "category-override.zip")

    defaults = _read(changed_default / "data" / "defaults" / "categories.json")
    defaults["categories"][0]["description"] = "New shipped revision"
    _write(changed_default / "data" / "defaults" / "categories.json", defaults)
    changed_plan = plan_knowledge_pack_import(changed_default, pack)
    changed = next(item for item in changed_plan.record_decisions if item.kind == "category")
    assert changed.outcome == "hold"
    assert "shipped default changed" in changed.reason

    _write(local_override / "data" / "user" / "categories.json", {
        "schema_version": 5,
        "categories": [{
            "id": "colors", "name": "Colors", "description": "My local review",
            "color": "#112233", "color_policy": "own",
        }],
        "disabled_default_ids": [],
    })
    local_plan = plan_knowledge_pack_import(local_override, pack)
    local = next(item for item in local_plan.record_decisions if item.kind == "category")
    assert local.outcome == "hold"
    assert "different local Category" in local.reason


def test_record_dependencies_and_semantic_identities_remap_cross_install(tmp_path):
    source = _root(tmp_path / "source")
    destination = _root(tmp_path / "destination")
    source_user = source / "data" / "user"
    destination_user = destination / "data" / "user"

    source_records = {
        "categories.json": ("categories", [{"id": "source_group", "name": "Shared group"}]),
        "patterns.json": ("patterns", [{
            "id": "source_pattern", "name": "Shared pattern", "regex": "shared",
            "category": "source_group",
        }]),
        "series.json": ("series", [{"id": "source_work", "name": "Shared Work"}]),
        "characters.json": ("characters", [{
            "id": "source_hero", "name": "Shared Hero", "series_id": "source_work",
            "identity_type": "canonical",
        }]),
        "outfits.json": ("outfits", [{
            "id": "source_coat", "name": "Shared Coat", "series_id": "source_work",
            "character_ids": ["source_hero"],
        }]),
    }
    destination_records = {
        "categories.json": ("categories", [{"id": "local_group", "name": "Shared group"}]),
        "patterns.json": ("patterns", [{
            "id": "local_pattern", "name": "Shared pattern", "regex": "shared",
            "category": "local_group",
        }]),
        "series.json": ("series", [{"id": "local_work", "name": "Shared Work"}]),
        "characters.json": ("characters", [{
            "id": "local_hero", "name": "Shared Hero", "series_id": "local_work",
            "identity_type": "canonical",
        }]),
        "outfits.json": ("outfits", [{
            "id": "local_coat", "name": "Shared Coat", "series_id": "local_work",
            "character_ids": ["local_hero"],
        }]),
    }
    for filename, (key, records) in source_records.items():
        _write(source_user / filename, {
            "schema_version": 5, key: records, "disabled_default_ids": [],
        })
    for filename, (key, records) in destination_records.items():
        _write(destination_user / filename, {
            "schema_version": 5, key: records, "disabled_default_ids": [],
        })
    source_tags = _read(source_user / "tags.json")
    source_tags["tags"].append({
        "id": "source_shared", "display": "shared tag", "category": "source_group",
    })
    source_tags["merge_rules"].append({
        "id": "source_rule", "source_tags": ["shared tag", "blue"],
        "target_tag": "purple",
    })
    _write(source_user / "tags.json", source_tags)
    destination_tags = _read(destination_user / "tags.json")
    destination_tags["tags"].append({
        "id": "local_shared", "display": "shared tag", "category": "local_group",
    })
    destination_tags["merge_rules"].append({
        "id": "local_rule", "source_tags": ["shared tag", "blue"],
        "target_tag": "purple",
    })
    _write(destination_user / "tags.json", destination_tags)

    pack = export_knowledge_pack(source, source / "remap.zip")
    plan = plan_knowledge_pack_import(destination, pack)
    assert plan.can_apply
    selected = {
        item.kind: (item.stable_id, item.outcome) for item in plan.record_decisions
        if item.label.casefold().startswith("shared") or item.kind == "merge_rule"
    }
    assert selected["tag"] == ("local_shared", "already_present")
    assert selected["category"] == ("local_group", "already_present")
    assert selected["pattern"] == ("local_pattern", "already_present")
    assert selected["series"] == ("local_work", "already_present")
    assert selected["character"] == ("local_hero", "already_present")
    assert selected["outfit"] == ("local_coat", "already_present")
    assert selected["merge_rule"] == ("local_rule", "already_present")


def test_schema_seven_record_import_remains_legacy_compatible(tmp_path):
    source = _root(tmp_path / "source")
    destination = _root(tmp_path / "destination")
    tags = _read(source / "data" / "user" / "tags.json")
    tags["tags"].append({"id": "teal", "display": "teal", "category": "colors"})
    _write(source / "data" / "user" / "tags.json", tags)
    current = export_knowledge_pack(source, source / "current.zip")
    legacy = source / "legacy.zip"
    with zipfile.ZipFile(current, "r") as incoming, zipfile.ZipFile(
        legacy, "w", zipfile.ZIP_DEFLATED
    ) as outgoing:
        for name in incoming.namelist():
            payload = incoming.read(name)
            if name == "manifest.json":
                manifest = json.loads(payload)
                manifest["schema_version"] = 7
                payload = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
            outgoing.writestr(name, payload)

    plan = plan_knowledge_pack_import(destination, legacy)
    assert plan.can_apply
    assert not plan.record_decisions
    result = import_knowledge_pack(destination, legacy, plan=plan)
    assert result["tags"]["added"] == 1
    assert any(
        item["id"] == "teal"
        for item in _read(destination / "data" / "user" / "tags.json")["tags"]
    )


def test_twenty_thousand_record_preview_is_exact_and_bounded(tmp_path):
    source = _root(tmp_path / "source")
    destination = _root(tmp_path / "destination")
    tags = _read(source / "data" / "user" / "tags.json")
    tags["tags"].extend(
        {
            "id": f"portable_{index:05d}",
            "display": f"Portable {index:05d}",
            "category": "colors",
        }
        for index in range(20_000)
    )
    _write(source / "data" / "user" / "tags.json", tags)
    pack = export_knowledge_pack(source, source / "large.zip")

    started = time.perf_counter()
    plan = plan_knowledge_pack_import(destination, pack)
    elapsed = time.perf_counter() - started

    tag_decisions = [item for item in plan.record_decisions if item.kind == "tag"]
    assert plan.can_apply
    assert len(tag_decisions) == 20_000
    assert all(item.outcome == "add" for item in tag_decisions)
    assert elapsed < 10.0

    tags["tags"].append({
        "id": "portable_over_limit",
        "display": "Portable over limit",
        "category": "colors",
    })
    _write(source / "data" / "user" / "tags.json", tags)
    with pytest.raises(ValueError, match="20,000 non-relationship"):
        export_knowledge_pack(source, source / "too-large.zip")


def _consumer_policy(selector_type,selector_id,mode="discover_related",**extras):
    return ConsumerPolicyRecord(
        consumer_policy_record_id(selector_type,selector_id,SEARCH_ORGANIZATION),
        selector_type,selector_id,SEARCH_ORGANIZATION,mode,
        "Reviewed portable policy.",layer="user",reviewed=True,
        extras=extras,
    ).to_dict()


def test_schema_nine_round_trips_optional_consumer_policy_patch(tmp_path):
    source=_root(tmp_path/"source"); destination=_root(tmp_path/"destination")
    policy=_consumer_policy(
        RELATIONSHIP_KIND,"specificity",future_policy_field={"kept":True},
    )
    _write(source/"data"/"user"/"consumer_policies.json",{
        "schema_version":1,"policy_version":1,"layer":"user",
        "future_local_root":{"preserved_at_source":True},"policies":[policy],
    })

    pack=export_knowledge_pack(source,source/"policy.zip")
    with zipfile.ZipFile(pack) as archive:
        manifest=json.loads(archive.read("manifest.json"))
        patch=json.loads(archive.read("data/user/consumer_policies.json"))
    assert manifest["schema_version"]==9
    assert patch["policies"][0]["future_policy_field"]=={"kept":True}

    plan=plan_knowledge_pack_import(destination,pack)
    decision=next(item for item in plan.record_decisions if item.kind=="consumer_policy")
    assert plan.can_apply
    assert decision.outcome=="add"
    result=import_knowledge_pack(destination,pack,plan=plan)
    restored=_read(destination/"data"/"user"/"consumer_policies.json")
    assert result["consumer_policies"]["added"]==1
    assert restored["layer"]=="user"
    assert restored["future_local_root"]=={"preserved_at_source":True}
    assert restored["policies"][0]["future_policy_field"]=={"kept":True}


def test_consumer_policy_pack_remaps_exact_tag_and_holds_local_override(tmp_path):
    source=_root(tmp_path/"source"); destination=_root(tmp_path/"destination")
    source_tags=_read(source/"data"/"user"/"tags.json")
    source_tags["tags"].append({"id":"source_teal","display":"teal","category":"colors"})
    _write(source/"data"/"user"/"tags.json",source_tags)
    local_tags=_read(destination/"data"/"user"/"tags.json")
    local_tags["tags"].append({"id":"local_teal","display":"teal","category":"colors"})
    _write(destination/"data"/"user"/"tags.json",local_tags)
    source_policy=_consumer_policy(EXACT_TAG,"source_teal","canonicalize_identity")
    _write(source/"data"/"user"/"consumer_policies.json",{
        "schema_version":1,"layer":"user","policies":[source_policy],
    })
    pack=export_knowledge_pack(source,source/"tag-policy.zip")
    plan=plan_knowledge_pack_import(destination,pack)
    decision=next(item for item in plan.record_decisions if item.kind=="consumer_policy")
    assert decision.outcome=="add"
    assert decision.stable_id==consumer_policy_record_id(EXACT_TAG,"local_teal",SEARCH_ORGANIZATION)
    import_knowledge_pack(destination,pack,plan=plan)
    restored=_read(destination/"data"/"user"/"consumer_policies.json")["policies"][0]
    assert restored["selector"]["id"]=="local_teal"

    source_policy["mode"]="discover_related"
    _write(source/"data"/"user"/"consumer_policies.json",{
        "schema_version":1,"layer":"user","policies":[source_policy],
    })
    changed=export_knowledge_pack(source,source/"changed-tag-policy.zip")
    changed_plan=plan_knowledge_pack_import(destination,changed)
    changed_decision=next(item for item in changed_plan.record_decisions if item.kind=="consumer_policy")
    assert changed_decision.outcome=="hold"
    assert "different local Consumer policy" in changed_decision.reason


def test_malformed_or_downgraded_policy_section_holds_the_whole_pack(tmp_path):
    source=_root(tmp_path/"source"); destination=_root(tmp_path/"destination")
    _write(source/"data"/"user"/"consumer_policies.json",{
        "schema_version":1,"layer":"user",
        "policies":[_consumer_policy(RELATIONSHIP_KIND,"specificity")],
    })
    pack=export_knowledge_pack(source,source/"policy.zip")
    tampered=source/"tampered.zip"
    with zipfile.ZipFile(pack) as archive:
        files={name:archive.read(name) for name in archive.namelist()}
    policy=json.loads(files["data/user/consumer_policies.json"])
    policy["policies"][0]["consumer"]="future_consumer"
    files["data/user/consumer_policies.json"]=(json.dumps(policy)+"\n").encode()
    manifest=json.loads(files["manifest.json"])
    files["manifest.json"]=(json.dumps(manifest)+"\n").encode()
    with zipfile.ZipFile(tampered,"w",zipfile.ZIP_DEFLATED) as archive:
        for name,payload in files.items():archive.writestr(name,payload)
    plan=plan_knowledge_pack_import(destination,tampered)
    assert not plan.can_apply
    assert any("consumer-policy patch is not safe" in issue for issue in plan.issues)

    manifest["schema_version"]=8
    files["manifest.json"]=(json.dumps(manifest)+"\n").encode()
    downgraded=source/"downgraded.zip"
    with zipfile.ZipFile(downgraded,"w",zipfile.ZIP_DEFLATED) as archive:
        for name,payload in files.items():archive.writestr(name,payload)
    downgraded_plan=plan_knowledge_pack_import(destination,downgraded)
    assert not downgraded_plan.can_apply
    assert any("schema 9" in issue for issue in downgraded_plan.issues)
