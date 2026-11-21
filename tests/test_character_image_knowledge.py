from __future__ import annotations

import json
from dataclasses import replace
from unittest.mock import Mock

import pytest

from core import (
    CharacterAnnotation,
    CharacterDatabase,
    CharacterImageKnowledgeService,
    ImageAnnotation,
    TagDatabase,
)
from core.entity_tag_relationships import EntityTagChange,stage_entity_tag_changes
from core.character_relationships import character_relationship_index
from core.knowledge_relationships import KnowledgeRelationship,RelationshipEndpoint
from core.related_tag_suggestions import RelatedTagSuggestionService


def _linked_character_knowledge(tmp_path):
    tags=TagDatabase(tmp_path/"tags.json")
    source_tag=tags.add_known_tag(
        "Example Work",category="copyright_series",
    )
    hero_tag=tags.add_known_tag(
        "Example Hero",category="character_identity",
    )
    rival_tag=tags.add_known_tag(
        "Example Rival",category="character_identity",
    )
    outfit_tag=tags.add_known_tag(
        "Winter Outfit",category="character_outfit",
    )
    characters=CharacterDatabase(tmp_path/"characters")
    characters.load()
    source=characters.add_series("Example Work")
    hero=characters.add_character("Example Hero",series_id=source.id)
    rival=characters.add_character("Example Rival",series_id=source.id)
    outfit=characters.add_outfit(
        "Winter Outfit",character_ids=[hero.id],series_id=source.id,
    )
    source.knowledge_tag={"tag_id":source_tag.id,"status":"reviewed"}
    hero.knowledge_tag={"tag_id":hero_tag.id,"status":"reviewed"}
    rival.knowledge_tag={"tag_id":rival_tag.id,"status":"reviewed"}
    outfit.knowledge_tag={"tag_id":outfit_tag.id,"status":"reviewed"}
    return (
        tags,characters,source,hero,rival,outfit,
        source_tag,hero_tag,rival_tag,outfit_tag,
    )


def test_multiple_character_identity_tags_offer_one_source_without_assigning_owner(
    tmp_path,
):
    (
        tags,characters,_source,hero,rival,_outfit,
        source_tag,hero_tag,rival_tag,_outfit_tag,
    )=_linked_character_knowledge(tmp_path)
    annotation=ImageAnnotation("example.png")
    before=annotation.to_dict()

    view=CharacterImageKnowledgeService(tags,characters).analyze(
        annotation,[hero_tag.display,rival_tag.display,hero_tag.display],
    )

    assert view.identity_count==2
    assert view.ownership_state=="Ownership not specified"
    assert view.suggested_tag_ids==(source_tag.id,)
    assert view.suggested_values==(source_tag.display,)
    assert {
        (fact.linked_id,fact.role,fact.link_state)
        for fact in view.facts
    }=={
        (hero.id,"character_identity","Reviewed reusable link"),
        (rival.id,"character_identity","Reviewed reusable link"),
    }
    assert not view.legacy_contexts
    assert annotation.to_dict()==before


def test_legacy_character_context_offers_reviewed_tags_without_rewriting_record(
    tmp_path,
):
    (
        tags,characters,source,hero,_rival,outfit,
        source_tag,hero_tag,_rival_tag,outfit_tag,
    )=_linked_character_knowledge(tmp_path)
    annotation=ImageAnnotation("legacy.png")
    annotation.source["character_type"]="Known character"
    annotation.characters=[CharacterAnnotation.from_dict({
        "id":"stable-owner-id",
        "slot":3,
        "character_id":hero.id,
        "role":"foreground_subject",
        "outfit_ids":[outfit.id],
        "tags":{
            "appearance":["blue eyes"],
            "future_group":["future owned fact"],
        },
        "future_owner_field":{"keep":True},
    },1)]
    before=annotation.to_dict()

    view=CharacterImageKnowledgeService(tags,characters).analyze(
        annotation,[],
    )

    assert view.suggested_tag_ids==(
        hero_tag.id,source_tag.id,outfit_tag.id,
    )
    assert view.suggested_values==(
        hero_tag.display,source_tag.display,outfit_tag.display,
    )
    assert view.ownership_state=="1 retained ownership context"
    assert len(view.legacy_contexts)==1
    context=view.legacy_contexts[0]
    assert context.assignment_id=="stable-owner-id"
    assert context.slot==3
    assert context.identity==hero.name
    assert context.source==source.name
    assert context.outfits==(outfit.name,)
    assert context.role=="foreground_subject"
    assert context.owned_tags==("blue eyes","future owned fact")
    assert context.suggested_tag_ids==(
        hero_tag.id,source_tag.id,outfit_tag.id,
    )
    assert context.state=="Reviewed Character Tags available"
    assert annotation.to_dict()==before


def test_missing_and_role_only_legacy_contexts_remain_visible_without_tag_guesses(
    tmp_path,
):
    tags=TagDatabase(tmp_path/"tags.json")
    characters=CharacterDatabase(tmp_path/"characters")
    characters.load()
    annotation=ImageAnnotation("legacy.png")
    annotation.characters=[
        CharacterAnnotation(
            id="missing-character",slot=1,character_id="removed-record",
        ),
        CharacterAnnotation(
            id="role-only",slot=2,role="background",
        ),
    ]
    before=annotation.to_dict()

    view=CharacterImageKnowledgeService(tags,characters).analyze(
        annotation,[],
    )

    assert not view.facts
    assert not view.suggested_tag_ids
    assert [context.state for context in view.legacy_contexts]==[
        "Missing reusable Character record",
        "Retained compatibility role",
    ]
    assert view.ownership_state=="2 retained ownership contexts"
    assert annotation.to_dict()==before


