from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter

import pytest

from core.ai_interrogation import InterrogationResult, TagPrediction, result_to_evidence
from core.annotation import AIEvidence, ImageAnnotation, SCHEMA_VERSION
from core.automation_rules import AutomationEngine
from core.automation_templates import concrete_sdxl_tags, has_automation_placeholder
from core.batch_preparation import BatchPreparationService
from core.caption_import import looks_like_metadata_prose_fragment,parse_generated_caption
from core.image_record import ImageRecord
from core.dataset_index import CachedImageRecord, DatasetIndex, _typed_cache_values
from core.dataset_manager import DatasetManager
from core.evidence_query import EvidenceQueryService
from core.conflict_rules import ConflictRule, ConflictRuleEngine
from core.export_profile import ExportProfile
from core.image_knowledge_reconciliation import ImageKnowledgeReconciliationService
from core.query_engine import DatasetQueryEngine
from core.metadata_sync import MetadataSyncService
from core.typed_boundary import audit_typed_boundary
from core.typed_boundary import typed_tag_sources
from core.tag_database import TagDatabase
from core.tag_collection import normalize_tag
from core.batch_preparation import BatchPreparationService


CORPUS = Path(__file__).parent / "fixtures" / "image_knowledge" / "typed_caption_corpus.json"


@pytest.mark.parametrize("case", json.loads(CORPUS.read_text(encoding="utf-8")), ids=lambda case: case["id"])
def test_external_caption_corpus_has_three_way_typed_classification(case):
    parsed = parse_generated_caption(case["text"], known_tags=case["known_tags"])

    assert parsed.raw_text == case["text"]
    assert parsed.sdxl_tags == case["tags"]
    assert parsed.plain_language == case["prose"]
    assert parsed.ambiguous_fragments == case["ambiguous"]
    assert not parsed.app_owned_projection


def test_app_owned_txt_uses_recorded_typed_projection_not_heuristics(tmp_path):
    image = tmp_path / "owned.png"
    image.write_bytes(b"image")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["phrase shaped tag", "another sentence shaped tag"]
    record.annotation.plain_language = ["short prose"]
    record.export_caption(force=True)

    assert record.sidecar_path.exists()

    saved = ImageRecord(image)
    raw = saved.caption_path.read_text(encoding="utf-8")
    parsed = parse_generated_caption(raw, projection_state=saved.annotation.projection_state["txt"])

    assert parsed.app_owned_projection
    assert parsed.sdxl_tags == ["phrase shaped tag", "another sentence shaped tag"]
    assert parsed.plain_language == ["short prose"]
    assert parsed.ambiguous_fragments == []
    sidecar_mtime=saved.sidecar_path.stat().st_mtime_ns
    assert not saved.export_caption()
    assert saved.sidecar_path.stat().st_mtime_ns==sidecar_mtime

    changed = raw + ", external fragment"
    reparsed = parse_generated_caption(changed, projection_state=saved.annotation.projection_state["txt"])
    assert not reparsed.app_owned_projection
    assert "external fragment" in reparsed.sdxl_tags


def test_external_txt_preserves_exact_unicode_and_line_endings(tmp_path):
    image=tmp_path/"raw.png"; image.write_bytes(b"image")
    raw="solo\r\nniña junto al río\r\n少女が桜の木の下に立っている。"
    image.with_suffix(".txt").write_bytes(raw.encode("utf-8"))

    record=ImageRecord(image,known_tags=["solo"])

    assert record.annotation.source["raw_text"]==raw
    assert record.annotation.source["ambiguous_fragments"]==[]
    assert "niña junto al río" in record.annotation.sdxl_tags
    assert record.annotation.plain_language==["少女が桜の木の下に立っている。"]


def test_external_txt_preserves_comma_bearing_opening_clause_as_one_sentence():
    sentence="To the left of the monitor, there are two black speakers."

    parsed=parse_generated_caption(sentence)

    assert parsed.plain_language==[sentence]
    assert parsed.ambiguous_fragments==[]
    assert parsed.sdxl_tags==[]


