from __future__ import annotations

import json
from pathlib import Path

from core import (
    AIEvidence,
    ExportProfile,
    GenerationRecord,
    ImageAnnotation,
    ImageKnowledgeCompletenessService,
    ImageKnowledgeHealthService,
    ImageKnowledgeReconciliationService,
    ImageRecord,
    parse_generated_caption,
)
from core.annotation import SCHEMA_VERSION


DESCRIPTIONS = [
    "A person stands beside a rain-streaked window at night.",
    "Soft blue light outlines the face and dark wool coat.",
    "One hand rests on the sill while the other holds a letter.",
    "Blurred city lights form warm circles in the distant background.",
    "The quiet posture and lowered gaze create a reflective mood.",
]


def _record(image: Path, tags: list[str], prose: list[str]) -> ImageRecord:
    image.write_bytes(b"representative image bytes")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = tags
    record.annotation.plain_language = prose
    record.annotation.review_status = "confirmed"
    record.annotation.visual_style.relationship = "original"
    record.modified = True
    record.save_sidecar(force=True)
    return record


class FakeMetadata:
    def __init__(self, *, tags=(), prose=(), raw=None, mutate_raw=False):
        self.tags = list(tags)
        self.prose = list(prose)
        self.raw = raw if raw is not None else {
            "Parameters": "  prompt with exact spacing\r\nSteps: 20, Seed: 7  "
        }
        self.mutate_raw = mutate_raw

    def is_available(self):
        return True

    def read_embedded(self, image):
        description = "\n\n".join(self.prose)
        return {
            "tags": list(self.tags),
            "plain_language": list(self.prose),
            "tag_fields": {"Subject": list(self.tags)},
            "description_fields": {"Description": description},
            "raw_generation_fields": dict(self.raw),
            "generation_records": [
                GenerationRecord(
                    source="Image metadata", source_field=field, raw=value
                ).to_dict()
                for field, value in self.raw.items()
            ],
            "standard_metadata": {
                "ImageWidth": 1024,
                "ImageHeight": 1024,
                "FileType": "PNG",
            },
        }

    def write_xmp(self, image, tags, description=None):
        self.tags = list(tags)
        self.prose = str(description or "").split("\n\n") if description else []
        if self.mutate_raw:
            self.raw["Parameters"] = "generator payload was changed"


class PreservedKeywordMetadata(FakeMetadata):
    """Expose a preserved non-XMP keyword beside the app-owned XMP Subject."""

    def __init__(self, *args, legacy_keyword="legacy external keyword", **kwargs):
        super().__init__(*args, **kwargs)
        self.legacy_keyword = legacy_keyword

    def read_embedded(self, image):
        values = super().read_embedded(image)
        values["tags"] = [*values["tags"], self.legacy_keyword]
        values["tag_fields"]["Keywords"] = [self.legacy_keyword]
        return values


def test_schema_v6_distinguishes_assertions_and_preserves_unknown_fields(tmp_path):
    raw_generator = "  prompt with  double spaces\r\nSteps: 20, Seed: 7  "
    payload = {
        "schema_version": 2,
        "image": "sample.png",
        "sdxl_tags": ["blue hair", "watermark", "green eyes"],
        "plain_language": DESCRIPTIONS[:2],
        "excluded": ["watermark"],
        "future_top_level": {"keep": [1, 2, 3]},
        "visual_style": {"relationship": "original", "future_style": "keep"},
        "characters": [{"slot": 1, "role": "person", "future_character": 9}],
        "generation_records": [{
            "source": "Image metadata",
            "source_field": "Parameters",
            "raw": raw_generator,
            "future_adapter_value": {"keep": True},
        }],
    }
    image = tmp_path / "sample.png"
    image.write_bytes(b"image")
    image.with_suffix(".tags.json").write_text(json.dumps(payload), encoding="utf-8")

    record = ImageRecord(image)
    record.annotation.confirmed_absent = ["green eyes"]
    record.modified = True
    record.save_sidecar(force=True)
    saved = json.loads(record.sidecar_path.read_text(encoding="utf-8"))

    assert saved["schema_version"] == SCHEMA_VERSION == 6
    assert saved["contexts"] == []
    assert saved["tag_identities"] == {}
    assert saved["confirmed_absent"] == ["green eyes"]
    assert saved["export_excluded"] == ["watermark"]
    assert "excluded" not in saved
    assert saved["future_top_level"] == {"keep": [1, 2, 3]}
    assert saved["visual_style"]["future_style"] == "keep"
    assert saved["characters"][0]["future_character"] == 9
    assert saved["generation_records"][0]["future_adapter_value"] == {"keep": True}
    assert saved["generation_records"][0]["raw"] == raw_generator
    assert "watermark" in record.annotation.all_structured_tags()
    rendered = ExportProfile().render(record.annotation)
    assert "watermark" not in rendered and "green eyes" not in rendered


