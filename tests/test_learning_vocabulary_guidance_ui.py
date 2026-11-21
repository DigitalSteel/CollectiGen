"""Frozen G103C definitions; execute only in the root final validation phase.

Source joins and fresh-action semantics are distinct from normal/native saved
operations. Fixtures below never create/restore/merge actual reusable Knowledge.
"""
import ast
import builtins
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QLineEdit,QMessageBox,QVBoxLayout

from qt_app.dialog_lifetime import settle_learning_action
from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font


SOURCES=[
    ("category_workspace","TagIdentityMergeDialog","tag-identity-merge"),
    ("character_record_editor","CharacterRecordEditorDialog","character-record-editor"),
    ("knowledge_pack_dialog","KnowledgePackImportDialog","knowledge-pack-import-review"),
    ("tag_alias_preflight_dialog","TagAliasPreflightDialog","tag-alias-preflight"),
    ("tag_appearance_editor","TagColorWorkspaceDialog","tag-presentation-workspace"),
    ("tag_broader_discovery_dialog","TagBroaderDiscoveryDialog","broader-tag-findings"),
    ("tag_identity_review","RemovedVocabularyDialog","removed-vocabulary"),
    ("tag_identity_review","RetiredImageTagDialog","retired-image-tag-review"),
    ("tag_identity_review","RetiredImageTagDialog","image-tag-detail-review"),
    ("tag_relationship_editor","TagReferencePickerDialog","tag-reference-selection"),
    ("tag_template_builder_dialog","ForbiddenCombinationDialog","tag-family-exclusion"),
    ("tag_template_builder_dialog","TagTemplateBuilderDialog","tag-family-builder"),
    ("tag_template_discovery_dialog","TagTemplateDiscoveryDialog","tag-family-discovery"),
    ("tag_template_expansion_dialog","TagTemplateExpansionDialog","tag-family-expansion"),
    ("tag_template_organization_dialog","TagTemplateOrganizationDialog","tag-family-organization"),
    ("tag_template_policy_dialog","TagTemplatePolicyDialog","tag-family-policy"),
    ("vocabulary_dialog","NewVocabularyDialog","new-vocabulary-decisions"),
]


@pytest.mark.parametrize("module,classname,context",SOURCES)
def test_exact_current_class_guide_context_and_article_join(module,classname,context):
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    tree=ast.parse(Path("qt_app",module+".py").read_text(encoding="utf-8"))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==classname)
    calls=[]
    for n in ast.walk(cls):
        if not isinstance(n,ast.Call) or not isinstance(n.func,ast.Name) or n.func.id!="ContextHelpButton":continue
        kw={k.arg:k.value for k in n.keywords}
        if ast.literal_eval(kw["learning_context"])==context:calls.append(kw)
    assert len(calls)==1
    assert ast.unparse(calls[0]["focus_scope"])=="self"
    assert ast.literal_eval(calls[0]["window_modal"]) is True
    topics=json.loads(Path("resources/learning/bundled_topics.json").read_bytes())["topics"]
    topic=next(t for t in topics if t["topic_id"]==LEARNING_CONTEXT_TOPICS[context])
    assert context in topic["contexts"] and topic["body"]==SECTION_HELP[context]
    assert all(s in topic["body"] for s in ("Save Note","2026-11-01","separately unqualified"))


@pytest.fixture
def guarded(qt_test_scope):
    d=QDialog()
    layout=QVBoxLayout(d)
    choice=QLineEdit("original choice")
    layout.addWidget(choice)
    qt_test_scope.show(d,size=(620,320))
    source=object()
    state=NS(source=source,calls=[])
    def context():return (id(state.source),choice.text())
    def allowed(**kwargs):
        return settle_learning_action(d,context,is_current=lambda:state.source is source,**kwargs)
    yield NS(d=d,choice=choice,state=state,context=context,allowed=allowed,scope=qt_test_scope)
    for reader in d.findChildren(Reading):
        reader.refuse=False
        reader.close()
    QDialog.done(d,QDialog.Rejected)


def test_ordinary_action_without_reading_does_not_import_optional_library(guarded,monkeypatch):
    imported=[]
    original=builtins.__import__
    def observe(name,*args,**kwargs):
        if name.endswith("learning_help_search"):
            imported.append(name)
            raise AssertionError("ordinary dialog must not require the Learning runtime")
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,"__import__",observe)
    assert guarded.allowed()
    assert imported==[]


