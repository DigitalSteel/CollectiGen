from __future__ import annotations

import shutil
import threading
import time
from contextlib import closing
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core.dataset_index import DatasetIndex
from core.evidence_query import EvidenceQueryService


class FakeIndex:
    def __init__(self,records):
        self.records=list(records)
        self.revision=0
        self.calls=0

    def evidence_snapshot_token(self):
        return "fake-index",self.revision

    def all_records(self):
        self.calls+=1
        return list(self.records)


def _record(path,*tags):
    return SimpleNamespace(path=path,tags=list(tags))


def _wait_for(predicate,timeout=2.0):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return bool(predicate())


def test_evidence_query_matches_alias_groups_and_reuses_equivalent_requests():
    index=FakeIndex([
        _record("blue-long.png","azure hair","long hair"),
        _record("blue-short.png","blue hair","short hair"),
        _record("other.png","green hair","long hair"),
    ])
    service=EvidenceQueryService()
    groups=(("blue hair","azure hair"),("long hair",))

    assert service.query(index,groups,True)==("blue-long.png",)
    assert service.query(index,reversed(groups),True)==("blue-long.png",)
    assert index.calls==1
    assert service.query(index,groups,False)==(
        "blue-long.png","blue-short.png","other.png",
    )
    assert index.calls==2


def test_evidence_query_reports_every_alias_group_supported_by_each_path():
    index=FakeIndex([
        _record("blue-long.png","azure hair","long hair"),
        _record("blue-short.png","blue hair","short hair"),
        _record("other.png","green hair","long hair"),
    ])
    service=EvidenceQueryService()
    groups=(("blue hair","azure hair"),("long hair",))

    result=service.query_result(index,groups,False)

    assert result.paths==("blue-long.png","blue-short.png","other.png")
    assert result.coverage=={
        "blue-long.png":(("azure hair","blue hair"),("long hair",)),
        "blue-short.png":(("azure hair","blue hair"),),
        "other.png":(("long hair",),),
    }
    assert service.query(index,reversed(groups),False)==result.paths
    assert index.calls==1


def test_evidence_query_revision_change_invalidates_cached_paths():
    index=FakeIndex([_record("first.png","blue hair")])
    service=EvidenceQueryService()
    groups=(("blue hair",),)

    assert service.query(index,groups,True)==("first.png",)
    index.records=[_record("second.png","blue hair")]
    index.revision+=1
    assert service.query(index,groups,True)==("second.png",)
    assert index.calls==2


def test_evidence_query_cancellation_does_not_cache_partial_result():
    index=FakeIndex([_record(f"{number}.png","blue hair") for number in range(500)])
    service=EvidenceQueryService()
    checks=0

    def should_continue():
        nonlocal checks
        checks+=1
        return checks<20

    with pytest.raises(InterruptedError):
        service.query(
            index,(("blue hair",),),True,
            should_continue=should_continue,
        )
    assert service.query(index,(("blue hair",),),True)[-1]=="499.png"
    assert index.calls==2


def test_evidence_query_scans_ten_thousand_cached_records_once():
    index=FakeIndex([
        _record(
            f"{number}.png",
            "blue hair" if number%2==0 else "green hair",
            "long hair",
        )
        for number in range(10_000)
    ])
    service=EvidenceQueryService()
    groups=(("blue hair",),("long hair",))

    started=time.perf_counter()
    result=service.query(index,groups,True)
    first_elapsed=time.perf_counter()-started
    cached_started=time.perf_counter()
    cached=service.query(index,groups,True)
    cached_elapsed=time.perf_counter()-cached_started

    assert len(result)==5_000 and cached==result
    assert index.calls==1
    assert first_elapsed<1.5
    assert cached_elapsed<0.05


