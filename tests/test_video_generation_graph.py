"""Synthetic graph checks: no Comfy process, models, media, or uploads."""
from dataclasses import replace

import pytest

from core.video_generation import ImageSourceReference, Rational, VideoGenerationRequest
from core.video_generation_graph import (
    GraphContractError, ResourceBinding, UploadedImageReference,
    build_wan22_ti2v_graph,
)


A, B, C, D, E = (letter * 64 for letter in "abcde")
TEMPLATE = D
TRANSFORMER = ResourceBinding("transformer", "sha256:" + A, "wan5b.safetensors")
ENCODER = ResourceBinding("text_encoder", "sha256:" + B, "umt5.safetensors")
VAE = ResourceBinding("vae", "sha256:" + C, "wanvae.safetensors")


def request(task="t2v", **changes):
    values = dict(task=task, model_resource_id=TRANSFORMER.resource_id,
                  positive_prompt="synthetic still life", negative_prompt="blur",
                  goal="", motion="", camera="", width=1280, height=704,
                  frame_count=49, fps=Rational(24, 1), seed=17,
                  source_image=ImageSourceReference(E, 1234, D) if task == "i2v" else None,
                  resources=(ENCODER.resource_id, VAE.resource_id),
                  template_version="sha256:" + TEMPLATE,
                  adapter_version="wan5b-graph-v1", runtime_version="synthetic-comfy-1")
    values.update(changes)
    return VideoGenerationRequest(**values)


def object_info(upload="collectigen_synthetic1234_source.png"):
    def entry(required, optional=None, output=False):
        return {"input": {"required": required, "optional": optional or {}},
                "output_node": output}
    return {
        "UNETLoader": entry({"unet_name": [[TRANSFORMER.file_name]],
                             "weight_dtype": [["default"]]}),
        "CLIPLoader": entry({"clip_name": [[ENCODER.file_name]], "type": [["wan"]]},
                            {"device": [["default"]]}),
        "VAELoader": entry({"vae_name": [[VAE.file_name]]}),
        "CLIPTextEncode": entry({"text": ["STRING"], "clip": ["CLIP"]}),
        "ModelSamplingSD3": entry({"model": ["MODEL"], "shift": ["FLOAT", {"min": 0, "max": 100}]}),
        "Wan22ImageToVideoLatent": entry({"vae": ["VAE"],
            "width": ["INT", {"min": 32, "max": 8192, "step": 32}],
            "height": ["INT", {"min": 32, "max": 8192, "step": 32}],
            "length": ["INT", {"min": 1, "max": 8192, "step": 4}],
            "batch_size": ["INT", {"min": 1, "max": 4096}]},
            {"start_image": ["IMAGE"]}),
        "LoadImage": entry({"image": [[upload]]}),
        "KSampler": entry({"model": ["MODEL"], "seed": ["INT", {"min": 0}],
            "steps": ["INT", {"min": 1}], "cfg": ["FLOAT", {"min": 0}],
            "sampler_name": [["uni_pc"]], "scheduler": [["simple"]],
            "positive": ["CONDITIONING"], "negative": ["CONDITIONING"],
            "latent_image": ["LATENT"], "denoise": ["FLOAT", {"min": 0, "max": 1}]}),
        "VAEDecode": entry({"samples": ["LATENT"], "vae": ["VAE"]}),
        "CreateVideo": entry({"images": ["IMAGE"], "fps": ["FLOAT", {"min": 1, "max": 120}]},
                             {"audio": ["AUDIO"]}),
        "SaveVideo": entry({"video": ["VIDEO"], "filename_prefix": ["STRING"],
                            "format": [["mp4", "webm"]], "codec": [["h264", "av1"]]},
                           output=True),
    }


def build(req=None, **changes):
    options = dict(request=req or request(), transformer=TRANSFORMER,
                   text_encoder=ENCODER, vae=VAE, object_info=object_info(),
                   template_sha256=TEMPLATE, runtime_version="synthetic-comfy-1",
                   adapter_version="wan5b-graph-v1", output_token="synthetic1234")
    options.update(changes)
    return build_wan22_ti2v_graph(**options)


def test_t2v_graph_has_exact_separate_bindings_and_silent_mp4_output():
    plan = build()
    assert "56" not in plan.graph
    assert "start_image" not in plan.graph["55"]["inputs"]
    assert plan.graph["37"]["inputs"]["unet_name"] == TRANSFORMER.file_name
    assert plan.graph["38"]["inputs"] == {"clip_name": ENCODER.file_name,
                                          "type": "wan", "device": "default"}
    assert plan.graph["39"]["inputs"]["vae_name"] == VAE.file_name
    assert plan.graph["3"]["inputs"]["latent_image"] == ["55", 0]
    assert plan.graph["57"]["inputs"] == {"images": ["8", 0], "fps": 24.0}
    assert plan.graph["58"]["inputs"]["format"] == "mp4"
    assert plan.graph["58"]["inputs"]["codec"] == "h264"
    assert plan.manifest["audio_policy"] == "silent"
    assert len(plan.fingerprint) == 64 and not plan.requires_review
    assert build().fingerprint == plan.fingerprint