@pytest.mark.parametrize("marker",["collectigenLearningLibraryOwner","collectigenLearningSearchOwner"])
def test_reading_refusal_precedes_fresh_actor_and_never_queues_replay(guarded,marker):
    o=guarded
    r=Reading(o.d,marker)
    if o.allowed():o.state.calls.append("actor")
    assert not o.state.calls and r.isVisible()
    r.refuse=False
    r.close()
    assert not o.state.calls
    if o.allowed():o.state.calls.append("actor")
    assert o.state.calls==["actor"]


@pytest.mark.parametrize("change",["choice","source","new-reader","reentry"])
def test_changed_note_close_boundary_or_reentry_cannot_adopt_another_action(guarded,change):
    o=guarded
    nested=[]
    class Changed(QDialog):
        def closeEvent(self,event):
            if getattr(self,"changed",False):
                event.accept()
                return
            self.changed=True
            if change=="choice":o.choice.setText("different choice")
            elif change=="source":o.state.source=object()
            elif change=="new-reader":Reading(o.d,"collectigenLearningSearchOwner")
            else:nested.append(o.allowed())
            event.accept()
    r=Changed(o.d)
    r.setProperty("collectigenLearningLibraryOwner",True)
    r.show()
    accepted=o.allowed()
    assert not o.state.calls
    if change=="reentry":assert nested==[False] and accepted
    else:assert not accepted


def test_confirmation_snapshot_cannot_substitute_a_different_choice(guarded):
    seal=guarded.context()
    guarded.choice.setText("different confirmed scope")
    assert not guarded.allowed(expected_context=seal)
    assert not guarded.state.calls