def test_dependency_scoped_query_selects_three_of_twenty_thousand_records():
    targets={17,9_999,19_999}
    index=FakeIndex([
        _record(
            f"{number:05}.png",
            f"target tag {number}" if number in targets else f"other tag {number%64}",
        )
        for number in range(20_000)
    ])
    groups=tuple((f"target tag {number}",) for number in sorted(targets))

    started=time.perf_counter()
    result=EvidenceQueryService().query(index,groups,False)
    elapsed=time.perf_counter()-started

    assert result==tuple(f"{number:05}.png" for number in sorted(targets))
    assert index.calls==1
    assert elapsed<2.0


def test_persistent_evidence_index_survives_restart_and_offline_library(tmp_path):
    root=tmp_path/"shared-library"; root.mkdir(); cache=tmp_path/"local-cache"
    first=DatasetIndex(root,cache)
    first.put(root/"blue.png",["blue hair","long hair"])
    first.put(root/"green.png",["green hair","long hair"])
    first_token=first.evidence_snapshot_token()
    shutil.rmtree(root)

    restarted=DatasetIndex(root,cache)
    restarted.all_records=lambda:(_ for _ in ()).throw(
        AssertionError("restart query scanned saved JSON records")
    )
    result=EvidenceQueryService().query_result(
        restarted,(("blue hair",),("long hair",)),True,
    )

    assert restarted.evidence_snapshot_token()==first_token
    assert result.paths==(str(root/"blue.png"),)
    assert result.coverage=={
        str(root/"blue.png"):(('blue hair',),('long hair',)),
    }


def test_rating_dependency_filter_keeps_only_confirmed_image_knowledge(tmp_path):
    root=tmp_path/"library"; root.mkdir(); index=DatasetIndex(root,tmp_path/"cache")
    confirmed=root/"confirmed.png"; ai=root/"ai.png"; caption=root/"caption.png"
    index.put(
        confirmed,["blue hair"],
        tag_sources={"blue hair":["Confirmed Image Knowledge"]},
    )
    index.put(
        ai,["blue hair"],tag_sources={"blue hair":["AI: WD14"]},
    )
    index.put(
        caption,["blue hair"],tag_sources={"blue hair":["TXT caption"]},
    )
    groups=(("blue hair","azure hair"),)
    candidates=EvidenceQueryService().query(index,groups,False)

    assert index.confirmed_evidence_paths(candidates,groups)==(
        str(confirmed),
    )


def test_persistent_evidence_generation_invalidates_an_existing_process_cache(tmp_path):
    root=tmp_path/"library"; root.mkdir(); cache=tmp_path/"cache"
    image=root/"sample.png"
    first=DatasetIndex(root,cache); first.put(image,["blue hair"])
    service=EvidenceQueryService()
    assert service.query(first,(("blue hair",),),True)==(str(image),)

    second=DatasetIndex(root,cache); second.put(image,["green hair"])

    assert service.query(first,(("blue hair",),),True)==()
    assert service.query(first,(("green hair",),),True)==(str(image),)
    second.remove_missing([])
    assert service.query(first,(("green hair",),),True)==()


def test_version_two_dataset_cache_backfills_evidence_index_without_library_reads(tmp_path):
    root=tmp_path/"offline-library"; root.mkdir(); cache=tmp_path/"cache"
    original=DatasetIndex(root,cache)
    original.put(
        root/"sample.png",["blue hair","This is Metadata prose."],
        tag_sources={
            "blue hair":["TXT caption"],
            "This is Metadata prose.":["Image metadata"],
        },
    )
    with closing(original.connect()) as db,db:
        db.execute(
            "UPDATE metadata SET value='2' WHERE key='schema_version'"
        )
        db.execute("DROP TABLE image_evidence_tags")
        db.execute(
            "DELETE FROM metadata WHERE key='evidence_index_version'"
        )
    shutil.rmtree(root)

    migrated=DatasetIndex(root,cache)
    migrated.all_records=lambda:(_ for _ in ()).throw(
        AssertionError("v2 migration reopened the library or scanned records")
    )
    service=EvidenceQueryService()

    assert migrated.metadata("schema_version")==str(DatasetIndex.SCHEMA_VERSION)
    assert service.query(migrated,(("blue hair",),),True)==(
        str(root/"sample.png"),
    )
    assert service.query(migrated,(("this is metadata prose.",),),True)==()


