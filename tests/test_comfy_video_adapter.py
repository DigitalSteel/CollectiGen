"""Native video adapter checks with a synthetic held runtime and fake HTTP API."""
from __future__ import annotations

import base64
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace

from PIL import Image
import pytest

import core.comfy_video_adapter as module
from core.comfy_video_adapter import NativeComfyVideoAdapter, expected_resize_transform
from core.video_generation import ImageSourceReference, Rational, VideoGenerationRequest


A, B, C, D = (letter * 64 for letter in "abcd")


def image_bytes(size=(64, 64)):
    buffer = BytesIO()
    Image.new("RGB", size, (10, 20, 30)).save(buffer, format="PNG")
    return buffer.getvalue()


def info():
    def entry(required, optional=None, output=False):
        return {"input": {"required": required, "optional": optional or {}},
                "output_node": output}
    return {
        "UNETLoader": entry({"unet_name": [["wan5b.safetensors"]], "weight_dtype": [["default"]]}),
        "CLIPLoader": entry({"clip_name": [["umt5.safetensors"]], "type": [["wan"]]},
                            {"device": [["default"]]}),
        "VAELoader": entry({"vae_name": [["wanvae.safetensors"]]}),
        "CLIPTextEncode": entry({"text": ["STRING"], "clip": ["CLIP"]}),
        "ModelSamplingSD3": entry({"model": ["MODEL"], "shift": ["FLOAT", {"min": 0, "max": 100}]}),
        "Wan22ImageToVideoLatent": entry({"vae": ["VAE"],
            "width": ["INT", {"min": 32, "max": 8192, "step": 32}],
            "height": ["INT", {"min": 32, "max": 8192, "step": 32}],
            "length": ["INT", {"min": 1, "max": 8192, "step": 4}],
            "batch_size": ["INT", {"min": 1, "max": 4096}]},
            {"start_image": ["IMAGE"]}),
        "LoadImage": entry({"image": [["other-user-upload.png"]]}),
        "KSampler": entry({"model": ["MODEL"], "seed": ["INT", {"min": 0}],
            "steps": ["INT", {"min": 1}], "cfg": ["FLOAT", {"min": 0}],
            "sampler_name": [["uni_pc"]], "scheduler": [["simple"]],
            "positive": ["CONDITIONING"], "negative": ["CONDITIONING"],
            "latent_image": ["LATENT"], "denoise": ["FLOAT", {"min": 0, "max": 1}]}),
        "VAEDecode": entry({"samples": ["LATENT"], "vae": ["VAE"]}),
        "CreateVideo": entry({"images": ["IMAGE"], "fps": ["FLOAT", {"min": 1, "max": 120}]},
                             {"audio": ["AUDIO"]}),
        "SaveVideo": entry({"video": ["VIDEO"], "filename_prefix": ["STRING"],
                            "format": [["mp4"]], "codec": [["h264"]]}, output=True),
    }


class FakeTransport:
    def __init__(self):
        self.schemas = info()
        self.version = "0.3.59"
        self.uploads = []
        self.bad_upload = False

    def system_stats(self):
        return {"system": {"comfyui_version": self.version},
                "devices": [{"type": "cuda", "vram_total": 16 * 1024**3,
                             "vram_free": 8 * 1024**3, "name": "private device name"}]}

    def object_info(self, node):
        return {node: deepcopy(self.schemas[node])}

    def upload_source(self, raw, *, source_sha256, output_token):
        self.uploads.append((raw, source_sha256, output_token))
        name = f"collectigen_{output_token}_source.png"
        if not self.bad_upload:
            self.schemas["LoadImage"]["input"]["required"]["image"][0].append(name)
        return {"name": name if not self.bad_upload else "foreign.png", "type": "input", "subfolder": ""}


