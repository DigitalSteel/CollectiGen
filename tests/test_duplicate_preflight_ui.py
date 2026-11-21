from __future__ import annotations

import os
import shutil
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image,ImageDraw
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QLabel

from core import (
    AppSettings,BackgroundJobManager,DuplicateDecisionStore,
    DuplicateFinderService,DuplicateIndex,LibraryProfile,
    LibraryProfileRegistry,LibraryRole,
)
from core.duplicate_preflight import build_duplicate_preflight_scope
from qt_app.duplicate_preflight_dialog import (
    DuplicatePreflightDialog,_gallery_duplicate_options,
    duplicate_preflight_context,run_gallery_duplicate_check,
)
from qt_app.preparation_controls import PreparationControls
from qt_app.preparation_impact_dialog import PreparationImpactContext


pytestmark=pytest.mark.usefixtures("qt_test_scope")


def _image(path: Path,variant: int=0) -> Path:
    image=Image.new("RGB",(96,80),(30+variant,80,145))
    draw=ImageDraw.Draw(image)
    draw.rectangle((8,10,84,66),outline=(245,220,30),width=5)
    draw.ellipse((20,18,55,54),fill=(210,35,90))
    image.save(path)
    return path


def _settle(scope,condition,timeout: float=8) -> None:
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        scope.app.processEvents(); time.sleep(.01); scope.app.processEvents()
        if condition():return
    raise AssertionError("Qt duplicate preflight work did not settle")


def _fixture_state(tmp_path,*,included=("library-a","library-b")):
    ingest=tmp_path/"ingest"; first_root=tmp_path/"library-a"
    second_root=tmp_path/"library-b"; excluded_root=tmp_path/"library-excluded"
    for root in (ingest,first_root,second_root,excluded_root):root.mkdir()
    incoming=_image(ingest/"incoming.png")
    first=_image(first_root/"first.png",variant=7)
    second=second_root/"second.png"; shutil.copyfile(incoming,second)
    excluded=excluded_root/"excluded.png"; shutil.copyfile(incoming,excluded)
    profiles=(
        LibraryProfile.create(
            "First",first_root,LibraryRole.NETWORK_SHARED,stable_id="library-a",
        ),
        LibraryProfile.create(
            "Second",second_root,LibraryRole.NETWORK_SHARED,stable_id="library-b",
        ),
        LibraryProfile.create(
            "Excluded",excluded_root,LibraryRole.NETWORK_SHARED,
            stable_id="library-excluded",
        ),
    )
    settings=AppSettings(
        ingest_directory=str(ingest),recycle_directory=str(tmp_path/"recycle"),
        active_library_id="library-a",library_scope_ids=list(included),
    )
    settings.set_library_registry(
        LibraryProfileRegistry(profiles),active_library_id="library-a",
    )
    settings.library_scope_ids=list(included); settings.save=Mock()
    managers={
        "library-a":SimpleNamespace(images=[first],readable_images=[first]),
        "library-b":SimpleNamespace(images=[second],readable_images=[second]),
        "library-excluded":SimpleNamespace(
            images=[excluded],readable_images=[excluded],
        ),
    }
    availability={key:"current" for key in managers}
    dataset=SimpleNamespace(
        profile_manager=lambda identity:(
            next((value for value in profiles if value.stable_id==identity),None),
            managers.get(identity),
        ) if identity in managers else (None,None),
        library_availability=lambda identity:availability.get(identity,"not_loaded"),
    )
    jobs=BackgroundJobManager(limits={"cpu":1,"io":1})
    state=SimpleNamespace(
        settings=settings,dataset=dataset,jobs=jobs,selected_library_id="library-a",
        knowledge=SimpleNamespace(find=lambda _value:None),
        duplicates=DuplicateFinderService(
            DuplicateIndex(tmp_path/"cache"/"duplicates.sqlite3"),
            DuplicateDecisionStore(tmp_path/"user"/"duplicate-decisions.json"),
        ),
        recycle=Mock(),
    )
    impact=PreparationImpactContext(
        (incoming,),jobs,Mock(),lambda:True,owner=None,
    )
    page=SimpleNamespace(
        state=state,settings=settings,_shutdown_requested=False,
        library_paths_changed=Mock(),edit_gallery_image=Mock(),
    )
    return state,page,impact,managers,(incoming,first,second,excluded)