def test_conflicting_reusable_link_is_reported_but_not_suggested(tmp_path):
    tags=TagDatabase(tmp_path/"tags.json")
    source_tag=tags.add_known_tag(
        "Shared Source",category="copyright_series",
    )
    hero_tag=tags.add_known_tag(
        "Example Hero",category="character_identity",
    )
    characters=CharacterDatabase(tmp_path/"characters")
    characters.load()
    source=characters.add_series("First Source")
    conflict=characters.add_series("Second Source")
    hero=characters.add_character("Example Hero",series_id=source.id)
    source.knowledge_tag={"tag_id":source_tag.id,"status":"reviewed"}
    conflict.knowledge_tag={"tag_id":source_tag.id,"status":"reviewed"}
    hero.knowledge_tag={"tag_id":hero_tag.id,"status":"reviewed"}
    service=CharacterImageKnowledgeService(tags,characters)

    missing_view=service.analyze(
        ImageAnnotation("example.png"),[hero_tag.display],
    )
    present_view=service.analyze(
        ImageAnnotation("example.png"),[source_tag.display],
    )

    assert not missing_view.suggested_tag_ids
    assert present_view.facts[0].link_state=="Conflicting reusable links"


def test_image_knowledge_uses_canonical_entity_tag_without_stored_inline_projection(tmp_path):
    tags=TagDatabase(tmp_path/"tags.json")
    hero_tag=tags.add_known_tag("Canonical Hero",category="character_identity")
    characters=CharacterDatabase(tmp_path/"characters")
    hero=characters.add_character("Typed Hero")
    payload,_relationship_ids=stage_entity_tag_changes(
        characters.default_relationship_path,
        characters.relationship_path,
        (EntityTagChange(
            "character",hero.id,hero_tag.id,hero.name,hero_tag.display,
            source="test_review",basis="manual_review",
        ),),
    )
    characters.relationship_path.write_text(
        json.dumps(payload)+"\n",encoding="utf-8",
    )
    characters.load()

    view=CharacterImageKnowledgeService(tags,characters).analyze(
        ImageAnnotation("example.png"),[hero_tag.display],
    )

    stored=json.loads(characters.characters_path.read_text(encoding="utf-8"))
    stored_hero=next(item for item in stored["characters"] if item["id"]==hero.id)
    assert "knowledge_tag" not in stored_hero
    assert characters.characters[hero.id].knowledge_tag["tag_id"]==hero_tag.id
    assert len(view.facts)==1
    assert view.facts[0].linked_id==hero.id
    assert view.facts[0].link_state=="Reviewed reusable link"


def _automatic_character_knowledge(tmp_path):
    fixture=_linked_character_knowledge(tmp_path)
    tags,characters,source,hero,*_=fixture
    relation=KnowledgeRelationship(
        id="reviewed-hero-source",kind="character_source",
        endpoints=(RelationshipEndpoint("character",hero.id,hero.name),
                   RelationshipEndpoint("character_source",source.id,source.name)),
        reviewed=True,source="synthetic_review",layer="user",
    )
    characters._character_relationship_index=character_relationship_index((relation,))
    return fixture,relation


@pytest.mark.parametrize("state",("normal","redirect","collision","missing"))
def test_character_view_obeys_stored_identity_before_historical_name(tmp_path,state):
    (tags,characters,_source,hero,_rival,_outfit,_source_tag,hero_tag,rival_tag,_)=_linked_character_knowledge(tmp_path)
    raw=rival_tag.display if state in {"collision","missing"} else "old hero spelling"
    annotation=ImageAnnotation("example.png",sdxl_tags=[raw])
    stable_id=hero_tag.id
    if state=="redirect":
        tags.merged_tag_ids["former-hero-id"]=hero_tag.id
        stable_id="former-hero-id"
    if state=="missing":
        stable_id="missing-hero-id"
    annotation.tag_identities={raw.casefold():stable_id}
    before=annotation.to_dict()
    view=CharacterImageKnowledgeService(tags,characters).analyze(annotation,[raw])
    assert [fact.linked_id for fact in view.facts]==([] if state=="missing" else [hero.id])
    assert annotation.to_dict()==before


@pytest.mark.parametrize("hold",(
    "none","compatibility","unreviewed","disabled","conflicting",
    "unlinked_source","absent","ignored","global_ignore","conflict","policy",
    "source_collision","root_absent",
))
def test_automatic_character_source_requires_reviewed_permitted_exact_path(tmp_path,hold):
    fixture,relation=_automatic_character_knowledge(tmp_path)
    tags,characters,source,hero,_rival,_outfit,source_tag,hero_tag,*_=fixture
    if hold=="compatibility":
        characters._character_relationship_index={}
    elif hold in {"unreviewed","disabled"}:
        relation=replace(relation,reviewed=hold!="unreviewed",disabled=hold=="disabled")
        characters._character_relationship_index=character_relationship_index((relation,))
    elif hold=="conflicting":
        other=replace(relation,id="other-source",endpoints=(relation.endpoints[0],RelationshipEndpoint("character_source","other","Other")))
        characters._character_relationship_index=character_relationship_index((relation,other))
    elif hold=="unlinked_source":
        source.knowledge_tag={}
    elif hold=="source_collision":
        collision=tags.add_known_tag("Other Work",category="copyright_series")
        collision.display=source_tag.display
        tags._rebuild_lookup()
    annotation=ImageAnnotation("example.png",sdxl_tags=[hero_tag.display])
    if hold=="absent":annotation.confirmed_absent=[source_tag.display]
    if hold=="root_absent":annotation.confirmed_absent=[hero_tag.display]
    if hold=="ignored":annotation.source["rejected_tags"]=[source_tag.display]
    engine=Mock(); engine.is_evidence_rejected.return_value=hold=="global_ignore"
    conflict=Mock(return_value=["synthetic conflict"] if hold=="conflict" else [])
    policy=RelatedTagSuggestionService(tags,None,characters).consumer_policies
    if hold=="policy":
        policy=Mock(); policy.resolve.return_value=Mock(failed_closed=False,permits_fact_expansion=False)
    before=annotation.to_dict()
    targets=CharacterImageKnowledgeService(tags,characters).automatic_source_tags(
        annotation,annotation.sdxl_tags,consumer_policies=policy,
        automation_engine=engine,conflict_check=conflict,
    )
    assert [tag.id for tag in targets]==([source_tag.id] if hold=="none" else [])
    assert annotation.to_dict()==before


