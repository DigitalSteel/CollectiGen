"""Synthetic 10,000-pair package scale qualification; no trainer or GPU runs."""
from __future__ import annotations

from collections import Counter
from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
import shutil
import struct
import time
import zlib

from PIL import Image
import pytest

from core import (
    TagDatabase,
    TrainingCandidateSelectionService,
    TrainingGoal,
    TrainingPackageService,
    TrainingPermissionDisposition,
)
from core.annotation import ImageAnnotation
from core import training_execution_plan
from core.training_execution_dataset import package_pairs
from core.training_execution_preparation import (
    QualifiedExecutionEnvironment,
    TrainingExecutionPreparationError,
    TrainingExecutionPreparationService,
)


PAIR_COUNT = 10_000
BYTE_LIMIT = 256 * 1024**2
# The real package guard reserves uncompressed transformations plus staging,
# even though these solid-color fixture PNGs occupy much less physical space.
MIN_FREE_BYTES = 6 * 1024**3


def _png_chunk(kind: bytes, payload: bytes) -> bytes:
    body = kind + payload
    return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body))


def _synthetic_png(index: int, base: bytes) -> bytes:
    """Add one valid, unique tEXt chunk before IEND without changing solid pixels."""
    assert base[-8:-4] == b"IEND"
    label = f"synthetic_index\x00{index:05d}".encode("ascii")
    return base[:-12] + _png_chunk(b"tEXt", label) + base[-12:]


