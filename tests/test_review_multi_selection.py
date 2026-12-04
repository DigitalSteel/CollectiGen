from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core import (
    DEFAULTS_DIR,CategoryRegistry,DiscoveryRegistry,ReviewTagDecisionBatchService,
    ReviewTagDecisionRequest,ReviewTaskDatabase,TagDatabase,
    build_review_example_set,review_tag_selection_fingerprint,
)
from core.relationship_store import RelationshipStore
from core.tag_alias_relationships import TagAliasPreflightError


def _service(tmp_path,*,rule_pair_admission=None):
    return ReviewTagDecisionBatchService(
        tmp_path/"tags.json",tmp_path/"discovered.json",tmp_path/"reviews.json",
        default_categories_path=DEFAULTS_DIR/"categories.json",
        user_categories_path=tmp_path/"categories.json",
        backup_root=tmp_path/"backups"/"review-decisions",
        journal_path=tmp_path/"operation_journal.jsonl",
        excluded_path=tmp_path/"excluded_tags.txt",
        rule_pair_admission=rule_pair_admission,
    )


def _question(reviews,tag,index):
    return reviews.add_task(
        task_type="new_tag",title=f"What does {tag} mean?",source_key=f"tag:{index}",
        details={
            "tag":tag,"seen_count":index+1,
            "suggestion":{"confidence":.82,"category":"appearance","reason":"Saved exact evidence"},
        },
    )


def _request(tasks,category="expression"):
    return ReviewTagDecisionRequest(
        tuple(task.id for task in tasks),
        {task.id:review_tag_selection_fingerprint(task) for task in tasks},
        {task.id:dict(task.details["suggestion"]) for task in tasks},
        "keep",category,"",
    )


@pytest.mark.parametrize("command",["apply","apply_decision","disable_merge_rule"])
def test_bound_review_commands_refuse_pending_conversion_before_work(tmp_path,monkeypatch,command):
    from core.automation_rule_conversion import RulePairAdmission,RuleConversionAdmissionError
    admission=RulePairAdmission(tmp_path)
    service=_service(tmp_path,rule_pair_admission=admission)
    admission.pending_root.mkdir()
    receipt=admission.pending_root/"opaque.json"
    receipt.write_bytes(b"unreviewed")
    untouched={path:path.read_bytes() if path.exists() else None for path in service.source_paths}
    entered=Mock(side_effect=AssertionError("Participant transaction entered before admission"))
    monkeypatch.setattr(service,"_"+command+"_locked",entered)
    args=("rule",{}) if command=="disable_merge_rule" else (None,)
    with pytest.raises(RuleConversionAdmissionError):
        getattr(service,command)(*args)
    entered.assert_not_called()
    assert not service.backup_root.exists() and not service.journal_path.exists()
    assert receipt.read_bytes()==b"unreviewed"
    assert all((path.read_bytes() if path.exists() else None)==value for path,value in untouched.items())


def test_review_binding_requires_exact_knowledge_path(tmp_path):
    from core.automation_rule_conversion import RulePairAdmission,RuleConversionAdmissionError
    with pytest.raises(RuleConversionAdmissionError,match="exact bound"):
        _service(tmp_path,rule_pair_admission=RulePairAdmission(tmp_path/"other"))