def test_ambiguous_findings_never_enter_tag_automation_or_confirmed_types(tmp_path):
    image = tmp_path / "ambiguous.png"
    image.write_bytes(b"image")
    record = ImageRecord(image)
    record.annotation = ImageAnnotation(image.name)
    engine = AutomationEngine({
        "variables": {}, "wildcard_rules": [], "combine_rules": [],
        "ignore_rules": [], "merge_rules": [{
            "remove": ["person by river"], "replace": "landscape",
            "confidence": 1.0, "requires_review": False,
        }],
    })

    BatchPreparationService.update_candidate_findings(record, [{
        "name": "TXT caption", "tags": [], "plain_language": [],
        "ambiguous_fragments": ["person by river"], "raw_text": "person by river",
    }], automation_engine=engine)

    assert record.annotation.sdxl_tags == []
    assert record.annotation.plain_language == []
    assert record.annotation.source["candidate_findings"] == [{
        "kind": "ambiguous", "value": "person by river", "sources": ["TXT caption"],
        "review_required": True,
        "reason": "The source did not establish whether this is an SDXL Tag or Plain Language Description.",
    }]
    assert record.annotation.source["candidate_automation"]["applied_rules"] == []


def test_unresolved_template_remains_ambiguous_evidence_not_a_typed_tag(tmp_path):
    image = tmp_path / "template.png"
    image.write_bytes(b"image")
    record = ImageRecord(image)
    record.annotation = ImageAnnotation(
        image.name,
        sdxl_tags=["solo", "{color} historical"],
    )

    BatchPreparationService.update_candidate_findings(record, [{
        "name": "TXT caption",
        "tags": ["{color} thighhighs", "blue thighhighs"],
        "plain_language": [],
        "ambiguous_fragments": [],
        "raw_text": "{color} thighhighs, blue thighhighs",
    }])

    findings = record.annotation.source["candidate_findings"]
    assert next(item for item in findings if item["value"] == "{color} thighhighs") == {
        "kind": "ambiguous",
        "value": "{color} thighhighs",
        "sources": ["TXT caption"],
        "reason": "The source contains an unresolved Automation template, not a concrete SDXL Tag.",
        "review_required": True,
    }
    assert "blue thighhighs" in typed_tag_sources(record)
    assert "{color} historical" not in typed_tag_sources(record)
    assert "confirmed_unresolved_automation_template" in {
        issue.code for issue in audit_typed_boundary(record)
    }


def test_unresolved_template_is_excluded_from_cache_conflict_and_confirmation(tmp_path):
    visible, sources = _typed_cache_values(
        ["solo", "{color} thighhighs"],
        {
            "solo": ["Confirmed Image Knowledge"],
            "{color} thighhighs": ["TXT caption"],
        },
    )
    assert visible == ["solo"]
    assert sources == {"solo": ["Confirmed Image Knowledge"]}

    image = tmp_path / "historical-template.png"
    image.write_bytes(b"image")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["blue hair", "{color} thighhighs"]
    conflicts = ConflictRuleEngine([
        ConflictRule(
            "template-conflict",
            ["blue hair", "{color} thighhighs"],
        ),
    ])
    assert conflicts.evaluate(record) == []
    assert not record.add_tag("{material} shirt")
    with pytest.raises(ValueError, match="Unresolved Automation templates"):
        record.confirm_sdxl_tags(["{material} shirt"])


def test_reconciliation_removes_contaminated_metadata_without_changing_authority(tmp_path):
    class Metadata:
        @staticmethod
        def is_available():
            return True

        @staticmethod
        def read_embedded(_image):
            return {
                "tag_fields": {"Subject": ["solo", "{color} thighhighs"]},
                "plain_language": [],
                "description_fields": {},
                "raw_generation_fields": {},
                "generation_records": [],
                "standard_metadata": {},
            }

    image = tmp_path / "metadata-template.png"
    image.write_bytes(b"image")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["solo", "{color} thighhighs"]
    record.modified = True
    record.save_sidecar(force=True)

    preview = ImageKnowledgeReconciliationService(
        Metadata(), profile=ExportProfile(apply_automation_rules=False),
    ).preview(image)

    assert preview.expected_metadata_tags == ["solo"]
    metadata = preview.difference("metadata")
    assert metadata.removed_tags == ["{color} thighhighs"]
    assert ImageRecord(image).annotation.sdxl_tags == [
        "solo", "{color} thighhighs",
    ]


