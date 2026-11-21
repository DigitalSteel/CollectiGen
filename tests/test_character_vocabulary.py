from __future__ import annotations

from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from core import (
    AutomationRuleRepository,
    CategoryRegistry,
    CharacterDatabase,
    CharacterVocabularyResolver,
    DiscoveryRegistry,
    NewVocabularyItem,
    ReviewTaskDatabase,
    TagDatabase,
    VocabularyIntakeService,
    trailing_parenthetical_groups,
)
from core.tag_alias_relationships import (
    TagAliasPreflightError,publish_tag_alias_storage_authority,
)
from core.relationship_store import RelationshipStore
from core.tag_semantic_relationships import (
    effective_tag_semantic_links_from_index,
    tag_semantic_relationship_index,
)
from tools.audit_character_vocabulary import audit


def _knowledge(tmp_path: Path):
    tags = TagDatabase(tmp_path / "tags.json")
    source_tag = tags.add_known_tag("Example Work", category="copyright_series")
    hero_tag = tags.add_known_tag("Example Hero", category="character_identity")
    rival_tag = tags.add_known_tag("Second Rival", category="character_identity")
    tags.save()

    characters = CharacterDatabase(tmp_path / "characters")
    source = characters.add_series("Example Work", aliases=["EW"])
    hero = characters.add_character(
        "Example Hero", series_id=source.id, aliases=["Declared Hero Alias"],
    )
    rival = characters.add_character("Second Rival", series_id=source.id)
    return tags, characters, source, hero, rival, source_tag, hero_tag, rival_tag


def test_parenthetical_parser_preserves_meaning_for_review():
    assert trailing_parenthetical_groups("Hero (winter) (Example Work)") == (
        "Hero", ("winter", "Example Work"), False,
    )
    assert trailing_parenthetical_groups("forest (night)") == (
        "forest", ("night",), False,
    )
    assert trailing_parenthetical_groups("Hero (nested (value))")[2]


def test_character_vocabulary_resolves_exact_series_aware_and_variant_names(tmp_path):
    tags, characters, source, hero, _rival, source_tag, hero_tag, _rival_tag = _knowledge(tmp_path)
    resolver = CharacterVocabularyResolver(tags, characters)

    exact = resolver.resolve("Declared Hero Alias")
    assert exact.status == "exact"
    assert exact.category == "character_identity"
    assert exact.alias_target_id == hero_tag.id
    assert exact.character_id == hero.id and exact.source_id == source.id

    series_aware = resolver.resolve("Hero (EW)")
    assert series_aware.status == "series_aware"
    assert series_aware.alias_target_id == hero_tag.id
    assert series_aware.source_tag_id == source_tag.id

    variant = resolver.resolve("Hero (winter uniform) (EW)")
    assert variant.status == "variant_review"
    assert variant.category == "uncategorized"
    assert not variant.alias_target_id
    assert variant.base_character_tag_id == hero_tag.id
    assert variant.variant_groups == ("winter uniform",)

    assert resolver.resolve("forest (EW)").status == "none"
    assert resolver.resolve("Hero (unknown source)").status == "none"


def test_character_vocabulary_preserves_compatible_descendant_category(tmp_path):
    from core.paths import DEFAULTS_DIR

    tags, characters, _source, _hero, _rival, _source_tag, hero_tag, _rival_tag = _knowledge(tmp_path)
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json",
    )
    supporting_cast = categories.add("Supporting Cast", parent_id="character_identity")
    hero_tag.category = supporting_cast.id
    tags.apply_category_ordering(categories)
    tags.save()

    suggestion = CharacterVocabularyResolver(tags, characters, categories).resolve(
        "Declared Hero Alias",
    )

    assert categories.effective_semantic_role(supporting_cast.id) == "character_identity"
    assert suggestion.status == "exact"
    assert suggestion.category == supporting_cast.id
    assert suggestion.alias_target_id == hero_tag.id


