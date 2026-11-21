import json
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from core.content_sensitivity import protective_display_rating
from core.dataset_index import DatasetIndex
from core.dataset_manager import DatasetManager
from core.library_profiles import LibraryProfile,LibraryProfileRegistry,LibraryRole
from core.onboarding import (
    ONBOARDING_VERSION, apply_starting_preset, checkpoint_onboarding,
    is_genuinely_new_profile, reset_onboarding_progress, save_settings_verified,
    should_offer_onboarding, validate_locations,
)
from core.settings import AppSettings


def test_new_profile_detection_and_upgrade_profiles_are_not_mistaken_for_first_run(tmp_path):
    user = tmp_path / "user"; settings_path = user / "settings.json"

    assert is_genuinely_new_profile(user, settings_path)
    user.mkdir(); (user / "tags.json").write_text("{}", encoding="utf-8")
    assert not is_genuinely_new_profile(user, settings_path)

    upgraded_path = tmp_path / "upgraded.json"
    upgraded_path.write_text(json.dumps({"working_directory": "D:/library"}), encoding="utf-8")
    upgraded = AppSettings.load(upgraded_path)
    assert upgraded.onboarding_status == "legacy"
    assert not should_offer_onboarding(upgraded, genuinely_new=False)

    resumed = AppSettings(onboarding_status="in_progress")
    assert should_offer_onboarding(resumed, genuinely_new=False)
    assert should_offer_onboarding(AppSettings(), genuinely_new=True)


def test_location_validation_rejects_overlapping_image_and_model_roots(tmp_path):
    incoming = tmp_path / "incoming"; working = tmp_path / "working"
    problems = tmp_path / "problems"; models = tmp_path / "models"
    for folder in (incoming, working, problems, models): folder.mkdir()

    valid = validate_locations({
        "ingest_directory": str(incoming), "working_directory": str(working),
        "problems_directory": str(problems), "ai_models_directory": str(models),
    })
    assert valid.valid
    assert all(item.free_bytes is not None for item in valid.locations)

    nested = validate_locations({
        "ingest_directory": str(working / "incoming"), "working_directory": str(working),
        "problems_directory": str(problems), "ai_models_directory": str(models),
    })
    assert not nested.valid
    assert any("must not be the same folder or nested" in error for error in nested.errors)


def test_location_validation_explains_read_only_shared_portable_and_low_space(tmp_path):
    local=tmp_path/"local"; local.mkdir()
    with patch("core.onboarding.os.access",return_value=False):
        readonly=validate_locations({"working_directory":str(local)})
    assert not readonly.valid
    assert "read-only" in readonly.errors[0]

    with patch("core.onboarding._nearest_existing",return_value=local), \
         patch("core.onboarding.shutil.disk_usage",return_value=SimpleNamespace(free=8*1024**3)):
        shared=validate_locations({"working_directory":r"\\server\shared\library"})
    assert shared.valid and shared.locations[1].network
    assert "this computer" in shared.warnings[0]

    with patch("core.onboarding.shutil.disk_usage",return_value=SimpleNamespace(free=1024**3)):
        portable=validate_locations({"ai_models_directory":str(local)})
    assessment=next(item for item in portable.locations if item.key=="ai_models_directory")
    assert "Local or removable" in assessment.detail
    assert any("less than 4 GiB" in warning and "exact required space" in warning for warning in portable.warnings)


def test_named_library_location_validation_keeps_typed_peers_separate_from_machine_roles(
    tmp_path,
):
    incoming=tmp_path/"incoming"; problems=tmp_path/"problems"
    models=tmp_path/"models"; private_root=tmp_path/"private"
    shared_root=tmp_path/"shared"
    for folder in (incoming,problems,models,private_root,shared_root):
        folder.mkdir()
    private=LibraryProfile.create(
        "Private Work",private_root,LibraryRole.LOCAL_ONLY,
    )
    shared=LibraryProfile.create(
        "Studio NAS",shared_root,LibraryRole.NETWORK_SHARED,
    )

    valid=validate_locations({
        "ingest_directory":str(incoming),
        "problems_directory":str(problems),
        "ai_models_directory":str(models),
    },library_profiles=(private,shared))

    assert valid.valid
    assert len(valid.locations)==5
    assert {
        item.detail.split(".",1)[0]
        for item in valid.locations if item.key.startswith("library:")
    }=={"Local Only","Network / Shared"}

    overlapping=private.with_changes(root=str(incoming/"managed"))
    invalid=validate_locations({
        "ingest_directory":str(incoming),
        "problems_directory":str(problems),
        "ai_models_directory":str(models),
    },library_profiles=(overlapping,shared))
    assert not invalid.valid
    assert any(
        'Image library "Private Work"' in error and "Incoming images" in error
        for error in invalid.errors
    )


def test_presets_never_enable_unavailable_ai_or_downloads():
    settings = AppSettings()
    settings.update_channel = "stable"
    apply_starting_preset(settings, "hands_on", wd_ready=False, joy_ready=False, consensus_ready=False)
    assert not settings.auto_run_wd_on_managed_images
    assert not settings.auto_run_joy_on_managed_images
    assert not settings.auto_merge_ai_tags
    assert settings.update_channel == "stable"
    assert settings.gallery_blur_unknown

    apply_starting_preset(settings, "hands_on", wd_ready=True, joy_ready=True, consensus_ready=True)
    assert settings.auto_run_wd_on_managed_images
    assert settings.auto_run_joy_on_managed_images
    assert settings.auto_merge_ai_tags

    settings.update_channel = "beta"
    apply_starting_preset(settings,"conservative")
    assert settings.update_channel == "beta"