def fixture(monkeypatch, tmp_path, *, source=None, size=(64, 64), version="0.3.59"):
    source_root = tmp_path / "source"
    source_root.mkdir()
    version_raw = f'__version__ = "{version}"\n'.encode()
    (source_root / "comfyui_version.py").write_bytes(version_raw)
    preview = SimpleNamespace(fingerprint="f" * 64,
        source_hashes={"comfyui_version.py": sha256(version_raw).hexdigest()},
        model_bindings={"transformer": {"resource_id": "sha256:" + A,
                                         "file_name": "wan5b.safetensors"},
                        "text_encoder": {"resource_id": "sha256:" + B,
                                         "file_name": "umt5.safetensors"},
                        "vae": {"resource_id": "sha256:" + C,
                                "file_name": "wanvae.safetensors"}},
        config=SimpleNamespace(port=8189, source_root=source_root))
    receipt = SimpleNamespace(preview=preview, nonce="nonce")
    monkeypatch.setattr(module, "verify_runtime", lambda value: preview)
    transport = FakeTransport()
    transport.version = version
    raw = image_bytes(size) if source is None else source
    source_ref = ImageSourceReference(sha256(raw).hexdigest(), len(raw), D)
    request = VideoGenerationRequest(task="i2v", model_resource_id="sha256:" + A,
        positive_prompt="Synthetic scene", negative_prompt="", goal="", motion="", camera="",
        width=64, height=64, frame_count=5, fps=Rational(24, 1), seed=7,
        source_image=source_ref)
    current = {"raw": raw, "state": D}
    adapter = NativeComfyVideoAdapter(receipt,
        source_image_provider=lambda ref: current["raw"],
        source_state_provider=lambda ref: {"source_state_sha256": current["state"],
                                           "origin": "synthetic"}, transport=transport)
    return adapter, transport, current, request, preview


def protected_fixture(monkeypatch, tmp_path):
    adapter, transport, current, request, preview = fixture(monkeypatch, tmp_path, version="0.36.0")
    preview.config.protected_loader = True
    context = {"owner_id": "collectigen.comfy-wan-runtime", "owner_version": "1", "protected_mode": True,
        "owner_locator": str(tmp_path / "owner" / "comfy-runtime-owner.json"), "execution_id": "1" * 32,
        "runtime_fingerprint": preview.fingerprint, "resource_ids": tuple("sha256:" + x for x in (A, B, C)),
        "required_set_digest": "2" * 64, "binding_digest": "3" * 64}
    adapter.runtime_receipt.protected_verifier = lambda held: deepcopy(context)
    prepared = adapter.prepare(adapter.bind_request_versions(request))
    return adapter, prepared, context


def test_manual_runtime_cannot_claim_protected_usage_from_prepared_metadata(monkeypatch, tmp_path):
    adapter, _, _, request, _ = fixture(monkeypatch, tmp_path)
    prepared = adapter.prepare(adapter.bind_request_versions(request))
    assert adapter.protected_usage_context(prepared) is None
    prepared["protected_usage_context"] = {"protected_mode": True}
    with pytest.raises(ValueError, match="ownership changed"):
        adapter.revalidate(prepared)


@pytest.mark.parametrize("change", ["lease", "inputs", "fingerprint", "verifier"])
def test_protected_context_is_fresh_and_rejects_later_owner_drift(monkeypatch, tmp_path, change):
    adapter, prepared, context = protected_fixture(monkeypatch, tmp_path)
    reviewed = adapter.protected_usage_context(prepared)
    assert reviewed["resource_ids"] == list(context["resource_ids"])
    prepared["protected_usage_context"] = reviewed
    adapter.revalidate(prepared)
    if change == "lease": context["execution_id"] = "4" * 32
    elif change == "inputs": context["resource_ids"] = ("sha256:" + A,)
    elif change == "fingerprint": context["runtime_fingerprint"] = "5" * 64
    else: adapter.runtime_receipt.protected_verifier = None
    with pytest.raises(ValueError):
        adapter.protected_usage_context(prepared)


@pytest.mark.parametrize("devices,admitted", [
    ([], False), ([{"type":"cpu", "vram_total":64*1024**3}], False),
    ([{"type":"cuda", "vram_total":15*1024**3-1}], False),
    ([{"type":"cuda", "vram_total":15*1024**3}], True),
    ([{"type":"cuda", "vram_total":None}], False),
    ([{"type":"cuda", "vram_total":8*1024**3}, {"type":"cuda", "vram_total":24*1024**3}], False),
])
def test_first_video_recipe_requires_qualified_device_capacity(monkeypatch, tmp_path, devices, admitted):
    adapter, transport, _, request, _ = fixture(monkeypatch, tmp_path)
    transport.system_stats = lambda: {"system":{"comfyui_version":transport.version}, "devices":devices}
    if admitted:
        assert adapter.bind_request_versions(request).runtime_version
    else:
        with pytest.raises(ValueError, match="16 GiB-class"):
            adapter.bind_request_versions(request)
    assert not transport.uploads