def _additional_owner(kind,tmp_path,monkeypatch):
    """Small temporary models from the owners' existing synthetic recipes."""
    from core import CategoryRegistry,TagDatabase,TagRecord,RemovedTagArchive
    from core.category_registry import CategoryRecord
    categories=CategoryRegistry(tmp_path/"synthetic-no-defaults.json",tmp_path/"categories.json")
    for category_id in ("appearance_eyes","uncategorized","character_identity","copyright_series","character_outfit"):
        categories.categories[category_id]=CategoryRecord(category_id,category_id,extras={"semantic_role":category_id})
    tags=TagDatabase(tmp_path/"tags.json")
    blue=tags.add_known_tag("blue eyes",category="appearance_eyes")
    fur=tags.add_known_tag("fur",category="uncategorized")
    detail=tags.add_known_tag("blue fur",category="uncategorized")
    if kind=="merge":
        from qt_app.category_workspace import TagIdentityMergeDialog
        donor=tags.add_known_tag("azure eyes",category="appearance_eyes")
        records=(blue,donor)
        def preview(survivor,donors):
            return NS(donor_ids=tuple(donors),survivor_name=next(r.display for r in records if r.id==survivor),
                      aliases_added=("azure eyes",),affected_tag_ids=(),category_base_ids=(),
                      character_link_count=0,canonical_relationship_ids=(),retired_relationship_ids=(),conflicts=())
        d=TagIdentityMergeDialog(records,NS(preview=preview,categories=categories,tags=tags,characters=None))
        d.survivor.setCurrentIndex(1)
        return d,"tag-identity-merge"
    if kind in {"character-edit","character-create"}:
        from core import CharacterRecordEditService
        from test_character_record_edit import _database
        from qt_app.character_record_editor import CharacterRecordEditorDialog
        database,source,hero,outfit=_database(tmp_path)
        hero_tag=tags.add_known_tag("Example Hero",category="character_identity")
        source_tag=tags.add_known_tag("Example Work",category="copyright_series")
        outfit_tag=tags.add_known_tag("Winter Outfit",category="character_outfit")
        database.characters[hero.id].knowledge_tag={"tag_id":hero_tag.id,"status":"reviewed","basis":"manual_review"}
        database.series[source.id].knowledge_tag={"tag_id":source_tag.id,"status":"reviewed","basis":"manual_review"}
        database.outfits[outfit.id].knowledge_tag={"tag_id":outfit_tag.id,"status":"reviewed","basis":"manual_review"}
        database.save()
        service=CharacterRecordEditService(database,tags)
        if kind=="character-create":
            new_tag=tags.add_known_tag("Example New Hero",category="character_identity")
            d=CharacterRecordEditorDialog(service,tags,categories,kind="Characters",tag_id=new_tag.id,create=True)
        else:d=CharacterRecordEditorDialog(service,tags,categories,kind="Characters",record_id=hero.id)
        def forbidden(*a,**k):pytest.fail("Typed-record operator forbidden in guidance fixture")
        for name in ("create_series","create_character","create_outfit","update_series","update_character","update_outfit"):
            if hasattr(service,name):monkeypatch.setattr(service,name,forbidden)
        return d,"character-record-editor"
    if kind=="pack":
        from core.knowledge_pack import KnowledgePackImportPlan,KnowledgePackRecordDecision
        from qt_app.knowledge_pack_dialog import KnowledgePackImportDialog
        entries=tuple(KnowledgePackRecordDecision(f"synthetic-{i}","tag",f"Synthetic record {i}","hold" if i==2 else "add","Synthetic source reason") for i in range(3))
        plan=KnowledgePackImportPlan(str(tmp_path/"synthetic.zip"),"pack","authority",8,"explicit",(("tags",3),),(),record_decisions=entries)
        return KnowledgePackImportDialog(plan),"knowledge-pack-import-review"
    if kind=="alias":
        from core.tag_alias_relationships import TagAliasProposal
        from test_tag_alias_preflight_ui import _service
        from qt_app.tag_alias_preflight_dialog import TagAliasPreflightDialog
        service,knowledge,first,_second=_service(tmp_path/"alias")
        plan=service.preflight((TagAliasProposal("alternate spelling",first.id),),records=(NS(tags=["alternate spelling"],tag_sources={"alternate spelling":["Synthetic confirmed evidence"]}),))
        return TagAliasPreflightDialog(plan,knowledge),"tag-alias-preflight"
    if kind=="colors":
        from qt_app.tag_appearance_editor import TagColorWorkspaceDialog
        return TagColorWorkspaceDialog(tags,categories,category_id=blue.category,initial_scope="category"),"tag-presentation-workspace"
    if kind=="removed":
        from qt_app.tag_identity_review import RemovedVocabularyDialog
        record=TagRecord("synthetic-removed","Removed synthetic Tag")
        archive=RemovedTagArchive(id="synthetic-archive",removed_at="2026-08-07T12:00:00+00:00",source="synthetic_guidance",reason="Synthetic recovery",removed_tags=[record.to_dict()],recovery_kinds={record.id:"archived_user"})
        tags.removed_tag_ids.add(record.id)
        tags.removed_tag_archives[archive.id]=archive
        return RemovedVocabularyDialog(tags),"removed-vocabulary"
    if kind in {"retired","active-detail"}:
        from core.confirmed_tag_identity import ConfirmedTagIdentityEntry
        from qt_app.tag_identity_review import RetiredImageTagDialog
        entry=ConfirmedTagIdentityEntry("fur","fur","tombstone" if kind=="retired" else "existing",stable_id=fur.id)
        if kind=="retired":
            return RetiredImageTagDialog(tags,categories,entry),"retired-image-tag-review"
        choice=NS(reason="reviewed",requested_id=detail.id,target_display=detail.display,target_id=detail.id)
        occurrence=NS(scope_ref="synthetic-occurrence",owner_kind="image",label="Synthetic whole image",values=("fur",))
        return RetiredImageTagDialog(tags,categories,entry,refinement_choices=(choice,),occurrences=(occurrence,)),"image-tag-detail-review"
    if kind in {"reference","reference-create"}:
        from core.confirmed_tag_identity import ConfirmedTagIdentityService
        from qt_app.tag_relationship_editor import TagReferencePickerDialog
        service=ConfirmedTagIdentityService(tags)
        def forbidden(*a,**k):pytest.fail("Identity create/restore operator forbidden in guidance fixture")
        monkeypatch.setattr(service,"commit",forbidden)
        d=TagReferencePickerDialog(tags,categories,allow_identity_creation=kind=="reference-create",identity_service=service)
        if kind=="reference-create":d.search.setText("exact new synthetic identity")
        return d,"tag-reference-selection"
    if kind=="builder":
        from test_tag_template_builder_ui import _Tags,_Categories,_Foundation
        from qt_app.tag_template_builder_dialog import TagTemplateBuilderDialog
        d=TagTemplateBuilderDialog(_Tags(),_Categories(),_Foundation())
        d.anchor_choice.setCurrentIndex(d.anchor_choice.findData("shirt"))
        d.add_anchor.click()
        d.add_slot.click()
        return d,"tag-family-builder"
    if kind=="expansion":
        from test_tag_template_discovery_ui import _report
        from core.tag_template_expansion import TAG_TEMPLATE_MISSING,TagTemplateExpansionItem,TagTemplateExpansionReport
        from qt_app.tag_template_expansion_dialog import TagTemplateExpansionDialog
        items=tuple(TagTemplateExpansionItem(id=f"synthetic-result-{i}",value_id=f"value-{i}",value=f"value {i}",generated_tag=f"value {i} fur",normalized_tag=f"value {i} fur",outcome=TAG_TEMPLATE_MISSING,identity_basis="Synthetic exact identity review") for i in range(3))
        return TagTemplateExpansionDialog(TagTemplateExpansionReport(_report().candidates[0],items,3,0)),"tag-family-expansion"
    if kind=="organization":
        from core.tag_template_organization import TAG_TEMPLATE_ORGANIZE_CREATE,TagTemplateDestinationPlan,TagTemplateOrganizationItem,TagTemplateOrganizationReport
        from qt_app.tag_template_organization_dialog import TagTemplateOrganizationDialog
        destination=TagTemplateDestinationPlan("shirts","Clothing → Shirts","Reviewed Category Base",False,"synthetic-color","Clothing → Shirts → Color","Create derived Category")
        items=tuple(TagTemplateOrganizationItem(result_id=f"synthetic-result-{i}",value_id=f"color-{i}",value=f"color {i}",tag=f"color {i} shirt",expansion_outcome="missing",existing_tag_ids=(),current_categories=(),destination_category_id=destination.category_id,destination_category=destination.category,action=TAG_TEMPLATE_ORGANIZE_CREATE) for i in range(3))
        report=TagTemplateOrganizationReport("synthetic-template",2,"{color} shirt","template-fingerprint","expansion-fingerprint",destination,items,tuple(x.result_id for x in items),7)
        return TagTemplateOrganizationDialog(report),"tag-family-organization"
    if kind=="policy":
        from core.tag_template_builder import TagTemplateAnchor,TagTemplateBuildItem,TagTemplateBuildReport,TagTemplateBuilderService,TagTemplateDraft,TagTemplateSlot,TagTemplateToken
        from core.tag_template_expansion import TAG_TEMPLATE_MISSING
        from qt_app.tag_template_policy_dialog import TagTemplatePolicyDialog
        draft=TagTemplateDraft((TagTemplateAnchor("shirt","shirt"),),(TagTemplateSlot("color","modifier_color","Color","color",("blue",)),),(TagTemplateToken("anchor","shirt"),TagTemplateToken("modifier_slot","color")))
        item=TagTemplateBuildItem("tag_template_result.synthetic-blue",("color",),(("color","modifier_color","blue","blue"),),"shirt blue","shirt blue",TAG_TEMPLATE_MISSING,"Synthetic exact identity")
        report=TagTemplateBuildReport(draft,(item,),1,0,"policy")
        record=TagTemplateBuilderService.record_from_report(report,selected_result_ids=(item.id,))
        plan=NS(template_id=record.id,template_version=record.version,action_counts={"create_tag":1},held_count=0,items=(object(),),plan_fingerprint="plan")
        return TagTemplatePolicyDialog(record,plan),"tag-family-policy"
    if kind=="vocabulary":
        from qt_app.vocabulary_dialog import NewVocabularyDialog,NewVocabularyItem
        def forbidden(*a,**k):pytest.fail("Category creation forbidden in guidance fixture")
        item=NewVocabularyItem("new synthetic name",1,suggested_category="uncategorized")
        return NewVocabularyDialog([item],(("uncategorized","Uncategorized"),),category_creator=forbidden),"new-vocabulary-decisions"
    raise AssertionError("Unknown synthetic owner "+kind)