@pytest.mark.parametrize(
    "value",
    ("{held_item} sword", "{held item} sword", "{held-item} sword"),
)
def test_defined_placeholder_identifier_forms_are_recognized(value):
    assert has_automation_placeholder(value)
    assert not has_automation_placeholder("literal {punctuation!} tag")


def test_concrete_tag_filter_is_bounded_for_large_cached_vocabulary():
    values = [f"tag {index:05d}" for index in range(20_000)]
    values.insert(10_000, "{color} unresolved")

    started = perf_counter()
    concrete = concrete_sdxl_tags(values)
    elapsed = perf_counter() - started

    assert len(concrete) == 20_000
    assert "{color} unresolved" not in concrete
    assert elapsed < 0.2


def test_metadata_fields_remain_typed_and_nonstandard_values_are_reviewable():
    values = MetadataSyncService._parse_embedded_item({
        "Subject": ["solo", "A complete sentence is incorrectly stored in a tag field."],
        "XPKeywords": "blue eyes;green hair",
        "Description": "A person stands beside a window.",
        "ImageWidth": 1024,
    })

    assert values["tags"] == ["solo","blue eyes","green hair"]
    assert values["plain_language"] == ["A person stands beside a window."]
    assert values["ambiguous_fragments"] == [
        "A complete sentence is incorrectly stored in a tag field."
    ]
    assert values["tag_fields"]["Subject"][1].startswith("A complete sentence")
    assert values["type_issues"]


def test_quoted_metadata_sentence_is_not_split_into_false_tags():
    sentence='the artist\'s watermark "lumie-boy, " is visible on her top'

    values=MetadataSyncService._parse_embedded_item({"Subject":sentence})

    assert values["tags"]==[]
    assert values["plain_language"]==[]
    assert values["ambiguous_fragments"]==[sentence]
    assert values["tag_fields"]["Subject"]==sentence
    assert values["type_issues"]==[
        "Subject is a tag field but contains quoted sentence-like content; it was not promoted."
    ]


def test_lowercase_metadata_prose_is_preserved_and_reclassified_from_stale_tag_cache(tmp_path):
    sentence="her tail is white and fluffy"

    values=MetadataSyncService._parse_embedded_item({"Subject":sentence})

    assert values["tags"]==[]
    assert values["plain_language"]==[]
    assert values["ambiguous_fragments"]==[sentence]
    assert values["tag_fields"]=={"Subject":sentence}
    assert values["type_issues"]==[
        "Subject is a tag field but contains sentence-like content; it was not promoted."
    ]

    image=tmp_path/"lowercase-metadata-prose.png"; image.write_bytes(b"image")
    record=ImageRecord(image)
    record.annotation.plain_language=["Her tail is white and fluffy."]
    record.annotation.source["candidate_findings"]=[{
        "kind":"tag","value":sentence,"sources":["Image metadata"],
    }]

    update=BatchPreparationService.update_candidate_findings(record,[])

    assert update.changed
    assert record.annotation.plain_language==["Her tail is white and fluffy."]
    assert record.annotation.source["candidate_findings"]==[{
        "kind":"ambiguous",
        "value":sentence,
        "sources":["Image metadata"],
        "reason":"Image Metadata contained sentence-like or broken-quotation content in a tag field.",
        "review_required":True,
    }]


def test_metadata_sentence_and_broken_quote_fragments_never_become_tags():
    fragments=[
        "magical orgasm",
        'the artist\'s watermark "patreon',
        '"',
        '" is in the top left corner',
        "her expression is confident and smiling",
        "water droplets glisten on her skin",
        "pulled by another",
    ]

    values=MetadataSyncService._parse_embedded_item({"Subject":fragments})

    assert values["tags"]==["magical orgasm","pulled by another"]
    assert values["ambiguous_fragments"]==fragments[1:6]
    assert values["type_issues"]==[
        "Subject is a tag field but contains broken quotation or punctuation data; it was not promoted.",
        "Subject is a tag field but contains sentence-like content; it was not promoted.",
    ]