def test_prepare_is_read_only_and_upload_is_deferred(monkeypatch, tmp_path):
    adapter, transport, current, request, preview = fixture(monkeypatch, tmp_path)
    bound = adapter.bind_request_versions(request)
    assert bound.resources == ("sha256:" + B, "sha256:" + C)
    prepared = adapter.prepare(bound)
    assert not transport.uploads
    assert "memory_observation" not in prepared
    assert adapter.prepared_memory_observation["available_vram_gib"] == 8
    assert adapter.prepared_memory_observation["assessment"]["status"] == "not_proven"
    assert "private device name" not in str(adapter.prepared_memory_observation)
    assert prepared["runtime_fingerprint"] == preview.fingerprint
    assert prepared["graph_plan"]["manifest"]["planned_owned_upload"] is True
    assert prepared["graph_plan"]["graph"]["56"]["inputs"]["image"].startswith("collectigen_")
    assert base64.b64decode(prepared["source_image_base64"]) == current["raw"]
    with pytest.raises(ValueError, match="durably assigned"):
        adapter.upload_source(prepared)
    prepared["execution_identity"] = {"job_id": "1" * 32, "attempt_id": "2" * 32}
    adapter.revalidate(prepared)
    uploaded = adapter.upload_source(prepared)
    assert uploaded["source_sha256"] == request.source_image.sha256
    assert len(transport.uploads) == 1


@pytest.mark.parametrize("free,expected", [
    (0, "measured"), (None, "unknown"), (True, "unknown"),
    (17 * 1024**3, "unknown"), (1 << 65, "unknown"),
])
def test_native_free_vram_observation_is_bounded_and_never_a_fit_claim(
        monkeypatch, tmp_path, free, expected):
    adapter, transport, _, request, _ = fixture(monkeypatch, tmp_path)
    transport.system_stats = lambda: {"system": {"comfyui_version": transport.version},
        "devices": [{"type": "cuda", "vram_total": 16 * 1024**3,
                     "vram_free": free}]}
    prepared = adapter.prepare(adapter.bind_request_versions(request))
    observation = adapter.prepared_memory_observation
    assert observation["status"] == expected
    assert observation["assessment"]["status"] == ("limited" if free == 0 else "unknown")
    assert observation["assessment"]["required_peak_gib"] is None


def test_absurd_native_vram_total_is_not_projected_as_a_measurement():
    from core.comfy_video_adapter import NativeComfyVideoAdapter
    observation = NativeComfyVideoAdapter._memory_observation({
        "vram_total": 1 << 65, "vram_free": 8 * 1024**3})
    assert observation["status"] == "unknown"
    assert observation["available_vram_gib"] is None


def test_revalidation_returns_fresh_free_vram_without_changing_prepared_request(
        monkeypatch, tmp_path):
    adapter, transport, _, request, _ = fixture(monkeypatch, tmp_path)
    exact = adapter.prepare(adapter.bind_request_versions(request))
    frozen_observation = deepcopy(adapter.prepared_memory_observation)
    transport.system_stats = lambda: {"system": {"comfyui_version": transport.version},
        "devices": [{"type": "cuda", "vram_total": 16 * 1024**3,
                     "vram_free": 0}]}
    current = adapter.revalidate(exact)
    assert current["available_vram_gib"] == 0
    assert current["assessment"]["status"] == "limited"
    assert adapter.prepared_memory_observation == frozen_observation
    assert "memory_observation" not in exact


