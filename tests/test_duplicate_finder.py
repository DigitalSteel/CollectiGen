from __future__ import annotations

import os
import shutil
import stat
import threading
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from PIL import Image,ImageDraw,PngImagePlugin

from core import (
    DuplicateDecisionStore,DuplicateFinderService,DuplicateFingerprint,
    DuplicateGroup,DuplicateIndex,DuplicateMemberDetails,DuplicateRelation,
    DuplicateScope,DuplicateSearchReport,duplicate_scope_item,
    find_duplicate_groups,relation_between,
)


def _pattern(path: Path,*,size=(96,80),color=(25,80,145),metadata="") -> Path:
    image=Image.new("RGB",size,color)
    draw=ImageDraw.Draw(image)
    draw.rectangle((8,10,size[0]-12,size[1]-14),outline=(245,220,30),width=5)
    draw.ellipse((20,18,55,54),fill=(210,35,90))
    draw.line((4,size[1]-8,size[0]-6,5),fill=(20,230,170),width=4)
    pnginfo=PngImagePlugin.PngInfo()
    if metadata:pnginfo.add_text("Comment",metadata)
    image.save(path,pnginfo=pnginfo)
    return path


def _scope(root: Path,paths,scope_id="scope") -> DuplicateScope:
    items=tuple(
        duplicate_scope_item(
            path,source_id="library-test",source_root=root,
            source_label="Synthetic library",source_profile_id="library-test",
        )
        for path in paths
    )
    return DuplicateScope(scope_id,"Synthetic scope",items)


def _synthetic(identity: str,value: int,*,byte="",pixel="") -> DuplicateFingerprint:
    return DuplicateFingerprint(
        identity,"scope",Path(f"{identity}.png"),"library",f"{identity}.png",
        "Synthetic",str(Path.cwd()),"library",10,1,1,"sample",
        byte or f"byte-{identity}",pixel or f"pixel-{identity}",(value,),
        ("full frame",),64,64,"PNG","RGB","2026-08-29T00:00:00+00:00",
    )


def test_badge_projection_is_bounded_current_and_distinguishes_exact_from_visual(
    tmp_path,monkeypatch,
):
    first=replace(_synthetic("first",1),path=tmp_path/"first.png")
    second=replace(_synthetic("second",1),path=tmp_path/"second.png")
    third=replace(_synthetic("third",2),path=tmp_path/"third.png")
    exact=DuplicateRelation(
        first.identity,second.identity,"byte_exact",100.0,"same bytes",
    )
    visual=DuplicateRelation(
        first.identity,third.identity,"similar",92.0,"similar pixels",
    )
    report=DuplicateSearchReport(
        "scope","Checked Ingest against Dataset",88,100,
        {value.identity:value for value in (first,second,third)},
        (DuplicateGroup("group",("first","second","third"),(exact,visual)),),
    )
    service=DuplicateFinderService(
        DuplicateIndex(tmp_path/"cache.sqlite3"),
        DuplicateDecisionStore(tmp_path/"decisions.json"),
    )

    service.record_badge_results(report)

    first_badge=service.badge_for_path(first.path)
    assert first_badge is not None
    assert first_badge.kind=="exact" and first_badge.match_count==2
    assert first_badge.exact_relation_count==1
    assert first_badge.visual_relation_count==1
    assert service.badge_for_path(third.path).kind=="similar"

    service.decisions.mark_distinct(first,second)
    service.record_badge_results(service.regroup(report))
    assert service.badge_for_path(second.path).kind=="similar"
    assert service.badge_for_path(first.path).kind=="similar"

    exact_only=replace(
        report,records={value.identity:value for value in (first,second)},
        groups=(DuplicateGroup("exact",("first","second"),(exact,)),),
    )
    service.record_badge_results(exact_only)
    service.record_badge_results(service.regroup(exact_only))
    assert service.badge_for_path(first.path) is None
    assert service.badge_for_path(second.path) is None

    service.record_badge_results(replace(report,groups=(),stale_identities=("first",)))
    assert service.badge_for_path(first.path) is None
    assert service.badge_for_path(second.path) is None
    assert service.badge_for_path(third.path) is None

    service.record_badge_results(report)
    service.invalidate_badges((first.path,))
    assert service.badge_for_path(first.path) is None
    assert service.badge_for_path(second.path) is not None

    monkeypatch.setattr("core.duplicate_finder.MAX_BADGE_EVIDENCE",2)
    service.invalidate_badges()
    service.record_badge_results(report)
    assert sum(
        service.badge_for_path(value.path) is not None
        for value in (first,second,third)
    )==2