@pytest.fixture(params=["exclusion","broader","discovery","merge","character-edit","character-create","pack","alias","colors","removed","retired","active-detail","reference","reference-create","builder","expansion","organization","policy","vocabulary"])
def vocabulary_owner(request,qt_test_scope,tmp_path,monkeypatch):
    import qt_app.tag_editor as tag_editor
    monkeypatch.setattr(tag_editor,"USER_DATA_DIR",tmp_path)
    tag_editor.reset_default_tag_appearance_service()
    if request.param=="exclusion":
        from qt_app.tag_template_builder_dialog import ForbiddenCombinationDialog
        slot=NS(id="color-slot",family_id="color-family",family_label="Color",placeholder="color",included_value_ids=("red","blue"))
        d=ForbiddenCombinationDialog((slot,),{"color-family":(NS(id="red",display="Red"),NS(id="blue",display="Blue"))})
        context="tag-family-exclusion"
        action=d.accept
    elif request.param=="broader":
        from test_tag_broader_discovery_ui import _report
        from qt_app.tag_broader_discovery_dialog import TagBroaderDiscoveryDialog
        report,safe,held=_report()
        d=TagBroaderDiscoveryDialog(report,(safe,),(held,))
        d.results.setCurrentIndex(d.model.index(0,0))
        context="broader-tag-findings"
        action=d._queue_selected
    elif request.param=="discovery":
        from test_tag_template_discovery_ui import _report
        from qt_app.tag_template_discovery_dialog import TagTemplateDiscoveryDialog
        d=TagTemplateDiscoveryDialog(_report())
        d.results.setCurrentIndex(d.model.index(0,0))
        context="tag-family-discovery"
        action=d._accept_selected
    else:
        d,context=_additional_owner(request.param,tmp_path,monkeypatch)
        action=d.reject
    qt_test_scope.show(d,size=(min(d.width(),1500),min(max(d.height(),620),900)))
    finished=[]
    d.finished.connect(finished.append)
    yield NS(d=d,context=context,action=action,finished=finished,scope=qt_test_scope,kind=request.param)
    for r in d.findChildren(Reading):
        r.refuse=False
        r.close()
    if request.param.startswith("character-"):
        d.timer.stop()
        d._dirty=False  # Temporary fixture cleanup, never an acceptance path.
    QDialog.done(d,QDialog.Rejected)
    tag_editor.reset_default_tag_appearance_service()


