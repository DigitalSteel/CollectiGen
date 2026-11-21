"""Pairing/control-flow simulations for selected package preparation.

These tests use shared-writer generated packages and explicit stdlib native
stand-ins. They do not qualify real decoder, NumPy, Torch, or trainer numeric
behavior; installed-runtime pixel equality has a separate qualification gate.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from hashlib import sha256
import json
from pathlib import Path
import struct
from types import SimpleNamespace
import zlib

import pytest

from core import training_dataset_preparation as preparation
from core.training_adapter_preview import SdxlLoraRecipe
from core.training_configuration import TrainingConfiguration
from training_adapter_fixtures import adapter_package


def _png(color):
    width = height = 1024
    scan = b"".join(b"\0" + bytes(color) * width for _ in range(height))
    def chunk(kind, value):
        return struct.pack(">I", len(value)) + kind + value + struct.pack(">I", zlib.crc32(kind + value))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(scan, level=9)) + chunk(b"IEND", b""))


@dataclass(frozen=True)
class _Array:
    signature: str
    shape: tuple[int, int, int]
    dtype: object


@dataclass(frozen=True)
class _Tensor:
    signature: str
    shape: tuple[int, ...]
    dtype: object
    normalized: bool = False
    device: object = field(default_factory=lambda: SimpleNamespace(type="cpu"))

    def permute(self, *axes):
        return replace(self, shape=tuple(self.shape[index] for index in axes))

    def float(self):
        return replace(self, dtype=_Torch.float32)

    def div(self, _):
        return replace(self, normalized=True)

    def sub(self, _):
        return replace(self, normalized=True)


class _Values:
    def __init__(self, value):
        self.value = value

    def tolist(self):
        return self.value

    def __getitem__(self, index):
        return _Values(self.value[index])


class _Batch:
    device = SimpleNamespace(type="cpu")

    def __init__(self, items):
        self.items = tuple(items)
        self.dtype = _Torch.float32
        self.shape = (len(self.items), *self.items[0].shape)

    def __getitem__(self, index):
        return self.items[index]

    def flip(self, _):
        return _Batch(reversed(self.items))

    def changed(self):
        first = replace(self.items[0], signature=self.items[0].signature + "-changed")
        return _Batch((first, *self.items[1:]))


class _Torch:
    float32 = object()
    int64 = object()

    @staticmethod
    def set_num_threads(value):
        assert value == 2

    @staticmethod
    def from_numpy(value):
        height, width, channels = value.shape
        return _Tensor(value.signature, (height, width, channels), value.dtype)

    @staticmethod
    def tensor(value, dtype=None):
        return _Values(value)

    @staticmethod
    def ones(count):
        return _Values([1.0] * count)

    @staticmethod
    def stack(items):
        return _Batch(items)

    @staticmethod
    def equal(left, right):
        return left == right


class _Numpy:
    uint8 = object()

    @staticmethod
    def array(image):
        return image.array


class _ImageHandle:
    mode = "RGB"
    format = "PNG"
    n_frames = 1
    info = {}

    def __init__(self, signature):
        self.size = (1024, 1024)
        self.array = _Array(signature, (1024, 1024, 3), _Numpy.uint8)

    def load(self):
        return None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class _ImageModule:
    @staticmethod
    def open(path):
        payload = Path(path).read_bytes()
        assert payload.startswith(b"\x89PNG\r\n\x1a\n")
        return _ImageHandle(sha256(payload).hexdigest())


def _package(tmp_path):
    result, _, _ = adapter_package(
        tmp_path,
        count=2,
        image_specs=(("RGB", (1024, 1024), "PNG"),) * 2,
        image_payloads=(_png((0, 0, 128)), _png((128, 0, 0))),
        caption_tags=(("hero",), ("hero",)),
        update_config={
            "repeats": 2, "epochs": 1, "batch_size": 2,
            "target_model_version": "1.0", "caption_prefix_policy": "trigger",
            "trigger_term": "café",
        },
    )
    assert result.verification and result.verification.valid
    return result.destination, result.verification.manifest


def _request(package, manifest):
    recipe = SdxlLoraRecipe()
    selection = {
        "root": str(Path(package).absolute()), "package_fingerprint": manifest["package_fingerprint"],
        "manifest_sha256": preparation.digest(manifest),
        "recipe": {"rank": recipe.rank, "alpha": recipe.alpha, "output_precision": recipe.output_precision,
                   "gradient_checkpointing": recipe.gradient_checkpointing, "schema_version": recipe.schema_version},
    }
    summary = preparation.assess_manifest(manifest)
    assert not summary["holds"]
    return {"package": str(package), "binding": preparation.binding(selection), "summary": summary}


def _work(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    return work


def _fake_native(package, manifest, *, fault="success"):
    """Small synchronous stand-ins for the call and pair-order contract."""
    configuration = TrainingConfiguration.from_dict(manifest["training_configuration"])
    artifacts = {row["path"]: row for row in manifest["artifacts"]}
    pairs = {str(package / item["image_path"]): item for item in manifest["package_plan"]["items"] if item["role"] == "training"}
    assert len(pairs) == 2 and len({Path(path).read_bytes() for path in pairs}) == 2

    @dataclass
    class Built:
        dataset_group: object

    class FakeDataset:
        def __init__(self):
            self.image_data = {}
            for path, item in pairs.items():
                width, height = artifacts[item["image_path"]]["transform"]["output_dimensions"]
                self.image_data[path] = SimpleNamespace(resized_size=(width, height), bucket_reso=(width, height))
            self.num_train_images, self.num_reg_images = len(pairs) * configuration.repeats, 0
            ordered = list(pairs)
            self.batches = [ordered[start:start + configuration.batch_size] for _ in range(configuration.repeats)
                            for start in range(0, len(ordered), configuration.batch_size)]
            self.tokenize_strategy = None

        def verify_bucket_reso_steps(self, value):
            assert value == 32

        def __len__(self):
            return len(self.batches)

        def load_image_with_face_info(self, subset, path, alpha_mask=False):
            if fault == "write":
                Path(path).write_bytes(b"attempted mutation")

        def __getitem__(self, index):
            paths = list(self.batches[index])
            for path in (paths if fault != "missing_loader" else paths[1:]):
                self.load_image_with_face_info(None, path, False)
            if fault == "extra_loader":
                self.load_image_with_face_info(None, paths[0], False)
            texts = [artifacts[pairs[path]["caption_path"]]["package_caption"] for path in paths]
            if fault == "caption":
                texts[0] = "changed caption"
            for text in texts:
                self.tokenize_strategy.tokenize(text)
            images = _Torch.stack([_Tensor(sha256(Path(path).read_bytes()).hexdigest(), (3, 1024, 1024), _Torch.float32, True) for path in paths])
            if fault == "pixel":
                images = images.changed()
            if fault == "wrong_pair":
                images = images.flip(0)
            geometry = [[1024, 1024] for _ in paths]
            if fault == "geometry":
                geometry[0] = [1024, 1023]
            return {"captions": texts, "images": images, "latents": None, "text_encoder_outputs_list": None,
                    "alpha_masks": None, "flippeds": [False] * len(paths), "loss_weights": _Torch.ones(len(paths)),
                    "original_sizes_hw": _Torch.tensor([[1024, 1024] for _ in paths]),
                    "target_sizes_hw": _Torch.tensor(geometry), "crop_top_lefts": _Torch.tensor([[0, 0] for _ in paths])}

    dataset = FakeDataset()

    class Generator:
        def __init__(self, *_):
            pass

        def generate(self, loaded, arguments):
            assert loaded == preparation.effects.dataset_proposal(package / "images" / "training", configuration)
            assert arguments.max_data_loader_n_workers == 0
            return Built(preparation.blueprint(package / "images" / "training", configuration)["dataset_group"])

    class Parser:
        def parse_args(self, values):
            assert values == ["--max_data_loader_n_workers", "0"]
            return SimpleNamespace(max_data_loader_n_workers=0)

    prepared = []
    config_module = SimpleNamespace(
        load_user_config=lambda path: json.loads(Path(path).read_bytes()), ConfigSanitizer=lambda *_: object(),
        BlueprintGenerator=Generator, accelerator_setup=SimpleNamespace(
            prepare_dataset_args=lambda args, supported: prepared.append((args, supported))),
        generate_dataset_group_by_blueprint=lambda _: (SimpleNamespace(datasets=[dataset]), None))
    strategy = object() if fault == "cache" else None
    return (config_module, SimpleNamespace(setup_parser=lambda: Parser()),
            SimpleNamespace(LatentsCachingStrategy=SimpleNamespace(get_strategy=lambda: strategy)), prepared)


def test_probe_control_flow_binds_loader_paths_with_duplicate_captions_and_distinct_pixels(tmp_path):
    package, manifest = _package(tmp_path)
    request = _request(package, manifest)
    config_module, entry_module, dataset_module, prepared = _fake_native(package, manifest)

    report = preparation.probe_package(config_module, entry_module, dataset_module, _Torch, _Numpy, _ImageModule,
                                       request, _work(tmp_path))

    assert report == preparation.expected_report(request)
    assert report["paired_exposures"] == 4
    assert prepared and prepared[0][1] is True


@pytest.mark.parametrize(("fault", "code"), (
    ("missing_loader", "dataset_pairing_changed"), ("extra_loader", "dataset_pairing_changed"),
    ("caption", "dataset_caption_changed"), ("pixel", "dataset_pixels_changed"),
    ("wrong_pair", "dataset_pixels_changed"), ("geometry", "dataset_pixel_geometry_changed"),
    ("cache", "dataset_cache_strategy_changed"),
))
def test_probe_control_flow_holds_pairing_and_pixel_policy_drift(tmp_path, fault, code):
    package, manifest = _package(tmp_path)
    request = _request(package, manifest)
    config_module, entry_module, dataset_module, _ = _fake_native(package, manifest, fault=fault)

    with pytest.raises(ValueError, match=code):
        preparation.probe_package(config_module, entry_module, dataset_module, _Torch, _Numpy, _ImageModule,
                                  request, _work(tmp_path))


def test_probe_control_flow_denies_and_invalidates_package_write(tmp_path):
    package, manifest = _package(tmp_path)
    request = _request(package, manifest)
    config_module, entry_module, dataset_module, _ = _fake_native(package, manifest, fault="write")
    target = package / manifest["package_plan"]["items"][0]["image_path"]
    original = target.read_bytes()

    with pytest.raises((PermissionError, ValueError), match="generated_package_write_denied|dataset_package_write_attempted"):
        preparation.probe_package(config_module, entry_module, dataset_module, _Torch, _Numpy, _ImageModule,
                                  request, _work(tmp_path))
    assert target.read_bytes() == original
