from __future__ import annotations

from core import (
    AIEvidence,DestinationSafetyPreflight,ImageRecord,LibraryProfile,LibraryRole,
    PROHIBITED_CONTENT_RULES,PROHIBITED_MINOR_CONTENT_FLAG,
    SAFETY_BLOCKED,SAFETY_LOCAL_REVIEW,
    SAFETY_READY,SAFETY_REVIEW,SHARE_SAFETY_GENERAL_ONLY,
    SHARE_SAFETY_REVIEWED_ONLY,SHARE_SAFETY_THROUGH_QUESTIONABLE,TagDatabase,
    prohibited_content_signal,typed_tag_sources,
)


def _knowledge(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    prohibited=knowledge.add_known_tag(
        "synthetic prohibited marker",category="testing",
    )
    prohibited.content_sensitivity.minimum_rating="explicit"
    prohibited.content_sensitivity.content_flags=[
        PROHIBITED_MINOR_CONTENT_FLAG,
    ]
    prohibited.content_sensitivity.classification_status="reviewed"
    return knowledge


def _image_record(tmp_path,*,tags=("general",),reviewed=True,ai_tag=""):
    image=tmp_path/"synthetic.png"
    image.write_bytes(b"synthetic-image-bytes")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=list(tags)
    record.annotation.review_status="reviewed" if reviewed else "needs_review"
    if ai_tag:
        record.annotation.ai_evidence.append(AIEvidence(
            model_id="synthetic-test-model",
            tags=[{"tag":ai_tag,"confidence":0.91}],
        ))
    record.modified=True
    record.save(export_txt=False,force=True)
    return image


def test_library_move_ignores_legacy_whole_image_review_and_warns_on_policy(tmp_path):
    service=DestinationSafetyPreflight(_knowledge(tmp_path))
    image=_image_record(tmp_path,reviewed=False)
    original=image.with_suffix(".tags.json").read_bytes()
    decision=service.evaluate(image,SHARE_SAFETY_GENERAL_ONLY,library_move=True)
    assert decision.ready and not decision.warning
    assert image.with_suffix(".tags.json").read_bytes()==original
    assert service.is_current(image,decision,SHARE_SAFETY_GENERAL_ONLY,library_move=True)
    assert not service.is_current(image,decision,SHARE_SAFETY_GENERAL_ONLY)
    image=_image_record(tmp_path,tags=("explicit",),reviewed=False)
    warning=service.evaluate(image,SHARE_SAFETY_GENERAL_ONLY,library_move=True)
    assert warning.warning and warning.ready and not warning.blocked
    assert "exceeds" in warning.reasons[0]
    assert not service.is_current(image,decision,SHARE_SAFETY_GENERAL_ONLY,library_move=True)
    assert not service.is_current(image,warning,SHARE_SAFETY_REVIEWED_ONLY,library_move=True)
    image.write_bytes(b"changed synthetic bytes")
    assert not service.is_current(image,warning,SHARE_SAFETY_GENERAL_ONLY,library_move=True)


def test_library_move_warning_does_not_override_prohibited_signals(tmp_path):
    service=DestinationSafetyPreflight(_knowledge(tmp_path))
    image=_image_record(tmp_path,tags=("general","synthetic prohibited marker"),reviewed=False)
    assert service.evaluate(image,SHARE_SAFETY_GENERAL_ONLY,library_move=True).blocked
    image=_image_record(tmp_path,ai_tag="synthetic prohibited marker",reviewed=False)
    decision=service.evaluate(image,SHARE_SAFETY_GENERAL_ONLY,library_move=True)
    assert decision.status==SAFETY_REVIEW and not decision.warning


def test_library_profiles_default_local_review_and_conservative_shared_policy(tmp_path):
    local=LibraryProfile.create("Private",tmp_path/"private",LibraryRole.LOCAL_ONLY)
    shared=LibraryProfile.create("Team",tmp_path/"team",LibraryRole.NETWORK_SHARED)

    assert local.share_safety_policy==SHARE_SAFETY_REVIEWED_ONLY
    assert shared.share_safety_policy==SHARE_SAFETY_THROUGH_QUESTIONABLE
    changed=shared.with_changes(extra={"future":{"kept":True}}).with_share_safety_policy(
        SHARE_SAFETY_GENERAL_ONLY,
    )
    assert changed.share_safety_policy==SHARE_SAFETY_GENERAL_ONLY
    assert changed.extra["future"]=={"kept":True}
    assert PROHIBITED_CONTENT_RULES[0].destination_action=="block_non_local"


def test_prohibited_signal_keeps_confirmed_and_ai_observations_distinct(tmp_path):
    knowledge=_knowledge(tmp_path)
    confirmed={"synthetic prohibited marker":["Confirmed Image Knowledge"]}
    ai={"synthetic prohibited marker":["AI: synthetic-test-model"]}

    assert prohibited_content_signal(confirmed,knowledge)[0]=="confirmed"
    assert prohibited_content_signal(ai,knowledge)[0]=="suspected"


def test_destination_preflight_blocks_confirmed_signal_except_local_review(tmp_path):
    knowledge=_knowledge(tmp_path)
    image=_image_record(
        tmp_path,tags=("general","synthetic prohibited marker"),
    )
    preflight=DestinationSafetyPreflight(knowledge)

    shared=preflight.evaluate(image,SHARE_SAFETY_THROUGH_QUESTIONABLE)
    local=preflight.evaluate(
        image,SHARE_SAFETY_REVIEWED_ONLY,local_review_destination=True,
    )

    assert shared.status==SAFETY_BLOCKED
    assert not shared.ready
    assert local.status==SAFETY_LOCAL_REVIEW
    assert local.ready


def test_destination_preflight_holds_unconfirmed_ai_signal_for_review(tmp_path):
    knowledge=_knowledge(tmp_path)
    image=_image_record(
        tmp_path,tags=("general",),ai_tag="synthetic prohibited marker",
    )
    preflight=DestinationSafetyPreflight(knowledge)

    shared=preflight.evaluate(image,SHARE_SAFETY_THROUGH_QUESTIONABLE)
    local=preflight.evaluate(
        image,SHARE_SAFETY_REVIEWED_ONLY,local_review_destination=True,
    )

    assert shared.status==SAFETY_REVIEW
    assert "unconfirmed" in " ".join(shared.reasons).casefold()
    assert local.status==SAFETY_LOCAL_REVIEW
    assert prohibited_content_signal(
        typed_tag_sources(ImageRecord(image),knowledge),knowledge,
    )[0]=="suspected"


def test_stale_accepted_ai_decision_without_confirmed_fact_stays_held(tmp_path):
    knowledge=_knowledge(tmp_path)
    image=_image_record(
        tmp_path,tags=("general",),ai_tag="synthetic prohibited marker",
    )
    record=ImageRecord(image)
    record.annotation.ai_evidence[0].decisions={
        "synthetic prohibited marker":"accepted",
    }
    record.modified=True; record.save(export_txt=False,force=True)

    decision=DestinationSafetyPreflight(knowledge).evaluate(
        image,SHARE_SAFETY_THROUGH_QUESTIONABLE,
    )

    assert decision.status==SAFETY_REVIEW
    assert "unconfirmed" in " ".join(decision.reasons).casefold()


def test_destination_preflight_enforces_rating_and_exact_file_identity(tmp_path):
    knowledge=_knowledge(tmp_path)
    image=_image_record(tmp_path,tags=("explicit",))
    preflight=DestinationSafetyPreflight(knowledge)
    held=preflight.evaluate(image,SHARE_SAFETY_THROUGH_QUESTIONABLE)

    assert held.status==SAFETY_REVIEW
    assert not held.ready
    image.write_bytes(b"changed-synthetic-image-bytes")
    assert not preflight.is_current(
        image,held,SHARE_SAFETY_THROUGH_QUESTIONABLE,
    )


def test_reviewed_general_image_is_ready_for_compatible_destination(tmp_path):
    knowledge=_knowledge(tmp_path)
    image=_image_record(tmp_path,tags=("general",))
    decision=DestinationSafetyPreflight(knowledge).evaluate(
        image,SHARE_SAFETY_THROUGH_QUESTIONABLE,
    )

    assert decision.status==SAFETY_READY
    assert decision.ready


def test_confirmed_rating_requires_review_by_default(tmp_path):
    knowledge=_knowledge(tmp_path)
    image=_image_record(tmp_path,tags=("general",),reviewed=False)

    decision=DestinationSafetyPreflight(knowledge).evaluate(
        image,SHARE_SAFETY_THROUGH_QUESTIONABLE,
    )

    assert decision.status==SAFETY_REVIEW
    assert decision.rating_basis=="Image Knowledge needs review"


def test_saved_opt_out_uses_confirmed_rating_without_blanket_review(tmp_path):
    knowledge=_knowledge(tmp_path)
    image=_image_record(tmp_path,tags=("general",),reviewed=False)

    decision=DestinationSafetyPreflight(knowledge).evaluate(
        image,SHARE_SAFETY_THROUGH_QUESTIONABLE,
        require_reviewed_image_knowledge=False,
    )

    assert decision.status==SAFETY_READY
    assert decision.rating=="general"
    assert decision.rating_basis=="Confirmed Image Knowledge rating"


def test_whole_image_review_preference_change_invalidates_safety_preview(tmp_path):
    knowledge=_knowledge(tmp_path)
    image=_image_record(tmp_path,tags=("general",),reviewed=False)
    preflight=DestinationSafetyPreflight(knowledge)
    decision=preflight.evaluate(
        image,SHARE_SAFETY_THROUGH_QUESTIONABLE,
        require_reviewed_image_knowledge=False,
    )

    assert preflight.is_current(
        image,decision,SHARE_SAFETY_THROUGH_QUESTIONABLE,
        require_reviewed_image_knowledge=False,
    )
    assert not preflight.is_current(
        image,decision,SHARE_SAFETY_THROUGH_QUESTIONABLE,
        require_reviewed_image_knowledge=True,
    )


def test_unreviewed_image_can_move_inward_to_local_only_review(tmp_path):
    knowledge=_knowledge(tmp_path)
    image=_image_record(tmp_path,tags=(),reviewed=False)
    preflight=DestinationSafetyPreflight(knowledge)

    outward=preflight.evaluate(image,SHARE_SAFETY_THROUGH_QUESTIONABLE)
    inward=preflight.evaluate(
        image,SHARE_SAFETY_REVIEWED_ONLY,local_review_destination=True,
    )

    assert outward.status==SAFETY_REVIEW
    assert not outward.ready
    assert inward.status==SAFETY_LOCAL_REVIEW
    assert inward.ready
    assert "Local Only" in " ".join(inward.reasons)


def test_library_move_warns_when_rating_cannot_be_checked(tmp_path):
    service=DestinationSafetyPreflight(_knowledge(tmp_path))
    image=_image_record(tmp_path,tags=(),reviewed=False)
    before=image.with_suffix(".tags.json").read_bytes()
    warning=service.evaluate(image,SHARE_SAFETY_GENERAL_ONLY,library_move=True)
    assert warning.warning and warning.rating=="unknown"
    assert "cannot be checked" in warning.reasons[0]
    assert image.with_suffix(".tags.json").read_bytes()==before