def assert_returned(o):
    assert not o.d.isVisible()
    if o.kind!="character-edit":
        expected=QDialog.Accepted if o.kind in {"exclusion","broader","discovery"} else QDialog.Rejected
        assert o.finished==[expected]


def test_actual_selector_refusal_does_not_set_a_staged_return(vocabulary_owner):
    o=vocabulary_owner
    r=Reading(o.d,"collectigenLearningLibraryOwner")
    o.action()
    assert not o.finished and o.d.isVisible()
    if o.kind=="broader":assert o.d._selected_source_key==""
    if o.kind=="discovery":assert o.d.selected_candidate is None
    r.refuse=False
    r.close()
    assert not o.finished
    o.action()
    assert_returned(o)


def test_real_failed_note_save_then_readback_and_deliberate_return(vocabulary_owner,library,monkeypatch):
    o=vocabulary_owner
    guide,lib=read(o.d,library)
    lib._reader.close()
    lib.notes_button.click()
    note="Synthetic "+o.context+" note"
    QTest.keyClicks(lib.note,note)
    monkeypatch.setattr(QMessageBox,"warning",lambda *a,**k:QMessageBox.Cancel)
    save_note=library[0].save_note
    def fail(*a,**k):raise OSError("Synthetic note store failure")
    monkeypatch.setattr(library[0],"save_note",fail)
    lib.save_note_button.click()
    wait_for(lambda:lib._task is None)
    o.action()
    assert lib._note_dirty() and not o.finished and o.d.isVisible()
    monkeypatch.setattr(library[0],"save_note",save_note)
    lib.save_note_button.click()
    wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note(lib._current.topic.topic_id)==note
    lib.close()
    guide.close()
    assert not o.finished
    o.action()
    assert_returned(o)


