"""FLOW-02A: no-launch golden boundary for the original Anima worker.

The fixture models the worker-consumed package subset, not the canonical package
producer or an installed trainer. No caller/process/resource qualification is
inferred. Import the stdlib-only worker directly to avoid application startup.
"""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import struct
import tomllib
import zlib

import pytest


SOURCE = Path(__file__).resolve().parents[1] / "core/training_anima_worker.py"
spec = importlib.util.spec_from_file_location("anima_golden_worker", SOURCE)
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


@pytest.fixture(autouse=True)
def no_trainer_entry(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Golden contract checks must never invoke the trainer entry")
    monkeypatch.setattr(worker, "execute", forbidden)
    monkeypatch.setattr(worker.runpy, "run_path", forbidden)


def png():
    def chunk(kind, payload):
        return (struct.pack(">I", len(payload)) + kind + payload
                + struct.pack(">I", zlib.crc32(kind + payload) & 0xffffffff))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00\x12\x34\x56")) + chunk(b"IEND", b""))


def package_contract(tmp_path, *, resolution=256, rank=4, accumulation=1, repeats=1):
    package = tmp_path / "generated package"; package.mkdir()
    work = tmp_path / "generated run" / "work"; work.mkdir(parents=True)
    payloads = {"images/training/first.png": png(),
                "captions/training/first.txt": "generated subject, café, 青\n".encode(),
                "images/training/second.png": png(),
                "captions/training/second.txt": b"generated second subject\n"}
    for name, raw in payloads.items():
        path = package / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
    items = [{"role": "training", "artifact_id": identity * 24,
              "image_path": f"images/training/{name}.png",
              "caption_path": f"captions/training/{name}.txt"}
             for identity, name in (("a", "first"), ("b", "second"))]
    # These paths deliberately do not exist: validation examples must not enter training.
    items.append({"role": "holdout", "artifact_id": "c" * 24,
                  "image_path": "images/holdout/not-staged.png",
                  "caption_path": "captions/holdout/not-staged.txt"})
    manifest = {"package_fingerprint": "d" * 64, "package_plan": {"items": items},
                "artifacts": [{"path": name, "kind": "image" if name.endswith(".png") else "caption",
                               "size": len(raw), "sha256": sha256(raw).hexdigest()}
                              for name, raw in payloads.items()]}
    raw = json.dumps(manifest, ensure_ascii=False, sort_keys=True).encode()
    (package / "collectigen-training-manifest.json").write_bytes(raw)
    contract = {"package": {"path": str(package), "fingerprint": "d" * 64,
                            "manifest_sha256": sha256(raw).hexdigest()},
                "resources": {role: {"path": str(tmp_path / f"generated-{role}.safetensors")}
                              for role in ("base", "qwen", "vae")},
                "settings": {"resolution": resolution, "rank": rank, "batch_size": 1,
                             "gradient_accumulation": accumulation, "repeats": repeats,
                             "learning_rate": 2e-5, "max_steps": 12, "seed": 73}}
    return package, work, contract, payloads


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("resolution,rank,accumulation,repeats", [(256, 4, 1, 1), (512, 8, 4, 3)])
def test_exact_dataset_and_full_trainer_arguments(tmp_path, resolution, rank, accumulation, repeats):
    package, work, contract, payloads = package_contract(tmp_path, resolution=resolution,
        rank=rank, accumulation=accumulation, repeats=repeats)
    before = snapshot(package)
    dataset = worker._stage_dataset(contract, work)
    assert tomllib.loads(dataset.read_text(encoding="utf-8")) == {"datasets": [{
        "resolution": resolution, "batch_size": 1, "subsets": [{
            "image_dir": str(work / "dataset/images"), "num_repeats": repeats,
            "caption_extension": ".txt"}]}]}
    assert snapshot(work / "dataset/images") == {
        identity * 24 + suffix: payloads[f"{folder}/training/{name}{suffix}"]
        for identity, name in (("a", "first"), ("b", "second"))
        for folder, suffix in (("images", ".png"), ("captions", ".txt"))}
    assert worker._arguments(contract, work, dataset) == [
        "--pretrained_model_name_or_path", str(tmp_path / "generated-base.safetensors"),
        "--qwen3", str(tmp_path / "generated-qwen.safetensors"),
        "--vae", str(tmp_path / "generated-vae.safetensors"),
        "--dataset_config", str(dataset), "--output_dir", str(work / "output"),
        "--output_name", "anima-lora", "--save_model_as", "safetensors",
        "--network_module", "networks.lora_anima", "--network_dim", str(rank),
        "--network_alpha", str(rank), "--learning_rate", "2e-05",
        "--optimizer_type", "AdamW", "--lr_scheduler", "constant",
        "--max_train_steps", "12", "--train_batch_size", "1",
        "--gradient_accumulation_steps", str(accumulation), "--mixed_precision", "bf16",
        "--seed", "73", "--network_train_unet_only", "--cache_text_encoder_outputs",
        "--gradient_checkpointing", "--timestep_sampling", "sigmoid",
        "--discrete_flow_shift", "1.0", "--qwen_image_vae_2d"]
    assert snapshot(package) == before
    assert not list((work / "output").iterdir())


@pytest.mark.parametrize("changed", ["images/training/first.png", "captions/training/first.txt",
                                    "collectigen-training-manifest.json"])
def test_changed_package_refuses_before_trainer_or_output(tmp_path, changed):
    package, work, contract, _ = package_contract(tmp_path)
    path = package / changed
    raw = path.read_bytes()
    path.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])  # same length; catches content, not only size
    before = snapshot(package)
    with pytest.raises(worker.WorkerError, match="anima_worker_(artifact|package)_changed"):
        worker._stage_dataset(contract, work)
    assert snapshot(package) == before
    assert not (work / "dataset.toml").exists()
    assert not (work / "output").exists()