def test_character_vocabulary_refuses_ambiguous_and_conflicting_targets(tmp_path):
    tags, characters, source, hero, _rival, _source_tag, hero_tag, _rival_tag = _knowledge(tmp_path)
    other = characters.add_character("Another Hero", series_id=source.id)
    ambiguous = CharacterVocabularyResolver(tags, characters).resolve("Hero (EW)")
    assert ambiguous.status == "ambiguous" and not ambiguous.alias_target_id

    other.knowledge_tag = {"tag_id": hero_tag.id, "status": "reviewed"}
    hero.knowledge_tag = {"tag_id": hero_tag.id, "status": "reviewed"}
    characters.save()
    conflicted = CharacterVocabularyResolver(tags, characters).resolve("Declared Hero Alias")
    assert conflicted.status == "unlinked"
    assert conflicted.category == "character_identity"
    assert not conflicted.alias_target_id


def test_vocabulary_intake_uses_character_resolution_as_review_only_proposal(tmp_path):
    tags, characters, _source, _hero, _rival, _source_tag, hero_tag, _rival_tag = _knowledge(tmp_path)
    def generic(value):
        variant = "winter uniform" in value.casefold()
        return SimpleNamespace(
            category="clothing" if variant else "uncategorized",
            confidence=0.99 if variant else 0.25,
            reason="Generic clothing match" if variant else "No generic match",
            concept_id=None, properties={}, pattern_id="", generic_tag="", parent_id=None,
        )
    suggestions = SimpleNamespace(suggest=generic)
    service = VocabularyIntakeService(
        tags,
        ReviewTaskDatabase(tmp_path / "tasks.json"),
        DiscoveryRegistry(tmp_path / "discovery.json"),
        suggestions,
        character_resolver=CharacterVocabularyResolver(tags, characters),
    )

    found = service.find_new({
        "Declared Hero Alias": 4,
        "Hero (winter uniform) (EW)": 3,
        "forest (EW)": 2,
    })
    by_name = {item.tag: item for item in found}
    character = by_name["Declared Hero Alias"]
    assert character.suggested_category == "character_identity"
    assert character.alias_target_id == hero_tag.id
    assert character.suggestion["character_resolution"]["status"] == "exact"
    assert tags.find("Declared Hero Alias") is None
    variant = by_name["Hero (winter uniform) (EW)"]
    assert variant.suggested_category == "uncategorized"
    assert not variant.alias_target_id
    assert by_name["forest (EW)"].suggested_category == "uncategorized"


def test_vocabulary_intake_excludes_metadata_only_description_fragments(tmp_path):
    tags=TagDatabase(tmp_path/"tags.json")
    service=VocabularyIntakeService(
        tags,
        ReviewTaskDatabase(tmp_path/"tasks.json"),
        DiscoveryRegistry(tmp_path/"discovery.json"),
        SimpleNamespace(suggest=lambda _value:SimpleNamespace(
            category="uncategorized",confidence=0.0,reason="",concept_id=None,
            properties={},pattern_id="",generic_tag="",parent_id=None,
        )),
    )
    counts={
        "background includes a wooden cabinet":4,
        "two young women standing close together":3,
        "sunlight filters through white curtains":2,
        "she looks surprised":1,
        "her intense expression and dynamic pose convey power and determination":2,
        "pink hearts float near her head":2,
        "com/evilugo":1,
        "holding gun with both hands":5,
        "mixed source sentence is retained":6,
    }
    sources={
        "background includes a wooden cabinet":["Image metadata"],
        "two young women standing close together":["Image metadata"],
        "sunlight filters through white curtains":["Image metadata"],
        "she looks surprised":["Image metadata"],
        "her intense expression and dynamic pose convey power and determination":["Metadata"],
        "pink hearts float near her head":["Metadata"],
        "com/evilugo":["Metadata"],
        "holding gun with both hands":["Image metadata"],
        "mixed source sentence is retained":["Image metadata","TXT caption"],
    }

    found=service.find_new(counts,tag_sources=sources)

    assert [item.tag for item in found]==[
        "mixed source sentence is retained","holding gun with both hands",
    ]


def test_vocabulary_ignore_records_explicit_intent_and_preserves_observation_count(tmp_path):
    defaults=tmp_path/"defaults"/"automation_rules.json"
    user=tmp_path/"user"/"automation_rules.json"
    defaults.parent.mkdir(parents=True)
    defaults.write_text("{}\n",encoding="utf-8")
    automation=AutomationRuleRepository(defaults,user)
    service=VocabularyIntakeService(
        TagDatabase(tmp_path/"tags.json"),
        ReviewTaskDatabase(tmp_path/"tasks.json"),
        DiscoveryRegistry(tmp_path/"discovery.json"),
        SimpleNamespace(),automation=automation,
    )

    assert service.ignore((
        NewVocabularyItem("junk fragment",3),
        NewVocabularyItem("junk fragment",7),
    ))==["junk fragment"]

    record=AutomationRuleRepository(defaults,user).user.data["ignore_rules"][0]
    assert record=={
        "tag":"junk fragment",
        "source":"library_vocabulary_intake",
        "created_at":record["created_at"],
        "intent":"reject_incoming_evidence",
        "seen_count":7,
    }


