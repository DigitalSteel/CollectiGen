from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core import (
    CHARACTER_ROLES,GUIDED_REVIEW_TOPICS,CategoryRegistry,CharacterDatabase,
    ExportProfile,GuidedReviewService,GuidedReviewStaleError,ImageAnnotation,ImageRecord,
    OperationJournal,TagDatabase,
)


def _service(tmp_path: Path):
    defaults = tmp_path / "defaults"
    user = tmp_path / "user"
    defaults.mkdir(); user.mkdir()
    defaults.joinpath("categories.json").write_text(json.dumps({
        "schema_version": 4,
        "categories": [
            {"id": "image", "name": "Image"},
            {"id": "image_subject_count", "name": "Subject Count", "parent_id": "image"},
            {"id": "species", "name": "Species"},
            {"id": "clothing", "name": "Clothing"},
            {"id": "clothing_tops", "name": "Tops", "parent_id": "clothing"},
            {"id": "action", "name": "Action"},
            {"id": "pose", "name": "Pose"},
            {"id": "scene", "name": "Scene"},
            {"id": "scene_location", "name": "Location", "parent_id": "scene"},
            {"id": "style", "name": "Style"},
            {"id": "character_identity", "name": "Character Identity"},
        ],
    }), encoding="utf-8")
    categories = CategoryRegistry(defaults / "categories.json", user / "categories.json")
    knowledge = TagDatabase(user / "tags.json")
    knowledge.apply_category_ordering(categories)
    for value, category in (
        ("dragon", "species"), ("wolf", "species"), ("1girl", "image_subject_count"),
        ("blue shirt", "clothing_tops"), ("running", "action"), ("standing", "pose"),
        ("forest", "scene_location"), ("watercolor", "style"),
        ("Example Hero", "character_identity"), ("Example Companion", "character_identity"),
    ):
        knowledge.add_known_tag(value, category=category)
    knowledge.save()
    characters = CharacterDatabase(user)
    source = characters.add_series("Example Work", aliases=["EW"])
    hero = characters.add_character("Example Hero", series_id=source.id, aliases=["Hero"])
    companion = characters.add_character("Example Companion", series_id=source.id)
    journal = OperationJournal(user / "operation_journal.jsonl")
    return GuidedReviewService(knowledge, categories, characters, journal), knowledge, characters, hero, companion


def _image(tmp_path: Path, name: str, *, tags=(), findings=(), characters=()):
    image = tmp_path / name
    image.write_bytes(b"synthetic image")
    record = ImageRecord(image)
    record.annotation = ImageAnnotation(image.name, sdxl_tags=list(tags))
    record.annotation.source["candidate_findings"] = [
        {"kind": "tag", "value": value, "sources": [source]}
        for value, source in findings
    ]
    for character_id in characters:
        record.annotation.add_character(character_id=character_id)
    record.modified = True
    record.save_sidecar(force=True)
    return image


def test_guided_topics_cover_required_domains_and_keep_style_optional():
    topics = {topic.id: topic for topic in GUIDED_REVIEW_TOPICS}
    assert {"character", "species", "subject", "clothing", "action_pose", "scene_location"} <= set(topics)
    assert not any(topics[value].optional for value in topics if value != "visual_style")
    assert topics["visual_style"].optional