def test_i2v_exact_owned_upload_and_resize_loss():
    source = ImageSourceReference(E, 1234, D, transform_sha256=A)
    req = request("i2v", source_image=source)
    uploaded = UploadedImageReference(E, D, 1234, 1024, 576,
                                      "collectigen_synthetic1234_source.png", A)
    plan = build(req, uploaded_image=uploaded)
    assert plan.graph["56"]["class_type"] == "LoadImage"
    assert plan.graph["55"]["inputs"]["start_image"] == ["56", 0]
    assert plan.requires_review
    assert plan.translation_report[0]["field"] == "source_image.geometry"
    with pytest.raises(GraphContractError, match="exact request source"):
        build(req, uploaded_image=replace(uploaded, source_sha256=B))
    with pytest.raises(GraphContractError, match="transform identity"):
        build(request("i2v"), uploaded_image=replace(uploaded, transform_sha256=""))


def test_planned_upload_admits_only_exact_owned_name_before_upload():
    req = request("i2v")
    uploaded = UploadedImageReference(E, D, 1234, 1280, 704,
                                      "collectigen_synthetic1234_source.png")
    info = object_info(upload="some-other-upload.png")
    with pytest.raises(GraphContractError, match="does not admit"):
        build(req, uploaded_image=uploaded, object_info=info)
    plan = build(req, uploaded_image=uploaded, object_info=info,
                 planned_owned_upload=True)
    assert plan.manifest["planned_owned_upload"] is True
    assert plan.graph["56"]["inputs"]["image"] == uploaded.upload_name
    info["LoadImage"]["input"]["required"]["image"] = ["STRING"]
    with pytest.raises(GraphContractError, match="valid LoadImage"):
        build(req, uploaded_image=uploaded, object_info=info,
              planned_owned_upload=True)


def test_foreign_resource_names_missing_nodes_and_runtime_choice_mismatch():
    with pytest.raises(GraphContractError, match="does not admit"):
        build(transformer=replace(TRANSFORMER, file_name="foreign.safetensors"))
    info = object_info()
    del info["Wan22ImageToVideoLatent"]
    with pytest.raises(GraphContractError, match="lacks Wan22ImageToVideoLatent"):
        build(object_info=info)
    info = object_info()
    info["SaveVideo"]["input"]["required"]["codec"] = [["av1"]]
    with pytest.raises(GraphContractError, match="does not admit"):
        build(object_info=info)
    info = object_info()
    info["SaveVideo"]["output_node"] = False
    with pytest.raises(GraphContractError, match="output node"):
        build(object_info=info)


def test_template_runtime_and_unknown_request_cannot_silently_execute():
    with pytest.raises(GraphContractError, match="template differs"):
        build(request(template_version="sha256:" + A))
    with pytest.raises(GraphContractError, match="runtime differs"):
        build(request(runtime_version="foreign-runtime"))
    raw = request().to_dict()
    raw["future_field"] = {"keep": True}
    future = VideoGenerationRequest.from_dict(raw)
    assert future.to_dict() == raw
    with pytest.raises(GraphContractError, match="Unknown or unmapped"):
        build(future)
    future_schema = VideoGenerationRequest.from_dict({**raw, "schema_version": 2})
    with pytest.raises(GraphContractError, match="supported v1"):
        build(future_schema)


def test_representability_bounds_and_untranslated_intent_are_explicit():
    with pytest.raises(GraphContractError, match="exactly representable"):
        build(request(fps=Rational(30000, 1001)))
    with pytest.raises(GraphContractError, match=r"4n\+1"):
        build(request(frame_count=50))
    with pytest.raises(GraphContractError, match="multiples of 32"):
        build(request(width=1279))
    plan = build(request(goal="cinematic", motion="arc", camera="pan"))
    assert plan.requires_review
    assert {row["field"] for row in plan.translation_report} == {"goal", "motion", "camera"}
    assert plan.graph["6"]["inputs"]["text"] == "synthetic still life"


def test_names_and_source_receipts_are_not_paths_or_guessable_defaults():
    with pytest.raises(GraphContractError, match="safe explicit"):
        ResourceBinding("vae", "sha256:" + C, "../foreign.safetensors")
    with pytest.raises(GraphContractError, match="owned PNG name"):
        UploadedImageReference(E, D, 1234, 1024, 576, "../source.png")
    with pytest.raises(GraphContractError, match="caller-owned token"):
        build(output_token="shared")