def test_preflight_scope_uses_saved_included_libraries_not_active_dataset_view(
    tmp_path,qt_test_scope,
):
    state,page,impact,managers,paths=_fixture_state(tmp_path)
    try:
        context=duplicate_preflight_context(page,impact)
        assert [value.stable_id for value in context.plan.libraries]==[
            "library-a","library-b",
        ]
        prepared=build_duplicate_preflight_scope(context.plan)
        source_ids={item.source_id for item in prepared.scope.items}
        assert source_ids=={"ingest","library-a","library-b"}
        assert str(paths[2]) in {str(item.path) for item in prepared.scope.items}
        assert str(paths[3]) not in {str(item.path) for item in prepared.scope.items}
        assert context.is_current()
        state.settings.active_library_id="library-b"
        assert context.is_current(),"changing the active view is not an inclusion change"
        managers["library-b"].images[0]=paths[3]
        assert context.is_current(),"cheap UI checks intentionally avoid inventory walks"
        assert not context.is_scope_current(prepared)
        managers["library-b"].images=list(managers["library-b"].images)
        assert not context.is_current()
    finally:
        assert state.jobs.shutdown(wait=True)


def test_shared_ingest_options_offer_exact_default_and_cancel_saves_nothing(
    tmp_path,qt_test_scope,monkeypatch,
):
    settings=AppSettings(); settings.save=Mock()
    controls=PreparationControls(settings,inline_options=False)
    impact=PreparationImpactContext(
        (tmp_path/"one.png",),Mock(),Mock(),lambda:True,
    )
    controls.impact_context_provider=lambda:impact
    controls.set_scope(1,button_text="Prepare Selected (1)",description="one image")
    cancelled=Mock(return_value=False)
    controls.duplicate_preflight_runner=cancelled
    requested=Mock(); controls.requested.connect(requested)
    dialog,editor=controls.create_options_dialog()
    qt_test_scope.show(dialog)
    try:
        tabs=dialog.choice_sections.tabBar()
        assert dialog.choice_sections.tabText(0)=="Preparation Steps"
        assert dialog.choice_sections.tabText(1)=="Duplicates"
        assert editor.suggest_tags.isVisible()
        assert not dialog.create_duplicate_fingerprints.isVisible()
        QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(1).center())
        assert dialog.create_duplicate_fingerprints.isVisible()
        assert not editor.suggest_tags.isVisible()
        assert not dialog.duplicate_preflight_check.isChecked()
        assert not dialog.duplicate_preflight_similar.isEnabled()
        assert dialog.create_duplicate_fingerprints.isChecked()
        dialog.create_duplicate_fingerprints.setChecked(False)
        dialog.duplicate_preflight_check.setChecked(True)
        assert dialog.duplicate_preflight_similar.isEnabled()
        assert not dialog.duplicate_preflight_similar.isChecked()
        assert not dialog.duplicate_preflight_lower.isEnabled()
        dialog.duplicate_preflight_similar.setChecked(True)
        assert dialog.duplicate_preflight_lower.isEnabled()
        assert dialog.duplicate_preflight_lower.value()==95
        assert dialog.duplicate_preflight_upper.value()==100
        assert "include visual candidates from 95–100%" in dialog.duplicate_summary.text()
        dialog.duplicate_preflight_lower.setValue(90)
        assert "90–100%" in dialog.duplicate_summary.text()
        QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(0).center())
        assert editor.suggest_tags.isVisible()
        assert dialog.duplicate_preflight_similar.isChecked()
        assert not dialog.create_duplicate_fingerprints.isChecked()
        assert "Skip fingerprints" in dialog.duplicate_summary.text()
        monkeypatch.setattr(dialog,"exec",lambda:QDialog.Accepted)
        monkeypatch.setattr(
            controls,"create_options_dialog",lambda _mode:(dialog,editor),
        )
        controls._action_requested("full")
        cancelled.assert_called_once()
        requested.assert_not_called(); settings.save.assert_not_called()
        assert settings.ingest_create_duplicate_fingerprints is True
        assert controls.take_submitted_fingerprints() is None

        dataset_controls=PreparationControls(settings,inline_options=False)
        dataset_controls.impact_context_provider=lambda:impact
        dataset_dialog,_dataset_editor=dataset_controls.create_options_dialog()
        assert not hasattr(dataset_dialog,"duplicate_preflight_check")
        assert dataset_dialog.create_duplicate_fingerprints.isChecked()
        assert dataset_dialog.choice_sections.tabText(1)=="Duplicates"
        dataset_dialog.close(); dataset_controls.close()
    finally:
        dialog.close(); controls.close()