def test_reviewed_vocabulary_alias_is_saved_as_canonical_other_name(tmp_path):
    tags=TagDatabase(tmp_path/"tags.json")
    target=tags.add_known_tag("Example Hero",category="character_identity"); tags.save()
    defaults=tmp_path/"defaults"/"relationships.json"
    defaults.parent.mkdir(parents=True)
    defaults.write_text('{"schema_version":1,"relationships":[]}\n',encoding="utf-8")
    service=VocabularyIntakeService(
        tags,ReviewTaskDatabase(tmp_path/"tasks.json"),
        DiscoveryRegistry(tmp_path/"discovery.json"),SimpleNamespace(),
        default_relationships_path=defaults,
        user_relationships_path=tmp_path/"relationships.json",
    )
    item=NewVocabularyItem(
        "Hero Alias",3,sources=("TXT",),alias_target_id=target.id,
    )

    assert service.alias((item,))==["Hero Alias"]

    relationships=RelationshipStore(tmp_path/"relationships.json")
    alias=next(iter(relationships.relationships.values()))
    assert alias.kind=="identity_alias" and not alias.disabled
    assert alias.source_endpoint.label=="Hero Alias"
    assert alias.target_endpoints[0].id==target.id


def test_vocabulary_alias_preflight_blocks_removed_identity_before_saving(tmp_path):
    tags=TagDatabase(tmp_path/"tags.json")
    target=tags.add_known_tag("Example Hero",category="character_identity")
    removed=tags.add_known_tag("Retired Hero",category="character_identity")
    del tags.tags[removed.id]; tags.removed_tag_ids.add(removed.id)
    tags._rebuild_lookup(); tags.save()
    defaults=tmp_path/"defaults"/"relationships.json"
    defaults.parent.mkdir(parents=True)
    defaults.write_text('{"schema_version":1,"relationships":[]}\n',encoding="utf-8")
    service=VocabularyIntakeService(
        tags,ReviewTaskDatabase(tmp_path/"tasks.json"),
        DiscoveryRegistry(tmp_path/"discovery.json"),SimpleNamespace(),
        default_relationships_path=defaults,
        user_relationships_path=tmp_path/"relationships.json",
    )
    item=NewVocabularyItem("Retired Hero",3,alias_target_id=target.id)

    with pytest.raises(TagAliasPreflightError):
        service.alias((item,))

    assert TagDatabase(tags.path).find("Retired Hero") is None
    assert not (tmp_path/"relationships.json").exists()