def test_bound_review_rollback_and_returned_authority_keep_admission(tmp_path,monkeypatch):
    from contextlib import contextmanager
    from core.automation_rule_conversion import RulePairAdmission,RuleConversionAdmissionError
    from qt_app.review_page import ReviewCenterPage
    admission=RulePairAdmission(tmp_path)
    knowledge=TagDatabase(tmp_path/"tags.json",rule_pair_admission=admission); knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json"); discovery.observe("blue eyes"); discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=_question(reviews,"blue eyes",0); reviews.save()
    service=_service(tmp_path,rule_pair_admission=admission)
    before={path:path.read_bytes() if path.exists() else None for path in service.source_paths}
    depth=[0]
    original_admit=RulePairAdmission.admit
    @contextmanager
    def tracked(binding):
        with original_admit(binding):
            depth[0]+=1
            try:yield
            finally:depth[0]-=1
    monkeypatch.setattr(RulePairAdmission,"admit",tracked)
    original_restore=service._restore
    restored=[]
    def restore(directory,entries):
        assert depth[0]>0
        original_restore(directory,entries)
        restored.append(True)
    monkeypatch.setattr(service,"_restore",restore)
    with monkeypatch.context() as failure:
        def refuse(*_args):
            assert depth[0]>0
            raise OSError("Synthetic Review read-back refusal")
        failure.setattr(service,"_verify_saved",refuse)
        with pytest.raises(RuntimeError,match="were restored"):
            service.apply_decision(_request((task,)))
    assert restored==[True] and depth[0]==0
    assert all((path.read_bytes() if path.exists() else None)==value for path,value in before.items())
    result=service.apply_decision(_request((task,)))
    assert result.knowledge.rule_pair_admission is admission
    assert result.knowledge.find("blue eyes").category=="expression"
    fake=SimpleNamespace(tags=knowledge,discovery=discovery,tasks=reviews,
                         refresh=Mock(),_emit_changed=Mock())
    ReviewCenterPage._accept_safe_result(fake,result)
    assert knowledge.rule_pair_admission is admission
    saved=knowledge.path.read_bytes()
    admission.pending_root.mkdir()
    (admission.pending_root/"opaque").write_bytes(b"pending")
    with pytest.raises(RuleConversionAdmissionError):knowledge.save()
    assert knowledge.path.read_bytes()==saved


def test_review_alias_save_persists_exact_downstream_scope(tmp_path):
    from core import DownstreamUpdateStore
    from qt_app.review_page import ReviewCenterPage

    store=DownstreamUpdateStore(tmp_path/"downstream_updates.json")
    changed=Mock()
    fake=SimpleNamespace(
        downstream_updates=store,
        downstream_updates_changed=SimpleNamespace(emit=changed),
    )

    summary=ReviewCenterPage._record_alias_downstream(
        fake,"tag-smile","smile",("soft grin","wide grin"),
    )

    notice=store.load()
    assert notice.active and notice.stable_ids==("tag-smile",)
    assert notice.source_names==("soft grin","wide grin")
    assert "Update Matching Images" in summary
    changed.assert_called_once_with()


def test_review_examples_are_deduplicated_and_fair_across_selected_tags(tmp_path):
    paths={name:tmp_path/f"{name}.png" for name in ("a1","a2","b1","b2","c1","shared","missing")}
    for name,path in paths.items():
        if name!="missing":path.write_bytes(b"synthetic")
    result=build_review_example_set((
        ("alpha",(paths["a1"],paths["shared"],paths["a2"],paths["missing"])),
        ("beta",(paths["shared"],paths["b1"],paths["b2"])),
        ("gamma",(paths["c1"],)),
    ),available=lambda value:Path(value).is_file())

    first_round={str(path) for path in result.paths[:3]}
    assert str(paths["a1"]) in first_round
    assert str(paths["shared"]) in first_round
    assert str(paths["c1"]) in first_round
    assert len(result.paths)==6
    assert result.coverage[str(paths["shared"])]==("alpha","beta")
    assert result.unavailable_count==1