def test_damaged_persistent_evidence_index_falls_back_to_saved_records(tmp_path):
    root=tmp_path/"library"; root.mkdir(); index=DatasetIndex(root,tmp_path/"cache")
    image=root/"sample.png"; index.put(image,["blue hair"])
    with closing(index.connect()) as db,db:
        db.execute("DROP TABLE image_evidence_tags")
        db.execute("CREATE TABLE image_evidence_tags(broken TEXT)")

    assert EvidenceQueryService().query(index,(("blue hair",),),True)==(
        str(image),
    )
    repaired=DatasetIndex(root,tmp_path/"cache")
    repaired.all_records=lambda:(_ for _ in ()).throw(
        AssertionError("repaired index used the saved-record fallback")
    )
    assert EvidenceQueryService().query(
        repaired,(("blue hair",),),True,
    )==(str(image),)


def test_version_four_cache_is_rematerialized_for_ignore_aware_typed_evidence(
    tmp_path,
):
    root=tmp_path/"library"; root.mkdir(); cache=tmp_path/"cache"
    image=root/"legacy.png"; image.write_bytes(b"image")
    original=DatasetIndex(root,cache)
    original.put(image,["transparent object"])
    with closing(original.connect()) as db,db:
        db.execute(
            "UPDATE metadata SET value='4' WHERE key='schema_version'"
        )

    migrated=DatasetIndex(root,cache)

    assert migrated.metadata("schema_version")==str(DatasetIndex.SCHEMA_VERSION)
    assert migrated.all_records()==[]
    assert EvidenceQueryService().query(
        migrated,(("transparent object",),),True,
    )==()


def test_persistent_evidence_updates_share_the_dataset_transaction(tmp_path):
    root=tmp_path/"library"; root.mkdir(); index=DatasetIndex(root,tmp_path/"cache")
    image=root/"sample.png"; index.put(image,["blue hair"])
    original_token=index.evidence_snapshot_token()
    db=index.connect()
    try:
        index.put(image,["green hair"],db=db)
        before_commit=EvidenceQueryService()
        assert before_commit.query(index,(("blue hair",),),True)==(str(image),)
        assert before_commit.query(index,(("green hair",),),True)==()
        db.rollback()
    finally:
        db.close()

    service=EvidenceQueryService()
    assert index.evidence_snapshot_token()==original_token
    assert service.query(index,(("blue hair",),),True)==(str(image),)
    assert service.query(index,(("green hair",),),True)==()


def test_persistent_evidence_index_chunks_large_alias_groups(tmp_path):
    root=tmp_path/"library"; root.mkdir(); index=DatasetIndex(root,tmp_path/"cache")
    image=root/"sample.png"; index.put(image,["alias 999"])
    aliases=tuple(f"alias {number}" for number in range(1_200))

    assert EvidenceQueryService().query(index,(aliases,),True)==(str(image),)


def test_persistent_evidence_index_remains_cancellable_during_large_result(tmp_path):
    root=tmp_path/"library"; root.mkdir(); index=DatasetIndex(root,tmp_path/"cache")
    with closing(index.connect()) as db,db:
        for number in range(1_200):
            index.put(root/f"{number:04}.png",["blue hair"],db=db)
    checks=0

    def should_continue():
        nonlocal checks
        checks+=1
        return checks<3

    with pytest.raises(InterruptedError):
        EvidenceQueryService().query(
            index,(("blue hair",),),True,
            should_continue=should_continue,
        )