def test_vocabulary_dialog_discloses_suggested_alias_without_preaccepting(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.vocabulary_dialog import NewVocabularyDialog

    app = QApplication.instance() or QApplication([])
    item = NewVocabularyItem(
        "Hero (EW)", 3, suggested_category="character_identity", confidence=0.98,
        suggestion={"reason": "Exact source-aware match."}, alias_target_id="hero_tag",
    )
    dialog = NewVocabularyDialog(
        [item],
        (("character_identity", "Character Identity"),),
        knowledge_choices=(("hero_tag", "Example Hero", ()),),
    )
    dialog.show(); app.processEvents()
    try:
        row = dialog.table.topLevelItem(0)
        assert row.text(0) == "Decide Later"
        assert row.text(5) == "Suggested: Example Hero"
        assert "Exact source-aware match" in row.toolTip(4)
        dialog._edit_cell(row, 5); app.processEvents()
        assert dialog.decisions()[dialog.ALIAS][0].alias_target_id == "hero_tag"
    finally:
        dialog.close(); app.processEvents()


def test_shipped_character_vocabulary_audit_is_report_only_and_keeps_reviewed_aliases():
    defaults = Path(__file__).resolve().parents[1] / "data" / "defaults"
    paths = tuple(defaults / name for name in (
        "character_variant_reviews.json", "community_tags.json", "characters.json",
        "series.json", "outfits.json", "relationships.json",
    ))
    before = {path: path.read_bytes() for path in paths}

    report = audit(defaults)

    assert report["mode"] == "report_only"
    assert report["bridge_rows"] == report["bridge_ready_or_linked"] == 3_225
    assert report["bridge_needs_review"] == 0
    assert report["bridge_findings"] == []
    assert report["reviewed_composite_count"] == 26
    assert report["reviewed_composites_valid"] == 26
    assert report["reviewed_composite_errors"] == []
    assert report["collection_component_errors"] == []
    assert report["composite_review_count"] == 0
    assert report["composite_candidates"] == []
    by_id = {item["variant_id"]: item for item in report["reviewed_composites"]}
    abigail = by_id["abigail_williams_swimsuit_foreigner_fate"]
    assert abigail["base_character_id"] == "abigail_williams_fate"
    assert abigail["qualifiers"] == ["swimsuit foreigner"]
    assert abigail["variant_type"] == "class_variant"
    assert abigail["status"] == "reviewed"
    assert sorted(item["variant_type"] for item in report["reviewed_composites"]).count("outfit") == 8
    assert sorted(item["variant_type"] for item in report["reviewed_composites"]).count("ascension") == 8
    assert sorted(item["variant_type"] for item in report["reviewed_composites"]).count("class_variant") == 8
    assert sorted(item["variant_type"] for item in report["reviewed_composites"]).count("form") == 2
    assert {path: path.read_bytes() for path in paths} == before

    tags = TagDatabase(defaults / "community_tags.json")
    relationships = tuple(
        RelationshipStore(defaults / "relationships.json").relationships.values()
    )
    publish_tag_alias_storage_authority(tags, relationships)
    semantic_index = tag_semantic_relationship_index(relationships)
    characters = CharacterDatabase(defaults, recover_interrupted=False)
    assert not (defaults / ".character-knowledge.lock").exists()
    assert len(characters.characters) == 2_632
    assert len(characters.outfits) == 128

    class_variant_id = "abigail_williams_swimsuit_foreigner_fate"
    assert class_variant_id not in characters.outfits
    reviewed_variant = characters.characters[class_variant_id]
    assert reviewed_variant.base_character_id == "abigail_williams_fate"
    assert reviewed_variant.variant_type == "class_variant"
    assert reviewed_variant.knowledge_tag["tag_id"] == class_variant_id
    reviewed_tag = tags.tags[class_variant_id]
    assert reviewed_tag.category == "character_identity"
    assert reviewed_tag.parent_id is None
    assert effective_tag_semantic_links_from_index(
        reviewed_tag,semantic_index,
    ).parent_id == "abigail_williams_fate"

    outfit_id = "abigail_williams_traveling_outfit_fate"
    assert outfit_id not in characters.characters
    reviewed_outfit = characters.outfits[outfit_id]
    assert reviewed_outfit.character_ids == ["abigail_williams_fate"]
    assert reviewed_outfit.knowledge_tag["tag_id"] == outfit_id
    outfit_tag = tags.tags[outfit_id]
    assert outfit_tag.category == "character_outfit"
    assert outfit_tag.parent_id is None
    assert effective_tag_semantic_links_from_index(
        outfit_tag,semantic_index,
    ).parent_id == "abigail_williams_fate"
    assert tags.find("michiru (bna)").id == "kagemori_michiru"
    assert tags.find("BNA").id == "brand_new_animal"
    assert "Michiru" in characters.characters["kagemori_michiru"].aliases
    assert "BNA" in characters.series["brand_new_animal"].aliases


def test_character_vocabulary_audit_cli_fails_closed_on_bridge_findings(
    monkeypatch,capsys,
):
    import tools.audit_character_vocabulary as audit_module

    monkeypatch.setattr(sys,"argv",["audit_character_vocabulary.py"])
    monkeypatch.setattr(audit_module,"audit",lambda _defaults:{
        "mode":"report_only",
        "bridge_needs_review":1,
        "bridge_findings":[{"entity_id":"needs_review"}],
        "reviewed_composite_errors":[],
        "collection_component_errors":[],
        "reviewed_composites":[],
        "composite_candidates":[],
    })

    assert audit_module.main()==1
    assert '"bridge_needs_review": 1' in capsys.readouterr().out
