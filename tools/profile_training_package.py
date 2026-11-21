"""Profile the synthetic training-package path without a trainer, GPU, or user data.

The fixture remains the authority for generated sources and package construction.
Ordinary timing, optional cProfile, and optional tracemalloc each use a fresh
package so instrumentation cannot affect the ordinary timing receipt.
Use --image-corpus representative for 9-27 unique RGB JPEG/PNG/WebP sources
across 512, 1024, and 1536-pixel dimensions; the default keeps the fixture's
small PNG sources and its existing 100-pair count.
"""
from __future__ import annotations

import argparse
from collections import Counter
import cProfile
import ctypes
from ctypes import wintypes
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import random
import sys
import tempfile
import threading
import time
import tracemalloc
from typing import Callable

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.test_evidence import build_test_evidence, file_sha256
from version import VERSION


FIXTURE = ROOT / "tests" / "test_training_artifact_scale.py"
REPRESENTATIVE_FORMATS = ("JPEG", "PNG", "WEBP")
REPRESENTATIVE_DIMENSIONS = ((512, 512), (1024, 768), (1536, 1024))
REPRESENTATIVE_MAX_PAIRS = 27
REPRESENTATIVE_TARGET_RESOLUTION = 1024


def _load_fixture():
    spec = importlib.util.spec_from_file_location("collectigen_training_scale_fixture", FIXTURE)
    if spec is None or spec.loader is None:
        raise RuntimeError("The synthetic training-package fixture could not be loaded.")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _tested_source_identity() -> dict[str, object]:
    """Bind the runner, full application source, and imported fixture to one run."""
    return {
        "test_evidence": build_test_evidence(ROOT, VERSION, Path(__file__).resolve()),
        "fixture_sha256": file_sha256(FIXTURE),
    }


class _ProcessMemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def _working_set_bytes() -> int | None:
    if sys.platform != "win32":
        return None
    counters = _ProcessMemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    current_process = ctypes.windll.kernel32.GetCurrentProcess
    current_process.argtypes = []
    current_process.restype = wintypes.HANDLE
    process_memory_info = ctypes.windll.psapi.GetProcessMemoryInfo
    process_memory_info.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    process_memory_info.restype = wintypes.BOOL
    process = current_process()
    if not process_memory_info(process, ctypes.byref(counters), counters.cb):
        return None
    return int(counters.WorkingSetSize)


class _WorkingSetSampler:
    def __init__(self, interval_seconds: float = 0.025) -> None:
        self.interval_seconds = interval_seconds
        self.peak_bytes = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._sample, daemon=True)

    def _sample(self) -> None:
        while not self._stop.is_set():
            current = _working_set_bytes()
            if current is not None:
                self.peak_bytes = max(self.peak_bytes, current)
            self._stop.wait(self.interval_seconds)

    def __enter__(self):
        current = _working_set_bytes()
        if current is not None:
            self.peak_bytes = current
        self._thread.start()
        return self

    def __exit__(self, *_args) -> None:
        self._stop.set()
        self._thread.join(timeout=1)
        current = _working_set_bytes()
        if current is not None:
            self.peak_bytes = max(self.peak_bytes, current)


class _PhaseRecorder:
    def __init__(self) -> None:
        self.seconds: dict[str, float] = {}
        self.calls: dict[str, int] = {}

    def wrap_method(self, owner, name: str, label: str | Callable[..., str]) -> Callable[[], None]:
        original = getattr(owner, name)

        def wrapped(*args, **kwargs):
            phase = label(*args, **kwargs) if callable(label) else label
            started = time.perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                self.seconds[phase] = self.seconds.get(phase, 0.0) + time.perf_counter() - started
                self.calls[phase] = self.calls.get(phase, 0) + 1

        setattr(owner, name, wrapped)
        return lambda: setattr(owner, name, original)

    def wrap_staticmethod(self, owner, name: str, label: str) -> Callable[[], None]:
        original_descriptor = owner.__dict__[name]
        original = getattr(owner, name)

        def wrapped(*args, **kwargs):
            started = time.perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                self.seconds[label] = self.seconds.get(label, 0.0) + time.perf_counter() - started
                self.calls[label] = self.calls.get(label, 0) + 1

        setattr(owner, name, staticmethod(wrapped))
        return lambda: setattr(owner, name, original_descriptor)