def test_shared_exact_tag_decision_saves_only_selected_tasks_with_verified_backup(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json")
    for name in ("alpha expression","beta expression","not selected"):discovery.observe(name)
    discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    selected=[_question(reviews,"alpha expression",0),_question(reviews,"beta expression",1)]
    untouched=_question(reviews,"not selected",2); reviews.save()

    result=_service(tmp_path).apply_decision(_request(selected))
    reloaded_knowledge=TagDatabase(knowledge.path); reloaded_reviews=ReviewTaskDatabase(reviews.path)
    for task in selected:
        record=reloaded_knowledge.find(task.details["tag"])
        assert record is not None and record.category=="expression"
        assert reloaded_reviews.tasks[task.id].status=="resolved"
        assert reloaded_reviews.tasks[task.id].details["resolution"]["scope"]=="exact_sdxl_tag"
    assert reloaded_knowledge.find("not selected") is None
    assert reloaded_reviews.tasks[untouched.id].status=="pending"
    assert result.backup_directory.is_dir()
    assert (result.backup_directory/"recovery.json").is_file()


def test_exact_tag_decision_reranks_only_related_pending_meaning_questions(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    for name in ("black widgetzz","white widgetzz","metal widgetzz"):
        knowledge.add_known_tag(name,category="objects")
    knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json")
    for name in ("paper widgetzz","blue widgetzz","blue unrelatedzz"):
        discovery.observe(name)
    discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    selected=_question(reviews,"paper widgetzz",0)
    related=_question(reviews,"blue widgetzz",1)
    unrelated=_question(reviews,"blue unrelatedzz",2)
    unrelated_before=unrelated.to_dict()
    reviews.save()

    result=_service(tmp_path).apply_decision(_request((selected,),"objects"))

    saved=ReviewTaskDatabase(reviews.path)
    related_saved=saved.tasks[related.id]
    assert result.related_pending_reranked==1
    assert related_saved.status=="pending"
    assert related_saved.details["related_rerank"]["rank"]==1
    assert related_saved.details["related_rerank"]["total_in_family"]==1
    assert related_saved.details["related_rerank"]["basis_task_ids"]==[selected.id]
    assert "4 of 4" in related_saved.details["suggestion"]["reason"]
    assert saved.tasks[unrelated.id].to_dict()==unrelated_before


def test_related_rerank_rolls_back_with_failed_exact_tag_decision(monkeypatch,tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    for name in ("black widgetzz","white widgetzz","metal widgetzz"):
        knowledge.add_known_tag(name,category="objects")
    knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json")
    for name in ("paper widgetzz","blue widgetzz"):
        discovery.observe(name)
    discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    selected=_question(reviews,"paper widgetzz",0)
    _question(reviews,"blue widgetzz",1)
    reviews.save()
    originals={path:path.read_bytes() for path in (
        knowledge.path,discovery.path,reviews.path,
    )}
    monkeypatch.setattr(
        ReviewTagDecisionBatchService,"_verify_saved",
        staticmethod(lambda *_args:(_ for _ in ()).throw(
            OSError("synthetic read-back failure")
        )),
    )

    with pytest.raises(RuntimeError,match="were restored"):
        _service(tmp_path).apply_decision(_request((selected,),"objects"))

    assert {path:path.read_bytes() for path in originals}==originals


def test_shared_alias_decision_uses_one_stable_target_and_separate_exact_outcomes(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json"); target=knowledge.add_known_tag("smile",category="expression"); knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json")
    discovery.observe("soft grin"); discovery.observe("wide grin"); discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    selected=[_question(reviews,"soft grin",0),_question(reviews,"wide grin",1)]; reviews.save()
    base=_request(selected)
    request=ReviewTagDecisionRequest(
        base.task_ids,base.task_fingerprints,base.suggestions,"existing","",target.id,
    )

    result=_service(tmp_path).apply_decision(request)
    saved=result.knowledge.tags[target.id]
    assert {"soft grin","wide grin"}.issubset(saved.aliases)
    relationships=RelationshipStore(tmp_path/"relationships.json")
    owners={
        relationship.source_endpoint.label:relationship.target_endpoints[0].id
        for relationship in relationships.relationships.values()
        if relationship.kind=="identity_alias" and not relationship.disabled
    }
    assert owners=={"soft grin":target.id,"wide grin":target.id}
    for task in selected:
        resolution=result.reviews.tasks[task.id].details["resolution"]
        assert resolution=={"decision":"use_existing","target":"smile","stable_id":target.id,"scope":"exact_sdxl_tag"}


def test_one_exact_tag_decision_uses_the_same_verified_alias_transaction(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    target=knowledge.add_known_tag("smile",category="expression"); knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json")
    discovery.observe("gentle grin"); discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=_question(reviews,"gentle grin",0); reviews.save()
    request=ReviewTagDecisionRequest(
        (task.id,),{task.id:review_tag_selection_fingerprint(task)},
        {task.id:dict(task.details["suggestion"])},"existing","",target.id,
    )

    result=_service(tmp_path).apply_decision(request)

    assert result.task_count==1
    assert result.knowledge.find("gentle grin").id==target.id
    relationships=RelationshipStore(tmp_path/"relationships.json")
    alias=next(
        relationship for relationship in relationships.relationships.values()
        if relationship.kind=="identity_alias" and not relationship.disabled
    )
    assert alias.source_endpoint.label=="gentle grin"
    assert alias.target_endpoints[0].id==target.id


def test_review_alias_preflight_blocks_removed_identity_before_batch_backup(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    target=knowledge.add_known_tag("smile",category="expression")
    removed=knowledge.add_known_tag("retired grin",category="expression")
    del knowledge.tags[removed.id]; knowledge.removed_tag_ids.add(removed.id)
    knowledge._rebuild_lookup(); knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json")
    discovery.observe("retired grin"); discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=_question(reviews,"retired grin",0); reviews.save()
    request=ReviewTagDecisionRequest(
        (task.id,),{task.id:review_tag_selection_fingerprint(task)},
        {task.id:dict(task.details["suggestion"])},"existing","",target.id,
    )

    with pytest.raises(TagAliasPreflightError):
        _service(tmp_path).apply_decision(request)

    assert ReviewTaskDatabase(reviews.path).tasks[task.id].status=="pending"
    assert not (tmp_path/"backups"/"review-decisions").exists()


def test_shared_exact_tag_decision_restores_every_file_after_readback_failure(monkeypatch,tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json")
    discovery.observe("alpha expression"); discovery.observe("beta expression"); discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    selected=[_question(reviews,"alpha expression",0),_question(reviews,"beta expression",1)]; reviews.save()
    excluded=tmp_path/"excluded_tags.txt"; excluded.write_text("existing exclusion\n",encoding="utf-8")
    originals={path:path.read_bytes() for path in (knowledge.path,discovery.path,reviews.path,excluded)}
    request=_request(selected); request=ReviewTagDecisionRequest(
        request.task_ids,request.task_fingerprints,request.suggestions,"exclude","expression","",
    )
    monkeypatch.setattr(
        ReviewTagDecisionBatchService,"_verify_saved",
        staticmethod(lambda *_args:(_ for _ in ()).throw(OSError("synthetic read-back failure"))),
    )

    with pytest.raises(RuntimeError,match="were restored"):
        _service(tmp_path).apply_decision(request)
    assert {path:path.read_bytes() for path in originals}==originals


def test_review_center_shared_editor_applies_changed_category_to_every_selected_exact_tag(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication,QPushButton
    import qt_app.review_page as review_module

    monkeypatch.setattr(review_module,"USER_DATA_DIR",tmp_path/"user")
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.apply_category_ordering(CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json"))
    known=knowledge.add_known_tag("smile",category="expression"); known.aliases.append("grin"); knowledge._rebuild_lookup(); knowledge.save()
    discovery=DiscoveryRegistry(tmp_path/"discovered.json")
    evidence=tmp_path/"evidence.png"; evidence.write_bytes(b"synthetic image placeholder")
    discovery.observe("alpha expression",str(evidence)); discovery.observe("beta expression",str(evidence)); discovery.observe("not selected"); discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    first=_question(reviews,"alpha expression",0); second=_question(reviews,"beta expression",1); untouched=_question(reviews,"not selected",2); reviews.save()
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,dataset=SimpleNamespace(root=None,images=[]),settings=SimpleNamespace(),
        events=SimpleNamespace(publish=Mock()),begin_long_operation=Mock(return_value=(True,"")),
        finish_long_operation=Mock(),request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([]); page=review_module.ReviewCenterPage(state); page.show(); app.processEvents()
    class ImmediatePool:
        def start(self,worker,*_args):worker.run(); app.processEvents()
    page.pool=ImmediatePool()
    try:
        items={str(page.questions.topLevelItem(index).data(0,Qt.UserRole)):page.questions.topLevelItem(index) for index in range(page.questions.topLevelItemCount())}
        page.questions.setCurrentItem(items[second.id]); page.questions.clearSelection(); items[first.id].setSelected(True); items[second.id].setSelected(True); app.processEvents()
        assert page.editor.currentWidget() is page.tag_editor
        assert page.tag_scope.isVisible() and "2 exact SDXL Tags" in page.tag_scope.text()
        assert page.shared_apply_button.isVisible() and page.shared_apply_button.text()=="Preview 2 Decisions…"
        assert not hasattr(page,"batch_decision")
        assert not any(button.text()=="Preview 2 Decisions…" for button in page.questions.parentWidget().findChildren(QPushButton) if button is not page.shared_apply_button)
        page.outcomes["existing"].setChecked(True); page.update_tag_controls()
        assert page.existing.maxVisibleItems()==12 and page.existing.completer().filterMode()==Qt.MatchContains
        page.existing.completer().setCompletionPrefix("grin")
        aliases=page.existing.completer().completionModel()
        assert any("smile" in str(aliases.index(row,0).data()).casefold() for row in range(aliases.rowCount()))
        page.outcomes["keep"].setChecked(True); page.update_tag_controls()
        expression=page.category.findData("expression"); assert expression>=0
        page.category.setCurrentIndex(expression)
        page._confirm_shared_decision=lambda _names,_outcome:True
        page.apply_selected_tag_decision(); app.processEvents()

        saved_knowledge=TagDatabase(knowledge.path); saved_reviews=ReviewTaskDatabase(reviews.path)
        for task in (first,second):
            assert saved_knowledge.find(task.details["tag"]).category=="expression"
            assert saved_reviews.tasks[task.id].status=="resolved"
        assert saved_knowledge.find(untouched.details["tag"]) is None
        assert saved_reviews.tasks[untouched.id].status=="pending"
        assert state.begin_long_operation.call_args.args==("review","Saving shared exact-tag decisions")
    finally:
        page.close(); app.processEvents()


def test_review_center_uses_indexed_alias_matches_for_all_related_images(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtGui import QColor,QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QGroupBox
    import qt_app.review_page as review_module

    monkeypatch.setattr(review_module,"USER_DATA_DIR",tmp_path/"user")
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    knowledge=TagDatabase(tmp_path/"tags.json")
    known=knowledge.add_known_tag("smile",category="expression")
    known.aliases.append("grin"); knowledge._rebuild_lookup(); knowledge.save()
    paths=[tmp_path/f"evidence-{number}.png" for number in range(4)]
    for number,path in enumerate(paths):
        image=QImage(16,16,QImage.Format_RGB32)
        image.fill(QColor(30+number,40,50))
        assert image.save(str(path))
    discovery=DiscoveryRegistry(tmp_path/"discovered.json")
    discovery.observe("grin",str(paths[0])); discovery.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    task=reviews.add_task(
        task_type="new_tag",title="What does grin mean?",source_key="tag:grin",
        image_path=paths[0],
        details={
            "tag":"grin","seen_count":3,
            "suggestion":{"confidence":.82,"category":"expression","reason":"Alias evidence"},
        },
    )
    reviews.save()

    class FakeIndex:
        def evidence_snapshot_token(self):return ("review-index",1)
        def all_records(self):
            return [
                SimpleNamespace(path=paths[0],tags=["grin"]),
                SimpleNamespace(path=paths[1],tags=["smile"]),
                SimpleNamespace(path=paths[2],tags=["grin"]),
                SimpleNamespace(path=paths[3],tags=["frown"]),
            ]

    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,
        dataset=SimpleNamespace(root=tmp_path,images=[],index=FakeIndex()),
        settings=SimpleNamespace(gallery_card_width=150),
        events=SimpleNamespace(publish=Mock()),begin_long_operation=Mock(return_value=(True,"")),
        finish_long_operation=Mock(),request_long_operation_cancel=Mock(),update_long_operation=Mock(),
        jobs=None,
    )
    app=QApplication.instance() or QApplication([])
    page=review_module.ReviewCenterPage(state)
    page.show()
    try:
        for _attempt in range(100):
            app.processEvents()
            if len(page.context_gallery._paths)==2:break
            QTest.qWait(10)
        assert page.selected_task().id==task.id
        assert [str(path) for path in page.context_gallery._paths]==[
            str(paths[1]),str(paths[2]),
        ]
        assert str(paths[0]) not in {
            str(path) for path in page.context_gallery._paths
        }
        assert str(paths[3]) not in {str(path) for path in page.context_gallery._paths}
        assert page.context_gallery.context_label.text()=="Related images"
        assert not isinstance(page.examples_panel,QGroupBox)
        assert page.context_gallery.maximumHeight()>315
        assert "aliases" in page.examples_help.text()
    finally:
        page.close(); app.processEvents()
