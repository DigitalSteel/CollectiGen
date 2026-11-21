from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

from PIL import Image
from PIL.PngImagePlugin import PngInfo


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.duplicate_finder import (  # noqa: E402
    DuplicateDecisionStore,
    DuplicateFinderService,
    DuplicateFingerprint,
    DuplicateIndex,
    DuplicateScope,
    duplicate_scope_item,
    find_duplicate_groups,
)
from tools.test_evidence import (  # noqa: E402
    build_test_evidence,
    claim_output_directory,
    evidence_identity,
)
from version import VERSION  # noqa: E402


REPORT_SCHEMA_VERSION = 2


def _parse_args(arguments=None):
    parser = argparse.ArgumentParser(
        description="Profile DUP-01 indexing and incremental reuse with real image files.",
    )
    parser.add_argument("--images", type=int, default=10_000)
    parser.add_argument("--workers", type=int)
    parser.add_argument("--lower-similarity", type=float, default=88)
    parser.add_argument("--no-memory-trace", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(arguments)
    if args.images < 3:
        parser.error("--images must be at least 3")
    if args.workers is not None and args.workers<1:
        parser.error("--workers must be at least 1")
    if not 70<=args.lower_similarity<=100:
        parser.error("--lower-similarity must be between 70 and 100")
    args.output = (
        (ROOT / args.output).resolve()
        if not args.output.is_absolute()
        else args.output.resolve()
    )
    return args


def _pixels(seed: int, size: tuple[int, int] = (24, 24)) -> bytes:
    # A tiny deterministic generator avoids importing random or storing fixtures.
    length = size[0] * size[1] * 3
    state = (seed + 1) & 0xFFFFFFFF
    output = bytearray(length)
    for index in range(length):
        state = (1664525 * state + 1013904223) & 0xFFFFFFFF
        output[index] = state >> 24
    return bytes(output)


def _save_image(path: Path, seed: int, *, metadata: str = "") -> None:
    image = Image.frombytes("RGB", (24, 24), _pixels(seed))
    info = PngInfo()
    if metadata:
        info.add_text("Description", metadata)
    image.save(path, format="PNG", pnginfo=info)


def _create_library(root: Path, count: int) -> tuple[Path, ...]:
    root.mkdir(parents=True)
    paths = tuple(root / f"image-{index:05d}.png" for index in range(count))
    for index, path in enumerate(paths):
        _save_image(path, index)

    # One byte-identical copy and one Metadata-only variation exercise both exact
    # evidence paths without reducing the scale cardinality.
    shutil.copyfile(paths[0], paths[1])
    _save_image(paths[2], 0, metadata="DUP-01 alternate metadata container")
    return paths


def _scope(root: Path, paths: tuple[Path, ...]) -> DuplicateScope:
    return DuplicateScope(
        id="dup01-scale",
        label=f"DUP-01 synthetic {len(paths):,}-image library",
        items=tuple(
            duplicate_scope_item(
                path,
                source_id="dup01-scale",
                source_root=root,
                source_label="Synthetic scale fixture",
            )
            for path in paths
        ),
    )


def _profile_search(service, scope, *, lower_similarity,trace_memory=True):
    if trace_memory:tracemalloc.start()
    started = time.perf_counter()
    report = service.search(
        scope,
        lower_similarity=lower_similarity,
        upper_similarity=100,
    )
    duration = time.perf_counter() - started
    if trace_memory:
        _,peak=tracemalloc.get_traced_memory(); tracemalloc.stop()
        peak_memory=round(peak/(1024*1024),3)
    else:peak_memory=None
    return report, {
        "seconds": round(duration, 3),
        "peak_python_memory_mib": peak_memory,
        "indexed": report.indexed,
        "reused": report.reused,
        "records": len(report.records),
        "groups": len(report.groups),
        "matched_images": report.matched_images,
        "issues": len(report.issues),
        "truncated": report.truncated,
        "candidate_evaluations": report.candidate_evaluations,
        "candidate_budget": report.candidate_budget,
        "visual_index_probes": report.visual_index_probes,
        "visual_index_probe_budget": report.visual_index_probe_budget,
        "truncation_reason": report.truncation_reason,
    }


def _synthetic_fingerprint(index: int, *, dense_visual: bool=False):
    identity=f"adversarial-{index:05d}"
    return DuplicateFingerprint(
        identity,"dup01-adversarial",Path(f"{identity}.png"),"synthetic",
        f"{identity}.png","Synthetic adversarial fixture","","synthetic",
        10,1,1,"sample",f"byte-{index}",f"pixel-{index}",
        (0 if dense_visual else index,),
        ("full frame",),64,64,"PNG","RGB","2026-08-29T00:00:00+00:00",
    )


def _profile_grouping(records, *, decisions=None, should_cancel=None):
    tracemalloc.start(); metrics={}; started=time.perf_counter()
    cancelled=False
    try:
        _groups,truncated=find_duplicate_groups(
            records,decisions=decisions,metrics=metrics,
            should_cancel=should_cancel,
        )
    except InterruptedError:
        cancelled=True; truncated=False
    seconds=time.perf_counter()-started
    _,peak=tracemalloc.get_traced_memory(); tracemalloc.stop()
    return {
        "seconds":round(seconds,3),
        "peak_python_memory_mib":round(peak/(1024*1024),3),
        "truncated":truncated,
        "cancelled":cancelled,
        **metrics,
    }


def main(arguments=None):
    args = _parse_args(arguments)
    output = claim_output_directory(args.output)
    evidence = build_test_evidence(ROOT, VERSION, Path(__file__))
    report_path = output / "duplicate_finder_scale_report.json"
    report_path.write_text(
        json.dumps({"schema_version": REPORT_SCHEMA_VERSION, "status": "running", "evidence": evidence}, indent=2) + "\n",
        encoding="utf-8",
    )

    with tempfile.TemporaryDirectory(prefix="dup01-scale-", dir=output) as temporary:
        fixture_root = Path(temporary) / "library"
        paths = _create_library(fixture_root, args.images)
        scope = _scope(fixture_root, paths)
        service = DuplicateFinderService(
            DuplicateIndex(
                Path(temporary) / "duplicate-cache.sqlite3",
                max_workers=args.workers,
            ),
            DuplicateDecisionStore(Path(temporary) / "duplicate-decisions.json"),
        )

        first, first_metrics = _profile_search(
            service,scope,lower_similarity=args.lower_similarity,
            trace_memory=not args.no_memory_trace,
        )
        second, second_metrics = _profile_search(
            service,scope,lower_similarity=args.lower_similarity,
            trace_memory=not args.no_memory_trace,
        )
        _save_image(paths[-1], args.images + 101, metadata="single changed image")
        third, third_metrics = _profile_search(
            service,scope,lower_similarity=args.lower_similarity,
            trace_memory=not args.no_memory_trace,
        )

        adversarial_records={
            f"adversarial-{index:05d}":_synthetic_fingerprint(index)
            for index in range(args.images)
        }
        exact_records={
            identity:DuplicateFingerprint(
                **{
                    **record.__dict__,
                    "byte_sha256":"shared-exact-byte-hash",
                    "pixel_sha256":"shared-exact-pixel-hash",
                }
            )
            for identity,record in adversarial_records.items()
        }
        always_distinct=type(
            "AlwaysDistinct",(),{"is_distinct":lambda _self,_first,_second:True},
        )()
        exact_adversarial=_profile_grouping(
            exact_records,decisions=always_distinct,
        )
        dense_visual_records={
            identity:_synthetic_fingerprint(index,dense_visual=True)
            for index,identity in enumerate(adversarial_records)
        }
        visual_adversarial=_profile_grouping(
            dense_visual_records,decisions=always_distinct,
        )
        cancel_checks={"count":0}
        def cancel_quickly():
            cancel_checks["count"]+=1
            return True
        cancellation=_profile_grouping(
            exact_records,decisions=always_distinct,
            should_cancel=cancel_quickly,
        )

        expected_exact = {scope.items[index].identity for index in range(3)}
        exact_group_found = any(
            expected_exact.issubset(group.member_identities)
            for group in first.groups
        )
        checks = {
            "first_pass_indexed_every_image": first.indexed == args.images and first.reused == 0,
            "second_pass_reused_every_image": second.indexed == 0 and second.reused == args.images,
            "single_change_invalidated_one_image": third.indexed == 1 and third.reused == args.images - 1,
            "all_passes_returned_every_record": all(
                len(value.records) == args.images for value in (first, second, third)
            ),
            "exact_evidence_found": exact_group_found,
            "no_scan_issues": not first.issues and not second.issues and not third.issues,
            "candidate_relations_not_truncated": not first.truncated and not second.truncated and not third.truncated,
            "reviewed_distinct_exact_bucket_is_bounded": (
                exact_adversarial["truncated"]
                and exact_adversarial["truncation_reason"]=="candidate_evaluation_bound"
                and exact_adversarial["candidate_evaluations"]
                ==exact_adversarial["candidate_budget"]
            ),
            "same_band_visual_routing_is_bounded": (
                visual_adversarial["truncated"]
                and visual_adversarial["truncation_reason"]=="visual_index_probe_bound"
                and visual_adversarial["visual_index_probes"]
                ==visual_adversarial["visual_index_probe_budget"]
            ),
            "adversarial_time_and_memory_are_bounded": all(
                value["seconds"]<40
                and value["peak_python_memory_mib"]<512
                for value in (exact_adversarial,visual_adversarial)
            ),
            "comparison_cancellation_is_bounded": (
                cancellation["cancelled"] and cancellation["seconds"]<1
            ),
        }

    if evidence_identity(build_test_evidence(ROOT, VERSION, Path(__file__))) != evidence_identity(evidence):
        raise RuntimeError("Relevant application or profiler sources changed during the scale run.")

    result = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "status": "passed" if all(checks.values()) else "failed",
        "scale": {
            "images": args.images,
            "similarity_range_percent": [args.lower_similarity, 100],
            "fingerprint_workers": service.index.max_workers,
        },
        "first_full_index": first_metrics,
        "second_unchanged_reuse": second_metrics,
        "third_single_change": third_metrics,
        "adversarial": {
            "reviewed_distinct_exact_bucket":exact_adversarial,
            "same_band_visual_routing":visual_adversarial,
            "cancellation":cancellation,
        },
        "checks": checks,
        "evidence": evidence,
    }
    report_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"DUP-01 scale report: {report_path}")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