def test_fresh_owner_handlers_settle_reading_before_flags_callbacks_or_retirement(vocabulary_owner,monkeypatch):
    """Actual owner methods; no Core operation is permitted by this check."""
    o=vocabulary_owner
    d=o.d
    class CountedReading(Reading):
        attempts=0
        def closeEvent(self,event):
            self.attempts+=1
            super().closeEvent(event)
    reader=CountedReading(d,"collectigenLearningLibraryOwner")
    before={name:getattr(d,name,None) for name in ("choice","selected_candidate","_selected_source_key","approve_requested","selected_result_ids","base_approval_requested","create_requested","action","_selected_tag_id")}
    if o.kind in {"exclusion","broader","discovery"}:action=o.action
    elif o.kind=="merge":action=d.accept
    elif o.kind=="character-create":action=d._create_record
    elif o.kind=="character-edit":
        d.timer.start(60000)
        action=lambda:d.done(QDialog.Rejected)
    elif o.kind=="pack":action=d.accept
    elif o.kind=="alias":action=d._continue
    elif o.kind=="removed":
        import qt_app.tag_identity_review as m
        monkeypatch.setattr(m,"review_removed_identities",lambda *a,**k:pytest.fail("Restore operator reached"))
        action=d._restore
    elif o.kind in {"retired","active-detail"}:action=lambda:d._finish("keep")
    elif o.kind in {"reference","reference-create"}:action=d._resolve_exact_search
    elif o.kind=="builder":action=d._accept_preview
    elif o.kind=="expansion":action=d._accept_approval
    elif o.kind=="organization":action=d._request_create
    elif o.kind=="policy":action=d._accept
    elif o.kind=="vocabulary":action=d._create_category
    else:
        # Appearance's existing widget owns its saves; its new modal guide and
        # ordinary completion are covered by the visible/note-return cases.
        action=d.reject
    action()
    assert reader.attempts>0, "Fixture must reach the reading refusal, not an unrelated early exit"
    assert reader.isVisible() and d.isVisible() and not o.finished
    assert all(getattr(d,name,None)==value for name,value in before.items())
    if o.kind=="character-edit":assert d.timer.isActive()
    reader.refuse=False
    reader.close()
    assert d.isVisible() and not o.finished  # No queued replay.


@pytest.mark.parametrize("vocabulary_owner",["organization"],indirect=True)
def test_organization_confirmation_cannot_adopt_a_replaced_plan(vocabulary_owner,monkeypatch):
    o=vocabulary_owner
    import qt_app.tag_template_organization_dialog as m
    original=o.d.report
    def changed(*a,**k):
        o.d.report=object()
        return m.QMessageBox.Yes
    monkeypatch.setattr(m,"question_with_learning",changed)
    o.d._request_create()
    assert not o.d.create_requested and not o.finished
    o.d.report=original


@pytest.mark.parametrize("vocabulary_owner",["reference-create"],indirect=True)
@pytest.mark.parametrize("route",["button","f1"])
def test_creation_prompt_reading_returns_to_chooser_without_consent(vocabulary_owner,library,monkeypatch,route):
    """Drive the actual named confirmation; no identity operator is called."""
    o=vocabulary_owner
    import qt_app.tag_relationship_editor as m
    prompts=[]
    def read_instead(prompt):
        o.scope.show(prompt)
        prompts.append(prompt)
        assert prompt.textFormat()==Qt.PlainText
        assert "<b>exact synthetic</b>" in prompt.text()
        assert prompt.standardButton(prompt.defaultButton())==m.QMessageBox.Cancel
        if route=="button":
            button=next(b for b in prompt.buttons() if b.text().replace("&","")=="Read Creation Guide…")
            QTest.mouseClick(button,Qt.LeftButton)
        else:
            prompt.activateWindow()
            prompt.defaultButton().setFocus()
            wait_for(prompt.defaultButton().hasFocus)
            QTest.keyClick(prompt.defaultButton(),Qt.Key_F1)
        wait_for(lambda:o.d.help_button._help_dialog is not None and o.d.help_button._help_dialog.isVisible())
        return QDialog.Rejected
    monkeypatch.setattr(m.QMessageBox,"exec",read_instead)
    assert o.d._confirm_identity_creation("<b>exact synthetic</b>") is False
    assert len(prompts)==1 and not prompts[0].isVisible()
    guide=o.d.help_button._help_dialog
    assert o.d.help_button.learning_context=="tag-reference-selection"
    guide.close()
    assert not o.finished and o.d.isVisible()


