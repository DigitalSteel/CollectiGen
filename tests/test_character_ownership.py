from __future__ import annotations

import pytest

from core import (
    CharacterAnnotation,
    CharacterDatabase,
    CharacterOwnershipError,
    CharacterOwnershipService,
    ImageAnnotation,
    TagDatabase,
)
from core.tag_collection import normalize_tag


def _knowledge(tmp_path):
    tags=TagDatabase(tmp_path/"tags.json")
    source_tag=tags.add_known_tag(
        "Example Work",category="copyright_series",
    )
    hero_tag=tags.add_known_tag(
        "Example Hero",category="character_identity",
    )
    rival_tag=tags.add_known_tag(
        "Example Rival",category="character_identity",
    )
    outfit_tag=tags.add_known_tag(
        "Winter Outfit",category="character_outfit",
    )
    hair_tag=tags.add_known_tag("long hair",category="appearance_body")
    characters=CharacterDatabase(tmp_path/"characters")
    characters.load()
    source=characters.add_series("Example Work")
    hero=characters.add_character("Example Hero",series_id=source.id)
    rival=characters.add_character("Example Rival",series_id=source.id)
    outfit=characters.add_outfit(
        "Winter Outfit",character_ids=[hero.id],series_id=source.id,
    )
    source.knowledge_tag={"tag_id":source_tag.id,"status":"reviewed"}
    hero.knowledge_tag={"tag_id":hero_tag.id,"status":"reviewed"}
    rival.knowledge_tag={"tag_id":rival_tag.id,"status":"reviewed"}
    outfit.knowledge_tag={"tag_id":outfit_tag.id,"status":"reviewed"}
    records=(source_tag,hero_tag,rival_tag,outfit_tag,hair_tag)
    return tags,characters,hero,rival,outfit,records


def _annotation(records):
    annotation=ImageAnnotation("example.png")
    annotation.sdxl_tags=[record.display for record in records]
    annotation.tag_identities={
        normalize_tag(record.display):record.id for record in records
    }
    return annotation


def test_owner_review_requires_confirmed_stable_identity_and_fact_links(tmp_path):
    tags,characters,hero,rival,_outfit,records=_knowledge(tmp_path)
    source_tag,hero_tag,rival_tag,outfit_tag,hair_tag=records
    annotation=_annotation(records)
    service=CharacterOwnershipService(tags,characters)

    view=service.analyze(annotation,annotation.all_structured_tags())

    assert {(owner.tag_id,owner.character_id,owner.existing) for owner in view.owners}=={
        (hero_tag.id,hero.id,False),(rival_tag.id,rival.id,False),
    }
    assert {(fact.tag_id,fact.role) for fact in view.facts}=={
        (outfit_tag.id,"character_outfit"),(hair_tag.id,"appearance_body"),
    }
    assert source_tag.id not in {fact.tag_id for fact in view.facts}
    annotation.tag_identities.pop(normalize_tag(rival_tag.display))

    incomplete=service.analyze(annotation,annotation.all_structured_tags())

    assert {owner.character_id for owner in incomplete.owners}=={hero.id}


def test_owner_review_builds_one_bounded_typed_link_index(monkeypatch,tmp_path):
    tags,characters,_hero,_rival,_outfit,records=_knowledge(tmp_path)
    annotation=_annotation(records)
    calls=[]
    original=characters.effective_knowledge_tag

    def counted(kind,entity_id):
        calls.append((kind,entity_id))
        return original(kind,entity_id)

    monkeypatch.setattr(characters,"effective_knowledge_tag",counted)
    service=CharacterOwnershipService(tags,characters)
    values=annotation.all_structured_tags()*20

    view=service.analyze(annotation,values)

    assert len(view.owners)==2
    assert len(view.facts)==2
    assert len(calls)==len(characters.characters)+len(characters.outfits)


