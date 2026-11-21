from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtGui import QImage,QPixmap
from PySide6.QtWidgets import (
    QApplication,QGraphicsBlurEffect,QLabel,QWidget,
)

from core import CharacterDatabase,ImageRecord,TagDatabase
from qt_app.content_safety import GalleryContentSafetyPolicy
from qt_app.gallery import ImageCard,ProtectedImageView
from qt_app.main_window import TagManagerWindow


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    return QApplication.instance() or QApplication([])


def _policy(image,*,rating="explicit",hidden=("explicit",),blur_unknown=True):
    settings=SimpleNamespace(
        gallery_content_level="explicit",
        gallery_hidden_ratings=list(hidden),
        gallery_blur_unknown=blur_unknown,
        remember_content_reveals=True,
    )
    knowledge=Mock()
    knowledge.tags={}
    knowledge.find.return_value=None
    policy=GalleryContentSafetyPolicy(settings,knowledge)
    policy._latest[str(image)]=rating
    policy._basis[str(image)]=f"Confirmed {rating} rating"
    return settings,policy


def _pixmap():
    image=QImage(80,60,QImage.Format_RGB32)
    image.fill(0xFF336699)
    return QPixmap.fromImage(image)


def test_secondary_preview_owns_temporary_reveal_and_reprotects_for_capture(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    path=tmp_path/"protected.png"
    settings,policy=_policy(path)
    policy.remember_reveal(path)
    assert policy.preview_state(path)["blurred"] is False
    assert policy.preview_state(
        path,honor_session_reveal=False
    )["blurred"] is True

    preview=ProtectedImageView(policy=policy,settings=settings)
    preview.set_image(_pixmap(),path)
    preview.show()
    app.processEvents()
    try:
        assert isinstance(
            preview.viewer.image_label.graphicsEffect(),
            QGraphicsBlurEffect,
        )
        assert preview.protection_status.text()=="Preview Blurred • Explicit"
        assert preview.reveal_button.text()=="Reveal Temporarily"

        preview.reveal_temporarily()
        app.processEvents()
        assert preview.viewer.image_label.graphicsEffect() is None
        assert preview.protection_status.text()=="Temporarily Revealed • Explicit"
        assert preview.reveal_button.text()=="Hide Preview"

        preview.viewer.zoom_by(1.15)
        preview.prepare_for_privacy_capture()
        app.processEvents()
        assert isinstance(
            preview.viewer.image_label.graphicsEffect(),
            QGraphicsBlurEffect,
        )
        assert preview.protection_status.text()=="Preview Blurred • Explicit"

        preview.clear("No image selected")
        app.processEvents()
        assert preview.viewer.image_label.graphicsEffect() is None
        assert preview.reveal_button.isHidden()
        assert preview.viewer.image_label.text()=="No image selected"

        preview.set_image(_pixmap(),path)
        settings.gallery_hidden_ratings=[]
        preview.refresh_protection()
        app.processEvents()
        assert preview.viewer.image_label.graphicsEffect() is None
        assert preview.reveal_button.isHidden()
    finally:
        preview.close()


def test_unknown_and_pending_secondary_previews_fail_safe(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    path=tmp_path/"checking.png"
    settings,policy=_policy(path,rating="explicit")
    policy._pending_validation.add(str(path))

    preview=ProtectedImageView(policy=policy,settings=settings)
    preview.set_image(_pixmap(),path)
    preview.show()
    app.processEvents()
    try:
        assert isinstance(
            preview.viewer.image_label.graphicsEffect(),
            QGraphicsBlurEffect,
        )
        assert "Checking Content Rating" in preview.protection_status.text()

        policy.mark_unavailable((path,))
        preview.refresh_protection()
        app.processEvents()
        assert isinstance(
            preview.viewer.image_label.graphicsEffect(),
            QGraphicsBlurEffect,
        )
        assert "No Dependable Rating Yet" in preview.protection_status.text()

        settings.gallery_blur_unknown=False
        preview.refresh_protection()
        app.processEvents()
        assert preview.viewer.image_label.graphicsEffect() is None
    finally:
        preview.close()

    settings2,policy2=_policy(
        path,rating="explicit",hidden=("explicit",),blur_unknown=False
    )
    policy2._pending_validation.add(str(path))
    state=policy2.preview_state(path,honor_session_reveal=False)
    assert state["checking"] is True
    assert state["requires_blur"] is True


def test_live_result_publication_updates_only_the_matching_preview(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    current_path=tmp_path/"current.png"
    stale_path=tmp_path/"stale.png"
    settings,policy=_policy(current_path,rating="explicit")
    policy._latest[str(stale_path)]="explicit"
    policy._basis[str(stale_path)]="Saved explicit rating"
    policy._pending_validation.update(
        (str(current_path),str(stale_path))
    )
    shell=QWidget()
    shell.content_safety=policy
    current=ProtectedImageView(
        shell,policy=policy,settings=settings
    )
    stale=ProtectedImageView(shell,policy=policy,settings=settings)
    current.set_image(_pixmap(),current_path)
    stale.set_image(_pixmap(),stale_path)
    shell.show(); current.show(); stale.show(); app.processEvents()
    try:
        current_changes=[]
        stale_changes=[]
        current.protection_changed.connect(
            lambda:current_changes.append(current.rating)
        )
        stale.protection_changed.connect(
            lambda:stale_changes.append(stale.rating)
        )
        current.reveal_temporarily()
        assert current.viewer.image_label.graphicsEffect() is None
        assert "Checking Content Rating" in current.protection_status.text()
        current_changes.clear(); stale_changes.clear()

        policy._pending_validation.discard(str(current_path))
        policy._basis[str(current_path)]="Confirmed explicit rating"
        TagManagerWindow._refresh_protected_previews(
            shell,(current_path,),preserve_temporary_reveal=True
        )
        app.processEvents()

        assert current.rating=="explicit"
        assert current.viewer.image_label.graphicsEffect() is None
        assert current.protection_status.text().startswith(
            "Temporarily Revealed"
        )
        assert current.protection_status.text().endswith("Explicit")
        assert current.reveal_button.accessibleName()==(
            "Restore preview protection; Explicit"
        )
        assert current_changes==["explicit"]
        assert stale_changes==[]
        assert "Checking Content Rating" in stale.protection_status.text()
        assert isinstance(
            stale.viewer.image_label.graphicsEffect(),
            QGraphicsBlurEffect,
        )
    finally:
        shell.close()


def test_invalidation_reprotects_live_preview_and_clears_local_reveal(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    path=tmp_path/"changed.png"
    settings,policy=_policy(path,rating="explicit")
    shell=QWidget()
    shell.content_safety=policy
    preview=ProtectedImageView(
        shell,policy=policy,settings=settings
    )
    preview.set_image(_pixmap(),path)
    shell.show(); preview.show(); app.processEvents()
    try:
        preview.reveal_temporarily()
        assert preview.viewer.image_label.graphicsEffect() is None

        policy.invalidate((path,))
        TagManagerWindow._refresh_protected_previews(
            shell,(path,),preserve_temporary_reveal=False
        )
        app.processEvents()

        assert isinstance(
            preview.viewer.image_label.graphicsEffect(),
            QGraphicsBlurEffect,
        )
        assert "Checking Content Rating" in (
            preview.protection_status.text()
        )
        assert preview.reveal_button.text()=="Reveal Temporarily"
    finally:
        shell.close()


def test_saved_record_publication_is_exact_and_rejects_pre_save_completion(
    tmp_path,
):
    changed=tmp_path/"changed.png"
    unchanged=tmp_path/"unchanged.png"
    _settings,policy=_policy(changed,rating="general",hidden=("explicit",))
    policy._latest[str(unchanged)]="explicit"
    policy._basis[str(unchanged)]="Confirmed explicit rating"
    stale_revision=policy._revision_token(changed)
    record=ImageRecord(changed)
    record.annotation.sdxl_tags=["sensitive"]

    assert policy.publish_saved_record(record)==(
        "sensitive","Confirmed Image Knowledge",
    )
    assert policy.cached_rating(changed)=="sensitive"
    assert policy.cached_rating(unchanged)=="explicit"

    policy._remember(
        changed,"general","Stale pre-save result",
        (str(changed),"stale"),expected_revision=stale_revision,
    )

    assert policy.cached_rating(changed)=="sensitive"
    assert policy.cached_basis(changed)=="Confirmed Image Knowledge"
    assert policy.cached_rating(unchanged)=="explicit"


def test_saved_record_publication_failure_resolves_as_protected_unknown(
    tmp_path,
):
    path=tmp_path/"unreadable-rating.png"
    _settings,policy=_policy(path,rating="sensitive",hidden=("sensitive",))
    policy.display_rating_for_record=Mock(side_effect=ValueError("synthetic"))
    record=ImageRecord(path)

    assert policy.publish_saved_record(record)==(
        "unknown","Saved image content rating could not be resolved",
    )
    assert policy.cached_rating(path)=="unknown"
    assert "could not be resolved" in policy.cached_basis(path)


def test_editor_uses_loaded_confirmed_rating_after_cached_unknown(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    import qt_app.image_data_editor as editor_module

    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json"
    )
    path=tmp_path/"confirmed-general.png"
    image=QImage(80,60,QImage.Format_RGB32)
    image.fill(0xFF663399)
    assert image.save(str(path),"PNG")
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("general",category="rating")
    knowledge.save()
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    record=ImageRecord(path)
    record.annotation.sdxl_tags=["general"]
    settings=SimpleNamespace(
        gallery_content_level="general",
        gallery_hidden_ratings=[],gallery_blur_unknown=True,
        remember_content_reveals=True,
    )
    policy=GalleryContentSafetyPolicy(settings,knowledge)
    policy._latest[str(path)]="unknown"
    policy._basis[str(path)]="No dependable rating yet"

    editor=editor_module.ImageDataEditor(
        record,settings=settings,knowledge=knowledge,characters=characters,
        allow_ai=False,preview_image=image,image_knowledge_only=True,
        content_safety=policy,
    )
    editor.show(); app.processEvents()
    try:
        assert editor.protected_preview.rating=="general"
        assert editor.protected_preview.checking is False
        assert editor.preview.image_label.graphicsEffect() is None
        assert "Dependable Rating" not in (
            editor.protected_preview.protection_status.text()
        )
    finally:
        editor.close(); app.processEvents()


@pytest.mark.parametrize(
    ("shared_state","expected_rating","expected_checking"),
    (
        ("missing","unknown",True),
        ("pending","general",True),
        ("unavailable","unknown",False),
    ),
)
def test_loaded_record_does_not_bypass_unsettled_freshness_protection(
    monkeypatch,tmp_path,shared_state,expected_rating,expected_checking,
):
    app=_app(monkeypatch)
    path=tmp_path/"pending-general.png"
    record=ImageRecord(path)
    record.annotation.sdxl_tags=["general"]
    settings,policy=_policy(path,rating="general",hidden=())
    if shared_state=="missing":
        policy._latest.clear(); policy._basis.clear()
    elif shared_state=="pending":
        policy._pending_validation.add(str(path))
    else:
        policy.mark_unavailable((path,))
    preview=ProtectedImageView(policy=policy,settings=settings)
    preview.set_image(_pixmap(),path,record=record)
    preview.show(); app.processEvents()
    try:
        assert preview.rating==expected_rating
        assert preview.checking is expected_checking
        assert isinstance(
            preview.viewer.image_label.graphicsEffect(),QGraphicsBlurEffect,
        )
        expected_label=(
            "Checking Content Rating" if expected_checking else
            "No Dependable Rating Yet"
        )
        assert expected_label in preview.protection_status.text()
    finally:
        preview.close(); app.processEvents()


@pytest.mark.parametrize(
    ("initial","updated","expected"),
    (
        ((),("sensitive",),"sensitive"),
        (("sensitive",),(),"unknown"),
        (("sensitive",),("explicit",),"explicit"),
    ),
)
def test_editor_save_publishes_current_rating_and_reopen_resolves_immediately(
    monkeypatch,tmp_path,initial,updated,expected,
):
    app=_app(monkeypatch)
    import qt_app.image_data_editor as editor_module

    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json"
    )
    monkeypatch.setattr(
        "qt_app.image_data_editor.MetadataSyncService.is_available",
        lambda _self:False,
    )
    path=tmp_path/"saved-rating.png"
    image=QImage(80,60,QImage.Format_RGB32)
    image.fill(0xFF663399)
    assert image.save(str(path),"PNG")
    knowledge=TagDatabase(tmp_path/"tags.json")
    for value in {"sensitive","explicit"}:
        knowledge.add_known_tag(value,category="rating")
    knowledge.save()
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    record=ImageRecord(path)
    record.annotation.sdxl_tags=list(initial)
    record.modified=True; record.save(knowledge=knowledge)
    settings=SimpleNamespace(
        gallery_content_level="general",
        gallery_hidden_ratings=[],gallery_blur_unknown=True,
        remember_content_reveals=True,
    )
    policy=GalleryContentSafetyPolicy(settings,knowledge)
    policy.publish_saved_record(record)
    editor=editor_module.ImageDataEditor(
        record,settings=settings,knowledge=knowledge,characters=characters,
        allow_ai=False,preview_image=image,image_knowledge_only=True,
        content_safety=policy,
    )
    editor.show(); app.processEvents()
    try:
        editor.current_tags.clear()
        for value in updated:
            editor.current_tags.add(value)
        assert editor._save_record()
        app.processEvents()
        assert policy.cached_rating(path)==expected
        assert editor.protected_preview.checking is False
    finally:
        editor.close(); app.processEvents()

    reopened=editor_module.ImageDataEditor(
        ImageRecord(path),settings=settings,knowledge=knowledge,
        characters=characters,allow_ai=False,preview_image=image,
        image_knowledge_only=True,content_safety=policy,
    )
    reopened.show(); app.processEvents()
    try:
        assert reopened.protected_preview.checking is False
        assert reopened.protected_preview.rating==expected
        assert "Checking Content Rating" not in (
            reopened.protected_preview.protection_status.text()
        )
    finally:
        reopened.close(); app.processEvents()


def test_editor_noop_save_preserves_fresh_rating_publication(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    import qt_app.image_data_editor as editor_module

    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json"
    )
    path=tmp_path/"noop-rating.png"
    image=QImage(80,60,QImage.Format_RGB32)
    image.fill(0xFF663399)
    assert image.save(str(path),"PNG")
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("sensitive",category="rating")
    knowledge.save()
    record=ImageRecord(path)
    record.annotation.sdxl_tags=["sensitive"]
    record.modified=True; record.save(knowledge=knowledge)
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    settings,policy=_policy(path,rating="sensitive",hidden=("sensitive",))
    policy.knowledge=knowledge
    published=Mock()
    policy.saved_result_published.connect(published)
    before_revision=policy._revision_token(path)
    editor=editor_module.ImageDataEditor(
        record,settings=settings,knowledge=knowledge,characters=characters,
        allow_ai=False,preview_image=image,image_knowledge_only=True,
        content_safety=policy,
    )
    try:
        assert editor._save_record()
        assert policy.cached_rating(path)=="sensitive"
        assert policy._revision_token(path)==before_revision
        published.assert_not_called()
    finally:
        editor.close(); app.processEvents()


def test_classifier_completion_failure_and_cancellation_publish_paths(
    tmp_path,
):
    paths=(tmp_path/"one.png",tmp_path/"two.png")
    _settings,policy=_policy(paths[0],rating="general",hidden=())
    refreshed=Mock()
    status=Mock()

    def shell():
        return SimpleNamespace(
            _content_safety_task=object(),
            _pending_content_safety_paths=set(paths),
            state=SimpleNamespace(finish_long_operation=Mock()),
            scan_cancel_button=SimpleNamespace(hide=Mock()),
            statusBar=lambda:status,
            content_safety=policy,
            _refresh_content_safety_views=refreshed,
        )

    completed=shell()
    TagManagerWindow._content_safety_complete(
        completed,
        {
            "paths":paths,"checked":2,"reused":0,"cancelled":False,
        },
    )
    refreshed.assert_called_once_with(paths)

    refreshed.reset_mock()
    policy._pending_validation.update(str(path) for path in paths)
    cancelled=shell()
    TagManagerWindow._content_safety_complete(
        cancelled,
        {
            "paths":paths,"checked":1,"reused":0,"cancelled":True,
        },
    )
    refreshed.assert_called_once_with(paths)
    assert policy.cached_rating(paths[1])=="unknown"
    assert "paused" in policy.cached_basis(paths[1])

    refreshed.reset_mock()
    policy._pending_validation.update(str(path) for path in paths)
    failed=shell()
    TagManagerWindow._content_safety_failed(
        failed,"synthetic failure",paths
    )
    refreshed.assert_called_once_with(paths)
    assert all(policy.cached_rating(path)=="unknown" for path in paths)
    assert all(
        "could not be checked" in policy.cached_basis(path)
        for path in paths
    )


def test_rating_completion_updates_cards_in_place_without_gallery_rebuild(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    changed=tmp_path/"changed.png"; unchanged=tmp_path/"unchanged.png"
    _settings,policy=_policy(changed,rating="general",hidden=())
    policy._latest[str(unchanged)]="general"
    policy._basis[str(unchanged)]="Confirmed general rating"
    parent=QWidget()
    changed_card=ImageCard(changed,parent)
    unchanged_card=ImageCard(unchanged,parent)
    policy(changed,changed_card); policy(unchanged,unchanged_card)
    dataset=SimpleNamespace(
        render_page=Mock(),resume_visible_background_work=Mock(),
    )
    ingest=SimpleNamespace(render_page=Mock())
    review=SimpleNamespace(refresh=Mock())
    shell=SimpleNamespace(
        content_safety=policy,dataset_page=dataset,ingest_page=ingest,
        review_page=review,findChildren=parent.findChildren,
    )
    policy._latest[str(changed)]="sensitive"
    policy._basis[str(changed)]="Confirmed sensitive rating"

    TagManagerWindow._refresh_content_safety_views(shell,(changed,))

    assert changed_card._content_rating=="sensitive"
    assert unchanged_card._content_rating=="general"
    dataset.render_page.assert_not_called()
    ingest.render_page.assert_not_called()
    review.refresh.assert_not_called()
    dataset.resume_visible_background_work.assert_called_once_with()
    parent.close(); app.processEvents()


def test_training_projection_sensitivity_caption_tracks_live_preview_state(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.training_caption_projection_widget import (
        TrainingCaptionProjectionWidget,
    )

    path=tmp_path/"automation.png"
    settings,policy=_policy(path,rating="explicit")
    policy._pending_validation.add(str(path))
    preview=ProtectedImageView(policy=policy,settings=settings)
    caption=QLabel()
    shell=SimpleNamespace(
        protected_preview=preview,preview_caption=caption
    )
    preview.protection_changed.connect(
        lambda:TrainingCaptionProjectionWidget._update_preview_caption(shell)
    )

    preview.set_image(_pixmap(),path)
    app.processEvents()
    assert "Sensitivity: Checking content rating" in caption.text()

    policy.mark_unavailable((path,))
    preview.refresh_protection(
        preserve_temporary_reveal=True
    )
    app.processEvents()
    assert "Sensitivity: No dependable rating yet" in caption.text()

    policy._latest[str(path)]="explicit"
    policy._basis[str(path)]="Confirmed explicit rating"
    preview.refresh_protection(
        preserve_temporary_reveal=True
    )
    app.processEvents()
    assert "Sensitivity: Explicit" in caption.text()
    preview.close()


def test_opening_editor_does_not_reveal_originating_gallery_card(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    path=tmp_path/"protected.png"
    card=ImageCard(path)
    card.set_content_blurred(True,"explicit")
    opened=[]
    card.edit_requested.connect(opened.append)

    card.activate_default()

    assert opened==[str(path)]
    assert card._content_blurred is True
    assert isinstance(card.preview.graphicsEffect(),QGraphicsBlurEffect)
    card.close()


def test_revealed_gallery_context_menu_hides_image_and_forgets_session_reveal(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)

    path=tmp_path/"protected.png"
    settings,policy=_policy(path)
    card=ImageCard(path)
    policy(path,card)
    before_policy=(
        settings.gallery_content_level,
        tuple(settings.gallery_hidden_ratings),
        settings.gallery_blur_unknown,
        policy.cached_rating(path),
    )
    card.reveal_content()
    assert card._content_blurred is False
    assert card._content_protection_required is True
    assert policy.is_revealed(path)

    menu,actions=card._build_context_menu()
    labels=[action.text() for action in menu.actions()]
    assert "Hide Image Again" in labels
    assert "Reveal Blurred Image" not in labels

    class MenuChoice:
        @staticmethod
        def exec(_position):
            return actions["hide_again"]

    monkeypatch.setattr(
        card,"_build_context_menu",lambda:(MenuChoice(),actions)
    )
    card._show_context_menu(QPoint())

    assert card._content_blurred is True
    assert isinstance(card.preview.graphicsEffect(),QGraphicsBlurEffect)
    assert not policy.is_revealed(path)
    assert (
        settings.gallery_content_level,
        tuple(settings.gallery_hidden_ratings),
        settings.gallery_blur_unknown,
        policy.cached_rating(path),
    )==before_policy
    card.close()


def test_editor_and_feedback_screenshot_restore_preview_protection(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    import qt_app.image_data_editor as editor_module

    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json"
    )
    path=tmp_path/"protected.png"
    image=QImage(80,60,QImage.Format_RGB32)
    image.fill(0xFF663399)
    assert image.save(str(path),"PNG")
    record=ImageRecord(path)
    knowledge=TagDatabase(tmp_path/"tags.json")
    characters=CharacterDatabase(tmp_path/"characters")
    characters.load()
    settings,policy=_policy(path)
    before_annotation=record.annotation.to_dict()
    before_image=path.read_bytes()
    before_policy=(
        settings.gallery_content_level,
        tuple(settings.gallery_hidden_ratings),
        settings.gallery_blur_unknown,
        settings.remember_content_reveals,
    )
    editor=editor_module.ImageDataEditor(
        record,
        settings=settings,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
        preview_image=image,
        content_safety=policy,
    )
    editor.show()
    app.processEvents()
    try:
        assert isinstance(
            editor.preview.image_label.graphicsEffect(),
            QGraphicsBlurEffect,
        )
        editor.protected_preview.reveal_temporarily()
        app.processEvents()
        assert editor.preview.image_label.graphicsEffect() is None

        screenshot=TagManagerWindow._bug_report_screenshot(
            SimpleNamespace(),editor
        )
        assert screenshot
        assert isinstance(
            editor.preview.image_label.graphicsEffect(),
            QGraphicsBlurEffect,
        )
        assert editor.protected_preview.reveal_button.text()==(
            "Reveal Temporarily"
        )
        assert record.annotation.to_dict()==before_annotation
        assert path.read_bytes()==before_image
        assert (
            settings.gallery_content_level,
            tuple(settings.gallery_hidden_ratings),
            settings.gallery_blur_unknown,
            settings.remember_content_reveals,
        )==before_policy
    finally:
        editor.close()


def test_dataset_requests_ratings_only_for_the_visible_page(monkeypatch,tmp_path):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module
    from qt_app.dataset_page import DatasetPage

    paths=[tmp_path/f"dataset_{index:03}.png" for index in range(80)]
    visible=paths[24:48]
    policy=Mock(); policy.unclassified.side_effect=lambda values:list(values)
    monkeypatch.setattr(dataset_module,"content_safety_policy",lambda:policy)
    control=lambda:Mock()
    page=SimpleNamespace(
        settings=SimpleNamespace(
            gallery_page_size=24,gallery_hidden_ratings=["explicit"],
            gallery_content_level="explicit",gallery_blur_unknown=True,
            gallery_card_width=180,
        ),
        dataset=SimpleNamespace(
            images=paths,roots=(tmp_path,),
            scoped_managers=lambda:(SimpleNamespace(images=paths),),
            storage_availability=lambda _path:SimpleNamespace(readable=True),
        ),
        filtered=paths,page=1,current_path=paths[0],current_record=None,
        batch_selected=set(),_readiness_cache={path:object() for path in visible},
        gallery=SimpleNamespace(set_paths=Mock(),cards={}),
        gallery_columns=lambda:4,_last_gallery_columns=0,
        _configure_gallery_card=Mock(),update_responsive_layout=Mock(),
        inspector=control(),result_label=control(),page_label=control(),
        previous=control(),next=control(),workflow_tabs=control(),
        gallery_scroll=control(),
        gallery_toolbar=control(),gallery_density=control(),
        selection_header=control(),select_page_button=control(),
        select_all_button=control(),selection_group=control(),
        no_library_panel=control(),empty_library_panel=control(),
        empty_results_panel=control(),
        batch_actions=control(),
        update_selection_controls=Mock(),content_ratings_requested=Mock(),
        _filter_state_task=None,_start_workflow_filter_scan=Mock(),
        _queue_responsive_layout=Mock(),
    )

    DatasetPage.render_page(page)

    assert policy.unclassified.call_args.args[0]==visible
    assert len(policy.unclassified.call_args.args[0])==24


def test_ingest_requests_ratings_only_for_the_visible_page(monkeypatch,tmp_path):
    _app(monkeypatch)
    import qt_app.ingest_page as ingest_module
    from qt_app.ingest_page import IngestPage

    paths=[tmp_path/f"ingest_{index:03}.png" for index in range(80)]
    visible=paths[48:72]
    policy=Mock(); policy.unclassified.side_effect=lambda values:list(values)
    monkeypatch.setattr(ingest_module,"content_safety_policy",lambda:policy)
    control=lambda:Mock()
    page=SimpleNamespace(
        settings=SimpleNamespace(
            gallery_page_size=24,gallery_hidden_ratings=["explicit"],
            gallery_content_level="explicit",gallery_blur_unknown=True,
            gallery_card_width=180,
        ),
        images=paths,page=2,current_path=paths[0],current_record=None,
        selected=set(),_move_undo_context=False,
        _available_paths=lambda:(paths,0,len(paths)),
        gallery=SimpleNamespace(set_paths=Mock(),cards={}),
        gallery_columns=lambda:4,_last_gallery_columns=0,
        _configure_gallery_card=Mock(),update_responsive_layout=Mock(),
        review_panel=control(),count=control(),page_label=control(),
        previous=control(),next=control(),gallery_density=control(),
        state_filter_control=control(),select_page_button=control(),
        select_all_button=control(),selection_header=control(),
        batch_actions=control(),organize_button=control(),
        completion_panel=control(),update_selection=Mock(),
        content_ratings_requested=Mock(),
        _scan_visible_states_if_idle=Mock(),
    )

    IngestPage.render_page(page)

    assert policy.unclassified.call_args.args[0]==visible
    assert len(policy.unclassified.call_args.args[0])==24