def test_txt_projection_is_ordered_tags_then_distinct_descriptions():
    tags = [f"useful tag {index}" for index in range(1, 16)]
    annotation = ImageAnnotation("sample.png", sdxl_tags=tags, plain_language=DESCRIPTIONS[:4])
    projection = ExportProfile().project(annotation)
    rendered = projection.render()

    assert rendered.index(tags[-1]) < rendered.index(DESCRIPTIONS[0])
    assert list(projection.sdxl_tags) == tags
    assert list(projection.plain_language) == DESCRIPTIONS[:4]


def test_representative_baselines_reject_one_size_fits_all_and_filler(tmp_path):
    service = ImageKnowledgeCompletenessService(metadata=FakeMetadata())
    expected = {
        "simple": (8, 2),
        "product": (10, 2),
        "landscape": (12, 3),
        "character": (15, 4),
        "multi_subject": (20, 4),
        "complex": (20, 5),
    }
    assert {
        name: (service.baseline_for(name).useful_tag_target,
               service.baseline_for(name).useful_sentence_target)
        for name in expected
    } == expected

    image = tmp_path / "padded.png"
    record = _record(
        image,
        ["blue_hair", "blue hair", "BLUE  HAIR"],
        ["This is an image.", "This is an image.", "A detailed picture is shown."],
    )
    record.export_caption(force=True)
    assessment = service.assess(image, case_type="general")

    assert assessment.useful_tags == 1
    assert assessment.useful_sentences == 0
    assert {issue.code for issue in assessment.issues}.issuperset(
        {"thin_tag_coverage", "missing_description"}
    )


def test_completeness_is_explainable_and_separate_from_ai_confidence(tmp_path):
    tags = [
        "general", "1girl", "solo", "blue hair", "green eyes", "long hair",
        "black coat", "standing", "looking down", "indoors", "window", "night",
        "city lights", "blue lighting", "anime",
    ]
    image = tmp_path / "character.png"
    record = _record(image, tags, DESCRIPTIONS[:4])
    record.annotation.add_character(role="person")
    record.annotation.ai_evidence.append(AIEvidence(
        model_id="example/model", tags=[{"tag": "red scarf", "confidence": 0.99}]
    ))
    record.modified = True
    record.save_sidecar(force=True)
    record.export_caption(force=True)
    metadata = FakeMetadata(tags=record.annotation.all_structured_tags(), prose=DESCRIPTIONS[:4])

    assessment = ImageKnowledgeCompletenessService(metadata=metadata).assess(
        image, case_type="character"
    )

    assert sum(component.maximum for component in assessment.components) == 100
    assert sum(round(component.score, 6) for component in assessment.components) >= assessment.score - 1
    unresolved = next(issue for issue in assessment.issues if issue.code == "unresolved_evidence")
    assert unresolved.deduction == 8
    assert "confidence" not in {component.name for component in assessment.components}
    assert assessment.quickest_action