@pytest.mark.parametrize("vocabulary_owner",["organization"],indirect=True)
@pytest.mark.parametrize("route",["button","f1"])
def test_organization_question_reading_declines_without_setting_transaction_intent(vocabulary_owner,library,monkeypatch,route):
    o=vocabulary_owner
    from PySide6.QtWidgets import QMessageBox
    def inspect(prompt):
        o.scope.show(prompt)
        if route=="button":
            QTest.mouseClick(next(b for b in prompt.buttons() if b.text().replace("&","")=="Read Guide…"),Qt.LeftButton)
        else:
            prompt.activateWindow()
            prompt.button(QMessageBox.No).setFocus()
            wait_for(prompt.button(QMessageBox.No).hasFocus)
            QTest.keyClick(prompt.button(QMessageBox.No),Qt.Key_F1)
        wait_for(lambda:o.d.help_button._help_dialog is not None and o.d.help_button._help_dialog.isVisible())
        assert not prompt.isVisible()
        return QDialog.Rejected
    monkeypatch.setattr(QMessageBox,"exec",inspect)
    o.d._request_create()
    assert not o.d.create_requested and not o.d.base_approval_requested and not o.finished
    o.d.help_button._help_dialog.close()


@pytest.mark.parametrize("vocabulary_owner",["removed","reference-create"],indirect=True)
@pytest.mark.parametrize("route",["button","f1"])
def test_restoration_warning_reading_is_not_restore_consent(vocabulary_owner,library,tmp_path,monkeypatch,route):
    o=vocabulary_owner
    from core import TagDatabase,TagRecord,RemovedTagArchive
    from core.confirmed_tag_identity import ConfirmedTagIdentityEntry
    from qt_app import tag_identity_review as m
    knowledge=TagDatabase(tmp_path/"confirmation-tags.json")
    record=TagRecord("synthetic-confirmation-removed","Removed synthetic record")
    archive=RemovedTagArchive(id="synthetic-confirmation-archive",removed_at="2026-08-07T12:00:00+00:00",source="synthetic_guidance",reason="Synthetic recovery",removed_tags=[record.to_dict()],recovery_kinds={record.id:"archived_user"})
    knowledge.removed_tag_ids.add(record.id)
    knowledge.removed_tag_archives[archive.id]=archive
    recovery=m.removed_identity_record(knowledge,record.id)
    entry=ConfirmedTagIdentityEntry(record.display,record.display.casefold(),"tombstone",stable_id=record.id)
    def inspect(prompt):
        o.scope.show(prompt)
        assert prompt.textFormat()==Qt.PlainText
        if route=="button":
            QTest.mouseClick(next(b for b in prompt.buttons() if b.text().replace("&","")=="Read Restoration Guide…"),Qt.LeftButton)
        else:
            prompt.activateWindow()
            prompt.defaultButton().setFocus()
            wait_for(prompt.defaultButton().hasFocus)
            QTest.keyClick(prompt.defaultButton(),Qt.Key_F1)
        wait_for(lambda:o.d.help_button._help_dialog is not None and o.d.help_button._help_dialog.isVisible())
        assert not prompt.isVisible()
        return QDialog.Rejected
    monkeypatch.setattr(m.QMessageBox,"exec",inspect)
    assert not m.confirm_removed_identity_restoration(o.d,(entry,),{record.id:recovery},continuation="Synthetic caller remains separate.",help_button=o.d.help_button)
    assert record.id in knowledge.removed_tag_ids and not o.finished
    o.d.help_button._help_dialog.close()


@pytest.mark.parametrize("theme",["light","dark"])
def test_visible_selector_exact_f1_full_guide_note_and_return(vocabulary_owner,library,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=vocabulary_owner
    d=o.d
    apply_theme(o.scope.app,theme)
    group=theme+"-"+o.context+"-"+o.kind
    capture(d,group,"01_real_source_selector")
    d.activateWindow()
    d.help_button.setFocus()
    wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
    assert d.help_button._help_dialog.windowModality()==Qt.WindowModal
    d.help_button._help_dialog.close()
    guide,lib=read(d,library)
    assert lib._context==o.context
    scroll(lib._reader.guide,lib._reader,group,"02_full_applicable_guide")
    lib._reader.close()
    lib.notes_button.click()
    note="Synthetic visible "+o.context+" note"
    QTest.keyClicks(lib.note,note)
    lib.save_note_button.click()
    wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note(lib._current.topic.topic_id)==note
    capture(lib,group,"03_saved_independent_note")
    lib.close()
    guide.close()
    assert not o.finished
    o.action()
    assert_returned(o)