def _representative_spec(index: int) -> tuple[str, tuple[int, int]]:
    return (
        REPRESENTATIVE_FORMATS[index % len(REPRESENTATIVE_FORMATS)],
        REPRESENTATIVE_DIMENSIONS[(index // len(REPRESENTATIVE_FORMATS)) % len(REPRESENTATIVE_DIMENSIONS)],
    )


def _representative_image(index: int, dimensions: tuple[int, int]) -> Image.Image:
    """Generate reproducible color and texture without external image input."""
    width, height = dimensions
    rng = random.Random(0xC011EC7 + index)
    gradient = Image.linear_gradient("L").resize(dimensions)
    low = ((19 + index * 29) % 128, (37 + index * 41) % 128, (53 + index * 47) % 128)
    high = tuple(min(255, component + 110) for component in low)
    smooth = ImageOps.colorize(gradient, low, high)
    noise = Image.frombytes("RGB", dimensions, rng.randbytes(width * height * 3))
    return Image.blend(smooth, noise, 0.18)


def _write_representative_sources(root: Path, pair_count: int) -> tuple[Path, ...]:
    from core.annotation import ImageAnnotation

    library = root / "synthetic-library"
    library.mkdir(parents=True)
    base_annotation = ImageAnnotation(image="synthetic.png").to_dict()
    paths = []
    for index in range(pair_count):
        image_format, dimensions = _representative_spec(index)
        suffix = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}[image_format]
        name = f"synthetic-{index:05d}{suffix}"
        image = library / name
        pixels = _representative_image(index, dimensions)
        save_options = {
            "JPEG": {"quality": 88},
            "PNG": {"compress_level": 6},
            "WEBP": {"quality": 88, "method": 4},
        }[image_format]
        pixels.save(image, format=image_format, **save_options)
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


def _sidecar_receipts(paths) -> list[dict[str, object]]:
    return [
        {
            "path_name": (sidecar := path.with_suffix(".tags.json")).name,
            "size": sidecar.stat().st_size,
            "sha256": file_sha256(sidecar),
        }
        for path in paths
    ]


def _source_receipts(plan) -> list[dict[str, object]]:
    return [
        {
            "stable_id": candidate.stable_id,
            "path_name": candidate.image.name,
            "size": candidate.evidence.size if candidate.evidence else None,
            "mtime_ns": candidate.evidence.mtime_ns if candidate.evidence else None,
            "sha256": candidate.evidence.sha256 if candidate.evidence else None,
        }
        for candidate in plan.candidates
    ]


def _current_source_receipts(paths) -> list[dict[str, object]]:
    from core.training_source_io import read_stable_training_source
    return [
        {"path_name": path.name, **state}
        for path in paths
        for _raw, state in (read_stable_training_source(path),)
    ]


def _run_once(
    fixture,
    work_parent: Path,
    pair_count: int,
    *,
    image_corpus: str = "tiny",
    capture_working_set: bool = True,
) -> dict[str, object]:
    from core import training_candidate_selection, training_image_transform
    from core.export_profile import ExportProfile

    if image_corpus not in {"tiny", "representative"}:
        raise ValueError(f"Unknown synthetic image corpus: {image_corpus}")
    recorder = _PhaseRecorder()
    package_type = fixture.TrainingPackageService
    selection_type = fixture.TrainingCandidateSelectionService
    original_writer = fixture._write_sources
    generated_sidecars: list[dict[str, object]] = []

    def write_sources(root: Path, count: int):
        paths = (
            _write_representative_sources(root, count)
            if image_corpus == "representative" else original_writer(root, count)
        )
        generated_sidecars.extend(_sidecar_receipts(paths))
        return paths

    class RepresentativeSelectionService(selection_type):
        def apply_configuration(self, plan, configuration):
            configuration = replace(
                configuration,
                target_resolution=REPRESENTATIVE_TARGET_RESOLUTION,
                override_reason="Synthetic representative image profiling.",
            )
            return super().apply_configuration(plan, configuration)

    def verification_phase(_service, root, **_kwargs) -> str:
        return "staged_verification" if str(root.name).endswith(".staging") else "published_verification"

    restorers = [
        recorder.wrap_method(package_type, "_candidate_plan_is_current", "candidate_revalidation"),
        recorder.wrap_method(package_type, "_write_stage", "stage_write"),
        recorder.wrap_method(package_type, "_verify_package", verification_phase),
        recorder.wrap_staticmethod(selection_type, "_inspect_image", "image_inspection"),
        recorder.wrap_method(training_candidate_selection, "read_stable_training_source", "stable_source_read_candidate"),
        recorder.wrap_method(training_image_transform, "read_stable_training_source", "stable_source_read_transform"),
        recorder.wrap_method(ExportProfile, "project", "caption_projection"),
    ]
    try:
        fixture._write_sources = write_sources
        if image_corpus == "representative":
            fixture.TrainingCandidateSelectionService = RepresentativeSelectionService
        with tempfile.TemporaryDirectory(prefix="training-package-profile-", dir=work_parent) as temporary:
            root = Path(temporary)
            timings: dict[str, float] = {}
            if capture_working_set:
                with _WorkingSetSampler() as memory:
                    paths, plan, preview, result = fixture._package(root, timings, pair_count)
                working_set_peak_bytes = memory.peak_bytes or None
            else:
                paths, plan, preview, result = fixture._package(root, timings, pair_count)
            source_receipts_before = _source_receipts(plan)
            source_receipts_after = _current_source_receipts(paths)
            sidecar_receipts_after = _sidecar_receipts(paths)
            format_counts = Counter(
                candidate.evidence.format for candidate in plan.candidates if candidate.evidence
            )
            dimension_counts = Counter(
                f"{candidate.evidence.width}x{candidate.evidence.height}"
                for candidate in plan.candidates if candidate.evidence
            )
            return {
                "timings_seconds": timings,
                "instrumented_seconds": recorder.seconds,
                "instrumented_calls": recorder.calls,
                "working_set_peak_bytes": working_set_peak_bytes if capture_working_set else None,
                "pair_count": pair_count,
                "source_corpus": {
                    "kind": image_corpus,
                    "format_counts": dict(sorted(format_counts.items())),
                    "dimension_counts": dict(sorted(dimension_counts.items())),
                    "input_bytes": sum(path.stat().st_size for path in paths),
                    "target_resolution": plan.configuration.target_resolution,
                },
                "source_receipts_before": source_receipts_before,
                "source_receipts_after": source_receipts_after,
                "source_identity_matches": [
                    {"path_name": item["path_name"], "sha256": item["sha256"]}
                    for item in source_receipts_before
                ] == [
                    {"path_name": item["path_name"], "sha256": item["sha256"]}
                    for item in source_receipts_after
                ],
                "sidecar_receipts_before": generated_sidecars,
                "sidecar_receipts_after": sidecar_receipts_after,
                "sidecar_identity_matches": generated_sidecars == sidecar_receipts_after,
                "plan_fingerprint": plan.to_manifest_dict()["plan_fingerprint"],
                "package_fingerprint": result.verification.package_fingerprint,
                "artifact_count": result.verification.artifact_count,
                "source_count": len(paths),
                "preview_ready": preview.ready,
            }
    finally:
        fixture._write_sources = original_writer
        fixture.TrainingCandidateSelectionService = selection_type
        for restore in reversed(restorers):
            restore()


def _top_cumulative(profile: cProfile.Profile, limit: int = 25) -> list[dict[str, object]]:
    rows = []
    for values in profile.getstats():
        code = values.code
        if not hasattr(code, "co_filename"):
            continue
        rows.append({
            "function": f"{Path(code.co_filename).name}:{code.co_firstlineno}:{code.co_name}",
            "primitive_calls": values.callcount - values.reccallcount,
            "total_calls": values.callcount,
            "internal_seconds": values.inlinetime,
            "cumulative_seconds": values.totaltime,
        })
    return sorted(rows, key=lambda row: row["cumulative_seconds"], reverse=True)[:limit]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image-corpus", choices=("tiny", "representative"), default="tiny")
    parser.add_argument("--pair-count", type=int)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, default=ROOT / ".tmp" / "training-package-profile")
    parser.add_argument("--cprofile", type=Path)
    parser.add_argument("--tracemalloc", action="store_true")
    options = parser.parse_args()
    pair_count = options.pair_count
    if pair_count is None:
        pair_count = 9 if options.image_corpus == "representative" else 100
    if options.image_corpus == "representative":
        if not 9 <= pair_count <= REPRESENTATIVE_MAX_PAIRS:
            parser.error(f"representative --pair-count must be between 9 and {REPRESENTATIVE_MAX_PAIRS}")
    elif not 1 <= pair_count <= 10_000:
        parser.error("tiny --pair-count must be between 1 and 10000")
    output = options.output.absolute()
    work_dir = options.work_dir.absolute()
    cprofile_path = options.cprofile.absolute() if options.cprofile else None
    if output.exists() or cprofile_path is not None and cprofile_path.exists():
        parser.error("--output and --cprofile must name new files; existing evidence is never replaced")
    output.parent.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    fixture = _load_fixture()
    source_identity_before = _tested_source_identity()
    ordinary = profiled = traced = None

    try:
        started = time.perf_counter()
        ordinary = _run_once(fixture, work_dir, pair_count, image_corpus=options.image_corpus)
        ordinary["wall_seconds"] = time.perf_counter() - started
        ordinary["measurement"] = "ordinary_unprofiled"
        profiled = None
        if cprofile_path is not None:
            profile = cProfile.Profile()
            started = time.perf_counter()
            profiled = profile.runcall(
                _run_once, fixture, work_dir, pair_count,
                image_corpus=options.image_corpus,
                capture_working_set=False,
            )
            profiled["wall_seconds"] = time.perf_counter() - started
            profiled["measurement"] = "cprofile_separate_run"
            profiled["top_cumulative_calls"] = _top_cumulative(profile)
            cprofile_path.parent.mkdir(parents=True, exist_ok=True)
            profile.dump_stats(cprofile_path)
            profiled["cprofile_path"] = str(cprofile_path)

        traced = None
        if options.tracemalloc:
            tracemalloc.start()
            started = time.perf_counter()
            traced = _run_once(fixture, work_dir, pair_count, image_corpus=options.image_corpus)
            current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            traced["wall_seconds"] = time.perf_counter() - started
            traced["measurement"] = "tracemalloc_separate_run"
            traced["tracemalloc_current_bytes"] = current
            traced["tracemalloc_peak_bytes"] = peak
        if any(
            not run["source_identity_matches"] or not run["sidecar_identity_matches"]
            or not run["preview_ready"]
            for run in (ordinary, profiled, traced) if run is not None
        ):
            raise RuntimeError("Generated source identity or package preview changed during profiling.")
        source_identity_after = _tested_source_identity()
        if source_identity_after != source_identity_before:
            raise RuntimeError("Tested application, profiler, or fixture source changed during profiling.")
    except BaseException as exc:
        source_identity_after = _tested_source_identity()
        with output.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps({
                "schema_version": 1,
                "kind": "collectigen_synthetic_training_package_profile",
                "fixture": str(FIXTURE.relative_to(ROOT)).replace("\\", "/"),
                "image_corpus": options.image_corpus,
                "generated_synthetic_only": True,
                "status": "failed",
                "error_type": type(exc).__name__,
                "error": str(exc),
                "tested_source_identity_before": source_identity_before,
                "tested_source_identity_after": source_identity_after,
                "ordinary": ordinary,
                "cprofile_separate_run": profiled,
                "tracemalloc_separate_run": traced,
            }, indent=2, sort_keys=True) + "\n")
        raise

    payload = {
        "schema_version": 1,
        "kind": "collectigen_synthetic_training_package_profile",
        "fixture": str(FIXTURE.relative_to(ROOT)).replace("\\", "/"),
        "image_corpus": options.image_corpus,
        "generated_synthetic_only": True,
        "status": "passed",
        "tested_source_identity_before": source_identity_before,
        "tested_source_identity_after": source_identity_after,
        "ordinary": ordinary,
        "cprofile_separate_run": profiled,
        "tracemalloc_separate_run": traced,
    }
    with output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "output": str(output),
        "ordinary_wall_seconds": ordinary["wall_seconds"],
        "ordinary_phase_seconds": ordinary["instrumented_seconds"],
        "tracemalloc_peak_bytes": traced["tracemalloc_peak_bytes"] if traced else None,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