def test_optional_style_does_not_block_completeness(tmp_path):
    tags=["general","subject","standing","indoors","window","day","front view","centered composition"]
    for case_type in ("simple","product","landscape","character","multi_subject","complex","general"):
        image=tmp_path/f"{case_type}.png"
        record=_record(image,tags,DESCRIPTIONS[:3]); record.export_caption(force=True)
        assessment=ImageKnowledgeCompletenessService(metadata=FakeMetadata(tags=tags,prose=DESCRIPTIONS[:3])).assess(image,case_type=case_type)
        assert "unknown_style" not in {issue.code for issue in assessment.issues}
        diversity=next((issue for issue in assessment.issues if issue.code=="low_tag_diversity"),None)
        if diversity: assert "style" not in diversity.suggested_action.casefold() or "optional style" in diversity.suggested_action.casefold()

    asserted=ImageRecord(tmp_path/"general.png")
    asserted.annotation.visual_style.relationship="cross_source"; asserted.modified=True; asserted.save_sidecar(force=True)
    assessment=ImageKnowledgeCompletenessService(metadata=FakeMetadata(tags=tags,prose=DESCRIPTIONS[:3])).assess(asserted.image_path,case_type="general")
    assert "incomplete_style_relationship" in {issue.code for issue in assessment.issues}


def test_txt_reconciliation_batch_is_previewed_verified_recoverable_and_resumable(tmp_path):
    previews = []
    for index in range(2):
        image = tmp_path / f"batch_{index}.png"
        record = _record(image, ["general", "solo", f"subject {index}"], DESCRIPTIONS[:2])
        record.caption_path.write_text("stale, external caption", encoding="utf-8")
        preview = ImageKnowledgeReconciliationService().preview(image, include_metadata=False)
        difference = preview.difference("txt")
        assert difference and difference.will_write and difference.added_tags
        previews.append(preview)

    service = ImageKnowledgeReconciliationService()
    batch = service.apply_many(
        previews, targets=("txt",), backup_root=tmp_path / "backups"
    )
    assert batch.succeeded == 2 and not batch.cancelled
    for preview, result in zip(previews, batch.results):
        assert result.success and result.recovery_manifest and result.recovery_manifest.exists()
        assert preview.image.with_suffix(".txt").read_text(encoding="utf-8") == preview.expected_txt
        state = ImageRecord(preview.image).annotation.projection_state["txt"]
        assert state["status"] == "verified"

    first = batch.results[0]
    service.restore(first.recovery_manifest)
    assert previews[0].image.with_suffix(".txt").read_text(encoding="utf-8") == "stale, external caption"
    assert "txt" not in ImageRecord(previews[0].image).annotation.projection_state

    cancelled = service.apply_many(
        previews, targets=("txt",), should_cancel=lambda: True
    )
    assert cancelled.cancelled and cancelled.results == []


def test_priority_order_is_separate_from_image_knowledge_completeness(tmp_path):
    from core import TagDatabase

    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("general",category="rating")
    knowledge.add_known_tag("forest",category="scene_location")
    knowledge.save()
    image=tmp_path/"order.png"; record=_record(image,["forest","general"],DESCRIPTIONS[:2])
    record.caption_path.write_text("forest, general, "+", ".join(DESCRIPTIONS[:2]),encoding="utf-8")
    metadata=FakeMetadata(tags=["forest","general"],prose=DESCRIPTIONS[:2])
    assessment=ImageKnowledgeHealthService(
        metadata=metadata,knowledge=knowledge,
    ).assess(image,case_type="simple")
    assert "txt_priority_order" not in {
        item.code for item in assessment.completeness.issues
    }
    assert assessment.training_export.state=="stale"
    assert assessment.training_export.issues[0].code=="stale_training_export"

    service=ImageKnowledgeReconciliationService(metadata,knowledge=knowledge)
    preview=service.preview(image,include_metadata=False,record=record); difference=preview.difference("txt")
    assert difference and difference.will_write and difference.order_changed
    assert difference.added_tags==difference.removed_tags==[]
    result=service.apply(preview,targets=("txt",),record=record)
    assert result.success
    assert record.caption_path.read_text(encoding="utf-8").startswith("general, forest")