def test_guided_queue_is_topic_scoped_and_keeps_absence_distinct_from_rejection(tmp_path):
    service, _, _, _, _ = _service(tmp_path)
    missing = _image(tmp_path, "missing.png", findings=[("dragon", "AI")])
    complete = _image(tmp_path, "complete.png", tags=["wolf"])

    queue = service.build_queue([missing, complete], "species")
    assert queue.scanned == 2 and queue.already_complete == 1 and queue.errors == 0
    assert [entry.image for entry in queue.entries] == [missing]
    entry = queue.entries[0]
    assert [(item.value, item.source) for item in entry.candidates] == [("dragon", "AI")]

    rejected = service.reject_candidate(entry, entry.candidates[0])
    after_reject = ImageRecord(missing).annotation
    assert after_reject.source["rejected_tags"] == ["dragon"]
    assert after_reject.source["guided_review"]["topics"] == {}
    assert after_reject.confirmed_absent == []

    refreshed = service.entry_for_image(missing, "species")
    assert refreshed is not None and refreshed.candidates == ()
    absent = service.confirm_absent(refreshed)
    after_absence = ImageRecord(missing).annotation
    assert after_absence.source["guided_review"]["topics"]["species"]["decision"] == "confirmed_absent"
    assert after_absence.source["rejected_tags"] == ["dragon"]
    assert service.entry_for_image(missing, "species") is None

    service.undo(absent.operation_id)
    assert service.entry_for_image(missing, "species") is not None
    assert service.journal.latest(kind="guided_review").status == "undone"
    assert rejected.operation_id != absent.operation_id


def test_guided_known_tag_choice_is_stable_scoped_and_stale_guarded(tmp_path):
    service, knowledge, _, _, _ = _service(tmp_path)
    image = _image(tmp_path, "tag.png")
    entry = service.entry_for_image(image, "action_pose")
    page = service.search_choices("action_pose", "run")
    assert page.total == 1 and page.choices[0].label == "running"
    result = service.apply_choice(entry, page.choices[0])
    saved = ImageRecord(image).annotation
    assert "running" in saved.sdxl_tags
    assert saved.source["guided_review"]["topics"]["action_pose"]["stable_id"] == knowledge.find("running").id
    assert service.entry_for_image(image, "action_pose") is None

    stale_image = _image(tmp_path, "stale.png")
    stale_entry = service.entry_for_image(stale_image, "species")
    changed = ImageRecord(stale_image)
    changed.annotation.plain_language = ["An external edit happened."]
    changed.modified = True; changed.save_sidecar(force=True)
    dragon = service.search_choices("species", "dragon").choices[0]
    with pytest.raises(GuidedReviewStaleError):
        service.apply_choice(stale_entry, dragon)
    assert result.operation_id


def test_journal_failure_restores_exact_image_knowledge(monkeypatch,tmp_path):
    service,_,_,_,_=_service(tmp_path)
    image=_image(tmp_path,"journal_failure.png")
    before=ImageRecord(image).annotation.to_dict()
    entry=service.entry_for_image(image,"species")
    dragon=service.search_choices("species","dragon").choices[0]
    monkeypatch.setattr(
        service.journal,"append_change",
        Mock(side_effect=OSError("synthetic journal failure")),
    )

    with pytest.raises(OSError,match="synthetic journal failure"):
        service.apply_choice(entry,dragon)

    assert ImageRecord(image).annotation.to_dict()==before
    assert service.journal.latest(kind="guided_review").status=="failed"


def test_character_review_uses_character_source_roles_and_multiple_assignments(tmp_path):
    service, _, characters, hero, companion = _service(tmp_path)
    image = _image(
        tmp_path, "characters.png", tags=["Example Companion"], characters=[hero.id],
    )
    entry = service.entry_for_image(image, "character")
    assert entry is not None
    assert entry.existing_assignments == ("Example Hero — Example Work",)
    assert [(item.kind, item.stable_id) for item in entry.candidates] == [("character", companion.id)]

    page = service.search_choices("character", "companion")
    assert page.total == 1
    assert "Character Source: Example Work" in page.choices[0].detail
    service.apply_choice(entry, page.choices[0])
    assignments = [item.character_id for item in ImageRecord(image).annotation.characters]
    assert assignments == [hero.id, companion.id]

    original_image = _image(tmp_path, "original.png")
    original_entry = service.entry_for_image(original_image, "character")
    service.assign_character_role(original_entry, "original_generated")
    saved = ImageRecord(original_image).annotation
    assert [item.role for item in saved.characters] == ["original_generated"]
    assert saved.source["character_type"] == "Original / generated character"
    assert saved.source["guided_review"]["topics"]["character"]["value"] == CHARACTER_ROLES["original_generated"]
    assert not saved.source["guided_review"]["topics"]["character"].get("inferred")