def test_metadata_description_fragments_are_conservative_and_keep_tag_phrases():
    descriptions=[
        "background includes a wooden cabinet",
        "two young women standing close together",
        "two fantasy characters with fairy wings",
        "two anthropomorphic female characters",
        "two anime-style illustrations of the same character",
        "sunlight streams through the window",
        "sunlight filters through white curtains",
        "she looks surprised",
        "her intense expression and dynamic pose convey power and determination",
        "pink hearts float near her head",
        "com/evilugo",
    ]
    tag_phrases=[
        "looking at viewer from below",
        "one hand on own hip",
        "holding gun with both hands",
        "two side up",
        "framed",
    ]

    assert all(looks_like_metadata_prose_fragment(value) for value in descriptions)
    assert not any(looks_like_metadata_prose_fragment(value) for value in tag_phrases)

    parsed=MetadataSyncService._parse_embedded_item({"Subject":descriptions+tag_phrases})
    assert parsed["tags"]==tag_phrases
    assert parsed["ambiguous_fragments"]==descriptions
    assert parsed["tag_fields"]["Subject"]==descriptions+tag_phrases

    cached_tags,cached_sources=_typed_cache_values(
        descriptions+tag_phrases,
        {value:["Image metadata"] for value in descriptions+tag_phrases},
    )
    assert cached_tags==tag_phrases
    assert set(cached_sources)==set(tag_phrases)


def test_ai_kind_is_enforced_while_invalid_history_is_preserved_for_review(tmp_path):
    image = tmp_path / "ai.png"
    image.write_bytes(b"image")
    with pytest.raises(ValueError, match="Plain Language analysis returned SDXL Tag"):
        result_to_evidence(image, InterrogationResult(
            "example/model", "plain_language", tags=[TagPrediction("solo", .9)],
        ))

    record = ImageRecord(image)
    record.annotation.ai_evidence = [AIEvidence(
        model_id="legacy/mixed", kind="plain_language",
        tags=[{"tag": "solo", "confidence": .9}],
        plain_language="A person stands beside a window.", raw_output={"exact": "kept"},
    )]
    issues = audit_typed_boundary(record)

    assert record.annotation.ai_evidence[0].tags[0]["tag"] == "solo"
    assert record.annotation.ai_evidence[0].raw_output == {"exact": "kept"}
    assert record.annotation.ai_evidence[0].typed_tags() == []
    assert any(issue.code == "invalid_ai_evidence_type" for issue in issues)


def test_ai_unresolved_template_is_preserved_but_excluded_from_tag_consumers(tmp_path):
    image = tmp_path / "ai-template.png"
    image.write_bytes(b"image")
    record = ImageRecord(image)
    record.annotation.ai_evidence = [AIEvidence(
        model_id="example/tagger",
        kind="sdxl_tags",
        tags=[
            {"tag": "{color} thighhighs", "confidence": .9},
            {"tag": "blue thighhighs", "confidence": .8},
        ],
        raw_output={"exact": "preserved"},
    )]

    assert typed_tag_sources(record) == {
        "blue thighhighs": ["AI: example/tagger"],
    }
    assert record.annotation.ai_evidence[0].raw_output == {"exact": "preserved"}
    assert "ai_unresolved_automation_template" in {
        issue.code for issue in audit_typed_boundary(record)
    }


def test_ai_observed_tags_round_trip_and_legacy_evidence_falls_back_to_reviewable_tags():
    observed=[{"tag":"blue eyes","confidence":.91,"category":"appearance"}]
    evidence=AIEvidence(
        model_id="example/model",kind="sdxl_tags",
        observed_tags=observed,tags=[],
    )

    restored=AIEvidence.from_dict(evidence.to_dict())
    observed_only=AIEvidence.from_dict({"model_id":"observed/model","observed_tags":observed})
    legacy=AIEvidence.from_dict({
        "model_id":"legacy/model","kind":"sdxl_tags","tags":observed,
    })

    assert restored.typed_observed_tags()==observed
    assert restored.typed_tags()==[]
    assert observed_only.kind=="sdxl_tags"
    assert observed_only.typed_observed_tags()==observed
    assert legacy.typed_observed_tags()==observed


