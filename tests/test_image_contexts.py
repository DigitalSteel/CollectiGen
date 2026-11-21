from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from core import (
    ConflictRule,
    ConflictRuleEngine,
    CachedImageRecord,
    ImageAnnotation,
    ImageContextAnnotation,
    ImageRecord,
    add_related_tag_to_destination,
    apply_context_partition,
    context_placements,
    move_image_facts,
)
from core.image_record import annotation_knowledge_fingerprint
from core.query_engine import DatasetQueryEngine
from core.typed_boundary import IMAGE_CONTEXT_SOURCE_PREFIX,typed_tag_sources


def _context_annotation() -> ImageAnnotation:
    annotation = ImageAnnotation("view.png")
    annotation.scene["location"] = ["indoors"]
    annotation.sdxl_tags = ["window", "beach", "ocean", "outdoors"]
    annotation.tag_identities = {
        "indoors": "tag_indoors",
        "window": "tag_window",
        "beach": "tag_beach",
        "ocean": "tag_ocean",
        "outdoors": "tag_outdoors",
    }
    context = annotation.add_context(
        kind="seen_through",
        owner_kind="tag",
        owner_id="tag_window",
        owner_label="window",
    )
    move_image_facts(
        annotation, ("beach", "ocean", "outdoors"), context_id=context.id,
    )
    return annotation


def test_context_round_trip_preserves_stable_owner_unknown_fields_and_search_view():
    annotation = _context_annotation()
    annotation.contexts[0].extra_fields["future_context_field"] = {"keep": True}

    restored = ImageAnnotation.from_dict(annotation.to_dict(), annotation.image)

    assert restored.schema_version == 6
    assert restored.contexts[0].id == annotation.contexts[0].id
    assert restored.contexts[0].display_label == "Seen Through Window"
    assert restored.contexts[0].extra_fields["future_context_field"] == {"keep": True}
    assert set(restored.all_structured_tags()) == {
        "indoors", "window", "beach", "ocean", "outdoors",
    }
    assert set(restored.all_structured_tags(include_contexts=False)) == {
        "indoors", "window",
    }
    placements = context_placements(restored)
    assert placements["beach"].context_id == restored.contexts[0].id


def test_moving_context_facts_back_to_main_scene_prunes_empty_context():
    annotation = _context_annotation()

    assert move_image_facts(
        annotation, ("beach", "ocean", "outdoors"), context_id=None,
    )

    assert annotation.contexts == []
    assert set(annotation.all_structured_tags(include_contexts=False)) == {
        "indoors", "window", "beach", "ocean", "outdoors",
    }


def test_context_partition_changes_authority_fingerprint_without_changing_search_facts():
    main = _context_annotation()
    contextual = deepcopy(main)
    move_image_facts(
        main, ("beach", "ocean", "outdoors"), context_id=None,
    )

    assert set(main.all_structured_tags()) == set(contextual.all_structured_tags())
    assert annotation_knowledge_fingerprint(main) != annotation_knowledge_fingerprint(
        contextual
    )


def test_conflicts_are_evaluated_within_main_or_one_secondary_context(tmp_path):
    annotation = _context_annotation()
    image = tmp_path / "view.png"
    image.write_bytes(b"synthetic image")
    record = ImageRecord(image)
    record.annotation = annotation
    engine = ConflictRuleEngine([
        ConflictRule("location", ["indoors", "outdoors"], label="Location conflict")
    ])

    assert engine.evaluate(record) == []

    annotation.contexts[0].tags.append("indoors")
    matches = engine.evaluate(record)
    assert len(matches) == 1
    assert matches[0].context_id == annotation.contexts[0].id
    assert "Seen Through Window" in matches[0].message


def test_apply_partition_keeps_one_context_copy_and_main_owner():
    annotation = _context_annotation()
    context = deepcopy(annotation.contexts[0])
    annotation.sdxl_tags.extend(["beach", "ocean"])

    apply_context_partition(annotation, [context])

    assert set(annotation.sdxl_tags) == {"window"}
    assert context_placements(annotation)["beach"].context_id == context.id


def test_context_owner_cannot_be_moved_out_of_main_scene():
    annotation = _context_annotation()
    context = annotation.contexts[0]
    before = annotation.to_dict()

    try:
        move_image_facts(annotation, ("window",), context_id=context.id)
    except ValueError as exc:
        assert "must remain in the Main Scene" in str(exc)
    else:
        raise AssertionError("A context owner was moved out of Main Scene")
    assert annotation.to_dict()==before


def test_related_tag_destination_keeps_the_exact_secondary_context():
    annotation = _context_annotation()
    context = annotation.contexts[0]

    assert add_related_tag_to_destination(
        annotation,
        display="sand",
        owner_kind="context",
        owner_id=context.id,
        owner_group="tags",
    )

    assert context.tags[-1] == "sand"
    assert "sand" not in annotation.all_structured_tags(include_contexts=False)


def test_dataset_search_matches_context_facts_but_conflicts_do_not_cross_contexts(
    tmp_path,
):
    image=tmp_path/"query-context.png"
    image.write_bytes(b"synthetic image")
    record=ImageRecord(image)
    record.annotation=_context_annotation()
    record.modified=True; record.save_sidecar(force=True)

    class Index:
        @staticmethod
        def records_by_path():
            sources=typed_tag_sources(record)
            return {image:CachedImageRecord(
                str(image),False,True,list(sources),tag_sources=sources,
            )}

    class Dataset:
        images=[image]
        index=Index()

    query=DatasetQueryEngine(Dataset())
    assert query.search(present=("beach",))==[image]
    assert query.conflicts((("indoors","outdoors"),))==[]
    assert any(
        source == f"{IMAGE_CONTEXT_SOURCE_PREFIX}{record.annotation.contexts[0].id}"
        for source in Dataset().index.records_by_path()[image].tag_sources["beach"]
    )

    move_image_facts(
        record.annotation,("indoors",),context_id=record.annotation.contexts[0].id,
    )
    record.modified=True; record.save_sidecar(force=True)
    assert query.conflicts((("indoors","outdoors"),))==[
        (image,["indoors","outdoors"]),
    ]


def test_context_scoped_conflict_query_uses_disposable_cache_at_20k():
    images=[Path(f"C:/synthetic/context-{index}.png") for index in range(20_000)]
    records={}
    for index,image in enumerate(images):
        context_id=f"ctx_{index}"
        marker=f"{IMAGE_CONTEXT_SOURCE_PREFIX}{context_id}"
        sources={
            "indoors":["Confirmed Image Knowledge"],
            "outdoors":["Confirmed Image Knowledge",marker],
        }
        if index==19_999:
            sources["indoors"].append(marker)
        records[image]=CachedImageRecord(
            str(image),False,True,list(sources),tag_sources=sources,
        )

    class Index:
        calls=0

        @classmethod
        def records_by_path(cls):
            cls.calls+=1
            return records

    class Dataset:
        index=Index()

        def __init__(self):
            self.images=images

    query=DatasetQueryEngine(Dataset())

    assert query.conflicts((("indoors","outdoors"),))==[
        (images[-1],["indoors","outdoors"]),
    ]
    assert Index.calls==1