def test_reusable_outfit_requires_and_records_an_explicit_owner(tmp_path):
    service,_,characters,hero,companion=_service(tmp_path)
    outfit=characters.add_outfit(
        "Travel Uniform",character_ids=[hero.id,companion.id],
        series_id=hero.series_id,sdxl_tags=["blue shirt"],
    )
    service.characters.load(); service.character_index=type(service.character_index)(service.characters)
    image=_image(tmp_path,"outfit.png",characters=[hero.id,companion.id])
    entry=service.entry_for_image(image,"clothing")
    page=service.search_choices("clothing","travel")
    assert page.total==1 and page.choices[0].kind=="outfit"
    assert "Character outfit" in page.choices[0].detail
    owners=service.outfit_owner_choices(image,outfit.id)
    assert owners==(
        ("slot:1","Example Hero — Example Work"),
        ("slot:2","Example Companion — Example Work"),
        ("role:generic","Add assignment: Generic unnamed character"),
    )
    with pytest.raises(ValueError):service.apply_choice(entry,page.choices[0])
    service.apply_choice(entry,page.choices[0],outfit_owner="slot:2")
    saved=ImageRecord(image).annotation
    assert saved.characters[0].outfit_ids==[]
    assert saved.characters[1].outfit_ids==[outfit.id]
    assert saved.source["guided_review"]["topics"]["clothing"]["wearer_slot"]==2


def test_outfit_association_does_not_restrict_wearer_and_generic_outfits_remain_distinct(tmp_path):
    service,_,characters,hero,companion=_service(tmp_path)
    character_outfit=characters.add_outfit("Hero Cape",character_ids=[hero.id],sdxl_tags=["blue shirt"])
    generic_outfit=characters.add_outfit("Generic Raincoat",sdxl_tags=["blue shirt"])
    service.characters.load()
    image=_image(tmp_path,"independent_outfit_wearer.png",characters=[companion.id])

    character_choice=service.search_choices("clothing","Hero Cape").choices[0]
    assert "Associated with: Example Hero" in character_choice.detail
    assert ("slot:1","Example Companion — Example Work") in service.outfit_owner_choices(image,character_outfit.id)
    entry=service.entry_for_image(image,"clothing")
    service.apply_choice(entry,character_choice,outfit_owner="slot:1")
    assert ImageRecord(image).annotation.characters[0].outfit_ids==[character_outfit.id]

    empty_image=_image(tmp_path,"generic_outfit.png")
    generic_choice=service.search_choices("clothing","Generic Raincoat").choices[0]
    assert "Generic outfit" in generic_choice.detail
    assert service.outfit_owner_choices(empty_image,generic_outfit.id)==(
        ("role:generic","Add assignment: Generic unnamed character"),
    )
    generic_entry=service.entry_for_image(empty_image,"clothing")
    service.apply_choice(generic_entry,generic_choice,outfit_owner="role:generic")
    generic_assignment=ImageRecord(empty_image).annotation.characters[0]
    assert generic_assignment.role=="generic"
    assert generic_assignment.outfit_ids==[generic_outfit.id]


def test_guided_outfit_assignment_emits_current_training_projection_for_actual_wearer(
    tmp_path,
):
    service,knowledge,characters,hero,companion=_service(tmp_path)
    representative=knowledge.add_known_tag(
        "travel uniform",category="character_outfit",
    )
    knowledge.save()
    outfit=characters.add_outfit(
        "Travel Uniform",character_ids=[hero.id],
        series_id=hero.series_id,sdxl_tags=["blue shirt"],
    )
    outfit.knowledge_tag={
        "tag_id":representative.id,"status":"reviewed",
    }
    image=_image(tmp_path,"training_outfit.png",characters=[companion.id])
    entry=service.entry_for_image(image,"clothing")
    choice=service.search_choices("clothing","travel uniform").choices[0]

    service.apply_choice(entry,choice,outfit_owner="slot:1")

    saved=ImageRecord(image).annotation
    profile=ExportProfile(
        include_character_names=False,include_plain_language=False,
        apply_system_ordering=False,apply_automation_rules=False,
    )
    projection=profile.project(saved,characters,knowledge)
    assert saved.characters[0].character_id==companion.id
    assert projection.sdxl_tags==("travel uniform","blue shirt")
    assert any(
        decision.source=="Character 1 / Outfit SDXL Tag"
        and decision.action=="emitted"
        for decision in projection.decisions
    )