def test_exact_preflight_summary_and_canonical_handoff_keep_preparation_explicit(
    tmp_path,qt_test_scope,monkeypatch,
):
    state,page,impact,_managers,paths=_fixture_state(tmp_path)
    context=duplicate_preflight_context(page,impact)
    dialog=DuplicatePreflightDialog(context)
    observed=[]

    def inspect_review(review):
        observed.append(review)
        assert review.frozen_mode=="preflight" and not review.training_mode
        assert review.report is dialog.report
        assert review.reference.isHidden()
        assert not hasattr(review,"edit") and not review.resolve.isHidden()
        assert review.scope.currentData()=="preflight"
        review.reject()
        return QDialog.Rejected

    monkeypatch.setattr(
        "qt_app.duplicate_preflight_dialog.DuplicateFinderDialog.exec",
        inspect_review,
    )
    try:
        qt_test_scope.show(dialog)
        _settle(
            qt_test_scope,
            lambda:dialog._task is None and dialog.report is not None,
        )
        assert dialog.report.include_similar is False
        assert dialog.report.incoming_identities==dialog.prepared.incoming_identities
        relations=[
            relation for group in dialog.report.groups
            for relation in group.relations
        ]
        assert relations and all(value.kind in {"byte_exact","pixel_exact"} for value in relations)
        assert all(
            (value.first_identity in dialog.prepared.incoming_identities)
            !=(value.second_identity in dialog.prepared.incoming_identities)
            for value in relations
        )
        assert str(paths[2]) in {str(value.path) for value in dialog.report.records.values()}
        assert str(paths[3]) not in {str(value.path) for value in dialog.report.records.values()}
        assert "potential duplicate" in dialog.result_summary.text().casefold()
        assert "byte-identical" in dialog.result_detail.text().casefold()
        assert "unchanged reused" in dialog.cache_summary.text().casefold()
        assert "Dataset checked:" in dialog.dataset_summary.text()
        assert dialog.continue_button.text()=="Start Preparation"
        assert dialog.continue_button.isEnabled()
        assert dialog.review_button.isEnabled()
        badge=state.duplicates.badge_for_path(paths[0])
        assert badge is not None and badge.kind=="exact"
        assert dialog.result()!=QDialog.Accepted
        dialog.open_review()
        _settle(qt_test_scope,lambda:len(observed)==1 and dialog._task is None)
        assert dialog.result()!=QDialog.Accepted
        dialog.continue_preparation()
        _settle(qt_test_scope,lambda:dialog.result()==QDialog.Accepted)
        assert dialog.result()==QDialog.Accepted
        state.settings.save.assert_not_called()
    finally:
        dialog.close()
        assert state.jobs.shutdown(wait=True)


