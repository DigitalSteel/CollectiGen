from __future__ import annotations

import pytest


@pytest.fixture
def qt_app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_image_card_safety_flag_is_upper_left_review_affordance(qt_app,tmp_path):
    from qt_app.gallery import ImageCard

    card=ImageCard(tmp_path/"synthetic.png")
    card.set_safety_review(
        "suspected","Unconfirmed AI evidence requires human review.",
    )

    assert card.safety_flag_badge.isVisibleTo(card)
    assert card.safety_flag_badge.objectName()=="imageSafetyFlagBadge"
    assert "Suspected" in card.safety_flag_badge.accessibleName()
    assert "not" not in card.safety_flag_badge.accessibleName().casefold()
    assert "human review" in card.safety_flag_badge.toolTip()

    card.set_safety_review("","")
    assert not card.safety_flag_badge.isVisible()


def test_gallery_policy_applies_suspected_flag_without_promoting_ai_finding(
    qt_app,tmp_path,
):
    from core import AIEvidence,ImageRecord,PROHIBITED_MINOR_CONTENT_FLAG,TagDatabase
    from qt_app.content_safety import GalleryContentSafetyPolicy
    from qt_app.gallery import ImageCard

    class Settings:
        gallery_blur_unknown=True
        gallery_hidden_ratings=()
        gallery_content_level="explicit"
        remember_content_reveals=True

    knowledge=TagDatabase(tmp_path/"tags.json")
    tag=knowledge.add_known_tag("synthetic prohibited marker",category="testing")
    tag.content_sensitivity.content_flags=[PROHIBITED_MINOR_CONTENT_FLAG]
    tag.content_sensitivity.classification_status="reviewed"
    image=tmp_path/"synthetic.png"; image.write_bytes(b"synthetic")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["general"]
    record.annotation.review_status="reviewed"
    record.annotation.ai_evidence=[AIEvidence(
        model_id="synthetic",tags=[{"tag":"synthetic prohibited marker"}],
    )]
    record.modified=True; record.save(export_txt=False,force=True)
    policy=GalleryContentSafetyPolicy(Settings(),knowledge)
    policy.rating_for(image)
    card=ImageCard(image)
    policy(image,card)

    assert policy.cached_safety(image)[0]=="suspected"
    assert card.safety_flag_badge.isVisibleTo(card)
    assert "not a confirmed fact" in card.safety_flag_badge.toolTip()


def test_new_library_role_updates_untouched_share_safety_default(qt_app,tmp_path):
    from core import (
        LibraryProfileRegistry,LibraryRole,SHARE_SAFETY_REVIEWED_ONLY,
        SHARE_SAFETY_THROUGH_QUESTIONABLE,
    )
    from qt_app.library_profile_dialog import LibraryProfileDialog

    dialog=LibraryProfileDialog(LibraryProfileRegistry(()))
    assert dialog.share_safety.currentData()==SHARE_SAFETY_REVIEWED_ONLY
    dialog.role.setCurrentIndex(
        dialog.role.findData(LibraryRole.CLOUD_SYNCED.value),
    )
    qt_app.processEvents()
    assert dialog.share_safety.currentData()==SHARE_SAFETY_THROUGH_QUESTIONABLE


def test_library_editor_retires_whole_image_review_control(qt_app,tmp_path):
    from core import LibraryProfile,LibraryProfileRegistry,LibraryRole
    from qt_app.library_profile_dialog import LibraryProfileDialog

    profile=LibraryProfile.create(
        "Personal Cloud",tmp_path/"cloud",LibraryRole.CLOUD_SYNCED,
    )
    registry=LibraryProfileRegistry((profile,))
    dialog=LibraryProfileDialog(registry,profile=profile)

    assert not hasattr(dialog,"require_reviewed_image_knowledge")
    dialog.accept()

    assert dialog.profile is not None
    assert dialog.profile.require_reviewed_image_knowledge==profile.require_reviewed_image_knowledge
    assert "produce warnings" in dialog.share_safety.toolTip()
    assert "do not require Mark Reviewed" in dialog.share_safety.accessibleDescription()
    assert dialog.share_safety_label.toolTip()==dialog.share_safety.toolTip()