def test_persistent_evidence_index_queries_ten_thousand_offline_records(tmp_path):
    root=tmp_path/"shared-library"; root.mkdir(); cache=tmp_path/"local-cache"
    index=DatasetIndex(root,cache); db=index.connect()
    shared_tags=[f"common tag {number}" for number in range(16)]
    try:
        for number in range(10_000):
            index.put(
                root/f"{number:05}.png",
                [
                    "blue hair" if number%2==0 else "green hair",
                    "long hair",*shared_tags,
                ],
                db=db,
            )
        db.commit()
    finally:
        db.close()
    with closing(index.connect()) as db,db:
        db.execute("UPDATE metadata SET value='2' WHERE key='schema_version'")
        db.execute("DROP TABLE image_evidence_tags")
        db.execute("DELETE FROM metadata WHERE key='evidence_index_version'")
    shutil.rmtree(root)
    migration_started=time.perf_counter()
    restarted=DatasetIndex(root,cache)
    migration_elapsed=time.perf_counter()-migration_started
    restarted.all_records=lambda:(_ for _ in ()).throw(
        AssertionError("10,000-record restart query used the JSON scan fallback")
    )

    started=time.perf_counter()
    result=EvidenceQueryService().query(
        restarted,(("blue hair",),("long hair",)),True,
    )
    elapsed=time.perf_counter()-started

    assert len(result)==5_000
    assert migration_elapsed<5.0
    assert elapsed<1.0


def test_background_job_deduplicates_work_and_notifies_every_observer():
    manager=BackgroundJobManager(limits={"cpu":1})
    release=threading.Event()
    started=threading.Event()
    executions=[]

    def worker(job):
        executions.append(job.id)
        started.set()
        assert release.wait(2)
        return ("shared-result",)

    first=manager.submit("Evidence query",worker,key="evidence:shared")
    second=manager.submit("Evidence query",worker,key="evidence:shared")
    assert first.id==second.id
    assert started.wait(1)
    results=[]
    manager.observe(first.id,lambda job:results.append(("first",job.state,job.result)))
    manager.observe(second.id,lambda job:results.append(("second",job.state,job.result)))
    release.set()

    assert _wait_for(lambda:len(results)==2)
    assert sorted(results)==[
        ("first","complete",("shared-result",)),
        ("second","complete",("shared-result",)),
    ]
    assert len(executions)==1
    assert _wait_for(lambda:first.result is None)


def test_background_job_cancels_when_last_observer_detaches():
    manager=BackgroundJobManager(limits={"cpu":1})
    started=threading.Event()

    def worker(job):
        started.set()
        while job.checkpoint():
            time.sleep(0.005)
        raise InterruptedError

    job=manager.submit("Evidence query",worker,key="evidence:orphan")
    token=manager.observe(job.id,lambda _job:None)
    assert started.wait(1)
    assert manager.unobserve(job.id,token,cancel_if_orphaned=True)
    assert _wait_for(lambda:job.state=="cancelled")


def test_background_job_fresh_request_does_not_join_cancel_requested_work():
    manager=BackgroundJobManager(limits={"cpu":1})
    started=threading.Event(); release=threading.Event(); fresh_ran=threading.Event()

    def stale_worker(_job):
        started.set(); assert release.wait(2)
        return "stale"

    stale=manager.submit("Stale",stale_worker,key="shared:refresh")
    token=manager.observe(stale.id,lambda _job:None)
    assert started.wait(1)
    assert manager.unobserve(stale.id,token,cancel_if_orphaned=True)

    fresh=manager.submit(
        "Fresh",lambda _job:fresh_ran.set(),key="shared:refresh",
    )
    assert fresh.id!=stale.id
    assert fresh.state=="queued" and stale.cancel_requested

    release.set()
    assert _wait_for(
        lambda:stale.state=="cancelled" and fresh.state=="complete",
    )
    assert fresh_ran.is_set()