def test_exact_fact_owner_can_be_created_changed_and_cleared_without_tag_loss(
    tmp_path,
):
    tags,characters,hero,rival,_outfit,records=_knowledge(tmp_path)
    *_other,hair_tag=records
    annotation=_annotation(records)
    service=CharacterOwnershipService(tags,characters)
    values=annotation.all_structured_tags()
    initial=service.analyze(annotation,values)
    hero_key=next(
        owner.key for owner in initial.owners if owner.character_id==hero.id
    )

    assert service.set_fact_owners(
        annotation,values,fact_tag_id=hair_tag.id,
        owner_keys=(hero_key,),group="appearance",
    )
    assert len(annotation.characters)==1
    assert annotation.characters[0].character_id==hero.id
    assert annotation.characters[0].tags["appearance"]==[hair_tag.display]
    assert hair_tag.display not in annotation.sdxl_tags
    assert hair_tag.display in annotation.all_structured_tags()
    assert annotation.tag_identities[normalize_tag(hair_tag.display)]==hair_tag.id

    changed=service.analyze(annotation,annotation.all_structured_tags())
    rival_key=next(
        owner.key for owner in changed.owners if owner.character_id==rival.id
    )
    assert service.set_fact_owners(
        annotation,annotation.all_structured_tags(),fact_tag_id=hair_tag.id,
        owner_keys=(rival_key,),group="other",
    )
    assert len(annotation.characters)==1
    assert annotation.characters[0].character_id==rival.id
    assert annotation.characters[0].tags["other"]==[hair_tag.display]

    current=service.analyze(annotation,annotation.all_structured_tags())
    current_hair=next(item for item in current.facts if item.tag_id==hair_tag.id)
    assert service.set_fact_owners(
        annotation,annotation.all_structured_tags(),fact_tag_id=hair_tag.id,
        owner_keys=(),group="",
    )
    assert current_hair.owner_keys
    assert not annotation.characters
    assert hair_tag.display in annotation.sdxl_tags
    assert annotation.all_structured_tags().count(hair_tag.display)==1


def test_outfit_owner_uses_typed_relationship_and_keeps_tag_rooted_fact(tmp_path):
    tags,characters,hero,rival,outfit,records=_knowledge(tmp_path)
    _source_tag,_hero_tag,_rival_tag,outfit_tag,_hair_tag=records
    annotation=_annotation(records)
    service=CharacterOwnershipService(tags,characters)
    view=service.analyze(annotation,annotation.all_structured_tags())
    owner_keys=tuple(
        owner.key for owner in view.owners
        if owner.character_id in {hero.id,rival.id}
    )

    assert service.set_fact_owners(
        annotation,annotation.all_structured_tags(),
        fact_tag_id=outfit_tag.id,owner_keys=owner_keys,
    )

    assert {item.character_id for item in annotation.characters}=={hero.id,rival.id}
    assert all(item.outfit_ids==[outfit.id] for item in annotation.characters)
    assert outfit_tag.display in annotation.sdxl_tags
    current=service.analyze(annotation,annotation.all_structured_tags())
    outfit_fact=next(item for item in current.facts if item.tag_id==outfit_tag.id)
    assert len(outfit_fact.owner_keys)==2
    assert outfit_fact.owner_groups==("clothing",)


def test_owner_review_preserves_unrelated_legacy_context_and_requires_group(tmp_path):
    tags,characters,hero,_rival,_outfit,records=_knowledge(tmp_path)
    *_other,hair_tag=records
    annotation=_annotation(records)
    annotation.characters=[CharacterAnnotation.from_dict({
        "id":"unidentified","slot":7,"role":"background",
        "tags":{"appearance":[hair_tag.display]},
        "future_owner":{"keep":True},
    },1)]
    before=annotation.characters[0].to_dict()
    service=CharacterOwnershipService(tags,characters)
    view=service.analyze(annotation,annotation.all_structured_tags())
    hair=next(item for item in view.facts if item.tag_id==hair_tag.id)
    hero_key=next(
        owner.key for owner in view.owners if owner.character_id==hero.id
    )
    assert hair.preserved_owner_count==1

    with pytest.raises(CharacterOwnershipError,match="Choose the Character fact group"):
        service.set_fact_owners(
            annotation,annotation.all_structured_tags(),
            fact_tag_id=hair_tag.id,owner_keys=(hero_key,),group="",
        )
    assert service.set_fact_owners(
        annotation,annotation.all_structured_tags(),
        fact_tag_id=hair_tag.id,owner_keys=(hero_key,),group="appearance",
    )
    preserved=next(item for item in annotation.characters if item.id=="unidentified")
    added=next(item for item in annotation.characters if item.character_id==hero.id)
    assert preserved.to_dict()==before
    assert added.tags["appearance"]==[hair_tag.display]
