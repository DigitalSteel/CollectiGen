from __future__ import annotations

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

import pytest

from tools.test_evidence import (
    claim_output_directory,
    default_visual_output,
    runtime_environment_identity,
    source_fingerprint,
)


ROOT = Path(__file__).resolve().parents[1]


def _large_library_profiler():
    path = ROOT / "tools" / "Profile-LargeLibrary.py"
    spec = importlib.util.spec_from_file_location("profile_large_library", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_visual_output_directories_are_unique_and_never_reused(tmp_path):
    instant = datetime(2026, 8, 14, 12, 0, tzinfo=timezone.utc)
    first = default_visual_output(
        tmp_path, now=instant, process_id=42, token="first",
    )
    second = default_visual_output(
        tmp_path, now=instant, process_id=42, token="second",
    )

    assert first != second
    assert claim_output_directory(first) == first.resolve()
    with pytest.raises(FileExistsError):
        claim_output_directory(first)


def test_source_fingerprint_changes_with_relevant_runner_content(tmp_path):
    runner = tmp_path / "runner.py"
    runner.write_text("print('first')\n", encoding="utf-8")
    first = source_fingerprint(tmp_path, runner)

    runner.write_text("print('second')\n", encoding="utf-8")

    assert source_fingerprint(tmp_path, runner) != first


@pytest.mark.parametrize("relative",[
    "requirements-runtime.lock","tools/runtime-pins.json","runtime_contract.py",
])
def test_source_fingerprint_includes_pinned_runtime_contract_inputs(tmp_path,relative):
    runner=tmp_path/"runner.py"; runner.write_text("# runner\n",encoding="utf-8")
    path=tmp_path/relative; path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text("first\n",encoding="utf-8")
    before=source_fingerprint(tmp_path,runner)

    path.write_text("second\n",encoding="utf-8")

    assert source_fingerprint(tmp_path,runner)!=before


def test_runtime_environment_identity_is_bounded_and_dependency_specific():
    identity=runtime_environment_identity()

    assert {
        "python_implementation","python_version","platform_architecture",
        "pointer_bits","dependencies",
    } <= set(identity)
    assert {"PySide6","Pillow"} <= set(identity["dependencies"])


def test_qa_scale_preset_uses_exact_contract_and_repository_temp_root():
    profiler = _large_library_profiler()

    options = profiler.parse_options(["--qa-gate", "--json"])

    assert options.images == 10_000
    assert options.tags == 20_000
    assert options.tasks == 10_000
    assert options.temp_parent == (ROOT / "logs" / "profile-temp").resolve()
    assert options.output_json.parent == (ROOT / "logs" / "scale_profiles").resolve()
    assert options.output_json.name.startswith("qa02-")


def test_qa_scale_preset_rejects_custom_or_focused_bounds():
    profiler = _large_library_profiler()

    with pytest.raises(SystemExit):
        profiler.parse_options(["--qa-gate", "--tags", "5"])
    with pytest.raises(SystemExit):
        profiler.parse_options(["--qa-gate", "--gallery-only"])


def test_imgk05_profiles_preserve_semantics_when_combined_outputs_match(tmp_path):
    result=_large_library_profiler().imgk05_projection_profile(tmp_path,2)

    assert result["unchanged_projection"]["persistent_writes_avoided"]
    assert result["incremental_projection"]["changed"]==1
    projection=result["representative_projection"]
    assert projection["built_in_strategies"]==4
    assert projection["distinct_outputs"]==3
    assert all(projection["strategy_checks"].values())


@pytest.mark.parametrize("lost_fact",["context prose","shirt"])
def test_imgk05_rejects_lost_facts_before_materializing_full_scale(tmp_path,monkeypatch,lost_fact):
    from dataclasses import replace

    profiler=_large_library_profiler()
    original=profiler.ImageRecord.output_projection

    def omit_fact(record,*args,**kwargs):
        projection=original(record,*args,**kwargs)
        if lost_fact=="shirt":
            return replace(projection,sdxl_tags=tuple(
                value for value in projection.sdxl_tags if value!="shirt"
            ))
        return replace(projection,plain_language=tuple(
            value for value in projection.plain_language
            if value!="Beach and ocean are seen through blue striped shirt."
        ))

    monkeypatch.setattr(profiler.ImageRecord,"output_projection",omit_fact)
    with pytest.raises(RuntimeError,match="combined_facts_context_and_prose_preserved"):
        profiler.imgk05_projection_profile(tmp_path,20_000)
    assert (tmp_path/"imgk05_000000.png").exists()
    assert not (tmp_path/"imgk05_000001.png").exists()


def test_source_fingerprint_never_walks_or_opens_private_or_unlisted_defaults(tmp_path, monkeypatch):
    import json
    defaults=tmp_path/"data/defaults"; defaults.mkdir(parents=True)
    public=defaults/"public.json"; public.write_text('{"version":1}',encoding="utf-8")
    private=defaults/"promotion_manifest.json"; private.write_text('synthetic private',encoding="utf-8")
    unlisted=defaults/"unlisted.json"; unlisted.write_text('synthetic unlisted',encoding="utf-8")
    manifest=tmp_path/"tools/public-source-manifest.json"; manifest.parent.mkdir()
    manifest.write_text(json.dumps({"files":["data/defaults/public.json",
        "data/defaults/promotion_manifest.json"]}),encoding="utf-8")
    original_glob=Path.rglob; original_open=Path.open; original_stat=Path.stat
    def no_default_walk(path,*args,**kwargs):
        assert path!=defaults
        return original_glob(path,*args,**kwargs)
    def guarded_open(path,*args,**kwargs):
        assert path not in (private,unlisted)
        return original_open(path,*args,**kwargs)
    def guarded_stat(path,*args,**kwargs):
        assert path not in (private,unlisted)
        return original_stat(path,*args,**kwargs)
    monkeypatch.setattr(Path,"rglob",no_default_walk)
    monkeypatch.setattr(Path,"open",guarded_open)
    monkeypatch.setattr(Path,"stat",guarded_stat)
    first=source_fingerprint(tmp_path)
    public.write_text('{"version":2}',encoding="utf-8")
    assert source_fingerprint(tmp_path)!=first


def test_aut04_scale_profile_proves_noop_incremental_and_storm_contract(tmp_path):
    profiler=_large_library_profiler()

    options=profiler.parse_options(["--aut04-only","--images","12"])
    report=profiler.aut04_derived_profile(tmp_path,options.images)
    warm=report["warm_broad_noop"]
    assert warm["rule_lookup_connections"]==0
    assert warm["review_dependency_reads"]==0
    assert report["one_authority_row_changed"]["review_dependency_reads"]==1
    assert warm["diagnostic"]["counters"]["derivation_reused"]==12
    assert warm["diagnostic"]["counters"]["review_images"]==12
    assert report["duplicate_exact_event_storm"]["diagnostic"]["total_request_count"]==100

    assert options.aut04_only and options.images==12
    assert report["warm_broad_noop"]["reused"]==12
    assert report["warm_broad_noop"]["put_calls"]==0
    assert report["warm_broad_noop"]["review_writes"]==0
    assert report["one_authority_row_changed"]["reused"]==11
    assert report["one_authority_row_changed"]["refreshed"]==1
    assert report["duplicate_exact_event_storm"]["jobs"]==1


def test_external_evidence_scale_profile_proves_resume_and_noop_contract(tmp_path):
    profiler=_large_library_profiler()

    options=profiler.parse_options([
        "--external-evidence-only","--images","12",
    ])
    report=profiler.external_evidence_import_profile(tmp_path,options.images)

    assert options.external_evidence_only and options.images==12
    assert options.output_json.name.startswith("aut06-evidence-")
    assert report["cold_changed_only"]["recovered_checkpoints"]==6
    assert report["cold_changed_only"]["source_reads"]==12
    assert report["warm_changed_only"]["reused"]==12
    assert report["warm_changed_only"]["source_reads"]==0
    assert report["warm_changed_only"]["sidecar_writes"]==0
    assert report["deliberate_reread_all"]["unchanged_images"]==12
    assert report["deliberate_reread_all"]["metadata_images"]==12
    assert report["deliberate_reread_all"]["sidecar_writes"]==0


def test_scale_report_is_reserved_exclusively_before_expensive_work(tmp_path):
    profiler = _large_library_profiler()
    path = tmp_path / "scale.json"
    evidence = {"source_fingerprint_sha256": "abc"}

    assert profiler.reserve_report(path, evidence, True) == path.resolve()
    assert '"status": "running"' in path.read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        profiler.reserve_report(path, evidence, True)


def test_large_scale_checks_enforce_named_budgets_and_operation_counts():
    profiler=_large_library_profiler()
    images=profiler.QA_GATE_IMAGES
    report={
        "scale":{"images":images,"tags":profiler.QA_GATE_TAGS,
                 "review_tasks":profiler.QA_GATE_TASKS},
        "qt_gallery":{"materialized_cards":96,"page_limit":96,
                      "page_render_ms":80.0,"selection_ms":2.0},
        "qt_tree":{"median_ms":120.0},
        "authority_initialization":{
            "unchanged_scan":{"reused":images,"failed":0,"metadata_batches":0,
                              "persistent_writes_avoided":True},
            "rule_only_rebuild":{"invalidated_rows":images,"rebuilt_rows":images,
                                 "sidecar_writes":0,"metadata_batches":0,
                                 "job_fingerprint_stable":True},
            "one_authority_row_changed":{"retained_rows":images-1,
                                         "rebuilt_rows":1,
                                         "unchanged_sidecar_writes":0},
        },
    }

    checks=profiler.build_profile_checks(report,"large_scale")

    assert profiler.profile_passed(checks)
    assert all({"name","required","status","measurement","limit","scale","environment"} <= set(check) for check in checks)
    assert all(check["limit"] is not None for check in checks if check["required"])
    assert next(check for check in checks if check["name"]=="aut04_full_scale_timing")["status"]=="not_measured"


def test_failed_required_profile_check_returns_nonzero(tmp_path,monkeypatch):
    profiler=_large_library_profiler()
    monkeypatch.setattr(profiler,"guided_review_profile",lambda *_args,**_kwargs:{})
    monkeypatch.setattr(profiler,"build_profile_checks",lambda *_args:[{
        "name":"synthetic_failure","required":True,"status":"failed",
    }])
    output=tmp_path/"failed.json"

    result=profiler.main([
        "--guided-review-only","--images","1","--output-json",str(output),
        "--temp-parent",str(tmp_path),"--json",
    ])

    assert result==1
    assert '"status": "failed"' in output.read_text(encoding="utf-8")


def test_readme_matches_pytest_temp_and_scale_contract():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "`logs/pytest-temp`" in readme
    assert "`data/user/pytest-temp`" not in readme
    assert "Profile-LargeLibrary.py --qa-gate --json" in readme