def test_index_separates_byte_pixel_and_visual_relations_and_reuses_unchanged(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    original=_pattern(root/"original.png",metadata="first")
    byte_copy=root/"byte-copy.png"; shutil.copyfile(original,byte_copy)
    metadata_copy=_pattern(root/"metadata-copy.png",metadata="different metadata")
    alternate=root/"alternate-lossless.webp"
    with Image.open(original) as image:image.save(alternate,lossless=True)
    resized=root/"resized.png"
    with Image.open(original) as image:
        image.resize((192,160),Image.Resampling.NEAREST).save(resized)

    index=DuplicateIndex(tmp_path/"cache"/"duplicates.sqlite3")
    decisions=DuplicateDecisionStore(tmp_path/"user"/"duplicate-decisions.json")
    service=DuplicateFinderService(index,decisions)
    report=service.search(_scope(root,(original,byte_copy,metadata_copy,alternate,resized)))

    by_path={record.path:record for record in report.records.values()}
    assert relation_between(by_path[original],by_path[byte_copy]).kind=="byte_exact"
    pixel_relation=relation_between(by_path[original],by_path[metadata_copy])
    assert pixel_relation.kind=="pixel_exact"
    assert relation_between(by_path[original],by_path[alternate]).kind=="pixel_exact"
    visual_relation=relation_between(by_path[original],by_path[resized])
    assert visual_relation.kind=="similar" and visual_relation.similarity>=88
    assert report.groups and report.matched_images==5
    assert report.indexed==5 and report.reused==0

    repeated=service.search(_scope(root,(original,byte_copy,metadata_copy,alternate,resized)))
    assert repeated.indexed==0 and repeated.reused==5


def test_rotation_crop_watermark_and_color_changes_are_candidates_never_exact(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    original=_pattern(root/"original.png",size=(120,120))
    with Image.open(original) as loaded:
        loaded.rotate(90,expand=True).save(root/"rotated.png")
        loaded.crop((15,15,105,105)).save(root/"cropped.png")
        watermark=loaded.copy(); ImageDraw.Draw(watermark).text((72,100),"sample",fill=(255,255,255)); watermark.save(root/"watermark.png")
        shifted=loaded.convert("HSV"); channels=list(shifted.split()); channels[0]=channels[0].point(lambda value:(value+35)%256); Image.merge("HSV",channels).convert("RGB").save(root/"color.png")
    paths=tuple(sorted(root.glob("*.png")))
    report=DuplicateFinderService(
        DuplicateIndex(tmp_path/"cache.sqlite3"),
        DuplicateDecisionStore(tmp_path/"decisions.json"),
    ).search(_scope(root,paths),lower_similarity=70,upper_similarity=100)
    records={record.path.name:record for record in report.records.values()}
    for name in ("rotated.png","cropped.png","watermark.png","color.png"):
        relation=relation_between(records["original.png"],records[name])
        assert relation.kind=="similar"
        assert relation.similarity>=70,name


def test_animated_images_are_excluded_and_decode_failures_do_not_hide_exact_results(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    first=_pattern(root/"first.png"); second=root/"second.png"; shutil.copyfile(first,second)
    animation=root/"animated.webp"
    frames=(Image.new("RGB",(20,20),"red"),Image.new("RGB",(20,20),"blue"))
    frames[0].save(animation,save_all=True,append_images=[frames[1]],duration=50,loop=0)
    damaged=root/"damaged.png"; damaged.write_bytes(b"not an image")
    video=root/"unsupported-video.mp4"; video.write_bytes(b"synthetic video placeholder")

    report=DuplicateFinderService(
        DuplicateIndex(tmp_path/"cache.sqlite3"),
        DuplicateDecisionStore(tmp_path/"decisions.json"),
    ).search(_scope(root,(first,second,animation,damaged,video)))
    assert any(issue.path==animation and "Animated" in issue.detail for issue in report.issues)
    assert any(issue.path==damaged for issue in report.issues)
    assert any(issue.path==video and "video" in issue.detail.casefold() for issue in report.issues)
    assert len(report.groups)==1 and report.groups[0].member_identities


def test_read_only_files_remain_searchable_and_near_identical_generations_are_review_candidates(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    first=_pattern(root/"generation-a.png",size=(128,128))
    with Image.open(first) as loaded:
        near=loaded.copy()
        draw=ImageDraw.Draw(near)
        draw.ellipse((88,86,104,102),fill=(36,92,156))
        near.save(root/"generation-b.png")
    second=root/"generation-b.png"
    os.chmod(second,stat.S_IREAD)
    try:
        report=DuplicateFinderService(
            DuplicateIndex(tmp_path/"cache.sqlite3"),
            DuplicateDecisionStore(tmp_path/"decisions.json"),
        ).search(_scope(root,(first,second)),lower_similarity=88)
    finally:
        os.chmod(second,stat.S_IREAD|stat.S_IWRITE)
    records={record.path.name:record for record in report.records.values()}
    relation=relation_between(records[first.name],records[second.name])
    assert relation.kind=="similar" and relation.similarity>=88
    assert report.matched_images==2 and not report.issues


def test_similarity_thresholds_are_inclusive_and_exact_matches_ignore_visual_range(tmp_path):
    # 32 of 256 bits differ: exactly 87.5% similar.
    first=_synthetic("first",0)
    second=_synthetic("second",(1<<32)-1)
    exact=_synthetic("exact",(1<<255),byte=first.byte_sha256,pixel="other")
    records={value.identity:value for value in (first,second,exact)}
    groups,_=find_duplicate_groups(records,lower_similarity=87.5,upper_similarity=87.5)
    members={identity for group in groups for identity in group.member_identities}
    assert members=={"first","second","exact"}
    excluded,_=find_duplicate_groups(records,lower_similarity=87.6,upper_similarity=99)
    assert len(excluded)==1
    assert set(excluded[0].member_identities)=={"first","exact"}


def test_reviewed_distinct_decision_is_verified_durable_and_content_keyed(tmp_path):
    first=_synthetic("first",0); second=_synthetic("second",0)
    path=tmp_path/"duplicate-decisions.json"
    store=DuplicateDecisionStore(path)
    store.extra_fields["future_field"]={"kept":True}
    store.mark_distinct(first,second,reason="intentional export variant")
    assert DuplicateDecisionStore(path).is_distinct(first,second)
    assert DuplicateDecisionStore(path).extra_fields["future_field"]=={"kept":True}
    groups,_=find_duplicate_groups(
        {first.identity:first,second.identity:second},decisions=DuplicateDecisionStore(path),
    )
    assert not groups

    third=replace(second,identity="third",path=Path("third"))
    groups,_=find_duplicate_groups(
        {value.identity:value for value in (first,second,third)},
        decisions=DuplicateDecisionStore(path),
    )
    assert len(groups)==1
    assert set(groups[0].member_identities)=={"first","second","third"}
    assert not any(
        {relation.first_identity,relation.second_identity}=={"first","second"}
        for relation in groups[0].relations
    )
    changed=replace(second,byte_sha256="changed bytes",pixel_sha256="changed pixels")
    assert not DuplicateDecisionStore(path).is_distinct(first,changed)

    store.mark_distinct(first,changed)
    path.write_text("damaged",encoding="utf-8")
    recovered=DuplicateDecisionStore(path)
    assert recovered.issues and recovered.decisions


def test_mark_distinct_checks_both_files_concurrently_and_rejects_stale_input(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    first_path=_pattern(root/"first.png"); second_path=root/"second.png"
    second_path.write_bytes(first_path.read_bytes())
    service=DuplicateFinderService(
        DuplicateIndex(tmp_path/"cache.sqlite3"),
        DuplicateDecisionStore(tmp_path/"decisions.json"),
    )
    report=service.search(_scope(root,(first_path,second_path)))
    records=[report.records[value] for value in report.groups[0].member_identities]
    barrier=threading.Barrier(2); worker_threads=set(); guard=threading.Lock()
    def current(_record):
        with guard:worker_threads.add(threading.get_ident())
        barrier.wait(timeout=2); return True
    with patch.object(service.index,"is_current",side_effect=current):
        filtered=service.mark_distinct(report,*records)
    assert len(worker_threads)==2
    assert service.decisions.is_distinct(*records) and not filtered.groups

    removed,restored=service.unmark_distinct(filtered,*records)
    assert removed and restored.groups
    with patch.object(service.index,"is_current",side_effect=(True,False)):
        with pytest.raises(ValueError,match="changed or became unavailable"):
            service.mark_distinct(restored,*records)
    assert not service.decisions.is_distinct(*records)


def test_cancelled_scan_retains_completed_rows_and_changed_sample_invalidates_cache(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    paths=tuple(_pattern(root/f"image-{index}.png") for index in range(3))
    index=DuplicateIndex(tmp_path/"cache.sqlite3",max_workers=1)
    cancel_requested=False
    def progress(completed,_total,_message):
        nonlocal cancel_requested
        if completed>=1:cancel_requested=True
    def cancel():
        return cancel_requested
    with pytest.raises(InterruptedError,match="retained"):
        index.scan(_scope(root,paths),progress=progress,should_cancel=cancel)
    assert len(index.records_for_scope("scope"))==1

    service=DuplicateFinderService(index,DuplicateDecisionStore(tmp_path/"decisions.json"))
    first=service.search(_scope(root,paths))
    assert first.indexed==2 and first.reused==1
    prior=next(value for value in first.records.values() if value.path==paths[0])
    stat=paths[0].stat(); raw=bytearray(paths[0].read_bytes()); raw[len(raw)//2]^=1
    paths[0].write_bytes(raw); os.utime(paths[0],ns=(stat.st_atime_ns,stat.st_mtime_ns))
    assert not index.is_current(prior)
    refreshed=service.search(_scope(root,paths))
    assert refreshed.indexed>=1


def test_changed_fingerprints_use_a_bounded_multicore_worker_pool(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    paths=tuple(_pattern(root/f"image-{index}.png") for index in range(12))
    with patch("core.duplicate_finder.os.cpu_count",return_value=8):
        index=DuplicateIndex(tmp_path/"cache.sqlite3",max_workers=4)
    original=DuplicateIndex.fingerprint
    thread_ids=set(); guard=threading.Lock()
    def watched(item,scope_id,signature=None,should_cancel=None):
        with guard:thread_ids.add(threading.get_ident())
        time.sleep(.02)
        return original(
            item,scope_id,signature,should_cancel=should_cancel,
        )
    with patch.object(DuplicateIndex,"fingerprint",side_effect=watched):
        report=DuplicateFinderService(
            index,DuplicateDecisionStore(tmp_path/"decisions.json"),
        ).search(_scope(root,paths))
    assert report.indexed==len(paths)
    assert 2<=len(thread_ids)<=4


def test_index_batches_sqlite_commits_and_reuses_rows_across_scope_ids(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    paths=tuple(_pattern(root/f"image-{index}.png") for index in range(9))
    index=DuplicateIndex(
        tmp_path/"cache.sqlite3",max_workers=2,write_batch_size=4,
    )
    real_connect=index.connect; commits=[]
    def traced_connect():
        connection=real_connect()
        connection.set_trace_callback(
            lambda statement:commits.append(statement)
            if statement.strip().upper()=="COMMIT" else None
        )
        return connection
    with patch.object(index,"connect",side_effect=traced_connect):
        records,issues,indexed,reused,_removed,_stale=index.scan(
            _scope(root,paths,scope_id="first"),
        )
    assert len(records)==9 and not issues and indexed==9 and reused==0
    assert 1<=len(commits)<=3

    repeated=DuplicateFinderService(
        index,DuplicateDecisionStore(tmp_path/"decisions.json"),
    ).search(_scope(root,paths,scope_id="second"))
    assert repeated.indexed==0 and repeated.reused==9


def test_unavailable_file_is_reported_without_discarding_other_scope_results(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    first=_pattern(root/"first.png"); second=root/"second.png"; shutil.copyfile(first,second)
    unavailable=root/"unavailable.png"; shutil.copyfile(first,unavailable)
    real=DuplicateIndex._sample_signature
    def sampled(path):
        if Path(path)==unavailable:raise PermissionError("synthetic read-only share")
        return real(path)
    service=DuplicateFinderService(
        DuplicateIndex(tmp_path/"cache.sqlite3"),
        DuplicateDecisionStore(tmp_path/"decisions.json"),
    )
    with patch.object(DuplicateIndex,"_sample_signature",side_effect=sampled):
        report=service.search(_scope(root,(first,second,unavailable)))
    assert any(issue.path==unavailable and issue.code=="unavailable" for issue in report.issues)
    assert report.matched_images==2


def test_unavailable_shared_image_retains_honest_saved_fingerprint_for_browsing(tmp_path):
    root=tmp_path/"shared"; root.mkdir(); first=_pattern(root/"first.png"); second=root/"second.png"; shutil.copyfile(first,second)
    service=DuplicateFinderService(
        DuplicateIndex(tmp_path/"cache.sqlite3"),
        DuplicateDecisionStore(tmp_path/"decisions.json"),
    )
    scope=_scope(root,(first,second)); assert service.search(scope).matched_images==2
    real=DuplicateIndex._sample_signature
    def unavailable(path):
        if Path(path)==second:raise OSError("synthetic disconnected share")
        return real(path)
    with patch.object(DuplicateIndex,"_sample_signature",side_effect=unavailable):
        remembered=service.search(scope)
    second_identity=next(value.identity for value in remembered.records.values() if value.path==second)
    assert second_identity in remembered.stale_identities
    assert remembered.matched_images==2
    assert any(issue.code=="stale_cached" for issue in remembered.issues)


def test_damaged_rebuildable_sqlite_cache_recreates_without_touching_decisions(tmp_path):
    cache=tmp_path/"duplicates.sqlite3"; cache.write_bytes(b"not a sqlite database")
    decisions=tmp_path/"decisions.json"; decisions.write_text('{"schema_version":1,"decisions":{},"future":true}',encoding="utf-8")
    index=DuplicateIndex(cache)
    assert index.records_for_scope("anything")==()
    assert DuplicateDecisionStore(decisions).extra_fields["future"] is True


def test_completed_reports_are_bounded_and_reopen_by_exact_session_scope(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    first=_pattern(root/"first.png")
    second=root/"second.png"; second.write_bytes(first.read_bytes())
    service=DuplicateFinderService(
        DuplicateIndex(tmp_path/"cache.sqlite3"),
        DuplicateDecisionStore(tmp_path/"decisions.json"),
    )
    scope=_scope(root,(first,second))
    report=service.search(scope)

    assert service.has_session_reports()
    assert service.latest_session_report(scope) is report
    assert service.latest_session_report(
        scope,include_similar=False,
    ) is None
    service.clear_session_reports()
    assert not service.has_session_reports()


def test_distinct_history_lists_and_removes_any_reviewed_pair(tmp_path):
    decisions=DuplicateDecisionStore(tmp_path/"decisions.json")
    first=_synthetic("first",1); second=_synthetic("second",2)
    key=decisions.mark_distinct(first,second)

    history=decisions.history()
    assert len(history)==1 and history[0].key==key
    assert {history[0].first_path,history[0].second_path}=={
        first.path,second.path,
    }
    assert decisions.remove_key(key)
    assert decisions.history()==()
    assert not decisions.remove_key(key)


def test_default_similarity_grouping_ten_thousand_records_is_bounded_and_fast():
    records={}
    for index in range(10_000):
        # Real records can carry four crop features. Widely separated,
        # deterministic values exercise their candidate fan-out without
        # manufacturing a quadratic near-match fixture.
        values=tuple(
            int.from_bytes(
                __import__("hashlib").sha256(f"image-{index}-feature-{feature}".encode()).digest(),
                "big",
            )
            for feature in range(4)
        )
        record=replace(
            _synthetic(f"image-{index:05d}",values[0]),
            perceptual_hashes=values,
            feature_labels=tuple(f"feature {feature}" for feature in range(4)),
        )
        records[record.identity]=record
    for index in range(1,10_000,2):
        identity=f"image-{index:05d}"
        records[identity]=replace(
            records[identity],
            byte_sha256=records[f"image-{index-1:05d}"].byte_sha256,
        )
    started=time.perf_counter()
    metrics={}
    groups,truncated=find_duplicate_groups(
        records,lower_similarity=88,upper_similarity=100,metrics=metrics,
    )
    elapsed=time.perf_counter()-started
    assert not truncated,metrics
    assert elapsed<12
    assert len(groups)==5_000
    assert any(set(group.member_identities)=={"image-00000","image-00001"} for group in groups)


def test_dense_exact_reviewed_distinct_bucket_has_independent_candidate_budget():
    records={
        f"image-{index:05d}":replace(
            _synthetic(f"image-{index:05d}",index),
            byte_sha256="shared-byte-hash",pixel_sha256="shared-pixel-hash",
        )
        for index in range(2_000)
    }
    decisions=SimpleNamespace(is_distinct=lambda _first,_second:True)
    metrics={}

    groups,truncated=find_duplicate_groups(
        records,decisions=decisions,max_candidate_evaluations=2_000,
        metrics=metrics,
    )

    assert groups==() and truncated
    assert metrics["candidate_evaluations"]==2_000
    assert metrics["truncation_reason"]=="candidate_evaluation_bound"


def test_dense_visual_routing_has_independent_probe_budget():
    records={
        f"image-{index:05d}":replace(
            _synthetic(f"image-{index:05d}",0),
            byte_sha256=f"byte-{index}",pixel_sha256=f"pixel-{index}",
        )
        for index in range(2_000)
    }
    metrics={}

    _groups,truncated=find_duplicate_groups(
        records,max_visual_index_probes=4_000,metrics=metrics,
    )

    assert truncated
    assert metrics["visual_index_probes"]==4_000
    assert metrics["truncation_reason"]=="visual_index_probe_bound"


def test_unrelated_topology_is_not_a_high_similarity_false_positive(tmp_path):
    root=tmp_path/"library"; root.mkdir(); first=_pattern(root/"pattern.png")
    unrelated=Image.new("RGB",(96,80),"white"); draw=ImageDraw.Draw(unrelated)
    for x in range(0,96,8):draw.rectangle((x,0,x+3,79),fill="black")
    unrelated_path=root/"stripes.png"; unrelated.save(unrelated_path)
    service=DuplicateFinderService(
        DuplicateIndex(tmp_path/"cache.sqlite3"),
        DuplicateDecisionStore(tmp_path/"decisions.json"),
    )
    report=service.search(_scope(root,(first,unrelated_path)),lower_similarity=88)
    assert not report.groups


def test_reference_recommendation_uses_reviewed_completeness_then_resolution_not_age_or_file_size():
    first=_synthetic("first",0); second=replace(_synthetic("second",0),width=128,height=128,size=1,mtime_ns=999)
    details={
        first.identity:DuplicateMemberDetails(first.identity,40,"40/100","","",""),
        second.identity:DuplicateMemberDetails(second.identity,90,"90/100","","",""),
    }
    recommendation=DuplicateFinderService.recommend_reference((first,second),details)
    assert recommendation.identity==second.identity
    assert "Image Knowledge completeness" in recommendation.rationale
    tied_details={key:replace(value,completeness_score=90) for key,value in details.items()}
    recommendation=DuplicateFinderService.recommend_reference((first,second),tied_details)
    assert recommendation.identity==second.identity and "decoded resolution" in recommendation.rationale