def test_reconciliation_rejects_stale_preview_without_overwriting_external_edit(tmp_path):
    image = tmp_path / "stale.png"
    record = _record(image, ["general", "solo"], DESCRIPTIONS[:2])
    record.caption_path.write_text("old", encoding="utf-8")
    service = ImageKnowledgeReconciliationService()
    preview = service.preview(image, include_metadata=False)
    record.caption_path.write_text("external edit after preview", encoding="utf-8")

    result = service.apply(preview, targets=("txt",))
    assert not result.success
    assert "changed after preview" in result.errors[0]
    assert record.caption_path.read_text(encoding="utf-8") == "external edit after preview"


def test_metadata_reconciliation_preserves_exact_generator_payload_and_recovers_failure(tmp_path):
    image = tmp_path / "metadata.png"
    record = _record(image, ["general", "solo", "blue hair"], DESCRIPTIONS[:2])
    exact_raw = {"Parameters": "  prompt\r\nSteps: 20, Seed: 7  "}
    metadata = FakeMetadata(tags=["old tag"], prose=["Old description."], raw=exact_raw)
    service = ImageKnowledgeReconciliationService(metadata)
    preview = service.preview(image)
    result = service.apply(preview, targets=("metadata",), backup_root=tmp_path / "backups")

    assert result.success and result.verified_targets == ["metadata"]
    assert metadata.raw == exact_raw
    assert metadata.tags == record.annotation.all_structured_tags()
    assert ImageRecord(image).annotation.generation_records[0].raw == exact_raw["Parameters"]
    assert ImageRecord(image).annotation.standard_metadata["ImageWidth"] == 1024

    failing = FakeMetadata(tags=["wrong"], prose=[], raw=exact_raw, mutate_raw=True)
    failed_service = ImageKnowledgeReconciliationService(failing)
    failed_preview = failed_service.preview(image)
    original_bytes = image.read_bytes()
    failed = failed_service.apply(
        failed_preview, targets=("metadata",), backup_root=tmp_path / "failed-backups"
    )
    assert not failed.success and failed.recovered
    assert "generator data changed" in failed.errors[0]
    assert image.read_bytes() == original_bytes


def test_metadata_reconciliation_verifies_only_managed_xmp_subject(tmp_path):
    image = tmp_path / "mixed-keywords.png"
    record = _record(image, ["general", "solo"], DESCRIPTIONS[:2])
    metadata = PreservedKeywordMetadata(tags=["old subject"], prose=["Old description."])
    service = ImageKnowledgeReconciliationService(metadata)

    preview = service.preview(image)
    difference = preview.difference("metadata")
    assert difference and difference.will_write
    assert difference.removed_tags == ["old subject"]
    assert metadata.legacy_keyword not in difference.removed_tags

    result = service.apply(preview, targets=("metadata",), record=record)

    assert result.success and result.verified_targets == ["metadata"]
    assert metadata.tags == ["general", "solo"]
    assert metadata.legacy_keyword in metadata.read_embedded(image)["tags"]


def test_metadata_reconciliation_projects_xmp_incompatible_text_portably(tmp_path):
    image = tmp_path / "xmp-control-character.png"
    raw_tag = "blue\vfur"
    raw_description = "A fox\vstands beside a window."
    record = _record(image, ["solo", raw_tag], [raw_description])
    metadata = FakeMetadata()
    service = ImageKnowledgeReconciliationService(metadata)

    preview = service.preview(image)

    assert preview.expected_metadata_tags == ["solo", "blue fur"]
    assert preview.expected_descriptions == [raw_description]
    assert preview.expected_metadata_descriptions == [
        "A fox stands beside a window."
    ]
    assert preview.metadata_portability_replacements == 2

    result = service.apply(preview, targets=("metadata",), record=record)

    assert result.success
    assert metadata.tags == ["solo", "blue fur"]
    assert metadata.prose == ["A fox stands beside a window."]
    reloaded = ImageRecord(image)
    assert reloaded.annotation.sdxl_tags == ["solo", raw_tag]
    assert reloaded.annotation.plain_language == [raw_description]
    assert not service.preview(image).difference("metadata").will_write


