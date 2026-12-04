"""Exclusive typed video draft persistence with synthetic paths only."""
import json

import pytest

from core import video_generation_draft
from core.video_generation import Rational, VideoGenerationRequest
from core.video_generation_draft import VideoAuthoringDraft, load_video_draft, save_video_draft


def _request():
    return VideoGenerationRequest(task="t2v", model_resource_id="sha256:" + "a" * 64,
        positive_prompt="Synthetic motion", negative_prompt="", goal="", motion="",
        camera="", width=1280, height=704, frame_count=49, fps=Rational(24, 1), seed=4)


def test_draft_exclusive_publication_and_future_roundtrip(tmp_path):
    request = _request()
    future = request.to_dict()
    future["future_vendor_field"] = {"exact": [1, None, "raw"]}
    request = VideoGenerationRequest.from_dict(future)
    target = tmp_path / "video.json"
    assert save_video_draft(target, request) == target
    assert load_video_draft(target).to_dict() == future
    original = target.read_bytes()
    with pytest.raises(FileExistsError):
        save_video_draft(target, _request())
    assert target.read_bytes() == original
    assert not list(tmp_path.glob("*.tmp"))


def test_draft_rejects_stream_before_filesystem_access(tmp_path, monkeypatch):
    base = tmp_path / "video.json"
    base.write_bytes(b"original draft")
    stream = base.with_name("video.json:other.json")

    def forbidden(*args, **kwargs):
        pytest.fail("The draft path must be rejected before filesystem access.")

    monkeypatch.setattr(video_generation_draft, "_assert_unredirected", forbidden)
    monkeypatch.setattr(video_generation_draft, "read_stable_training_source", forbidden)
    with pytest.raises(ValueError, match="regular video draft"):
        load_video_draft(stream)
    with pytest.raises(ValueError, match=r"regular \.json draft"):
        save_video_draft(stream, _request())
    assert base.read_bytes() == b"original draft"


def test_draft_rejects_redirect_and_non_draft(tmp_path):
    source = tmp_path / "other.json"
    source.write_text(json.dumps({"schema_id": "foreign", "request": _request().to_dict()}), encoding="utf-8")
    with pytest.raises(ValueError, match="not a video draft"):
        load_video_draft(source)
    link = tmp_path / "link.json"
    try:
        link.symlink_to(source)
    except OSError:
        pytest.skip("Symlink privilege unavailable")
    with pytest.raises(RuntimeError, match="redirected"):
        save_video_draft(link, _request())


def test_oversized_draft_is_refused_before_open(tmp_path, monkeypatch):
    source = tmp_path / "oversized.json"
    original = b" " * 33
    source.write_bytes(original)
    monkeypatch.setattr(video_generation_draft, "MAX_JSON_BYTES", 32)

    def reject_open(*args, **kwargs):
        pytest.fail("An oversized draft must be refused before opening it.")

    with monkeypatch.context() as patch:
        patch.setattr(video_generation_draft.os, "open", reject_open)
        with pytest.raises(ValueError, match="byte limit"):
            load_video_draft(source)
    assert source.read_bytes() == original


def test_draft_refuses_duplicate_fields_without_changing_saved_bytes(tmp_path):
    source = tmp_path / "ambiguous.json"
    save_video_draft(source, _request())
    original = source.read_bytes()
    field = b'"positive_prompt":"Synthetic motion"'
    assert original.count(field) == 1
    ambiguous = original.replace(field, b'"positive_prompt":"Different intent",' + field)
    source.write_bytes(ambiguous)
    with pytest.raises(ValueError, match="ambiguous JSON"):
        load_video_draft(source)
    assert source.read_bytes() == ambiguous
    source.write_bytes(original)
    assert load_video_draft(source).to_dict() == _request().to_dict()


@pytest.mark.parametrize("schema_id, field", [
    (video_generation_draft.DRAFT_SCHEMA_ID, "request"),
    (video_generation_draft.AUTHORING_SCHEMA_ID, "authoring"),
])
@pytest.mark.parametrize("damage", ["missing", "wrong_type", "extra"])
def test_draft_refuses_malformed_envelope_without_rewriting_it(tmp_path, schema_id, field, damage):
    source = tmp_path / "draft.json"
    payload = {"schema_id": schema_id}
    if damage == "wrong_type":
        payload[field] = []
    elif damage == "extra":
        payload[field] = _request().to_dict()
        payload["future_envelope_field"] = {"keep": True}
    original = json.dumps(payload).encode("utf-8")
    source.write_bytes(original)

    with pytest.raises(ValueError, match=f"invalid {field} envelope"):
        load_video_draft(source)

    assert source.read_bytes() == original


def test_unfinished_authoring_roundtrip_and_exclusive_publication(tmp_path):
    controls = {"task": "i2v", "positive": "A synthetic character turns", "negative": "",
        "motion": "turns", "camera": "", "append_intent": False,
        "width": 512, "height": 288, "frames": 17, "fps": 12, "seed": "not chosen",
        "final_width": 0, "final_height": 0, "detail_preference": "faithful",
        "output_cap_mib": 256, "reserve_mib": 512,
        "models": {"transformer": "", "text_encoder": "sha256:" + "b" * 64, "vae": ""},
        "source_image": None}
    draft = VideoAuthoringDraft(controls)
    path = tmp_path / "unfinished.json"
    save_video_draft(path, draft)
    assert load_video_draft(path) == draft
    original = path.read_bytes()
    with pytest.raises(FileExistsError):
        save_video_draft(path, draft)
    assert path.read_bytes() == original
    assert not list(tmp_path.glob("*.tmp"))

    draft.controls["models"]["transformer"] = "partial"
    invalid = tmp_path / "invalid.json"
    with pytest.raises(ValueError, match="exact full SHA-256"):
        save_video_draft(invalid, draft)
    assert not invalid.exists()
    assert not list(tmp_path.glob("*.tmp"))


def test_unfinished_authoring_rejects_forged_identity_and_bad_schema(tmp_path):
    controls = {"task": "t2v", "positive": "", "negative": "", "motion": "",
        "camera": "", "append_intent": False, "width": 512, "height": 288,
        "frames": 17, "fps": 12, "seed": "0", "final_width": 0,
        "final_height": 0, "detail_preference": "faithful",
        "output_cap_mib": 256, "reserve_mib": 512,
        "models": {"transformer": "partial", "text_encoder": "", "vae": ""},
        "source_image": None}
    with pytest.raises(ValueError, match="exact full SHA-256"):
        VideoAuthoringDraft(controls)
    controls["models"]["transformer"] = ""
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"schema_id": "collectigen.video-draft-authoring.v1",
        "authoring": {"controls": dict(controls, task="unknown"), "baseline": None}}), encoding="utf-8")
    with pytest.raises(ValueError, match="task"):
        load_video_draft(path)
    controls["source_image"] = {"sha256": "d" * 64, "byte_length": 123,
        "source_state_sha256": "e" * 64}
    with pytest.raises(ValueError, match="cannot retain an image source"):
        VideoAuthoringDraft(controls)
