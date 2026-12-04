import json
import os
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core import (
    DEFAULTS_DIR,CategoryRegistry,CharacterDatabase,DiscoveryRegistry,ImageRecord,MergeRule,ReviewSafeBatchService,
    NewVocabularyItem,ReviewSafeBatchStaleError,ReviewSafeKnowledgeItem,
    ReviewTagDecisionBatchService,ReviewTagDecisionRequest,ReviewTask,ReviewTaskDatabase,
    TagDatabase,VocabularyIntakeService,review_tag_selection_fingerprint,
    TagMeaningDiscoveryService,TagMeaningEvidenceStore,
    review_safe_task_fingerprint,
)


def _service(tmp_path):
    return ReviewSafeBatchService(
        tmp_path/"tags.json",tmp_path/"discovered.json",tmp_path/"reviews.json",
        default_categories_path=DEFAULTS_DIR/"categories.json",
        user_categories_path=tmp_path/"categories.json",
        backup_root=tmp_path/"backups"/"review-safe",
        journal_path=tmp_path/"operation_journal.jsonl",
    )


def _cached_question(reviews,tag,index=0):
    return reviews.add_task(
        task_type="new_tag",title=f"Review {tag}",source_key=f"tag:{index}:{tag}",
        details={
            "tag":tag,"seen_count":index+1,
            "suggestion":{"confidence":.98,"category":"appearance","reason":"Exact saved evidence"},
        },
    )


def test_safe_fingerprint_ignores_only_transient_queue_annotations():
    task=ReviewTask(
        "synthetic_cleanup","merge_suggestion","Legacy projection",
        details={"rule_id":"cleanup"},
    )
    expected=review_safe_task_fingerprint(task)
    task.details["queue_health"]={"category":"meaningful","reason":"Needs a human decision"}
    task.details["related_rerank"]={"rank":3}
    assert review_safe_task_fingerprint(task)==expected
    task.details["rule_id"]="different_rule"
    assert review_safe_task_fingerprint(task)!=expected


def test_safe_batch_uses_cached_evidence_and_applies_verified_registry_transaction(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json"); discovery.observe("blue eyes"); discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json"); task=_cached_question(reviews,"blue eyes"); reviews.save()
    service=_service(tmp_path)

    preview=service.preview()
    assert preview.interpreted_names==("blue eyes",)
    assert preview.knowledge_question_count==1
    result=service.apply(preview)

    assert result.knowledge.find("blue eyes") is not None
    assert "blue eyes" not in result.discovery.items
    assert result.reviews.tasks[task.id].status=="resolved"
    assert result.reviews.tasks[task.id].details["resolution"]["scope"]=="exact_sdxl_tag"
    assert result.backup_directory and (result.backup_directory/"recovery.json").is_file()


def test_safe_batch_writes_suggested_parent_as_canonical_specificity(tmp_path):
    from core import ReviewSafeKnowledgeItem,review_safe_task_fingerprint
    from core.knowledge_relationships import SPECIFICITY
    from core.relationship_store import RelationshipStore

    knowledge=TagDatabase(tmp_path/"tags.json")
    parent=knowledge.add_known_tag("eyes",category="appearance")
    knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json")
    discovery.observe("blue eyes"); discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=_cached_question(reviews,"blue eyes")
    task.details["suggestion"]["parent_id"]=parent.id
    untouched=_cached_question(reviews,"green eyes",1)
    reviews.save()

    service=_service(tmp_path)
    selected=ReviewSafeKnowledgeItem(
        task.id,task.task_type,("blue eyes",),dict(task.details["suggestion"]),
        review_safe_task_fingerprint(task),
    )
    result=service.apply(service.preview_selected((selected,)))

    created=result.knowledge.find("blue eyes")
    assert created is not None
    assert created.parent_id is None
    assert created.implies==[]
    relationships=RelationshipStore(tmp_path/"relationships.json")
    specificity=[
        item for item in relationships.relationships.values()
        if item.kind==SPECIFICITY and item.source_endpoint.id==created.id
    ]
    assert len(specificity)==1
    assert specificity[0].target_endpoints[0].id==parent.id
    assert result.reviews.tasks[untouched.id].status=="pending"


