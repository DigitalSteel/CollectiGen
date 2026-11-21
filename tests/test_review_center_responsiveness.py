from time import monotonic,sleep
from types import SimpleNamespace
from unittest.mock import Mock


class _Choice:
    def __init__(self,value):
        self.value=value

    def currentData(self):
        return self.value


class _Search:
    def __init__(self,value=""):
        self.value=value

    def text(self):
        return self.value


class _HoldingPool:
    def __init__(self):
        self.task=None

    def start(self,task):
        self.task=task


def _task(index,pattern_id="family"):
    return SimpleNamespace(
        id=f"task-{index}",status="pending",task_type="new_tag",
        details={
            "tag":f"synthetic tag {index}",
            "suggestion":{"pattern_id":pattern_id,"confidence":0.9},
        },
        priority="normal",title="",image_path="",updated_at="",
    )


def test_visible_review_queue_reuses_projection_until_inputs_change():
    from qt_app.review_page import ReviewCenterPage

    tasks={item.id:item for item in (_task(index) for index in range(20_000))}
    scope_checks=Mock(return_value=True)
    page=SimpleNamespace(
        tasks=SimpleNamespace(tasks=tasks),
        state=SimpleNamespace(dataset=SimpleNamespace(scope_library_ids=())),
        status_filter=_Choice("pending"),kind_filter=_Choice(None),
        health_filter=_Choice(""),queue_search=_Search(),
        _visible_task_cache_key=None,_visible_task_cache=(),
        _queue_source_token=Mock(return_value=(1,1,id(tasks),len(tasks))),
        _task_in_library_scope=scope_checks,
        friendly_title=ReviewCenterPage.friendly_title,
        friendly_type=ReviewCenterPage.friendly_type,
    )

    first=ReviewCenterPage.visible_tasks(page)
    second=ReviewCenterPage.visible_tasks(page)

    assert len(first)==len(second)==20_000
    assert scope_checks.call_count==20_000
    page.queue_search.value="tag 19999"
    assert len(ReviewCenterPage.visible_tasks(page))==1
    assert scope_checks.call_count==40_000


def test_related_review_family_index_is_built_once_per_queue_version():
    from qt_app.review_page import ReviewCenterPage

    items=[_task(index,"family" if index<10_000 else "other") for index in range(20_000)]
    tasks={item.id:item for item in items}; calls=[]
    page=SimpleNamespace(
        tasks=SimpleNamespace(tasks=tasks),
        _related_pattern_cache_key=None,_related_pattern_index={},
        _queue_source_token=Mock(return_value=(1,1,id(tasks),len(tasks))),
        current_suggestion_for=lambda task:task.details["suggestion"],
        _cached_related_pattern_id=lambda task:(calls.append(task.id) or task.details["suggestion"]["pattern_id"]),
    )

    first=ReviewCenterPage.related_pending(page,items[0])
    second=ReviewCenterPage.related_pending(page,items[1])

    assert len(first)==len(second)==9_999
    assert len(calls)==20_000


def test_single_tag_save_returns_before_registry_io():
    from qt_app.review_page import ReviewCenterPage

    task=_task(1); applied=[]; pool=_HoldingPool()

    class SlowService:
        def apply_decision(self,_request):
            applied.append(True); sleep(0.30)

    page=SimpleNamespace(
        selected_task=Mock(return_value=task),selected_outcome=Mock(return_value="new"),
        current_category_id="objects",category=object(),
        category_from_combo=Mock(return_value="objects"),
        current_suggestion_for=lambda item:item.details["suggestion"],
        set_scan_busy=Mock(return_value=True),_tag_decision_batch_service=Mock(return_value=SlowService()),
        _pending_alias_downstream=None,_scan_task=None,pool=pool,
        header=SimpleNamespace(set_status=Mock()),
        shared_decision_complete=Mock(),shared_decision_failed=Mock(),
    )

    started=monotonic()
    ReviewCenterPage.save_tag(page)
    elapsed=monotonic()-started

    assert elapsed<0.10
    assert applied==[]
    assert pool.task is page._scan_task
    assert "backup and read-back" in page.header.set_status.call_args.args[0]