def _write_sources(root: Path, pair_count: int = PAIR_COUNT) -> tuple[Path, ...]:
    library = root / "synthetic-library"
    library.mkdir(parents=True)
    output = BytesIO()
    Image.new("RGB", (256, 256), (32, 96, 160)).save(output, format="PNG")
    base_png = output.getvalue()
    base_annotation = ImageAnnotation(image="synthetic.png").to_dict()
    paths = []
    for index in range(pair_count):
        name = f"synthetic-{index:05d}.png"
        image = library / name
        image.write_bytes(_synthetic_png(index, base_png))
        annotation = {
            **base_annotation,
            "image": name,
            "sdxl_tags": ["hero", f"scale_{index:05d}"],
        }
        image.with_suffix(".tags.json").write_text(
            json.dumps(annotation, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        paths.append(image)
    return tuple(paths)


def _package(
    root: Path,
    timings: dict[str, float],
    pair_count: int = PAIR_COUNT,
) -> tuple[tuple[Path, ...], object, object, object]:
    started = time.perf_counter()
    paths = _write_sources(root, pair_count)
    timings["write_sources_seconds"] = time.perf_counter() - started

    service = TrainingCandidateSelectionService(TagDatabase(root / "tags.json"))
    started = time.perf_counter()
    plan = service.plan(
        paths,
        TrainingGoal(
            "Teach hero",
            kind="character",
            base_model_id="sha256:" + "a" * 64,
        ),
    )
    plan = service.apply_configuration(
        plan,
        replace(
            plan.configuration,
            target_resolution=256,
            override_reason="Synthetic 10,000-pair scale qualification.",
        ),
    )
    plan = service.apply_permission_disposition(
        plan,
        TrainingPermissionDisposition(
            "proceed", "Reviewed synthetic scale fixture only.", True,
        ),
    )
    timings["candidate_plan_seconds"] = time.perf_counter() - started

    packages = TrainingPackageService(TagDatabase(root / "tags.json"))
    exports = root / "exports"
    exports.mkdir()
    started = time.perf_counter()
    preview = packages.preview(plan, exports / "scale-package")
    assert preview.ready, preview.issues
    timings["package_preview_seconds"] = time.perf_counter() - started

    started = time.perf_counter()
    result = packages.apply(preview, preview.decision.execution())
    assert result.status == "created", result.issues
    assert result.verification is not None and result.verification.valid
    timings["package_apply_seconds"] = time.perf_counter() - started
    return paths, plan, preview, result


def _qualified_environment(root: Path) -> QualifiedExecutionEnvironment:
    source = root / "synthetic-source"
    environment = root / "synthetic-environment"
    python_base = root / "synthetic-python-base"
    for folder in (source, environment, python_base):
        folder.mkdir()
    python = python_base / "python.exe"
    patch = source / "prepared-patch.py"
    evidence = source / "qualification.json"
    python.write_bytes(b"synthetic python")
    patch.write_bytes(b"synthetic patch")
    evidence.write_bytes(b"{}\n")
    return QualifiedExecutionEnvironment(
        python, source, environment, python_base, patch, evidence,
    )


def test_real_ten_thousand_pair_package_is_exact_bounded_and_stale_safe(
    tmp_path, monkeypatch, record_property,
):
    free_bytes = shutil.disk_usage(tmp_path).free
    assert free_bytes >= MIN_FREE_BYTES, (
        "The real 10,000-pair scale gate needs at least 6 GiB free before "
        f"planning/staging; only {free_bytes:,} bytes are available. "
        "Reclaim generated test scratch or use a destination with enough space."
    )
    timings: dict[str, float] = {}
    paths, plan, preview, result = _package(tmp_path, timings)
    package = result.destination
    fingerprint = result.verification.package_fingerprint
    packages = TrainingPackageService()
    verified = result.verification
    assert verified.valid and verified.package_fingerprint == fingerprint, verified.issues
    del paths, plan, preview, result
    manifest = verified.manifest

    started = time.perf_counter()
    pairs = package_pairs(package, manifest)
    timings["package_pairs_seconds"] = time.perf_counter() - started

    items = manifest["package_plan"]["items"]
    artifacts = manifest["artifacts"]
    roles = Counter(item["role"] for item in items)
    assert len(items) == PAIR_COUNT
    assert set(roles) == {"training", "validation", "holdout"}
    assert roles == Counter({
        role: manifest["counts"][role]
        for role in ("training", "validation", "holdout")
    })

    image_members = {item["image_path"] for item in items}
    caption_members = {item["caption_path"] for item in items}
    assert len(image_members) == len(caption_members) == PAIR_COUNT
    assert image_members == {
        artifact["path"] for artifact in artifacts if artifact["kind"] == "image"
    }
    assert caption_members == {
        artifact["path"] for artifact in artifacts if artifact["kind"] == "caption"
    }
    assert image_members == {
        path.relative_to(package).as_posix()
        for path in (package / "images").rglob("*.png")
    }
    assert caption_members == {
        path.relative_to(package).as_posix()
        for path in (package / "images").rglob("*.txt")
    }

    artifact_by_path = {artifact["path"]: artifact for artifact in artifacts}
    for item in items:
        image = package / item["image_path"]
        caption = package / item["caption_path"]
        assert image.is_file() and image.stat().st_size > 0
        assert caption.read_bytes() == (item["caption"] + "\n").encode("utf-8")
        assert artifact_by_path[item["caption_path"]]["package_caption"] == item["caption"]
    expected_training = {
        str(package.absolute() / item["image_path"]): item
        for item in items if item["role"] == "training"
    }
    assert set(pairs) == set(expected_training)
    assert all(
        pairs[path]["item"] == item
        and pairs[path]["caption"]["path"] == item["caption_path"]
        for path, item in expected_training.items()
    )

    cancel_calls = 0
    cancel_check_times = []

    def cancel_early():
        nonlocal cancel_calls
        cancel_calls += 1
        cancel_check_times.append(time.perf_counter() - started)
        return cancel_calls >= 64

    manifest_before = (package / "collectigen-training-manifest.json").read_bytes()
    started = time.perf_counter()
    with pytest.raises(InterruptedError):
        packages.verify(package, should_cancel=cancel_early)
    timings["cancel_verify_seconds"] = time.perf_counter() - started
    timings["cancel_verify_second_callback_seconds"] = cancel_check_times[1]
    timings["cancel_verify_max_callback_gap_seconds"] = max(
        later - earlier
        for earlier, later in zip(cancel_check_times, cancel_check_times[1:])
    )
    assert cancel_calls == 64
    assert (package / "collectigen-training-manifest.json").read_bytes() == manifest_before

    first_caption = next(
        artifact for artifact in artifacts if artifact["kind"] == "caption"
    )
    caption_path = package / first_caption["path"]
    original_caption = caption_path.read_bytes()
    caption_path.write_bytes(original_caption[: max(1, len(original_caption) // 2)])
    monkeypatch.setattr(training_execution_plan, "qualified_profile", lambda: {})
    preparation = tmp_path / "prepared-execution"
    started = time.perf_counter()
    with pytest.raises(
        TrainingExecutionPreparationError,
        match="training_execution_package_changed",
    ):
        TrainingExecutionPreparationService().prepare(
            verified,
            None,
            None,
            None,
            None,
            None,
            _qualified_environment(tmp_path),
            None,
            preparation,
            tmp_path / "runs",
            "synthetic-scale-run",
            tensor_specs={},
            expected_registry="",
        )
    timings["partial_caption_stale_guard_seconds"] = time.perf_counter() - started
    assert not preparation.exists()
    caption_path.write_bytes(original_caption)
    assert caption_path.read_bytes() == original_caption

    scratch_bytes = sum(
        path.stat().st_size for path in tmp_path.rglob("*") if path.is_file()
    )
    assert scratch_bytes <= BYTE_LIMIT
    timings.update({
        "scratch_bytes": float(scratch_bytes),
        "pair_count": float(PAIR_COUNT),
        "cancel_verify_calls": float(cancel_calls),
    })
    assert all(value >= 0 for value in timings.values())
    receipt = tmp_path / "artifact-scale-timings.json"
    receipt.write_text(
        json.dumps(timings, indent=2, sort_keys=True) + "\n", encoding="utf-8",
    )
    assert json.loads(receipt.read_text(encoding="utf-8")) == timings
    record_property("artifact_scale_timings", json.dumps(timings, sort_keys=True))
    print("artifact_scale_timings=" + json.dumps(timings, sort_keys=True))