def test_first_run_ai_setup_animates_unknown_work_then_shows_real_progress(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.components import IndeterminateActivityBar
    from qt_app.onboarding_dialog import FirstRunSetupProgressDialog

    app=QApplication.instance() or QApplication([])
    operation=SimpleNamespace(
        id="setup-wd",state="running",label="Setting up recommended AI Tags",
        detail="Recording the combined AI package inventory…",job_id="job-wd",
    )
    job=SimpleNamespace(
        current=0,total=0,message="",state="running",error="",
    )
    queue=SimpleNamespace(snapshot=lambda:(operation,))
    jobs=SimpleNamespace(get=lambda job_id:job if job_id=="job-wd" else None)

    with patch.object(IndeterminateActivityBar,"_motion_enabled",return_value=True):
        dialog=FirstRunSetupProgressDialog(
            AppSettings(),queue,jobs,(operation.id,),settings_path=tmp_path/"settings.json",
            run_benchmark=False,
        )
        dialog._started_at=time.monotonic()-77
        dialog._poll(); dialog.show(); app.processEvents()

        assert dialog.activity.active and dialog.activity._timer.isActive()
        assert not dialog.activity.isHidden() and dialog.progress.isHidden()
        assert "Preparing verified components…" in dialog.activity_status.text()
        assert "Elapsed 1m 17s" in dialog.activity_status.text()
        assert operation.detail in dialog.activity.accessibleDescription()
        assert operation.detail in dialog.activity_status.accessibleDescription()
        phase=dialog.activity._phase; dialog.activity._advance()
        assert dialog.activity._phase!=phase

        job.current=3; job.total=10; dialog._poll(); app.processEvents()
        assert not dialog.activity.active and dialog.activity.isHidden()
        assert not dialog.progress.isHidden() and dialog.progress.value()==3
        assert dialog.progress.format().startswith("30%")
        assert dialog.activity_status.text().startswith("Elapsed ")

        operation.state="complete"; dialog._poll(); app.processEvents()
        assert dialog._finished and not dialog.activity.active
        assert dialog.close_button.text()=="Continue" and dialog.close_button.isEnabled()
        dialog.close(); app.processEvents()


def test_indeterminate_activity_respects_disabled_widget_animation(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.components import IndeterminateActivityBar

    app=QApplication.instance() or QApplication([])
    bar=IndeterminateActivityBar()
    with patch.object(bar,"_motion_enabled",return_value=False):
        bar.set_active(True,"Preparing verified components")
    assert bar.active and not bar._timer.isActive()
    assert bar.accessibleDescription()=="Preparing verified components"
    bar.set_active(False); bar.close(); app.processEvents()


def test_first_run_benchmark_images_have_valid_geometry(tmp_path):
    from PIL import Image
    from core.first_run_ai import _synthetic_benchmark_images

    paths=_synthetic_benchmark_images(tmp_path)

    assert tuple(path.name for path in paths)==(
        "benchmark-one.png","benchmark-two.png",
    )
    with Image.open(paths[0]) as first,Image.open(paths[1]) as second:
        assert first.mode==second.mode=="RGB"
        assert first.size==(512,512) and second.size==(640,448)
        assert first.getpixel((32,16))!=(32,48,72)
        assert second.getpixel((100,100))!=(230,220,196)


def test_first_run_benchmark_reclaims_warm_ai_before_cold_measurement(monkeypatch):
    from qt_app.onboarding_dialog import FirstRunSetupProgressDialog

    service=Mock()
    service.capability_ready.return_value=True
    jobs=SimpleNamespace(
        submit=Mock(return_value=SimpleNamespace(id="benchmark-job")),
    )
    dialog=SimpleNamespace(
        _benchmark_started=False,settings=AppSettings(),jobs=jobs,
        phase=Mock(),detail=Mock(),_show_work_progress=Mock(),
        _benchmark_holder={},
    )

    with patch("qt_app.onboarding_dialog.DependencyService",return_value=service):
        FirstRunSetupProgressDialog._start_benchmark(dialog)

    assert dialog._benchmark_job_id=="benchmark-job"
    _args,kwargs=jobs.submit.call_args
    assert kwargs=={
        "resource":"gpu","key":"first-run-ai-benchmark","exclusive":True,
        "reclaim_ai_runtime":True,
    }


def test_first_run_benchmark_failure_hides_internal_exception(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.onboarding_dialog import FirstRunSetupProgressDialog

    app=QApplication.instance() or QApplication([])
    job=SimpleNamespace(
        current=0,total=1,message="",state="failed",
        error="x1 must be greater than or equal to x0",
    )
    dialog=FirstRunSetupProgressDialog(
        AppSettings(),SimpleNamespace(snapshot=lambda:()),
        SimpleNamespace(get=lambda _job_id:job),(),
        settings_path=tmp_path/"settings.json",run_benchmark=False,
    )
    dialog._finished=False; dialog._benchmark_job_id="failed-benchmark"

    dialog._poll(); app.processEvents()

    assert dialog.phase.text()=="AI setup finished without a speed test"
    assert "optional speed test" in dialog.detail.text()
    assert "local AI setup is still available" in dialog.detail.text()
    assert "no library images were used or changed" in dialog.detail.text()
    assert "x1" not in dialog.detail.text()
    assert dialog.close_button.text()=="Continue"
    dialog.close(); app.processEvents()


def test_onboarding_checkpoint_round_trips_without_resetting_user_choices(tmp_path):
    path = tmp_path / "settings.json"
    settings = AppSettings(working_directory=str(tmp_path / "library"))
    settings.favorite_sdxl_tags = ["blue eyes"]
    settings.onboarding_goal = "ingest"

    restored = checkpoint_onboarding(
        settings, status="in_progress", step="behavior",
        completed_steps=("welcome", "locations"), path=path,
    )

    assert restored.onboarding_version == ONBOARDING_VERSION
    assert restored.onboarding_status == "in_progress"
    assert restored.onboarding_step == "behavior"
    assert restored.onboarding_completed_steps == ["welcome", "locations"]
    assert restored.onboarding_goal == "ingest"
    assert restored.favorite_sdxl_tags == ["blue eyes"]


def test_complete_reset_and_reentry_change_only_checklist_state(tmp_path):
    path=tmp_path/"settings.json"; marker=tmp_path/"knowledge.json"
    marker.write_text("preserved",encoding="utf-8")
    settings=AppSettings(
        working_directory=str(tmp_path/"library"),favorite_sdxl_tags=["blue eyes"],
        onboarding_status="completed",onboarding_step="review",
        onboarding_completed_steps=["welcome","locations","behavior","components","review"],
    )
    settings.save(path)

    reset_onboarding_progress(settings)
    restored=save_settings_verified(settings,path)

    assert restored.onboarding_status=="in_progress" and restored.onboarding_step=="welcome"
    assert restored.onboarding_completed_steps==[]
    assert restored.working_directory==str(tmp_path/"library")
    assert restored.favorite_sdxl_tags==["blue eyes"]
    assert marker.read_text(encoding="utf-8")=="preserved"


def test_unknown_blur_setting_migrates_conservatively_but_stays_separate(tmp_path):
    protected = tmp_path / "protected.json"
    protected.write_text(json.dumps({
        "gallery_content_level": "explicit", "gallery_hidden_ratings": ["explicit"],
    }), encoding="utf-8")
    open_profile = tmp_path / "open.json"
    open_profile.write_text(json.dumps({
        "gallery_content_level": "explicit", "gallery_hidden_ratings": [],
    }), encoding="utf-8")

    assert AppSettings().gallery_blur_unknown is True
    assert AppSettings.load(protected).gallery_blur_unknown is True
    assert AppSettings.load(open_profile).gallery_blur_unknown is False
    round_trip = AppSettings.load(protected); round_trip.save(protected)
    payload = json.loads(protected.read_text(encoding="utf-8"))
    assert payload["gallery_blur_unknown"] is True
    assert "unknown" not in payload["gallery_hidden_ratings"]


def test_protective_rating_uses_exact_current_sources_without_promoting_them():
    knowledge = Mock(); knowledge.find.return_value = None
    rating, basis = protective_display_rating({
        "general": ["Confirmed Image Knowledge"],
        "explicit": ["Image metadata"],
        "questionable": ["AI: example/model"],
    }, knowledge)

    assert rating == "explicit"
    assert "Unconfirmed" in basis
    assert protective_display_rating({"explicit": ["AI: example/model"]}, knowledge)[0] == "unknown"


def test_restart_reuses_fresh_persisted_rating_without_reopening_sidecar(tmp_path):
    image = tmp_path / "sample.png"; image.write_bytes(b"image")
    sidecar = image.with_suffix(".tags.json")
    sidecar.write_text(json.dumps({
        "schema_version": 3, "image": image.name,
        "source": {"candidate_findings": [{
            "kind": "tag", "value": "explicit", "sources": ["Image metadata"],
        }]},
    }), encoding="utf-8")
    cache = tmp_path / "cache"; index = DatasetIndex(tmp_path, cache)
    index.put(image, ["explicit"], tag_sources={"explicit": ["Image metadata"]})

    dataset = DatasetManager(); summary = dataset.restore_cached(tmp_path, cache_dir=cache)
    assert summary is not None and summary.images == 1
    settings = AppSettings(gallery_hidden_ratings=["explicit"], gallery_blur_unknown=True)
    knowledge = Mock(); knowledge.tags = {}; knowledge.find.return_value = None

    from qt_app.content_safety import GalleryContentSafetyPolicy
    policy = GalleryContentSafetyPolicy(settings, knowledge, dataset)
    policy.prime_saved_records(dataset.index.all_records())
    assert policy.cached_rating(image) == "explicit"
    assert policy.should_blur(image)
    assert policy.unclassified([image]) == [image]
    with patch("qt_app.content_safety.ImageRecord", side_effect=AssertionError("sidecar was reopened")):
        result = policy.classify_many([image])
    assert result["checked"] == 1
    assert result["reused"] == 1
    assert policy.cached_rating(image) == "explicit"
    assert policy.unclassified([image]) == []
    assert policy.should_blur(image)

    sidecar.write_text(sidecar.read_text(encoding="utf-8") + " ", encoding="utf-8")
    policy.invalidate((image,))
    with patch("qt_app.content_safety.ImageRecord", side_effect=OSError("unreadable")):
        assert policy.rating_for(image) == "unknown"
    assert policy.should_blur(image)


def test_startup_validation_confirms_saved_rating_without_a_second_file_read(tmp_path):
    image = tmp_path / "sample.png"; image.write_bytes(b"image")
    sidecar = image.with_suffix(".tags.json")
    sidecar.write_text(json.dumps({
        "schema_version": 3, "image": image.name,
        "source": {"candidate_findings": [{
            "kind": "tag", "value": "sensitive", "sources": ["Image metadata"],
        }]},
    }), encoding="utf-8")
    cache = tmp_path / "cache"; index = DatasetIndex(tmp_path, cache)
    record=index.put(
        image,["sensitive"],
        tag_sources={"sensitive": ["Image metadata"]},
    )
    dataset=DatasetManager(); dataset.restore_cached(tmp_path,cache_dir=cache)
    settings=AppSettings(gallery_blur_unknown=True)
    knowledge=Mock(); knowledge.tags={}; knowledge.find.return_value=None

    from qt_app.content_safety import GalleryContentSafetyPolicy
    policy=GalleryContentSafetyPolicy(settings,knowledge,dataset)
    policy.prime_saved_records(dataset.index.all_records())
    assert policy.unclassified([image])==[image]

    with patch(
        "qt_app.content_safety.ImageRecord",
        side_effect=AssertionError("startup validation reopened image data"),
    ):
        assert policy.confirm_validated_records((record,))==1

    assert policy.cached_rating(image)=="sensitive"
    assert policy.unclassified([image])==[]


@pytest.mark.usefixtures("tmp_path")
def test_content_preference_change_reuses_classification_cache():
    from qt_app.main_window import TagManagerWindow

    settings = SimpleNamespace(
        gallery_content_level="sensitive", gallery_hidden_ratings=["explicit"],
        gallery_blur_unknown=True, remember_content_reveals=True, save=Mock(),
    )
    fake = SimpleNamespace(
        settings=settings, content_safety=Mock(), state=SimpleNamespace(dataset=SimpleNamespace(images=[])),
        findChildren=Mock(return_value=[]), request_content_safety=Mock(),
    )

    TagManagerWindow.change_content_level(fake, "explicit")

    fake.content_safety.clear_cache.assert_not_called()
    # Setup already persisted the preference before dispatching this repaint.
    settings.save.assert_not_called()


def test_scan_vocabulary_discovery_updates_dashboard_without_opening_dialog(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.main_window import TagManagerWindow

    app = QApplication.instance() or QApplication([])
    intake = Mock(); intake.repair_acknowledged.return_value = []
    status = Mock()
    task=Mock()
    task.signals=SimpleNamespace(
        complete=Mock(),failed=Mock(),cancelled=Mock(),
    )
    fake = SimpleNamespace(
        ui_test=False,
        state=SimpleNamespace(
            dataset=SimpleNamespace(tag_counts={"new tag": 12}),jobs=Mock(),
        ),
        dashboard=SimpleNamespace(set_vocabulary_notice=Mock()),
        _pending_vocabulary_items=[],
        _vocabulary_task=None,
        _vocabulary_intake=Mock(return_value=intake),
        _find_new_vocabulary=Mock(return_value=[SimpleNamespace(tag="new tag")]),
        statusBar=Mock(return_value=status),
        refresh_review_count=Mock(),
    )

    with (
        patch("qt_app.main_window.NewVocabularyDialog") as dialog,
        patch("qt_app.main_window.CoordinatedCallTask",return_value=task) as task_type,
    ):
        TagManagerWindow._offer_new_vocabulary(fake)
        work=task_type.call_args.args[2]
        result=work(SimpleNamespace(checkpoint=lambda:True,update=Mock()))
        TagManagerWindow._vocabulary_discovery_complete(fake,task,result)

    dialog.assert_not_called()
    task.start.assert_called_once_with()
    fake.dashboard.set_vocabulary_notice.assert_called_once_with(1)
    assert [item.tag for item in fake._pending_vocabulary_items] == ["new tag"]
    assert "ready on the Dashboard" in status.showMessage.call_args.args[0]
    assert app.property("collectigenNotificationPhase") == "ordinary"


class _KnowledgeDiscoveryReportStub:
    Information=1
    ActionRole=2
    RejectRole=3
    choose=""
    instances=[]

    def __init__(self,_parent=None):
        self.buttons=[]; self.clicked=None; self.details=""; self.info=""; self.text=""
        type(self).instances.append(self)

    def setWindowTitle(self,value):self.title=value
    def setIcon(self,value):self.icon=value
    def setText(self,value):self.text=value
    def setInformativeText(self,value):self.info=value
    def setDetailedText(self,value):self.details=value
    def addButton(self,label,role):
        button=SimpleNamespace(label=label,role=role); self.buttons.append(button)
        if label==type(self).choose:self.clicked=button
        return button
    def exec(self):return 0
    def clickedButton(self):return self.clicked


@pytest.fixture
def empty_meaning_evidence(monkeypatch):
    import qt_app.main_window as main_module

    report=SimpleNamespace(
        unrecorded=Mock(return_value=()),issues=(),
        processed_observations=0,bounded_observations=0,
    )
    discovery=SimpleNamespace(discover=Mock(return_value=report),queue=Mock())
    monkeypatch.setattr(main_module,"TagMeaningEvidenceStore",Mock(return_value=object()))
    monkeypatch.setattr(main_module,"TagMeaningDiscoveryService",Mock(return_value=discovery))
    broader_report=SimpleNamespace(
        unrecorded=Mock(return_value=()),issues=(),
        processed_tags=0,bounded_tags=0,held_candidates=(),
    )
    broader_discovery=SimpleNamespace(
        discover=Mock(return_value=broader_report),queue=Mock(),
    )
    monkeypatch.setattr(
        main_module,"TagBroaderDiscoveryService",
        Mock(return_value=broader_discovery),
    )
    modifier_inventory=SimpleNamespace(
        candidates=(),category_backed_count=0,review_required_count=0,
    )
    modifier_roles=SimpleNamespace(
        inventory=Mock(return_value=modifier_inventory),
    )
    monkeypatch.setattr(
        main_module,"ModifierRoleDecisionService",
        Mock(return_value=modifier_roles),
    )
    category_base_report=SimpleNamespace(
        candidates=(),
        independently_safe=(),broader_scope_required=(),
        processed_categories=0,bounded_categories=0,bounded_candidates=0,
    )
    category_base_discovery=SimpleNamespace(
        discover=Mock(return_value=category_base_report),
    )
    monkeypatch.setattr(
        main_module,"CategoryBaseDiscoveryService",
        Mock(return_value=category_base_discovery),
    )
    return discovery,report


def test_find_new_knowledge_reports_current_unknown_names_before_opening_review(monkeypatch,empty_meaning_evidence):
    import qt_app.main_window as main_module
    from qt_app.main_window import TagManagerWindow

    _KnowledgeDiscoveryReportStub.instances=[]
    _KnowledgeDiscoveryReportStub.choose="Review New Tag Names…"
    monkeypatch.setattr(main_module,"QMessageBox",_KnowledgeDiscoveryReportStub)

    item=SimpleNamespace(tag="new local tag")
    fake=SimpleNamespace(
        state=SimpleNamespace(knowledge=object(),reviews=SimpleNamespace(tasks={})),
        knowledge_page=SimpleNamespace(
            local_discovery_review_counts=Mock(return_value={
                "needs_organization":0,"missing_relationships":0,
            }),
        ),
        dashboard=SimpleNamespace(set_vocabulary_notice=Mock()),
        _pending_vocabulary_items=[],_vocabulary_intake=Mock(),
        _find_new_vocabulary=Mock(return_value=[item]),
        _open_new_vocabulary=Mock(),open_review_function=Mock(),
        open_tag_encyclopedia_review=Mock(),
    )

    assert TagManagerWindow.find_new_knowledge(fake)

    assert fake._pending_vocabulary_items==[item]
    fake.dashboard.set_vocabulary_notice.assert_called_once_with(1)
    fake._open_new_vocabulary.assert_called_once_with()
    fake.open_review_function.assert_not_called()
    report=_KnowledgeDiscoveryReportStub.instances[-1]
    assert "New Tag names awaiting a durable first decision: 1" in report.info
    assert "did not reread TXT, Metadata, or image bytes" in report.details


def test_find_new_knowledge_hands_saved_ambiguity_to_exact_review_view(monkeypatch,empty_meaning_evidence):
    import qt_app.main_window as main_module
    from qt_app.main_window import TagManagerWindow

    _KnowledgeDiscoveryReportStub.instances=[]
    _KnowledgeDiscoveryReportStub.choose="Review Meanings…"
    monkeypatch.setattr(main_module,"QMessageBox",_KnowledgeDiscoveryReportStub)

    pending=SimpleNamespace(status="pending",task_type="new_tag")
    resolved=SimpleNamespace(status="resolved",task_type="new_tag")
    unrelated=SimpleNamespace(status="pending",task_type="image_question")
    fake=SimpleNamespace(
        state=SimpleNamespace(
            knowledge=object(),
            reviews=SimpleNamespace(
                tasks={
                    "pending":pending,"resolved":resolved,
                    "unrelated":unrelated,
                },
                queue_health=Mock(return_value=("meaningful","")),
            ),
        ),
        dashboard=SimpleNamespace(set_vocabulary_notice=Mock()),
        knowledge_page=SimpleNamespace(
            local_discovery_review_counts=Mock(return_value={
                "needs_organization":2,"missing_relationships":3,
            }),
        ),
        _pending_vocabulary_items=[],_vocabulary_intake=Mock(),
        _find_new_vocabulary=Mock(return_value=[]),
        open_review_function=Mock(return_value=True),
        open_tag_encyclopedia_review=Mock(),
    )

    assert TagManagerWindow.find_new_knowledge(fake)

    fake.dashboard.set_vocabulary_notice.assert_called_once_with(0)
    fake.open_review_function.assert_called_once_with(
        "review.knowledge.discovery",{"origin":"tag_encyclopedia"},
    )
    report=_KnowledgeDiscoveryReportStub.instances[-1]
    assert {button.label for button in report.buttons}=={
        "Review Meanings…","Organize Tags…","Review Relationships…","Close",
    }
    assert "Tag meaning, related-family, or Broader Tag questions: 1" in report.info
    assert "Counts may overlap" in report.info


def test_find_new_knowledge_queues_only_unrecorded_attributed_meaning_groups(monkeypatch,empty_meaning_evidence):
    import qt_app.main_window as main_module
    from qt_app.main_window import TagManagerWindow

    discovery,meaning_report=empty_meaning_evidence
    candidate=SimpleNamespace(source_key="tag_meaning:blue:one")
    meaning_report.unrecorded.return_value=(candidate,)
    discovery.queue.return_value=SimpleNamespace(task_ids=("task-blue",))
    _KnowledgeDiscoveryReportStub.instances=[]
    _KnowledgeDiscoveryReportStub.choose="Queue Attributed Meanings…"
    monkeypatch.setattr(main_module,"QMessageBox",_KnowledgeDiscoveryReportStub)
    reviews=SimpleNamespace(tasks={},queue_health=Mock(return_value=("meaningful","")))
    fake=SimpleNamespace(
        state=SimpleNamespace(knowledge=object(),reviews=reviews),
        dashboard=SimpleNamespace(set_vocabulary_notice=Mock()),
        knowledge_page=SimpleNamespace(
            local_discovery_review_counts=Mock(return_value={
                "needs_organization":0,"missing_relationships":0,
            }),
        ),
        _pending_vocabulary_items=[],_vocabulary_intake=Mock(),
        _find_new_vocabulary=Mock(return_value=[]),
        _open_new_vocabulary=Mock(),open_review_function=Mock(return_value=True),
        open_tag_encyclopedia_review=Mock(),
    )

    assert TagManagerWindow.find_new_knowledge(fake)
    assert discovery.queue.call_count==1
    args=discovery.queue.call_args.args
    assert args==(meaning_report,reviews)
    assert tuple(discovery.queue.call_args.kwargs["selected_source_keys"])==(
        candidate.source_key,
    )
    fake.open_review_function.assert_called_once_with(
        "review.knowledge.discovery",{
            "origin":"attributed_meaning_evidence","select_id":"task-blue",
        },
    )
    report=_KnowledgeDiscoveryReportStub.instances[-1]
    assert "New attributed Meaning & Usage evidence groups: 1" in report.info
    assert "bounded local attributed" in report.details


def test_find_new_knowledge_queues_only_unrecorded_broader_tag_proposals(monkeypatch,empty_meaning_evidence):
    import qt_app.main_window as main_module
    from qt_app.main_window import TagManagerWindow

    broader=main_module.TagBroaderDiscoveryService.return_value
    broader_report=broader.discover.return_value
    candidate=SimpleNamespace(
        source_key="tag_broader:backlighting:one",independently_safe=True,
    )
    broader_report.unrecorded.return_value=(candidate,)
    broader_report.unrecorded_held=Mock(return_value=())
    broader.queue.return_value=SimpleNamespace(task_ids=("task-broader",))
    class CandidateDialog:
        def __init__(self,report,ready,held,parent):
            assert report is broader_report
            assert tuple(ready)==(candidate,)
            assert tuple(held)==()
        def exec(self):return main_module.QDialog.Accepted
        def selected_candidate(self):return candidate
    monkeypatch.setattr(main_module,"TagBroaderDiscoveryDialog",CandidateDialog)
    _KnowledgeDiscoveryReportStub.instances=[]
    _KnowledgeDiscoveryReportStub.choose="Review Broader Tags…"
    monkeypatch.setattr(main_module,"QMessageBox",_KnowledgeDiscoveryReportStub)
    reviews=SimpleNamespace(tasks={},queue_health=Mock(return_value=("meaningful","")))
    fake=SimpleNamespace(
        state=SimpleNamespace(knowledge=object(),reviews=reviews),
        dashboard=SimpleNamespace(set_vocabulary_notice=Mock()),
        knowledge_page=SimpleNamespace(
            categories=object(),
            local_discovery_review_counts=Mock(return_value={
                "needs_organization":0,"missing_relationships":0,
            }),
        ),
        _pending_vocabulary_items=[],
        _vocabulary_intake=Mock(return_value=SimpleNamespace(
            suggestions=SimpleNamespace(foundation=object()),
        )),
        _find_new_vocabulary=Mock(return_value=[]),
        _open_new_vocabulary=Mock(),open_review_function=Mock(return_value=True),
        open_tag_encyclopedia_review=Mock(),
    )

    assert TagManagerWindow.find_new_knowledge(fake)
    assert broader.queue.call_count==1
    assert broader.queue.call_args.args==(broader_report,reviews)
    assert tuple(broader.queue.call_args.kwargs["selected_source_keys"])==(
        candidate.source_key,
    )
    assert broader.queue.call_args.kwargs["allow_held"] is False
    fake.open_review_function.assert_called_once_with(
        "review.knowledge.discovery",{
            "origin":"broader_tag_discovery","select_id":"task-broader",
        },
    )
    report=_KnowledgeDiscoveryReportStub.instances[-1]
    assert "New exact Broader Tag proposals: 1" in report.info
    assert "Broader Tag scan processed this pass" in report.details


def test_find_new_knowledge_queues_one_held_broader_tag_for_explicit_review(
    monkeypatch,empty_meaning_evidence,
):
    import qt_app.main_window as main_module
    from qt_app.main_window import TagManagerWindow

    broader=main_module.TagBroaderDiscoveryService.return_value
    broader_report=broader.discover.return_value
    held=SimpleNamespace(
        source_key="tag_broader:sidelighting:held",independently_safe=False,
    )
    broader_report.held_candidates=(held,)
    broader_report.unrecorded.return_value=()
    broader_report.unrecorded_held=Mock(return_value=(held,))
    broader.queue.return_value=SimpleNamespace(task_ids=("task-held",))
    opened=[]
    class CandidateDialog:
        def __init__(self,report,ready,held_candidates,parent):
            opened.append((report,tuple(ready),tuple(held_candidates)))
        def exec(self):return main_module.QDialog.Accepted
        def selected_candidate(self):return held
    monkeypatch.setattr(main_module,"TagBroaderDiscoveryDialog",CandidateDialog)
    _KnowledgeDiscoveryReportStub.instances=[]
    _KnowledgeDiscoveryReportStub.choose="Review Broader Tags…"
    monkeypatch.setattr(main_module,"QMessageBox",_KnowledgeDiscoveryReportStub)
    fake=SimpleNamespace(
        state=SimpleNamespace(
            knowledge=object(),reviews=SimpleNamespace(tasks={}),
        ),
        dashboard=SimpleNamespace(set_vocabulary_notice=Mock()),
        knowledge_page=SimpleNamespace(
            categories=object(),
            local_discovery_review_counts=Mock(return_value={
                "needs_organization":0,"missing_relationships":0,
            }),
        ),
        _pending_vocabulary_items=[],
        _vocabulary_intake=Mock(return_value=SimpleNamespace(
            suggestions=SimpleNamespace(foundation=object()),
        )),
        _find_new_vocabulary=Mock(return_value=[]),
        _open_new_vocabulary=Mock(),open_review_function=Mock(),
        open_tag_encyclopedia_review=Mock(),
    )

    assert TagManagerWindow.find_new_knowledge(fake)
    assert opened==[(broader_report,(),(held,))]
    assert broader.queue.call_count==1
    assert tuple(broader.queue.call_args.kwargs["selected_source_keys"])==(
        held.source_key,
    )
    assert broader.queue.call_args.kwargs["allow_held"] is True
    fake.open_review_function.assert_called_once_with(
        "review.knowledge.discovery",{
            "origin":"broader_tag_discovery","select_id":"task-held",
        },
    )
    report=_KnowledgeDiscoveryReportStub.instances[-1]
    assert "requiring broader Category review: 1" in report.info


def test_find_new_knowledge_routes_modifier_role_evidence_to_existing_review(monkeypatch,empty_meaning_evidence):
    import qt_app.main_window as main_module
    from qt_app.main_window import TagManagerWindow

    inventory=main_module.ModifierRoleDecisionService.return_value.inventory.return_value
    inventory.candidates=tuple(object() for _ in range(57))
    inventory.category_backed_count=32
    inventory.review_required_count=25
    _KnowledgeDiscoveryReportStub.instances=[]
    _KnowledgeDiscoveryReportStub.choose="Review Modifier Roles…"
    monkeypatch.setattr(main_module,"QMessageBox",_KnowledgeDiscoveryReportStub)
    knowledge_page=SimpleNamespace(
        categories=object(),show_relationship_workspace=Mock(),
        local_discovery_review_counts=Mock(return_value={
            "needs_organization":0,"missing_relationships":0,
        }),
    )
    fake=SimpleNamespace(
        state=SimpleNamespace(
            knowledge=object(),reviews=SimpleNamespace(tasks={}),
        ),
        dashboard=SimpleNamespace(set_vocabulary_notice=Mock()),
        knowledge_page=knowledge_page,
        _pending_vocabulary_items=[],
        _vocabulary_intake=Mock(return_value=SimpleNamespace(
            suggestions=SimpleNamespace(foundation=object()),
        )),
        _find_new_vocabulary=Mock(return_value=[]),
        _open_new_vocabulary=Mock(),open_review_function=Mock(),
        open_tag_encyclopedia_review=Mock(),
    )

    assert TagManagerWindow.find_new_knowledge(fake)

    knowledge_page.show_relationship_workspace.assert_called_once_with(
        initial_kind="modifier_role",
    )
    report=_KnowledgeDiscoveryReportStub.instances[-1]
    assert "Legacy Modifier Role candidates needing review: 25" in report.info
    assert "57 exact stable-Tag matches" in report.details
    assert "32 category-backed" in report.details


def test_find_new_knowledge_opens_exact_behavior_preserving_category_base_candidate(monkeypatch,empty_meaning_evidence):
    import qt_app.main_window as main_module
    from qt_app.main_window import TagManagerWindow

    report_data=main_module.CategoryBaseDiscoveryService.return_value.discover.return_value
    candidate=SimpleNamespace(
        handoff_scope=Mock(return_value={
            "origin":"category_base_discovery","category_id":"hair",
        }),
    )
    report_data.independently_safe=(candidate,)
    report_data.broader_scope_required=(object(),object())
    report_data.candidates=(candidate,)+report_data.broader_scope_required
    report_data.processed_categories=259
    class CandidateDialog:
        def __init__(self,report,parent):
            assert report is report_data
        def exec(self):return main_module.QDialog.Accepted
        def selected_candidate(self):return candidate
    monkeypatch.setattr(main_module,"CategoryBaseDiscoveryDialog",CandidateDialog)
    _KnowledgeDiscoveryReportStub.instances=[]
    _KnowledgeDiscoveryReportStub.choose="Review Category Bases…"
    monkeypatch.setattr(main_module,"QMessageBox",_KnowledgeDiscoveryReportStub)
    fake=SimpleNamespace(
        state=SimpleNamespace(
            knowledge=object(),reviews=SimpleNamespace(tasks={}),
        ),
        dashboard=SimpleNamespace(set_vocabulary_notice=Mock()),
        knowledge_page=SimpleNamespace(
            categories=object(),
            local_discovery_review_counts=Mock(return_value={
                "needs_organization":0,"missing_relationships":0,
            }),
        ),
        _pending_vocabulary_items=[],
        _vocabulary_intake=Mock(return_value=SimpleNamespace(
            suggestions=SimpleNamespace(foundation=object()),
        )),
        _find_new_vocabulary=Mock(return_value=[]),
        _open_new_vocabulary=Mock(),open_review_function=Mock(),
        open_tag_encyclopedia_review=Mock(),
    )

    assert TagManagerWindow.find_new_knowledge(fake)

    fake.open_tag_encyclopedia_review.assert_called_once_with(
        "category_base_candidate",{
            "origin":"category_base_discovery","category_id":"hair",
        },
    )
    shown=_KnowledgeDiscoveryReportStub.instances[-1]
    assert "Behavior-preserving Category Base candidates: 1" in shown.info
    assert "requiring broader explicit review: 2" in shown.info
    assert "1 leaf candidates have an unchanged effective target" in shown.details


def test_find_new_knowledge_opens_report_when_every_category_base_is_held(monkeypatch,empty_meaning_evidence):
    import qt_app.main_window as main_module
    from qt_app.main_window import TagManagerWindow

    report_data=main_module.CategoryBaseDiscoveryService.return_value.discover.return_value
    held=SimpleNamespace(handoff_scope=lambda:{
        "origin":"category_base_discovery","category_id":"animal",
        "independently_safe":False,
    })
    report_data.candidates=(held,)
    report_data.independently_safe=()
    report_data.broader_scope_required=(held,)
    opened=[]
    class CandidateDialog:
        def __init__(self,report,parent):opened.append(report)
        def exec(self):return main_module.QDialog.Accepted
        def selected_candidate(self):return held
    monkeypatch.setattr(main_module,"CategoryBaseDiscoveryDialog",CandidateDialog)
    _KnowledgeDiscoveryReportStub.instances=[]
    _KnowledgeDiscoveryReportStub.choose="Review Category Bases…"
    monkeypatch.setattr(main_module,"QMessageBox",_KnowledgeDiscoveryReportStub)
    fake=SimpleNamespace(
        state=SimpleNamespace(
            knowledge=object(),reviews=SimpleNamespace(tasks={}),
        ),
        dashboard=SimpleNamespace(set_vocabulary_notice=Mock()),
        knowledge_page=SimpleNamespace(
            categories=object(),
            local_discovery_review_counts=Mock(return_value={
                "needs_organization":0,"missing_relationships":0,
            }),
        ),
        _pending_vocabulary_items=[],
        _vocabulary_intake=Mock(return_value=SimpleNamespace(
            suggestions=SimpleNamespace(foundation=object()),
        )),
        _find_new_vocabulary=Mock(return_value=[]),
        _open_new_vocabulary=Mock(),open_review_function=Mock(),
        open_tag_encyclopedia_review=Mock(),
    )

    assert TagManagerWindow.find_new_knowledge(fake)
    assert opened==[report_data]
    fake.open_tag_encyclopedia_review.assert_called_once_with(
        "category_base_candidate",{
            "origin":"category_base_discovery","category_id":"animal",
            "independently_safe":False,
        },
    )


def test_find_new_knowledge_routes_relationship_health_to_tag_encyclopedia(monkeypatch,empty_meaning_evidence):
    import qt_app.main_window as main_module
    from qt_app.main_window import TagManagerWindow

    _KnowledgeDiscoveryReportStub.instances=[]
    _KnowledgeDiscoveryReportStub.choose="Review Relationships…"
    monkeypatch.setattr(main_module,"QMessageBox",_KnowledgeDiscoveryReportStub)
    fake=SimpleNamespace(
        state=SimpleNamespace(knowledge=object(),reviews=SimpleNamespace(tasks={})),
        dashboard=SimpleNamespace(set_vocabulary_notice=Mock()),
        knowledge_page=SimpleNamespace(
            local_discovery_review_counts=Mock(return_value={
                "needs_organization":0,"missing_relationships":4,
            }),
        ),
        _pending_vocabulary_items=[],_vocabulary_intake=Mock(),
        _find_new_vocabulary=Mock(return_value=[]),
        _open_new_vocabulary=Mock(),open_review_function=Mock(),
        open_tag_encyclopedia_review=Mock(),
    )

    assert TagManagerWindow.find_new_knowledge(fake)

    fake.open_tag_encyclopedia_review.assert_called_once_with(
        "missing_relationships",{"origin":"knowledge_discovery"},
    )
    fake._open_new_vocabulary.assert_not_called()
    fake.open_review_function.assert_not_called()


def test_find_new_knowledge_reports_current_zero_state_without_opening_an_owner(monkeypatch,empty_meaning_evidence):
    import qt_app.main_window as main_module
    from qt_app.main_window import TagManagerWindow

    _KnowledgeDiscoveryReportStub.instances=[]
    _KnowledgeDiscoveryReportStub.choose=""
    monkeypatch.setattr(main_module,"QMessageBox",_KnowledgeDiscoveryReportStub)
    fake=SimpleNamespace(
        state=SimpleNamespace(knowledge=object(),reviews=SimpleNamespace(tasks={})),
        dashboard=SimpleNamespace(set_vocabulary_notice=Mock()),
        knowledge_page=SimpleNamespace(
            local_discovery_review_counts=Mock(return_value={
                "needs_organization":0,"missing_relationships":0,
            }),
        ),
        _pending_vocabulary_items=[],_vocabulary_intake=Mock(),
        _find_new_vocabulary=Mock(return_value=[]),
        _open_new_vocabulary=Mock(),open_review_function=Mock(),
        open_tag_encyclopedia_review=Mock(),
    )

    assert TagManagerWindow.find_new_knowledge(fake)

    report=_KnowledgeDiscoveryReportStub.instances[-1]
    assert report.text=="No saved findings are waiting in these review areas"
    assert [button.label for button in report.buttons]==["Close"]
    fake._open_new_vocabulary.assert_not_called()
    fake.open_review_function.assert_not_called()
    fake.open_tag_encyclopedia_review.assert_not_called()


def test_find_new_knowledge_routes_character_collection_check_to_review_center(monkeypatch,empty_meaning_evidence):
    import qt_app.main_window as main_module
    from qt_app.main_window import TagManagerWindow

    _KnowledgeDiscoveryReportStub.instances=[]
    _KnowledgeDiscoveryReportStub.choose="Check Character Collections…"
    monkeypatch.setattr(main_module,"QMessageBox",_KnowledgeDiscoveryReportStub)
    collection=SimpleNamespace(
        status="pending",task_type="collection_member",
        details={"source_scope":["library-a"]},
    )
    outside=SimpleNamespace(
        status="pending",task_type="collection_member",
        details={"source_scope":["library-b"]},
    )
    fake=SimpleNamespace(
        state=SimpleNamespace(
            knowledge=object(),
            reviews=SimpleNamespace(tasks={
                "collection":collection,"outside":outside,
            }),
            dataset=SimpleNamespace(
                index=SimpleNamespace(all_records=Mock()),
                scope_library_ids=("library-a",),
            ),
        ),
        dashboard=SimpleNamespace(set_vocabulary_notice=Mock()),
        knowledge_page=SimpleNamespace(
            local_discovery_review_counts=Mock(return_value={
                "needs_organization":0,"missing_relationships":0,
            }),
        ),
        _pending_vocabulary_items=[],_vocabulary_intake=Mock(),
        _find_new_vocabulary=Mock(return_value=[]),
        _open_new_vocabulary=Mock(),open_review_function=Mock(return_value=True),
        open_tag_encyclopedia_review=Mock(),
    )

    assert TagManagerWindow.find_new_knowledge(fake)

    fake.open_review_function.assert_called_once_with(
        "review.character_collections.discover",
        {"origin":"knowledge_discovery"},
    )
    report=_KnowledgeDiscoveryReportStub.instances[-1]
    assert "Character/outfit collection questions: 1" in report.info
    assert "current included named-library scope" in report.details
    assert "Check Character Collections…" in {
        button.label for button in report.buttons
    }


def test_find_new_knowledge_routes_scoped_character_source_check_to_review_center(monkeypatch,empty_meaning_evidence):
    import qt_app.main_window as main_module
    from qt_app.main_window import TagManagerWindow

    _KnowledgeDiscoveryReportStub.instances=[]
    _KnowledgeDiscoveryReportStub.choose="Check Character Sources…"
    monkeypatch.setattr(main_module,"QMessageBox",_KnowledgeDiscoveryReportStub)
    source=SimpleNamespace(
        status="pending",task_type="character_source_link",image_path="",
        details={"source_scope":["library-a"]},
    )
    outside=SimpleNamespace(
        status="pending",task_type="character_source_alias",image_path="",
        details={"source_scope":["library-b"]},
    )
    fake=SimpleNamespace(
        state=SimpleNamespace(
            knowledge=object(),
            reviews=SimpleNamespace(tasks={"source":source,"outside":outside}),
            dataset=SimpleNamespace(
                index=SimpleNamespace(all_records=Mock()),
                scope_library_ids=("library-a",),
            ),
        ),
        dashboard=SimpleNamespace(set_vocabulary_notice=Mock()),
        knowledge_page=SimpleNamespace(
            local_discovery_review_counts=Mock(return_value={
                "needs_organization":0,"missing_relationships":0,
            }),
        ),
        _pending_vocabulary_items=[],_vocabulary_intake=Mock(),
        _find_new_vocabulary=Mock(return_value=[]),
        _open_new_vocabulary=Mock(),open_review_function=Mock(return_value=True),
        open_tag_encyclopedia_review=Mock(),
    )

    assert TagManagerWindow.find_new_knowledge(fake)

    fake.open_review_function.assert_called_once_with(
        "review.character_sources.discover",
        {"origin":"knowledge_discovery"},
    )
    report=_KnowledgeDiscoveryReportStub.instances[-1]
    assert "Character Source/Other Name questions: 1" in report.info
    assert "Check Character Sources…" in {
        button.label for button in report.buttons
    }


def test_startup_alias_save_persists_exact_downstream_scope(tmp_path):
    from core import DownstreamUpdateStore
    from qt_app.main_window import TagManagerWindow

    store=DownstreamUpdateStore(tmp_path/"downstream_updates.json")
    refreshed=Mock()
    fake=SimpleNamespace(
        downstream_updates=store,
        _refresh_downstream_update_notice=refreshed,
    )
    items=(
        SimpleNamespace(tag="soft grin",alias_target_id="tag-smile"),
        SimpleNamespace(tag="ignored value",alias_target_id="tag-other"),
    )

    classification=TagManagerWindow._record_vocabulary_alias_downstream(
        fake,items,("soft grin",),
    )

    assert classification.affected_tag_ids==("tag-smile",)
    notice=store.load()
    assert notice.stable_ids==("tag-smile",)
    assert notice.source_names==("soft grin",)
    refreshed.assert_called_once_with()


def test_dashboard_vocabulary_notification_is_optional_and_actionable(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.pages import DashboardPage

    app = QApplication.instance() or QApplication([])
    page = DashboardPage(); requested = []
    page.vocabulary_requested.connect(lambda: requested.append(True))
    page.set_vocabulary_notice(818); page.show(); app.processEvents()
    assert not page.vocabulary_notice.isHidden()
    assert "818 new SDXL Tag names" in page.vocabulary_notice_text.text()
    page.vocabulary_notice_button.click(); app.processEvents()
    assert requested == [True]
    page.set_vocabulary_notice(0); app.processEvents()
    assert page.vocabulary_notice.isHidden()
    page.close()


def test_dialog_saves_progress_and_resumes_without_touching_user_data(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.onboarding_dialog import OnboardingDialog

    app = QApplication.instance() or QApplication([])
    settings_path = tmp_path / "settings.json"
    marker = tmp_path / "user-image-knowledge.json"; marker.write_text("keep", encoding="utf-8")
    settings = AppSettings(ai_models_directory=str(tmp_path / "models"))
    service = Mock(); service.components.return_value = []; service.capability_ready.return_value = False
    with patch("qt_app.onboarding_dialog.DependencyService", return_value=service):
        dialog = OnboardingDialog(settings, settings_path=settings_path)
        dialog.go_next(); app.processEvents()
        assert dialog.pages.currentIndex() == 1
        dialog.pause(); app.processEvents()
        restored = AppSettings.load(settings_path)
        assert restored.onboarding_status == "in_progress"
        assert restored.onboarding_step == "locations"
        assert marker.read_text(encoding="utf-8") == "keep"

        resumed = OnboardingDialog(restored, settings_path=settings_path)
        assert resumed.pages.currentIndex() == 1
        resumed.pages.setCurrentIndex(4); resumed._page_changed(); app.processEvents()
        assert resumed.first_action.text().startswith("First recommended action")
        assert "saved local Dataset view immediately" in resumed.cache_note.text()
        resumed.close(); app.processEvents()

        completed = AppSettings.load(settings_path)
        completed.onboarding_status = "completed"; completed.save(settings_path)
        reopened = OnboardingDialog(completed, settings_path=settings_path, reentry=True)
        reopened.close(); app.processEvents()
        assert AppSettings.load(settings_path).onboarding_status == "completed"

        focused = OnboardingDialog(
            completed,settings_path=settings_path,reentry=True,
            initial_step="locations",
        )
        assert focused.pages.currentIndex()==1
        assert focused.step_label.text().endswith("Locations")
        focused.close(); app.processEvents()


def test_dialog_default_enter_escape_focus_and_accessible_status(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_app.onboarding_dialog import OnboardingDialog

    app=QApplication.instance() or QApplication([])
    settings_path=tmp_path/"settings.json"
    service=Mock(); service.components.return_value=[]; service.capability_ready.return_value=False
    with patch("qt_app.onboarding_dialog.DependencyService",return_value=service):
        dialog=OnboardingDialog(AppSettings(),settings_path=settings_path)
        dialog.show(); app.processEvents()
        assert dialog.next_button.isDefault()
        assert dialog.step_label.accessibleName()=="Step 1 of 5 • Welcome"
        dialog.goal.setFocus(); QTest.keyClick(dialog.goal,Qt.Key_Tab); app.processEvents()
        assert dialog.focusWidget() is dialog.remember_model_use
        QTest.keyClick(dialog.remember_model_use,Qt.Key_Tab); app.processEvents()
        assert dialog.focusWidget() in {
            dialog.skip_button,dialog.pause_button,dialog.back_button,dialog.next_button,
        }
        dialog.next_button.setFocus(); QTest.keyClick(dialog.next_button,Qt.Key_Return); app.processEvents()
        assert dialog.pages.currentIndex()==1
        assert "validation" in dialog.location_status.accessibleDescription().casefold()
        QTest.keyClick(dialog,Qt.Key_Escape); app.processEvents()
        restored=AppSettings.load(settings_path)
        assert restored.onboarding_status=="in_progress" and restored.onboarding_step=="locations"


def test_guided_review_exposes_only_back_feedback_and_finish_actions(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.onboarding_dialog import OnboardingDialog

    app=QApplication.instance() or QApplication([])
    service=Mock(); service.components.return_value=[]
    service.capability_ready.return_value=False
    with patch("qt_app.onboarding_dialog.DependencyService",return_value=service):
        dialog=OnboardingDialog(
            AppSettings(),settings_path=tmp_path/"settings.json",
        )
        dialog.pages.setCurrentIndex(4); dialog._page_changed()
        dialog.show(); app.processEvents()

        assert dialog.step_label.text()=="Step 5 of 5 • Review"
        assert dialog.skip_button.isHidden()
        assert dialog.pause_button.isHidden()
        assert dialog.back_button.isVisible() and dialog.back_button.isEnabled()
        assert dialog.next_button.isVisible()
        assert dialog.next_button.text()=="Finish"
        assert dialog._feedback_button is not None
        assert dialog._feedback_button.isVisible()

        dialog.pages.setCurrentIndex(3); dialog._page_changed(); app.processEvents()
        assert dialog.skip_button.isVisible()
        assert dialog.pause_button.isVisible()
        assert dialog.next_button.text()=="Next"
        dialog.close(); app.processEvents()


def test_guided_locations_edit_typed_peer_libraries_and_sync_only_default_compatibility(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.onboarding_dialog import OnboardingDialog

    app=QApplication.instance() or QApplication([])
    private=LibraryProfile.create(
        "Private Work",tmp_path/"private",LibraryRole.LOCAL_ONLY,
    )
    shared=LibraryProfile.create(
        "Studio NAS",tmp_path/"shared",LibraryRole.NETWORK_SHARED,
    )
    cloud=LibraryProfile.create(
        "Synced References",tmp_path/"cloud",LibraryRole.CLOUD_SYNCED,
    )
    settings=AppSettings()
    settings.set_library_registry(
        LibraryProfileRegistry((private,shared)),
        active_library_id=shared.stable_id,
    )
    service=Mock(); service.components.return_value=[]
    service.capability_ready.return_value=False
    added_dialog=SimpleNamespace(exec=lambda:1,profile=cloud)
    with (
        patch("qt_app.onboarding_dialog.DependencyService",return_value=service),
        patch(
            "qt_app.library_profile_dialog.LibraryProfileDialog",
            return_value=added_dialog,
        ),
    ):
        dialog=OnboardingDialog(settings,settings_path=tmp_path/"settings.json")
        dialog.pages.setCurrentIndex(1); dialog._page_changed()
        dialog.show(); app.processEvents()

        assert "working_directory" not in dialog.location_fields
        assert dialog.library_table.rowCount()==2
        assert [
            dialog.library_table.item(row,1).text() for row in range(2)
        ]==["Local Only","Network / Shared"]
        assert dialog.library_table.item(1,3).text()=="Default"

        dialog._add_library(); app.processEvents()
        assert dialog.library_table.rowCount()==3
        assert dialog.library_table.item(2,1).text()=="Cloud Drive / Synced Folder"

        dialog.library_table.selectRow(0)
        dialog._make_default_library(); app.processEvents()
        assert dialog.library_table.item(0,3).text()=="Default"
        assert dialog._collect(require_valid_locations=True)

        assert len(settings.library_profiles)==3
        assert settings.active_library_id==private.stable_id
        assert settings.working_directory==private.root
        assert {item["role"] for item in settings.library_profiles}=={
            LibraryRole.LOCAL_ONLY.value,
            LibraryRole.NETWORK_SHARED.value,
            LibraryRole.CLOUD_SYNCED.value,
        }
        dialog._update_review()
        assert "Named image libraries: 3" in dialog.review_text.toPlainText()
        assert "Default for initial focus" in dialog.review_text.toPlainText()
        dialog.close(); app.processEvents()


def test_guided_selected_library_shows_availability_and_read_only_recheck(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_app.onboarding_dialog import OnboardingDialog

    app=QApplication.instance() or QApplication([])
    folder=tmp_path/"returning-library"
    profile=LibraryProfile.create("Returning library",folder,LibraryRole.LOCAL_ONLY)
    settings=AppSettings()
    settings.set_library_registry(LibraryProfileRegistry((profile,)),active_library_id=profile.stable_id)
    service=Mock(); service.components.return_value=[]
    service.capability_ready.return_value=False
    with patch("qt_app.onboarding_dialog.DependencyService",return_value=service):
        dialog=OnboardingDialog(settings,settings_path=tmp_path/"settings.json",initial_step="locations")
        dialog.show(); app.processEvents()
        assert dialog.check_library_button.isEnabled()
        assert "not created yet" in dialog.library_availability.text()
        assert dialog.library_table.item(0,0).text()=="Returning library"
        folder.mkdir()
        QTest.mouseClick(dialog.check_library_button,Qt.LeftButton)
        assert "Available now" in dialog.library_availability.text()
        assert dialog.library_table.item(0,0).data(Qt.UserRole)==profile.stable_id
        assert settings.active_library_id==profile.stable_id
        dialog.close(); app.processEvents()


def test_guided_pause_does_not_silently_drop_invalid_location_draft(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.onboarding_dialog import OnboardingDialog

    app=QApplication.instance() or QApplication([])
    settings_path=tmp_path/"settings.json"
    settings=AppSettings()
    settings.save(settings_path)
    service=Mock(); service.components.return_value=[]
    service.capability_ready.return_value=False
    with patch("qt_app.onboarding_dialog.DependencyService",return_value=service):
        dialog=OnboardingDialog(settings,settings_path=settings_path,initial_step="locations")
        dialog.show(); app.processEvents()
        assert dialog.location_tasks.count()==3
        assert dialog.location_tasks.tabText(0)=="Image Libraries"
        assert dialog.location_tasks.tabText(1)=="Incoming && Recovery"
        assert dialog.location_tasks.tabText(2)=="AI Model Folder"
        profile=LibraryProfile.create("Staged library",tmp_path/"library",LibraryRole.LOCAL_ONLY)
        dialog.library_registry.add(profile)
        dialog._refresh_library_profiles(profile.stable_id)
        blocked=tmp_path/"not-a-folder"
        blocked.write_text("synthetic file",encoding="utf-8")
        dialog.location_fields["ingest_directory"].setText(str(blocked))
        assert not dialog._show_location_status().valid
        assert dialog._location_draft_changed()
        with patch("qt_app.onboarding_dialog.QMessageBox.warning") as warning:
            dialog.pause()
        warning.assert_called_once()
        app.processEvents()
        assert warning.call_args.args[1]=="Location choices are not saved"
        assert dialog.isVisible() and not dialog.outcome
        assert dialog.location_tasks.currentIndex()==1
        assert dialog.location_fields["ingest_directory"].hasFocus()
        assert dialog.location_status.isVisible()
        assert "location issue needs correction" in dialog.location_summary.text()
        assert AppSettings.load(settings_path).library_registry().get(profile.stable_id) is None
        dialog.location_tasks.setCurrentIndex(2)
        dialog.location_fields["ai_models_directory"].setText(str(tmp_path/"models"))
        dialog.location_tasks.setCurrentIndex(0)
        assert dialog.location_fields["ai_models_directory"].text()==str(tmp_path/"models")
        dialog.location_fields["ingest_directory"].setText(str(tmp_path/"incoming"))
        assert "Folder choices changed" in dialog.location_summary.text()
        dialog._check_locations()
        assert "Locations can be saved" in dialog.location_summary.text()
        dialog.pause()
        assert dialog.outcome=="paused"
        saved=AppSettings.load(settings_path)
        assert saved.library_registry().get(profile.stable_id).root==str(tmp_path/"library")
        assert saved.ingest_directory==str(tmp_path/"incoming")
        assert saved.ai_models_directory==str(tmp_path/"models")
        dialog.close(); app.processEvents()


def test_components_step_uses_one_explicit_ai_setup_path(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QPushButton,QTreeWidget
    from qt_app.onboarding_dialog import OnboardingDialog

    app=QApplication.instance() or QApplication([])
    service=Mock()
    service.components.return_value=[]
    service.capability_ready.side_effect=lambda capability: False
    service.optional_profile_runtime_issue.return_value=""
    with patch("qt_app.onboarding_dialog.DependencyService",return_value=service):
        dialog=OnboardingDialog(AppSettings(),settings_path=tmp_path/"settings.json")
        dialog.pages.setCurrentIndex(3); dialog._page_changed(); dialog.show(); app.processEvents()

        assert dialog.ai_analysis_interest.text().startswith("Yes, help me")
        assert dialog.ai_options.isHidden()
        assert not dialog.findChildren(QTreeWidget)

        dialog.ai_analysis_interest.click(); app.processEvents()
        assert dialog.ai_options.isVisible()
        assert dialog.ai_setup_status.text()=="Setup status: Not installed"
        assert dialog.setup_recommended_button.text()=="Review and Set Up AI…"
        button_text={button.text() for button in dialog.findChildren(QPushButton)}
        assert "Set Up AI Tags…" not in button_text
        assert "Set Up Descriptions…" not in button_text
        assert dialog._has_unfinished_ai_setup()
        dialog.close(); app.processEvents()


def test_components_next_resolves_selected_but_unfinished_ai(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.onboarding_dialog import OnboardingDialog

    app=QApplication.instance() or QApplication([])
    service=Mock()
    service.components.return_value=[]
    service.capability_ready.return_value=False
    service.optional_profile_runtime_issue.return_value=""
    with patch("qt_app.onboarding_dialog.DependencyService",return_value=service):
        dialog=OnboardingDialog(AppSettings(),settings_path=tmp_path/"settings.json")
        dialog.pages.setCurrentIndex(3); dialog._page_changed()
        dialog.ai_analysis_interest.setChecked(True)
        initial_models=list(dialog.settings.enabled_wd_taggers)
        dialog.wd_setup_preset.setCurrentIndex(
            dialog.wd_setup_preset.findData("most_capable")
        )
        assert dialog._collect()
        assert dialog.settings.enabled_wd_taggers!=initial_models

        with patch.object(
            dialog,"_confirm_unfinished_ai_setup",return_value="stay",
        ), patch.object(dialog,"_collect") as collect:
            dialog.go_next()
        assert dialog.pages.currentIndex()==3
        collect.assert_not_called()

        with patch.object(
            dialog,"_confirm_unfinished_ai_setup",return_value="setup",
        ), patch.object(dialog,"_setup_recommended_ai") as setup:
            dialog.go_next()
        assert dialog.pages.currentIndex()==3
        setup.assert_called_once_with()

        with patch.object(
            dialog,"_confirm_unfinished_ai_setup",return_value="without",
        ), patch.object(dialog,"_collect",return_value=True), patch.object(
            dialog,"_save_checkpoint",return_value=True,
        ):
            dialog.go_next()
        assert dialog.pages.currentIndex()==4
        assert not dialog.ai_analysis_interest.isChecked()
        assert dialog.settings.enabled_wd_taggers==initial_models
        assert "Local AI setup: Not selected" in dialog.review_text.toPlainText()
        dialog.close(); app.processEvents()


def test_components_show_runtime_incompatibility_before_any_setup_action(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QMessageBox
    from qt_app.onboarding_dialog import OnboardingDialog

    app=QApplication.instance() or QApplication([])
    issue=(
        "Local AI setup is unavailable in this source checkout because it is "
        "running on Python 3.14.5; the reviewed local-AI setup requires Python "
        "3.13.15. No download or AI setup was started."
    )
    service=Mock()
    service.components.return_value=[]
    service.capability_ready.return_value=False
    service.optional_profile_runtime_issue.return_value=issue
    with patch("qt_app.onboarding_dialog.DependencyService",return_value=service):
        dialog=OnboardingDialog(AppSettings(),settings_path=tmp_path/"settings.json")
        dialog.pages.setCurrentIndex(3); dialog._page_changed()
        dialog.ai_analysis_interest.setChecked(True)
        dialog.show(); app.processEvents()

        assert dialog.setup_recommended_button.text()=="AI Setup Unavailable"
        assert not dialog.setup_recommended_button.isEnabled()
        assert issue in dialog.ai_setup_status.text()
        assert not dialog.wd_setup_preset.isEnabled()
        assert dialog.quick_benchmark.isHidden()
        assert "Nothing was downloaded or installed" in dialog.ai_setup_note.text()
        with patch.object(QMessageBox,"information") as information, patch.object(
            QMessageBox,"question",
        ) as question:
            dialog._setup_recommended_ai()
        information.assert_not_called()
        message=dialog._window_status_footer.notice.toolTip()
        assert message.startswith("Local AI setup is unavailable\n")
        assert issue in message
        question.assert_not_called()
        dialog.close(); app.processEvents()


def test_recommended_first_run_ai_profile_uses_gpu_memory_thresholds():
    from core.dependencies import (
        NvidiaGpuProfile,WD_SETUP_PRESETS,recommended_first_run_ai_setup,
    )

    low=recommended_first_run_ai_setup(
        gpu_profile=NvidiaGpuProfile(0,"Low memory GPU",8*1024),detect=False,
    )
    high=recommended_first_run_ai_setup(
        gpu_profile=NvidiaGpuProfile(0,"High memory GPU",24*1024),detect=False,
    )
    cpu=recommended_first_run_ai_setup(detect=False)

    assert low.wd_execution_provider=="cuda" and low.wd_batch_size==2
    assert low.joycaption_enabled and low.joycaption_quantization=="nf4"
    assert high.wd_batch_size==8 and high.joycaption_quantization=="bf16"
    assert cpu.wd_execution_provider=="cpu" and not cpu.joycaption_enabled
    assert len(set(low.wd_model_ids))==2
    assert low.wd_preset_key=="balanced"
    assert low.wd_consensus_minimum==2
    assert low.wd_model_ids==WD_SETUP_PRESETS["balanced"].model_ids


def test_first_run_wd_presets_expose_honest_speed_capability_tradeoffs():
    from core.ai_interrogation import WD_EVA02_MODEL,WD_TAGGER_MODELS
    from core.dependencies import WD_SETUP_PRESETS,recommended_first_run_ai_setup

    fastest=recommended_first_run_ai_setup(detect=False,wd_preset_key="fastest")
    high_f1=recommended_first_run_ai_setup(
        detect=False,wd_preset_key="high_f1_pair",
    )
    capable=recommended_first_run_ai_setup(
        detect=False,wd_preset_key="most_capable",
    )
    custom=recommended_first_run_ai_setup(
        detect=False,wd_preset_key="custom",
        wd_model_ids=[WD_EVA02_MODEL,*list(WD_TAGGER_MODELS)[3:4],WD_EVA02_MODEL],
        wd_consensus_minimum=9,
    )

    assert fastest.wd_model_ids==WD_SETUP_PRESETS["fastest"].model_ids
    assert fastest.wd_consensus_minimum==1
    assert "single model" in WD_SETUP_PRESETS["fastest"].summary
    assert high_f1.wd_model_ids==WD_SETUP_PRESETS["high_f1_pair"].model_ids
    assert high_f1.wd_consensus_minimum==2
    assert "highest published" in WD_SETUP_PRESETS["high_f1_pair"].summary
    assert capable.wd_model_ids==tuple(WD_TAGGER_MODELS)
    assert capable.wd_consensus_minimum==3
    assert "highest" in WD_SETUP_PRESETS["most_capable"].summary
    assert custom.wd_preset_key=="custom"
    assert custom.wd_model_ids==(WD_EVA02_MODEL,list(WD_TAGGER_MODELS)[3])
    assert custom.wd_consensus_minimum==2


def test_recommended_first_run_ai_applies_safe_generation_defaults_without_auto_run():
    from core.dependencies import NvidiaGpuProfile,recommended_first_run_ai_setup
    from qt_app.onboarding_dialog import OnboardingDialog

    settings=AppSettings(
        auto_run_wd_on_managed_images=False,
        auto_run_joy_on_managed_images=False,
    )
    page=SimpleNamespace(settings=settings)
    plan=recommended_first_run_ai_setup(
        gpu_profile=NvidiaGpuProfile(1,"Test GPU",12*1024),detect=False,
    )

    OnboardingDialog._apply_recommended_ai_settings(page,plan)

    assert settings.enabled_wd_taggers==list(plan.wd_model_ids)
    assert settings.wd_consensus_minimum==plan.wd_consensus_minimum
    assert settings.joycaption_quantization=="nf4"
    assert settings.joycaption_max_new_tokens==256
    assert settings.joycaption_num_beams==4
    assert settings.joycaption_do_sample is False
    assert settings.auto_run_wd_on_managed_images is False
    assert settings.auto_run_joy_on_managed_images is False


def test_guided_setup_wd_presets_and_custom_selection_persist_without_setup(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.ai_interrogation import WD_TAGGER_MODELS
    from core.dependencies import WD_SETUP_PRESETS
    from qt_app.onboarding_dialog import OnboardingDialog

    app=QApplication.instance() or QApplication([])
    service=Mock(); service.components.return_value=[]
    service.capability_ready.return_value=False
    settings=AppSettings()
    with (
        patch("qt_app.onboarding_dialog.DependencyService",return_value=service),
        patch("qt_app.onboarding_dialog.nvidia_gpu_profile",return_value=None),
    ):
        dialog=OnboardingDialog(settings,settings_path=tmp_path/"settings.json")
        dialog.pages.setCurrentIndex(3); dialog._page_changed()
        dialog.ai_analysis_interest.setChecked(True); dialog.show(); app.processEvents()

        assert [
            dialog.wd_setup_preset.itemText(index)
            for index in range(dialog.wd_setup_preset.count())
        ]==[
            "Fastest","Balanced (Recommended)",
            "Highest Published-F1 Pair (Slower)",
            "Most Capable (Slowest)","Custom",
        ]
        assert dialog.wd_setup_preset.currentData()=="balanced"
        assert dialog.recommended_ai_plan.wd_model_ids==WD_SETUP_PRESETS["balanced"].model_ids

        dialog.wd_setup_preset.setCurrentIndex(
            dialog.wd_setup_preset.findData("fastest")
        ); app.processEvents()
        assert len(dialog.recommended_ai_plan.wd_model_ids)==1
        assert "no multi-model consensus" in dialog.recommended_ai_summary.text()

        dialog.wd_setup_preset.setCurrentIndex(
            dialog.wd_setup_preset.findData("most_capable")
        ); app.processEvents()
        assert len(dialog.recommended_ai_plan.wd_model_ids)==len(WD_TAGGER_MODELS)
        assert dialog.recommended_ai_plan.wd_consensus_minimum==3

        dialog.wd_setup_preset.setCurrentIndex(
            dialog.wd_setup_preset.findData("custom")
        )
        for control in dialog.custom_wd_checks.values():
            control.setChecked(False)
        selected_ids=tuple(WD_TAGGER_MODELS)[:2]
        for model_id in selected_ids:
            dialog.custom_wd_checks[model_id].setChecked(True)
        dialog.custom_wd_consensus.setValue(2); app.processEvents()
        assert dialog.custom_wd_group.isVisible()
        assert dialog.recommended_ai_plan.wd_model_ids==selected_ids
        assert dialog.recommended_ai_plan.wd_consensus_minimum==2
        assert dialog._collect()
        assert settings.enabled_wd_taggers==list(selected_ids)
        assert settings.wd_consensus_minimum==2
        dialog.close(); app.processEvents()


def test_partial_ai_readiness_uses_the_single_combined_setup_action(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.onboarding_dialog import OnboardingDialog

    app=QApplication.instance() or QApplication([])
    service=Mock(); service.components.return_value=[]
    service.capability_ready.side_effect=lambda capability: capability in {"wd","joy"}
    with (
        patch("qt_app.onboarding_dialog.DependencyService",return_value=service),
        patch("qt_app.onboarding_dialog.nvidia_gpu_profile",return_value=None),
    ):
        dialog=OnboardingDialog(AppSettings(),settings_path=tmp_path/"settings.json")
        dialog.ai_analysis_interest.setChecked(True); dialog.show(); app.processEvents()
        assert dialog.ai_setup_status.text()==(
            "Setup status: Selected setup is not fully installed"
        )
        assert dialog.setup_recommended_button.text()=="Review and Set Up AI…"
        assert not hasattr(dialog,"setup_wd_button")
        assert not hasattr(dialog,"setup_joy_button")
        dialog.close(); app.processEvents()


def test_selected_ai_setup_stops_offering_setup_when_every_selection_is_ready(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.ai_interrogation import JOYCAPTION_MODEL
    from core.dependencies import DependencyService,NvidiaGpuProfile,WD_SETUP_PRESETS
    from qt_app.onboarding_dialog import OnboardingDialog

    app=QApplication.instance() or QApplication([])
    component_name=lambda model_id:f"WD model {model_id}"
    joy_component_name=lambda model_id:f"Description model {model_id}"
    installed=[
        *(SimpleNamespace(name=name,installed=True,action="runtime")
          for name in DependencyService.WD_PACKAGES),
        *(SimpleNamespace(name=component_name(model_id),installed=True,action="wd_model")
          for model_id in WD_SETUP_PRESETS["balanced"].model_ids),
        *(SimpleNamespace(name=name,installed=True,action="runtime")
          for name in DependencyService.JOY_BASE_PACKAGES),
        SimpleNamespace(
            name=DependencyService.JOY_HARDWARE_COMPONENT,
            installed=True,action="hardware",
        ),
        SimpleNamespace(
            name=joy_component_name(JOYCAPTION_MODEL),
            installed=True,action="joy_model",
        ),
        SimpleNamespace(name="BitsAndBytes",installed=True,action="runtime"),
    ]
    service=Mock(); service.components.return_value=installed
    service.capability_ready.side_effect=lambda capability: capability in {"wd","joy"}
    service.wd_component_name.side_effect=component_name
    service.plain_language_component_name.side_effect=joy_component_name
    with (
        patch("qt_app.onboarding_dialog.DependencyService",return_value=service),
        patch("qt_app.onboarding_dialog.nvidia_gpu_profile",return_value=None),
    ):
        dialog=OnboardingDialog(AppSettings(),settings_path=tmp_path/"settings.json")
        dialog._recommended_hardware_detected(
            NvidiaGpuProfile(0,"Test GPU",16*1024)
        )
        dialog.show(); app.processEvents()

        assert dialog.setup_recommended_button.text()=="Selected AI Is Ready"
        assert not dialog.setup_recommended_button.isEnabled()
        dialog.close(); app.processEvents()