def test_metadata_preview_can_use_unsaved_editor_facts_without_closing_the_editor(tmp_path):
    image=tmp_path/"pending-editor.png"
    record=_record(image,["solo"],["An earlier description."])
    record.annotation.sdxl_tags=["solo","blue hair"]
    record.annotation.plain_language=["A newly confirmed description."]
    record.modified=True
    metadata=FakeMetadata(tags=["solo"],prose=["An earlier description."])
    service=ImageKnowledgeReconciliationService(metadata)

    preview=service.preview(image,record=record)
    assert preview.expected_metadata_tags==["solo","blue hair"]
    result=service.apply(preview,targets=("metadata",),record=record)

    assert result.success and metadata.tags==["solo","blue hair"]
    reloaded=ImageRecord(image)
    assert reloaded.annotation.plain_language==["A newly confirmed description."]


def test_legacy_image_schema_migration_is_backed_up_and_verified(tmp_path):
    from core.image_schema_migration import ImageSchemaMigrationService

    image=tmp_path/"legacy.png"; image.write_bytes(b"image")
    sidecar=image.with_suffix(".tags.json")
    original={
        "schema_version":2,"image":image.name,
        "sdxl_tags":["solo","blue hair"],"plain_language":["A portrait."],
        "excluded":["watermark"],
        "future_extension":{"must":"survive"},
    }
    sidecar.write_text(json.dumps(original),encoding="utf-8")
    service=ImageSchemaMigrationService()
    plan=service.preview_many([image])

    assert len(plan.previews)==1 and plan.previews[0].source_version==2
    result=service.apply_many(plan,root=tmp_path)

    assert result.upgraded==1 and result.failed==0
    assert result.recovery_manifest and result.recovery_manifest.exists()
    written=json.loads(sidecar.read_text(encoding="utf-8"))
    assert written["schema_version"]==SCHEMA_VERSION==6
    assert written["contexts"]==[]
    assert written["tag_identities"]=={}
    assert written["export_excluded"]==["watermark"]
    assert written["future_extension"]=={"must":"survive"}
    manifest=json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
    backup=Path(manifest["files"][0]["backup"])
    assert json.loads(backup.read_text(encoding="utf-8"))==original
    assert manifest["files"][0]["status"]=="verified"


def test_legacy_image_schema_migration_skips_stale_and_invalid_records(tmp_path):
    from core.image_schema_migration import ImageSchemaMigrationService

    image=tmp_path/"stale.png"; image.write_bytes(b"image")
    sidecar=image.with_suffix(".tags.json")
    sidecar.write_text('{"schema_version":2,"sdxl_tags":["solo"]}',encoding="utf-8")
    service=ImageSchemaMigrationService(); plan=service.preview_many([image])
    external='{"schema_version":2,"sdxl_tags":["externally changed"]}'
    sidecar.write_text(external,encoding="utf-8")
    result=service.apply_many(plan,root=tmp_path)
    assert result.failed==1 and result.upgraded==0
    assert sidecar.read_text(encoding="utf-8")==external

    invalid=tmp_path/"invalid.png"; invalid.write_bytes(b"image")
    invalid.with_suffix(".tags.json").write_text('{"schema_version":2,',encoding="utf-8")
    invalid_plan=service.preview_many([invalid])
    assert not invalid_plan.previews and len(invalid_plan.issues)==1

    newer=tmp_path/"newer.png"; newer.write_bytes(b"image")
    newer.with_suffix(".tags.json").write_text(
        '{"schema_version":99,"sdxl_tags":["newer"]}',encoding="utf-8"
    )
    newer_plan=service.preview_many([newer])
    assert not newer_plan.previews and "newer than this application" in newer_plan.issues[0].error