def test_review_queue_reconciles_questions_already_recognized_by_encyclopedia(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    record=knowledge.add_known_tag("one piece (series)",category="character_source")
    record.aliases=["one piece"]
    knowledge.save()
    knowledge=TagDatabase(knowledge.path)
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    recognized=_cached_question(reviews,"one piece")
    acknowledged=reviews.add_task(
        task_type="new_tag",title="Review acknowledged meaning",
        source_key="acknowledged:one-piece",
        details={"tag":"one piece","acknowledged":True},
    )
    unrelated=_cached_question(reviews,"unreviewed series",1)
    title_only=reviews.add_task(
        task_type="unknown_tag",title="What does one piece mean?",
        source_key="title-only",
    )
    reviews.save()

    assert reviews.reconcile_known_tags(knowledge)==1
    reloaded=ReviewTaskDatabase(reviews.path)
    assert reloaded.tasks[recognized.id].status=="resolved"
    assert reloaded.tasks[recognized.id].details["resolution"]["scope"]=="exact_sdxl_tag"
    assert reloaded.tasks[recognized.id].details["resolution"]["stable_id"]==record.id
    assert reloaded.tasks[acknowledged.id].status=="pending"
    assert "resolution" not in reloaded.tasks[acknowledged.id].details
    assert reloaded.tasks[unrelated.id].status=="pending"
    assert reloaded.tasks[title_only.id].status=="pending"


def test_acknowledged_vocabulary_category_survives_review_suggestion_refresh_and_save(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.review_page as review_module

    categories_path=tmp_path/"categories.json"
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",categories_path)
    monkeypatch.setattr(review_module,"USER_DATA_DIR",tmp_path/"user")
    knowledge=TagDatabase(tmp_path/"tags.json")
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    discovery=DiscoveryRegistry(tmp_path/"discovered.json")
    item=NewVocabularyItem(
        "synthetic chosen category",4,suggested_category="expression",
        suggestion={"category":"expression","confidence":1.0,"reason":"User chose Expression"},
    )
    VocabularyIntakeService(
        knowledge,reviews,discovery,SimpleNamespace(),
    ).acknowledge((item,))

    knowledge=TagDatabase(knowledge.path)
    reviews=ReviewTaskDatabase(reviews.path)
    discovery=DiscoveryRegistry(discovery.path)
    registry=CategoryRegistry(DEFAULTS_DIR/"categories.json",categories_path)
    knowledge.apply_category_ordering(registry)
    task=reviews.find_by_source_key("new_tag:synthetic chosen category")
    assert task is not None and task.details["suggestion"]["category"]=="expression"
    assert knowledge.find(item.tag).category=="expression"

    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,dataset=SimpleNamespace(root=None,images=[]),settings=SimpleNamespace(),
        events=SimpleNamespace(subscribe=Mock(),publish=Mock()),begin_long_operation=Mock(return_value=(False,"Checking library")),
        finish_long_operation=Mock(),request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([])
    page=review_module.ReviewCenterPage(state)
    page.suggestions=SimpleNamespace(suggest=lambda _tag:SimpleNamespace(
        category="uncategorized",confidence=0.0,reason="Fresh automatic guess",concept_id=None,
        properties={},pattern_id="",generic_tag="",parent_id=None,
    ))
    page.show()
    try:
        page.show_tag(task); app.processEvents()
        assert page.category.currentData()=="expression"
        assert page.current_suggestion["category"]=="expression"
        assert task.details["suggestion"]["category"]=="expression"

        request=ReviewTagDecisionRequest(
            (task.id,),{task.id:review_tag_selection_fingerprint(task)},
            {task.id:dict(page.current_suggestion_for(task))},"keep",
            page.category_from_combo(page.category),"",
        )
        result=ReviewTagDecisionBatchService(
            knowledge.path,discovery.path,reviews.path,
            default_categories_path=DEFAULTS_DIR/"categories.json",
            user_categories_path=categories_path,
            backup_root=tmp_path/"backups",journal_path=tmp_path/"journal.jsonl",
            excluded_path=tmp_path/"excluded.txt",
        ).apply_decision(request)
        assert result.knowledge.find(item.tag).category=="expression"
        assert result.reviews.tasks[task.id].status=="resolved"
    finally:
        page.close(); app.processEvents()


def test_acknowledged_keep_completion_uses_scoped_vocabulary_refresh(monkeypatch):
    import qt_app.review_page as review_module

    state=SimpleNamespace(refresh_persistent_data=Mock())
    page=SimpleNamespace(
        _pending_alias_downstream=None,_pending_vocabulary_refresh=True,_scan_task=object(),
        set_scan_busy=Mock(),_accept_tag_decision_result=Mock(),_queue_health_counts=object(),
        state=state,data_changed=Mock(),_emit_changed=Mock(),refresh=Mock(),
        header=SimpleNamespace(set_status=Mock(),status=SimpleNamespace(setToolTip=Mock())),
        isVisible=lambda:False,
    )
    result=SimpleNamespace(
        task_count=1,tag_names=("synthetic chosen category",),related_pending_reranked=0,
        backup_directory="synthetic-backup",
    )

    review_module.ReviewCenterPage.shared_decision_complete(page,result)

    state.refresh_persistent_data.assert_called_once_with(
        vocabulary_names=("synthetic chosen category",),
    )
    page.data_changed.emit.assert_called_once_with()
    page._emit_changed.assert_not_called()
    assert page._pending_vocabulary_refresh is False


def test_non_vocabulary_completion_stays_broad_and_failed_completion_clears_scope(monkeypatch):
    import qt_app.review_page as review_module

    state=SimpleNamespace(refresh_persistent_data=Mock())
    page=SimpleNamespace(
        _pending_alias_downstream=None,_pending_vocabulary_refresh=False,_scan_task=object(),
        _pending_tag_choices=(),_restore_tag_choices=Mock(return_value=False),
        set_scan_busy=Mock(),_accept_tag_decision_result=Mock(),_queue_health_counts=object(),
        state=state,data_changed=Mock(),_emit_changed=Mock(),refresh=Mock(),
        header=SimpleNamespace(set_status=Mock(),status=SimpleNamespace(setToolTip=Mock())),
        isVisible=lambda:False,
    )
    result=SimpleNamespace(
        task_count=1,tag_names=("unacknowledged tag",),related_pending_reranked=0,
        backup_directory="synthetic-backup",
    )

    review_module.ReviewCenterPage.shared_decision_complete(page,result)

    state.refresh_persistent_data.assert_not_called()
    page._emit_changed.assert_called_once_with()

    page._pending_vocabulary_refresh=True
    page._reload_tag_decision_state=Mock(); page.refresh=Mock()
    failure_message=Mock()
    monkeypatch.setattr(review_module.QMessageBox,"critical",failure_message)
    review_module.ReviewCenterPage.shared_decision_failed(page,"synthetic failure")
    assert page._pending_vocabulary_refresh is False
    assert failure_message.call_args.args[1] == "Decision save needs review"
    assert "recovery record" in failure_message.call_args.args[2]
    assert "nothing changed" not in failure_message.call_args.args[2]
    assert "not confirmed" in page.header.set_status.call_args.args[0]
    review_module.ReviewCenterPage.shared_decision_failed(page,"Recovery needs attention",shared=True)
    assert failure_message.call_args.args[1] == "Shared decision save needs review"
    assert "Resolve a recovery warning" in failure_message.call_args.args[2]
    page._reload_tag_decision_state.side_effect=OSError("synthetic unreadable saved question")
    review_module.ReviewCenterPage.shared_decision_failed(page,"Recovery needs attention")
    assert "could not be reloaded" in failure_message.call_args.args[2]
    assert "synthetic unreadable saved question" in failure_message.call_args.args[2]
    assert "Resolve the recovery warning" in failure_message.call_args.args[2]


def test_safe_batch_reranks_only_related_pending_meaning_questions(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    for name in ("black widgetzz","white widgetzz","metal widgetzz"):
        knowledge.add_known_tag(name,category="objects")
    knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json")
    for name in ("paper widgetzz","blue widgetzz","blue unrelatedzz"):
        discovery.observe(name)
    discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    selected=_cached_question(reviews,"paper widgetzz",0)
    selected.details["suggestion"]["category"]="objects"
    related=_cached_question(reviews,"blue widgetzz",1)
    unrelated=_cached_question(reviews,"blue unrelatedzz",2)
    unrelated_before=unrelated.to_dict()
    reviews.save()
    service=_service(tmp_path)

    result=service.apply(service.preview_selected((ReviewSafeKnowledgeItem(
        selected.id,selected.task_type,("paper widgetzz",),
        dict(selected.details["suggestion"]),
        review_safe_task_fingerprint(selected),
    ),)))

    saved=ReviewTaskDatabase(reviews.path)
    assert result.related_pending_reranked==1
    assert saved.tasks[related.id].details["related_rerank"]["rank"]==1
    assert "4 of 4" in saved.tasks[related.id].details["suggestion"]["reason"]
    assert saved.tasks[unrelated.id].to_dict()==unrelated_before


def test_safe_batch_rejects_stale_preview_before_writes(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json"); discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json"); _cached_question(reviews,"blue eyes"); reviews.save()
    service=_service(tmp_path); preview=service.preview()
    reviews.add_task(task_type="other",title="Changed queue"); reviews.save()

    with pytest.raises(ReviewSafeBatchStaleError):
        service.apply(preview)
    assert TagDatabase(tmp_path/"tags.json").find("blue eyes") is None


def test_safe_batch_storage_failure_restores_knowledge_discovery_and_reviews(monkeypatch,tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json"); discovery.observe("blue eyes"); discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json"); task=_cached_question(reviews,"blue eyes"); reviews.save()
    originals={path:path.read_bytes() for path in (knowledge.path,discovery.path,reviews.path)}
    service=_service(tmp_path); preview=service.preview()
    monkeypatch.setattr(ReviewSafeBatchService,"_save_discovery",staticmethod(lambda _discovery:(_ for _ in ()).throw(OSError("synthetic storage failure"))))

    with pytest.raises(RuntimeError,match="were restored"):
        service.apply(preview)
    assert {path:path.read_bytes() for path in originals}==originals
    assert ReviewTaskDatabase(reviews.path).tasks[task.id].status=="pending"


def test_partial_pattern_group_uses_verified_transaction_and_keeps_remaining_question(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json")
    discovery.observe("blue eyes"); discovery.observe("green eyes"); discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=reviews.add_task(
        task_type="pattern_group",title="Review 2 related SDXL Tags",source_key="pattern:eyes",
        details={
            "tags":["blue eyes","green eyes"],
            "suggestion":{"category":"appearance","reason":"Reviewed exact family"},
        },
    )
    reviews.save(); service=_service(tmp_path)
    item=ReviewSafeKnowledgeItem(
        task.id,task.task_type,("blue eyes",),dict(task.details["suggestion"]),
        review_safe_task_fingerprint(task),("green eyes",),
    )

    result=service.apply(service.preview_selected((item,)))

    assert result.knowledge.find("blue eyes") is not None
    assert result.knowledge.find("green eyes") is None
    assert "blue eyes" not in result.discovery.items
    assert "green eyes" in result.discovery.items
    saved=result.reviews.tasks[task.id]
    assert saved.status=="pending"
    assert saved.title=="Review 1 related SDXL Tags"
    assert saved.details["tags"]==["green eyes"]
    assert "resolution" not in saved.details
    assert result.backup_directory and (result.backup_directory/"recovery.json").is_file()


def test_disable_cleanup_rule_and_questions_is_one_verified_transaction(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.merge_rules["cleanup"]=MergeRule(
        "cleanup",["shirt","blue shirt"],"blue shirt",require_review=True,
    )
    knowledge.save(); DiscoveryRegistry(tmp_path/"discovered.json").save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    affected=[
        reviews.add_task(
            task_type="merge_suggestion",title=f"Cleanup {index}",source_key=f"cleanup:{index}",
            details={"rule_id":"cleanup"},
        )
        for index in range(2)
    ]
    untouched=reviews.add_task(task_type="other",title="Keep pending",source_key="other")
    reviews.save(); service=_service(tmp_path)

    result=service.disable_merge_rule(
        "cleanup",{task.id:review_safe_task_fingerprint(task) for task in affected},
    )

    assert not result.knowledge.merge_rules["cleanup"].enabled
    assert all(result.reviews.tasks[task.id].status=="resolved" for task in affected)
    assert all(
        result.reviews.tasks[task.id].details["resolution"]=={
            "decision":"rule_disabled","rule_id":"cleanup",
        }
        for task in affected
    )
    assert result.reviews.tasks[untouched.id].status=="pending"
    assert result.backup_directory and (result.backup_directory/"recovery.json").is_file()


def test_disable_cleanup_rule_rejects_incomplete_current_question_scope(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.merge_rules["cleanup"]=MergeRule(
        "cleanup",["shirt","blue shirt"],"blue shirt",require_review=True,
    )
    knowledge.save(); DiscoveryRegistry(tmp_path/"discovered.json").save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    first=reviews.add_task(
        task_type="merge_suggestion",title="Cleanup first",source_key="cleanup:first",
        details={"rule_id":"cleanup"},
    )
    reviews.add_task(
        task_type="merge_suggestion",title="Cleanup second",source_key="cleanup:second",
        details={"rule_id":"cleanup"},
    )
    reviews.save(); originals={path:path.read_bytes() for path in (knowledge.path,reviews.path)}

    with pytest.raises(ReviewSafeBatchStaleError,match="questions changed"):
        _service(tmp_path).disable_merge_rule(
            "cleanup",{first.id:review_safe_task_fingerprint(first)},
        )

    assert {path:path.read_bytes() for path in originals}==originals


def test_disable_cleanup_rule_failure_restores_rule_and_questions(monkeypatch,tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.merge_rules["cleanup"]=MergeRule(
        "cleanup",["shirt","blue shirt"],"blue shirt",require_review=True,
    )
    knowledge.save(); DiscoveryRegistry(tmp_path/"discovered.json").save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=reviews.add_task(
        task_type="merge_suggestion",title="Cleanup",source_key="cleanup",
        details={"rule_id":"cleanup"},
    )
    reviews.save(); originals={path:path.read_bytes() for path in (knowledge.path,reviews.path)}
    service=_service(tmp_path)
    monkeypatch.setattr(
        ReviewSafeBatchService,"_verify_saved",
        staticmethod(lambda *_args:(_ for _ in ()).throw(OSError("synthetic read-back failure"))),
    )

    with pytest.raises(RuntimeError,match="were restored"):
        service.disable_merge_rule(
            "cleanup",{task.id:review_safe_task_fingerprint(task)},
        )

    assert {path:path.read_bytes() for path in originals}==originals
    assert TagDatabase(knowledge.path).merge_rules["cleanup"].enabled
    assert ReviewTaskDatabase(reviews.path).tasks[task.id].status=="pending"


def test_safe_batch_excludes_legacy_cleanup_and_preserves_image_data(tmp_path):
    image=tmp_path/"one.png"; image.write_bytes(b"synthetic image placeholder")
    record=ImageRecord(image); record.annotation.sdxl_tags=["shirt","blue shirt","solo"]; record.modified=True
    record.save(export_txt=True,force=True)
    original_sidecar=record.sidecar_path.read_bytes(); original_caption=record.caption_path.read_bytes()
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.merge_rules["safe_rule"]=MergeRule(
        "safe_rule",["shirt","blue shirt"],"blue shirt",require_review=False,
    )
    knowledge.save(); DiscoveryRegistry(tmp_path/"discovered.json").save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=reviews.add_task(
        task_type="merge_suggestion",title="Clean exact overlap",image_path=image,
        details={"rule_id":"safe_rule","location":"sdxl_tags"},
    )
    reviews.save(); service=_service(tmp_path); preview=service.preview()
    assert preview.merge_items==[]
    result=service.apply(preview)
    assert record.sidecar_path.read_bytes()==original_sidecar
    assert record.caption_path.read_bytes()==original_caption
    assert result.merge_result.images_changed==0
    assert result.reviews.tasks[task.id].status=="pending"


def test_legacy_projection_completion_retains_question_on_save_failure(monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from qt_app.review_page import ReviewCenterPage

    task=ReviewTask("legacy_question","merge_suggestion","Legacy projection")
    queue=Mock(); queue.save_status.side_effect=OSError("synthetic storage failure")
    page=SimpleNamespace(
        tasks=queue,_emit_review_changed=Mock(),refresh=Mock(),
        _remember_queue_status_failure=Mock(),_clear_queue_status_failure=Mock(),
    )
    errors=[]; notices=[]
    monkeypatch.setattr(QMessageBox,"critical",lambda _parent,title,message,*_args:errors.append((title,message)))
    monkeypatch.setattr(QMessageBox,"information",lambda _parent,title,message,*_args:notices.append((title,message)))
    resolution={"decision":"projection_only_reviewed"}

    assert not ReviewCenterPage._save_merge_resolution(page,task,resolution)
    assert "completion was not confirmed" in errors[0][1]
    assert "retry" in errors[0][1]
    page._remember_queue_status_failure.assert_called_once_with(task.id,"resolved")
    page._emit_review_changed.assert_not_called(); page.refresh.assert_not_called()

    queue.save_status.side_effect=None; queue.save_status.return_value=False
    assert not ReviewCenterPage._save_merge_resolution(page,task,resolution)
    assert "review its current state" in notices[0][1]
    page.refresh.assert_called_once_with(reload=True)
    page._emit_review_changed.assert_not_called()

    page.refresh.reset_mock(); queue.save_status.return_value=True
    assert ReviewCenterPage._save_merge_resolution(page,task,resolution)
    page._clear_queue_status_failure.assert_called_once_with(task_id=task.id,status="resolved")
    page._emit_review_changed.assert_called_once_with()
    page.refresh.assert_called_once_with(reload=False)


def test_queue_failure_notice_clears_only_after_its_own_verified_outcome():
    from qt_app.review_page import ReviewCenterPage

    status_bar=Mock()
    status_bar.currentMessage.return_value="Could not save Review status"
    pending=ReviewTask("question","other","Question")
    page=SimpleNamespace(
        _queue_status_failure=(pending.id,"resolved",status_bar.currentMessage()),
        tasks=SimpleNamespace(tasks={pending.id:pending}),
        window=lambda:SimpleNamespace(statusBar=lambda:status_bar),
    )
    ReviewCenterPage._clear_queue_status_failure(page,task_id="another",status="resolved")
    ReviewCenterPage._clear_queue_status_failure(page,reloaded=True)
    assert page._queue_status_failure is not None
    status_bar.clearMessage.assert_not_called()

    pending.status="resolved"
    ReviewCenterPage._clear_queue_status_failure(page,reloaded=True)
    status_bar.clearMessage.assert_called_once_with()
    assert page._queue_status_failure is None


@pytest.mark.parametrize(("decision","expected"),[
    ("projection_only_reviewed","Completed this legacy training-projection question"),
    ("complete_knowledge_retained","Rejected the concise projection suggestion"),
    ("no_longer_applicable","projection rule no longer applied"),
])
def test_legacy_projection_history_names_saved_outcome(decision,expected):
    from qt_app.review_page import ReviewCenterPage

    task=ReviewTask(
        "legacy_question","merge_suggestion","Legacy projection",status="resolved",
        details={"resolution":{"decision":decision,"rule_id":"legacy_rule"}},
    )
    page=SimpleNamespace(
        friendly_title=lambda _task:"Legacy projection",
        history=Mock(),history_edit_tag=Mock(),history_reopen=Mock(),
        suggestion=Mock(),editor=Mock(),history_editor=object(),
    )
    ReviewCenterPage.show_history(page,task)
    history=page.history.setPlainText.call_args.args[0]
    assert expected in history
    assert "legacy_rule" in history
    assert decision not in history
    page.history_reopen.setVisible.assert_called_once_with(True)


def test_safe_preview_scales_to_ten_thousand_cached_questions_without_recomputing(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    DiscoveryRegistry(tmp_path/"discovered.json").save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    for index in range(10_000):
        _cached_question(reviews,f"synthetic tag {index}",index)
    reviews.save(); service=_service(tmp_path)

    started=time.perf_counter(); preview=service.preview(); elapsed=time.perf_counter()-started
    assert len(preview.knowledge_items)==10_000
    assert elapsed<3.0


def test_review_center_has_one_honest_dismiss_action_and_blocks_safe_preview_during_other_work(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont,QFontDatabase
    from PySide6.QtWidgets import QApplication,QPushButton
    import qt_app.review_page as review_module
    from qt_app.components import BoundedSearchableComboBox

    monkeypatch.setattr(review_module,"USER_DATA_DIR",tmp_path/"user")
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.apply_category_ordering(CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json"))
    series=knowledge.add_known_tag("one piece (series)",category="character_source")
    series.aliases=["one piece"]
    knowledge.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    _cached_question(reviews,"blue eyes")
    recognized=_cached_question(reviews,"one piece",1)
    reviews.save()
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,dataset=SimpleNamespace(root=None,images=[]),settings=SimpleNamespace(),
        events=SimpleNamespace(publish=Mock()),begin_long_operation=Mock(return_value=(False,"Checking library")),
        finish_long_operation=Mock(),request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([]); page=review_module.ReviewCenterPage(state); page.show(); page.refresh(reload=True); app.processEvents()
    try:
        assert page.tasks.tasks[recognized.id].status=="resolved"
        assert page.questions.topLevelItemCount()==1
        assert page.header.status.text()=="1 pending knowledge question"
        assert "1 obsolete question cleared" in page.queue_freshness.text()
        assert "not images or errors" in page.queue_freshness.text()
        assert "one image may have several items" in page.queue_freshness.text()
        assert "later" not in page.outcomes
        dismiss=[button for button in page.tag_editor.findChildren(QPushButton) if button.text()==review_module.DISMISS_QUESTION_LABEL]
        assert len(dismiss)==1
        assert dismiss[0].accessibleDescription()
        assert all(button.accessibleDescription() for button in page.findChildren(QPushButton) if button.text()==review_module.DISMISS_QUESTION_LABEL)
        assert not any(button.text() in {"Set Aside","Decide Later","Set Aside for Later"} for button in page.findChildren(QPushButton))
        assert page.status_filter.itemText(1)=="Dismissed questions"
        assert page.conflict_button.text()=="Conflicts && Guided Checks…"
        assert page.conflict_button.accessibleName()=="Conflicts & Guided Checks"
        assert page.safe_button.text()=="Review Safe Tag Changes…"
        assert "character assignments" in page.safe_button.accessibleDescription()
        assert page.other_done.text()=="Complete Question"
        assert "only this question" in page.other_done.accessibleDescription()
        merge_complete=[
            button for button in page.merge_editor.findChildren(QPushButton)
            if button.text()=="Complete Question"
        ]
        assert len(merge_complete)==1
        assert "captions" in merge_complete[0].accessibleDescription()
        assert not any(button.text()=="Mark Reviewed" for button in page.findChildren(QPushButton))
        for combo in (page.category,page.group_category):
            assert isinstance(combo,BoundedSearchableComboBox)
            assert combo.maxVisibleItems()==12
            assert combo.completer().maxVisibleItems()==12
            assert combo.completer().filterMode()==Qt.MatchContains
            assert combo.lineEdit().placeholderText()=="Type any part of a category path…"
            assert combo.accessibleName()
        page.category.completer().setCompletionPrefix("pression")
        completions=page.category.completer().completionModel()
        matches={str(completions.index(row,0).data()) for row in range(completions.rowCount())}
        assert any(value.endswith("Expression") for value in matches)
        expression_index=page.category.findData("expression"); page.category.setCurrentIndex(expression_index)
        page.category.lineEdit().setText("not a real category"); page.category.lineEdit().editingFinished.emit()
        assert page.category.currentData()=="expression"

        page.pool=SimpleNamespace(start=Mock())
        page.confirm_confident()
        state.begin_long_operation.assert_called_once_with("review","Preparing safe Tag changes")
        page.pool.start.assert_not_called()
        capture_dir=os.environ.get("COLLECTIGEN_REVIEW_LABEL_CAPTURE_DIR")
        if capture_dir:
            from qt_app.theme import apply_theme
            font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
            for filename in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root/filename))>=0
            app.setFont(QFont("Segoe UI",10)); apply_theme(app,"dark",False)
            output=Path(capture_dir); output.mkdir(parents=True,exist_ok=True)
            page.resize(1920,1040)
            fallback=ReviewTask("synthetic_other","other","Inspect imported question",
                description="Check whether this question still needs attention.")
            page.decision_title.setText(fallback.title)
            page.show_other(fallback); app.processEvents()
            assert page.decision_splitter.widget(0).grab().save(
                str(output/"review_other_decision_component.png")
            )
            candidate=SimpleNamespace(
                before_tags=["shirt","blue shirt"],source_tags=["shirt","blue shirt"],
                target_tag="blue shirt",rule=SimpleNamespace(description="Keep the concise caption."),
                preview_tags=lambda:["blue shirt"],
            )
            monkeypatch.setattr(page,"_merge_candidate",lambda _task:(object(),candidate))
            merge=ReviewTask("synthetic_merge","merge_suggestion","Legacy projection",
                details={"location":"sdxl_tags"})
            page.decision_title.setText(merge.title)
            page.show_merge(merge); app.processEvents()
            assert page.decision_splitter.widget(0).grab().save(
                str(output/"review_legacy_decision_component.png")
            )
    finally:
        page.close(); app.processEvents()


def test_review_center_derived_question_requires_image_editor_and_rechecks_saved_authority(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QPushButton
    import qt_app.review_page as review_module

    monkeypatch.setattr(review_module,"USER_DATA_DIR",tmp_path/"user")
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=reviews.add_task(
        task_type="image_question",title="Review current conflict",
        image_path=tmp_path/"image.png",source_key="image_question:derived:test:conflict",
        details={
            "action":"review_in_editor","question":"Current rules disagree.",
            "source":"Current derived rules","confidence":1.0,
            "derived_cause":"Image Knowledge saved",
        },
    )
    reviews.save()
    coordinator=SimpleNamespace(request=Mock(return_value=object()))
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,dataset=SimpleNamespace(root=None,images=[]),settings=SimpleNamespace(),
        events=SimpleNamespace(publish=Mock()),derived_refresh=coordinator,
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([]); page=review_module.ReviewCenterPage(state); page.show(); app.processEvents()
    try:
        page._show_current_image=Mock()
        page._request_examples=Mock()
        page.refresh(reload=False); app.processEvents()
        assert page._show_current_image.call_count==1
        assert page._show_current_image.call_args.args[0].id==task.id
        assert page._request_examples.call_count==1
        assert page._request_examples.call_args.args[0][0].id==task.id

        page.show_image_question(task); app.processEvents()
        assert page.image_question_edit.isVisible()
        assert not page.image_question_apply.isVisible()
        assert not page.image_question_reject.isVisible()
        assert "Current because: Image Knowledge saved" in page.image_question_source.text()

        assert page.recheck_button.isVisible()
        assert not any(
            button.text()=="Queue Maintenance…"
            for button in page.findChildren(QPushButton)
        )
        assert page.questions.columnWidth(2)==120
        page.recheck_questions()
        coordinator.request.assert_called_once_with(None,cause="Review Center recheck requested")
        assert not page.recheck_button.isEnabled()
        assert page.recheck_button.text()=="Rechecking Questions…"
        assert not hasattr(page,"cleanup_scan_button")
        assert not hasattr(page,"scan_cleanup_suggestions")
        assert all(
            "scan" not in button.text().casefold()
            for button in page.findChildren(QPushButton)
        )
        assert "Legacy projection questions" in {
            page.kind_filter.itemText(index)
            for index in range(page.kind_filter.count())
        }
        assert page.cancel_review_button.text()=="Cancel Preview"
        assert "refresh them automatically" in page.recheck_button.accessibleDescription()

        page.tasks.load=Mock(
            side_effect=AssertionError("derived completion reloaded full queue"),
        )
        page.derived_review_changed({
            "state":"complete","cause":"Review Center recheck requested",
            "review_created":1,"review_refreshed":0,"review_retired":0,
        })
        assert page.recheck_button.isEnabled()
        assert page.recheck_button.text()=="Recheck Questions…"
        assert "1 new" in page.header.status.text()
        assert "No TXT, Metadata, image, or Image Knowledge file was written" in page.queue_freshness.toolTip()
        page.tasks.load.assert_not_called()

        page._scan_task=object(); page.recheck_button.setEnabled(False)
        page.derived_review_changed({"state":"complete","cause":"Automatic refresh"})
        assert not page.recheck_button.isEnabled()
    finally:
        page.close(); app.processEvents()


def test_empty_safe_tag_preview_explains_excluded_image_information(monkeypatch):
    import qt_app.review_page as review_module
    from core.review_safe_batch import ReviewSafeBatchPreview

    messages=[]
    monkeypatch.setattr(
        review_module.QMessageBox,"information",
        lambda _parent,title,message:messages.append((title,message)),
    )
    fake=SimpleNamespace(
        _scan_task=object(),set_scan_busy=Mock(),
        header=SimpleNamespace(set_status=Mock()),
    )

    review_module.ReviewCenterPage.safe_preview_complete(
        fake,ReviewSafeBatchPreview(),
    )

    assert messages and messages[0][0]=="No safe Tag changes available"
    assert "character assignments" in messages[0][1]
    assert "shown at 99%" in messages[0][1]
    assert "not evaluated by this batch" in messages[0][1]


def test_knowledge_discovery_route_opens_only_meaningful_local_questions(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.review_page as review_module

    monkeypatch.setattr(review_module,"USER_DATA_DIR",tmp_path/"user")
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    question=_cached_question(reviews,"blue eyes")
    reviews.add_task(
        task_type="image_question",title="Review image evidence",
        source_key="image:unrelated",
        details={"queue_health":{"category":"meaningful"}},
    )
    reviews.add_task(
        task_type="new_tag",title="Caption fragment",source_key="tag:noise",
        details={
            "tag":"this is a long sentence fragment from caption text",
            "queue_health":{"category":"caption_fragment"},
        },
    )
    reviews.save()
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,
        dataset=SimpleNamespace(root=None,images=[]),settings=SimpleNamespace(),
        events=SimpleNamespace(publish=Mock()),
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([])
    page=review_module.ReviewCenterPage(state)
    try:
        page.status_filter.setCurrentIndex(page.status_filter.findData("resolved"))
        page.queue_search.setText("unrelated")

        assert page.open_function(
            "review.knowledge.discovery",{"origin":"tag_encyclopedia"},
        )

        assert page.status_filter.currentData()=="pending"
        assert page.kind_filter.currentText()=="SDXL Tags and meanings"
        assert page.health_filter.currentData()=="meaningful"
        assert page.queue_search.text()==""
        assert [task.id for task in page.visible_tasks()]==[question.id]
        assert "saved local evidence only" in page.queue_freshness.text()
        assert "online provider" in page.queue_freshness.text()
    finally:
        page.close(); app.processEvents()


def test_review_center_refreshes_visible_evidence_after_image_editor_save(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import EventBus
    import qt_app.review_page as review_module

    monkeypatch.setattr(review_module,"USER_DATA_DIR",tmp_path/"user")
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"image.png"
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=reviews.add_task(
        task_type="image_question",title="Assign character",
        image_path=image,source_key="image_question:refresh-after-editor",
        details={
            "action":"assign_character","question":"Assign this character?",
            "source":"Saved Image Knowledge","confidence":.99,
            "values":["example_character"],
        },
    )
    reviews.save(); events=EventBus()
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,
        dataset=SimpleNamespace(root=None,images=[],index=None),
        settings=SimpleNamespace(),events=events,
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([])
    page=review_module.ReviewCenterPage(state); page.show(); app.processEvents()
    try:
        page._cancel_example_request()
        page.gallery_status.invalidate=Mock(); page.gallery_status.request=Mock()
        page.context_gallery.visible_paths=Mock(
            return_value=(str(image),str(tmp_path/"other.png")),
        )
        page._request_examples=Mock()
        page._example_generation=7; page._example_key=("cached",)

        events.publish(
            "image_data_changed",image=str(image),source="universal_editor",
            evidence_changed=True,
        )
        app.processEvents()

        page.gallery_status.invalidate.assert_called_once_with((str(image),))
        page.gallery_status.request.assert_called_once_with((str(image),))
        assert page._example_generation==8 and page._example_key==()
        selected=page._request_examples.call_args.args[0]
        assert [value.id for value in selected]==[task.id]
        assert page.current_task_id==task.id
    finally:
        page.close(); app.processEvents()


def test_image_question_apply_does_not_reload_unrelated_system_knowledge(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.review_page as review_module

    monkeypatch.setattr(review_module,"USER_DATA_DIR",tmp_path/"user")
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"anna.png"; image.write_bytes(b"synthetic")
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=reviews.add_task(
        task_type="image_question",title="Assign character: Anna",
        image_path=image,source_key="image_question:anna",
        details={
            "action":"assign_character","question":"Assign Anna?",
            "source":"Known identity Tag","confidence":.99,
            "values":["anna_frozen","anna (frozen)","frozen"],
        },
    )
    reviews.save(); events=SimpleNamespace(publish=Mock())
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,
        dataset=SimpleNamespace(root=None,images=[],index=None),
        settings=SimpleNamespace(),events=events,
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([])
    page=review_module.ReviewCenterPage(state); page.show(); app.processEvents()
    try:
        page._image_ready_for_write=Mock(return_value=True)
        monkeypatch.setattr(
            review_module.ImageQuestionService,"apply",Mock(return_value=True),
        )
        queued=[]
        page.pool=SimpleNamespace(
            start=lambda worker:queued.append(worker),tryTake=Mock(),
        )
        page.refresh=Mock()

        page.apply_image_question()

        assert reviews.tasks[task.id].status=="pending"
        assert len(queued)==1
        queued.pop().run(); app.processEvents()
        assert reviews.tasks[task.id].status=="resolved"
        published=[call.args[0] for call in events.publish.call_args_list]
        assert published==["reviews_changed","image_data_changed"]
        page.refresh.assert_called_once_with(reload=False)
    finally:
        page.close(); app.processEvents()


def test_image_question_places_current_image_beside_decision_and_other_matches_below(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtGui import QImage as QtImage
    from PySide6.QtWidgets import QApplication,QBoxLayout
    from core import EvidenceQueryResult
    import qt_app.review_page as review_module

    monkeypatch.setattr(review_module,"USER_DATA_DIR",tmp_path/"user")
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    current=tmp_path/"current.png"; related_a=tmp_path/"related-a.png"; related_b=tmp_path/"related-b.png"
    for path in (current,related_a,related_b):path.write_bytes(b"synthetic image")
    knowledge=TagDatabase(tmp_path/"tags.json")
    identity=knowledge.add_known_tag(
        "2b (nier:automata)",category="character_identity",
        concept_id="2b_nier_automata",
    )
    knowledge.save(); reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=reviews.add_task(
        task_type="image_question",title="Assign character: 2b (nier:automata)",
        image_path=current,source_key="image_question:derived:current:character",
        details={
            "action":"assign_character","question":"Assign 2B?",
            "source":"Known identity Tag","confidence":.99,
            "values":[identity.id,identity.display,"nier:automata"],
        },
    )
    reviews.save()
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,
        dataset=SimpleNamespace(root=None,images=[],index=None),
        settings=SimpleNamespace(),events=SimpleNamespace(publish=Mock()),
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([])
    page=review_module.ReviewCenterPage(state); page.resize(1920,1080); page.show(); app.processEvents()
    try:
        queued=[]; loaded=[]
        page._cancel_current_image_request()
        page.pool=SimpleNamespace(start=lambda worker:queued.append(worker))
        def load_image(path):
            loaded.append(path)
            return QtImage(16,16,QtImage.Format_RGB32)
        monkeypatch.setattr(review_module,"QImage",load_image)

        page._show_current_image(task); app.processEvents()
        assert page.current_image_panel.isVisible()
        assert page.decision_splitter.indexOf(page.current_image_panel)==1
        assert page.current_image_path==str(current)
        assert loaded==[]
        assert page.current_image_preview.path is None
        assert page.current_image_preview.viewer.image_label.text()=="Loading preview…"
        queued.pop(0).run(); app.processEvents()
        assert loaded==[str(current)]
        assert page.current_image_preview.path==current
        assert page.current_image_name.text()==current.name
        assert page.current_image_edit.text()=="Edit Image Data…"
        page.decision_splitter.setSizes((1800,280)); app.processEvents()
        assert page.current_image_panel.width()<=300
        controls=page.current_image_preview.layout().itemAt(1).layout()
        assert controls.direction()==QBoxLayout.TopToBottom
        page.current_image_preview.reveal_button.show(); app.processEvents()
        reveal=page.current_image_preview.reveal_button.geometry()
        edit=page.current_image_edit.geometry()
        from PySide6.QtCore import QPoint,QRect
        reveal_in_page=page.current_image_preview.reveal_button.mapTo(page,QPoint(0,0))
        edit_in_page=page.current_image_edit.mapTo(page,QPoint(0,0))
        assert not QRect(reveal_in_page,reveal.size()).intersects(
            QRect(edit_in_page,edit.size())
        )
        screenshot=page.grab(QRect(0,0,1920,1080))
        screenshot_path=tmp_path/"review-current-image-actions-1080p.png"
        assert screenshot.size().width()==1920 and screenshot.size().height()==1080
        assert screenshot.save(str(screenshot_path)) and screenshot_path.is_file()

        next_task=SimpleNamespace(image_path=related_a)
        page._show_current_image(task)
        stale=queued.pop(0)
        page._show_current_image(next_task)
        current_worker=queued.pop(0)
        stale.run(); app.processEvents()
        assert page.current_image_preview.path is None
        assert page.current_image_path==str(related_a)
        current_worker.run(); app.processEvents()
        assert page.current_image_preview.path==related_a

        subjects=page._evidence_subjects((task,))
        assert subjects and subjects[0][0]==identity.display
        group=subjects[0][1]
        indexed=EvidenceQueryResult(
            (str(current),str(related_a),str(related_b)),
            {
                str(current):(group,),str(related_a):(group,),
                str(related_b):(group,),
            },
        )
        result=page._compose_example_result(subjects,indexed,(str(current),))
        assert result.paths==(related_a,related_b)
        page._example_generation=1; page._example_key=("empty",)
        page._examples_ready(
            SimpleNamespace(paths=(),coverage={},unavailable_count=0),1,("empty",),1,
        )
        assert page.context_gallery.context_label.text()=="Related images"
        assert not page.context_gallery.status.isVisible()
        assert not page.examples_help.isVisible()
        empty=page.context_gallery.card_grid._empty_widget
        assert empty is not None and "No matching images" in empty.message_label.text()
    finally:
        page.close(); app.processEvents()


def test_image_question_evidence_deduplicates_identity_id_and_display(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.review_page as review_module

    monkeypatch.setattr(review_module,"USER_DATA_DIR",tmp_path/"user")
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    knowledge=TagDatabase(tmp_path/"tags.json")
    identity=knowledge.add_known_tag(
        "akali",category="character_identity",concept_id="akali",
    )
    knowledge.save(); reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,
        dataset=SimpleNamespace(root=None,images=[],index=None),
        settings=SimpleNamespace(),events=SimpleNamespace(publish=Mock()),
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([])
    page=review_module.ReviewCenterPage(state)
    try:
        assert page._image_question_value_labels({
            "values":[identity.id,"akali","league of legends"],
        })==("akali","league of legends")
    finally:
        page.close(); app.processEvents()


def test_attributed_meaning_question_has_side_by_side_review_and_verified_apply(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.review_page as review_module

    user=tmp_path/"user"; user.mkdir()
    evidence_path=user/"tag_meaning_evidence.json"
    monkeypatch.setattr(review_module,"USER_DATA_DIR",user)
    monkeypatch.setattr(review_module,"TAG_MEANING_EVIDENCE_PATH",evidence_path)
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json")
    knowledge=TagDatabase(tmp_path/"tags.json")
    record=knowledge.add_known_tag("blue flame",category="effects")
    knowledge.apply_category_ordering(categories); knowledge.save()
    evidence_path.write_text(json.dumps({
        "schema_version":1,
        "observations":[
            {
                "id":"wiki-a","tag_id":record.id,
                "definition":"A flame whose visible fire is predominantly blue.",
                "community_guidance":"Use for blue fire, not blue lighting alone.",
                "source_kind":"imported_attributed","source_label":"Example Wiki",
                "source_url":"https://example.invalid/wiki/blue-flame",
                "source_version":"2026-08","retrieved_at":"2026-08-25T12:00:00+00:00",
                "freshness":"current","confidence":.9,
            },
            {
                "id":"cache-b","tag_id":record.id,
                "definition":"A stylized fire effect rendered with an explicitly blue body.",
                "community_guidance":"Apply only when the flame itself is visibly blue.",
                "source_kind":"cached_src_01","source_label":"Explicit cached lookup",
                "source_page_id":"model-version-42","source_version":"42",
                "retrieved_at":"2026-08-20T12:00:00+00:00",
                "freshness":"stale","confidence":.7,
            },
        ],
    }),encoding="utf-8")
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    discovery=TagMeaningDiscoveryService(
        knowledge,TagMeaningEvidenceStore(evidence_path),
    )
    queued=discovery.queue(discovery.discover(),reviews)
    task=reviews.tasks[queued.task_ids[0]]
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,
        dataset=SimpleNamespace(root=None,images=[]),settings=SimpleNamespace(),
        events=SimpleNamespace(publish=Mock()),
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([])
    page=review_module.ReviewCenterPage(state); page.resize(1920,1080); page.show(); app.processEvents()
    try:
        assert page.open_function(
            "review.knowledge.discovery",{"select_id":task.id},
        )
        app.processEvents()
        assert page.editor.currentWidget() is page.meaning_editor
        assert page.meaning_variant.count()==2
        assert "current" in page.meaning_variant.itemText(0)
        assert "stale" in page.meaning_variant.itemText(1)
        assert "Retrieved:" in page.meaning_sources.toPlainText()
        assert page.meaning_accept.accessibleDescription()
        assert page.meaning_reject.accessibleDescription()
        accept_bottom=page.meaning_accept.mapTo(
            page,page.meaning_accept.rect().bottomLeft(),
        ).y()
        assert accept_bottom<=page.height()

        chosen=str(page.meaning_variant.currentData())
        proposed=next(
            item["summary"] for item in task.details["variants"]
            if item["fingerprint"]==chosen
        )
        page.apply_meaning_decision("accepted"); app.processEvents()

        saved=TagDatabase(knowledge.path).tags[record.id]
        assert chosen and saved.notes==proposed
        assert any(
            item.get("action")=="reviewed_meaning_usage"
            for item in saved.provenance
        )
        assert ReviewTaskDatabase(reviews.path).tasks[task.id].status=="resolved"
        assert "image data unchanged" in page.header.status.text()
    finally:
        page.close(); app.processEvents()


def test_broader_tag_question_has_dedicated_1080p_review_and_verified_apply(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.review_page as review_module
    from core import FoundationKnowledge,PatternRegistry,SuggestionEngine
    from core.tag_broader_discovery import TagBroaderDiscoveryService
    from core.tag_semantic_relationships import TagSemanticRelationshipService

    defaults=tmp_path/"defaults"; user=tmp_path/"user"; user.mkdir()
    defaults.mkdir()
    (defaults/"categories.json").write_text(json.dumps({
        "schema_version":2,"categories":[
            {"id":"scene","name":"Scene"},
            {"id":"lighting","name":"Lighting","parent_id":"scene"},
        ],
    }),encoding="utf-8")
    (defaults/"patterns.json").write_text(json.dumps({
        "schema_version":1,"patterns":[{
            "id":"common_lighting","name":"Common lighting vocabulary",
            "regex":"backlighting","category":"lighting",
            "confidence":.98,"concept_id":"light",
        }],
    }),encoding="utf-8")
    (defaults/"concepts.json").write_text(json.dumps({
        "schema_version":1,"concepts":[{
            "id":"light","display":"light","category":"lighting",
            "allowed_modifiers":[],
        }],
    }),encoding="utf-8")
    (defaults/"modifiers.json").write_text(json.dumps({
        "schema_version":1,"groups":{},"group_priorities":{},
    }),encoding="utf-8")
    (defaults/"relationships.json").write_text(json.dumps({
        "schema_version":1,"relationships":[],
    }),encoding="utf-8")
    monkeypatch.setattr(review_module,"DEFAULTS_DIR",defaults)
    monkeypatch.setattr(review_module,"USER_DATA_DIR",user)
    monkeypatch.setattr(review_module,"TAG_MEANING_EVIDENCE_PATH",user/"tag_meaning_evidence.json")
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",user/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",user/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",user/"categories.json")
    categories=CategoryRegistry(defaults/"categories.json",user/"categories.json")
    knowledge=TagDatabase(user/"tags.json")
    target=knowledge.add_known_tag("light",category="lighting")
    source=knowledge.add_known_tag("backlighting",category="lighting")
    knowledge.apply_category_ordering(categories); knowledge.save()
    patterns=PatternRegistry(defaults/"patterns.json",user/"patterns.json")
    engine=SuggestionEngine(
        FoundationKnowledge(defaults/"modifiers.json",defaults/"concepts.json"),
        patterns,knowledge,
    )
    reviews=ReviewTaskDatabase(user/"tasks.json")
    discovery=TagBroaderDiscoveryService(
        knowledge,categories,engine,
        default_relationship_path=defaults/"relationships.json",
        user_relationship_path=user/"relationships.json",
    )
    queued=discovery.queue(discovery.discover(),reviews)
    task=reviews.tasks[queued.task_ids[0]]
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,
        dataset=SimpleNamespace(root=None,images=[]),settings=SimpleNamespace(),
        events=SimpleNamespace(publish=Mock()),
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([])
    page=review_module.ReviewCenterPage(state); page.resize(1920,1080); page.show(); app.processEvents()
    try:
        assert page.open_function(
            "review.knowledge.discovery",{"select_id":task.id},
        )
        app.processEvents()
        assert page.editor.currentWidget() is page.broader_editor
        assert page.broader_proposed.text()=="backlighting → light"
        assert page.broader_source_category.text()=="Scene → Lighting"
        assert "Common lighting vocabulary" in page.broader_evidence.toPlainText()
        assert "98%" in page.broader_evidence.toPlainText()
        assert page.broader_accept.accessibleDescription()
        assert page.broader_reject.accessibleDescription()
        accept_bottom=page.broader_accept.mapTo(
            page,page.broader_accept.rect().bottomLeft(),
        ).y()
        assert accept_bottom<=page.height()

        page.apply_broader_decision("accepted"); app.processEvents()

        saved=TagDatabase(knowledge.path)
        semantic=TagSemanticRelationshipService(
            saved,default_path=defaults/"relationships.json",
            user_path=user/"relationships.json",
        )
        assert semantic.effective_for_tag(source.id).parent_id==target.id
        assert ReviewTaskDatabase(reviews.path).tasks[task.id].status=="resolved"
        assert "image data unchanged" in page.header.status.text()
    finally:
        page.close(); app.processEvents()


@pytest.mark.parametrize(("boundary","expected_title","expected_text"),(
    (
        "category_change_required","Save Category and Broader Tag",
        "Other to Scene → Lighting",
    ),
    (
        "broader_target_outside_category_path",
        "Save Cross-Category Broader Tag","outside the source path",
    ),
))
def test_held_broader_tag_accept_requires_exact_impact_confirmation(
    monkeypatch,boundary,expected_title,expected_text,
):
    from core.tag_broader_discovery import TAG_BROADER_PROPOSAL_TASK_TYPE
    import qt_app.review_page as review_module

    task=SimpleNamespace(
        id="held-broader",task_type=TAG_BROADER_PROPOSAL_TASK_TYPE,
        details={
            "tag":"backlighting","target":"light",
            "category_path":"Other",
            "proposed_category_path":"Scene → Lighting",
            "target_category_path":"Other",
            "review_boundary":boundary,
        },
    )
    questions=[]
    monkeypatch.setattr(
        review_module.QMessageBox,"question",
        lambda *args:(questions.append(args),review_module.QMessageBox.No)[1],
    )
    page=SimpleNamespace(
        selected_task=lambda:task,
        broader_reviews=SimpleNamespace(decide=Mock()),
    )

    review_module.ReviewCenterPage.apply_broader_decision(page,"accepted")

    assert page.broader_reviews.decide.call_count==0
    assert questions[0][1]==expected_title
    assert expected_text in questions[0][2]
    assert "Image Knowledge" in questions[0][2]


def test_character_collection_question_has_dedicated_review_and_1080p_state(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.review_page as review_module

    monkeypatch.setattr(review_module,"USER_DATA_DIR",tmp_path/"user")
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json")
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("Example Hero",category="character_identity")
    knowledge.add_known_tag("blue eyes",category="appearance_eyes")
    knowledge.apply_category_ordering(categories); knowledge.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=reviews.add_task(
        task_type="collection_member",title="Add blue eyes to Example Hero?",
        image_path=tmp_path/"one.png",source_key="km03.collection_member:character:hero:blue_eyes",
        details={
            "owner_kind":"character","owner_id":"hero","owner_label":"Example Hero",
            "representative_tag_id":"example_hero","representative_tag":"Example Hero",
            "target_tag_id":"blue_eyes","target_tag":"blue eyes",
            "target_category_id":"appearance_eyes",
            "target_category_path":"Appearance → Face → Eyes",
            "collection_field":"sdxl_tags","observation_count":8,"sample_count":10,
            "rate":.8,"baseline_count":20,"baseline_sample_count":100,
            "baseline_rate":.2,"lift":4.0,"confidence":.49,"rank":1,
            "source_scope":["library-a"],
            "example_paths":[str(tmp_path/"one.png"),str(tmp_path/"two.png")],
            "queue_health":{"category":"meaningful"},
        },
    ); reviews.save()
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,
        dataset=SimpleNamespace(
            root=None,images=[],scope_library_ids=("library-a",),
            index=SimpleNamespace(evidence_snapshot_token=lambda:("index",1)),
        ),
        settings=SimpleNamespace(),events=SimpleNamespace(publish=Mock()),
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([])
    page=review_module.ReviewCenterPage(state); page.resize(1920,1080); page.show(); app.processEvents()
    try:
        page._show_collection_questions(task.id); app.processEvents()
        assert page.kind_filter.currentText()=="Character collections"
        assert page.editor.currentWidget() is page.collection_editor
        assert "Character: Example Hero" in page.collection_owner.text()
        assert "blue eyes" in page.collection_target.text()
        assert "8 of 10" in page.collection_metrics.text()
        assert "4.00×" in page.collection_metrics.text()
        assert "Image Knowledge" in page.collection_effect.text()
        assert page._example_paths(task)==[
            str(tmp_path/"one.png"),str(tmp_path/"two.png"),
        ]
        assert page.collection_accept.isVisible()
        assert page.collection_reject.isVisible()
        assert page.collection_accept.accessibleDescription()
        assert page.collection_reject.accessibleDescription()
        accept_bottom=page.collection_accept.mapTo(page,page.collection_accept.rect().bottomLeft()).y()
        assert accept_bottom<=page.height()

        page.discover_character_collections=Mock()
        assert page.open_function(
            "review.character_collections.discover",{"origin":"knowledge_discovery"},
        )
        page.discover_character_collections.assert_called_once_with()
    finally:
        page.close(); app.processEvents()


def test_character_source_questions_have_separate_review_and_1080p_state(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.review_page as review_module

    user=tmp_path/"user"
    monkeypatch.setattr(review_module,"USER_DATA_DIR",user)
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",user/"categories.json")
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",user/"categories.json")
    knowledge=TagDatabase(user/"tags.json")
    hero_tag=knowledge.add_known_tag("Example Hero",category="character_identity")
    source_tag=knowledge.add_known_tag("Example Series",category="copyright_series")
    knowledge.apply_category_ordering(categories); knowledge.save()
    characters=CharacterDatabase(user)
    source=characters.add_series(
        "Example Series",knowledge_tag={
            "tag_id":source_tag.id,"status":"reviewed","basis":"test",
        },
    )
    hero=characters.add_character(
        "Example Hero",identity_type="original",knowledge_tag={
            "tag_id":hero_tag.id,"status":"reviewed","basis":"test",
        },
    )
    reviews=ReviewTaskDatabase(user/"reviews.json")
    common={
        "character_id":hero.id,"character_label":"Example Hero",
        "character_tag_id":hero_tag.id,"character_tag":"Example Hero",
        "source_id":source.id,"source_label":"Example Series",
        "source_tag_id":source_tag.id,"source_tag":"Example Series",
        "current_source_id":"","current_source_label":"",
        "observation_count":3,"source_scope":["library-a"],
        "example_paths":[str(tmp_path/"one.png")],
        "evidence_snapshot_token":["index",1],
        "queue_health":{"category":"meaningful"},
    }
    link=reviews.add_task(
        task_type="character_source_link",title="Link Example Hero to Example Series?",
        source_key=f"km03.character_source:link:{hero.id}:{source.id}",
        details={**common,"source_action":"link","alias":""},
    )
    alias=reviews.add_task(
        task_type="character_source_alias",title="Add the source-qualified Other Name?",
        source_key=f"km03.character_source:alias:{hero.id}:{source.id}",
        details={
            **common,"source_action":"alias",
            "alias":"Example Hero from Example Series",
        },
    )
    reviews.save()
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,
        dataset=SimpleNamespace(
            root=None,images=[],scope_library_ids=("library-a",),
            index=SimpleNamespace(evidence_snapshot_token=lambda:("index",1)),
            profile=lambda library_id:SimpleNamespace(name="Named Library"),
        ),
        settings=SimpleNamespace(),events=SimpleNamespace(publish=Mock()),
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([])
    page=review_module.ReviewCenterPage(state); page.resize(1920,1080); page.show(); app.processEvents()
    try:
        page._show_source_questions(link.id); app.processEvents()
        assert page.kind_filter.currentText()=="Character sources and aliases"
        assert page.editor.currentWidget() is page.source_editor
        assert "Example Hero" in page.source_character.text()
        assert "Example Series" in page.source_target.text()
        assert "3 indexed images" in page.source_evidence.text()
        assert page.source_accept.text()=="Save Character Source"
        assert page.source_accept.isEnabled()
        assert page._example_paths(link)==[str(tmp_path/"one.png")]
        accept_bottom=page.source_accept.mapTo(
            page,page.source_accept.rect().bottomLeft(),
        ).y()
        assert accept_bottom<=page.height()

        page.refresh(reload=False,select_id=alias.id); app.processEvents()
        assert page.editor.currentWidget() is page.source_editor
        assert page.source_accept.text()=="Add Reviewed Other Name"
        assert not page.source_accept.isEnabled()
        assert "Character Source question first" in page.source_accept.toolTip()

        page.discover_character_sources=Mock()
        assert page.open_function(
            "review.character_sources.discover",{"origin":"knowledge_discovery"},
        )
        page.discover_character_sources.assert_called_once_with()
    finally:
        page.close(); app.processEvents()


def test_collection_failure_reports_recovered_acceptance_as_saved(monkeypatch):
    import qt_app.review_page as review_module

    messages=[]
    monkeypatch.setattr(
        review_module.QMessageBox,"information",
        lambda _parent,title,message: messages.append((title,message)),
    )
    critical=Mock()
    monkeypatch.setattr(review_module.QMessageBox,"critical",critical)
    recovered=SimpleNamespace(task_id="collection-task",decision="accepted")
    fake=SimpleNamespace(
        _scan_task=object(),current_task_id="collection-task",
        set_scan_busy=Mock(),
        collection_reviews=SimpleNamespace(
            recover_interrupted=Mock(return_value=(recovered,)),
        ),
        characters=SimpleNamespace(load=Mock()),tasks=SimpleNamespace(load=Mock()),
        _queue_health_counts={"meaningful":1},refresh=Mock(),_emit_changed=Mock(),
        header=SimpleNamespace(set_status=Mock()),
    )
    fake.refresh.side_effect=lambda **_kwargs:setattr(fake,"current_task_id","")

    review_module.ReviewCenterPage.collection_decision_failed(
        fake,"simulated final Review save failure",
    )

    assert messages==[(
        "Collection decision recovered",
        "The Character Knowledge change had already been saved. CollectiGen "
        "recovered the interrupted Review state and marked the collection "
        "question complete. No Image Knowledge was changed.",
    )]
    critical.assert_not_called()
    fake._emit_changed.assert_called_once_with()
    assert "Recovered the reviewed collection member" in (
        fake.header.set_status.call_args.args[0]
    )


def test_source_alias_failure_recovery_records_downstream_scope(monkeypatch):
    import qt_app.review_page as review_module

    messages=[]
    monkeypatch.setattr(
        review_module.QMessageBox,"information",
        lambda _parent,title,message: messages.append((title,message)),
    )
    recovered=SimpleNamespace(
        task_id="alias-task",decision="accepted",action="alias",
    )
    record_recovery=Mock()
    fake=SimpleNamespace(
        _scan_task=object(),current_task_id="alias-task",
        set_scan_busy=Mock(),
        source_reviews=SimpleNamespace(
            recover_interrupted=Mock(return_value=(recovered,)),
        ),
        characters=SimpleNamespace(load=Mock()),tags=SimpleNamespace(load=Mock()),
        tasks=SimpleNamespace(load=Mock()),
        _queue_health_counts={"meaningful":1},refresh=Mock(),_emit_changed=Mock(),
        _record_recovered_source_aliases=record_recovery,
        header=SimpleNamespace(set_status=Mock()),
    )
    fake.refresh.side_effect=lambda **_kwargs:setattr(fake,"current_task_id","")

    review_module.ReviewCenterPage.source_decision_failed(
        fake,"simulated final Review failure",
    )

    record_recovery.assert_called_once_with((recovered,))
    fake._emit_changed.assert_called_once_with()
    assert messages and messages[0][0]=="Character Knowledge decision recovered"


def test_collection_failure_reports_recovery_returned_for_review(monkeypatch):
    import qt_app.review_page as review_module

    warnings=[]
    monkeypatch.setattr(
        review_module.QMessageBox,"warning",
        lambda _parent,title,message: warnings.append((title,message)),
    )
    critical=Mock()
    monkeypatch.setattr(review_module.QMessageBox,"critical",critical)
    recovered=SimpleNamespace(
        task_id="collection-task",decision="recovered_for_review",
    )
    fake=SimpleNamespace(
        _scan_task=object(),current_task_id="collection-task",
        set_scan_busy=Mock(),
        collection_reviews=SimpleNamespace(
            recover_interrupted=Mock(return_value=(recovered,)),
        ),
        characters=SimpleNamespace(load=Mock()),tasks=SimpleNamespace(load=Mock()),
        _queue_health_counts={"meaningful":1},refresh=Mock(),
        header=SimpleNamespace(set_status=Mock()),
    )

    review_module.ReviewCenterPage.collection_decision_failed(
        fake,"simulated interrupted collection write",
    )

    assert warnings[0][0]=="Collection decision returned for review"
    assert "pending again" in warnings[0][1]
    critical.assert_not_called()
    assert "returned for review" in fake.header.set_status.call_args.args[0]


def test_safe_confirmation_names_authorities_unchanged_data_and_recovery(tmp_path):
    from qt_app.review_page import ReviewCenterPage

    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    DiscoveryRegistry(tmp_path/"discovered.json").save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json"); _cached_question(reviews,"blue eyes")
    reviews.save()
    preview=_service(tmp_path).preview()

    title,summary,details,action=ReviewCenterPage.safe_confirmation_content(preview)
    assert title=="Confirm 1 reusable interpretation?"
    assert action=="Confirm 1 Interpretation"
    for phrase in ("System Knowledge","Review Center","Image Knowledge","captions","TXT","Metadata","Unchanged"):
        assert phrase in summary
    assert "blue eyes" in details


def test_related_queue_lookup_uses_only_cached_family_evidence():
    from qt_app.review_page import ReviewCenterPage

    selected=SimpleNamespace(
        id="selected",status="pending",task_type="new_tag",
        details={"suggestion":{"pattern_id":"family:one"}},
    )
    matching=SimpleNamespace(
        id="matching",status="pending",task_type="new_tag",
        details={"suggestion":{"pattern_id":"family:one"}},
    )
    uncached=[
        SimpleNamespace(
            id=f"uncached-{index}",status="pending",task_type="new_tag",
            details={"tag":f"candidate {index}"},
        )
        for index in range(10_000)
    ]
    page=SimpleNamespace(
        tasks=SimpleNamespace(tasks={
            item.id:item for item in (selected,matching,*uncached)
        }),
        current_suggestion_for=Mock(
            return_value={"pattern_id":"family:one"},
        ),
        _cached_related_pattern_id=ReviewCenterPage._cached_related_pattern_id,
    )

    related=ReviewCenterPage.related_pending(page,selected)

    assert related==[matching]
    page.current_suggestion_for.assert_called_once_with(selected)


def test_main_window_prepares_cold_review_center_without_blocking_qt(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    monkeypatch.setenv("TAG_MANAGER_PROFILE_NAVIGATION","1")
    from threading import Event
    from PySide6.QtCore import Signal
    from PySide6.QtWidgets import QApplication,QWidget
    import qt_app.main_window as module

    started=Event(); release=Event(); captured={}
    def prepare(state,job):
        started.set(); job.update(1,2,"Preparing synthetic Review queue")
        if not release.wait(5):
            raise TimeoutError("Synthetic Review preparation was not released")
        job.update(2,2,"Synthetic Review queue ready")
        return SimpleNamespace(
            tags=state.knowledge,tasks=state.reviews,
            is_current=lambda current:current is state,
        )

    class FastReviewPage(QWidget):
        data_changed=Signal(); downstream_updates_changed=Signal()
        choose_libraries_requested=Signal()
        open_dataset_image=Signal(str); edit_image_data=Signal(str)
        edit_tag_requested=Signal(str,object)
        force_ai_requested=Signal(object,str); open_automation=Signal(str,object)
        merge_tags_requested=Signal(object); removed_tags_requested=Signal(object)

        def __init__(self,state,*,preparation=None):
            super().__init__()
            captured.update(state=state,preparation=preparation)

        def has_active_background_work(self):return False

    monkeypatch.setattr(module,"prepare_review_page",prepare)
    monkeypatch.setattr(module,"ReviewCenterPage",FastReviewPage)
    app=QApplication.instance() or QApplication([])
    window=module.TagManagerWindow(genuinely_new_profile=False)
    try:
        began=time.perf_counter(); window.navigation.setCurrentRow(3)
        assert time.perf_counter()-began<0.2
        assert window.stack.currentIndex()==3 and not hasattr(window,"review_page")
        assert started.wait(2)
        release.set()
        deadline=time.perf_counter()+3
        while not hasattr(window,"review_page") and time.perf_counter()<deadline:
            app.processEvents(); time.sleep(0.01)
        assert hasattr(window,"review_page")
        assert captured["preparation"].tasks is window.state.reviews
        assert window._review_page_task is None
    finally:
        release.set(); window.close(); window.state.jobs.shutdown(wait=True)
        app.processEvents()


def test_review_safe_apply_starts_before_blocked_service_and_rejects_duplicate(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from threading import Event
    from PySide6.QtCore import QThreadPool
    from PySide6.QtWidgets import QApplication
    import qt_app.review_page as review_module

    started=Event(); release=Event(); completed=[]
    def work():
        started.set()
        if not release.wait(5):
            raise TimeoutError("synthetic reviewed save was not released")
        return "saved"
    page=SimpleNamespace(
        _scan_task=None,set_scan_busy=Mock(return_value=True),
        header=SimpleNamespace(set_status=Mock()),pool=QThreadPool(),
        _review_safe_apply_failed=Mock(),
    )
    page._finish_review_safe_apply=lambda callback,result: (
        review_module.ReviewCenterPage._finish_review_safe_apply(page,callback,result)
    )
    def complete(result):
        completed.append(result)
    monkeypatch.setattr(review_module,"show_operation_in_progress",Mock())
    app=QApplication.instance() or QApplication([])
    try:
        assert review_module.ReviewCenterPage._start_review_safe_apply(
            page,work,complete,"Synthetic save failed","Saving synthetic review…",
        )
        assert started.wait(2)
        page.set_scan_busy.assert_called_once_with(True,"safe_apply")
        page.header.set_status.assert_called_once_with("Saving synthetic review…")
        assert page._scan_task is not None and not completed

        assert not review_module.ReviewCenterPage._start_review_safe_apply(
            page,work,complete,"Synthetic save failed","Saving synthetic review…",
        )
        review_module.show_operation_in_progress.assert_called_once()
        release.set()
        deadline=time.monotonic()+3
        while not completed and time.monotonic()<deadline:
            app.processEvents(); time.sleep(.01)
        assert completed==["saved"]
        page.set_scan_busy.assert_called_with(False)
    finally:
        release.set()
        page.pool.waitForDone(3000)
        app.processEvents()


def test_review_safe_apply_failure_reloads_visible_state(monkeypatch):
    import qt_app.review_page as review_module

    page=SimpleNamespace(
        _scan_task=object(),set_scan_busy=Mock(),
        _reload_safe_review_state=Mock(),_queue_health_counts=object(),refresh=Mock(),
    )
    critical=Mock()
    monkeypatch.setattr(review_module.QMessageBox,"critical",critical)

    review_module.ReviewCenterPage._review_safe_apply_failed(
        page,"Synthetic save failed","synthetic storage failure",
    )

    assert page._scan_task is None
    page.set_scan_busy.assert_called_once_with(False)
    page._reload_safe_review_state.assert_called_once_with()
    assert page._queue_health_counts is None
    page.refresh.assert_called_once_with(reload=False)
    critical.assert_called_once_with(
        page,"Synthetic save failed","synthetic storage failure",
    )


def test_alias_preflight_runs_cached_scope_off_qt_and_can_cancel(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from threading import Event
    from PySide6.QtCore import QThreadPool
    from PySide6.QtWidgets import QApplication,QDialog
    import qt_app.review_page as review_module

    class BlockingIndex:
        def __init__(self):
            self.started=Event(); self.release=Event(); self.calls=0
        def all_records(self):
            self.calls+=1; self.started.set()
            if not self.release.wait(5):
                raise TimeoutError("synthetic alias scope was not released")
            return ("synthetic cached record",)
    class Service:
        def __init__(self): self.preflight_calls=[]
        def preflight(self,proposals,*,records=None):
            self.preflight_calls.append((tuple(proposals),records))
            return "synthetic plan"
    class AcceptedDialog:
        choice=""
        def __init__(self,*_args,**_kwargs): pass
        def exec(self): return QDialog.Accepted

    tags=TagDatabase(tmp_path/"tags.json"); tags.save()
    index=BlockingIndex(); service=Service(); confirmed=[]
    page=SimpleNamespace(
        _scan_task=None,set_scan_busy=Mock(return_value=True),
        header=SimpleNamespace(set_status=Mock()),pool=QThreadPool(),tags=tags,
        state=SimpleNamespace(dataset=SimpleNamespace(index=index)),
        _alias_preflight_service=Mock(side_effect=lambda _tags:service),
    )
    page._alias_preflight_complete=lambda plan,callback: (
        review_module.ReviewCenterPage._alias_preflight_complete(page,plan,callback)
    )
    page._alias_preflight_cancelled=lambda: (
        review_module.ReviewCenterPage._alias_preflight_cancelled(page)
    )
    page._alias_preflight_failed=lambda message: (
        review_module.ReviewCenterPage._alias_preflight_failed(page,message)
    )
    monkeypatch.setattr(review_module,"TagAliasPreflightDialog",AcceptedDialog)
    monkeypatch.setattr(review_module,"show_operation_in_progress",Mock())
    app=QApplication.instance() or QApplication([])
    try:
        proposal=review_module.TagAliasProposal("synthetic alias","target")
        assert review_module.ReviewCenterPage._start_alias_preflight(
            page,(proposal,),lambda:confirmed.append("accepted"),
        )
        assert index.started.wait(2)
        page.set_scan_busy.assert_called_once_with(True,"alias_preflight")
        assert page._scan_task is not None and not confirmed
        assert not review_module.ReviewCenterPage._start_alias_preflight(
            page,(proposal,),lambda:confirmed.append("duplicate"),
        )
        review_module.show_operation_in_progress.assert_called_once()
        index.release.set()
        deadline=time.monotonic()+3
        while not confirmed and time.monotonic()<deadline:
            app.processEvents(); time.sleep(.01)
        assert confirmed==["accepted"]
        assert len(service.preflight_calls)==1

        index=BlockingIndex(); service=Service(); confirmed.clear()
        page.state.dataset.index=index
        page._alias_preflight_service=Mock(side_effect=lambda _tags:service)
        assert review_module.ReviewCenterPage._start_alias_preflight(
            page,(proposal,),lambda:confirmed.append("cancelled write"),
        )
        assert index.started.wait(2)
        page._scan_task.cancel(); index.release.set()
        deadline=time.monotonic()+3
        while page._scan_task is not None and time.monotonic()<deadline:
            app.processEvents(); time.sleep(.01)
        assert not confirmed
        assert not service.preflight_calls
        assert "cancelled" in page.header.set_status.call_args.args[0]
    finally:
        index.release.set()
        page.pool.waitForDone(3000)
        app.processEvents()
