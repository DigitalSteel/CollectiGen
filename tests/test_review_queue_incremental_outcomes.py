from __future__ import annotations

import json
from unittest.mock import Mock

import pytest

from core.review_queue import ReviewTaskDatabase
from core.image_questions import ImageQuestionService
from core.application_migrations import _load as load_application_migration_payload
from core.user_data_migration import _load as load_migration_payload


def _saved_question(tmp_path):
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=reviews.add_task(
        task_type="image_question",title="Synthetic image decision",
        source_key="synthetic:image:decision",
        details={"action":"assign_character","values":["character-id"]},
    )
    reviews.save()
    return reviews,task


def test_single_outcome_appends_without_rewriting_complete_queue(tmp_path):
    reviews,task=_saved_question(tmp_path)
    base_before=reviews.path.read_bytes()
    reviews.save=Mock(side_effect=AssertionError("full queue rewrite"))

    assert reviews.save_status(
        task.id,"resolved",resolution={"decision":"applied"},
    )

    saved=reviews.path.read_bytes()
    assert saved.startswith(base_before)
    assert len(saved)>len(base_before)
    reloaded=ReviewTaskDatabase(reviews.path)
    assert reloaded.tasks[task.id].status=="resolved"
    assert reloaded.tasks[task.id].details["resolution"]=={
        "decision":"applied",
    }


def test_full_queue_save_compacts_incremental_outcomes(tmp_path):
    reviews,task=_saved_question(tmp_path)
    reviews.save_status(task.id,"ignored",resolution={"decision":"dismissed"})
    assert len(reviews.path.read_text(encoding="utf-8").splitlines())==3

    reviews.save()

    assert len(reviews.path.read_text(encoding="utf-8").splitlines())==2
    reloaded=ReviewTaskDatabase(reviews.path)
    assert reloaded.tasks[task.id].status=="ignored"
    assert reloaded.tasks[task.id].details["resolution"]=={
        "decision":"dismissed",
    }


def test_bulk_outcomes_append_as_one_verified_write(tmp_path):
    reviews,first=_saved_question(tmp_path)
    second=reviews.add_task(
        task_type="new_tag",title="Synthetic tag",
        source_key="synthetic:tag:decision",
    )
    reviews.save()
    base_before=reviews.path.read_bytes()
    reviews.save=Mock(side_effect=AssertionError("full queue rewrite"))

    assert reviews.bulk_set_status((first.id,second.id),"ignored")==2

    saved=reviews.path.read_bytes()
    assert saved.startswith(base_before)
    assert len(saved.splitlines())==len(base_before.splitlines())+2
    reloaded=ReviewTaskDatabase(reviews.path)
    assert reloaded.tasks[first.id].status=="ignored"
    assert reloaded.tasks[second.id].status=="ignored"


def test_next_outcome_repairs_an_interrupted_final_append(tmp_path):
    reviews,first=_saved_question(tmp_path)
    second=reviews.add_task(
        task_type="new_tag",title="Second question",
        source_key="synthetic:second",
    )
    reviews.save()
    with reviews.path.open("ab") as handle:
        handle.write(b'{"event":"outcome","task_id":"interrupted')

    assert reviews.save_status(second.id,"resolved")

    reloaded=ReviewTaskDatabase(reviews.path)
    assert reloaded.tasks[first.id].status=="pending"
    assert reloaded.tasks[second.id].status=="resolved"
    assert reviews.path.read_bytes().endswith(b"\n")


def test_user_data_migration_reads_event_stream_with_truncated_tail(tmp_path):
    reviews=ReviewTaskDatabase(tmp_path/"tasks.json")
    task=reviews.add_task(
        task_type="image_question",title="Synthetic image decision",
        source_key="synthetic:image:decision",
        details={"action":"assign_character","values":["character-id"]},
    )
    reviews.save()
    reviews.save_status(task.id,"resolved",resolution={"decision":"applied"})
    with reviews.path.open("ab") as handle:
        handle.write(b'{"event":"outcome"')

    payload=load_migration_payload(reviews.path,{"tasks":[]})

    assert len(payload["tasks"])==1
    assert payload["tasks"][0]["status"]=="resolved"
    assert payload["tasks"][0]["details"]["resolution"]=={
        "decision":"applied",
    }
    application_payload=load_application_migration_payload(
        reviews.path,{"tasks":[]},
    )
    assert application_payload==payload