def test_deferred_topic_is_durable_but_can_be_deliberately_reopened(tmp_path):
    service, _, _, _, _ = _service(tmp_path)
    image = _image(tmp_path, "later.png")
    entry = service.entry_for_image(image, "scene_location")
    service.defer(entry)
    assert service.entry_for_image(image, "scene_location") is None
    reopened = service.entry_for_image(image, "scene_location", include_deferred=True)
    assert reopened is not None and reopened.deferred


def test_guided_dialog_reuses_shared_gallery_and_exposes_complete_decision_language(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QApplication,QMessageBox
    from qt_app.gallery import EmbeddedGallery
    import qt_app.guided_review_dialog as guided_dialog

    app=QApplication.instance() or QApplication([])
    service,knowledge,characters,_,_=_service(tmp_path)
    image=_image(tmp_path,"dialog.png",findings=[("dragon","Local AI")])
    events=SimpleNamespace(publish=Mock())
    state=SimpleNamespace(
        knowledge=knowledge,dataset=SimpleNamespace(images=[image],index=None),
        selected_image=str(image),events=events,
        begin_long_operation=Mock(return_value=(True,"")),update_long_operation=Mock(),
        finish_long_operation=Mock(),request_long_operation_cancel=Mock(),
    )
    monkeypatch.setattr(guided_dialog,"USER_DATA_DIR",tmp_path/"user")
    history_opener=Mock(return_value=object())
    dialog=guided_dialog.GuidedTagReviewDialog(state,service.categories,characters,history_opener=history_opener)
    try:
        assert isinstance(dialog.gallery,EmbeddedGallery)
        assert dialog.review_workspace.isHidden()
        assert not dialog.empty_panel.isHidden()
        assert dialog.choice_results.topLevelItemCount()==0
        assert dialog.topic.count()==7
        assert "Optional" in dialog.topic.itemText(dialog.topic.findData("visual_style"))
        assert dialog.no_value.text()=="No Applicable Value"
        assert "never infers originality" in dialog.role_panel.findChild(type(dialog.assignments)).text()

        dialog.topic.setCurrentIndex(dialog.topic.findData("species")); dialog.refresh_choices()
        assert dialog.choice_results.topLevelItemCount()==0
        entry=dialog.service.entry_for_image(image,"species")
        dialog.entries=[entry]; dialog.position=0; dialog._show_current()
        assert not dialog.review_workspace.isHidden()
        assert dialog.empty_panel.isHidden()
        assert dialog.candidates.topLevelItemCount()==1
        assert dialog.choice_results.topLevelItemCount()==2
        assert "matching known value" in dialog.choice_count.text()
        known_layout=dialog.known_panel.layout()
        assert known_layout.indexOf(dialog.choice_count)<known_layout.indexOf(dialog.choice_results)
        assert dialog.reject_button.isEnabled() and dialog.apply.isEnabled()

        monkeypatch.setattr(QMessageBox,"question",lambda *_:QMessageBox.Yes)
        dialog.confirm_absent(); app.processEvents()
        saved=ImageRecord(image).annotation
        assert saved.source["guided_review"]["topics"]["species"]["decision"]=="confirmed_absent"
        assert "rejected_tags" not in saved.source
        assert dialog.undo.isEnabled()
        dialog.undo_last(); app.processEvents()
        history_opener.assert_called_once_with((image,),dialog._last_result.operation_id)
        assert dialog.current_entry() is None
        assert ImageRecord(image).annotation.source["guided_review"]["topics"]["species"]["decision"]=="confirmed_absent"
    finally:
        dialog.close(); dialog.pool.waitForDone(2000)