def _automatic_editor(monkeypatch,tmp_path,*,source_enabled=True,description=None,tracked_sentence=""):
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication
    from core import ImageRecord
    import qt_app.image_data_editor as module
    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(module,"CATEGORIES_PATH",tmp_path/"categories.json")
    fixture,_relation=_automatic_character_knowledge(tmp_path)
    tags,characters,_source,_hero,_rival,_outfit,source_tag,hero_tag,*_=fixture
    tags.save()
    image=tmp_path/"automatic.png"; image.write_bytes(b"synthetic image")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=[hero_tag.display]
    record.annotation.plain_language=(description if description is not None else ["A chibi figure wears a pink jacket."])
    if tracked_sentence:
        record.annotation.source["character_description_autofill"]={"version":1,"enabled":True,"sentence":tracked_sentence}
    record.annotation.source["raw_ai_fixture"]={"caption":"Exact original AI response","future":[1,2]}
    if not source_enabled:
        record.annotation.source["character_source_autofill"]={"version":1,"enabled":False,"excluded_tag_ids":[],"future":"retained"}
    record.save_sidecar(knowledge=tags)
    editor=module.ImageDataEditor(
        record,knowledge=tags,characters=characters,allow_ai=False,
        image_knowledge_only=True,preview_image=QImage(1,1,QImage.Format_RGB32),
    )
    return app,module,editor,fixture


@pytest.mark.parametrize("before,after,discarded",(
    ("Example Hero from Example Work wears a pink jacket.","The character wears a pink jacket.",0),
    ("Example Hero's jacket is pink.","The character's jacket is pink.",0),
    ("A character named Example Hero wears a jacket.","A character wears a jacket.",0),
    ("The image depicts Example Hero from Example Work.\nThe jacket is pink.","The jacket is pink.",1),
    ("Example Hero (from Example Work) wears a jacket.","The character wears a jacket.",0),
    ("The image uses the Example Work aesthetic.\nThe jacket is pink.","The jacket is pink.",1),
    ("The Example Heroine stands outside.","The Example Heroine stands outside.",0),
    ("EXAMPLE_HERO is smiling.\n\nHer jacket is pink.","The character is smiling.\n\nHer jacket is pink.",0),
    ("An Example Hero-inspired outfit is shown.\nThe jacket is pink.","The jacket is pink.",1),
    ("Example Hero from Example Work's universe wears a jacket.","",1),
    ("Example Hero from Example Work and another series is shown.","",1),
    ("Example Hero from Example Work series wears a jacket.","The character wears a jacket.",0),
    ("Her name is Example Hero.\nHer jacket is pink.","Her jacket is pink.",1),
))
def test_clear_character_description_preserves_sentences(before,after,discarded):
    from core.character_image_knowledge import clear_character_description
    result,changed,removed=clear_character_description(before,("Example Hero",),("Example Work",))
    assert result==after
    assert len(removed)==discarded
    assert clear_character_description(result,("Example Hero",),("Example Work",))==(result,(),())


def test_clear_character_plan_resolves_roles_aliases_and_description_only_names(tmp_path):
    fixture=_linked_character_knowledge(tmp_path)
    tags,characters,_source,_hero,_rival,_outfit,source_tag,hero_tag,_rival_tag,outfit_tag=fixture
    hero_tag.aliases=["Hero Alias"]; tags._rebuild_lookup()
    annotation=ImageAnnotation("synthetic.png",sdxl_tags=["old name",outfit_tag.display])
    annotation.tag_identities={"old name":hero_tag.id}
    before=annotation.to_dict()
    plan=CharacterImageKnowledgeService(tags,characters).identity_clear_plan(
        annotation,annotation.sdxl_tags,"Hero Alias from Example Work wears a coat.",
    )
    assert plan.removed_tags==("old name",)
    assert plan.description=="The character wears a coat."
    assert source_tag.display in plan.rejected_tags
    assert outfit_tag.display not in plan.rejected_tags
    assert annotation.to_dict()==before
    plan=CharacterImageKnowledgeService(tags,characters).identity_clear_plan(
        ImageAnnotation("synthetic.png"),[],"Example Hero wears a coat.",
    )
    assert plan.description=="The character wears a coat."


def test_clear_character_plan_keeps_generic_and_ambiguous_aliases(tmp_path):
    fixture=_linked_character_knowledge(tmp_path)
    tags,characters,_source,hero,rival,_outfit,_source_tag,hero_tag,*_=fixture
    hero.aliases=["May","Red","Shared Alias"]
    rival.aliases=["Shared Alias"]
    hero_tag.aliases=["Red"]
    tags._rebuild_lookup()
    text="Example Hero wears a coat.\nRed is used for the coat.\nMay brings flowers.\nShared Alias is written on a sign."
    plan=CharacterImageKnowledgeService(tags,characters).identity_clear_plan(
        ImageAnnotation("synthetic.png"),[hero_tag.display],text,
    )
    assert plan.description==text.replace("Example Hero","The character")


