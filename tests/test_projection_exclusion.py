from __future__ import annotations

from core import (
    DEFAULT_EXPORT_PROFILE,ImageRecord,TagDatabase,
    TrainingProjectionExclusionService,
)


def _fixture(tmp_path):
    image=tmp_path/"library"/"sample.png"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"synthetic image")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["red hair","blue eyes"]
    record.modified=True
    record.save_sidecar(force=True)
    caption=image.with_suffix(".txt")
    caption.write_text("red hair, blue eyes",encoding="utf-8")
    return image,caption


def test_exact_training_exclusion_preserves_fact_and_external_files(tmp_path):
    image,caption=_fixture(tmp_path)
    before_caption=caption.read_bytes()
    service=TrainingProjectionExclusionService()

    plan=service.plan(image,"red hair",exclude=True)
    assert plan.will_write
    assert not plan.currently_excluded

    result=service.apply(plan)

    assert result.status=="complete"
    assert result.excluded
    assert result.recovery_manifest is not None
    assert result.recovery_manifest.is_file()
    saved=ImageRecord(image)
    assert "red hair" in saved.annotation.all_structured_tags()
    assert saved.annotation.export_excluded==["red hair"]
    assert caption.read_bytes()==before_caption
    projected=DEFAULT_EXPORT_PROFILE.project(saved.annotation)
    assert "red hair" not in projected.sdxl_tags
    assert "blue eyes" in projected.sdxl_tags


def test_exact_training_exclusion_can_be_reversed_in_place(tmp_path):
    image,_caption=_fixture(tmp_path)
    service=TrainingProjectionExclusionService()
    first=service.apply(service.plan(image,"red hair",exclude=True))
    assert first.status=="complete"

    inverse=service.plan(image,"red hair",exclude=False)
    assert inverse.will_write and inverse.currently_excluded
    restored=service.apply(inverse)

    assert restored.status=="complete"
    assert not restored.excluded
    saved=ImageRecord(image)
    assert "red hair" in saved.annotation.all_structured_tags()
    assert saved.annotation.export_excluded==[]


def test_exact_training_exclusion_holds_a_stale_preview(tmp_path):
    image,_caption=_fixture(tmp_path)
    service=TrainingProjectionExclusionService()
    plan=service.plan(image,"red hair",exclude=True)

    concurrent=ImageRecord(image)
    concurrent.annotation.review_status="reviewed"
    concurrent.modified=True
    concurrent.save_sidecar(force=True)

    result=service.apply(plan)

    assert result.status=="held"
    saved=ImageRecord(image)
    assert saved.annotation.review_status=="reviewed"
    assert saved.annotation.export_excluded==[]


def test_training_exclusion_requires_a_confirmed_fact(tmp_path):
    image,caption=_fixture(tmp_path)
    before=image.with_suffix(".tags.json").read_bytes()
    service=TrainingProjectionExclusionService()

    plan=service.plan(image,"not confirmed",exclude=True)
    result=service.apply(plan)

    assert plan.disposition=="unsupported"
    assert result.status=="unsupported"
    assert image.with_suffix(".tags.json").read_bytes()==before
    assert caption.read_text(encoding="utf-8")=="red hair, blue eyes"


def test_training_exclusion_resolves_a_reviewed_alias_to_confirmed_identity(
    tmp_path,
):
    image,_caption=_fixture(tmp_path)
    knowledge=TagDatabase(tmp_path/"tags.json")
    canonical=knowledge.add_known_tag("blue eyes",category="appearance")
    canonical.aliases=["azure eyes"]
    knowledge._rebuild_lookup()
    knowledge.save()
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["azure eyes"]
    record.modified=True
    record.save_sidecar(force=True)
    service=TrainingProjectionExclusionService(knowledge=knowledge)

    plan=service.plan(image,"blue eyes",exclude=True)
    result=service.apply(plan)

    assert plan.will_write
    assert result.status=="complete"
    saved=ImageRecord(image,known_tags=knowledge)
    assert saved.annotation.sdxl_tags==["azure eyes"]
    assert saved.annotation.export_excluded==["azure eyes"]