def test_source_state_bytes_runtime_and_schema_drift_block(monkeypatch, tmp_path):
    adapter, transport, current, request, preview = fixture(monkeypatch, tmp_path)
    prepared = adapter.prepare(adapter.bind_request_versions(request))
    current["state"] = "e" * 64
    with pytest.raises(ValueError, match="source state"):
        adapter.revalidate(prepared)
    current["state"] = D
    current["raw"] = image_bytes((96, 64))
    with pytest.raises(ValueError, match="source bytes"):
        adapter.revalidate(prepared)
    current["raw"] = image_bytes()
    transport.version = "0.3.60"
    with pytest.raises(ValueError, match="differs"):
        adapter.revalidate(prepared)
    transport.version = "0.3.59"
    transport.schemas["SaveVideo"]["input"]["required"]["codec"] = [["av1"]]
    with pytest.raises(ValueError):
        adapter.revalidate(prepared)


def test_unrelated_image_choices_do_not_change_graph_but_upload_must_appear(monkeypatch, tmp_path):
    adapter, transport, _, request, _ = fixture(monkeypatch, tmp_path)
    prepared = adapter.prepare(adapter.bind_request_versions(request))
    transport.schemas["LoadImage"]["input"]["required"]["image"][0].append("somebody-else.png")
    adapter.revalidate(prepared)
    prepared["execution_identity"] = {"job_id": "1" * 32, "attempt_id": "2" * 32}
    transport.bad_upload = True
    with pytest.raises(ValueError, match="exact planned"):
        adapter.upload_source(prepared)


def test_resize_requires_exact_reviewed_native_transform(monkeypatch, tmp_path):
    adapter, _, _, request, _ = fixture(monkeypatch, tmp_path, size=(96, 64))
    bound = adapter.bind_request_versions(request)
    with pytest.raises(ValueError, match="center-crop transform"):
        adapter.prepare(bound)
    transform = expected_resize_transform(request.source_image.sha256, 96, 64, 64, 64)
    reviewed = replace(bound, source_image=replace(bound.source_image,
                                                   transform_sha256=transform))
    plan = adapter.prepare(reviewed, reviewed_loss=True)
    assert plan["graph_plan"]["requires_review"] is True
    assert plan["reviewed_loss"] is True


def test_t2v_has_no_upload_and_version_binding_rejects_other_model(monkeypatch, tmp_path):
    adapter, transport, _, request, _ = fixture(monkeypatch, tmp_path)
    t2v = replace(request, task="t2v", source_image=None)
    bound = adapter.bind_request_versions(t2v)
    prepared = adapter.prepare(bound)
    assert "source_image_base64" not in prepared
    assert adapter.upload_source(prepared) is None
    assert not transport.uploads
    with pytest.raises(ValueError, match="transformer"):
        adapter.bind_request_versions(replace(t2v, model_resource_id="sha256:" + D))
    with pytest.raises(ValueError, match="Explicit video"):
        adapter.bind_request_versions(replace(t2v, runtime_version="other"))


def test_malformed_load_image_schema_blocks_planned_upload(monkeypatch, tmp_path):
    adapter, transport, _, request, _ = fixture(monkeypatch, tmp_path)
    transport.schemas["LoadImage"]["input"]["required"]["image"] = ["STRING"]
    with pytest.raises(ValueError, match="enumerated"):
        adapter.prepare(adapter.bind_request_versions(request))


def test_admitted_036_requires_matching_held_source_and_live_stats(monkeypatch, tmp_path):
    adapter, transport, _, request, preview = fixture(monkeypatch, tmp_path, version="0.36.0")
    bound = adapter.bind_request_versions(request)
    assert bound.runtime_version == "0.36.0"
    adapter.prepare(bound)
    transport.version = "0.3.59"
    with pytest.raises(ValueError, match="differs"):
        adapter.prepare(bound)
    transport.version = "0.36.0"
    (preview.config.source_root / "comfyui_version.py").write_text('__version__ = "0.3.59"\n')
    with pytest.raises(ValueError, match="version file changed"):
        adapter.prepare(bound)


def test_unadmitted_source_version_is_rejected(monkeypatch, tmp_path):
    adapter, _, _, request, _ = fixture(monkeypatch, tmp_path, version="0.99.0")
    with pytest.raises(ValueError, match="not admitted"):
        adapter.bind_request_versions(request)