def test_background_job_shutdown_cancels_queued_and_running_work_and_rejects_new_work():
    manager=BackgroundJobManager(limits={"cpu":1})
    started=threading.Event()

    def running(job):
        started.set()
        while job.checkpoint():
            time.sleep(0.005)
        raise InterruptedError

    first=manager.submit("Running evidence",running,resource="cpu")
    second=manager.submit(
        "Queued evidence",
        lambda _job:(_ for _ in ()).throw(AssertionError("queued work ran")),
        resource="cpu",
    )
    assert started.wait(1)

    assert manager.shutdown(wait=True,timeout=2.0)
    assert _wait_for(lambda:first.state=="cancelled" and second.state=="cancelled")
    assert manager.active()==[] and manager.shutting_down
    with pytest.raises(RuntimeError,match="shutting down"):
        manager.submit("Too late",lambda _job:None)
    with pytest.raises(RuntimeError,match="shutting down"):
        manager.try_acquire("Too late externally")


def test_background_job_shutdown_wait_is_bounded_for_noncooperative_work():
    manager=BackgroundJobManager(limits={"cpu":1})
    started=threading.Event(); release=threading.Event()

    def worker(_job):
        started.set(); assert release.wait(2)

    job=manager.submit("Slow stop",worker)
    assert started.wait(1)

    began=time.monotonic()
    assert not manager.shutdown(wait=True,timeout=0.02)
    assert time.monotonic()-began<0.5
    release.set()
    assert _wait_for(lambda:job.state=="cancelled")


def test_background_job_shutdown_detaches_recoverable_observer_without_false_completion():
    manager=BackgroundJobManager(limits={"io":1})
    started=threading.Event(); release=threading.Event(); observed=[]

    def worker(_job):
        started.set()
        assert release.wait(2)
        return "transaction owns restart recovery"

    job,_token=manager.submit_observed(
        "Recoverable setup",worker,observed.append,
        resource="io",recover_on_shutdown=True,
    )
    assert started.wait(1)

    assert manager.shutdown(wait=False)
    release.set()
    assert _wait_for(lambda:job.state=="cancelled")
    assert observed==[]


def test_background_job_gpu_contention_is_serialized_while_cpu_work_continues():
    manager=BackgroundJobManager(limits={"cpu":1,"gpu":1})
    gpu_started=threading.Event(); release_gpu=threading.Event()
    second_gpu_started=threading.Event(); cpu_started=threading.Event()

    def first_gpu(_job):
        gpu_started.set(); assert release_gpu.wait(2)

    first=manager.submit("First GPU",first_gpu,resource="gpu",key="same-gpu")
    duplicate=manager.submit(
        "Duplicate GPU",lambda _job:None,resource="gpu",key="same-gpu",
    )
    second=manager.submit(
        "Second GPU",lambda _job:second_gpu_started.set(),
        resource="gpu",key="different-gpu",
    )
    cpu=manager.submit(
        "Independent CPU",lambda _job:cpu_started.set(),resource="cpu",
    )

    assert gpu_started.wait(1) and cpu_started.wait(1)
    assert duplicate is first and not second_gpu_started.is_set()
    release_gpu.set()
    assert _wait_for(lambda:second_gpu_started.is_set())
    assert _wait_for(lambda:all(
        job.state=="complete" for job in (first,second,cpu)
    ))


def test_background_job_request_storm_bounds_threads_and_terminal_history():
    manager=BackgroundJobManager(limits={"cpu":1},history_limit=12)
    started=threading.Event(); release=threading.Event()

    def blocker(_job):
        started.set(); assert release.wait(2)

    first=manager.submit("Blocker",blocker)
    assert started.wait(1)
    queued=[manager.submit(f"Queued {index}",lambda _job:None) for index in range(80)]

    assert len(manager._threads)==1
    assert len(manager._pending)==80
    release.set()
    assert _wait_for(lambda:all(job.state=="complete" for job in (first,*queued)))
    assert _wait_for(lambda:len(manager.jobs)<=12)
    assert manager._threads=={} and manager._pending=={}
    scheduler=manager.scheduler_snapshot()
    assert scheduler["maximum_threads"]==1
    assert scheduler["maximum_pending"]==80
    assert scheduler["terminal_history"]<=scheduler["history_limit"]==12