def test_active_duplicate_job_is_joined_and_cancel_resume_never_auto_continues(
    tmp_path,qt_test_scope,
):
    state,page,impact,_managers,_paths=_fixture_state(tmp_path)
    context=duplicate_preflight_context(page,impact)
    prepared=build_duplicate_preflight_scope(context.plan)
    report=state.duplicates.search(
        prepared.scope,include_similar=False,
        incoming_identities=prepared.incoming_identities,
    )
    release=threading.Event()
    key=state.duplicates.search_key(
        prepared.scope,95,100,include_similar=False,
        incoming_identities=prepared.incoming_identities,
    )
    existing=state.jobs.submit(
        "Existing duplicate preflight",
        lambda _job:(release.wait(3),report)[1],resource="cpu",key=key,
    )
    dialog=DuplicatePreflightDialog(context)
    dialog.prepared=prepared
    try:
        qt_test_scope.show(dialog)
        _settle(
            qt_test_scope,
            lambda:dialog._task is not None and dialog._task.job_id==existing.id,
        )
        assert state.jobs.scheduler_snapshot()["deduplicated"]>=1
        assert dialog.result()!=QDialog.Accepted
        dialog.cancel_work()
        assert dialog._task is None
        assert not dialog.continue_button.isEnabled()
        assert dialog.retry_button.isVisible()
        assert "paused safely" in dialog.status.text().casefold()
        assert dialog.result()!=QDialog.Accepted
        release.set()
        _settle(qt_test_scope,lambda:existing.state in {"cancelled","complete"})
        dialog.start_check()
        _settle(
            qt_test_scope,
            lambda:dialog._task is None and dialog.report is not None,
        )
        assert dialog.continue_button.isEnabled()
        assert dialog.result()!=QDialog.Accepted
    finally:
        release.set(); dialog.close()
        assert state.jobs.shutdown(wait=True)


def test_supported_1080p_configuration_progress_summary_and_stale_states(
    tmp_path,qt_test_scope,
):
    state,page,impact,managers,_paths=_fixture_state(tmp_path)
    context=duplicate_preflight_context(page,impact)
    dialog=DuplicatePreflightDialog(
        context,include_similar=True,lower_similarity=88,upper_similarity=100,
    )
    try:
        qt_test_scope.show(dialog)
        assert dialog.geometry().width()<=1920 and dialog.geometry().height()<=1080
        assert dialog.progress.isVisible() or dialog.report is not None
        _settle(
            qt_test_scope,
            lambda:dialog._task is None and dialog.report is not None,
        )
        assert "inclusive 88–100%" in dialog.mode_label.text()
        assert dialog.summary_panel.isVisible()
        capture_root=os.environ.get("COLLECTIGEN_DUPLICATE_CAPTURE_ROOT")
        if capture_root:
            from PySide6.QtGui import QFont,QFontDatabase
            from qt_app.theme import apply_theme

            if os.name=="nt" and "Segoe UI" not in QFontDatabase.families():
                font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
                for name in ("segoeui.ttf","segoeuib.ttf"):
                    assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
            qt_test_scope.app.setFont(QFont("Segoe UI",10))
            apply_theme(qt_test_scope.app,"dark",False)
            dialog.resize(900,560)
            qt_test_scope.app.processEvents()
            destination=Path(capture_root)
            destination.mkdir(parents=True,exist_ok=True)
            assert dialog.grab().save(str(destination/"duplicate-check-summary.png"))
        names={
            child.accessibleName() for child in dialog.findChildren(QLabel)
            if child.accessibleName()
        }
        assert "Exact duplicate preflight scope" in names
        assert "Duplicate preflight status" in names
        managers["library-b"].images[0]=_paths[3]
        assert context.is_current()
        dialog.continue_preparation()
        _settle(qt_test_scope,lambda:dialog._task is None)
        assert not dialog.continue_button.isEnabled()
        assert not dialog.review_button.isEnabled()
        assert "paths changed after the check" in dialog.status.text().casefold()
    finally:
        dialog.close()
        assert state.jobs.shutdown(wait=True)


def test_unavailable_dataset_coverage_is_not_reported_as_no_match(
    tmp_path,qt_test_scope,
):
    state,page,impact,managers,_paths=_fixture_state(tmp_path)
    managers["library-a"].images=[]; managers["library-b"].images=[]
    context=duplicate_preflight_context(page,impact)
    dialog=DuplicatePreflightDialog(context)
    try:
        qt_test_scope.show(dialog)
        _settle(
            qt_test_scope,
            lambda:dialog._task is None and dialog._coverage_unavailable,
        )
        summary=dialog.result_summary.text().casefold()
        assert "unavailable" in summary and "not a no-match result" in summary
        assert dialog.report is None
        assert not dialog.review_button.isEnabled()
        assert dialog.continue_button.isEnabled()
        assert dialog.result()!=QDialog.Accepted
    finally:
        dialog.close()
        assert state.jobs.shutdown(wait=True)