def test_object_assignments_round_trip_with_stable_identity_and_future_fields():
    annotation = ImageAnnotation("object.png")
    assignment = annotation.add_object(
        identity_tag_id="tag_blue_striped_shirt",
        identity_tag="blue striped shirt",
    )
    assignment.tags = ["blue shirt", "striped shirt", "shirt"]
    assignment.extra_fields["future_owner_data"] = {"keep": True}

    restored = ImageAnnotation.from_dict(annotation.to_dict(), "object.png")

    assert restored.schema_version == SCHEMA_VERSION
    assert restored.objects[0].id == assignment.id
    assert restored.objects[0].identity_tag_id == "tag_blue_striped_shirt"
    assert restored.objects[0].identity_tag == "blue striped shirt"
    assert restored.objects[0].tags == ["blue shirt", "striped shirt", "shirt"]
    assert restored.objects[0].extra_fields["future_owner_data"] == {"keep": True}
    assert restored.all_structured_tags() == [
        "blue striped shirt",
        "blue shirt",
        "striped shirt",
        "shirt",
    ]


def test_suspicious_confirmed_values_are_reported_without_reclassification(tmp_path):
    image = tmp_path / "history.png"
    image.write_bytes(b"image")
    record = ImageRecord(image)
    sentence = "A confirmed sentence remains in the historical SDXL Tag field."
    record.annotation.sdxl_tags = [sentence]
    record.annotation.plain_language = ["painting (medium)"]

    class Knowledge:
        @staticmethod
        def find(value):
            return object() if value == "painting (medium)" else None

    issues = audit_typed_boundary(record, Knowledge())

    assert record.annotation.sdxl_tags == [sentence]
    assert record.annotation.plain_language == ["painting (medium)"]
    assert {issue.code for issue in issues} == {
        "confirmed_tag_looks_like_prose", "confirmed_description_looks_like_tag",
    }


def test_confirmed_character_and_series_titles_do_not_trigger_prose_warning(tmp_path):
    image = tmp_path / "titles.png"
    image.write_bytes(b"image")
    knowledge = TagDatabase(tmp_path / "tags.json")
    series = knowledge.add_known_tag(
        "Don't Toy with Me, Miss Nagatoro (series)",
        category="copyright_series",
    )
    series.aliases.append("Please Don't Bully Me Miss Nagatoro Series")
    knowledge.add_known_tag(
        "Princess Bubblegum from Adventure Time Distant Lands",
        category="character_identity",
    )
    knowledge._rebuild_lookup()

    record = ImageRecord(image)
    record.annotation.sdxl_tags = [
        "blue eyes",
        series.display,
        "Please Don't Bully Me Miss Nagatoro Series",
        "Princess Bubblegum from Adventure Time Distant Lands",
    ]

    assert audit_typed_boundary(record, knowledge) == []


def test_known_ordinary_prose_and_title_template_still_require_review(tmp_path):
    image = tmp_path / "bounded-title-exemption.png"
    image.write_bytes(b"image")
    knowledge = TagDatabase(tmp_path / "tags.json")
    malformed = "A Known Arbitrary Sentence Still Remains Malformed Prose"
    knowledge.add_known_tag(malformed, category="image")
    knowledge.add_known_tag(
        "The {character} from A Very Long Series Title",
        category="copyright_series",
    )

    record = ImageRecord(image)
    record.annotation.sdxl_tags = [
        malformed,
        "The {character} from A Very Long Series Title",
    ]

    assert {issue.code for issue in audit_typed_boundary(record, knowledge)} == {
        "confirmed_tag_looks_like_prose",
        "confirmed_unresolved_automation_template",
    }