def test_background_job_priority_orders_waiting_work_after_active_job():
    manager=BackgroundJobManager(limits={"cpu":1})
    started=threading.Event(); release=threading.Event(); order=[]

    def blocker(_job):
        started.set(); assert release.wait(2)

    manager.submit("Blocker",blocker)
    assert started.wait(1)
    low=manager.submit("Maintenance",lambda _job:order.append("low"),priority=-10)
    high=manager.submit("Visible query",lambda _job:order.append("high"),priority=10)
    release.set()

    assert _wait_for(lambda:low.state==high.state=="complete")
    assert order==["high","low"]


def test_background_job_queued_orphan_is_cancelled_without_running():
    manager=BackgroundJobManager(limits={"cpu":1})
    started=threading.Event(); release=threading.Event(); executions=[]

    def blocker(_job):
        started.set(); assert release.wait(2)

    manager.submit("Blocker",blocker)
    assert started.wait(1)
    queued=manager.submit("Orphan",lambda _job:executions.append(True))
    token=manager.observe(queued.id,lambda _job:None)

    assert manager.unobserve(queued.id,token,cancel_if_orphaned=True)
    assert queued.state=="cancelled" and executions==[]
    release.set()


def test_background_job_queue_capacity_applies_backpressure():
    manager=BackgroundJobManager(limits={"cpu":1},queue_limit=2)
    started=threading.Event(); release=threading.Event()

    def blocker(_job):
        started.set(); assert release.wait(2)

    manager.submit("Blocker",blocker)
    assert started.wait(1)
    manager.submit("Queued one",lambda _job:None)
    manager.submit("Queued two",lambda _job:None)
    with pytest.raises(RuntimeError,match="queue is at capacity"):
        manager.submit("Rejected",lambda _job:None)
    release.set()


def test_qt_coordinated_call_shares_work_after_one_view_detaches(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.workers import CoordinatedCallTask

    app=QApplication.instance() or QApplication([])
    manager=BackgroundJobManager(limits={"cpu":1})
    release=threading.Event()
    started=threading.Event()
    executions=[]

    def worker(job):
        executions.append(job.id)
        started.set()
        assert release.wait(2)
        return ("shared-result",)

    first=CoordinatedCallTask(
        manager,"Evidence query",worker,key="evidence:qt-shared",
    )
    second=CoordinatedCallTask(
        manager,"Evidence query",worker,key="evidence:qt-shared",
    )
    first_results=[]; second_results=[]
    first.signals.complete.connect(first_results.append)
    second.signals.complete.connect(second_results.append)
    first.start(); assert started.wait(1); second.start()
    first.cancel(); release.set()

    assert _wait_for(
        lambda:(app.processEvents() is None) and bool(second_results),
    )
    assert first_results==[]
    assert second_results==[("shared-result",)]
    assert len(executions)==1
    assert _wait_for(lambda:manager.get(second.job_id).result is None)


def test_qt_coordinated_call_forwards_shared_progress_to_every_observer(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.workers import CoordinatedCallTask

    app=QApplication.instance() or QApplication([])
    manager=BackgroundJobManager(limits={"io":1})
    release=threading.Event(); started=threading.Event()

    def worker(job):
        started.set(); assert release.wait(2)
        job.update(3,10,"Scanning shared storage")
        return "ready"

    first=CoordinatedCallTask(
        manager,"Shared storage scan",worker,resource="io",key="shared-scan",
    )
    second=CoordinatedCallTask(
        manager,"Shared storage scan",worker,resource="io",key="shared-scan",
    )
    first_progress=[]; second_progress=[]; second_results=[]
    first.signals.progress.connect(
        lambda current,total,message:first_progress.append((current,total,message))
    )
    second.signals.progress.connect(
        lambda current,total,message:second_progress.append((current,total,message))
    )
    second.signals.complete.connect(second_results.append)
    first.start(); assert started.wait(1); second.start(); release.set()

    assert _wait_for(
        lambda:(app.processEvents() is None) and bool(second_results),
    )
    expected=[(3,10,"Scanning shared storage")]
    assert first_progress==expected
    assert second_progress==expected
    assert second_results==["ready"]