def test_gallery_duplicate_options_are_local_exact_default_and_cancel_cleanly(
    tmp_path,qt_test_scope,monkeypatch,
):
    state,page,_impact,_managers,paths=_fixture_state(tmp_path)
    page.images=[paths[0]]
    inspected=[]
    def reject_options(dialog):
        inspected.append(dialog)
        assert not dialog.include_similar_check.isChecked()
        assert dialog.lower_similarity.value()==95
        assert dialog.upper_similarity.value()==100
        assert not dialog.lower_similarity.isEnabled()
        dialog.include_similar_check.setChecked(True)
        assert dialog.lower_similarity.isEnabled()
        return QDialog.Rejected
    monkeypatch.setattr(QDialog,"exec",reject_options)
    try:
        assert run_gallery_duplicate_check(page,(paths[0],paths[0]))==QDialog.Rejected
        assert len(inspected)==1
        assert getattr(page,"_duplicate_preflight_dialog",None) is None
        state.settings.save.assert_not_called()
        assert not state.jobs.jobs
    finally:
        assert state.jobs.shutdown(wait=True)


def test_gallery_duplicate_helper_uses_exact_supplied_scope_without_preparation(
    tmp_path,qt_test_scope,monkeypatch,
):
    state,page,_impact,_managers,paths=_fixture_state(tmp_path)
    page.images=[paths[0]]; page.preparation_controls=Mock(); page.render_page=Mock()
    monkeypatch.setattr(
        "qt_app.duplicate_preflight_dialog._gallery_duplicate_options",
        lambda _parent:(False,88.0,100.0),
    )
    observed=[]
    def inspect_check(dialog):
        observed.append(dialog)
        qt_test_scope.show(dialog)
        _settle(
            qt_test_scope,
            lambda:dialog._task is None and dialog.report is not None,
        )
        assert dialog.standalone and dialog.purpose=="gallery"
        assert dialog.continue_button is None
        assert dialog.buttons.button(QDialogButtonBox.Close) is not None
        assert dialog.context.plan.incoming_paths==(paths[0],)
        assert dialog.report.include_similar is False
        assert dialog.report.incoming_identities==dialog.prepared.incoming_identities
        relations=[
            relation for group in dialog.report.groups
            for relation in group.relations
        ]
        assert relations and all(
            relation.kind in {"byte_exact","pixel_exact"}
            for relation in relations
        )
        assert "gallery" in dialog.windowTitle().casefold()
        original_root=page.settings.ingest_directory
        page.settings.ingest_directory=str(tmp_path/"changed-ingest")
        assert not dialog.context.is_current()
        page.settings.ingest_directory=original_root
        page.images[0]=paths[1]
        assert dialog.context.is_current()
        assert not dialog.context.is_scope_current(dialog.prepared)
        dialog.reject()
        return QDialog.Rejected
    monkeypatch.setattr(DuplicatePreflightDialog,"exec",inspect_check)
    try:
        result=run_gallery_duplicate_check(page,(paths[0],paths[0]))
        assert result==QDialog.Rejected and len(observed)==1
        state.settings.save.assert_not_called()
        page.preparation_controls.assert_not_called()
        page.render_page.assert_called_once_with()
        assert getattr(page,"_duplicate_preflight_dialog",None) is None
    finally:
        assert state.jobs.shutdown(wait=True)