def test_title_exemption_prefers_saved_identity_after_rename_and_name_reuse(tmp_path):
    image = tmp_path / "renamed-title.png"
    image.write_bytes(b"image")
    knowledge = TagDatabase(tmp_path / "tags.json")
    old_title = "An Original Seven Word Character Series Title"
    title = knowledge.add_known_tag(old_title, category="copyright_series")
    title.display = "Renamed Character Series"
    knowledge._rebuild_lookup()
    knowledge.add_known_tag(old_title, category="image")

    record = ImageRecord(image)
    record.annotation.sdxl_tags = [old_title]
    record.annotation.tag_identities = {normalize_tag(old_title): title.id}

    assert audit_typed_boundary(record, knowledge) == []

    record.annotation.tag_identities = {}
    assert {issue.code for issue in audit_typed_boundary(record, knowledge)} == {
        "confirmed_tag_looks_like_prose",
    }


def test_title_exemption_uses_inherited_category_semantic_role(tmp_path):
    from core import CategoryRegistry
    from core.paths import DEFAULTS_DIR

    image = tmp_path / "inherited-series-title.png"
    image.write_bytes(b"image")
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json",
    )
    series_category = categories.add(
        "Animation Series", parent_id="copyright_series",
    )
    knowledge = TagDatabase(tmp_path / "tags.json")
    knowledge.apply_category_ordering(categories)
    title = "The Completely Synthetic Seven Word Animation Series"
    knowledge.add_known_tag(title, category=series_category.id)

    record = ImageRecord(image)
    record.annotation.sdxl_tags = [title]

    assert audit_typed_boundary(record, knowledge) == []


def test_tag_search_index_never_treats_plain_language_as_tags(tmp_path):
    image=tmp_path/"search.png"; image.write_bytes(b"image")
    record=ImageRecord(image); record.annotation.sdxl_tags=["solo"]
    record.annotation.plain_language=["A blue bicycle rests beside a brick wall."]
    record.modified=True; record.save_sidecar(force=True)

    class Index:
        @staticmethod
        def records_by_path():
            return {image:CachedImageRecord(str(image),False,True,["solo"])}
    class Dataset:
        images=[image]; index=Index()

    search=DatasetQueryEngine(Dataset())
    assert search.search(present=["solo"])==[image]
    assert search.search(present=["blue bicycle"])==[]


def test_all_current_typed_sources_share_alias_aware_tag_behavior(tmp_path):
    image=tmp_path/"sources.png"; image.write_bytes(b"image")
    knowledge=TagDatabase(tmp_path/"tags.json")
    animal=knowledge.add_known_tag("animal ears",category="appearance")
    animal.aliases.append("kemonomimi")
    knowledge.add_known_tag("fox ears",category="appearance")
    knowledge._rebuild_lookup()

    record=ImageRecord(image)
    record.annotation.sdxl_tags=["kemonomimi"]
    record.annotation.source["candidate_findings"]=[
        {"kind":"tag","value":"fox ears","sources":["TXT caption","Image metadata"]},
        {"kind":"tag","value":"her expression is confident and smiling","sources":["Image metadata"]},
        {"kind":"tag","value":"water droplets glisten on her skin","sources":["Image metadata"]},
        {"kind":"description","value":"A character stands outside.","sources":["TXT caption"]},
        {"kind":"ambiguous","value":"Prompt: example","sources":["Image metadata"]},
    ]
    record.annotation.ai_evidence=[AIEvidence(
        model_id="example/tagger",kind="sdxl_tags",
        tags=[{"tag":"blue eyes","confidence":.9},{"tag":"watermark","confidence":.8}],
        decisions={"watermark":"rejected"},
    )]

    observed=typed_tag_sources(record,knowledge)

    assert observed=={
        "animal ears":["Confirmed Image Knowledge"],
        "fox ears":["TXT caption","Image metadata"],
        "blue eyes":["AI: example/tagger"],
    }
    assert knowledge.find("kemonomimi").id==animal.id