def test_failed_incremental_append_restores_in_memory_task(tmp_path,monkeypatch):
    reviews,task=_saved_question(tmp_path)
    before=task.to_dict()
    monkeypatch.setattr(
        reviews,"_append_outcome",Mock(side_effect=OSError("disk unavailable")),
    )

    with pytest.raises(OSError,match="disk unavailable"):
        reviews.save_status(
            task.id,"resolved",resolution={"decision":"applied"},
        )

    assert task.to_dict()==before


def test_legacy_snapshot_upgrades_on_first_changed_outcome(tmp_path):
    path=tmp_path/"reviews.json"
    legacy={
        "schema_version":1,
        "tasks":[{
            "id":"legacy-task","task_type":"image_question",
            "title":"Legacy question","status":"pending",
            "details":{"action":"assign_character"},
        }],
    }
    path.write_text(json.dumps(legacy),encoding="utf-8")
    reviews=ReviewTaskDatabase(path)

    reviews.save_status(
        "legacy-task","resolved",resolution={"decision":"applied"},
    )

    header=json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    assert header=={
        "schema_version":2,"format":"review_task_events",
    }
    assert ReviewTaskDatabase(path).tasks["legacy-task"].status=="resolved"
    manifests=list(
        (tmp_path/"backups"/"review-queue-format").glob("*/recovery.json")
    )
    assert len(manifests)==1
    recovery=json.loads(manifests[0].read_text(encoding="utf-8"))
    assert recovery["status"]=="complete"
    assert manifests[0].with_name(recovery["backup"]).read_bytes()==(
        json.dumps(legacy).encode("utf-8")
    )


def _saved_authority_question_service(tmp_path):
    return ImageQuestionService(
        tmp_path,inspect_metadata=False,
        cache_path=tmp_path/"question-cache.json",external_evidence=False,
    )


def test_saved_authority_refresh_retires_only_matching_pending_legacy_tasks(
    tmp_path,monkeypatch,
):
    image=tmp_path/"target.png"
    other=tmp_path/"other.png"
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    matching=[
        reviews.add_task(
            task_type="merge_suggestion",title=f"Legacy {index}",
            image_path=image,source_key=f"legacy:{index}",
        )
        for index in range(2)
    ]
    ignored=reviews.add_task(
        task_type="merge_suggestion",title="Already retired",image_path=image,
        source_key="legacy:ignored",
    )
    reviews.set_status(ignored.id,"ignored")
    untouched=reviews.add_task(
        task_type="merge_suggestion",title="Other image",image_path=other,
        source_key="legacy:other",
    )
    reviews.save()
    service=_saved_authority_question_service(tmp_path)
    monkeypatch.setattr(service,"questions_for",lambda *_args,**_kwargs:[])

    result=service.queue_for_images((image,),reviews,cause="Automation changed")

    reloaded=ReviewTaskDatabase(reviews.path)
    assert result["legacy_retired"]==2
    for task in matching:
        retired=reloaded.tasks[task.id]
        assert retired.status=="ignored"
        assert retired.details["resolution"]=={
            "outcome":"legacy_projection_retired",
            "reason":(
                "Training projection rules no longer create Image Knowledge "
                "cleanup questions."
            ),
            "cause":"Automation changed",
        }
    assert reloaded.tasks[ignored.id].status=="ignored"
    assert "resolution" not in reloaded.tasks[ignored.id].details
    assert reloaded.tasks[untouched.id].status=="pending"


def test_saved_authority_refresh_indexes_pending_legacy_tasks_once(
    tmp_path,monkeypatch,
):
    class CountingTaskMap(dict):
        def __init__(self):
            super().__init__()
            self.values_calls=0

        def values(self):
            self.values_calls+=1
            return super().values()

    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    for index in range(1_000):
        reviews.add_task(
            task_type="other",title=f"Unrelated {index}",
            source_key=f"other:{index}",
        )
    reviews.save()
    tracked=CountingTaskMap()
    reviews.tasks=tracked
    service=_saved_authority_question_service(tmp_path)
    monkeypatch.setattr(service,"questions_for",lambda *_args,**_kwargs:[])
    images=tuple(tmp_path/f"image-{index}.png" for index in range(250))

    result=service.queue_for_images(images,reviews)

    assert result["processed"]==len(images)
    assert tracked.values_calls==1