def test_ingest_gallery_enables_duplicate_check_and_forwards_exact_selection(
    tmp_path,qt_test_scope,monkeypatch,
):
    from qt_app.gallery import ImageCardGrid
    from qt_app.ingest_page import IngestPage

    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    card=Mock(); card.allow_duplicate_check=False
    duplicate=SimpleNamespace(
        kind="similar",match_count=2,scope_label="Latest Ingest check",
        exact_relation_count=0,visual_relation_count=2,truncated=False,
    )
    duplicates=SimpleNamespace(badge_for_path=Mock(return_value=duplicate))
    page=SimpleNamespace(
        state=SimpleNamespace(duplicates=duplicates),
        selected=set(),
        stage_tabs=None,_attention_report=SimpleNamespace(
            display_name_for=lambda path:Path(path).name,
        ),
        _attention_items_for_path=lambda _path:(),
        _state_for=lambda _path:(None,"ready","Current",""),
        _state_cache={},
    )
    IngestPage._configure_gallery_card(page,first,card)
    assert card.allow_duplicate_check is True
    card.set_duplicate_candidate.assert_called_once_with(
        "similar",match_count=2,scope_label="Latest Ingest check",
        exact_relations=0,visual_relations=2,truncated=False,
    )
    duplicates.badge_for_path.assert_called_once_with(first)

    forwarded=[]
    monkeypatch.setattr(
        "qt_app.duplicate_preflight_dialog.run_gallery_duplicate_check",
        lambda owner,paths:forwarded.append((owner,tuple(paths))),
    )
    grid=ImageCardGrid(); grid._all_selected={str(second),str(first)}
    grid.duplicate_check_requested.connect(
        lambda paths:IngestPage.check_duplicates_from_gallery(page,paths)
    )
    try:
        grid._check_duplicates(str(first),"selected")
        qt_test_scope.app.processEvents()
        assert forwarded==[(page,tuple(sorted((first,second))))]
    finally:
        grid.close()


def test_ingest_scan_retires_prior_badges_without_duplicate_work(tmp_path):
    from qt_app.ingest_page import IngestPage

    image=tmp_path/"incoming.png"
    duplicates=SimpleNamespace(invalidate_badges=Mock())
    page=SimpleNamespace(
        _scan_task=None,_batch_task=None,images=[image],_loaded_folder="old",
        selected={image},page=2,_state_cache={image:object()},
        _known_record_paths={image},_trusted_workflow_paths={image},
        _workflow_index=object(),state=SimpleNamespace(duplicates=duplicates),
        settings=SimpleNamespace(ingest_directory=""),render_page=Mock(),
    )

    IngestPage.scan(page,automatic=True)

    duplicates.invalidate_badges.assert_called_once_with([image])
    assert page.images==[] and page.selected==set()
    page.render_page.assert_called_once_with()


@pytest.mark.parametrize("enabled",[True,False])
def test_editor_style_shared_prepare_keeps_fingerprint_choice_and_footer_visible(tmp_path,qt_test_scope,monkeypatch,enabled):
    from PySide6.QtCore import QPoint,QRect
    settings=AppSettings(ingest_create_duplicate_fingerprints=not enabled,prepare_ai_skip_unit="months",prepare_ai_skip_value=2)
    settings.save=Mock()
    controls=PreparationControls(settings,inline_options=False)
    controls.set_scope(1,button_text="Prepare Image",description="this image")
    dialog,editor=controls.create_options_dialog()
    qt_test_scope.show(dialog);dialog.resize(900,620);qt_test_scope.app.processEvents()
    try:
        tabs=dialog.choice_sections.tabBar()
        QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(1).center())
        assert dialog.create_duplicate_fingerprints.isVisible()
        assert editor.skip_unit.currentData()=="months"
        assert not hasattr(dialog,"duplicate_preflight_check")
        dialog.create_duplicate_fingerprints.setChecked(enabled)
        buttons=dialog.findChild(QDialogButtonBox)
        assert not dialog.options_scroll.isAncestorOf(buttons)
        for index,area in ((0,dialog.options_scroll),(1,dialog.duplicates_scroll)):
            QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(index).center())
            for position in (0,area.verticalScrollBar().maximum()):
                area.verticalScrollBar().setValue(position);qt_test_scope.app.processEvents()
                assert dialog.rect().contains(QRect(buttons.mapTo(dialog,QPoint()),buttons.size()))
        monkeypatch.setattr(dialog,"exec",lambda:QDialog.Accepted)
        monkeypatch.setattr(controls,"create_options_dialog",lambda _mode:(dialog,editor))
        controls._action_requested("full")
        assert controls.take_submitted_fingerprints() is enabled
        assert settings.ingest_create_duplicate_fingerprints is enabled
        settings.save.assert_called_once()
    finally:
        controls.close()