def test_per_image_negative_decisions_suppress_all_typed_tag_sources_by_identity(
    tmp_path,
):
    image=tmp_path/"ignored.png"; image.write_bytes(b"image")
    knowledge=TagDatabase(tmp_path/"tags.json")
    transparent=knowledge.add_known_tag("transparent object",category="image")
    transparent.aliases.append("clear object")
    knowledge.add_known_tag("skeleton",category="image")
    knowledge._rebuild_lookup()

    record=ImageRecord(image)
    record.annotation.sdxl_tags=["solo","transparent object"]
    record.annotation.confirmed_absent=["skeleton"]
    record.annotation.source["rejected_tags"]=["clear object"]
    record.annotation.source["candidate_findings"]=[
        {
            "kind":"tag","value":"transparent object",
            "sources":["TXT caption"],
        },
        {
            "kind":"tag","value":"skeleton",
            "sources":["Image metadata"],
        },
    ]
    record.annotation.ai_evidence=[AIEvidence(
        model_id="example/tagger",kind="sdxl_tags",
        tags=[
            {"tag":"clear object","confidence":.9},
            {"tag":"skeleton","confidence":.8},
        ],
    )]

    assert typed_tag_sources(record,knowledge)=={
        "solo":["Confirmed Image Knowledge"],
    }
    manager=DatasetManager(
        root=tmp_path,images=[image],
        index=DatasetIndex(tmp_path,tmp_path/"cache"),knowledge=knowledge,
    )
    manager.cache_managed_record(image,record)
    query=EvidenceQueryService()
    assert query.query(
        manager.index,(("transparent object",),),True,
    )==()
    assert query.query(manager.index,(("skeleton",),),True)==()
    assert query.query(manager.index,(("solo",),),True)==(str(image),)


def test_candidate_refresh_reclassifies_historical_metadata_sentence_tags(tmp_path):
    image=tmp_path/"historical.png"; image.write_bytes(b"image")
    record=ImageRecord(image)
    record.annotation.source["candidate_findings"]=[
        {"kind":"tag","value":"her expression is playful and confident","sources":["Image metadata"]},
        {"kind":"tag","value":"magical orgasm","sources":["Image metadata"]},
    ]

    update=BatchPreparationService.update_candidate_findings(record,[])

    assert update.changed
    assert record.annotation.source["candidate_findings"]==[
        {"kind":"tag","value":"magical orgasm","sources":["Image metadata"]},
        {
            "kind":"ambiguous",
            "value":"her expression is playful and confident",
            "sources":["Image metadata"],
            "reason":"Image Metadata contained sentence-like or broken-quotation content in a tag field.",
            "review_required":True,
        },
    ]


def test_candidate_refresh_resolves_aliases_before_offering_image_facts(tmp_path):
    image=tmp_path/"alias-findings.png"; image.write_bytes(b"image")
    knowledge=TagDatabase(tmp_path/"tags.json")
    canonical=knowledge.add_known_tag(
        "star butterfly (star vs the forces of evil)",
        category="character_identity",
    )
    canonical.aliases=["star (star vs the forces of evil)"]
    knowledge._rebuild_lookup()

    record=ImageRecord(image)
    record.annotation.sdxl_tags=[canonical.display]
    record.annotation.tag_identities={
        normalize_tag(canonical.display):canonical.id,
    }
    record.annotation.source["evidence"]=[{
        "name":"Image metadata",
        "tags":["star (star vs the forces of evil)"],
    }]
    record.annotation.source["candidate_findings"]=[{
        "kind":"tag",
        "value":"star (star vs the forces of evil)",
        "sources":["Image metadata"],
    }]

    update=BatchPreparationService.update_candidate_findings(
        record,[],knowledge,
    )

    assert update.changed
    assert record.annotation.source["candidate_findings"]==[]
    assert record.annotation.source["evidence"][0]["tags"]==[
        "star (star vs the forces of evil)",
    ]

    record.annotation.sdxl_tags=[]
    record.annotation.tag_identities={}
    BatchPreparationService.update_candidate_findings(
        record,[{
            "name":"Image metadata",
            "tags":["star (star vs the forces of evil)"],
        }],knowledge,
    )
    assert record.annotation.source["candidate_findings"]==[{
        "kind":"tag",
        "value":canonical.display,
        "sources":["Image metadata"],
    }]
