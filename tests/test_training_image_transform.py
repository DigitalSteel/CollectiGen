from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image

from core import (
    ImageRecord,TagDatabase,TrainingCandidateSelectionService,TrainingGoal,
    plan_training_image_transform,render_training_image,
)


def _candidate(path: Path):
    record=ImageRecord(path); record.annotation.sdxl_tags=["concept"]
    record.modified=True; record.save_sidecar(force=True)
    return TrainingCandidateSelectionService(
        TagDatabase(path.parent/"tags.json")
    ).plan((path,),TrainingGoal("Teach concept")).candidates[0]


def test_training_transform_preserves_supported_static_source_bytes(tmp_path):
    image=tmp_path/"transparent.png"
    Image.new("RGBA",(32,24),(10,20,30,128)).save(image)
    before=image.read_bytes(); candidate=_candidate(image)

    plan=plan_training_image_transform(candidate)
    result=render_training_image(candidate,plan)

    assert plan.byte_copy
    assert plan.output_extension=="png"
    assert "preserve_alpha_in_source_bytes" in plan.operations
    assert result.payload==before
    assert image.read_bytes()==before
    assert result.output_dimensions==(32,24)
    assert result.output_mode=="RGBA"


def test_training_transform_applies_orientation_and_records_lossless_png(tmp_path):
    image=tmp_path/"rotated.jpg"
    exif=Image.Exif(); exif[274]=6
    Image.new("RGB",(40,20),"red").save(image,format="JPEG",exif=exif)
    candidate=_candidate(image); before=image.read_bytes()

    plan=plan_training_image_transform(candidate)
    result=render_training_image(candidate,plan)

    assert not plan.byte_copy
    assert plan.expected_dimensions==(20,40)
    assert "apply_exif_orientation" in plan.operations
    assert "encode_lossless_png" in plan.operations
    assert result.output_dimensions==(20,40)
    assert result.plan.engine=="Pillow"
    assert image.read_bytes()==before


def test_training_transform_selects_first_animation_frame_and_converts_palette_alpha(
    tmp_path,
):
    image=tmp_path/"animated.gif"
    first=Image.new("RGBA",(24,16),(255,0,0,120))
    second=Image.new("RGBA",(24,16),(0,0,255,255))
    first.save(image,save_all=True,append_images=[second],duration=100,loop=0)
    candidate=_candidate(image)

    plan=plan_training_image_transform(candidate)
    result=render_training_image(candidate,plan)

    assert not plan.byte_copy
    assert "select_first_frame" in plan.operations
    assert plan.output_format=="PNG"
    with Image.open(BytesIO(result.payload)) as opened:
        assert getattr(opened,"n_frames",1)==1
        assert opened.mode in {"RGB","RGBA"}


def test_training_transform_refuses_changed_source_and_cancellation(tmp_path):
    image=tmp_path/"sample.png"
    Image.new("RGB",(24,24),"black").save(image)
    candidate=_candidate(image); plan=plan_training_image_transform(candidate)
    Image.new("RGB",(24,24),"white").save(image)

    try:
        render_training_image(candidate,plan)
    except RuntimeError as exc:
        assert "changed after package preview" in str(exc)
    else:
        raise AssertionError("Changed source bytes must be refused.")

    image.write_bytes(candidate.image.read_bytes())
    try:
        render_training_image(candidate,plan,should_cancel=lambda:True)
    except InterruptedError:
        pass
    else:
        raise AssertionError("Cancellation must stop image preparation.")