def test_clear_character_description_ignore_can_be_restored_before_save(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog
    app,_module,editor,_fixture=_automatic_editor(monkeypatch,tmp_path,
        description=["Example Hero wears a jacket!"])
    try:
        original=editor.prose.toPlainText()
        editor.clear_character_identity_button.click()
        assert editor.pending_ignored_descriptions
        assert editor._restore_image_ignores([],original.splitlines())
        assert not editor.pending_ignored_descriptions
    finally:
        editor.done(QDialog.Rejected); app.processEvents()


def test_clear_character_identity_retains_secondary_context_facts(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog
    from core import ImageContextAnnotation
    app,_module,editor,fixture=_automatic_editor(monkeypatch,tmp_path)
    tags=fixture[0]; hero_tag=fixture[7]
    appearance=tags.add_known_tag("pink jacket",category="clothing")
    editor.current_tags.add(appearance.display)
    editor._working_tag_identities[hero_tag.display.casefold()]=hero_tag.id
    context=ImageContextAnnotation(kind="depicted_in_picture",owner_kind="tag",owner_id=hero_tag.id,
        owner_label=hero_tag.display,label="Inside the framed painting",tags=[appearance.display],extra_fields={"future":12})
    editor._working_contexts=[context]
    try:
        editor.clear_character_identity_button.click()
        assert editor._working_contexts[0].owner_kind==""
        assert editor._working_contexts[0].label=="Inside the framed painting"
        assert editor._working_contexts[0].tags==[appearance.display]
        assert editor._working_contexts[0].extra_fields=={"future":12}
        assert editor._save_record()
        assert editor.record.annotation.contexts[0].owner_kind==""
        assert editor.record.annotation.contexts[0].tags==[appearance.display]
    finally:
        editor.done(QDialog.Rejected); app.processEvents()


@pytest.mark.parametrize("theme",("light","dark"))
def test_clear_character_identity_1080p_states(monkeypatch,tmp_path,theme):
    import hashlib
    import os
    from pathlib import Path
    import subprocess
    from PySide6.QtGui import QFont,QFontDatabase
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog,QPushButton
    from qt_app.theme import apply_theme
    app,_module,editor,_fixture=_automatic_editor(monkeypatch,tmp_path,
        description=["Example Hero wears a pink jacket.","The image uses the Example Work aesthetic.","The background is white."])
    old_style=app.styleSheet(); old_palette=app.palette(); old_font=app.font()
    output=os.environ.get("COLLECTIGEN_IDENTITY_CLEAR_VISUAL_DIR")
    captures=[]
    try:
        if os.name=="nt":
            for filename in ("segoeui.ttf","segoeuib.ttf"):
                font_id=QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/filename))
                assert font_id>=0
            app.setFont(QFont("Segoe UI",10))
        apply_theme(app,theme)
        editor.prepare_action_bar.layout().addWidget(QPushButton("Re-run Preparation…"))
        editor.prepare_action_bar.show()
        editor.resize(1180,760); editor.show(); QTest.qWait(120)
        for state in ("before","cleared","undo"):
            if state=="cleared":editor.clear_character_identity_button.click()
            elif state=="undo":editor.undo_tag_button.click()
            editor.tabs.setCurrentWidget(editor.character_tab)
            QTest.qWait(120)
            if output:
                directory=Path(output); directory.mkdir(parents=True,exist_ok=True)
                target=directory/f"{theme}-{state}.png"
                assert editor.grab().save(str(target))
                captures.append(str(target))
            assert editor.size().width()==1180 and editor.size().height()==760, (
                state,editor.minimumSizeHint(),editor.editor_header.minimumSizeHint(),
                [(editor.layout().itemAt(i).widget().metaObject().className(),editor.layout().itemAt(i).minimumSize())
                 if editor.layout().itemAt(i).widget() else ("layout",editor.layout().itemAt(i).minimumSize())
                 for i in range(editor.layout().count())],
            )
            assert editor.clear_character_identity_button.isVisible()==(state!="cleared")
            if state!="cleared":
                assert editor.clear_character_identity_button.width()>=editor.clear_character_identity_button.minimumSizeHint().width()
            assert editor.save_button.isVisible() and editor.undo_tag_button.isVisible()
        if output:
            root=Path(__file__).resolve().parents[1]
            inputs=("core/character_image_knowledge.py","qt_app/image_data_editor.py","tests/test_character_image_knowledge.py")
            import version
            report={"captures":captures,"viewport":[1180,760],"application_version":version.APP_TITLE,
                    "git_revision":subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip(),
                    "source_hashes":{name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in inputs},
                    "runner_hash":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
            (Path(output)/f"{theme}-report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    finally:
        editor.done(QDialog.Rejected); app.processEvents()
        app.setPalette(old_palette); app.setStyleSheet(old_style); app.setFont(old_font)


def test_identity_clear_visibility_tracks_section_and_clearable_data(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog
    app,_module,editor,fixture=_automatic_editor(monkeypatch,tmp_path)
    try:
        editor.show(); app.processEvents()
        button=editor.clear_character_identity_button
        assert not button.isVisible()
        editor.tabs.setCurrentWidget(editor.character_tab)
        assert button.isVisible()
        assert editor.character_tab.isAncestorOf(button)
        button.click()
        editor.tabs.setCurrentWidget(editor.character_tab)
        assert not button.isVisible()
        # Outfit facts and anonymous subjects are deliberately retained by Clear.
        editor.current_tags.add(fixture[9].display)
        editor._refresh_tag_lists()
        assert not button.isVisible()
        editor.prose.setPlainText("Example Hero wears a coat.")
        assert button.isVisible()
        editor.tabs.setCurrentWidget(editor.description_tab)
        assert not button.isVisible()
        editor.prose.setPlainText("A figure wears a coat.")
        editor.tabs.setCurrentWidget(editor.character_tab)
        assert not button.isVisible()
        editor._working_characters=[CharacterAnnotation(id="subject",slot=1,character_id=fixture[3].id)]
        editor._refresh_character_view()
        assert button.isVisible()
        editor.knowledge=None
        editor._refresh_identity_clear_visibility()
        assert not button.isVisible()
    finally:
        editor.done(QDialog.Rejected); app.processEvents()


def test_clear_descriptions_is_confirmed_scoped_and_natively_undoable(monkeypatch,tmp_path):
    import copy
    from PySide6.QtWidgets import QDialog,QMessageBox
    from core import ImageContextAnnotation
    app,module,editor,fixture=_automatic_editor(monkeypatch,tmp_path)
    try:
        editor.show(); editor.tabs.setCurrentWidget(editor.description_tab); app.processEvents()
        before_text=editor.prose.toPlainText()
        before_record=copy.deepcopy(editor.record.annotation.to_dict())
        before_bytes=editor.record.sidecar_path.read_bytes()
        before_tags=editor.current_tags.to_list()
        editor._working_contexts=[ImageContextAnnotation(
            kind="depicted_in_picture",label="Framed picture",extra_fields={"future":12},
        )]
        before_contexts=copy.deepcopy(editor._working_contexts)
        assert not hasattr(editor,"clear_confirmed_button")
        assert editor.description_edit_actions_button.isVisible()
        assert editor.clear_descriptions_action.isVisible()

        def cancel(dialog):
            assert dialog.defaultButton() is dialog.button(QMessageBox.Cancel)
            assert "Tags, character and object data" in dialog.informativeText()
            dialog.button(QMessageBox.Cancel).click()
            return 0
        monkeypatch.setattr(module.QMessageBox,"exec",cancel)
        editor.clear_descriptions_action.trigger()
        assert editor.prose.toPlainText()==before_text

        def confirm(dialog):
            next(button for button in dialog.buttons()
                 if dialog.buttonRole(button)==QMessageBox.DestructiveRole).click()
            return 0
        monkeypatch.setattr(module.QMessageBox,"exec",confirm)
        editor.clear_descriptions_action.trigger(); app.processEvents()
        assert editor.prose.toPlainText()==""
        assert not editor.clear_descriptions_action.isVisible()
        assert editor.undo_description_action.isVisible()
        assert editor.undo_description_action.isEnabled()
        assert editor.has_unsaved_changes()
        assert editor.current_tags.to_list()==before_tags
        assert editor._working_contexts==before_contexts
        assert editor.record.annotation.to_dict()==before_record
        assert editor.record.sidecar_path.read_bytes()==before_bytes
        assert not editor.automatic_character_description.isChecked()
        editor._refresh_tag_lists()
        assert editor.prose.toPlainText()==""
        editor.undo_description_action.trigger(); app.processEvents()
        assert editor.prose.toPlainText()==before_text
        assert editor.clear_descriptions_action.isVisible()
    finally:
        editor.done(QDialog.Rejected); app.processEvents()


def test_clear_descriptions_saves_only_prose_and_preserves_evidence(monkeypatch,tmp_path):
    import copy
    from PySide6.QtWidgets import QDialog,QMessageBox
    from core import ImageRecord
    app,module,editor,fixture=_automatic_editor(monkeypatch,tmp_path)
    try:
        before_tags=editor.current_tags.to_list()
        before_evidence=copy.deepcopy(editor.record.annotation.source["raw_ai_fixture"])
        image=editor.record.image_path
        def confirm(dialog):
            next(button for button in dialog.buttons()
                 if dialog.buttonRole(button)==QMessageBox.DestructiveRole).click()
            return 0
        monkeypatch.setattr(module.QMessageBox,"exec",confirm)
        editor._clear_confirmed_descriptions()
        assert editor._save_record()
        reopened=ImageRecord(image)
        assert not reopened.annotation.plain_language
        assert reopened.annotation.sdxl_tags==before_tags
        assert reopened.annotation.source["raw_ai_fixture"]==before_evidence
        assert not reopened.annotation.source["character_description_autofill"]["enabled"]
    finally:
        editor.done(QDialog.Rejected); app.processEvents()


def test_clear_character_identity_is_one_undoable_staged_edit(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog
    app,_module,editor,fixture=_automatic_editor(monkeypatch,tmp_path,
        description=["Example Hero wears a pink jacket.","The background is white."])
    tags,_characters,_source,hero,_rival,outfit,_source_tag,_hero_tag,*_=fixture
    appearance=tags.add_known_tag("pink jacket",category="clothing")
    editor.current_tags.add(appearance.display)
    owner=CharacterAnnotation(slot=1,character_id=hero.id,outfit_ids=[outfit.id],role="foreground",
                              tags={"clothing":[appearance.display]},extra_fields={"future":"keep"})
    editor._working_characters=[owner]
    editor._character_ownership_changes[appearance.id]={"display":appearance.display,"owned":True,"role":"appearance"}
    before_text=editor.prose.toPlainText(); before_tags=editor.current_tags.to_list()
    original=editor.record.annotation.to_dict(); original_bytes=editor.record.sidecar_path.read_bytes()
    try:
        editor.clear_character_identity_button.click()
        assert editor.current_tags.to_list()==[appearance.display]
        assert editor.prose.toPlainText()=="The character wears a pink jacket.\nThe background is white."
        cleared=editor._working_characters[0]
        assert cleared.character_id is None
        assert cleared.outfit_ids==[outfit.id] and cleared.extra_fields==owner.extra_fields
        assert cleared.tags==owner.tags and cleared.role==owner.role and cleared.id==owner.id
        assert editor._character_ownership_changes[appearance.id]["owned"]
        assert editor.record.annotation.to_dict()==original
        assert editor.record.sidecar_path.read_bytes()==original_bytes
        assert not editor.automatic_character_description.isChecked()
        assert not editor.automatic_character_sources.isChecked()
        assert editor.undo_tag_button.text()=="Undo Identity Clear"
        editor.undo_tag_button.click()
        assert editor.current_tags.to_list()==before_tags
        assert editor.prose.toPlainText()==before_text
        assert editor._working_characters[0].to_dict()==owner.to_dict()
        assert not editor.pending_ignored_tags and not editor.pending_ignored_descriptions
    finally:
        editor.done(QDialog.Rejected); app.processEvents()


def test_clear_character_identity_survives_save_reopen_and_failed_write(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog
    from core import ImageRecord
    app,module,editor,fixture=_automatic_editor(monkeypatch,tmp_path)
    image=editor.record.image_path
    original=editor.record.annotation.to_dict(); original_bytes=editor.record.sidecar_path.read_bytes()
    real_save=editor.record.save
    monkeypatch.setattr(module.QMessageBox,"critical",lambda *_a:None)
    try:
        editor.clear_character_identity_button.click()
        monkeypatch.setattr(editor.record,"save",Mock(side_effect=OSError("synthetic refusal")))
        assert not editor._save_record()
        assert editor.record.annotation.to_dict()==original
        assert editor.record.sidecar_path.read_bytes()==original_bytes
        assert not editor.current_tags.to_list()
        monkeypatch.setattr(editor.record,"save",real_save)
        assert editor._save_record()
        assert editor.record.annotation.source["raw_ai_fixture"]==original["source"]["raw_ai_fixture"]
        assert not editor.record.caption_path.exists()
    finally:
        editor.done(QDialog.Rejected); app.processEvents()
    reopened=module.ImageDataEditor(ImageRecord(image),knowledge=fixture[0],characters=fixture[1],
                                  allow_ai=False,image_knowledge_only=True)
    try:
        assert not reopened.current_tags.to_list()
        assert reopened.prose.toPlainText()=="A chibi figure wears a pink jacket."
        assert not reopened.automatic_character_description.isChecked()
        assert not reopened.automatic_character_sources.isChecked()
        assert not reopened.has_unsaved_changes()
        assert fixture[6].display.casefold() in reopened._ignored_tags()
        assert fixture[7].display.casefold() in reopened._ignored_tags()
    finally:
        reopened.done(QDialog.Rejected); app.processEvents()


@pytest.mark.parametrize("removal",("remove","undo","ignore"))
def test_automatic_source_user_override_survives_save_and_reopen(monkeypatch,tmp_path,removal):
    from PySide6.QtWidgets import QDialog
    from core import ImageRecord
    app,module,editor,fixture=_automatic_editor(monkeypatch,tmp_path)
    tags,characters,_source,_hero,_rival,_outfit,source_tag,hero_tag,*_=fixture
    image=editor.record.image_path
    original=editor.record.sidecar_path.read_bytes()
    raw=editor.record.annotation.source["raw_ai_fixture"].copy()
    try:
        assert source_tag.display in editor.current_tags
        assert source_tag.display not in editor.record.annotation.sdxl_tags
        assert editor.record.sidecar_path.read_bytes()==original
        assert "source Tag(s) added automatically" in editor.character_summary.text()
        assert "Example Hero from Example Work" in editor.prose.toPlainText()
        assert editor.prose.toPlainText().endswith("A chibi figure wears a pink jacket.")
        if removal=="remove":editor._remove_chip_tag(source_tag.display)
        elif removal=="ignore":editor._remove_and_ignore_chip_tag(source_tag.display)
        else:editor._undo_tag_change()
        editor._refresh_tag_lists()
        assert source_tag.display not in editor.current_tags
        assert editor._save_record()
        assert editor.record.annotation.source["raw_ai_fixture"]==raw
        assert not editor.record.caption_path.exists()
    finally:
        editor.done(QDialog.Rejected); app.processEvents()
    reopened=module.ImageDataEditor(
        ImageRecord(image),knowledge=tags,characters=characters,allow_ai=False,
        image_knowledge_only=True,
    )
    try:
        assert source_tag.display not in reopened.current_tags
        assert hero_tag.display in reopened.current_tags
        assert not reopened.has_unsaved_changes()
        assert reopened.record.annotation.source["raw_ai_fixture"]==raw
    finally:
        reopened.done(QDialog.Rejected); app.processEvents()


def test_automatic_source_honors_pending_ignore_by_alias(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog
    app,_module,editor,fixture=_automatic_editor(monkeypatch,tmp_path,source_enabled=False)
    tags,*_=fixture
    source_tag=fixture[6]
    try:
        source_tag.aliases=["old source alias"]
        tags._rebuild_lookup()
        editor.pending_ignored_tags["old source alias"]="old source alias"
        editor.automatic_character_sources.setChecked(True)
        assert source_tag.display not in editor.current_tags
        assert "Example Work" not in editor.prose.toPlainText()
    finally:
        editor.done(QDialog.Rejected); app.processEvents()


def test_automatic_character_additions_save_failure_preserves_all_pending_state(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog
    app,module,editor,fixture=_automatic_editor(monkeypatch,tmp_path)
    source_tag=fixture[6]
    original=editor.record.annotation.to_dict()
    original_bytes=editor.record.sidecar_path.read_bytes()
    monkeypatch.setattr(module.QMessageBox,"critical",lambda *_a:None)
    monkeypatch.setattr(editor.record,"save",Mock(side_effect=OSError("synthetic denied write")))
    try:
        editor.automatic_character_sources.setChecked(False)
        assert not editor._save_record()
        assert editor.record.annotation.to_dict()==original
        assert editor.record.sidecar_path.read_bytes()==original_bytes
        assert source_tag.display in editor.current_tags
        assert "Example Hero from Example Work" in editor.prose.toPlainText()
        assert editor.has_unsaved_changes()
        assert "synthetic denied write" in editor.save_status.text()
    finally:
        editor.done(QDialog.Rejected); app.processEvents()


def test_description_identity_edit_and_opt_out_survive_reopen(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog
    from core import ImageRecord
    app,module,editor,fixture=_automatic_editor(monkeypatch,tmp_path)
    image=editor.record.image_path
    corrected="My deliberately corrected character description.\nA chibi figure wears a pink jacket."
    try:
        editor.prose.setPlainText(corrected)
        assert not editor.automatic_character_description.isChecked()
        editor._refresh_tag_lists()
        assert editor.prose.toPlainText()==corrected
        assert editor._save_record()
    finally:
        editor.done(QDialog.Rejected); app.processEvents()
    reopened=module.ImageDataEditor(ImageRecord(image),knowledge=fixture[0],characters=fixture[1],allow_ai=False,image_knowledge_only=True)
    try:
        assert reopened.prose.toPlainText()==corrected
        assert not reopened.automatic_character_description.isChecked()
        assert not reopened.has_unsaved_changes()
    finally:
        reopened.done(QDialog.Rejected); app.processEvents()


def test_description_identity_autofill_preserves_prose_aliases_and_manual_undo(tmp_path):
    from core.character_image_knowledge import character_description_autofill_state,reconcile_character_description
    state=character_description_autofill_state(ImageAnnotation("example.png"))
    identity=("Example Hero",("Example Hero","Sample Protagonist"),"Example Work",("Example Work","Sample Source"))
    prose="Digital illustration of a chibi girl.\nShe wears a pink jacket.\nBackground is white."
    text,state=reconcile_character_description(prose,state,identity)
    assert text=="The image depicts Example Hero from Example Work.\n"+prose
    assert reconcile_character_description(text,state,identity)==(text,state)
    reverted,disabled=reconcile_character_description(prose,state,identity)
    assert reverted==prose and not disabled["enabled"]
    existing="Sample Protagonist from Sample Source wears a pink jacket."
    fresh=character_description_autofill_state(ImageAnnotation("example.png"))
    assert reconcile_character_description(existing,fresh,identity)[0]==existing
    assert reconcile_character_description(text,state,None)[0]==prose


@pytest.mark.parametrize("mention",("Uzaki Hana","UZAKI HANA","uzaki_hana","Hana Uzaki"))
def test_existing_character_name_gets_missing_source_inline(mention):
    from core.character_image_knowledge import character_description_autofill_state,reconcile_character_description
    identity=("uzaki hana",("uzaki hana","Hana Uzaki"),"uzaki-chan wa asobitai!",("uzaki-chan wa asobitai!",))
    prose=f"This digital anime screenshot features a close-up of {mention} with blue eyes.\nShe has a small smile."
    state=character_description_autofill_state(ImageAnnotation("example.png"))
    updated,managed=reconcile_character_description(prose,state,identity)
    assert updated==prose.replace(mention,mention+" from uzaki-chan wa asobitai!")
    assert updated.count(mention)==1
    assert reconcile_character_description(updated,managed,identity)==(updated,managed)
    assert reconcile_character_description(updated,managed,None)[0]==prose
    corrected=updated.replace("blue eyes","green eyes")
    preserved,disabled=reconcile_character_description(corrected,managed,None)
    assert preserved==corrected and not disabled["enabled"]


@pytest.mark.parametrize("mention",("Carrot", "CARROT", "carrot (one piece)"))
def test_qualified_character_recognizes_existing_plain_name(mention):
    from core.character_image_knowledge import character_description_autofill_state,reconcile_character_description
    identity=("carrot (one piece)",("carrot (one piece)",),"One Piece",("One Piece",))
    prose=f"Digital illustration of {mention} from One Piece."
    state=character_description_autofill_state(ImageAnnotation("example.png"))
    assert reconcile_character_description(prose,state,identity)==(prose,state)
    previous="The image depicts carrot (one piece) from One Piece."
    tracked={**state,"sentence":previous}
    assert reconcile_character_description(previous+"\n"+prose,tracked,identity)==(prose,state)


@pytest.mark.parametrize("source",("One Piece", ""))
def test_generated_character_prose_omits_tag_qualifiers_without_inferring_source(source):
    from core.character_image_knowledge import character_description_autofill_state,reconcile_character_description
    identity=("carrot_(one_piece)",("carrot_(one_piece)",),source,(source,) if source else ())
    state=character_description_autofill_state(ImageAnnotation("example.png"))
    prose="A figure waves."
    updated,managed=reconcile_character_description(prose,state,identity)
    assert updated=="The image depicts carrot"+(f" from {source}" if source else "")+".\n"+prose
    assert reconcile_character_description(updated,managed,None)[0]==prose
    existing="Carrot waves."
    enriched,managed=reconcile_character_description(existing,state,identity)
    assert enriched==("Carrot from One Piece waves." if source else existing)
    assert reconcile_character_description(enriched,managed,None)[0]==existing


def test_plain_character_name_matching_keeps_word_boundaries_and_manual_override():
    from core.character_image_knowledge import character_description_autofill_state,reconcile_character_description
    identity=("Carrot (Example Work)",("Carrot (Example Work)",),"",())
    state=character_description_autofill_state(ImageAnnotation("example.png"))
    prose="Carrots sit on a table."
    assert reconcile_character_description(prose,state,identity)[0].startswith("The image depicts Carrot.\n")
    tracked={**state,"sentence":"The image depicts Carrot (Example Work)."}
    corrected="My corrected identity sentence.\nCarrot waves."
    text,disabled=reconcile_character_description(corrected,tracked,identity)
    assert text==corrected and not disabled["enabled"]


@pytest.mark.parametrize("prose",(
    "Uzaki Hana from Another Work has blue eyes.",
    "Uzaki Hana’s face has soft shading.",
    "Uzaki Hana appears in this Uzaki-chan wa Asobitai! screenshot.",
))
def test_inline_source_preserves_existing_source_and_possessive_prose(prose):
    from core.character_image_knowledge import character_description_autofill_state,reconcile_character_description
    identity=("uzaki hana",("uzaki hana",),"uzaki-chan wa asobitai!",("uzaki-chan wa asobitai!",))
    state=character_description_autofill_state(ImageAnnotation("example.png"))
    assert reconcile_character_description(prose,state,identity)==(prose,state)


@pytest.mark.parametrize("manual_edit",(False,True))
def test_redundant_saved_automatic_sentence_cleanup_respects_user_edits(monkeypatch,tmp_path,manual_edit):
    from PySide6.QtWidgets import QDialog
    from core import ImageRecord
    previous="Example Hero is from Example Work."
    prose=["A close-up of Example Hero with blue eyes.","Soft shading."]
    saved_line="Example Hero is from my corrected source." if manual_edit else previous
    app,module,editor,fixture=_automatic_editor(
        monkeypatch,tmp_path,description=[saved_line,*prose],tracked_sentence=previous,
    )
    image=editor.record.image_path
    expected="\n".join([saved_line,*prose] if manual_edit else [prose[0].replace("Example Hero","Example Hero from Example Work"),*prose[1:]])
    original_bytes=editor.record.sidecar_path.read_bytes()
    raw=editor.record.annotation.source["raw_ai_fixture"].copy()
    try:
        assert editor.prose.toPlainText()==expected
        assert editor.automatic_character_description.isChecked()==(not manual_edit)
        assert editor.record.sidecar_path.read_bytes()==original_bytes
        assert editor.record.annotation.plain_language==[saved_line,*prose]
        assert editor._save_record()
        assert editor.record.annotation.source["raw_ai_fixture"]==raw
    finally:
        editor.done(QDialog.Rejected); app.processEvents()
    reopened=module.ImageDataEditor(ImageRecord(image),knowledge=fixture[0],characters=fixture[1],allow_ai=False,image_knowledge_only=True)
    try:
        assert reopened.prose.toPlainText()==expected
        assert not reopened.has_unsaved_changes()
        assert reopened.record.annotation.source["raw_ai_fixture"]==raw
    finally:
        reopened.done(QDialog.Rejected); app.processEvents()


def test_inline_source_native_undo_preserves_original_caption_on_reopen(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog
    from core import ImageRecord
    prose="A close-up of Example Hero with blue eyes."
    app,module,editor,fixture=_automatic_editor(monkeypatch,tmp_path,description=[prose])
    image=editor.record.image_path
    try:
        assert editor.prose.toPlainText()=="A close-up of Example Hero from Example Work with blue eyes."
        editor.prose.undo()
        assert editor.prose.toPlainText()==prose
        assert not editor.automatic_character_description.isChecked()
        editor._refresh_tag_lists()
        assert editor.prose.toPlainText()==prose
        assert editor._save_record()
    finally:
        editor.done(QDialog.Rejected); app.processEvents()
    reopened=module.ImageDataEditor(ImageRecord(image),knowledge=fixture[0],characters=fixture[1],allow_ai=False,image_knowledge_only=True)
    try:
        assert reopened.prose.toPlainText()==prose
        assert not reopened.has_unsaved_changes()
        assert not reopened.automatic_character_description.isChecked()
    finally:
        reopened.done(QDialog.Rejected); app.processEvents()


def test_character_automation_controls_and_native_prose_undo(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog
    app,_module,editor,fixture=_automatic_editor(monkeypatch,tmp_path,source_enabled=False)
    try:
        assert fixture[6].display not in editor.current_tags
        before=editor.prose.toPlainText()
        assert "The image depicts Example Hero." in before
        editor.automatic_character_sources.setChecked(True)
        assert fixture[6].display in editor.current_tags
        assert "Example Hero from Example Work" in editor.prose.toPlainText()
        editor.prose.undo()
        assert editor.prose.toPlainText()==before
        assert not editor.automatic_character_description.isChecked()
        editor._refresh_tag_lists()
        assert editor.prose.toPlainText()==before
        assert editor._save_record()
        policy=editor.record.annotation.source["character_source_autofill"]
        assert policy["enabled"] and policy["future"]=="retained"
    finally:
        editor.done(QDialog.Rejected); app.processEvents()


def test_character_autofill_reload_is_clean_and_future_policy_is_preserved(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog
    from core import ImageRecord
    app,_module,editor,fixture=_automatic_editor(monkeypatch,tmp_path)
    try:
        newest=ImageRecord(editor.record.image_path)
        newest.annotation.source["character_source_autofill"]={"version":2,"enabled":False,"future":{"protected":True}}
        newest.annotation.source["character_description_autofill"]={"version":2,"enabled":False,"future":["exact"]}
        newest.annotation.plain_language=["New external description."]
        newest.save_sidecar(knowledge=fixture[0])
        original=newest.annotation.to_dict()
        editor._adopt_recovered_record(newest)
        editor._refresh_tag_lists()
        assert not editor.has_unsaved_changes()
        assert not editor.automatic_character_sources.isEnabled()
        assert not editor.automatic_character_description.isEnabled()
        assert fixture[6].display not in editor.current_tags
        assert editor.prose.toPlainText()=="New external description."
        assert editor.record.annotation.to_dict()==original
    finally:
        editor.done(QDialog.Rejected); app.processEvents()


def test_character_autofill_ai_refresh_preserves_local_overrides_and_new_fields(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QDialog
    from core import ImageRecord
    app,_module,editor,fixture=_automatic_editor(monkeypatch,tmp_path)
    try:
        editor.automatic_character_sources.setChecked(False)
        editor.prose.setPlainText("My hand-edited description.")
        refreshed=ImageRecord(editor.record.image_path)
        refreshed.annotation.source["character_source_autofill"]={"version":1,"enabled":True,"excluded_tag_ids":["external-exclusion"],"future":17}
        refreshed.annotation.source["character_description_autofill"]={"version":1,"enabled":True,"sentence":"","future":23}
        refreshed.annotation.source["new_raw_ai"]="Exact newer response"
        editor._reconcile_ai_record(refreshed)
        editor._refresh_tag_lists()
        assert editor._source_autofill_state==(False,frozenset({"external-exclusion"}))
        assert not editor._description_autofill_state["enabled"]
        assert editor._description_autofill_state["future"]==23
        assert editor.prose.toPlainText()=="My hand-edited description."
        assert editor.record.annotation.source["new_raw_ai"]=="Exact newer response"
        future=ImageRecord(editor.record.image_path)
        future.annotation.source["character_description_autofill"]={"version":2,"future":"untouched"}
        editor._reconcile_ai_record(future)
        editor._refresh_tag_lists()
        assert not editor.automatic_character_description.isEnabled()
        assert not editor.automatic_character_description.isChecked()
        assert editor.prose.toPlainText()=="My hand-edited description."
        assert editor.record.annotation.source["character_description_autofill"]=={"version":2,"future":"untouched"}
    finally:
        editor.done(QDialog.Rejected); app.processEvents()
