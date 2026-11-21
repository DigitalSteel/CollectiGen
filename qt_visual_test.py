from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
import time
from dataclasses import replace
from datetime import datetime,timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))
from tools.test_evidence import build_test_evidence,claim_output_directory,default_visual_output
from version import VERSION


PRIVATE_MAINTAINER_VIEWS=("1080p_propose_future_defaults",)
PRIVATE_MAINTAINER_PROMOTION_AVAILABLE=(
    (ROOT/"core/knowledge_promotion.py").is_file()
    and (ROOT/"qt_app/knowledge_promotion_dialog.py").is_file()
)


def _requested_output():
    pre_parser=argparse.ArgumentParser(add_help=False)
    pre_parser.add_argument("--output",type=Path)
    options,_=pre_parser.parse_known_args()
    if options.output is None:
        return default_visual_output(ROOT)
    output=options.output
    return (ROOT/output).resolve() if not output.is_absolute() else output.resolve()


OUTPUT=_requested_output()
_OUTPUT_OWNED=False
if os.environ.get("TAG_MANAGER_PYTEST")=="1":
    UI_TEST_USER_DATA=Path(os.environ["TAG_MANAGER_PYTEST_USER_DATA_DIR"])
    UI_TEST_CACHE=Path(os.environ["TAG_MANAGER_PYTEST_CACHE_DIR"])
else:
    UI_TEST_USER_DATA=OUTPUT/f"test_user_{os.getpid()}"
    UI_TEST_CACHE=OUTPUT/f"test_cache_{os.getpid()}"
os.environ["TAG_MANAGER_UI_TEST"]="1"
os.environ["TAG_MANAGER_UI_TEST_USER_DATA_DIR"]=str(UI_TEST_USER_DATA)
os.environ["TAG_MANAGER_UI_TEST_CACHE_DIR"]=str(UI_TEST_CACHE)

from PySide6.QtCore import QAbstractItemModel,QItemSelectionModel,QPoint,QSignalBlocker,QThreadPool,QTimer,Qt
from PySide6.QtGui import QColor,QFont,QFontDatabase,QFontMetrics,QPalette,QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QAbstractButton,QAbstractItemView,QComboBox,QDialog,QFrame,QGroupBox,QHeaderView,QHBoxLayout,QLabel,QLineEdit,QListWidgetItem,QMessageBox,QPushButton,QScrollArea,QStyle,QTabWidget,QTableWidget,QTableWidgetItem,QTreeWidget,QTreeWidgetItem,QVBoxLayout,QWidget

from qt_app import TagManagerWindow
from qt_app.content_safety import GalleryContentSafetyPolicy
from qt_app.main_window import (
    authority_issue_dialog,build_feedback_ready_dialog,
    build_settings_recovery_dialog,
)
from qt_app.image_data_editor import ImageDataEditor
from qt_app.image_knowledge_summary import ImageKnowledgeSummaryWidget
from qt_app.ai_run_dialog import RunAIDialog
from qt_app.image_tag_batch_dialog import ImageTagBatchDialog
from qt_app.ingest_import_dialog import IngestImportPreviewDialog
from qt_app.image_tag_removal_dialog import ImageTagRemovalDialog
from qt_app.preferred_caption_preparation_dialog import PreferredCaptionPreparationDialog
from qt_app.ai_evaluation_dialog import AIBaselineEvaluationDialog
from qt_app.capability_manager_dialog import CapabilityManagerDialog
from qt_app.joy_quality_dialog import JoyCaptionQualityDialog
from qt_app.library_move_dialog import LibraryMovePreviewDialog
from qt_app.library_profile_dialog import LibraryDestinationDialog,LibraryScopeDialog
from qt_app.dataset_page import DatasetPage,_ProjectionBatchDialog,_TrainingTXTExportDialog
from qt_app.export_profile_dialog import ExportProfileManagerDialog
from qt_app.external_evidence_import_dialog import ExternalEvidenceImportDialog,external_evidence_result_dialog
from qt_app.training_txt_export_dialog import (
    TrainingTXTExportDestinationDialog,TrainingTXTExportPlanDialog,
)
from qt_app.training_candidate_plan_dialog import (
    TrainingCandidateGoalDialog,TrainingCandidateOverrideDialog,
    TrainingCandidatePlanDialog,TrainingConfigurationDialog,
    TrainingPermissionDispositionDialog,
    TrainingPlanDraftPickerDialog,TrainingScopeChoice,TrainingScopeKind,
)
from qt_app.training_package_dialog import (
    TrainingPackageComparisonDialog,TrainingPackageDestinationDialog,
    TrainingPackagePlanDialog,TrainingPackageResultDialog,
)
from qt_app.metadata_backup_dialog import (
    MetadataBackupPlanDialog,MetadataBackupProtectionDialog,
    MetadataBackupResultDialog,
)
from qt_app.source_correction_dialog import (
    SourceCorrectionPlanDialog,SourceCorrectionResultDialog,
)
from qt_app.automation_page import (
    AutomationPage,
    ProjectionRuleRepairDialog,
    RuleEditorDialog,
    RuleIntentMigrationDialog,
)
from qt_app.vocabulary_dialog import NewVocabularyDialog
from qt_app.tag_order_dialog import TagOrderWorkspace
from qt_app.category_workspace import CategoryCreationDialog,CategoryWorkspace,TagIdentityMergeDialog
from qt_app.knowledge_page import AddTagToCategoryDialog,TagCategoryChangeDialog
from qt_app.knowledge_maintenance import KnowledgeSafeFixReviewDialog
from qt_app.character_tag_bridge_dialog import CharacterTagBridgeDialog
from qt_app.default_overrides_dialog import DefaultOverridesDialog
if PRIVATE_MAINTAINER_PROMOTION_AVAILABLE:
    from qt_app.knowledge_promotion_dialog import KnowledgePromotionDialog
else:
    KnowledgePromotionDialog=None
from qt_app.character_record_editor import CharacterRecordEditorDialog
from qt_app.dependency_dialog import DependencyDialog,WdSetupSelectionDialog
from qt_app.pages import SetupPage
from qt_app.problems_dialog import ProblemsDialog
from qt_app.recycle_bin_dialog import RecycleBinDialog
from qt_app.duplicate_finder_dialog import DuplicateFinderDialog
from qt_app.duplicate_preflight_dialog import (
    DuplicatePreflightContext,DuplicatePreflightDialog,
)
from qt_app.guided_review_dialog import GuidedTagReviewDialog
from qt_app.conflict_review_dialog import ConflictReviewDialog
from qt_app.onboarding_dialog import FirstRunSetupProgressDialog,OnboardingDialog
from qt_app.bug_report_dialog import BugReportDialog,BugReportPrivacyDialog,FeedbackArchiveDialog
from core import AIEvidence,BugReportAttachment,BugReportDraft,CategoryRegistry,CategoryWorkspaceSession,CharacterDatabase,CharacterRecordEditService,CharacterTagBridge,ConfirmedTagIdentityService,ContentSensitivity,DatasetCaptionExportService,DatasetManager,DatasetSummary,EventBus,EvidenceSource,ExternalEvidenceImportCounts,ExternalEvidenceImportItem,ExternalEvidenceImportPlan,ExternalWritePolicy,ImageAnnotation,ImageEvidenceReport,ImageIdentityCorrectionChange,ImageIdentityCorrectionItem,ImageIdentityCorrectionPreview,ImageKnowledgeReconciliationService,ImageRecord,ImageTagBatchImage,ImageTagBatchPreview,ImageTagBatchRelated,ImageTagConflict,ImageTagRemovalItem,ImageTagRemovalPreview,ImageTagRemovalTarget,ImageWorkflowState,IngestAttentionReport,IngestImportItem,IngestImportPlan,JOYCAPTION_MODEL,LIBRARY_NAMING_IMAGE_HASH,LIBRARY_NAMING_KEEP,LibraryBoundaryDecision,LibraryFileAvailability,LibraryFileState,LibraryMovePlan,LibraryMovePlanItem,LibraryMoveProtectionService,LibraryProfile,LibraryRole,MergeRule,MergeRuleCandidate,MetadataBackupPlan,MetadataBackupPlanItem,MetadataBackupResult,MetadataBackupResultItem,NewVocabularyItem,NvidiaGpuProfile,PatternRegistry,PreferredCaptionPreparationItem,PreferredCaptionPreparationPreview,PreparationImageOutcome,PreparationRunResult,RelatedTagSuggestion,ReviewSafeBatchPreview,ReviewSafeKnowledgeItem,ReviewTask,RuleImpact,RuleStep,SetupOperation,TagDatabase,TagIdentityMergeService,TagOrderCandidate,TagOrderingService,TransferMember,VerifiedTransferPlan,new_sensitivity_rule,normalize_tag,parse_generation_payload,prepare_bug_report,record_report_export,runtime_context,save_bug_report,set_style_value
from core.library_profiles import LibraryProfileRegistry
from core.image_authority_initialization import ImageAuthorityInitializationIssue,ImageAuthorityInitializationResult
from qt_app.theme import APP_STYLESHEET,apply_theme,build_stylesheet
from qt_app.gallery import GalleryScaleControl,ImageCard,ZoomableImageView
from qt_app.confidence import ConfidenceLegend
from qt_app.components import (
    ContextHelpButton,PageHeader,RangeCheckListWidget,set_progress_bar,
    show_operation_in_progress,
)
from qt_app.tag_editor import TagChip,TagChoiceChip,refresh_all_tag_appearance_chips
from core.paths import CACHE_DIR,DEFAULTS_DIR,USER_DATA_DIR
from core.default_overrides import DefaultOverrideItem,DefaultOverrideSnapshot
from core.downstream_updates import IdentityCleanupNotice,ProjectionUpdateNotice
if PRIVATE_MAINTAINER_PROMOTION_AVAILABLE:
    from core.knowledge_promotion import PromotionCandidate
else:
    PromotionCandidate=None
from core.settings import (
    AppSettings,SettingsRecoveryReport,SettingsRecoveryState,
)
from qt_app.reusable_value_migration_dialog import (
    ReusableValueAuthorityDecisionDialog,ReusableValueMigrationPreviewDialog,
    ReusableValueSemanticReviewDialog,
)
from qt_app.conflict_rule_workspace import ConflictRuleWorkspaceDialog
from core import DependencyService,WD_TAGGER_MODELS
from core import ConflictReviewEntry
from core import (
    ExternalWriteDecision,ManagedMetadataCorrectionPlan,
    ManagedMetadataCorrectionResult,SourceCorrectionResult,
    SourceCorrectionChoice,SourceCorrectionService,
)
from core.image_workflow_state import (
    ImageWorkflowScoreComponent,ImageWorkflowScoreIssue,
)
from core import (
    MoveHistoryService,OrphanCompanionAuditor,RecycleBinService,RecycleRecord,
)
from core import (
    CandidateOverride,ExportProfileStore,LibraryImageIdentity,
    TrainingCandidateSelectionService,TrainingGoal,TrainingPackageService,
    TrainingPermissionDisposition,TrainingPlanDraftStore,
)

_ACTIVE_VISUAL_WINDOW=None


def assert_test_paths_isolated():
    if USER_DATA_DIR!=UI_TEST_USER_DATA.resolve() or CACHE_DIR!=UI_TEST_CACHE.resolve():
        raise RuntimeError("Visual tests are not isolated from the real user-data and cache directories.")


def settle(app,delay=120):
    app.processEvents(); QTest.qWait(delay); app.processEvents()


def set_dataset_layout_scope(dataset,paths):
    """Freeze an explicitly curated layout fixture after cancelling query work.

    Search/cancellation is exercised by the behavior and journey gates; these
    mixed-stage layout fixtures intentionally display their exact stated rows.
    """
    from core.dataset_search_projection import DatasetSearchProjectionStore
    dataset._search_timer.stop()
    dataset._invalidate_dataset_search()
    dataset.filtered=list(paths); dataset.page=0
    dataset._dataset_search_accepted_spec=dataset._dataset_search_spec()
    dataset._dataset_search_accepted_memory=DatasetSearchProjectionStore.memory_token(dataset.dataset)
    dataset._filter_records=dataset.dataset.index.records_by_path() if dataset.dataset.index else {}
    dataset._projection_stage_counts=None
    dataset.header.set_status("")


def wait_for_dataset_inspection(app,dataset,path: str,label: str,timeout: float=10.0):
    """Wait for one exact selected-image inspection or report its real state."""
    deadline=time.perf_counter()+timeout
    state=dataset.inspection_background_state()
    while state["details_path"]!=path and state["state"]!="failed" and time.perf_counter()<deadline:
        # QTest.qWait can retain the GIL while pumping Qt events, starving
        # the Python worker we are waiting for between its filesystem calls.
        # Yield Python execution as well as delivering queued Qt results.
        app.processEvents(); time.sleep(.01); app.processEvents()
        state=dataset.inspection_background_state()
    if state["details_path"]!=path or state["state"]=="failed":
        raise RuntimeError(
            f"{label} did not complete within {timeout:.1f}s. "
            f"Background state: {json.dumps(state,sort_keys=True)}"
        )


def drain_visual_background_work(app,timeout_ms: int=10000):
    """Keep the hermetic Qt process alive until its owned pool work is done."""
    pool=QThreadPool.globalInstance()
    if not pool.waitForDone(timeout_ms):
        raise RuntimeError(
            "Visual background work did not drain before teardown "
            f"(active={pool.activeThreadCount()}, limit={pool.maxThreadCount()})."
        )
    app.processEvents()


def reserve_visual_activity(app,window,*,timeout: float=10.0) -> None:
    """Reserve the synthetic exclusive strip check after a fresh idle read.

    A page callback may submit more work after the earlier fixture drain. Wait
    for that work rather than treating the old idle snapshot as admission.
    Once admitted, the caller must still verify the actual displayed strip.
    """
    deadline=time.perf_counter()+max(0,float(timeout))
    attempts=0; last_reason=""
    while True:
        app.processEvents()
        active=window.state.jobs.active()
        if not active:
            window._sync_job_activity()
            attempts+=1
            started,last_reason=window.state.begin_long_operation(
                "visual","Testing global activity",
            )
            if started:return
        if time.perf_counter()>=deadline:
            raise RuntimeError(
                "Visual fixture could not reserve the activity strip: "
                f"attempts={attempts}, reason={last_reason!r}, "
                f"active_jobs={[(job.name,job.state,job.resource) for job in window.state.jobs.active()]!r}, "
                f"displayed_owner={window._displayed_long_operation_owner!r}, "
                f"events={window._long_operation_events!r}."
            )
        time.sleep(.04)


def assert_visual_activity_strip(window) -> None:
    """The successful reservation must be visible at its exact progress."""
    if (not window.activity_label.isVisible() or window.progress.maximum()!=10
            or window.progress.value()!=3 or "30%" not in window.progress.format()):
        raise RuntimeError(
            "Long-running work is not visible in the app-wide activity strip: "
            f"active_jobs={[(job.name,job.state,job.resource) for job in window.state.jobs.active()]!r}, "
            f"displayed_owner={window._displayed_long_operation_owner!r}, "
            f"events={window._long_operation_events!r}, "
            f"label_visible={window.activity_label.isVisible()!r}, "
            f"progress={window.progress.value()!r}/{window.progress.maximum()!r}, "
            f"format={window.progress.format()!r}."
        )


def wait_for_ingest_inspection(app,page,path,label,timeout: float=8.0):
    """Await the exact generated selection and yield to its Python worker."""
    deadline=time.perf_counter()+timeout
    while True:
        ready=(page.current_path==path
               and getattr(page.current_record,"image_path",None)==path
               and getattr(page.current_report,"image",None)==path
               and page._image_inspection_task is None)
        if ready:return
        if time.perf_counter()>=deadline:
            raise RuntimeError(
                f"{label} did not complete within {timeout:.1f}s. "
                f"Selected={page.current_path}, "
                f"record={getattr(page.current_record,'image_path',None)}, "
                f"report={getattr(page.current_report,'image',None)}, "
                f"worker_active={page._image_inspection_task is not None}."
            )
        app.processEvents(); time.sleep(.01); app.processEvents()


def inspect(window):
    rect=window.rect(); issues=[]
    widgets=[]
    for widget_type in (QAbstractButton,QComboBox,QLineEdit):
        widgets.extend(window.findChildren(widget_type))
    for widget in widgets:
        if not widget.isVisible(): continue
        ancestor=widget.parentWidget(); inside_scroll=False
        while ancestor is not None:
            if isinstance(ancestor,QScrollArea): inside_scroll=True; break
            ancestor=ancestor.parentWidget()
        # Controls below a scroll viewport are intentionally reachable by
        # scrolling and are not clipped by the window itself.
        if inside_scroll: continue
        top_left=widget.mapTo(window,widget.rect().topLeft())
        bottom_right=widget.mapTo(window,widget.rect().bottomRight())
        if not rect.contains(top_left) or not rect.contains(bottom_right):
            label=widget.text() if hasattr(widget,"text") else widget.objectName() or type(widget).__name__
            issues.append(f"Visible control outside window: {label}")
        if isinstance(widget,QAbstractButton) and widget.text():
            # Native dialog buttons expose mnemonic markers (for example
            # ``&Yes``) through text(), but Qt does not render the ampersand.
            # Measure the displayed label so the clipping assertion matches
            # the actual control.
            visible_text=widget.text().replace("&&","\0").replace("&","").replace("\0","&")
            required=widget.fontMetrics().horizontalAdvance(visible_text)+16
            if widget.width()<required:
                issues.append(f'Clipped button label: "{visible_text}" ({widget.width()}px < {required}px)')
            # Action buttons use concise Title Case. Checkboxes and radio
            # buttons are settings/statements and intentionally use sentence
            # case when that is clearer.
            if isinstance(widget,QPushButton) and widget.objectName()!="sdxlTagChoice":
                words=re.findall(r"[A-Za-z][A-Za-z']*",widget.text())
                small_words={"a","an","and","as","at","by","for","from","in","into","of","on","or","the","to","with","without"}
                malformed=[
                    word for index,word in enumerate(words)
                    if not word.isupper() and not (index and word.casefold() in small_words)
                    and not word[0].isupper()
                ]
                if malformed:
                    issues.append(f'Button label is not Title Case: "{widget.text()}"')
    for header in window.findChildren(QHeaderView):
        if not header.isVisible(): continue
        owner=header.parentWidget()
        while owner is not None and not isinstance(owner,QAbstractItemView):
            owner=owner.parentWidget()
        if owner is None:
            raise RuntimeError(f"Visible {header.orientation().name} header has no owning item view: {header.objectName()!r}")
        orientation=header.orientation()
        if orientation==Qt.Horizontal:
            owned_header=(owner.horizontalHeader() if hasattr(owner,"horizontalHeader")
                          else owner.header() if hasattr(owner,"header") else None)
        else:
            owned_header=owner.verticalHeader() if hasattr(owner,"verticalHeader") else None
        if owned_header is not header:
            raise RuntimeError(
                f"Visible {orientation.name} header is inconsistent with its {type(owner).__name__} owner: "
                f"{header.objectName()!r}"
            )
        # Item-based views expose their displayed labels without borrowing the
        # private item model through a PySide wrapper. Generic views need their
        # public model and fail closed if that model is not an item model.
        model=None
        if not isinstance(owner,(QTreeWidget,QTableWidget)):
            model=owner.model()
            if not isinstance(model,QAbstractItemModel):
                raise RuntimeError(
                    f"Visible {orientation.name} header's {type(owner).__name__} owner has "
                    f"invalid model {type(model).__name__}: {header.objectName()!r}"
                )
        for section in range(header.count()):
            if header.isSectionHidden(section): continue
            if isinstance(owner,QTreeWidget):
                item=owner.headerItem()
                if not isinstance(item,QTreeWidgetItem):
                    raise RuntimeError(f"Visible {orientation.name} QTreeWidget header has invalid item {type(item).__name__}")
                label=item.text(section)
            elif isinstance(owner,QTableWidget):
                item=(owner.horizontalHeaderItem(section) if orientation==Qt.Horizontal
                      else owner.verticalHeaderItem(section))
                if item is not None and not isinstance(item,QTableWidgetItem):
                    raise RuntimeError(f"Visible {orientation.name} QTableWidget header has invalid item {type(item).__name__}")
                label=item.text() if item is not None else str(section+1)
            else:
                label=model.headerData(section,orientation,Qt.DisplayRole)
            label=str(label or "").strip()
            if not label: continue
            # Use the active style's actual margin: a fixed padding allowance
            # can incorrectly reject Qt's own ResizeToContents sections.
            margin=header.style().pixelMetric(QStyle.PM_HeaderMargin,None,header)
            text_width=header.fontMetrics().horizontalAdvance(label)+2*margin
            if orientation==Qt.Horizontal:
                if header.sectionSize(section)<text_width:
                    issues.append(f'Clipped table header: "{label}" ({header.sectionSize(section)}px < {text_width}px)')
            else:
                text_height=header.fontMetrics().height()+2*margin
                if header.sectionSize(section)<text_height:
                    issues.append(f'Clipped table header: "{label}" row height ({header.sectionSize(section)}px < {text_height}px)')
                if header.width()<text_width:
                    issues.append(f'Clipped table header: "{label}" column width ({header.width()}px < {text_width}px)')
    return sorted(set(issues))


def capture(app,window,name,width,height):
    window.resize(width,height); settle(app)
    path=OUTPUT/f"{name}.png"
    if not window.grab().save(str(path)):
        raise RuntimeError(f"Could not save visual capture: {path}")
    return {
        "name":name,"requested_size":[width,height],
        "actual_size":[window.width(),window.height()],"file":str(path),
        "issues":inspect(window),
        "dropdowns":[{
            "value":box.currentText(),
            "choices":[box.itemText(index) for index in range(box.count())],
        } for box in window.findChildren(QComboBox)],
    }


def capture_relationship_workbench(app):
    """Bounded synthetic 1080p gate for the relationship batch milestone."""
    from core.allowed_dimension_policy import (
        AllowedDimensionValueScope,VALUE_SCOPE_ONLY,
    )
    from qt_app.relationship_workbench import (
        RelationshipBatchPreviewDialog,
        RelationshipWorkspaceDialog,
    )

    tags=TagDatabase(USER_DATA_DIR/"relationship-workbench-tags.json")
    fixtures=(
        ("shirt","clothing_tops"),("striped shirt","clothing_tops"),
        ("checked shirt","clothing_tops"),("jacket","clothing_tops"),
        ("striped","striped"),("polka dot","print"),
        ("blue","modifier_color"),("brown","modifier_color"),
    )
    for name,category in fixtures:
        tags.add_known_tag(name,category=category)
    tags.save()
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",USER_DATA_DIR/"relationship-workbench-categories.json",
    )
    dialog=RelationshipWorkspaceDialog(
        tags,categories,CharacterDatabase(USER_DATA_DIR),
        focus_tag_id="shirt",
    )
    dialog.show(); settle(app,80)
    screens=[capture(app,dialog,"1080p_relationship_workbench_names",1320,820)]
    dialog.tabs.setCurrentWidget(dialog.reusable_tab)
    dialog.reusable_tab.focus_tag("shirt")
    dialog.reusable_tab.family.setCurrentIndex(
        dialog.reusable_tab.family.findData("modifier_pattern")
    )
    dialog.reusable_tab.mode.setCurrentIndex(
        dialog.reusable_tab.mode.findData("only")
    )
    dialog.reusable_tab.choices.set_values(("category:striped","tag:striped"))
    settle(app,80)
    if not all(
        widget.isVisibleTo(dialog)
        for widget in (dialog.status,dialog.undo_button,dialog.close_button)
    ):
        raise RuntimeError(
            "Reusable Details pushes the session status or Close actions out of view."
        )
    screens.append(capture(
        app,dialog,"1080p_relationship_workbench_reusable_narrow",1320,820,
    ))
    plan=dialog.batch.plan_reusable_collection(
        ("shirt","jacket"),"modifier_pattern",
        scope=AllowedDimensionValueScope(
            "modifier_pattern",VALUE_SCOPE_ONLY,
            value_ids=("striped",),category_ids=("striped",),
        ),
    )
    preview=RelationshipBatchPreviewDialog(plan,dialog)
    preview.show(); settle(app,80)
    screens.append(capture(
        app,preview,"1080p_relationship_workbench_batch_preview",940,620,
    ))
    preview.close()
    dialog.tabs.setCurrentWidget(dialog.compatibility_tab)
    for stable_id in ("blue","brown"):
        index=dialog.compatibility_tab.model.index_for_id(stable_id)
        dialog.compatibility_tab.view.selectionModel().select(
            index,QItemSelectionModel.Select|QItemSelectionModel.Rows,
        )
    dialog.compatibility_tab.label.setText("Mutually exclusive colors")
    settle(app,80)
    screens.append(capture(
        app,dialog,"1080p_relationship_workbench_compatibility",1320,820,
    ))
    dialog.close()
    return screens


def capture_removed_vocabulary(app):
    """Bounded synthetic 1080p gate for recovery and legacy-history states."""
    from core import RemovedTagArchive,TagRecord
    from qt_app.tag_identity_review import RemovedVocabularyDialog

    knowledge=TagDatabase(USER_DATA_DIR/"removed-vocabulary-tags.json")
    record=TagRecord(
        "visual_restorable_tag","Retired Visual Tag",
        aliases=["retired visual alias"],category="uncategorized",
    )
    archive=RemovedTagArchive(
        id="visual_removal_archive",
        removed_at="2026-08-10T12:00:00+00:00",
        source="visual_fixture",reason="Reviewed vocabulary cleanup",
        removed_tags=[record.to_dict()],
        recovery_kinds={record.id:"archived_user"},
    )
    knowledge.removed_tag_ids.update((record.id,"legacy_visual_one","legacy_visual_two"))
    knowledge.removed_tag_archives[archive.id]=archive
    dialog=RemovedVocabularyDialog(knowledge,allow_recovery_handoff=True)
    dialog.show(); settle(app,80)
    screens=[capture(
        app,dialog,"1080p_removed_vocabulary_recovery",1040,680,
    )]
    dialog.history_button.click(); settle(app,80)
    screens.append(capture(
        app,dialog,"1080p_removed_vocabulary_legacy_history",1040,680,
    ))
    dialog.close()

    legacy=TagDatabase(USER_DATA_DIR/"removed-vocabulary-legacy-only.json")
    legacy.removed_tag_ids.update(
        ("legacy_visual_empty_one","legacy_visual_empty_two")
    )
    empty=RemovedVocabularyDialog(legacy,allow_recovery_handoff=True)
    empty.show(); settle(app,80)
    screens.append(capture(
        app,empty,"1080p_removed_vocabulary_legacy_empty",1040,680,
    ))
    empty.close()
    return screens


def capture_vocabulary_category(app):
    """Bounded 1080p gate for missing-category intake and canonical creation."""
    data_root=USER_DATA_DIR/"vocabulary-category-visual"
    data_root.mkdir(parents=True,exist_ok=True)
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",data_root/"categories.json",
    )
    tags=TagDatabase(data_root/"tags.json")
    patterns=PatternRegistry(
        DEFAULTS_DIR/"patterns.json",data_root/"patterns.json",
    )
    session=CategoryWorkspaceSession(tags,categories,patterns)
    created=("atmospheric_lighting","Effects → Lighting → Atmospheric lighting")
    vocabulary=NewVocabularyDialog(
        [
            NewVocabularyItem("mist catches the light",7,suggested_category="lighting",confidence=.72,sources=("Image metadata",)),
            NewVocabularyItem("hazy rim light",5,suggested_category="lighting",confidence=.66,sources=("TXT caption",)),
            NewVocabularyItem("quiet forest scene",3,suggested_category="uncategorized",confidence=.25,sources=("Image metadata",)),
        ],
        categories.choices(),
        category_creator=lambda *_args:created,
    )
    vocabulary.show(); settle(app,80)
    vocabulary.table.clearSelection()
    vocabulary.table.topLevelItem(0).setSelected(True)
    vocabulary.table.topLevelItem(1).setSelected(True)
    vocabulary.category.setEditText("Atmospheric lighting")
    vocabulary._remember_category_query("Atmospheric lighting")
    settle(app,40)
    screens=[capture(
        app,vocabulary,"1080p_vocabulary_missing_category",1200,700,
    )]

    creation=CategoryCreationDialog(
        session,initial_name="Atmospheric lighting",parent=vocabulary,
    )
    lighting_id=categories.find_id_by_label("Lighting")
    if lighting_id:
        creation.parent_choice.setCurrentIndex(
            creation.parent_choice.findData(lighting_id)
        )
    creation.show(); settle(app,80)
    screens.append(capture(
        app,creation,"1080p_vocabulary_category_creation",620,300,
    ))
    creation.close()

    vocabulary.new_category_button.click(); settle(app,60)
    if (
        vocabulary.category.currentData()!=created[0]
        or len(vocabulary.decisions()[vocabulary.ADD])!=2
        or "Save Decisions still controls" not in vocabulary.category_status.text()
    ):
        raise RuntimeError(
            "Vocabulary category handoff did not preserve and assign the selected intake rows."
        )
    screens.append(capture(
        app,vocabulary,"1080p_vocabulary_created_category",1200,700,
    ))
    vocabulary.close()
    return screens


def capture_character_tag_links(app):
    """Bounded synthetic 1080p gate for status-specific Character Tag links."""
    from qt_app.tag_relationship_editor import TagReferencePickerDialog

    data_root=USER_DATA_DIR/"character-tag-link-visual"
    data_root.mkdir(parents=True,exist_ok=True)
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",data_root/"categories.json")
    tags=TagDatabase(data_root/"tags.json")
    exact=tags.add_known_tag("Exact Hero",category="character_identity")
    first=tags.add_known_tag("First Twin",category="character_identity")
    second=tags.add_known_tag("Second Twin",category="character_identity")
    first.aliases=["Twin Hero"]; second.aliases=["Twin Hero"]
    wrong_role=tags.add_known_tag("Legacy Outfit",category="character_identity")
    tags._rebuild_lookup(); tags.save_verified()
    characters=CharacterDatabase(data_root)
    missing=characters.add_character("Missing Hero")
    ready=characters.add_character("Exact Hero")
    ambiguous=characters.add_character("Twin Hero")
    conflict=characters.add_outfit("Legacy Outfit")
    characters.outfits[conflict.id].knowledge_tag={
        "tag_id":wrong_role.id,"status":"reviewed","basis":"visual_fixture",
    }
    characters.save()
    bridge=CharacterTagBridge(tags,characters,categories)
    dialog=CharacterTagBridgeDialog(bridge,tags,characters,categories=categories)
    dialog.filter.setCurrentIndex(dialog.filter.findData("")); dialog.show(); settle(app,80)
    missing_index=dialog.model.index_for_id(f"character:{missing.id}")
    dialog.table.setCurrentIndex(missing_index); settle(app,20)
    if (dialog.review_button.text()!="Create and Link Tag…"
            or not dialog.choose_existing_button.isVisible()
            or not dialog.choose_existing_button.isEnabled()):
        raise RuntimeError("Missing Character Tag state does not expose both valid correction routes.")
    screens=[capture(app,dialog,"1080p_character_tag_links_missing",1180,720)]

    picker=TagReferencePickerDialog(
        tags,categories,title="Create and Link Character Identity Tag — Missing Hero",
        category_ids=bridge.category_ids_for_role("character_identity"),
        allow_identity_creation=True,identity_source="character_tag_bridge_visual",
        identity_create_label="Create and Link Tag…",
        identity_category_id=bridge.creation_category_for_role("character_identity"),
        identity_consequence=(
            "The typed Character Knowledge record changes only after a separate link review. "
            "No image data changes."
        ),
        context_notice=(
            "No Character Identity Tag currently matches “Missing Hero”. "
            "The reusable Tag and its Character Knowledge link are two separate recoverable saves."
        ),
    )
    picker.search.setText("Missing Hero"); picker.show(); settle(app,80)
    if (picker.model.total_count or not picker.create_exact_button.isVisible()
            or not picker.create_exact_button.isEnabled()
            or "Character Identity" not in picker.exact_status.text()):
        raise RuntimeError("Missing Character Tag picker does not explain and enable exact role creation.")
    screens.append(capture(app,picker,"1080p_character_tag_links_create",760,560)); picker.close()

    ambiguous_index=dialog.model.index_for_id(f"character:{ambiguous.id}")
    dialog.table.setCurrentIndex(ambiguous_index); settle(app,20)
    if dialog.review_button.text()!="Compare and Choose Tag…":
        raise RuntimeError("Ambiguous Character Tag state does not expose bounded comparison.")
    screens.append(capture(app,dialog,"1080p_character_tag_links_ambiguous",1180,720))

    ready_index=dialog.model.index_for_id(f"character:{ready.id}")
    dialog.table.setCurrentIndex(ready_index); settle(app,20)
    if dialog.review_button.text()!="Save Verified Link":
        raise RuntimeError("Ready Character Tag state does not expose its direct verified save.")
    screens.append(capture(app,dialog,"1080p_character_tag_links_ready",1180,720))
    dialog.close()
    assert exact.id in tags.tags
    return screens


def capture_default_workflows(app):
    """Bounded synthetic gate for reset and private future-default workflows."""
    items=tuple(
        DefaultOverrideItem(
            f"tag\x1ftag_{index}\x1fcategory","tag","Tag",f"tag_{index}",
            f"Example Tag {index}","category","Category","My Category",
            "Shipped Category",difference_kind="different",
            difference_label="Different values",
        )
        for index in range(240)
    )+(
        DefaultOverrideItem(
            "character\x1fhero\x1fknowledge_tag","character","Character","hero",
            "Example Hero","knowledge_tag","Representative Tag",
            "Reviewed local link","Not set",difference_kind="current_only",
            difference_label="Current value only",
        ),
    )
    dialog=DefaultOverridesDialog(DefaultOverrideSnapshot(items,"synthetic"))
    dialog.show(); settle(app,80)
    screens=[capture(app,dialog,"1080p_restore_shipped_values",1180,760)]
    dialog.advanced_audit.setChecked(True); dialog.search.setText("Example Hero")
    settle(app,40)
    index=dialog.model.index_for_id("character\x1fhero\x1fknowledge_tag")
    dialog.table.selectionModel().select(
        index,QItemSelectionModel.ClearAndSelect|QItemSelectionModel.Rows,
    )
    settle(app,20)
    if dialog.restore_fields_button.isEnabled() or dialog.restore_records_button.isEnabled():
        raise RuntimeError("Current-only audit rows expose an ordinary reset action.")
    screens.append(capture(
        app,dialog,"1080p_restore_shipped_values_advanced",1180,760,
    ))
    dialog.close()
    if not PRIVATE_MAINTAINER_PROMOTION_AVAILABLE:
        return screens
    candidate=PromotionCandidate(
        "category_sample","category","Example Category","Update","Category",
        {"id":"example_category","name":"Example Category"},False,[],
    )
    proposal=KnowledgePromotionDialog(ROOT,candidates=[candidate])
    proposal.show(); settle(app,80)
    if any(
        "Reset" in button.text()
        for button in proposal.findChildren(QPushButton)
    ):
        raise RuntimeError("Future-default proposal shares reset actions.")
    screens.append(capture(
        app,proposal,"1080p_propose_future_defaults",1180,760,
    ))
    proposal.close()
    return screens


def capture_activity_progress(app):
    """Bounded supported-1080p gate for truthful shared activity timing."""
    window=TagManagerWindow(); apply_theme(app,"dark",False); window.show(); settle(app,80)
    phase="Saving Image Knowledge: Synthetic Library"
    window.statusBar().showMessage("Opening the remembered library in the background…")
    window._scan_worker=object()
    window._scan_phase_label=phase
    window._show_long_operation(
        True,"library","Opening remembered libraries",30,100,
        "Saved synthetic checkpoint 30",
    )
    now=time.monotonic()
    timing=window._long_operation_timings["library"]
    timing.started_at=now-6.0
    timing.phase_key=phase
    timing.scope_total=100
    timing.last_current=30
    timing.last_sample_at=now
    timing.rates=[(now-4.0,5.0),(now-2.0,5.0),(now,5.0)]
    timing.smoothed_rate=5.0
    window._render_long_operation(); settle(app,40)
    if "Elapsed 6s" not in window.progress.format():
        raise RuntimeError("Activity progress does not show monotonic total elapsed time.")
    if "ETA est. 14s" not in window.progress.format():
        raise RuntimeError("Stable bounded activity does not show a labelled estimate.")
    accessible=window.progress.accessibleDescription()
    if not all(
        expected in accessible
        for expected in (
            phase,"30 of 100","Elapsed: 6s",
            "Current-phase ETA (estimate): 14s",
        )
    ):
        raise RuntimeError("Activity progress lost exact accessible timing context.")
    if window.statusBar().currentMessage():
        raise RuntimeError("The active scan retains a duplicated startup status message.")
    if window.activity_label.text()!=window.activity_label.completeText():
        raise RuntimeError("The scan summary is visibly truncated in the activity strip.")
    if not window.scan_cancel_button.isVisible():
        raise RuntimeError("The scan activity strip does not expose safe cancellation.")
    if (
        window.activity_label.geometry().right()>=window.progress.geometry().left()
        or window.library_scope_button.geometry().right()>=window.scan_cancel_button.geometry().left()
        or window.scan_cancel_button.geometry().right()>=window.activity_queue_button.geometry().left()
    ):
        raise RuntimeError("Footer activity and right-aligned actions overlap.")
    if any(
        widget.fontMetrics().horizontalAdvance(widget.text())
            >widget.contentsRect().width()
        for widget in (window.activity_label,window.scan_cancel_button)
    ):
        raise RuntimeError("The scan activity strip truncates an action or summary.")
    screens=[capture(app,window,"1080p_activity_progress_eta",1920,1040)]
    original_active=window.state.jobs.active
    visual_jobs=[
        SimpleNamespace(id="visual-running",name="Classifying saved image data",state="running",
                        current=30,total=100,message="Reading current image status",external=True),
        SimpleNamespace(id="visual-queued",name="Refresh training caption results",state="queued",
                        current=0,total=0,message="Waiting for background capacity",external=True),
    ]
    window.state.jobs.active=lambda:tuple(visual_jobs)
    window._sync_job_activity(); window.activity_queue_button.setChecked(True); settle(app,40)
    screens.append(capture(app,window,"1080p_activity_task_queue",1920,1040))
    window.activity_queue_button.setChecked(False)
    visual_jobs.append(SimpleNamespace(id="visual-parallel",name="Checking preview ratings",state="running",
                                      current=20,total=80,message="Reading current ratings",external=True))
    window._show_long_operation(True,"parallel","Checking preview ratings",20,80,"Reading current ratings")
    window._sync_job_activity()
    window.statusBar().showMessage("Saved image results are available. Supporting refresh details remain available here.")
    settle(app,40)
    footer=window.statusBar().footer; strip=window.global_status_strip
    if not strip.overall_row.isVisible() or not strip.secondary_row.isVisible():
        raise RuntimeError("Overall and concurrent active task progress must both be visible.")
    if strip.overall_progress.maximum()!=3 or window.activity_queue_button.text()!="Tasks (3)…":
        raise RuntimeError("Overall progress and Tasks must include the waiting task exactly once.")
    for theme,color_blind,name in (
        ("dark",False,"1080p_activity_overall_and_concurrent"),
        ("light",False,"1080p_activity_overall_light"),
        ("dark",True,"1080p_activity_overall_color_blind"),
    ):
        apply_theme(app,theme,color_blind); settle(app,40)
        if footer.height()>130:
            raise RuntimeError(f"Collapsed concurrent activity footer is too tall: {footer.height()}.")
        bars=(strip.overall_progress,strip.progress,strip.secondary_progress)
        if any("Elapsed" not in bar.format() for bar in bars[1:]):
            raise RuntimeError("Each active task must retain its own elapsed time.")
        if len({bar.mapTo(footer,QPoint()).x() for bar in bars})!=1:
            raise RuntimeError("Overall and active progress bars must share one aligned column.")
        buttons=(strip.library_scope_button,window.activity_queue_button,footer.details_button)
        if len({button.height() for button in buttons})!=1:
            raise RuntimeError("Footer actions must use matching heights.")
        screens.append(capture(app,window,name,1920,1040))
    window._show_long_operation(False,"parallel","",0,0,"")
    window.state.jobs.active=original_active; window._sync_job_activity()
    setup_operation=SimpleNamespace(
        id="visual-setup-wd",state="running",
        label="Setting up recommended AI Tags",
        detail="Recording the combined AI package inventory…",
        job_id="visual-setup-job",
    )
    setup_job=SimpleNamespace(
        current=0,total=0,message="",state="running",error="",
    )
    setup_queue=SimpleNamespace(snapshot=lambda:(setup_operation,))
    setup_jobs=SimpleNamespace(
        get=lambda job_id:setup_job if job_id==setup_operation.job_id else None,
    )
    setup_progress=FirstRunSetupProgressDialog(
        window.settings,setup_queue,setup_jobs,(setup_operation.id,),window,
        settings_path=UI_TEST_USER_DATA/"settings.json",run_benchmark=False,
    )
    setup_progress._started_at=time.monotonic()-77
    setup_progress._poll(); setup_progress.activity._phase=.64
    setup_progress.show(); settle(app,120)
    if (
        not setup_progress.activity.active
        or setup_progress.activity.isHidden()
        or not setup_progress.progress.isHidden()
        or "Elapsed 1m 17s" not in setup_progress.activity_status.text()
    ):
        raise RuntimeError(
            "First-run setup does not expose truthful animated unknown-duration activity."
        )
    screens.append(capture(
        app,setup_progress,"1080p_onboarding_setup_activity",820,360,
    ))
    setup_job.total=1; setup_job.state="failed"
    setup_job.error="x1 must be greater than or equal to x0"
    setup_progress._benchmark_job_id=setup_operation.job_id
    setup_progress._finished=False; setup_progress._poll(); settle(app,80)
    if (
        setup_progress.phase.text()!="AI setup finished without a speed test"
        or "local AI setup is still available" not in setup_progress.detail.text()
        or "x1" in setup_progress.detail.text()
    ):
        raise RuntimeError(
            "First-run benchmark failure exposes internal errors or hides the retry guidance."
        )
    screens.append(capture(
        app,setup_progress,"1080p_onboarding_benchmark_failure",820,360,
    ))
    setup_progress.timer.stop(); setup_progress.activity.set_active(False)
    setup_progress._finished=True; setup_progress.close()
    from PySide6.QtGui import QImage
    from qt_app.components import window_status_footer
    from qt_app.status_notifications import FooterMessageBox
    editor_image=UI_TEST_USER_DATA/"synthetic-footer-image.png"
    pixels=QImage(640,480,QImage.Format_RGB32); pixels.fill(QColor("#345f89")); pixels.save(str(editor_image))
    record=ImageRecord(editor_image); record.annotation.sdxl_tags=["solo"]
    characters=CharacterDatabase(UI_TEST_USER_DATA/"footer-characters"); characters.load()
    editor=ImageDataEditor(record,settings=copy.deepcopy(window.settings),knowledge=window.state.knowledge,
                           characters=characters,parent=window,queue_index=1,queue_count=3)
    editor.show(); editor.set_ai_busy(True,"Preparing selected image")
    editor.set_preparation_progress(2,5,"Reviewing generated image facts"); settle(app,80)
    footer=window_status_footer(editor)
    if not footer.isAncestorOf(editor.ai_progress) or not footer.isAncestorOf(editor.preparation_phase):
        raise RuntimeError("Image preparation is outside its owning window's footer.")
    screens.append(capture(app,editor,"1080p_editor_preparation_status_footer",1180,760))
    editor.set_ai_busy(False)
    FooterMessageBox.critical(editor,"Preparation paused","Synthetic failure: the pending image decisions remain available for review and retry.")
    settle(app,40)
    if not footer.notice.text().startswith("Error:") or not editor.ai_progress.isHidden():
        raise RuntimeError("The editor does not replace finished activity with its footer error notification.")
    screens.append(capture(app,editor,"1080p_editor_error_status_footer",1180,760))
    editor._confirm_discard=lambda:True; editor.close()
    window._show_long_operation(
        False,"library","Opening remembered libraries",0,0,"",
    )
    window._scan_worker=None
    window.close()
    return screens


def capture_ai_baseline_evaluation(app):
    apply_theme(app,"dark",False)
    model_ids=tuple(WD_TAGGER_MODELS)[:2]
    preflight=QMessageBox(
        QMessageBox.Question,"Evaluate installed local AI?",
        SetupPage._ai_evaluation_confirmation_text(model_ids),
        QMessageBox.Yes|QMessageBox.No,
    )
    preflight.setDefaultButton(QMessageBox.No)
    preflight.show(); settle(app,60)
    screens=[capture(
        app,preflight,"1080p_setup_installed_ai_preflight",980,640,
    )]
    preflight.close()
    reference=OUTPUT/"ai_baseline_reference.png"
    pixmap=QPixmap(640,420)
    pixmap.fill(QColor("#31506d"))
    pixmap.save(str(reference))
    settings=AppSettings(gallery_blur_unknown=False)
    dialog=AIBaselineEvaluationDialog(
        [reference],
        {
            "schema_version":1,
            "measured_at":"2026-08-20T00:00:00+00:00",
            "sample_count":1,
            "model_count":1,
            "offline_only":True,
            "writes_performed":False,
            "models":[{
                "model_id":"SmilingWolf/wd-eva02-large-tagger-v3",
                "display_name":"WD EVA02 Large v3",
                "kind":"sdxl_tags",
                "model_revision":"b25b82a03f7282e41aa2f257a52c7583b710bd1c",
                "configuration_fingerprint":"f"*64,
                "device":{"kind":"cuda","provider":"CUDAExecutionProvider"},
                "resources":{"peak":{
                    "process_rss_bytes":768*1024*1024,
                    "gpu_process_bytes":1180*1024*1024,
                }},
                "samples":[{
                    "sample_number":1,
                    "seconds":.42,
                    "output":{"tags":[
                        {"tag":"1girl","confidence":.976,"category":"general"},
                        {"tag":"blue jacket","confidence":.912,"category":"general"},
                        {"tag":"outdoors","confidence":.886,"category":"general"},
                        {"tag":"day","confidence":.821,"category":"general"},
                        {"tag":"general","confidence":.794,"category":"rating"},
                    ]},
                }],
            }],
        },
        settings,
    )
    dialog.show(); settle(app,80)
    dialog.content_rating.setCurrentIndex(
        dialog.content_rating.findData("general")
    )
    dialog.quality.setCurrentIndex(dialog.quality.findData(3))
    dialog.safety.setCurrentIndex(dialog.safety.findData("appropriate"))
    dialog.hallucination_checks["none"].setChecked(True)
    settle(app,40)
    if not dialog.copy_button.isEnabled():
        raise RuntimeError(
            "Completed installed AI review does not expose its privacy-safe summary."
        )
    screens.append(capture(
        app,dialog,"1080p_setup_ai_baseline_evaluation",1320,820,
    ))
    dialog.close()
    return screens


def capture_settings_discovery(app):
    """Exercise each settings destination with isolated synthetic preferences."""
    apply_theme(app,"dark",False)
    settings=AppSettings(ai_models_directory=str(UI_TEST_USER_DATA/"models"))
    knowledge=TagDatabase(UI_TEST_USER_DATA/"settings_navigation_tags.json")
    knowledge.add_known_tag("visual example",category="image"); knowledge.save()
    state=SimpleNamespace(settings=settings,knowledge=knowledge,
        dataset=DatasetManager(knowledge=knowledge),events=EventBus())
    screens=[]
    setup=SetupPage(settings)
    automation=AutomationPage(state)
    for prefix,page in (("setup",setup),("automation",automation)):
        page.resize(1760,900); page.show()
        navigation=page.settings_navigation
        for key in navigation._sections:
            navigation.select_section(key); settle(app,45)
            screens.append(capture(app,page,f"1080p_settings_{prefix}_{key}",1760,900))
        if prefix=="setup":
            for detail in ("generation","memory","locations"):
                page.show_section("ai",detail); settle(app,45)
                screens.append(capture(app,page,f"1080p_settings_setup_{detail}",1760,900))
            page.show_section("ai","generation")
            page.swarm_runtime.set_request_return_available(True)
            for task in ("connect", "models", "maintenance"):
                page.swarm_runtime.select_task(task); settle(app,45)
                screens.append(capture(app,page,f"1080p_settings_swarm_{task}",1760,900))
            page.swarm_runtime.set_request_return_available(False)
            page.show_section("components_downloads","training"); settle(app,45)
            screens.append(capture(app,page,"1080p_settings_setup_training",1760,900))
            page.show_section("getting_started")
            apply_theme(app,"light",True); settle(app,45)
            screens.append(capture(app,page,"1080p_settings_setup_defaults_light",1760,900))
            apply_theme(app,"dark",False)
        if prefix=="automation":
            page.open_function("automation.organization.containers"); settle(app,45)
            screens.append(capture(app,page,"1080p_settings_category_containers",1760,900))
            page.open_function("knowledge_packs"); settle(app,45)
            screens.append(capture(app,page,"1080p_settings_knowledge_packs",1760,900))
            page.value_sections.setCurrentIndex(1); settle(app,45)
            screens.append(capture(app,page,"1080p_settings_legacy_compatibility",1760,900))
            navigation.search.setText("reuse"); settle(app,45)
            screens.append(capture(app,page,"1080p_settings_search_results",1760,900))
            navigation.search.setText("nonexistent-setting"); settle(app,45)
            screens.append(capture(app,page,"1080p_settings_search_empty",1760,900))
            navigation.search.clear()
            page.behavior_prepare_reuse_value.setValue(2)
            page.open_function("automation.prepare")
            apply_theme(app,"light",True); settle(app,45)
            screens.append(capture(app,page,"1080p_settings_prepare_light_pending",1760,900))
            apply_theme(app,"dark",False)
        page.hide()
    from qt_app.description_exclusions_dialog import DescriptionExclusionsDialog
    dialog=DescriptionExclusionsDialog(settings)
    dialog.show(); settle(app,45)
    screens.append(capture(app,dialog,"1080p_settings_ignored_descriptions_empty",900,600))
    dialog.close()
    settings.ignored_plain_language_sentences=["A synthetic blue sky.","A synthetic warm light."]
    dialog=DescriptionExclusionsDialog(settings)
    dialog.show(); settle(app,45)
    dialog.ignored_items.topLevelItem(0).setCheckState(0,Qt.Checked)
    dialog.search.setText("warm"); settle(app,45)
    screens.append(capture(app,dialog,"1080p_settings_ignored_descriptions_filtered",900,600))
    dialog.close()
    setup.close(); automation.close(); settle(app,30)
    return screens


def capture_automation_policy_layout(app):
    apply_theme(app,"dark",False)
    settings=AppSettings()
    knowledge=TagDatabase(UI_TEST_USER_DATA/"policy_layout_tags.json")
    knowledge.add_known_tag("visual example",category="image"); knowledge.save()
    state=SimpleNamespace(settings=settings,knowledge=knowledge,
        dataset=DatasetManager(knowledge=knowledge),events=EventBus())
    page=AutomationPage(state); page.show()
    page.open_function("automation.behavior.ai")
    page.behavior_prepare_reuse_value.setValue(2)
    page.behavior_prepare_reuse_unit.setCurrentIndex(page.behavior_prepare_reuse_unit.findData("months"))
    screens=[]
    for section,tabs in (("ai",page.behavior_detail_tabs),("organization",page.organization_detail_tabs)):
        page.policy_sections.setCurrentIndex(page.policy_section_indexes[section])
        for index in range(tabs.count()):
            tabs.setCurrentIndex(index); settle(app,50)
            screens.append(capture(app,page,f"1080p_policy_{section}_{index}",1760,900))
    page.open_function("automation.fact_expansion"); settle(app,50)
    screens.append(capture(app,page,"1080p_policy_related_tags",1760,900))
    page.open_function("automation.behavior.ai")
    # Model readiness is synthetic; preview/stage never runs an AI model.
    page._behavior_capabilities=lambda:(True,True,3)
    page.behavior_preset.setCurrentIndex(page.behavior_preset.findData("maximum"))
    for theme in ("dark","light"):
        apply_theme(app,theme,False); settle(app,50)
        screens.append(capture(app,page,f"1080p_policy_preset_preview_{theme}",1760,900))
    page.stage_behavior_preset.click(); settle(app,40)
    screens.append(capture(app,page,"1080p_policy_preset_staged",1760,900))
    owner=object(); page._capability_task=owner
    page._behavior_capability_failed(owner,"Synthetic unavailable component")
    settle(app,40)
    screens.append(capture(app,page,"1080p_policy_readiness_unavailable",1760,900))
    page.discard_behavior.click(); settle(app,40)
    screens.append(capture(app,page,"1080p_policy_discarded",1760,900))
    page.close(); settle(app,30)
    from qt_app.preparation_controls import PreparationControls
    controls=PreparationControls(settings,inline_options=False)
    controls.set_scope(1,button_text="Prepare Image",description="this image: example.png")
    dialog,_editor=controls.create_options_dialog()
    dialog.show(); settle(app,40)
    screens.append(capture(app,dialog,"1080p_shared_prepare",900,720))
    dialog.close(); controls.close(); settle(app,30)
    return screens


def capture_ai_overview_clarity(app):
    apply_theme(app,"dark",False)
    settings=AppSettings()
    page=SetupPage(settings); page.resize(1920,1040); page.show()
    page.show_section("ai","overview"); settle(app,80)
    titles={
        group.title() for group in page.findChildren(QGroupBox)
        if group.isVisible()
    }
    expected={"Installed AI Status","AI Tag Models and Generation"}
    if not expected.issubset(titles):
        raise RuntimeError(
            "AI runtime does not show installed status beside model configuration."
        )
    if any(hasattr(page,name) for name in (
        "overview_tags_button","overview_descriptions_button",
        "overview_components_button",
    )):
        raise RuntimeError(
            "AI Overview still duplicates its immediately adjacent tabs."
        )
    if (
        page.open_automation_behavior_button.text()!="Open Automatic Behavior…"
        or "Installed means" not in page.overview_capability_note.text()
        or page.ai_evaluation_button.parentWidget()
            is not page.installed_ai_review
        or page.saved_automation_status.isVisible()
        or page.automation_mode.isVisible()
    ):
        raise RuntimeError(
            "Setup still exposes a competing reusable behavior editor."
        )
    screens=[capture(
        app,page,"1080p_setup_ai_behavior_handoff",1920,1040,
    )]
    page.show_section("general","scanning"); settle(app,60)
    if (
        not page.open_evidence_intake_button.isVisible()
        or not page.open_scan_scope_policy_button.isVisible()
        or page.auto_import_source.isVisible()
    ):
        raise RuntimeError(
            "Setup still exposes a competing evidence-intake policy."
        )
    screens.append(capture(
        app,page,"1080p_setup_evidence_intake_handoff",1920,1040,
    ))
    page.show_section("general","startup"); settle(app,50)
    if page.open_startup_library_check_policy_button.isVisible() or not page.restore_last.isVisible():
        raise RuntimeError("Startup should show its own preferences without repeating the library-policy link.")
    screens.append(capture(
        app,page,"1080p_setup_library_check_handoff",1920,1040,
    ))
    page.show_section("general","appearance"); settle(app,50)
    if not page.open_export_content_policy_button.isVisible():
        raise RuntimeError("Setup does not hand Dataset export content policy to Automation.")
    screens.append(capture(
        app,page,"1080p_setup_export_content_handoff",1920,1040,
    ))
    page.show_section("library","organization"); settle(app,50)
    if not page.open_organization_policy_button.isVisible():
        raise RuntimeError("Setup does not hand folder organization policy to Automation.")
    screens.append(capture(
        app,page,"1080p_setup_organization_handoff",1920,1040,
    ))
    page.close(); settle(app,30)
    knowledge=TagDatabase(UI_TEST_USER_DATA/"visual_automation_tags.json")
    for value,category in (
        ("visual example","image"),
        ("short hair","appearance_hair_length"),
        ("medium hair","appearance_hair_length"),
        ("long hair","appearance_hair_length"),
        ("absurdly long hair","appearance_hair_length"),
        ("two-tone hair","appearance_hair_color"),
        ("multicolored hair","appearance_hair_color"),
        ("black","modifier_color"),
        ("white","modifier_color"),
        ("blue","modifier_color"),
        ("red","modifier_color"),
        ("green","modifier_color"),
        ("yellow","modifier_color"),
        ("orange","modifier_color"),
        ("purple","modifier_color"),
        ("pink","modifier_color"),
        ("brown","modifier_color"),
        ("gray","modifier_color"),
        ("grey","modifier_color"),
        ("silver","modifier_color"),
        ("gold","modifier_color"),
        ("cyan","modifier_color"),
        ("teal","modifier_color"),
        ("navy","modifier_color"),
        ("beige","modifier_color"),
        ("cream","modifier_color"),
        ("cat","animal"),
        ("dog","animal"),
        ("fox","animal"),
        ("wolf","animal"),
        ("rabbit","animal"),
        ("mouse","animal"),
        ("horse","animal"),
    ):
        knowledge.add_known_tag(value,category=category)
    knowledge.save()
    state=SimpleNamespace(
        settings=settings,knowledge=knowledge,
        dataset=DatasetManager(knowledge=knowledge),events=EventBus(),
    )
    automation=AutomationPage(state); automation.resize(1920,1040)
    automation.show(); automation.open_function("automation.behavior.ai")
    settle(app,80)
    if automation.tabs.currentWidget() is not automation.fact_expansion_tab:
        raise RuntimeError("Automation behavior did not open its exact settings tab.")
    automation.behavior_preset.setCurrentIndex(
        automation.behavior_preset.findData("review")
    )
    settle(app,60)
    preview=automation.behavior_preset_preview.text()
    if (
        "Nothing changes until Stage Preset Changes" not in preview
        or "nothing is saved until Save AI / Prepare Defaults" not in preview
        or not automation.stage_behavior_preset.isEnabled()
    ):
        raise RuntimeError(
            "Automation behavior preset does not preserve the explicit stage "
            "and save boundaries."
        )
    screens.append(capture(
        app,automation,"1080p_automation_ai_behavior_preset",1920,1040,
    ))
    automation.open_function("automation.evidence.intake")
    automation.automation_settings_scroll.ensureWidgetVisible(
        automation.evidence_intake_group,0,24,
    ); settle(app,60)
    if (
        not automation.evidence_intake_group.isVisible()
        or automation.save_evidence_intake.text()!="Save Evidence Intake"
    ):
        raise RuntimeError(
            "Automation does not expose the canonical evidence-intake policy."
        )
    screens.append(capture(
        app,automation,"1080p_automation_evidence_intake",1920,1040,
    ))
    automation.open_function("automation.library_checks")
    automation.automation_settings_scroll.ensureWidgetVisible(
        automation.library_check_group,0,24,
    ); settle(app,60)
    if not automation.library_check_group.isVisible():
        raise RuntimeError("Automation does not expose library-check trigger and scope policy.")
    screens.append(capture(
        app,automation,"1080p_automation_library_checks",1920,1040,
    ))
    automation.open_function("automation.export_content")
    automation.automation_settings_scroll.ensureWidgetVisible(
        automation.export_content_group,0,24,
    ); settle(app,60)
    if not automation.export_content_group.isVisible():
        raise RuntimeError("Automation does not expose Dataset export content policy.")
    screens.append(capture(
        app,automation,"1080p_automation_export_content",1920,1040,
    ))
    automation.open_function("automation.organization")
    automation.automation_settings_scroll.ensureWidgetVisible(
        automation.organization_policy_group,0,24,
    ); settle(app,60)
    if not automation.organization_policy_group.isVisible():
        raise RuntimeError("Automation does not expose the reusable organization policy.")
    screens.append(capture(
        app,automation,"1080p_automation_organization_policy",1920,1040,
    ))
    automation.open_function("reusable_values"); settle(app,60)
    if (
        automation.value_tree.accessibleName()
            !="Legacy wildcard compatibility lists"
        or automation.template_tree.accessibleName()
            !="Reviewed reusable Tag templates"
        or "Matching and persistence are unchanged"
            not in automation.value_authority_status.text()
    ):
        raise RuntimeError(
            "Reusable Values does not distinguish legacy wildcard compatibility "
            "from stable reviewed Tag templates."
        )
    screens.append(capture(
        app,automation,"1080p_automation_reusable_value_authority",1920,1040,
    ))
    color_family=next(
        item for item in automation._value_authority_report.families
        if item.name=="color"
    )
    compatibility_preview=automation._value_authority_service.preview_migration(
        automation.repository.combined(),color_family,
    )
    compatibility_dialog=ReusableValueMigrationPreviewDialog(
        compatibility_preview,automation,
    )
    if compatibility_dialog.apply_button is None:
        raise RuntimeError(
            "A fully resolved legacy compatibility preview does not expose its "
            "separately guarded Apply Stable Bindings action."
        )
    compatibility_dialog.show(); settle(app,60)
    screens.append(capture(
        app,compatibility_dialog,
        "1080p_automation_reusable_value_migration_preview",1100,700,
    ))
    compatibility_dialog.close(); settle(app,20)
    animal_family=next(
        item for item in automation._value_authority_report.families
        if item.name=="animal"
    )
    semantic_preview=automation._value_authority_service.preview_migration(
        automation.repository.combined(),animal_family,
    )
    semantic_dialog=ReusableValueSemanticReviewDialog(
        semantic_preview,automation,
    )
    for index in range(semantic_dialog.value_tree.topLevelItemCount()):
        semantic_dialog.value_tree.topLevelItem(index).setCheckState(0,Qt.Checked)
    semantic_dialog.show(); settle(app,60)
    if not semantic_dialog.confirm_button.isEnabled():
        raise RuntimeError(
            "A complete per-value stable Tag meaning review cannot build its "
            "guarded compatibility preview."
        )
    screens.append(capture(
        app,semantic_dialog,
        "1080p_automation_reusable_value_semantic_review",1060,680,
    ))
    semantic_dialog.close(); settle(app,20)
    height_family=next(
        item for item in automation._value_authority_report.families
        if item.name=="height"
    )
    authority_dialog=ReusableValueAuthorityDecisionDialog(
        height_family,automation,
    )
    for index in range(authority_dialog.value_tree.topLevelItemCount()):
        authority_dialog.value_tree.topLevelItem(index).setCheckState(
            0,Qt.Checked,
        )
    authority_dialog.rationale_edit.setPlainText(
        "No current rule consumes this obsolete lexical height vocabulary."
    )
    authority_dialog.review_assertion.setChecked(True)
    retire_index=authority_dialog.decision_box.findData("retire_unused")
    if retire_index<0:
        raise RuntimeError(
            "An unused legacy value list does not offer reviewed retirement."
        )
    authority_dialog.decision_box.setCurrentIndex(retire_index)
    authority_dialog.show(); settle(app,60)
    if not authority_dialog.apply_button.isEnabled():
        raise RuntimeError(
            "A complete unused-list authority review cannot reach guarded Apply."
        )
    screens.append(capture(
        app,authority_dialog,
        "1080p_automation_reusable_value_authority_decision",980,650,
    ))
    authority_dialog.close(); settle(app,20)
    automation.open_function("conflicts.guided_checks",{
        "relationship_id":"hair.length.contrary_branches",
    }); settle(app,60)
    if (
        automation.tabs.currentWidget() is not automation.rules_tab
        or automation.diagnostic_conflict_tree.topLevelItemCount()<50
        or automation.diagnostic_conflict_tree.columnCount()!=4
    ):
        raise RuntimeError(
            "Automation does not expose every active canonical diagnostic conflict rule."
        )
    screens.append(capture(
        app,automation,"1080p_automation_conflict_rules",1920,1040,
    ))
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",UI_TEST_USER_DATA/"categories.json",
    )
    conflict_dialog=ConflictRuleWorkspaceDialog(
        knowledge,categories,automation,
        focus_relationship_id="hair.length.contrary_branches",
    )
    conflict_dialog.show(); settle(app,80)
    two_tone=knowledge.find("two-tone hair")
    conflict_dialog.exception_tags.set_values((two_tone.id,))
    conflict_dialog.owner_separation.setChecked(True)
    conflict_dialog.subject_count_enabled.setChecked(True)
    conflict_dialog.subject_minimum.setValue(2)
    conflict_dialog.subject_maximum.setValue(4)
    conflict_dialog.allow_logic.setCurrentIndex(
        conflict_dialog.allow_logic.findData("all")
    ); conflict_dialog._update_preview(); settle(app,60)
    if (
        conflict_dialog.current is None
        or conflict_dialog.current.id!="hair.length.contrary_branches"
        or "All:" not in conflict_dialog.preview.text()
        or "No image or projection is changed" not in conflict_dialog.preview.text()
    ):
        raise RuntimeError(
            "Conflict authoring does not show canonical scope and staged Allow when policy."
        )
    screens.append(capture(
        app,conflict_dialog,"1080p_automation_conflict_rule_editor",1320,850,
    ))
    conflict_dialog.close(); settle(app,30)
    conflict_image=OUTPUT/"conflict-review-guided.png"
    conflict_pixmap=QPixmap(960,640)
    conflict_pixmap.fill(QColor("#4d586d"))
    conflict_pixmap.save(str(conflict_image))
    conflict_image_two=OUTPUT/"conflict-review-guided-two.png"
    conflict_pixmap.fill(QColor("#596650"))
    conflict_pixmap.save(str(conflict_image_two))
    conflict_review=ConflictReviewDialog(
        state,automation,
        scope={
            "image":str(conflict_image),
            "relationship_id":"hair.length.contrary_branches",
        },
    )
    conflict_entry=ConflictReviewEntry(
        image=conflict_image,
        fingerprint="visual-conflict-fingerprint",
        match_identity="visual-conflict-match",
        rule_id="hair_length_same_character",
        relationship_id="hair.length.contrary_branches",
        label="Contrary Hair Lengths",
        scope="same_character",
        found_tags=("short hair","absurdly long hair"),
        message=(
            "Contrary Hair Lengths on character 1: short hair, absurdly long "
            "hair. Choose the correct tag or edit subject ownership."
        ),
        ambiguous=True,
        character_slot=1,
        owner_kind="character",
        owner_id="visual-character",
        owner_label="character 1",
        provenance="reviewed_default / default",
        rule_version=3,
        allow_when=(
            "Any: reviewed exception Tags (two-tone hair or multicolored hair); "
            "confirmed owner separation"
        ),
    )
    conflict_review.entries=[
        conflict_entry,
        replace(
            conflict_entry,
            image=conflict_image_two,
            fingerprint="visual-conflict-fingerprint-two",
            match_identity="visual-conflict-match-two",
            character_slot=2,
            owner_id="visual-character-two",
            owner_label="character 2",
        ),
    ]
    conflict_review._refresh_queue_rows()
    conflict_review.queue.clearSelection()
    conflict_review.queue.topLevelItem(0).setSelected(True)
    conflict_review.queue.topLevelItem(1).setSelected(True)
    conflict_review._show_current()
    conflict_review.show(); settle(app,80)
    if (
        conflict_review.scope.currentData()!="prefilled"
        or "hair.length.contrary_branches" not in conflict_review.rule_authority.text()
        or "Ownership is unresolved" not in conflict_review.owner_evidence.text()
        or not conflict_review.valid_button.isEnabled()
        or conflict_review.correct_button.isEnabled()
        or "Selected" not in conflict_review.valid_button.text()
    ):
        raise RuntimeError(
            "Review Center conflict checks do not retain exact scope, authority, "
            "owner ambiguity, and deliberate decision actions."
        )
    screens.append(capture(
        app,conflict_review,"1080p_review_conflict_guided_checks",1240,790,
    ))
    conflict_review.close(); settle(app,30)
    automation.close()
    import_paths=tuple(
        UI_TEST_USER_DATA/f"evidence-import-{index}.png" for index in range(1,5)
    )
    profile=SimpleNamespace(stable_id="visual-library",name="Visual Library")
    manager=SimpleNamespace(images=list(import_paths))
    availability=SimpleNamespace(ready_for_write=True,detail="",recovery="")
    dataset=SimpleNamespace(
        images=list(import_paths),roots=(UI_TEST_USER_DATA,),
        scoped_profile_managers=lambda:iter(((profile,manager),)),
        profile_manager=lambda _library_id:(profile,manager),
        storage_availability=lambda _path:availability,
    )
    active_job=SimpleNamespace(name="Training TXT export")
    dialog=ExternalEvidenceImportDialog(
        SimpleNamespace(jobs=SimpleNamespace(active=lambda:[active_job])),
        context_label="Dataset",all_paths=import_paths,
        roots=(UI_TEST_USER_DATA,),selected=import_paths[:2],
        filtered=import_paths,
        named_scopes=((profile.stable_id,profile.name,manager.images),),
        whole_scope_label="All included libraries",
        availability=lambda _path:(True,""),
    )
    dialog.scope.setCurrentIndex(1)
    plan=ExternalEvidenceImportPlan(
        "current Dataset search and filters",("txt","metadata"),"changed",
        (
            ExternalEvidenceImportItem(import_paths[0],True,"read","reuse"),
            ExternalEvidenceImportItem(import_paths[1],True,"reuse","read"),
            ExternalEvidenceImportItem(import_paths[2],True,"reuse","reuse"),
            ExternalEvidenceImportItem(
                import_paths[3],False,"held","held",
                "The image is read-only. Restore write access and preview again.",
            ),
        ),"visual-fingerprint",
    )
    dialog._preview_complete(plan); dialog.resize(1280,800); dialog.show(); settle(app,80)
    if (
        dialog.import_button.text()!="Import Ready Evidence"
        or "Other background work: Training TXT export" not in dialog.competing.text()
        or dialog.results.topLevelItemCount()!=4
    ):
        raise RuntimeError(
            "External-evidence preview does not expose exact scope, held rows, and competing work."
        )
    screens.append(capture(
        app,dialog,"1080p_dataset_external_evidence_preview",1280,800,
    ))
    dialog.close()
    ingest_dialog=ExternalEvidenceImportDialog(
        SimpleNamespace(jobs=SimpleNamespace(active=lambda:[])),
        context_label="Ingest",all_paths=import_paths,
        roots=(UI_TEST_USER_DATA,),selected=import_paths[:2],
        filtered=import_paths[:3],
        whole_scope_label="All incoming images in the Ingest folder",
        availability=lambda _path:(True,""),
    )
    ingest_dialog.scope.setCurrentIndex(1)
    ingest_plan=ExternalEvidenceImportPlan(
        "current Ingest search and filters",("txt","metadata"),"changed",
        (
            ExternalEvidenceImportItem(import_paths[0],True,"read","reuse"),
            ExternalEvidenceImportItem(import_paths[1],True,"reuse","read"),
            ExternalEvidenceImportItem(import_paths[2],True,"reuse","reuse"),
        ),"visual-ingest-fingerprint",
        resume_operation_id="op_visual_resume",
        resume_completed_paths=(import_paths[0],),
    )
    ingest_dialog._preview_complete(ingest_plan)
    ingest_dialog.resize(1280,800); ingest_dialog.show(); settle(app,80)
    if (
        ingest_dialog.scope.count()!=4
        or "Current Ingest search and filters" not in ingest_dialog.scope.currentText()
        or ingest_dialog.results.topLevelItemCount()!=3
        or ingest_dialog.import_button.text()!="Resume External Evidence"
        or "Resume 1 verified checkpoint" not in ingest_dialog.summary.text()
    ):
        raise RuntimeError(
            "Ingest evidence preview does not expose its exact contextual scopes."
        )
    screens.append(capture(
        app,ingest_dialog,"1080p_ingest_external_evidence_preview",1280,800,
    ))
    ingest_dialog.close()
    result_dialog=external_evidence_result_dialog(
        None,outcome="complete",scope_label="current Ingest search and filters",
        updated=2,counts=ExternalEvidenceImportCounts(
            reread_images=3,source_reads=4,unchanged_images=1,
            known_tags=18,unknown_tags=4,ambiguous_values=2,
            conflicted_values=1,descriptions=3,suppressed_values=2,
        ),current_reused=1,recovered=7,held=2,failed=0,
    )
    result_dialog.show(); settle(app,80)
    result_text=(
        result_dialog.text()+" "+result_dialog.informativeText()
    )
    if not all(value in result_text for value in (
        "known Tags 18","unknown Tags 4","ambiguous 2","conflicted 1",
        "recovered 7 verified checkpoint",
    )):
        raise RuntimeError(
            "External-evidence completion does not expose the complete result taxonomy."
        )
    screens.append(capture(
        app,result_dialog,"1080p_external_evidence_result",900,560,
    ))
    result_dialog.close()
    return screens


def capture_ai_tab_consistency(app):
    apply_theme(app,"dark",False)
    page=SetupPage(AppSettings())
    page.resize(1920,1040)
    page.show(); page.show_section("ai","sdxl"); settle(app,80)
    if (
        page.tag_model_panel.title()!="Tag Analysis Models"
        or "models installed and ready" not in page.tag_model_status.text()
        or page.manage_tag_components_button.parentWidget()
            is not page.tag_model_panel
        or page.tagger_panel.isVisible()!=page.tagger_toggle.isChecked()
    ):
        raise RuntimeError(
            "AI Tags do not use the common workflow, model/status/action, "
            "output-controls hierarchy."
        )
    screens=[capture(
        app,page,"1080p_setup_ai_tags_consistency",1920,1040,
    )]
    page.tagger_toggle.setChecked(True); settle(app,80)
    if not page.tagger_panel.isVisible():
        raise RuntimeError("AI Tag model choices did not expand in place.")
    screens.append(capture(
        app,page,"1080p_setup_ai_tags_expanded",1920,1040,
    ))
    page.show_section("ai","descriptions"); settle(app,80)
    if (
        page.joy_benchmark_panel.title()!="AI Description Model and Runtime"
        or page.description_defaults.title()
            !="AI Description Style and Generation"
        or page.manage_description_components_button.parentWidget()
            is not page.joy_benchmark_panel
        or page.advanced_ai.parentWidget() is not page.description_defaults
        or page.ai_evaluation_button.isVisible()
        or page.advanced_ai.isVisible()
    ):
        raise RuntimeError(
            "AI Descriptions do not use the common workflow, model/status/action, "
            "output-controls hierarchy."
        )
    screens.append(capture(
        app,page,"1080p_setup_ai_descriptions_consistency",1920,1040,
    ))
    page.advanced_toggle.setChecked(True); settle(app,80)
    scroll=page.ai_sections.currentWidget().findChild(QScrollArea)
    if scroll:
        scroll.ensureWidgetVisible(page.advanced_ai)
    settle(app,40)
    if not page.advanced_ai.isVisible():
        raise RuntimeError("Advanced AI Description controls did not expand in place.")
    screens.append(capture(
        app,page,"1080p_setup_ai_descriptions_advanced",1920,1040,
    ))
    page.ai_sections.setCurrentIndex(2); settle(app,80)
    screens.append(capture(
        app,page,"1080p_setup_ai_memory_on_demand",1920,1040,
    ))
    from types import SimpleNamespace
    from datetime import datetime,timezone,timedelta
    panel=page.ai_memory
    panel.mode.setCurrentIndex(panel.mode.findData("keep_warm"))
    panel.state=SimpleNamespace(
        ai_runtimes=SimpleNamespace(snapshot=lambda:(SimpleNamespace(
            display_name="WD SwinV2",state="Ready in memory",device_label="NVIDIA GPU 0",
            memory_mode="FP32",idle_expires_at=(datetime.now(timezone.utc)+timedelta(minutes=9)).isoformat(),
            last_error="",
        ),)),free_ai_memory=lambda:(True,"Free AI Memory"),
    )
    panel.refresh_status(); settle(app,80)
    screens.append(capture(
        app,page,"1080p_setup_ai_memory_warm",1920,1040,
    ))
    page.close()
    return screens


def capture_ai_component_actions(app):
    apply_theme(app,"dark",False)
    page=SetupPage(AppSettings())
    page.resize(1920,1040)
    page.show(); page.show_section("ai","components"); settle(app,80)
    panel=page.dependency_panel
    panel.capability_status["wd"].setText("Ready")
    panel.capability_status["joy"].setText("Ready")
    panel.wd_button.hide(); panel.joy_button.hide()
    panel.wd_manage_button.show(); panel.joy_manage_button.show()
    settle(app,40)
    if (
        panel.wd_manage_button.text()!="Manage AI Tags…"
        or panel.joy_manage_button.text()!="Manage AI Descriptions…"
    ):
        raise RuntimeError(
            "Installed AI capability actions are not visually self-identifying."
        )
    if (
        panel.capability_groups["application"].title()!="Application && Metadata"
        or panel.capability_groups["optional"].title()!="AI Models"
        or any(
            row.objectName()!="capabilityRow"
            for row in panel.capability_rows.values()
        )
        or panel.capability_rows["wd"] is panel.capability_rows["joy"]
        or not all(
            status.alignment()&Qt.AlignRight
            for status in panel.capability_status.values()
        )
        or panel.wd_manage_button.parentWidget()
            is not panel.capability_actions["wd"]
        or panel.joy_manage_button.parentWidget()
            is not panel.capability_actions["joy"]
    ):
        raise RuntimeError(
            "Capability status does not visually separate protected services "
            "from compact status rows with inline actions."
        )
    screens=[capture(
        app,page,"1080p_setup_ai_component_actions",1920,1040,
    )]
    panel.capability_status["wd"].setText("Partially ready")
    panel.wd_button.setText("Review AI Tag Setup…")
    panel.wd_button.show(); settle(app,40)
    screens.append(capture(
        app,page,"1080p_setup_ai_component_partial_actions",1920,1040,
    ))
    chooser=WdSetupSelectionDialog(
        panel.service,tuple(WD_TAGGER_MODELS)[:2],2,page,
    )
    chooser.show(); settle(app,60)
    if (
        chooser.preset.currentData()!="high_f1_pair"
        or chooser.selected_configuration()[:2]
            !=(tuple(WD_TAGGER_MODELS)[:2],2)
        or not chooser.continue_button.isVisible()
        or "highest published" not in chooser.summary.text()
    ):
        raise RuntimeError(
            "AI Tag setup does not explain or preserve the selected high-F1 pair."
        )
    screens.append(capture(
        app,chooser,"1080p_choose_ai_tag_setup",820,620,
    ))
    chooser.close()
    panel.capability_status["wd"].setText("Ready")
    panel.wd_button.hide(); settle(app,30)
    if (
        page.manage_tag_components_button.text()
        !="Manage AI Tag Components…"
        or page.manage_description_components_button.text()
        !="Manage AI Description Components…"
    ):
        raise RuntimeError(
            "AI model configuration tabs do not identify their canonical "
            "component managers."
        )
    panel.details_toggle.setChecked(True); settle(app,40)
    headers=[
        panel.table.headerItem().text(index)
        for index in range(panel.table.columnCount())
    ]
    if (
        "Disk use" in headers or "Version or model" not in headers
        or "Location" not in headers or hasattr(panel,"selected_action")
    ):
        raise RuntimeError(
            "The read-only technical inventory still exposes superseded "
            "component actions or an unpopulated disk-use column."
        )
    screens.append(capture(
        app,page,"1080p_setup_ai_technical_inventory",1920,1040,
    ))
    panel.details_toggle.setChecked(False); settle(app,30)
    installed_names={
        *DependencyService.WD_PACKAGES,
        *(panel.service.wd_component_name(model_id)
          for model_id in list(WD_TAGGER_MODELS)[:2]),
    }
    panel.service.component=lambda name:SimpleNamespace(
        installed=name in installed_names,
        version="1.0" if name in installed_names else "",
        location=(str(UI_TEST_CACHE/name.replace("/","-"))
                  if name in installed_names else ""),
    )
    manager=CapabilityManagerDialog(panel.service,"wd",page)
    manager.show(); settle(app,60)
    statuses=[
        manager.table.topLevelItem(index).text(1)
        for index in range(manager.table.topLevelItemCount())
    ]
    actions=[]
    for index in range(manager.table.topLevelItemCount()):
        widget=manager.table.itemWidget(manager.table.topLevelItem(index),3)
        actions.extend(
            [button.text() for button in widget.findChildren(QPushButton)]
            if not isinstance(widget,QPushButton) else [widget.text()]
        )
    if (
        "Installed" not in statuses or "Not installed" not in statuses
        or "Install…" not in actions or "Uninstall…" not in actions
        or "Repair…" not in actions
        or manager.technical_text.isVisible()
    ):
        raise RuntimeError(
            "The AI component manager does not expose concise per-component "
            "states and actions with technical details collapsed."
        )
    screens.append(capture(
        app,manager,"1080p_manage_ai_tag_components",1120,620,
    ))
    from core.dependencies import OptionalRuntimeImportCheck
    manager.service.check_wd_runtime_import=lambda:OptionalRuntimeImportCheck(
        False,"ONNX Runtime cannot load a native DLL. Repair the shared AI Tag "
        "runtime, restart, then Check Again. Still failing? Send Feedback.",
    )
    manager.runtime_check_button.click()
    for _attempt in range(100):
        settle(app,10)
        if manager.runtime_check is not None:
            break
    if manager.runtime_check is None or manager.runtime_row.text(1)!="Needs repair":
        raise RuntimeError("The AI Tag native-load check did not expose repair.")
    screens.append(capture(
        app,manager,"1080p_manage_ai_tag_runtime_failure",1120,620,
    ))
    manager.close()
    setup_operations=(
        SimpleNamespace(
            id="visual-wd",state="complete",label="Setting up recommended AI Tags",
            detail="2 local WD tagger(s) are ready.",error="",result="Ready",
        ),
        SimpleNamespace(
            id="visual-joy",state="complete",label="Setting up recommended AI Descriptions",
            detail="JoyCaption written descriptions are ready.",error="",result="Ready",
        ),
    )
    setup_queue=SimpleNamespace(snapshot=lambda:setup_operations,load_error="")
    events=SimpleNamespace(
        subscribe=lambda *_args,**_kwargs:None,
        unsubscribe=lambda *_args,**_kwargs:None,
    )
    standalone=DependencyDialog(
        page.settings,state=SimpleNamespace(setup_queue=setup_queue,events=events),
    )
    standalone.resize(1180,760); standalone.show(); settle(app,80)
    compact_row_issues=[]
    for key in ("application","metadata","wd","joy"):
        group=standalone.capability_groups[
            "optional" if key in {"wd","joy"} else "application"
        ]
        row=standalone.capability_rows[key]
        actions=standalone.capability_actions[key]
        if (
            not group.rect().contains(row.geometry())
            or actions.parentWidget() is not row
            or (
                actions.width()>0 and actions.height()>0
                and not row.rect().contains(actions.geometry())
            )
            or row.height()>72
        ):
            compact_row_issues.append(
                f"{key}: row={row.geometry().getRect()}, "
                f"actions={actions.geometry().getRect()}, "
                f"group={group.rect().getRect()}"
            )
    if compact_row_issues:
        raise RuntimeError(
            "Standalone dependency capability rows are clipped or not compact: "
            +"; ".join(compact_row_issues)
        )
    if (
        standalone.queue_group.title()!="Recent setup results"
        or "Nothing is waiting or running" not in standalone.queue_help.text()
        or any(
            standalone.queue_table.topLevelItem(index).text(1).startswith(
                "Setting up "
            )
            for index in range(standalone.queue_table.topLevelItemCount())
        )
        or not standalone.cancel_waiting_button.isHidden()
        or not standalone.retry_setup_button.isHidden()
        or standalone.queue_table.height()>120
    ):
        raise RuntimeError(
            "Completed Setup history still looks like queued or running work."
        )
    screens.append(capture(
        app,standalone,"1080p_setup_dependencies_standalone",1180,760,
    ))
    standalone.close()
    with patch(
        "qt_app.onboarding_dialog.nvidia_gpu_profile",
        return_value=NvidiaGpuProfile(0,"Synthetic NVIDIA GPU",16*1024),
    ), patch.object(
        DependencyService,"optional_profile_runtime_issue",return_value="",
    ):
        onboarding_roots=tuple(
            UI_TEST_CACHE/name
            for name in ("private-library","studio-nas","synced-references")
        )
        for root in onboarding_roots:
            root.mkdir(parents=True,exist_ok=True)
        onboarding_profiles=(
            LibraryProfile.create(
                "Private Work",onboarding_roots[0],LibraryRole.LOCAL_ONLY,
            ),
            LibraryProfile.create(
                "Studio NAS",onboarding_roots[1],LibraryRole.NETWORK_SHARED,
            ),
            LibraryProfile.create(
                "Synced References",onboarding_roots[2],LibraryRole.CLOUD_SYNCED,
            ),
        )
        onboarding_settings=AppSettings()
        onboarding_settings.set_library_registry(
            LibraryProfileRegistry(onboarding_profiles),
            active_library_id=onboarding_profiles[0].stable_id,
        )
        onboarding=OnboardingDialog(
            onboarding_settings,
            settings_path=UI_TEST_USER_DATA/"preset-settings.json",
        )
        onboarding.ai_analysis_interest.setChecked(True)
        onboarding.pages.setCurrentIndex(3); onboarding._page_changed()
        onboarding.show(); settle(app,120)
        if (
            onboarding.wd_setup_preset.currentData()!="balanced"
            or onboarding.setup_recommended_button.text()
                not in {"Review and Set Up AI…","Selected AI Is Ready"}
            or onboarding.custom_wd_group.isVisible()
        ):
            raise RuntimeError(
                "First-run AI presets do not begin with the concise Balanced shortcut."
            )
        screens.append(capture(
            app,onboarding,"1080p_onboarding_wd_balanced_preset",980,720,
        ))
        onboarding.wd_setup_preset.setCurrentIndex(
            onboarding.wd_setup_preset.findData("custom")
        )
        for index,control in enumerate(onboarding.custom_wd_checks.values()):
            control.setChecked(index<3)
        onboarding.custom_wd_consensus.setValue(2); settle(app,60)
        if (
            not onboarding.custom_wd_group.isVisible()
            or len(onboarding.recommended_ai_plan.wd_model_ids)!=3
            or onboarding.recommended_ai_plan.wd_consensus_minimum!=2
            or onboarding.custom_wd_group.height()
                < onboarding.custom_wd_group.sizeHint().height()
        ):
            raise RuntimeError(
                "First-run Custom AI Tag setup does not expose exact models and votes: "
                f"visible={onboarding.custom_wd_group.isVisible()}, "
                f"models={len(onboarding.recommended_ai_plan.wd_model_ids)}, "
                f"votes={onboarding.recommended_ai_plan.wd_consensus_minimum}, "
                f"height={onboarding.custom_wd_group.height()}, "
                f"minimum={onboarding.custom_wd_group.minimumHeight()}, "
                f"hint={onboarding.custom_wd_group.sizeHint().height()}."
            )
        screens.append(capture(
            app,onboarding,"1080p_onboarding_wd_custom_preset",980,720,
        ))
        onboarding.pages.setCurrentIndex(1); onboarding._page_changed()
        settle(app,60)
        if (
            "working_directory" in onboarding.location_fields
            or onboarding.library_table.rowCount()!=3
            or [onboarding.library_table.item(row,1).text() for row in range(3)]
                !=[
                    "Local Only","Network / Shared",
                    "Cloud Drive / Synced Folder",
                ]
            or onboarding.library_table.item(0,3).text()!="Default"
            or onboarding.add_library_button.geometry().top()
                <=onboarding.library_table.geometry().bottom()
        ):
            raise RuntimeError(
                "First-run locations do not expose typed peer libraries and one default focus."
            )
        screens.append(capture(
            app,onboarding,"1080p_onboarding_named_libraries",980,720,
        ))
        onboarding.pages.setCurrentIndex(4); onboarding._page_changed()
        settle(app,60)
        if (
            not onboarding.skip_button.isHidden()
            or not onboarding.pause_button.isHidden()
            or onboarding.next_button.text()!="Finish"
            or not onboarding.back_button.isVisible()
            or "Named image libraries: 3"
                not in onboarding.review_text.toPlainText()
        ):
            raise RuntimeError(
                "First-run Review does not retain one clear Back or Finish path."
            )
        screens.append(capture(
            app,onboarding,"1080p_onboarding_review_actions",980,720,
        ))
        onboarding.close()
    page.close()
    return screens


def capture_onboarding_ai_setup(app):
    """Capture the single first-run AI path without reading installed components."""
    apply_theme(app,"dark",False)

    def service(runtime_issue=""):
        return SimpleNamespace(
            components=lambda **_kwargs:[],
            capability_ready=lambda _capability:False,
            optional_profile_runtime_issue=lambda:runtime_issue,
            wd_component_name=lambda model_id:f"WD model {model_id}",
            plain_language_component_name=lambda model_id:
                f"Description model {model_id}",
        )

    screens=[]
    with patch(
        "qt_app.onboarding_dialog.DependencyService",return_value=service(),
    ), patch(
        "qt_app.onboarding_dialog.nvidia_gpu_profile",
        return_value=NvidiaGpuProfile(0,"Synthetic NVIDIA GPU",16*1024),
    ):
        dialog=OnboardingDialog(
            AppSettings(),settings_path=UI_TEST_USER_DATA/"onboarding-ai.json",
        )
        dialog.ai_analysis_interest.setChecked(True)
        dialog.pages.setCurrentIndex(3); dialog._page_changed()
        dialog.show(); settle(app,100)
        visible_buttons={
            button.text() for button in dialog.findChildren(QPushButton)
            if button.isVisible()
        }
        if (
            dialog.setup_recommended_button.text()!="Review and Set Up AI…"
            or "Set Up AI Tags…" in visible_buttons
            or "Set Up Descriptions…" in visible_buttons
            or "Setup status: Not installed" not in dialog.ai_setup_status.text()
        ):
            raise RuntimeError(
                "Guided Setup does not expose one honest combined local-AI path."
            )
        screens.append(capture(
            app,dialog,"1080p_onboarding_ai_single_setup_path",980,720,
        ))

        def capture_advance_guard():
            message=QApplication.activeModalWidget()
            if not isinstance(message,QMessageBox):
                raise RuntimeError("Guided Setup did not open the unfinished-AI decision.")
            buttons={button.text():button for button in message.buttons()}
            if set(buttons)!={
                "Review and Set Up AI…","Continue Without AI","Stay Here",
            }:
                raise RuntimeError(
                    "The unfinished-AI decision does not expose all three explicit outcomes."
                )
            screens.append(capture(
                app,message,"1080p_onboarding_ai_next_guard",760,360,
            ))
            buttons["Stay Here"].click()

        QTimer.singleShot(0,capture_advance_guard)
        if dialog._confirm_unfinished_ai_setup()!="stay":
            raise RuntimeError("The unfinished-AI visual fixture did not stay safely.")
        dialog.done(QDialog.Rejected)

    issue=(
        "Local AI setup is unavailable in this source checkout because it is "
        "running on Python 3.14.5; the reviewed local-AI setup requires Python "
        "3.13.15. Run the verified portable CollectiGen build, or recreate this "
        "development environment with the required Python 3.13.15 runtime, then "
        "reopen Guided Setup. CollectiGen will not install the reviewed AI "
        "packages into this interpreter."
    )
    with patch(
        "qt_app.onboarding_dialog.DependencyService",
        return_value=service(issue),
    ), patch(
        "qt_app.onboarding_dialog.nvidia_gpu_profile",
        return_value=NvidiaGpuProfile(0,"Synthetic NVIDIA GPU",16*1024),
    ):
        dialog=OnboardingDialog(
            AppSettings(),settings_path=UI_TEST_USER_DATA/"onboarding-ai-issue.json",
        )
        dialog.ai_analysis_interest.setChecked(True)
        dialog.pages.setCurrentIndex(3); dialog._page_changed()
        dialog.show(); settle(app,100)
        if (
            dialog.setup_recommended_button.text()!="AI Setup Unavailable"
            or dialog.setup_recommended_button.isEnabled()
            or not dialog.quick_benchmark.isHidden()
            or issue not in dialog.ai_setup_status.text()
        ):
            raise RuntimeError(
                "Guided Setup does not expose its runtime incompatibility before setup."
            )
        screens.append(capture(
            app,dialog,"1080p_onboarding_ai_runtime_unavailable",980,720,
        ))

        def capture_runtime_advance_guard():
            message=QApplication.activeModalWidget()
            if not isinstance(message,QMessageBox):
                raise RuntimeError(
                    "Runtime-unavailable Guided Setup did not open its decision."
                )
            buttons={button.text():button for button in message.buttons()}
            if set(buttons)!={"Continue Without AI","Stay Here"}:
                raise RuntimeError(
                    "Runtime-unavailable setup offered an unusable acquisition action."
                )
            screens.append(capture(
                app,message,"1080p_onboarding_ai_runtime_next_guard",760,520,
            ))
            buttons["Stay Here"].click()

        QTimer.singleShot(0,capture_runtime_advance_guard)
        if dialog._confirm_unfinished_ai_setup()!="stay":
            raise RuntimeError(
                "The runtime-unavailable visual fixture did not stay safely."
            )
        dialog.done(QDialog.Rejected)
    return screens


def capture_design_language_sweep(app):
    """Capture the shared status/action and empty-workspace language in dark mode."""
    global _ACTIVE_VISUAL_WINDOW
    window=TagManagerWindow(); apply_theme(app,"dark",False)
    _ACTIVE_VISUAL_WINDOW=window
    window.resize(1920,1040); window.show(); settle(app,100)
    if (
        window.dashboard.recommendation_panel.card.objectName()!="statusActionCard"
        or window.dashboard.recommendation_panel.action_panel.objectName()!="statusActionRail"
        or window.dashboard.recommended_button.parentWidget()
            is not window.dashboard.recommendation_panel.action_panel
        or window.dashboard.recommended_group.title()!="Library status"
        or window.dashboard.recommendation_panel.title_label.text()
            !="Included libraries"
    ):
        raise RuntimeError(
            "Dashboard no longer uses the shared bounded "
            "status card and external action rail."
        )
    window.dashboard.set_downstream_notice(
        IdentityCleanupNotice(
            active=True,audit_state="audited",library_image_count=20_000,
            candidate_count=186,remaining_count=37,safe_count=29,
            held_count=8,overlapping_warning_count=5,
        ),
        ProjectionUpdateNotice(
            active=True,affected_tag_ids=tuple(
                f"visual-tag-{index}" for index in range(24)
            ),
            changed_category_ids=("appearance","composition"),
            cached_affected_image_count=1_284,captions_pending=True,
            metadata_pending=True,
        ),
    )
    if (
        window.dashboard.downstream_notice_button.text()
        !="Review Related Updates…"
    ):
        raise RuntimeError(
            "Dashboard does not expose the combined downstream-update action."
        )
    screens=[]
    from qt_app.downstream_review_dialog import DownstreamReviewDialog
    recovery=IdentityCleanupNotice(recovery_available=True)
    related=DownstreamReviewDialog(recovery,ProjectionUpdateNotice(
        active=True,affected_tag_ids=("visual-blue",),
        cached_affected_image_count=0,captions_pending=True,metadata_pending=True,
        change_labels=("Changed Tag order for appearance",),
    ),window)
    screens.append(capture(app,related,"1080p_related_updates_zero_matches",760,660))
    related.refresh(IdentityCleanupNotice(
        active=True,recovery_available=True,audit_state="audited",
        remaining_count=37,held_count=8,
    ),ProjectionUpdateNotice(
        active=True,affected_tag_ids=("visual-blue",),captions_pending=True,
        metadata_pending=True,organization_pending=True,
    ))
    screens.append(capture(app,related,"1080p_related_updates_pending",760,660))
    related.refresh(recovery,ProjectionUpdateNotice())
    screens.append(capture(app,related,"1080p_related_updates_complete",760,660))
    related.close()
    window.dashboard.set_library_status(
        "checking","Checking libraries • no current or saved view is ready yet",
    )
    window.dashboard.set_recommendation(
        "Preparing Image Knowledge. Safe browsing will be available as soon as the library inventory is ready.",
        "Opening Libraries…",False,
        "Wait for a current or saved included-library view before browsing.",
        announce=False,
    )
    for index,name in (
        (0,"dashboard"),(1,"ingest"),(2,"dataset"),(3,"review"),
        (5,"automation"),(6,"setup"),
    ):
        window.navigation.setCurrentRow(index); settle(app,60)
        if index==6 and (
            window.setup_page.guided_setup_panel.card.objectName()
                !="statusActionCard"
            or window.setup_page.guided_setup_button.parentWidget()
                is not window.setup_page.guided_setup_panel.action_panel
        ):
            raise RuntimeError(
                "Guided Setup no longer uses the shared bounded status card "
                "and external action rail."
            )
        screens.append(capture(
            app,window,f"1080p_design_language_{name}_dark",1920,1040,
        ))
    return screens


def capture_ingest_inspector(app):
    """Capture automation-ready Summary and finding-bearing Quick Review states."""
    global _ACTIVE_VISUAL_WINDOW
    window=TagManagerWindow(); apply_theme(app,"dark",False)
    _ACTIVE_VISUAL_WINDOW=window
    window.resize(1920,1040); window.show()
    window.navigation.setCurrentRow(1); settle(app,100)
    page=window.ingest_page
    image=OUTPUT/"ingest-inspector-review-only.png"
    pixmap=QPixmap(640,640); pixmap.fill(QColor("#35566f"))
    if not pixmap.save(str(image),"PNG"):
        raise RuntimeError("Could not create the Ingest inspector visual fixture.")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=[
        "general","1girl","solo","rabbit girl","animal ears","rabbit ears",
        "white hair","very long hair","red eyes","smile","white dress",
        "orange ribbon","standing","outdoors","lake","full moon","night sky",
        "cloud","tree","grass","full body","looking at viewer",
    ]
    record.annotation.plain_language=[
        "A rabbit girl with white hair stands beside a lake under the full moon.",
        "She wears a white dress with an orange ribbon at the neckline.",
        "Clouds and trees frame the dark blue night sky.",
    ]
    record.annotation.review_status="needs_review"
    record.modified=True; record.save_sidecar(force=True)
    workflow=ImageWorkflowState(
        "reviewed","green","Image Knowledge complete",
        "No blocking Image Knowledge issue was found; human review is not recorded.",
        100,True,issue_codes=(),
        score_components=(
            ImageWorkflowScoreComponent("authoritative_record",70,70),
            ImageWorkflowScoreComponent("review_resolution",30,30),
        ),
        score_issues=(),next_image_knowledge_action="",
        training_export_health_state="current_verified",
        training_export_health_label="Current and Verified",
        training_export_profile_id="collectigen.sdxl.tags-and-descriptions",
    )
    page.workflow_states.assess=lambda _path,**_kwargs:workflow
    page.images=[image]; page.page=0
    page.stage_tabs.setCurrentIndex(2)
    page._state_cache={
        image:(
            page._state_signatures(image),
            (workflow.key,workflow.color,workflow.detail,workflow.label),
            ("",""),
        )
    }
    page.render_page()
    page.current_path=image; page.current_record=record
    page.current_report=ImageEvidenceReport(image,[EvidenceSource(
        "Image Knowledge record",available=True,
        tags=list(record.annotation.sdxl_tags),
        plain_language=list(record.annotation.plain_language),
    )])
    page.review_panel.show(); page.image_name.setText(image.name)
    card=page.cards.get(str(image))
    if card is not None:card.set_active_selected(True)
    page.populate_found(); page.inspect_tabs.setCurrentWidget(page.next_step_tab)
    settle(app,100)
    quick_index=page.inspect_tabs.indexOf(page.quick_review_tab)
    if (
        page.inspect_tabs.isTabVisible(quick_index)
        or page.summary_action_button.isVisible()
        or not page.summary_edit_button.isVisible()
        or hasattr(page,"readiness_mark_reviewed_button")
        or page.confirmed_tags_group.title()!=f"Confirmed Tags ({len(record.annotation.sdxl_tags)})"
        or page.confirmed_descriptions_group.title()!="Confirmed Descriptions (3)"
        or "Select this image's card" not in page.recommendation.text()
        or "Mark Reviewed" in page.readiness_details.text()
        or page.readiness_details.isVisible()
        or not page.readiness_details_toggle.isVisible()
    ):
        raise RuntimeError(
            "Ingest no-finding Summary does not hide Quick Review, keep "
            "the direct correction action, or retain the structured "
            "section hierarchy."
        )
    screens=[capture(
        app,window,"1080p_ingest_summary_ready_without_review",1920,1040,
    )]
    page.readiness_details_toggle.click(); settle(app,40)
    if not page.readiness_details.isVisible():
        raise RuntimeError("Ingest readiness details cannot be expanded.")
    screens.append(capture(
        app,window,"1080p_ingest_summary_readiness_details",1920,1040,
    ))
    page.current_report=ImageEvidenceReport(image,[EvidenceSource(
        "TXT caption",available=True,tags=["shirt"],plain_language=[],
    )])
    page.populate_found(); page.inspect_tabs.setCurrentWidget(page.quick_review_tab)
    settle(app,100)
    if (
        not page.inspect_tabs.isTabVisible(quick_index)
        or page.inspect_tabs.tabText(quick_index)!="Quick Review (1)"
        or page.inline_suggestions.topLevelItemCount()!=1
        or page.summary_action_button.isVisible()
        or page.readiness_details.isVisible()
        or page.readiness_details_toggle.isVisible()
    ):
        raise RuntimeError(
            "Ingest does not restore Quick Review only for an actionable finding."
        )
    screens.append(capture(
        app,window,"1080p_ingest_quick_review_finding",1920,1040,
    ))
    window.close()
    return screens


def capture_dataset_correction(app):
    """Capture conditional maintenance and its shared correction window."""
    global _ACTIVE_VISUAL_WINDOW
    window=TagManagerWindow(); _ACTIVE_VISUAL_WINDOW=window
    window.resize(1920,1040); window.show(); settle(app,100)
    window.navigation.setCurrentRow(5); settle(app,40)
    if hasattr(window.automation_page,"image_facts_tab"):
        raise RuntimeError(
            "Rules & Automation still exposes Dataset's image correction tab."
        )
    from core import IdentityCleanupNotice
    window.navigation.setCurrentRow(0)
    window.dashboard.set_downstream_notice(IdentityCleanupNotice())
    screens=[capture(app,window,"1080p_dashboard_no_tag_updates",1920,1040)]
    window.dashboard.set_downstream_notice(IdentityCleanupNotice(
        active=True,cached_possible_count=42,
    ))
    screens.append(capture(app,window,"1080p_dashboard_pending_tag_updates",1920,1040))
    preview_path=OUTPUT/"dataset-correction-preview.png"
    item=ImageIdentityCorrectionItem(
        preview_path,"synthetic-preview","will_change",
        (
            ImageIdentityCorrectionChange(
                "SDXL Tags","azure eyes","blue eyes","tag_blue_eyes",
                "canonical_spelling",
            ),
            ImageIdentityCorrectionChange(
                "Stable identity","retired_blue_eyes","tag_blue_eyes",
                "tag_blue_eyes","stable_id_redirect",
            ),
        ),
    )
    window.open_dataset_function(
        "dataset.image_facts.update_matching",
        {
            "origin":"tag_encyclopedia",
            "kind":"system_knowledge_identity",
            "stable_ids":("tag_blue_eyes","retired_blue_eyes"),
            "source_names":("azure eyes",),
            "label":"duplicate-tag merge into blue eyes",
        },
    )
    correction=window.dataset_page.image_identity_correction
    correction._matching_preview=ImageIdentityCorrectionPreview(
        10_000,42,[item],current_count=39,
        target_ids=("tag_blue_eyes","retired_blue_eyes"),
        source_names=("azure eyes",),
    )
    correction._matching_by_path={str(preview_path):item}
    correction._matching_selected={str(preview_path)}
    correction._render_matching_preview()
    correction._set_matching_status(
        "Preview checked 42 indexed candidates from 10,000 images: "
        "1 safe correction, 0 unresolved, 0 unavailable or read-only, and "
        "0 failed. Check the exact changes before applying."
    )
    window.dataset_page.render_page()
    settle(app,80)
    if (
        window.dataset_page.workflow_tabs.indexOf(correction)!=-1
        or window.navigation.currentRow()!=0
        or correction.matching_tree.topLevelItemCount()!=1
        or "azure eyes" not in correction.matching_detail.toPlainText()
        or not correction.matching_apply_button.isEnabled()
    ):
        raise RuntimeError(
            "Image Tag maintenance did not preserve Dashboard and its exact preview."
        )
    dialog=window.dataset_page._image_tag_maintenance_dialog
    screens.append(capture(app,dialog,"1080p_image_tag_maintenance",1180,760))
    correction._matching_preview=None
    correction._matching_by_path={}; correction._matching_selected=set()
    correction._render_matching_preview()
    screens.append(capture(app,dialog,"1080p_image_tag_maintenance_empty",1180,760))
    dialog.close()
    window.dashboard.set_downstream_notice(IdentityCleanupNotice(recovery_available=True))
    screens.append(capture(app,window,"1080p_dashboard_tag_recovery",1920,1040))
    window.navigation.setCurrentRow(2)
    screens.append(capture(app,window,"1080p_dataset_without_maintenance_tab",1920,1040))
    window.close()
    return screens


def capture_dataset_compact_layouts(app):
    """Capture wide and narrow Dataset browse/inspect layouts."""
    global _ACTIVE_VISUAL_WINDOW
    window=TagManagerWindow(); apply_theme(app,"dark",False)
    _ACTIVE_VISUAL_WINDOW=window
    window.resize(1920,1040); window.show()
    window.navigation.setCurrentRow(2); settle(app,100)
    paths=[]
    colors=("#205072","#7f5539","#386641","#6d597a","#9d4edd")
    for index in range(30):
        path=OUTPUT/f"dataset-layout-{index:02d}.png"
        pixmap=QPixmap(320,220); pixmap.fill(QColor(colors[index%len(colors)]))
        if not pixmap.save(str(path),"PNG"):
            raise RuntimeError(f"Could not create Dataset layout fixture {path}")
        paths.append(path)
    profile=LibraryProfile.create(
        "Visual Dataset",OUTPUT,LibraryRole.LOCAL_ONLY,
    )
    registry=LibraryProfileRegistry((profile,))
    window.settings.set_library_registry(
        registry,active_library_id=profile.stable_id,
    )
    window.state.dataset.configure(
        registry,preferred_library_id=profile.stable_id,
    )
    manager=window.state.dataset.manager(profile.stable_id)
    manager.root=OUTPUT; manager.images=list(paths)
    window.state.dataset.set_library_availability(profile.stable_id,"current")
    window.dataset_page.set_dataset(window.state.dataset)
    dataset=window.dataset_page
    dataset.stage_tabs.setCurrentIndex(0)
    set_dataset_layout_scope(dataset,paths)
    dataset.render_page(); settle(app,160)
    if (
        dataset.preparation_controls.isHidden()
        or dataset.preparation_controls.action_button.text()
        !="Prepare Unprepared Images (30)"
        or not dataset.projection_filter_group.isHidden()
    ):
        raise RuntimeError(
            "Dataset Unprepared did not lead with preparation while hiding "
            "the Complete-only Training TXT filter."
        )

    def geometry(label,page,minimum_gallery_height):
        dataset.update_responsive_layout()
        settle(app,40)
        excess=page.height()-page.layout().sizeHint().height()
        if (
            dataset.workflow_tabs.height()>dataset.workflow_tabs.maximumHeight()
            or excess>16
            or dataset.gallery_scroll.height()<minimum_gallery_height
            or dataset.next.geometry().bottom()>dataset.browser.rect().bottom()+2
        ):
            raise RuntimeError(
                f"Dataset {label} layout is not compact above the gallery "
                f"(tabs={dataset.workflow_tabs.height()}/{dataset.workflow_tabs.maximumHeight()}, "
                f"page excess={excess}, gallery={dataset.gallery_scroll.height()}, "
                f"pager bottom={dataset.next.geometry().bottom()}, "
                f"browser bottom={dataset.browser.rect().bottom()})."
            )
    screens=[]
    dataset.workflow_tabs.setCurrentWidget(dataset.browse_workflow)
    geometry("Browse library",dataset.browse_workflow,300)
    screens.append(capture(
        app,window,"1080p_dataset_browse_compact_layout",1920,1040,
    ))
    dataset.workflow_tabs.setCurrentWidget(dataset.batch_workflow)
    geometry(
        "Focused review",dataset.batch_workflow,300,
    )
    screens.append(capture(
        app,window,"1080p_dataset_focused_compact_layout",1920,1040,
    ))

    dataset.workflow_tabs.setCurrentWidget(dataset.browse_workflow)
    for label in ("training","generation"):
        window.command_controller._show_dataset_goal(label)
        geometry(label,dataset.browse_workflow,230)
        screens.append(capture(app,window,f"1080p_dataset_{label}_goal",1920,1040))
    dataset.batch_selected={str(paths[0]),str(paths[1])}
    dataset.update_selection_controls()
    screens.append(capture(app,window,"1080p_dataset_generation_selected_scope",1920,1040))
    dataset.batch_selected=set(); dataset.update_selection_controls()
    dataset.workflow_tabs.setCurrentWidget(dataset.batch_workflow)

    from core.concept_groups import ConceptGroupStore,capture_members
    from qt_app.concept_group_dialog import ConceptGroupDialog
    concept_store=ConceptGroupStore(OUTPUT/"synthetic-concepts.json")
    concept=ConceptGroupDialog(window.state.jobs,concept_store,window.state.dataset,selected_paths=paths[:2],parent=window)
    def concept_idle(view):
        deadline=time.monotonic()+10
        while view.has_active_background_work() and time.monotonic()<deadline:
            settle(app,20)
        if view.has_active_background_work(): raise RuntimeError("Concept view did not finish its bounded I/O.")
    concept.show(); concept_idle(concept); concept.begin_create()
    concept.name.setText("Watercolor study — 青")
    concept.description.setPlainText("Synthetic collection for independent training plans.")
    screens.append(capture(app,concept,"1080p_concept_create",1040,760))
    concept.close(); settle(app,30)
    group=concept_store.create("Watercolor study — 青","Synthetic collection for independent training plans.",expected_revision=concept_store.snapshot()[1])
    concept_store.add_members(group["id"],capture_members(paths[:2],window.state.dataset),expected_revision=concept_store.snapshot()[1])
    concept=ConceptGroupDialog(window.state.jobs,concept_store,window.state.dataset,selected_paths=paths[:2],parent=window)
    concept.show(); concept_idle(concept)
    screens.append(capture(app,concept,"1080p_concept_members",1040,760))
    concept.close(); settle(app,30)

    window.set_navigation_mode("compact",persist=False); settle(app,60)
    if (
        window.navigation.isHidden()
        or window.navigation_panel.width()>58
        or window.navigation.width()>50
        or any(
            window.navigation.item(index).icon().isNull()
            or window.navigation.item(index).text()
            for index in range(window.navigation.count())
        )
    ):
        raise RuntimeError("Compact navigation did not retain its icon-only routes.")
    screens.append(capture(
        app,window,"1080p_dataset_compact_icon_navigation",1920,1040,
    ))
    window.set_navigation_mode("hidden",persist=False); settle(app,60)
    if (
        window.navigation.isHidden()
        or window._navigation_mode!="compact"
        or window.navigation_mode_button.isHidden()
    ):
        raise RuntimeError("Legacy Hidden navigation did not recover to Compact Icons.")
    screens.append(capture(
        app,window,"1080p_dataset_legacy_hidden_recovery",1920,1040,
    ))
    window.set_navigation_mode("expanded",persist=False); settle(app,60)

    dataset.current_path=paths[0]
    dataset._set_summary_visible(False,persist=False); settle(app,60)
    if not dataset.inspector.isHidden() or dataset.browser.isHidden():
        raise RuntimeError("Dataset hidden Summary did not preserve the gallery.")
    screens.append(capture(
        app,window,"1080p_dataset_summary_hidden",1920,1040,
    ))
    dataset._set_summary_visible(True,persist=False); settle(app,60)

    window.navigation.setCurrentRow(1); settle(app,80)
    ingest=window.ingest_page
    ingest.current_path=paths[0]
    ingest._set_summary_visible(False,persist=False); settle(app,60)
    if not ingest.review_panel.isHidden() or ingest.gallery_side.isHidden():
        raise RuntimeError("Ingest hidden Summary did not preserve the gallery.")
    screens.append(capture(
        app,window,"1080p_ingest_summary_hidden",1920,1040,
    ))
    window.navigation.setCurrentRow(2); settle(app,60)

    dataset.workflow_tabs.setCurrentWidget(dataset.browse_workflow)
    dataset.current_path=paths[0]
    dataset.image_name.setText(paths[0].name)
    window.resize(900,700); settle(app,100)
    dataset.show_dataset_browser(); settle(app,60)
    if (
        dataset.browser.isHidden() or not dataset.inspector.isHidden()
        or dataset.inspect_current_button.isHidden()
        or dataset.gallery_narrow_row.indexOf(dataset.selection_header)<0
    ):
        raise RuntimeError(
            "Narrow Dataset gallery did not preserve a clear inspector route."
        )
    screens.append(capture(
        app,window,"narrow_dataset_gallery",900,700,
    ))

    dataset.show_current_inspector(); settle(app,60)
    if (
        not dataset.browser.isHidden() or dataset.inspector.isHidden()
        or dataset.inspector_back_button.isHidden()
        or dataset.inspector_actions.text()!="Image Actions"
    ):
        raise RuntimeError(
            "Narrow Dataset inspector did not replace the squeezed split view."
        )
    menu=dataset.inspector_actions.menu()
    menu.popup(dataset.inspector_actions.mapToGlobal(
        QPoint(0,dataset.inspector_actions.height()),
    ))
    settle(app,60)
    screens.append(capture(
        app,window,"narrow_dataset_inspector_actions",900,700,
    ))
    menu.close()

    window.close()
    return screens


def capture_library_move_protection(app):
    """Capture the single exact organization-move confirmation surface."""
    apply_theme(app,"dark",False)
    source_root=OUTPUT/"organization-source"
    destination_root=OUTPUT/"organization-destination"
    source_root.mkdir(); destination_root.mkdir()
    source_profile=LibraryProfile.create(
        "Private Studio",source_root,LibraryRole.LOCAL_ONLY,
    )
    destination_profile=LibraryProfile.create(
        "Team Library",destination_root,LibraryRole.NETWORK_SHARED,
    )
    registry=LibraryProfileRegistry((source_profile,destination_profile))
    destination_dialog=LibraryDestinationDialog(
        registry,source_count=1,naming_policy=LIBRARY_NAMING_KEEP,
    )
    destination_dialog.destination.setCurrentIndex(1)
    destination_dialog.show(); settle(app,80)
    if (
        destination_dialog.storage_details.isVisible()
        or "verified copy" not in destination_dialog.guidance.text()
        or destination_dialog.continue_button.text()!="Review Move…"
    ):
        raise RuntimeError(
            "Named-library chooser lost its concise decision and collapsed details."
        )
    screens=[capture(
        app,destination_dialog,"1080p_choose_named_library",700,320,
    )]
    destination_dialog.close()
    image=source_root/"reviewed-image.png"
    pixmap=QPixmap(480,320); pixmap.fill(QColor("#355070"))
    if not pixmap.save(str(image),"PNG"):
        raise RuntimeError("Could not create organization protection fixture.")
    sidecar=image.with_suffix(".tags.json")
    sidecar.write_text('{"schema_version":7}\n',encoding="utf-8")
    target=destination_root/"general"/image.name
    target_sidecar=target.with_suffix(".tags.json")
    members=(
        TransferMember(image,target,image.stat().st_size,image.stat().st_mtime_ns),
        TransferMember(
            sidecar,target_sidecar,sidecar.stat().st_size,sidecar.stat().st_mtime_ns,
        ),
    )
    transfer=VerifiedTransferPlan(
        image,target.parent,members,"copy_remove","error",
        sum(member.size for member in members),10_000_000,(),
    )
    state=ImageWorkflowState(
        "reviewed","green","Ready / high confidence",
        "No blocking Image Knowledge issue was found.",95,True,
    )
    item=LibraryMovePlanItem(
        image,state,target.parent,.99,("Rating: general",),(),(),None,[],
        source_profile,transfer,
    )
    plan=LibraryMovePlan(
        [item],destination_profile,
        LibraryBoundaryDecision(
            True,True,
            "This exact image family moves from Local Only to Network / Shared.",
        ),
    )
    preview=LibraryMovePreviewDialog(
        plan,source_context="the selected source library",
        include_projection_options=False,
    )
    preview.show(); settle(app,80)
    if (
        preview.boundary_confirmation is None
        or preview.ready_button.isEnabled()
    ):
        raise RuntimeError(
            "Exact organization preview lost its Local Only boundary gate."
        )
    preview.boundary_confirmation.setChecked(True); settle(app,30)
    if not preview.ready_button.isEnabled():
        raise RuntimeError(
            "Exact organization move did not enable after its boundary confirmation."
        )
    screens.append(capture(
        app,preview,"1080p_library_move_exact_plan",1180,840,
    ))
    preview.close()
    return screens


PREPARATION_IMPACT_VIEWS=(
    "1080p_preparation_impact_options", "1080p_preparation_impact_scope",
    "1080p_preparation_impact_review_dark", "narrow_preparation_impact_unavailable",
    "1080p_preparation_impact_stale",
)


def capture_preparation_impact_views(app):
    from types import SimpleNamespace
    from core.background_jobs import BackgroundJobManager
    from core.preparation_policy_impact import PreparationPolicyImpactService
    from qt_app.preparation_controls import PreparationControls
    from qt_app.preparation_impact_dialog import PreparationImpactContext,PreparationImpactDialog
    jobs=BackgroundJobManager()
    paths=tuple(UI_TEST_USER_DATA/"impact-fixture"/f"sample-{i:04}.png" for i in range(250))
    outcomes=("fill_empty","upgrade_prior","already_preferred","needs_review","unavailable")

    class PreferredFixture:
        def preview(self,images,**_kwargs):
            index=int(images[0].stem.split("-")[-1])
            return SimpleNamespace(cancelled=False,items=(SimpleNamespace(
                status=outcomes[index%5],error="",
                detail="Synthetic current evidence: exact attributable output, edited prose, or unavailable source.",
            ),))

    context=PreparationImpactContext(paths,jobs,PreparationPolicyImpactService(PreferredFixture()),lambda:True)
    settings=AppSettings()
    controls=PreparationControls(settings,inline_options=False)
    controls.impact_context_provider=lambda:context
    controls.set_scope(250,button_text="Prepare Selected (250)",description="250 explicitly selected images")
    options,editor=controls.create_options_dialog()
    options.show(); settle(app,60)
    screens=[capture(app,options,PREPARATION_IMPACT_VIEWS[0],900,650)]
    dialog=PreparationImpactDialog(context,editor.options(),parent=options)
    dialog.show()
    deadline=time.monotonic()+15
    while dialog.report is None and time.monotonic()<deadline:
        settle(app,20)
    if dialog.report is None or dialog.rows.topLevelItemCount()!=100:
        raise RuntimeError("Preparation impact did not return its bounded exact scope.")
    screens.append(capture(app,dialog,PREPARATION_IMPACT_VIEWS[1],1000,760))
    apply_theme(app,"dark",True)
    dialog.steps_toggle.click()
    dialog.outcome_filter.setCurrentIndex(dialog.outcome_filter.findData("review")); settle(app,40)
    if dialog.rows.topLevelItemCount()!=50 or len(dialog.report.images)!=250:
        raise RuntimeError("Impact filtering changed the frozen scope or lost exact outcomes.")
    screens.append(capture(app,dialog,PREPARATION_IMPACT_VIEWS[2],1000,760))
    dialog.steps_toggle.click()
    dialog.outcome_filter.setCurrentIndex(dialog.outcome_filter.findData("unavailable")); settle(app,40)
    screens.append(capture(app,dialog,PREPARATION_IMPACT_VIEWS[3],780,700))
    dialog._failed("The scope or configuration changed. This result was discarded.")
    screens.append(capture(app,dialog,PREPARATION_IMPACT_VIEWS[4],900,650))
    dialog.reject(); options.reject(); controls.close()
    jobs.shutdown(wait=True)
    return screens


def capture_training_scope_summary_views(app):
    """Capture exact training-scope choice and bounded Image Knowledge detail."""
    profiles=ExportProfileStore(
        UI_TEST_USER_DATA/"training-scope-summary-visual"/"profiles.json"
    )
    scope_dialog=TrainingCandidateGoalDialog(
        2,profiles,"explicit",
        current_profile_id="collectigen.sdxl.tags-only",
        scope_choices=(
            TrainingScopeChoice(
                TrainingScopeKind.SELECTED,2,
                "Use only the images explicitly selected on the current Dataset page.",
            ),
            TrainingScopeChoice(
                TrainingScopeKind.MATCHING,384,
                "Use the complete current search and filter result across every page.",
            ),
        ),
    )
    scope_dialog.goal_kind.setCurrentIndex(
        scope_dialog.goal_kind.findData("character")
    )
    scope_dialog.goal_text.setText(
        "Teach Example Hero's identity across varied settings and outfits"
    )
    scope_dialog.target_version.setText("1.0")
    scope_dialog.base_model_id.setText("model-registry:example-sdxl-base")
    scope_dialog.show(); settle(app,80)
    if (
        scope_dialog.selected_scope_kind()!=TrainingScopeKind.SELECTED
        or "Freeze exactly 2 selected images" not in scope_dialog.scope_detail.text()
        or not scope_dialog.continue_button.isEnabled()
    ):
        raise RuntimeError(
            "Training goal setup lost its exact selected-image scope."
        )
    screens=[capture(
        app,scope_dialog,"1080p_training_candidate_goal_selected_scope",720,600,
    )]
    matching_index=scope_dialog.scope_choice.findData(TrainingScopeKind.MATCHING)
    scope_dialog.scope_choice.setCurrentIndex(matching_index)
    settle(app,60)
    if (
        scope_dialog.selected_scope_kind()!=TrainingScopeKind.MATCHING
        or "Freeze exactly 384 matching images across all pages" not in scope_dialog.scope_detail.text()
        or not scope_dialog.continue_button.isEnabled()
    ):
        raise RuntimeError(
            "Training goal setup lost its exact all-pages matching scope."
        )
    screens.append(capture(
        app,scope_dialog,"narrow_training_candidate_goal_matching_scope",520,600,
    ))
    scope_dialog.close()

    summary=ImageKnowledgeSummaryWidget()
    summary.setWindowTitle("Image Knowledge Summary")
    summary.set_summary(
        image_key="synthetic:example-hero",
        status=(
            "Image Knowledge is available. Review the confirmed facts and exact "
            "source evidence before choosing Edit Image Data."
        ),
        tags=tuple(f"synthetic confirmed fact {index:03d}" for index in range(1,301)),
        descriptions=(
            "Example Hero stands beneath a long row of studio lights while the "
            "background, clothing, pose, and camera angle remain explicitly described.",
            "A second confirmed description records the outdoor setting, blue coat, "
            "full-body framing, soft evening light, and visible environmental context.",
            "A third deliberately long description verifies that compact presentation "
            "does not replace, truncate, or silently discard confirmed Image Knowledge.",
        ),
        characters=("Example Hero","Example Hero — blue coat"),
        source_overview=(
            "Available in the synthetic visual-test library; exact source evidence "
            "remains read-only in this summary."
        ),
        source_details=(
            "Library identity: visual-library/example-hero.png",
            "Evidence kind: synthetic visual-test fixture",
            "Generator record: available for inspection",
            "Metadata fields: retained without interpretation",
            "Training TXT: separate projection, unchanged",
        ),
        issues=(
            "One example fact still needs user review.",
            "Source details are informational and do not grant permission.",
        ),
    )
    summary.show(); settle(app,80)
    if (
        summary.tags_group.title()!="Confirmed Tags (300)"
        or not summary.tags_disclosure.isVisible()
        or not summary.descriptions_disclosure.isVisible()
        or not summary.source_details_button.isVisible()
        or summary.tags_expanded.isVisible()
        or summary.descriptions_expanded.isVisible()
        or summary.source_details_text.isVisible()
    ):
        raise RuntimeError(
            "Compact Image Knowledge summary lost its bounded disclosures."
        )
    screens.append(capture(
        app,summary,"narrow_image_knowledge_summary_compact",700,600,
    ))
    for button in (
        summary.tags_disclosure,summary.descriptions_disclosure,
        summary.source_details_button,
    ):
        button.setFocus()
        QTest.keyClick(button,Qt.Key_Space)
        settle(app,30)
    if (
        not summary.tags_expanded.isVisible()
        or not summary.descriptions_expanded.isVisible()
        or not summary.source_details_text.isVisible()
        or "synthetic confirmed fact 300" not in summary.tags_expanded.toPlainText()
        or "Training TXT: separate projection" not in summary.source_details_text.toPlainText()
    ):
        raise RuntimeError(
            "Keyboard disclosure lost complete Image Knowledge or source detail."
        )
    screens.append(capture(
        app,summary,"narrow_image_knowledge_summary_expanded",700,600,
    ))
    summary.close()
    return screens


def capture_training_duplicate_evidence(app,dialog,root):
    from dataclasses import replace
    from core.duplicate_finder import DuplicateIndex,DuplicateScope,duplicate_scope_item
    from core.training_duplicate_evidence import build_training_duplicate_evidence
    plan=dialog.plan; view=dialog.similarity_view
    dialog.tabs.setCurrentWidget(view); settle(app,60)
    screens=[capture(app,dialog,"1080p_training_similarity_unavailable",1320,850)]
    items=tuple(duplicate_scope_item(candidate.image,source_id="visual-library",
                                    source_root=root/"library",source_label="Synthetic training")
                for candidate in plan.candidates)
    index=DuplicateIndex(root/"duplicate-fingerprints.sqlite3")
    scope=DuplicateScope("training-visual","Synthetic training",items)
    index.scan(scope)
    identities={candidate.stable_id:item.identity for candidate,item in zip(plan.candidates,items)}
    def snapshot():
        return build_training_duplicate_evidence(plan.candidates,index_path=index.path,
                                                 identity_by_stable_id=identities,decision_keys=frozenset())
    evidence=snapshot()
    if evidence.covered_count!=2 or not evidence.relations:
        raise RuntimeError("Synthetic training similarity cache did not cover its two images.")
    view.set_plan(replace(plan,analysis=replace(plan.analysis,duplicate_evidence=evidence)))
    view.tree.setCurrentItem(view.tree.topLevelItem(0)); settle(app,60)
    screens.append(capture(app,dialog,"1080p_training_similarity_cached",1320,850))
    index.clear(); index.scan(DuplicateScope(scope.id,scope.label,items[:1]))
    partial=snapshot()
    if partial.covered_count!=1 or partial.missing_count!=1:
        raise RuntimeError("Synthetic training cache gap was hidden.")
    view.set_plan(replace(plan,analysis=replace(plan.analysis,duplicate_evidence=partial)))
    screens.append(capture(app,dialog,"narrow_training_similarity_partial",900,700))
    view.set_plan(plan); dialog.resize(1320,850)
    screens.extend(capture_duplicate_finder(app,training_only=True))
    dialog.show(); settle(app,60)
    return screens


def capture_training_candidate_plan(app):
    """Capture the read-only TRN-01 goal and selected-candidate plan."""
    apply_theme(app,"dark",False)
    from PIL import Image
    root=UI_TEST_USER_DATA/"training-candidate-visual"
    library=root/"library"; library.mkdir(parents=True,exist_ok=True)
    first=library/"hero_portrait.png"
    second=library/"hero_outdoors.png"
    Image.new("RGB",(1024,1024),(38,62,104)).save(first)
    Image.new("RGBA",(768,1152),(84,42,96,220)).save(second)
    for path,tags in (
        (first,("example hero","solo","portrait")),
        (second,("example hero","solo","outdoors")),
    ):
        record=ImageRecord(path)
        record.annotation.sdxl_tags=list(tags)
        if path==first:
            reported=lambda value:{
                "status":"reported","value":value,
                "evidence_source":"User-reviewed source record",
            }
            record.annotation.source["training_permission_evidence"]={
                "schema_version":1,
                "creator":reported("Example Creator"),
                "source":reported("https://example.invalid/art/hero-portrait"),
                "license":reported("Example research-use license"),
                "consent_or_use_restrictions":reported(
                    "Use only for this private training plan"
                ),
                "real_person_or_privacy":{
                    "status":"unknown","value":"","evidence_source":"",
                },
            }
        record.modified=True
        record.save_sidecar(force=True)
    profiles=ExportProfileStore(root/"profiles.json")
    goal_dialog=TrainingCandidateGoalDialog(
        2,profiles,"explicit",
        current_profile_id="collectigen.sdxl.tags-only",
    )
    goal_dialog.goal_kind.setCurrentIndex(
        goal_dialog.goal_kind.findData("character")
    )
    goal_dialog.goal_text.setText(
        "Teach Example Hero's identity across varied settings and outfits"
    )
    goal_dialog.target_version.setText("1.0")
    goal_dialog.base_model_id.setText("model-registry:example-sdxl-base")
    goal_dialog.show(); settle(app,80)
    if (
        not goal_dialog.continue_button.isEnabled()
        or "This creates an in-memory planning preview only"
        not in " ".join(
            label.text() for label in goal_dialog.findChildren(QLabel)
        )
    ):
        raise RuntimeError(
            "Training goal setup lost its required goal or no-write boundary."
        )
    screens=[capture(
        app,goal_dialog,"1080p_training_candidate_goal",720,600,
    )]
    goal_dialog.customize_button.click(); settle(app,80)
    if not goal_dialog.customize_panel.isVisible():
        raise RuntimeError("Training goal customization did not open")
    screens.append(capture(
        app,goal_dialog,"1080p_training_candidate_goal_customized",720,600,
    ))
    profile=goal_dialog.selected_profile()
    goal=goal_dialog.training_goal()
    goal_dialog.close()
    screens.extend(capture_training_scope_summary_views(app))
    plan=TrainingCandidateSelectionService(
        TagDatabase(root/"tags.json")
    ).plan(
        (first,second),goal,profile,
        identities={
            first:LibraryImageIdentity("visual-library","hero_portrait.png"),
            second:LibraryImageIdentity("visual-library","hero_outdoors.png"),
        },
        source_label="Explicit Dataset selection",
    )
    draft_store=TrainingPlanDraftStore(root/"training-drafts.json")
    plan_dialog=TrainingCandidatePlanDialog(plan,draft_store=draft_store,can_fix=True)
    first_id=plan.candidates[0].stable_id
    plan_dialog._overrides[first_id]=CandidateOverride(
        "include","Keep this distinct portrait as a validation example.",
        "validation",
    )
    plan_dialog._apply_overrides(first_id)
    plan_dialog.show(); settle(app,100)
    if (
        plan_dialog.tree.topLevelItemCount()!=2
        or plan_dialog.show_more_candidates.isEnabled()
    ):
        raise RuntimeError(
            "Training candidate preview lost its exact bounded selection."
        )
    first_candidate=plan_dialog.tree.topLevelItem(0)
    first_candidate.setExpanded(True)
    for index in range(first_candidate.childCount()):
        first_candidate.child(index).setExpanded(True)
    settle(app,60)
    screens.append(capture(
        app,plan_dialog,"1080p_training_candidate_plan",1320,850,
    ))
    plan_dialog._focus_candidate(first_id)
    plan_dialog.tabs.setCurrentWidget(plan_dialog.caption_review)
    settle(app,60)
    if plan_dialog.caption_review._candidate.stable_id!=first_id:
        raise RuntimeError("Caption Review lost the exact selected candidate.")
    screens.append(capture(
        app,plan_dialog,"1080p_training_caption_review",1080,800,
    ))
    plan_dialog.caption_review.context_button.setChecked(True)
    screens.append(capture(
        app,plan_dialog,"1080p_training_caption_review_context",1320,900,
    ))
    original_plan=plan_dialog.plan
    long_candidate=replace(original_plan.candidates[0],caption="青い帽子, café, "+"界"*12_000,
        projection_decisions=tuple({
            "source_value":"shirt" if index%2 else "blue striped shirt",
            "source":f"Character {index%2+1}","owner_scope":f"character:{index%2+1}",
            "action":"omitted" if index%2 else "emitted","output":"blue striped shirt",
            "reason":"Named projection only; full confirmed facts stay available for other goals.",
            "relationship_path":["blue striped shirt","shirt"],
        } for index in range(120)))
    plan_dialog.adopt_refreshed_plan(replace(original_plan,candidates=(long_candidate,*original_plan.candidates[1:])),first_id)
    plan_dialog.caption_review.context_button.setChecked(False)
    plan_dialog.caption_review.fact_page.setValue(3)
    plan_dialog.caption_review.caption.page.setValue(3)
    screens.append(capture(
        app,plan_dialog,"narrow_training_caption_review_paged",1000,800,
    ))
    if (plan_dialog.caption_review.tree.topLevelItemCount()!=20
            or len(plan_dialog.caption_review.caption.text.toPlainText())>4096):
        raise RuntimeError("Caption Review exceeded its bounded text or fact page.")
    plan_dialog.require_evidence_refresh("Synthetic source change; refresh the frozen plan before continuing.")
    screens.append(capture(
        app,plan_dialog,"1080p_training_caption_review_held",1080,800,
    ))
    if plan_dialog.caption_review._candidate is not None or plan_dialog.caption_review.caption._text:
        raise RuntimeError("Caption Review retained stale image text.")
    plan_dialog.adopt_refreshed_plan(original_plan,first_id)
    plan_dialog.details_button.click()
    screens.extend(capture_training_duplicate_evidence(app,plan_dialog,root))
    plan_dialog.tabs.setCurrentIndex(0)
    plan_dialog.require_evidence_refresh("Changed image evidence needs refresh before preparing a package.")
    plan_dialog.set_review_busy(True,"Refreshing 1 changed image; keeping the frozen draft and your decisions…")
    screens.append(capture(
        app,plan_dialog,"1080p_training_candidate_refreshing",1320,850,
    ))
    plan_dialog.set_review_busy(False)
    plan_dialog.require_evidence_refresh(
        "Refresh cancelled. Saved image corrections remain saved; the previous plan is retained. Choose Refresh Evidence to retry."
    )
    screens.append(capture(
        app,plan_dialog,"1080p_training_candidate_refresh_retry",1320,850,
    ))
    plan_dialog.adopt_refreshed_plan(plan_dialog.plan,first_id)
    plan_dialog.tabs.setCurrentIndex(
        next(
            index for index in range(plan_dialog.tabs.count())
            if plan_dialog.tabs.tabText(index)=="Dataset Evidence"
        )
    )
    settle(app,60)
    if (
        plan_dialog.dataset_evidence.topLevelItemCount()<4
        or "collectigen.grouped-hash" not in plan_dialog.split_rule_detail.text()
    ):
        raise RuntimeError(
            "Training dataset evidence lost its named findings or split rule."
        )
    screens.append(capture(
        app,plan_dialog,"1080p_training_candidate_dataset_evidence",1320,850,
    ))
    plan_dialog.tabs.setCurrentIndex(
        next(
            index for index in range(plan_dialog.tabs.count())
            if plan_dialog.tabs.tabText(index)=="Source && Permission"
        )
    )
    settle(app,60)
    if (
        plan_dialog.permission_evidence.topLevelItemCount()!=5
        or "future package permission gate remains on hold"
        not in plan_dialog.permission_summary.text()
    ):
        raise RuntimeError(
            "Training source and permission review lost its evidence or hold state."
        )
    screens.append(capture(
        app,plan_dialog,"1080p_training_candidate_permission_evidence",1320,850,
    ))
    plan_dialog.tabs.setCurrentIndex(
        next(
            index for index in range(plan_dialog.tabs.count())
            if plan_dialog.tabs.tabText(index)=="Training Setup"
        )
    )
    settle(app,60)
    if (
        plan_dialog.training_setup.topLevelItemCount()<8
        or "manual package adapter" not in plan_dialog.training_setup_summary.text().casefold()
    ):
        raise RuntimeError(
            "Training setup lost its scoped defaults or compatibility cautions."
        )
    screens.append(capture(
        app,plan_dialog,"1080p_training_candidate_setup",1320,850,
    ))
    from core.background_jobs import BackgroundJobManager
    from core.model_resource_registry import ModelResourceRegistry
    from qt_app.model_resource_dialog import ModelResourceDialog
    model_registry=ModelResourceRegistry(root/"model-resources.json")
    model_jobs=BackgroundJobManager()
    configuration_dialog=TrainingConfigurationDialog(
        plan_dialog.plan,resource_registry=model_registry,jobs=model_jobs,
    )
    configuration_dialog.repeats.setValue(3)
    configuration_dialog.override_reason.setPlainText(
        "Increase exposure for this deliberately reviewed small character dataset."
    )
    configuration_dialog.show(); settle(app,60)
    if not configuration_dialog.save_button.isEnabled():
        raise RuntimeError(
            "Training configuration remained blocked after a valid override reason."
        )
    screens.append(capture(
        app,configuration_dialog,"1080p_training_candidate_configuration",800,700,
    ))
    model_dialog=ModelResourceDialog(model_registry,model_jobs,"SDXL",configuration_dialog)
    def finish_model_work():
        deadline=time.monotonic()+10
        settle(app,30)
        while model_dialog._task is not None and time.monotonic()<deadline:
            settle(app,20)
        if model_dialog._task is not None:
            raise RuntimeError("Synthetic model registry work did not finish.")
    try:
        model_dialog.show(); finish_model_work()
        screens.append(capture(app,model_dialog,"1080p_model_resources_empty",820,610))
        model_path=root/"synthetic_base.safetensors"
        header=json.dumps({"weight":{"dtype":"F32","shape":[1],"data_offsets":[0,4]}}).encode("utf-8")
        model_path.write_bytes(len(header).to_bytes(8,"little")+header+b"1234")
        model_dialog.inspect_path(model_path); finish_model_work()
        if model_dialog._inspection is None or model_registry.path.exists():
            raise RuntimeError("Synthetic model preview was unavailable or wrote the registry.")
        screens.append(capture(app,model_dialog,"1080p_model_resource_inspected",820,610))
        model_dialog.use_button.click(); finish_model_work()
        if not model_dialog.selected_resource_id.startswith("sha256:"):
            raise RuntimeError("Synthetic model registration did not return an exact identity.")
        configuration_dialog.base_model_id.setText(model_dialog.selected_resource_id)
        configuration_dialog.base_model_id.setCursorPosition(0)
        screens.append(capture(app,configuration_dialog,"1080p_training_configuration_model_identity",800,700))
        model_dialog=ModelResourceDialog(model_registry,model_jobs,"SDXL",configuration_dialog)
        model_dialog.show(); finish_model_work()
        model_dialog.models.setCurrentItem(model_dialog.models.topLevelItem(0))
        screens.append(capture(app,model_dialog,"1080p_model_resources_registered",820,610))
        model_path.write_bytes(b"synthetic changed model")
        model_dialog.use_button.click(); finish_model_work()
        if model_dialog.selected_resource_id or model_dialog.use_button.isEnabled():
            raise RuntimeError("Changed synthetic model was not held.")
        screens.append(capture(app,model_dialog,"1080p_model_resource_changed",820,610))
    finally:
        model_dialog.reject()
        model_jobs.shutdown()
        settle(app,30)
    configuration_dialog.tabs.setCurrentIndex(1); settle(app,60)
    screens.append(capture(
        app,configuration_dialog,"1080p_training_candidate_configuration_advanced",800,700,
    ))
    configuration_dialog.close()
    permission_dialog=TrainingPermissionDispositionDialog(plan_dialog.plan)
    permission_dialog.status.setCurrentIndex(
        permission_dialog.status.findData("proceed")
    )
    permission_dialog.reason.setText(
        "Reviewed the reported evidence and remaining unknown fields for this exact "
        "private training plan."
    )
    permission_dialog.unknown_acknowledgement.setChecked(True)
    permission_dialog.show(); settle(app,60)
    if not permission_dialog.save_button.isEnabled():
        raise RuntimeError(
            "Training permission disposition did not enable after explicit review."
        )
    screens.append(capture(
        app,permission_dialog,"1080p_training_candidate_permission_disposition",
        720,500,
    ))
    permission_dialog.close()
    override_dialog=TrainingCandidateOverrideDialog(
        plan_dialog.plan.candidates[1]
    )
    override_dialog.decision.setCurrentIndex(
        override_dialog.decision.findData("exclude")
    )
    override_dialog.reason.setText(
        "Exclude this example because the translucent source needs a deliberate "
        "alpha conversion decision before packaging."
    )
    override_dialog.show(); settle(app,60)
    screens.append(capture(
        app,override_dialog,"1080p_training_candidate_override",650,420,
    ))
    override_dialog.close()
    draft_store.save_plan(plan_dialog.plan,"Example Hero training draft")
    draft_picker=TrainingPlanDraftPickerDialog(draft_store.all_drafts())
    draft_picker.show(); settle(app,60)
    screens.append(capture(
        app,draft_picker,"1080p_training_candidate_draft_picker",680,330,
    ))
    draft_picker.close()
    plan_dialog.close()
    package_parent=root/"training-package-exports"; package_parent.mkdir()
    destination_dialog=TrainingPackageDestinationDialog(
        "Example Hero LoRA",initial_parent=package_parent,
    )
    destination_dialog.show(); settle(app,60)
    if not destination_dialog.preview_button.isEnabled():
        raise RuntimeError(
            "Training package destination did not expose its safe new-folder preview."
        )
    screens.append(capture(
        app,destination_dialog,"1080p_training_package_destination",820,500,
    ))
    destination=destination_dialog.destination
    destination_dialog.close()
    ready_plan=TrainingCandidateSelectionService.apply_permission_disposition(
        plan_dialog.plan,TrainingPermissionDisposition(
            "proceed",
            "Reviewed the reported evidence and remaining unknown fields for this "
            "exact private training plan.",
            True,
        ),
    )
    package_service=TrainingPackageService(TagDatabase(root/"tags.json"))
    package_plan=package_service.preview(ready_plan,destination)
    package_dialog=TrainingPackagePlanDialog(package_plan)
    package_dialog.show(); settle(app,80)
    if (
        not package_dialog.build_button.isEnabled()
        or package_dialog.tree.topLevelItemCount()<7
    ):
        raise RuntimeError(
            "Training package preview lost its exact artifacts or ready gate."
        )
    screens.append(capture(
        app,package_dialog,"1080p_training_package_exact_preview",1320,850,
    ))
    package_dialog.tabs.setCurrentIndex(1); settle(app,60)
    if '"kind": "collectigen_training_package_preview"' not in (
        package_dialog.manifest_preview.toPlainText()
    ):
        raise RuntimeError("Training package lost its source-neutral JSON preview.")
    screens.append(capture(
        app,package_dialog,"1080p_training_package_source_neutral_preview",
        1320,850,
    ))
    package_dialog.close()
    package_result=package_service.apply(
        package_plan,package_plan.decision.execution(),
    )
    if not package_result.verification or not package_result.verification.valid:
        raise RuntimeError(
            "The synthetic training package did not pass its full read-back gate."
        )
    result_dialog=TrainingPackageResultDialog(package_result)
    result_dialog.show(); settle(app,60)
    screens.append(capture(
        app,result_dialog,"1080p_training_package_verified_result",880,620,
    ))
    result_dialog.close()
    from qt_app.training_adapter_preview_dialog import TrainingAdapterPreviewDialog
    adapter_jobs=BackgroundJobManager()
    adapter_dialog=TrainingAdapterPreviewDialog(package_result.verification,model_registry,adapter_jobs)
    def finish_adapter_work():
        deadline=time.monotonic()+20
        settle(app,30)
        while adapter_dialog._task is not None and time.monotonic()<deadline:
            settle(app,20)
        if adapter_dialog._task is not None:
            raise RuntimeError("Synthetic trainer preview did not finish.")
    try:
        adapter_dialog.show(); finish_adapter_work()
        if adapter_dialog.preview is None or adapter_dialog.preview.execution_ready:
            raise RuntimeError("Trainer preview was unavailable or incorrectly executable.")
        screens.append(capture(app,adapter_dialog,"1080p_trainer_preview_readiness",1080,790))
        adapter_dialog.tabs.setCurrentIndex(1)
        screens.append(capture(app,adapter_dialog,"1080p_trainer_preview_recipe",1080,790))
        adapter_dialog.tabs.setCurrentIndex(2)
        adapter_dialog.images.setCurrentItem(adapter_dialog.images.topLevelItem(0))
        screens.append(capture(app,adapter_dialog,"1080p_trainer_preview_captions",1080,790))
        adapter_dialog.tabs.setCurrentIndex(3)
        adapter_dialog.setting_search.setText("max_tokens")
        adapter_dialog.settings.setCurrentItem(adapter_dialog.settings.topLevelItem(0))
        screens.append(capture(app,adapter_dialog,"1080p_trainer_preview_differences",1080,790))
        adapter_dialog.tabs.setCurrentIndex(4)
        screens.append(capture(app,adapter_dialog,"1080p_trainer_preview_configuration",1080,790))
        adapter_dialog.rank.setValue(64)
        if adapter_dialog.preview is not None or adapter_dialog.proposal_text._text:
            raise RuntimeError("Changed recipe retained a stale trainer proposal.")
        screens.append(capture(app,adapter_dialog,"1080p_trainer_preview_changed_recipe",1080,790))
        adapter_dialog.reject()
        adapter_dialog=TrainingAdapterPreviewDialog(
            replace(package_result.verification,package_fingerprint="f"*64),model_registry,adapter_jobs,
        )
        adapter_dialog.show(); finish_adapter_work()
        if adapter_dialog.preview is not None or "failed verification" not in adapter_dialog.status.text():
            raise RuntimeError("Stale package identity was not held by trainer preview.")
        screens.append(capture(app,adapter_dialog,"1080p_trainer_preview_stale_package",1080,790))
    finally:
        adapter_dialog.reject(); adapter_jobs.shutdown(); settle(app,30)
    recovery_result=replace(
        package_result,status="recovery_required",
        recovery_receipt=package_parent/(
            ".Example-Hero-LoRA-training-package.collectigen-"
            +"a"*32+".recovery.json"
        ),
        issues=(
            "The commit-ready stage remains held until its live candidate plan is rechecked.",
        ),
    )
    recovery_dialog=TrainingPackageResultDialog(recovery_result)
    recovery_dialog.show(); settle(app,60)
    if not recovery_dialog.recover_button.isVisible():
        raise RuntimeError("Training package recovery lost its explicit action.")
    screens.append(capture(
        app,recovery_dialog,"1080p_training_package_recovery_attention",880,620,
    ))
    recovery_dialog.close()
    comparison=package_service.compare(
        package_result.destination,package_result.destination,
    )
    comparison_dialog=TrainingPackageComparisonDialog(comparison)
    comparison_dialog.show(); settle(app,60)
    screens.append(capture(
        app,comparison_dialog,"1080p_training_package_comparison",880,560,
    ))
    comparison_dialog.close()
    return screens


def capture_training_caption_projection_states(
    app,window,projection,preview_path,
):
    """Capture the shared Dataset diagnostic state matrix once."""
    dataset=window.dataset_page
    projection.status.setText(
        "Preview complete • 1 image has automatic rule effects • 0 images could not be read."
    )
    settle(app,60)
    if (
        not dataset.isVisible()
        or dataset.workflow_tabs.currentWidget() is not projection
        or projection.results.topLevelItemCount()!=1
        or "Complete confirmed Image Knowledge" not in projection.detail.toPlainText()
        or "Automatic-rule projection" not in projection.detail.toPlainText()
        or not projection.export_button.isEnabled()
    ):
        raise RuntimeError(
            "Dataset did not expose the frozen automatic-rule diagnostic and exact-export handoff."
        )
    screens=[capture(
        app,window,"1080p_dataset_caption_rule_effects",1920,1040,
    )]

    projection._set_busy(
        True,"Checking automatic caption rules in the background…",
    )
    projection._progress_changed(4_218,10_000,"synthetic-image.png")
    settle(app,40)
    if not projection.cancel_button.isVisible():
        raise RuntimeError("Dataset caption-rule preview lost safe cancellation.")
    screens.append(capture(
        app,window,"1080p_dataset_caption_rule_effects_running",1920,1040,
    ))
    projection._set_busy(False)

    window.content_safety._latest[str(preview_path)]="explicit"
    window.content_safety._basis[str(preview_path)]=(
        "Synthetic completed rating for live-preview publication coverage"
    )
    window.content_safety._pending_validation.discard(str(preview_path))
    window._refresh_protected_previews(
        (preview_path,),preserve_temporary_reveal=True,
    )
    settle(app,40)
    if (
        projection.protected_preview.rating!="explicit"
        or projection.protected_preview.checking
        or not projection.protected_preview.protection_status.text().endswith(
            "Explicit"
        )
    ):
        raise RuntimeError(
            "Dataset did not publish the completed content rating to its open preview."
        )
    if not projection.preview_caption.text().endswith("Sensitivity: Explicit"):
        raise RuntimeError(
            "Dataset caption diagnostic did not publish its completed sensitivity label."
        )
    screens.append(capture(
        app,window,"1080p_dataset_caption_rule_effects_resolved",1920,1040,
    ))

    projection._impacts=[RuleImpact(
        preview_path,["1girl","long hair"],
        ["1girl","long hair","short hair"],
        ["Merge: hair details"],1.0,
        warnings=["Conflicting hair lengths on one character"],
    )]
    projection._render(); settle(app,40)
    conflict_item=projection.results.topLevelItem(0)
    if conflict_item is None or "Conflict review" not in conflict_item.text(2):
        raise RuntimeError(
            "Dataset did not visibly flag a newly introduced caption-rule conflict."
        )
    screens.append(capture(
        app,window,"1080p_dataset_caption_rule_effects_conflict",1920,1040,
    ))
    projection.open_scope(
        (preview_path,),label="exact source-correction handoff",
        focus={
            "image":str(preview_path),"value":"long hair",
            "excluded":False,"available":True,"contextual":False,
            "detail":(
                "Keep the confirmed fact and omit it from future training "
                "projections for this image. Existing TXT and Metadata remain unchanged."
            ),
        },
    )
    settle(app,40)
    if (
        projection.focus_group.isHidden()
        or projection.focus_action.text()!="Omit from Future Training"
        or not projection.focus_action.isEnabled()
    ):
        raise RuntimeError(
            "Dataset did not expose the exact reversible training decision."
        )
    screens.append(capture(
        app,window,"1080p_dataset_exact_training_exclusion",1920,1040,
    ))
    dataset._return_from_training_projection()
    if dataset.workflow_tabs.currentWidget() is projection:
        raise RuntimeError(
            "Dataset caption diagnostic did not return to its preserved workflow."
        )
    return screens


def capture_training_caption_projection(app):
    """Capture Dataset training projection and compact inspector states."""
    global _ACTIVE_VISUAL_WINDOW
    apply_theme(app,"dark",False)
    window=TagManagerWindow(); _ACTIVE_VISUAL_WINDOW=window
    window.resize(1920,1040); window.show(); settle(app,100)
    window.navigation.setCurrentRow(5); settle(app,40)
    automation=window.automation_page
    automation_actions={
        button.text() for button in automation.findChildren(QAbstractButton)
    }
    if (
        hasattr(automation,"preview_tab")
        or "Preview Training Projection" in automation_actions
        or "Apply Changes…" in automation_actions
    ):
        raise RuntimeError(
            "Rules & Automation still exposes the retired caption-projection job."
        )

    window.navigation.setCurrentRow(2); settle(app,40)
    dataset=window.dataset_page
    preview_path=OUTPUT/"training-caption-projection-preview.png"
    pixmap=QPixmap(960,640); pixmap.fill(QColor("#425e78"))
    pixmap.save(str(preview_path))
    preview_record=ImageRecord(preview_path)
    preview_record.annotation.sdxl_tags=[
        "general","1girl","solo","long hair","blue eyes","smile",
        "looking at viewer","standing","outdoors","day","shirt","blue shirt",
    ]
    preview_record.annotation.global_tags={
        "rating":["general"],"subject_count":["1girl","solo"],
    }
    preview_record.annotation.plain_language=[
        "A woman with long hair smiles outdoors during the day.",
    ]
    preview_record.annotation.review_status="reviewed"
    preview_record.modified=True; preview_record.save(export_txt=False,force=True)
    projection=dataset.training_caption_projection
    origin=dataset.workflow_tabs.currentWidget()
    if not projection.open_scope(
        (preview_path,),label="one explicitly selected Dataset image",
    ):
        raise RuntimeError("Dataset refused a frozen training-caption scope.")
    dataset._training_projection_return_widget=origin
    dataset.workflow_tabs.setCurrentWidget(projection)
    dataset.render_page()
    projection._impacts=[RuleImpact(
        preview_path,
        ["general","shirt","blue shirt","standing"],
        ["general","blue shirt","standing"],
        ["Merge: shirt + blue shirt → blue shirt"],
        .98,
    )]
    projection._preview_run=True
    projection.family_filter.clear()
    projection.family_filter.addItem("All rule families","")
    projection.family_filter.addItem("Merge","Merge")
    projection._render()
    screens=capture_training_caption_projection_states(
        app,window,projection,preview_path,
    )
    dataset._invalidate_inspection_cache(preview_path)
    dataset.current_path=preview_path; dataset.current_record=preview_record
    dataset.inspector.show(); dataset.image_name.setText(preview_path.name)
    dataset._inspection_generation+=1
    dataset._populate_training_details(preview_record)
    wait_for_dataset_inspection(
        app,dataset,str(preview_path),"Dataset compact Training inspector",
    )
    dataset.tabs.setCurrentWidget(dataset.training_preview); settle(app,60)
    if (
        dataset.training_preview.summary_card.isHidden()
        or dataset.training_preview.decisions_toggle.isHidden()
        or not dataset.training_preview.decisions.isHidden()
        or "emitted" not in dataset.training_preview.counts.text()
        or not dataset.training_preview.health.text().startswith(
            "Training Export Health:"
        )
    ):
        raise RuntimeError(
            "Dataset Training inspector did not default to its compact summary."
        )
    screens.append(capture(
        app,window,"1080p_dataset_training_inspector",1920,1040,
    ))
    dataset.training_preview.decisions_toggle.click(); settle(app,30)
    if (
        dataset.training_preview.decisions.isHidden()
        or "EMITTED" not in dataset.training_preview.decisions.toPlainText()
    ):
        raise RuntimeError(
            "Dataset Training inspector disclosure did not retain the exact audit."
        )
    screens.append(capture(
        app,window,"1080p_dataset_training_inspector_decisions",1920,1040,
    ))
    window.close()
    return screens


def capture_source_correction(app):
    """Capture paired, description, and managed-Metadata correction states."""

    image=OUTPUT/"source-correction-preview.png"
    pixmap=QPixmap(960,640); pixmap.fill(QColor("#425e78"))
    pixmap.save(str(image))
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["red hair","blue eyes","solo"]
    record.annotation.plain_language=[
        "A person stands outdoors beneath evening light."
    ]
    record.annotation.source["raw_training_txt"]={
        "verbatim":"red hair, blue eyes, solo",
    }
    record.modified=True; record.save_sidecar(force=True)
    image.with_suffix(".txt").write_text(
        "red hair, blue eyes, solo",encoding="utf-8",
    )
    plan=SourceCorrectionService().plan_txt_tag_removal(
        image,"red hair",write_decision=ExternalWriteDecision.from_values(
            backup_enabled=True,backup_directory=OUTPUT/"protected-backups",
        ),
    )
    preview=SourceCorrectionPlanDialog(plan)
    preview.show(); settle(app,50)
    if not preview.paired_button.isEnabled():
        raise RuntimeError("Protected paired source correction is not available.")
    screens=[capture(
        app,preview,"1080p_source_correction_paired_preview",900,760,
    )]
    preview.close()
    result=SourceCorrectionResult(
        "complete",plan.paired_detail,plan.source_path,
        recovery_manifest=OUTPUT/"protected-backups"/"recovery.json",
        meaning="paired_image_knowledge",
    )
    outcome=SourceCorrectionResultDialog(result)
    outcome.show(); settle(app,50)
    screens.append(capture(
        app,outcome,"1080p_source_correction_paired_result",780,420,
    ))
    outcome.close()

    description_image=OUTPUT/"source-correction-description.png"
    pixmap.save(str(description_image))
    description="A person stands outdoors beneath evening light."
    description_record=ImageRecord(description_image)
    description_record.annotation.plain_language=[description]
    description_record.modified=True
    description_record.save_sidecar(force=True)
    description_image.with_suffix(".txt").write_text(
        description,encoding="utf-8",
    )
    description_plan=SourceCorrectionService().plan_txt_description_removal(
        description_image,description,
        write_decision=ExternalWriteDecision.from_values(
            backup_enabled=True,backup_directory=OUTPUT/"protected-backups",
        ),
    )
    if not (
        description_plan.will_write
        and description_plan.paired_disposition=="change"
    ):
        raise RuntimeError(
            "Paired Training TXT description correction is unavailable."
        )
    description_preview=SourceCorrectionPlanDialog(description_plan)
    description_preview.show(); settle(app,50)
    screens.append(capture(
        app,description_preview,"1080p_source_correction_txt_description",900,760,
    ))
    description_preview.close()

    metadata_plan=ManagedMetadataCorrectionPlan(
        image=image.resolve(),source_path=image.resolve(),
        source_kind="managed_metadata",source_field="XMP:Description",
        value_kind="description",value=description,disposition="change",
        detail=(
            "Remove one exact value from XMP:Description only. Image Knowledge "
            "and every unrelated Metadata field remain unchanged."
        ),
        original_text=(
            description+"\n\nA second reviewed description remains intact."
        ),
        updated_text="A second reviewed description remains intact.",
        confirmed_in_image_knowledge=True,
        write_decision=ExternalWriteDecision.from_values(
            backup_enabled=True,backup_directory=OUTPUT/"protected-backups",
        ),
        choices=(
            SourceCorrectionChoice(
                "source_only","Remove only from this managed Metadata field",
                "Keep the separately confirmed Image Knowledge description.",
                "dataset.source_correction.preview",
            ),
            SourceCorrectionChoice(
                "paired_image_knowledge",
                "The description is false for this image",
                "Remove the exact XMP:Description value and record the "
                "description as not on this image with verified recovery.",
                "dataset.source_correction.preview",
            ),
        ),
        paired_disposition="change",
        paired_detail=(
            "Remove the exact XMP:Description value and record the description "
            "as not on this image with verified recovery."
        ),
    )
    metadata_preview=SourceCorrectionPlanDialog(metadata_plan)
    metadata_preview.show(); settle(app,50)
    screens.append(capture(
        app,metadata_preview,"1080p_source_correction_managed_metadata",900,760,
    ))
    metadata_preview.close()
    metadata_result=ManagedMetadataCorrectionResult(
        "complete",metadata_plan.paired_detail,metadata_plan.source_path,
        recovery_manifest=OUTPUT/"protected-backups"/"metadata-recovery.json",
        value_kind="description",source_field="XMP:Description",
        meaning="paired_image_knowledge",
    )
    metadata_outcome=SourceCorrectionResultDialog(metadata_result)
    metadata_outcome.show(); settle(app,50)
    screens.append(capture(
        app,metadata_outcome,"1080p_source_correction_metadata_result",780,420,
    ))
    metadata_outcome.close()

    knowledge=TagDatabase(OUTPUT/"source-correction-tags.json")
    for value in ("red hair","blue eyes","solo","green eyes"):
        knowledge.add_known_tag(value,category="appearance")
    knowledge.save()
    pending_description="A blue bicycle stands near the person."
    report=ImageEvidenceReport(image,[
        EvidenceSource(
            "TXT caption",available=True,
            tags=["red hair","green eyes"],
            plain_language=[pending_description],
        ),
        EvidenceSource(
            "Image metadata",available=True,
            tags=["red hair","green eyes"],
            plain_language=[pending_description],
            tag_fields={"Subject":["red hair","green eyes"]},
            description_fields={"Description":pending_description},
        ),
    ])
    characters=CharacterDatabase(OUTPUT/"source-correction-characters")
    characters.load()
    editor=ImageDataEditor(
        ImageRecord(image),report,AppSettings(),knowledge=knowledge,
        characters=characters,allow_ai=False,image_knowledge_only=True,
        source_correction_available=True,
    )
    editor.show(); settle(app,60)
    editor._pending_tag_selection_changed(("green eyes",)); settle(app,30)
    if not (
        editor.remove_pending_from_training_txt_button.isEnabled()
        and editor.remove_pending_from_metadata_button.isEnabled()
    ):
        raise RuntimeError("Independent pending Tag source actions are unavailable.")
    screens.append(capture(
        app,editor,"1080p_source_correction_editor_tags",1180,760,
    ))
    editor.tabs.setCurrentWidget(editor.description_tab)
    description_row=editor.description_suggestions.topLevelItem(0)
    if description_row is None:
        raise RuntimeError("Pending source Description is unavailable.")
    description_row.setSelected(True); editor._update_suggestion_actions()
    settle(app,30)
    if not (
        editor.remove_pending_description_from_training_txt_button.isEnabled()
        and editor.remove_pending_description_from_metadata_button.isEnabled()
    ):
        raise RuntimeError(
            "Independent pending Description source actions are unavailable."
        )
    screens.append(capture(
        app,editor,"1080p_source_correction_editor_descriptions",1180,760,
    ))
    editor.close()
    return screens


def capture_training_txt_export_plan(app):
    """Capture the deliberate destination and protected adjacent exact plan."""
    global _ACTIVE_VISUAL_WINDOW
    window=TagManagerWindow(); _ACTIVE_VISUAL_WINDOW=window
    window.resize(1920,1040); window.show(); settle(app,100)
    window.navigation.setCurrentRow(2); settle(app,60)
    source=OUTPUT/"training-export-source"
    backup=OUTPUT/"training-export-protected-backups"
    source.mkdir(parents=True,exist_ok=True)
    backup.mkdir(parents=True,exist_ok=True)
    images=[]
    for name,tag in (
        ("replace-caption.png","solo"),
        ("current-caption.png","outdoors"),
        ("create-caption.png","blue eyes"),
    ):
        image=source/name
        pixmap=QPixmap(960,640); pixmap.fill(QColor("#425e78"))
        pixmap.save(str(image))
        record=ImageRecord(image)
        record.annotation.sdxl_tags=[tag]
        record.modified=True; record.save_sidecar(force=True)
        images.append(image)
    (source/"replace-caption.txt").write_text(
        "older caption",encoding="utf-8",
    )
    (source/"current-caption.txt").write_text(
        "outdoors",encoding="utf-8",
    )
    registry=LibraryProfileRegistry((LibraryProfile.create(
        "Shared training source",source,LibraryRole.NETWORK_SHARED,
    ),))
    policy=ExternalWritePolicy("ask",str(backup))
    destination_dialog=TrainingTXTExportDestinationDialog(
        policy,registry,window,
    )
    destination_dialog.show(); settle(app,80)
    if (
        destination_dialog.destination_mode!="adjacent"
        or not destination_dialog.backup_enabled
        or not destination_dialog.continue_button.isEnabled()
    ):
        raise RuntimeError(
            "Training TXT destination choice lost its protected adjacent default."
        )
    screens=[capture(
        app,destination_dialog,"1080p_training_txt_export_destination",760,470,
    )]
    destination_dialog.close()
    profile=window.dataset_page.export_profiles.resolve(
        "collectigen.sdxl.tags-only"
    ).with_maximum_content_rating("explicit")
    service=DatasetCaptionExportService(window.state.knowledge)
    pairs=((image,image.with_suffix(".txt")) for image in images)
    boundary=policy.boundary_for_pairs(
        registry,pairs,backup_enabled=True,
    )
    plan=service.preview(
        images,None,dataset_root=source,profile=profile,
        destination_mode="adjacent",backup_enabled=True,
        backup_directory=backup,
        external_policy_fingerprint=policy.fingerprint(),
        privacy_confirmation_required=boundary.confirmation_required,
        privacy_message=boundary.message,
    )
    dialog=TrainingTXTExportPlanDialog(plan,window)
    dialog.show(); settle(app,80)
    if (
        [item.disposition for item in plan.items]
        !=["replace","current","create"]
        or dialog.tree.topLevelItemCount()!=3
        or dialog.export_button.isEnabled()
        or dialog.privacy_confirmation is None
        or dialog.export_button.text()!="Export 2 Changed TXT"
    ):
        raise RuntimeError(
            "Adjacent Training TXT plan lost exact protected cross-zone disclosure."
        )
    screens.append(capture(
        app,dialog,"1080p_training_txt_export_plan",1180,720,
    ))
    dialog.close()
    legacy_profile=window.dataset_page.export_profiles.save_profile(replace(
        profile,
        profile_id="user.visual-legacy-outfit",
        version=1,
        format_version=5,
        name="Legacy outfit profile",
    )).profile
    legacy_manager=ExportProfileManagerDialog(
        window.dataset_page.export_profiles,
        ImageRecord(images[0]),
        window.dataset_page.characters,
        window.state.knowledge,
        "explicit",
        window,
        current_profile_id=legacy_profile.profile_id,
    )
    legacy_manager.show(); settle(app,80)
    if (
        legacy_manager.legacy_format_label.isHidden()
        or "assigned Outfit identity Tags are not emitted"
        not in legacy_manager.legacy_format_label.text()
        or legacy_manager.duplicate_button.text()!="Duplicate to Current Format…"
    ):
        raise RuntimeError(
            "Legacy training profile did not expose its current-format outfit recovery."
        )
    screens.append(capture(
        app,legacy_manager,"1080p_training_profile_manager_legacy",1060,760,
    ))
    legacy_manager.close(); window.close()
    return screens


def capture_metadata_backup_plan(app):
    """Capture policy, exact field plan, and durable per-image result."""
    global _ACTIVE_VISUAL_WINDOW
    window=TagManagerWindow(); _ACTIVE_VISUAL_WINDOW=window
    window.resize(1920,1040); window.show(); settle(app,100)
    window.navigation.setCurrentRow(2); settle(app,60)
    source=OUTPUT/"metadata-backup-shared-source"
    backup=OUTPUT/"metadata-backup-protected"
    source.mkdir(parents=True,exist_ok=True)
    backup.mkdir(parents=True,exist_ok=True)
    images=[]
    for name in (
        "change-managed-fields.png","already-current.png",
        "unsupported-container.jpg","missing-image-knowledge.png",
    ):
        image=source/name
        pixmap=QPixmap(960,640); pixmap.fill(QColor("#425e78"))
        pixmap.save(str(image)); images.append(image)
    registry=LibraryProfileRegistry((LibraryProfile.create(
        "Shared Metadata source",source,LibraryRole.NETWORK_SHARED,
    ),))
    policy=ExternalWritePolicy("ask",str(backup))
    protection=MetadataBackupProtectionDialog(policy,registry,window)
    protection.show(); settle(app,80)
    if not protection.backup_enabled or not protection.preview_button.isEnabled():
        raise RuntimeError("Metadata backup protection lost its safe Ask default.")
    screens=[capture(
        app,protection,"1080p_metadata_backup_protection",720,380,
    )]
    protection.close()
    boundary=policy.boundary_for_pairs(
        registry,((image,image) for image in images),backup_enabled=True,
        artifact_label="managed Metadata",workflow_label="Metadata backup",
    )
    plan=MetadataBackupPlan(
        items=[
            MetadataBackupPlanItem(
                images[0],"change",
                "XMP:Subject +3/-1 • XMP:Description +1/-0",
            ),
            MetadataBackupPlanItem(
                images[1],"current",
                "Managed XMP:Subject and XMP:Description are already current.",
            ),
            MetadataBackupPlanItem(
                images[2],"unsupported",
                "Managed Metadata is unavailable for this image container.",
            ),
            MetadataBackupPlanItem(
                images[3],"missing","No saved Image Knowledge record is available.",
            ),
        ],
        scope_fingerprint="synthetic-metadata-scope",backup_enabled=True,
        backup_directory=backup,external_policy_fingerprint=policy.fingerprint(),
        privacy_confirmation_required=boundary.confirmation_required,
        privacy_message=boundary.message,required_free_bytes=2_621_440,
        available_free_bytes=5_368_709_120,
    )
    plan_dialog=MetadataBackupPlanDialog(plan,window)
    plan_dialog.show(); settle(app,80)
    if (
        plan_dialog.tree.topLevelItemCount()!=4
        or plan_dialog.privacy_confirmation is None
        or plan_dialog.apply_button.isEnabled()
    ):
        raise RuntimeError("Metadata plan lost its exact cross-zone disclosure.")
    screens.append(capture(
        app,plan_dialog,"1080p_metadata_backup_plan",1180,720,
    ))
    plan_dialog.close()
    result=MetadataBackupResult(
        items=[
            MetadataBackupResultItem(
                images[0],"verified",
                "XMP:Subject and XMP:Description changed and passed read-back verification.",
            ),
            MetadataBackupResultItem(
                images[1],"current",
                "Managed XMP fields were already current.",
            ),
            MetadataBackupResultItem(
                images[2],"unsupported","Metadata support is unavailable.",
            ),
            MetadataBackupResultItem(
                images[3],"failed","Write failed; original restored.",True,
            ),
        ],
        recovery_manifest=backup/"metadata-backup"/"operation"/"recovery.json",
    )
    result_dialog=MetadataBackupResultDialog(result,window)
    result_dialog.show(); settle(app,80)
    screens.append(capture(
        app,result_dialog,"1080p_metadata_backup_result",1080,650,
    ))
    result_dialog.close(); window.close()
    return screens


def capture_knowledge_maintenance(app):
    """Capture Tag Encyclopedia-owned deterministic maintenance."""
    global _ACTIVE_VISUAL_WINDOW
    window=TagManagerWindow(); _ACTIVE_VISUAL_WINDOW=window
    window.resize(1920,1040); window.show(); settle(app,100)
    if hasattr(window,"automation_page"):
        raise RuntimeError(
            "Rules & Automation was constructed before the Knowledge handoff."
        )
    window.open_knowledge_function(
        "knowledge.system_knowledge.safe_fixes",
        {
            "origin":"saved_handoff","kind":"system_knowledge",
            "query":"synthetic review","review_view_id":"sensitivity",
        },
    )
    maintenance=window.knowledge_page.system_knowledge_maintenance
    maintenance.report_tree.clear()
    for area,count,meaning in (
        ("Category","12","Assign an exact reviewed category"),
        ("Relation","4","Add deterministic semantic relationship"),
        ("Sensitivity","3","Apply shipped reviewed sensitivity"),
    ):
        maintenance.report_tree.addTopLevelItem(
            QTreeWidgetItem((area,count,meaning))
        )
    maintenance.status.setText(
        "Scan complete • 19 exact record or discovery change(s) available for "
        "review. Nothing has been applied."
    )
    settle(app,80)
    if (
        window.navigation.currentRow()!=4
        or hasattr(window,"automation_page")
        or window.knowledge_page.workspace_stack.currentWidget() is not maintenance
        or maintenance.report_tree.topLevelItemCount()!=3
        or not maintenance.return_button.isVisible()
    ):
        raise RuntimeError(
            "System Knowledge maintenance is not exclusively usable in Tag Encyclopedia."
        )
    screens=[capture(
        app,window,"1080p_knowledge_system_knowledge",1920,1040,
    )]
    window.close()
    return screens


def capture_knowledge_rules_handoff(app):
    """Exercise a Tag-scoped rule edit and no-match recovery through the shell."""
    global _ACTIVE_VISUAL_WINDOW
    from core.knowledge_relationships import (
        SCOPED_CONSTRAINT,KnowledgeRelationship,RelationshipEndpoint,
    )
    from core.relationship_store import RelationshipStore
    from core.paths import RELATIONSHIPS_PATH
    from PySide6.QtWidgets import QDialogButtonBox
    from qt_app.components import window_status_footer

    window=TagManagerWindow(); _ACTIVE_VISUAL_WINDOW=window
    window.resize(1920,1040); window.show(); settle(app,100)
    apply_theme(app,"dark",False); settle(app,40)
    knowledge=window.state.knowledge
    names=("synthetic contrast left","synthetic contrast right","synthetic no-rule tag")
    records=[knowledge.add_known_tag(name,category="image") for name in names]
    knowledge.save()
    knowledge_bytes=knowledge.path.read_bytes()
    relationship=KnowledgeRelationship(
        "user.visual_tag_conflict",SCOPED_CONSTRAINT,
        tuple(RelationshipEndpoint("tag",record.id,record.display) for record in records[:2]),
        directed=False,scope="same_object",label="Synthetic contrast rule",
        source="synthetic_visual_fixture",layer="user",
    )
    relationships=RelationshipStore(RELATIONSHIPS_PATH)
    relationships.replace((relationship,)); relationships.save_verified()
    rules_before=RELATIONSHIPS_PATH.read_bytes()
    screens=[]; errors=[]

    def navigate(name):
        item=next(
            window.navigation.item(index)
            for index in range(window.navigation.count())
            if name in window.navigation.item(index).text()
        )
        window.navigation.scrollToItem(item)
        QTest.mouseClick(
            window.navigation.viewport(),Qt.LeftButton,
            pos=window.navigation.visualItemRect(item).center(),
        )
        settle(app,50)

    def open_from_search(name,*,handoff):
        page=window.knowledge_page
        search=page.knowledge_search
        ready_deadline=time.monotonic()+40
        while not search.isEnabled() and time.monotonic()<ready_deadline:
            settle(app,30)
        if not search.isEnabled():
            raise RuntimeError(
                "Tag search did not become ready after its verified workspace refresh: "
                f"pending={getattr(page,'_category_refresh_pending',None)}, "
                f"active_task={getattr(page,'_category_refresh_task',None) is not None}, "
                f"again={getattr(page,'_category_refresh_again',None)}, "
                f"error={getattr(getattr(page,'_category_refresh_error',None),'text',lambda:'' )()}"
            )
        QTest.mouseClick(search,Qt.LeftButton)
        QTest.keyClick(search,Qt.Key_A,Qt.ControlModifier)
        QTest.keyClicks(search,name)
        if search.text()!=name:
            raise RuntimeError(
                f"Visible Tag search did not accept {name!r}: {search.text()!r}; "
                f"visible={search.isVisible()}, enabled={search.isEnabled()}, focus={search.hasFocus()}"
            )
        phase=["details"]; deadline=time.monotonic()+15
        def drive():
            try:
                if time.monotonic()>deadline:raise RuntimeError("Tag Details handoff timed out")
                dialog=getattr(page,"_active_tag_editor_dialog",None)
                if dialog is None or not dialog.isVisible():return
                if phase[0]=="details":
                    if page.current_tag_id!=next(record.id for record in records if record.display==name):
                        raise RuntimeError("Tag Details lost its exact search selection")
                    if "Save Tag" not in page.tag_save_status.text():
                        raise RuntimeError("Tag Details misstates its save requirement")
                    if handoff:
                        detail_capture=("1080p_tag_rules_details" if name==names[0]
                                        else "1080p_tag_rules_no_match_details")
                        screens.append(capture(app,dialog,detail_capture,980,740))
                        bar=page.tag_editor_tabs.tabBar()
                        index=next(
                            index for index in range(page.tag_editor_tabs.count())
                            if page.tag_editor_tabs.tabText(index)=="Relationships"
                        )
                        QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(index).center())
                        phase[0]="relationships"
                    else:
                        screens.append(capture(app,dialog,"1080p_tag_rules_return",980,740))
                        phase[0]="closing"
                elif phase[0]=="relationships":
                    scroll=dialog.findChild(QScrollArea,"tagDetailsScroll")
                    scroll.ensureWidgetVisible(page.tag_manage_constraints)
                    if not page.tag_manage_constraints.isVisible():
                        raise RuntimeError("Review Conflict Rules was not visible in Tag Details")
                    phase[0]="done"; driver.stop()
                    QTest.mouseClick(page.tag_manage_constraints,Qt.LeftButton)
                elif phase[0]=="closing":
                    close=next(
                        box.button(QDialogButtonBox.Close)
                        for box in dialog.findChildren(QDialogButtonBox)
                        if box.button(QDialogButtonBox.Close) is not None
                    )
                    phase[0]="done"; driver.stop()
                    QTest.mouseClick(close,Qt.LeftButton)
            except Exception as exc:
                errors.append(f"Tag {name}, {phase[0]}: {type(exc).__name__}: {exc}")
                driver.stop()
                if dialog is not None:
                    dialog.request_close=None; dialog.reject()
        driver=QTimer(page); driver.setInterval(20); driver.timeout.connect(drive)
        driver.start(); QTest.keyClick(search,Qt.Key_Return); driver.stop()
        if phase[0]!="done" or errors:
            raise RuntimeError(
                f"Tag Details visible route failed: {errors}; phase={phase[0]}; "
                f"search={search.text()!r}; current={page.current_tag_id!r}; "
                f"dialog={getattr(page,'_active_tag_editor_dialog',None)!r}"
            )
        if page._active_tag_editor_dialog is not None:
            raise RuntimeError("Tag Details modal remained open after leaving it")

    navigate("Tag Encyclopedia")
    open_from_search(names[0],handoff=True)
    if knowledge.path.read_bytes()!=knowledge_bytes:
        before=json.loads(knowledge_bytes); after=json.loads(knowledge.path.read_bytes())
        changed=[key for key in set(before)|set(after) if before.get(key)!=after.get(key)]
        raise RuntimeError(f"Tag Details handoff changed Knowledge fields: {changed}")
    if "Rules & Automation" not in window.navigation.currentItem().text():
        raise RuntimeError("The Tag handoff did not reach Rules & Automation")
    automation=window.automation_page
    deadline=time.monotonic()+15
    while automation._conflict_projection is None and time.monotonic()<deadline:
        settle(app,30)
    selected=automation.diagnostic_conflict_tree.currentItem()
    if (selected is None or str(selected.data(0,Qt.UserRole))!=relationship.id
        or not automation.edit_conflict_rule.isEnabled()):
        raise RuntimeError("The scoped Rules destination did not select the exact conflict")
    screens.append(capture(app,window,"1080p_tag_rules_scoped_match",1920,1040))

    attempts=[]; phase=["editor"]; deadline=time.monotonic()+15
    def edit_step():
        try:
            if time.monotonic()>deadline:raise RuntimeError("Conflict-rule edit timed out")
            editor=next((
                child for child in automation.findChildren(ConflictRuleWorkspaceDialog)
                if child.isVisible()
            ),None)
            if phase[0]=="editor" and editor is not None:
                screens.append(capture(app,editor,"1080p_tag_rules_rule_editor",1040,790))
                editor.label_edit.setFocus()
                QTest.keyClick(editor.label_edit,Qt.Key_End)
                QTest.keyClicks(editor.label_edit," revised")
                original=editor.service.save_override
                def interrupted_once(*args,**kwargs):
                    attempts.append(True)
                    if len(attempts)==1:raise OSError("Synthetic conflict-rule save interruption")
                    return original(*args,**kwargs)
                editor.service.save_override=interrupted_once
                phase[0]="saving"
                QTimer.singleShot(0,lambda:QTest.mouseClick(editor.save_button,Qt.LeftButton))
            elif phase[0]=="saving" and editor is not None and attempts:
                if (editor.label_edit.text()!="Synthetic contrast rule revised"
                    or RELATIONSHIPS_PATH.read_bytes()!=rules_before
                    or knowledge.path.read_bytes()!=knowledge_bytes
                    or "Synthetic conflict-rule save interruption" not in
                        window_status_footer(editor).notice.toolTip()):
                    raise RuntimeError("Failed rule save lost its draft or changed authority")
                screens.append(capture(app,editor,"1080p_tag_rules_save_retry",1040,790))
                phase[0]="retrying"
                QTest.mouseClick(editor.save_button,Qt.LeftButton)
            elif phase[0]=="retrying" and editor is None:
                phase[0]="done"; driver.stop()
        except Exception as exc:
            errors.append(f"Rule edit {phase[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for child in automation.findChildren(ConflictRuleWorkspaceDialog):child.reject()
    driver=QTimer(automation); driver.setInterval(20); driver.timeout.connect(edit_step)
    driver.start(); QTest.mouseClick(automation.edit_conflict_rule,Qt.LeftButton); driver.stop()
    if phase[0] not in {"retrying","done"} or attempts!=[True,True] or errors:
        raise RuntimeError(f"Visible conflict-rule save/retry failed: {errors}; phase={phase[0]}")
    saved=RelationshipStore(RELATIONSHIPS_PATH).relationships[relationship.id]
    before=json.loads(knowledge_bytes); after=json.loads(knowledge.path.read_bytes())
    def normalized_tag(tag):
        result=dict(tag)
        relations=dict(result.get("relations") or {})
        if tag["id"] in {records[0].id,records[1].id} and relations.get("conflicts")==[]:
            relations.pop("conflicts")
        result["relations"]=relations
        return result
    expected_rule={**relationship.to_dict(),"label":"Synthetic contrast rule revised",
                   "source":"user_review","version":2,
                   "overridden_authority":{"id":relationship.id,"version":1,
                       "source":"synthetic_visual_fixture","layer":"user","disabled":False},
                   "details":{"compatibility_projection":"tag.relations.conflicts"}}
    if (saved.to_dict()!=expected_rule
        or {key:value for key,value in before.items() if key!="tags"}!=
            {key:value for key,value in after.items() if key!="tags"}
        or [normalized_tag(tag) for tag in before["tags"]]!=
            [normalized_tag(tag) for tag in after["tags"]]):
        raise RuntimeError("Rule save changed more than reviewed metadata and represented projections")
    saved_knowledge_bytes=knowledge.path.read_bytes()
    settle(app,80)
    screens.append(capture(app,window,"1080p_tag_rules_saved",1920,1040))

    navigate("Tag Encyclopedia")
    if window.knowledge_page.knowledge_search.text()!=names[0]:
        raise RuntimeError("Returning to Tag Encyclopedia lost the prior exact search")
    open_from_search(names[0],handoff=False)
    settle(app,120)
    open_from_search(names[2],handoff=True)
    if "Rules & Automation" not in window.navigation.currentItem().text():
        raise RuntimeError("The no-match Tag handoff did not reach Rules")
    automation=window.automation_page
    if (automation.diagnostic_conflict_tree.currentItem() is not None
        or automation.edit_conflict_rule.isEnabled()
        or "No conflict rule includes synthetic no-rule tag" not in automation.conflict_loading_status.text()
        or not automation.new_conflict_rule.isEnabled()):
        raise RuntimeError("The no-match handoff retained an unrelated rule or lost its next action")
    screens.append(capture(app,window,"1080p_tag_rules_no_match",1920,1040))
    if knowledge.path.read_bytes()!=saved_knowledge_bytes or errors:
        raise RuntimeError(f"Tag authority changed or visible route failed: {errors}")
    window.close()
    return screens


def capture_automation_rule_multi_selection(app):
    """Capture the exact count, scope, and actions for selected rule rows."""
    global _ACTIVE_VISUAL_WINDOW
    window=TagManagerWindow(); _ACTIVE_VISUAL_WINDOW=window
    window.resize(1920,1040); window.show(); settle(app,100)
    apply_theme(app,"dark",False); settle(app,40)
    rules_item=next(
        window.navigation.item(index)
        for index in range(window.navigation.count())
        if "Rules & Automation" in window.navigation.item(index).text()
    )
    window.navigation.scrollToItem(rules_item)
    QTest.mouseClick(
        window.navigation.viewport(),Qt.LeftButton,
        pos=window.navigation.visualItemRect(rules_item).center(),
    )
    settle(app,60)
    automation=window.automation_page
    if automation._rule_goal is not None:
        raise RuntimeError("Ordinary Rules entry did not open the goal chooser.")
    screens=[capture(app,window,"1080p_automation_rules_goals",1920,1040)]
    automation.rule_goal_buttons["screen"].click(); settle(app,40)
    screens.append(capture(app,window,"1080p_automation_screen_incoming",1920,1040))
    automation.rule_goal_buttons["captions"].click(); settle(app,20)
    automation.rule_suggestions_ready([
        MergeRuleCandidate("shirt","blue shirt",12,("synthetic.png",)),
    ]); settle(app,30)
    if not automation.suggestion_panel.isVisible():
        raise RuntimeError("Caption suggestions were not available in their owning goal.")
    screens.append(capture(app,window,"1080p_automation_caption_suggestions",1920,1040))
    automation.rule_goal_buttons["screen"].click(); settle(app,30)
    if automation.suggestion_panel.isVisible() or not automation.rule_tree.isVisible():
        raise RuntimeError("Caption suggestions leaked into the screening goal.")
    screens.append(capture(app,window,"1080p_automation_screen_after_caption_suggestions",1920,1040))
    automation.rule_goal_buttons["captions"].click(); settle(app,20)
    if not automation.suggestion_panel.isVisible():
        raise RuntimeError("Returning to captions lost the reviewable suggestions.")
    automation.hide_rule_suggestions()
    automation.rule_goal_buttons["screen"].click(); settle(app,20)
    from qt_app.automation_page import RuleEditorDialog
    from qt_app.rule_tag_editor import RuleTagPickerDialog
    from qt_app.components import window_status_footer
    from core import AutomationRuleRepository
    from PySide6.QtWidgets import QDialogButtonBox
    screening_tag="synthetic screening rule tag"
    alternative_tag="synthetic alternative screening tag"
    external_tag="synthetic externally edited tag"
    unrelated_tag="synthetic unrelated screening tag"
    automation.state.knowledge.add_known_tag(screening_tag,category="image")
    for tag in (alternative_tag,external_tag,unrelated_tag):
        automation.state.knowledge.add_known_tag(tag,category="image")
    automation.state.knowledge.save()
    knowledge_bytes=automation.state.knowledge.path.read_bytes()
    original_save=automation.repository.user.save_verified
    save_attempts=[]; phase=["editor"]; errors=[]
    def interrupted_once(*args,**kwargs):
        save_attempts.append(True)
        if len(save_attempts)==1:raise OSError("Synthetic screening-rule storage interruption")
        return original_save(*args,**kwargs)
    def screening_step():
        try:
            editor=next((child for child in automation.findChildren(RuleEditorDialog) if child.isVisible()),None)
            picker=next((child for child in automation.findChildren(RuleTagPickerDialog) if child.isVisible()),None)
            if phase[0]=="editor" and editor is not None:
                screens.append(capture(app,editor,"1080p_automation_screen_editor",900,700))
                phase[0]="picker"
                QTimer.singleShot(0,lambda:QTest.mouseClick(editor.source_tags_editor.add_button,Qt.LeftButton))
            elif phase[0]=="picker" and picker is not None:
                screens.append(capture(app,picker,"1080p_automation_screen_tag_picker",900,700))
                picker.palette.search.setText(screening_tag)
                phase[0]="search"
            elif phase[0]=="search" and picker is not None and picker.palette.query_outcome_action.isVisible():
                QTest.mouseClick(picker.palette.query_outcome_action,Qt.LeftButton)
                phase[0]="use"
            elif phase[0]=="use" and picker is not None:
                assert picker.values()==(screening_tag,)
                use=next(button for button in picker.findChildren(QPushButton) if button.text()=="Use This List")
                QTest.mouseClick(use,Qt.LeftButton); phase[0]="first_save"
            elif phase[0]=="first_save" and picker is None and editor is not None:
                assert editor.values()[1]==[screening_tag]
                QTest.mouseClick(editor.save_button,Qt.LeftButton)
                assert editor.isVisible() and editor.values()[1]==[screening_tag]
                screens.append(capture(app,editor,"1080p_automation_screen_retry",900,700))
                phase[0]="retry"
            elif phase[0]=="retry" and editor is not None:
                phase[0]="done"; driver.stop()
                QTest.mouseClick(editor.save_button,Qt.LeftButton)
        except Exception as exc:
            errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for child in automation.findChildren(RuleTagPickerDialog):child.reject()
            for child in automation.findChildren(RuleEditorDialog):child.reject()
    driver=QTimer(automation); driver.setInterval(20); driver.timeout.connect(screening_step)
    watchdog=QTimer(automation); watchdog.setSingleShot(True)
    def screening_timeout():
        errors.append(f"Screening journey timed out at {phase[0]}")
        driver.stop()
        for child in automation.findChildren(RuleTagPickerDialog):child.reject()
        for child in automation.findChildren(RuleEditorDialog):child.reject()
    watchdog.timeout.connect(screening_timeout)
    with patch.object(automation.repository.user,"save_verified",interrupted_once):
        watchdog.start(15000)
        driver.start(); QTest.mouseClick(automation.add_rule_button,Qt.LeftButton)
    watchdog.stop()
    driver.stop()
    if errors or phase[0]!="done" or len(save_attempts)!=2:
        raise RuntimeError(f"Screening journey did not save after one retry: {errors}; phase={phase[0]}; saves={len(save_attempts)}")
    saved=[record.get("tag") for record in automation.repository.user.data["ignore_rules"]]
    if saved.count(screening_tag)!=1:
        raise RuntimeError("Screening journey did not read back the exact saved rule.")
    screens.append(capture(app,window,"1080p_automation_screen_saved",1920,1040))
    automation.repository.add_rule("ignore_rules",(unrelated_tag,),"")
    automation.refresh(); settle(app,40)

    def select_screening_rule(tag):
        row=next(
            automation.rule_tree.topLevelItem(index)
            for index in range(automation.rule_tree.topLevelItemCount())
            if automation.rule_tree.topLevelItem(index).text(1)==tag
            and automation.rule_tree.topLevelItem(index).data(0,Qt.UserRole)[1]=="User"
            and not automation.rule_tree.topLevelItem(index).isHidden()
        )
        automation.rule_tree.scrollToItem(row)
        QTest.mouseClick(
            automation.rule_tree.viewport(),Qt.LeftButton,
            pos=automation.rule_tree.visualItemRect(row).center(),
        )
        settle(app,30)
        if not automation.edit_rule_button.isEnabled():
            raise RuntimeError(f"The saved screening rule {tag} cannot be edited visibly.")

    external_snapshot=[]
    def edit_screening_rule(outcome):
        phase=["editor"]; errors=[]; deadline=time.monotonic()+15
        def click(button):
            if not button.isVisible() or not button.isEnabled():
                raise RuntimeError(f"The {button.text()} control is unavailable at {phase[0]}.")
            QTest.mouseClick(button,Qt.LeftButton)
        def cancel_editor(editor):
            cancel=next(
                box.button(QDialogButtonBox.Cancel)
                for box in editor.findChildren(QDialogButtonBox)
                if box.button(QDialogButtonBox.Cancel) is not None
                and box.button(QDialogButtonBox.Cancel).isVisible()
            )
            click(cancel)
        def step():
            try:
                if time.monotonic()>deadline:
                    raise RuntimeError("Visible screening edit timed out")
                editor=next((child for child in automation.findChildren(RuleEditorDialog) if child.isVisible()),None)
                picker=next((child for child in automation.findChildren(RuleTagPickerDialog) if child.isVisible()),None)
                if phase[0]=="editor" and editor is not None:
                    expected=external_tag if outcome=="save" else screening_tag
                    if editor.windowTitle()!="Screen Incoming Tag" or editor.values()[1]!=[expected]:
                        raise RuntimeError("The reopened editor did not show the selected current rule.")
                    if outcome=="save":
                        phase[0]="capture_reopen"; driver.stop()
                        screens.append(capture(app,editor,"1080p_automation_screen_reopened_current",900,700))
                        driver.start()
                    else:
                        phase[0]="picker"
                        QTimer.singleShot(0,lambda:click(editor.source_tags_editor.add_button))
                elif phase[0]=="capture_reopen" and editor is not None:
                    phase[0]="picker"
                    QTimer.singleShot(0,lambda:click(editor.source_tags_editor.add_button))
                elif phase[0]=="picker" and picker is not None:
                    if len(picker.selected._chips)!=1:
                        raise RuntimeError("The current screening Tag was not selected in the picker.")
                    click(picker.selected._chips[0].remove_button)
                    picker.palette.search.setFocus()
                    QTest.keyClicks(picker.palette.search,alternative_tag)
                    phase[0]="search"
                elif phase[0]=="search" and picker is not None and picker.palette.query_outcome_action.isVisible():
                    click(picker.palette.query_outcome_action); phase[0]="use"
                elif phase[0]=="use" and picker is not None:
                    if picker.values()!=(alternative_tag,):
                        raise RuntimeError("The picker did not retain the alternative Tag.")
                    click(next(button for button in picker.findChildren(QPushButton) if button.text()=="Use This List"))
                    phase[0]="review"
                elif phase[0]=="review" and picker is None and editor is not None:
                    if editor.values()[1]!=[alternative_tag]:
                        raise RuntimeError("The draft correction did not return to the rule editor.")
                    if outcome=="cancel":
                        phase[0]="done"; driver.stop(); cancel_editor(editor)
                    elif outcome=="stale":
                        newer=AutomationRuleRepository(automation.repository.defaults.path,automation.repository.user.path)
                        index=next(index for index,record in enumerate(newer.user.data["ignore_rules"])
                                   if record.get("tag")==screening_tag)
                        newer.delete_rule("User","ignore_rules",index)
                        newer.add_rule("ignore_rules",(external_tag,),"")
                        external_snapshot.append(automation.repository.user.path.read_bytes())
                        phase[0]="saving"; click(editor.save_button); phase[0]="failed"
                    else:
                        phase[0]="done"; driver.stop(); click(editor.save_button)
                elif phase[0]=="failed" and editor is not None:
                    if editor.values()[1]!=[alternative_tag] or not editor.isVisible():
                        raise RuntimeError("The refused stale save lost its editable draft.")
                    if automation.repository.user.path.read_bytes()!=external_snapshot[-1]:
                        raise RuntimeError("The refused stale save changed the newer saved rule.")
                    if "changed or is no longer available" not in window_status_footer(editor).notice.toolTip():
                        raise RuntimeError("The stale-save footer did not explain the current-rule conflict.")
                    phase[0]="done"; driver.stop()
                    screens.append(capture(app,editor,"1080p_automation_screen_stale_refusal",900,700))
                    cancel_editor(editor)
            except Exception as exc:
                errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
                driver.stop()
                for child in automation.findChildren(RuleTagPickerDialog):child.reject()
                for child in automation.findChildren(RuleEditorDialog):child.reject()
        driver=QTimer(automation); driver.setInterval(20); driver.timeout.connect(step)
        driver.start(); QTest.mouseClick(automation.edit_rule_button,Qt.LeftButton); driver.stop()
        if errors or phase[0]!="done":
            raise RuntimeError(f"Screening edit did not complete: {errors}; phase={phase[0]}")

    select_screening_rule(screening_tag)
    before_cancel=automation.repository.user.path.read_bytes()
    edit_screening_rule("cancel")
    if automation.repository.user.path.read_bytes()!=before_cancel:
        raise RuntimeError("Cancelling the screening edit changed saved rules.")
    screens.append(capture(app,window,"1080p_automation_screen_edit_cancelled",1920,1040))
    select_screening_rule(screening_tag)
    edit_screening_rule("stale")
    select_screening_rule(external_tag)
    edit_screening_rule("save")
    automation.repository.load()
    if {record.get("tag") for record in automation.repository.user.data["ignore_rules"]}!={alternative_tag,unrelated_tag}:
        raise RuntimeError("The reconciled rule lost the intended or unrelated saved rule.")
    if automation.state.knowledge.path.read_bytes()!=knowledge_bytes:
        raise RuntimeError("Screening-rule edits changed System Knowledge.")
    screens.append(capture(app,window,"1080p_automation_screen_reconciled_saved",1920,1040))
    automation.rule_goal_buttons["all"].click(); settle(app,40)
    select_screening_rule(alternative_tag)
    held_rule_bytes=automation.repository.user.path.read_bytes()
    held_knowledge_bytes=automation.state.knowledge.path.read_bytes()
    held_phase=["editor"]; held_errors=[]; held_deadline=time.monotonic()+15
    def held_step():
        try:
            if time.monotonic()>held_deadline:
                raise RuntimeError("Cross-store edit hold timed out")
            editor=next((child for child in automation.findChildren(RuleEditorDialog) if child.isVisible()),None)
            picker=next((child for child in automation.findChildren(RuleTagPickerDialog) if child.isVisible()),None)
            if held_phase[0]=="editor" and editor is not None:
                editor.rule_type.setFocus()
                QTest.keyClick(editor.rule_type,Qt.Key_Home)
                if editor.rule_type.currentText()!="Merge SDXL Tags":
                    raise RuntimeError("The advanced rule type was not keyboard-selectable.")
                if (not editor.type_change_notice.isVisible()
                    or "safe conversion is available" not in editor.type_change_notice.text()):
                    raise RuntimeError("The advanced type change did not explain its hold before Save.")
                editor.target.lineEdit().setFocus()
                QTest.keyClicks(editor.target.lineEdit(),external_tag)
                held_phase[0]="picker"
                QTimer.singleShot(0,lambda:QTest.mouseClick(editor.source_tags_editor.add_button,Qt.LeftButton))
            elif held_phase[0]=="picker" and picker is not None:
                picker.palette.search.setFocus()
                QTest.keyClicks(picker.palette.search,unrelated_tag)
                held_phase[0]="search"
            elif held_phase[0]=="search" and picker is not None and picker.palette.query_outcome_action.isVisible():
                QTest.mouseClick(picker.palette.query_outcome_action,Qt.LeftButton)
                held_phase[0]="use"
            elif held_phase[0]=="use" and picker is not None:
                if set(picker.values())!={alternative_tag,unrelated_tag}:
                    raise RuntimeError("The advanced edit did not retain both matching Tags.")
                use=next(button for button in picker.findChildren(QPushButton) if button.text()=="Use This List")
                QTest.mouseClick(use,Qt.LeftButton); held_phase[0]="review"
            elif held_phase[0]=="review" and picker is None and editor is not None:
                if (editor.values()[0]!="Merge SDXL Tags"
                    or set(editor.values()[1])!={alternative_tag,unrelated_tag}
                    or editor.values()[2]!=external_tag):
                    raise RuntimeError("The advanced rule draft did not match its visible choices.")
                held_phase[0]="saving"
                QTest.mouseClick(editor.save_button,Qt.LeftButton)
                held_phase[0]="held"
            elif held_phase[0]=="held" and editor is not None:
                message=window_status_footer(editor).notice.toolTip()
                if "two-store conversion cannot be saved safely yet" not in message:
                    raise RuntimeError("The held conversion did not explain the recovery boundary.")
                if (automation.repository.user.path.read_bytes()!=held_rule_bytes
                    or automation.state.knowledge.path.read_bytes()!=held_knowledge_bytes):
                    raise RuntimeError("The held conversion changed one of its source stores.")
                held_phase[0]="done"; held_driver.stop()
                screens.append(capture(app,editor,"1080p_automation_cross_store_hold",900,700))
                cancel=next(
                    box.button(QDialogButtonBox.Cancel)
                    for box in editor.findChildren(QDialogButtonBox)
                    if box.button(QDialogButtonBox.Cancel) is not None
                    and box.button(QDialogButtonBox.Cancel).isVisible()
                )
                QTest.mouseClick(cancel,Qt.LeftButton)
        except Exception as exc:
            held_errors.append(f"{held_phase[0]}: {type(exc).__name__}: {exc}")
            held_driver.stop()
            for child in automation.findChildren(RuleTagPickerDialog):child.reject()
            for child in automation.findChildren(RuleEditorDialog):child.reject()
    held_driver=QTimer(automation); held_driver.setInterval(20); held_driver.timeout.connect(held_step)
    held_driver.start(); QTest.mouseClick(automation.edit_rule_button,Qt.LeftButton); held_driver.stop()
    if held_errors or held_phase[0]!="done":
        raise RuntimeError(f"Cross-store edit hold failed: {held_errors}; phase={held_phase[0]}")
    if (automation.repository.user.path.read_bytes()!=held_rule_bytes
        or automation.state.knowledge.path.read_bytes()!=held_knowledge_bytes):
        raise RuntimeError("Cancelling the held conversion changed saved authority.")
    automation.repository.user.data["ignore_rules"].extend({
        "tag":value,
        "intent":"reject_incoming_evidence",
        "source":"visual_multi_selection_fixture",
    } for value in (
        "legacy cleanup first","legacy cleanup keep","legacy cleanup third",
    ))
    automation.repository.user.save(); automation.refresh(); settle(app,60)
    selected=[]
    for index in range(automation.rule_tree.topLevelItemCount()):
        item=automation.rule_tree.topLevelItem(index)
        key=item.data(0,Qt.UserRole)
        if (
            key and key[0]=="repository" and key[1]=="User"
            and item.text(1).startswith("legacy cleanup")
            and item.text(1)!="legacy cleanup keep"
        ):
            selected.append(item)
    if len(selected)!=2:
        raise RuntimeError("Automation multi-selection fixture did not create two exact rows.")
    automation.rule_tree.clearSelection()
    automation.rule_tree.setCurrentItem(selected[0])
    selected[1].setSelected(True)
    automation.rule_tree.scrollToItem(selected[1]); settle(app,60)
    if (
        len(automation.selected_rules())!=2
        or automation.delete_rule_button.text()!="Delete 2 Rules…"
        or not automation.delete_rule_button.isEnabled()
        or automation.edit_rule_button.isEnabled()
        or "2 My rules" not in automation.rule_selection_status.text()
        or automation.diagnostic_conflict_tree.topLevelItemCount()==0
    ):
        raise RuntimeError(
            "Automation multi-selection lost its exact count, compatible action, or read-only diagnostics."
        )
    screens.append(capture(
        app,window,"1080p_automation_rule_multi_selection",1920,1040,
    ))
    # Hold the read-only projection to inspect deterministic loading/retry UI.
    automation.rule_goal_buttons["conflicts"].click(); settle(app,40)
    with patch.object(automation,"_start_conflict_projection"):
        automation._defer_expensive_initialization=True
        automation._reload_conflict_projection()
        if automation.diagnostic_conflict_tree.topLevelItemCount() or automation.edit_conflict_rule.isEnabled():
            raise RuntimeError("The loading conflict list retained editable rows.")
        screens.append(capture(app,window,"1080p_automation_conflicts_loading",1920,1040))
        owner=object(); automation._conflict_projection_task=owner
        automation._conflict_projection_failed(owner,"Synthetic read failure")
        screens.append(capture(app,window,"1080p_automation_conflicts_retry",1920,1040))
    window.close()
    return screens


def capture_recycle_recovery(app):
    """Bounded synthetic 1080p gate for ORG-01 recycle and orphan states."""
    root=UI_TEST_USER_DATA/"recycle-visual"
    recycle_root=root/"recycle"; ingest=root/"ingest"; library=root/"library"
    for value in (recycle_root,ingest,library):value.mkdir(parents=True,exist_ok=True)
    settings=AppSettings(
        recycle_directory=str(recycle_root),ingest_directory=str(ingest),
        gallery_page_size=12,
    )
    moves=MoveHistoryService(root/"user"/"move_history.json")
    recycle=RecycleBinService(settings,moves,root/"user"/"recycle_records")
    state=SimpleNamespace(
        settings=settings,moves=moves,recycle=recycle,
        begin_long_operation=lambda *_args,**_kwargs:(True,""),
        update_long_operation=lambda *_args,**_kwargs:None,
        finish_long_operation=lambda *_args,**_kwargs:None,
        request_long_operation_cancel=lambda *_args,**_kwargs:None,
    )
    dialog=RecycleBinDialog(state); dialog.show(); settle(app,80)
    screens=[capture(app,dialog,"1080p_recycle_empty",1180,760)]

    image=library/"reviewed_family.png"
    pixmap=QPixmap(640,480); pixmap.fill(QColor("#2d5b73")); pixmap.save(str(image))
    image.with_suffix(".tags.json").write_text('{"schema_version":7}',encoding="utf-8")
    image.with_suffix(".txt").write_text("synthetic caption",encoding="utf-8")
    active=recycle.apply_recycle(recycle.preview_recycle(image,source_root=library))
    for index in range(29):
        recycle.store.save(RecycleRecord(
            f"recycle_visual_{index:03d}","active","image",
            str(library/f"archived_{index:03d}.png"),
            str(recycle_root/"items"/f"archived_{index:03d}.png"),
            source_root=str(library),relative_path=f"archived_{index:03d}.png",
            recycled_at=f"2026-08-29T01:{index:02d}:00+00:00",
        ))
    recycle.store.save(RecycleRecord(
        "recycle_visual_uncertain","recovery_required","image",
        str(library/"identity_uncertain.png"),
        str(recycle_root/"items"/"identity_uncertain.png"),
        source_root=str(library),relative_path="identity_uncertain.png",
        recycled_at="2026-08-29T02:00:00+00:00",
        recovery="Recorded file identity or recovery authority needs attention.",
    ))
    dialog.refresh_records(); settle(app,80)
    uncertain_row=next(
        row for row in range(dialog.records.rowCount())
        if dialog.records.item(row,4).text()=="Recovery Required"
    )
    dialog.records.selectRow(uncertain_row); settle(app,40)
    if dialog.purge_button.isEnabled() or "Page 1 of 3" not in dialog.page_label.text():
        raise RuntimeError("Recycle review does not page large results or fail closed for uncertain recovery identity.")
    screens.append(capture(app,dialog,"1080p_recycle_paged_recovery_held",1180,760))

    audit=root/"audit"; audit.mkdir()
    (audit/"missing.tags.json").write_text("{}",encoding="utf-8")
    (audit/"unknown.heic").write_bytes(b"unsupported")
    (audit/"unknown.txt").write_text("caption",encoding="utf-8")
    (audit/"Photo.PNG").write_bytes(b"supported")
    (audit/"photo.txt").write_text("caption",encoding="utf-8")
    (audit/"shared.png").write_bytes(b"one")
    (audit/"shared.jpg").write_bytes(b"two")
    (audit/"shared.xmp").write_text("xmp",encoding="utf-8")
    dialog._audit_report=OrphanCompanionAuditor().scan((audit,))
    dialog.tabs.setCurrentIndex(1); dialog.render_audit(); settle(app,80)
    if dialog.audit_table.rowCount()!=4 or "made no changes" not in dialog.audit_status.text():
        raise RuntimeError("Orphan audit does not expose the complete report-only classification state.")
    screens.append(capture(app,dialog,"1080p_orphan_companion_report",1180,760))

    confirmation={}
    def retain_confirmation(title,text,detail,accept_label,**_options):
        confirmation.update(title=title,text=text,detail=detail,accept_label=accept_label)
        return False
    dialog._selected_record_ids=lambda:(active.id,)
    dialog._confirm_exact=retain_confirmation
    dialog.purge_selected()
    purge=QMessageBox(
        QMessageBox.Critical,confirmation["title"],confirmation["text"],
        QMessageBox.NoButton,dialog,
    )
    purge.addButton(confirmation["accept_label"],QMessageBox.DestructiveRole)
    cancel=purge.addButton(QMessageBox.Cancel); purge.setDefaultButton(cancel); purge.setEscapeButton(cancel)
    purge.setDetailedText(confirmation["detail"])
    purge.show(); settle(app,40)
    details=next((button for button in purge.findChildren(QAbstractButton) if "Details" in button.text()),None)
    if details is not None:details.click(); settle(app,60)
    if purge.defaultButton() is not cancel or purge.escapeButton() is not cancel:
        raise RuntimeError("Permanent deletion no longer defaults and escapes to Cancel.")
    screens.append(capture(app,purge,"1080p_recycle_permanent_delete_exact_preview",1040,720))
    purge.close(); dialog.close()
    return screens


def capture_duplicate_finder(app,training_only=False):
    """Synthetic supported-1080p gate for DUP-01 comparison and safety state."""
    apply_theme(app,"dark",False)
    from PIL import Image,ImageDraw,PngImagePlugin
    from core import (
        BackgroundJobManager,DuplicateDecisionStore,DuplicateFinderService,
        DuplicateIndex,relation_between,
    )
    root=UI_TEST_USER_DATA/"duplicate-visual"; library=root/"library"
    recycle_root=root/"recycle"; library.mkdir(parents=True,exist_ok=True); recycle_root.mkdir(parents=True,exist_ok=True)
    first=library/"reviewed_reference.png"
    image=Image.new("RGB",(960,720),(37,81,140)); draw=ImageDraw.Draw(image)
    draw.rectangle((80,70,850,640),outline=(245,215,35),width=34)
    draw.ellipse((210,150,570,540),fill=(210,40,92)); draw.line((30,680,900,35),fill=(25,230,170),width=28)
    image.save(first)
    exact=library/"byte_identical_copy.png"; exact.write_bytes(first.read_bytes())
    metadata=library/"same_pixels_new_metadata.png"; pnginfo=PngImagePlugin.PngInfo(); pnginfo.add_text("Comment","Synthetic Metadata-only difference"); image.save(metadata,pnginfo=pnginfo)
    crop=library/"center_crop_variant.png"; image.crop((120,90,840,630)).resize((960,720)).save(crop)
    first.with_suffix(".tags.json").write_text('{"schema_version":6,"global_tags":{"other":["synthetic reviewed"]},"plain_language":["A synthetic reviewed comparison image with geometric shapes."]}',encoding="utf-8")
    profile=LibraryProfile.create("Synthetic Library",library,LibraryRole.LOCAL_ONLY,stable_id="library-duplicate-visual")
    settings=AppSettings(recycle_directory=str(recycle_root),gallery_page_size=12)
    settings.set_library_registry(LibraryProfileRegistry((profile,)),active_library_id=profile.stable_id)
    manager=SimpleNamespace(readable_images=[first,exact,metadata,crop],validated_records={},index=None)
    dataset=SimpleNamespace(
        readable_images=[first,exact,metadata,crop],
        scoped_profile_managers=lambda:((profile,manager),),
        profile_manager=lambda identity:(profile,manager) if identity==profile.stable_id else (None,None),
        library_availability=lambda _identity:"current",
    )
    moves=MoveHistoryService(root/"user"/"move_history.json")
    duplicates=DuplicateFinderService(
        DuplicateIndex(root/"cache"/"duplicate_fingerprints.sqlite3"),
        DuplicateDecisionStore(root/"user"/"duplicate_decisions.json"),
    )
    state=SimpleNamespace(
        settings=settings,dataset=dataset,knowledge=None,
        jobs=BackgroundJobManager(limits={"cpu":1,"io":1}),moves=moves,
        recycle=RecycleBinService(settings,moves,root/"user"/"recycle_records"),
        duplicates=duplicates,
    )
    dialog=DuplicateFinderDialog(
        state,current_paths=(first,exact,metadata,crop),selected_paths=(first,exact),
        current_library_id=profile.stable_id,
    )
    scope=dialog._build_scope_value()
    report=duplicates.search(scope,lower_similarity=88,upper_similarity=100)
    if training_only:
        dialog.close()
        scope=replace(scope,id="training-visual",label="Frozen training plan: 4 images")
        dialog=DuplicateFinderDialog(state,frozen_scope=scope)
        dialog._search_complete(report); dialog.show(); settle(app,240)
        if (dialog.scope.isEnabled() or dialog.resolve.isEnabled()
                or dialog.left_choice_panel.isVisible() or dialog.right_choice_panel.isVisible()):
            raise RuntimeError("Frozen training comparison lost its scope or no-image-write boundary.")
        screens=[capture(app,dialog,"1080p_training_duplicate_comparison",1320,900)]
        dialog.close(); return screens
    dialog._search_complete(report); dialog.show(); settle(app,240)
    group=dialog._active_group()
    if group is None or len(group.member_identities)<3:
        raise RuntimeError("Duplicate visual fixture did not build the exact/pixel/similar review set.")
    records=[report.records[value] for value in group.member_identities]
    exact_pair=next(
        (first_record,second_record)
        for position,first_record in enumerate(records)
        for second_record in records[position+1:]
        if relation_between(first_record,second_record).kind=="byte_exact"
    )
    dialog.left_choice.setCurrentIndex(dialog.left_choice.findData(exact_pair[0].identity))
    dialog.right_choice.setCurrentIndex(dialog.right_choice.findData(exact_pair[1].identity))
    dialog.reference.setCurrentIndex(dialog.reference.findData(exact_pair[0].identity))
    dialog._selected={str(exact_pair[1].path)}; dialog._update_actions(); settle(app,100)
    if not dialog.recycle.isEnabled() or "Byte-identical" not in dialog.pair_evidence.text():
        raise RuntimeError("Duplicate review lost explicit reference/removal gating or exact evidence.")
    screens=[capture(app,dialog,"1080p_duplicate_exact_pixel_similarity_review",1320,900)]
    dialog.details_toggle.setChecked(True); dialog.lower.setValue(88)
    dialog.right_choice.setCurrentIndex(dialog.right_choice.findData(records[-1].identity)); settle(app,100)
    screens.append(capture(app,dialog,"1080p_duplicate_linked_comparison_and_safe_actions",1320,900))
    dialog.close(); return screens


def capture_duplicate_preflight(app):
    """Synthetic supported-1080p gate for DUP-02's held preparation flow."""
    apply_theme(app,"dark",False)
    from PIL import Image,ImageDraw
    from core import (
        AppSettings,BackgroundJobManager,DuplicateDecisionStore,
        DuplicateFinderService,DuplicateIndex,LibraryProfile,
        LibraryProfileRegistry,LibraryRole,
    )
    from core.duplicate_preflight import (
        DuplicatePreflightLibrarySource,DuplicatePreflightScopePlan,
    )
    from qt_app.preparation_controls import PreparationControls
    from qt_app.preparation_impact_dialog import PreparationImpactContext

    root=UI_TEST_USER_DATA/"duplicate-preflight-visual"
    ingest=root/"ingest"; library=root/"library"; missing=root/"missing-library"
    recycle=root/"recycle"
    for value in (ingest,library,recycle):value.mkdir(parents=True,exist_ok=True)
    incoming=ingest/"incoming.png"
    image=Image.new("RGB",(960,720),(37,81,140)); draw=ImageDraw.Draw(image)
    draw.rectangle((80,70,850,640),outline=(245,215,35),width=34)
    draw.ellipse((210,150,570,540),fill=(210,40,92))
    draw.line((30,680,900,35),fill=(25,230,170),width=28)
    image.save(incoming)
    exact=library/"existing_exact_copy.png"; exact.write_bytes(incoming.read_bytes())
    profile=LibraryProfile.create(
        "Included Library",library,LibraryRole.NETWORK_SHARED,
        stable_id="library-preflight-visual",
    )
    unavailable=LibraryProfile.create(
        "Unavailable Archive",missing,LibraryRole.REMOVABLE_ARCHIVE,
        stable_id="library-preflight-unavailable",
    )
    settings=AppSettings(
        ingest_directory=str(ingest),recycle_directory=str(recycle),
        library_scope_ids=[profile.stable_id,unavailable.stable_id],
    )
    settings.set_library_registry(
        LibraryProfileRegistry((profile,unavailable)),
        active_library_id=profile.stable_id,
    )
    settings.library_scope_ids=[profile.stable_id,unavailable.stable_id]
    jobs=BackgroundJobManager(limits={"cpu":1,"io":1})
    duplicates=DuplicateFinderService(
        DuplicateIndex(root/"cache"/"duplicate_fingerprints.sqlite3"),
        DuplicateDecisionStore(root/"user"/"duplicate_decisions.json"),
    )
    state=SimpleNamespace(
        settings=settings,jobs=jobs,duplicates=duplicates,knowledge=None,
        recycle=SimpleNamespace(),
    )
    plan=DuplicatePreflightScopePlan(
        (incoming,),ingest,(
            DuplicatePreflightLibrarySource(
                profile.stable_id,profile.name,Path(profile.root),"current",[exact],
            ),
            DuplicatePreflightLibrarySource(
                unavailable.stable_id,unavailable.name,Path(unavailable.root),
                "unavailable",[missing/"remembered_missing.png"],
            ),
        ),
    )
    context=DuplicatePreflightContext(state,plan,lambda:True,lambda _prepared:True)
    impact=PreparationImpactContext((incoming,),jobs,SimpleNamespace(),lambda:True)
    controls=PreparationControls(settings,inline_options=False)
    controls.impact_context_provider=lambda:impact
    controls.duplicate_preflight_runner=lambda *_args,**_kwargs:False
    controls.set_scope(
        1,button_text="Prepare Selected (1)",
        description="1 explicitly selected incoming image",
    )
    options,_editor=controls.create_options_dialog()
    options.show(); settle(app,60)
    screens=[capture(
        app,options,"1080p_preparation_steps_before_duplicates",900,760,
    )]
    options.choice_sections.setCurrentIndex(1)
    options.duplicate_preflight_check.setChecked(True)
    settle(app,60)
    screens.append(capture(
        app,options,"1080p_duplicate_preflight_exact_configuration",900,760,
    ))
    options.duplicate_preflight_similar.setChecked(True); settle(app,40)
    screens.append(capture(
        app,options,"1080p_duplicate_preflight_visual_opt_in",900,760,
    ))
    options.close(); controls.close()

    with patch.object(DuplicatePreflightDialog,"start_check",lambda self:None):
        progress=DuplicatePreflightDialog(context)
    progress.progress.show()
    set_progress_bar(
        progress.progress,37,100,
        detail="Fingerprinting included Dataset images 37 of 100",
    )
    progress.status.setText(
        "Fingerprinting included Dataset images 37 of 100; unchanged cache rows are reused."
    )
    progress.show(); settle(app,40)
    screens.append(capture(
        app,progress,"1080p_duplicate_preflight_progress",860,620,
    ))
    progress.close()

    summary=DuplicatePreflightDialog(context)
    summary.show()
    deadline=time.perf_counter()+12
    while (
        (summary._task is not None or summary.report is None)
        and time.perf_counter()<deadline
    ):
        app.processEvents(); time.sleep(.01); app.processEvents()
    if summary._task is not None or summary.report is None:
        raise RuntimeError(
            "Duplicate preflight visual fixture did not finish the synthetic check."
        )
    if not summary.continue_button.isEnabled() or not summary.review_button.isEnabled():
        raise RuntimeError(
            "Duplicate preflight summary lost explicit continue or review actions."
        )
    screens.append(capture(
        app,summary,"1080p_duplicate_preflight_summary",860,620,
    ))
    review=DuplicateFinderDialog(
        state,frozen_scope=summary.prepared.scope,frozen_mode="preflight",
        initial_report=summary.report,include_similar=False,
        incoming_identities=summary.prepared.incoming_identities,
        frozen_currentness=lambda:True,
    )
    review.show(); settle(app,160)
    if review.training_mode or review.scope.isEnabled() or review.resolve.isHidden():
        raise RuntimeError(
            "Preflight handoff confused the canonical review with training mode."
        )
    screens.append(capture(
        app,review,"1080p_duplicate_preflight_canonical_handoff",1320,900,
    ))
    review.close(); summary.close()
    if not jobs.shutdown(wait=True):
        raise RuntimeError("Duplicate preflight visual jobs did not stop cleanly.")
    return screens


def main():
    global _ACTIVE_VISUAL_WINDOW,_OUTPUT_OWNED
    parser=argparse.ArgumentParser(description="Capture CollectiGen Qt visual regression views. The default is a fast main-page smoke pass.")
    parser.add_argument("--full",action="store_true",help="Run the slow dialog, state, and secondary-tab matrix used for release/layout gates.")
    parser.add_argument("--extended",action="store_true",help="With --full, also capture 1440p/scaled-4K and native-4K main pages.")
    parser.add_argument("--relationship-workbench",action="store_true",help="Capture only the task-focused relationship batch and preview views.")
    parser.add_argument("--removed-vocabulary",action="store_true",help="Capture only the Removed Vocabulary recovery and legacy-history views.")
    parser.add_argument("--character-tag-links",action="store_true",help="Capture only status-specific Character Tag Link review views.")
    parser.add_argument("--default-workflows",action="store_true",help="Capture only shipped-value reset and future-default proposal views.")
    parser.add_argument("--vocabulary-category",action="store_true",help="Capture only the new-Tag missing-category creation workflow.")
    parser.add_argument("--public-about",action="store_true",help="Capture only the dark About view used by public media.")
    parser.add_argument("--settings-recovery",action="store_true",help="Capture only the pre-startup invalid-settings recovery decision.")
    parser.add_argument("--activity-progress",action="store_true",help="Capture only the shared activity timing and ETA state.")
    parser.add_argument("--ai-baseline",action="store_true",help="Capture only the privacy-safe installed local AI review.")
    parser.add_argument("--settings-discovery",action="store_true",help="Capture Setup and Automation section navigation, settings search, and shared policy entries.")
    parser.add_argument("--automation-policy-layout",action="store_true",help="Capture focused AI/Prepare and organization editor tabs with fixed saves.")
    parser.add_argument("--ai-overview",action="store_true",help="Capture focused reusable-policy ownership and contextual evidence-import views.")
    parser.add_argument("--ai-tabs",action="store_true",help="Capture the aligned AI Tags and Descriptions settings tabs.")
    parser.add_argument("--ai-components",action="store_true",help="Capture the AI capability actions and per-component manager.")
    parser.add_argument("--onboarding-ai",action="store_true",help="Capture only the first-run combined AI setup and runtime-unavailable states.")
    parser.add_argument("--design-language",action="store_true",help="Capture the shared status/action and empty-workspace language in dark mode.")
    parser.add_argument("--ingest-inspector",action="store_true",help="Capture the Ingest Summary and conditional Quick Review states at supported 1080p.")
    parser.add_argument("--dataset-layout",action="store_true",help="Capture compact Dataset Browse library and Focused review layouts at supported 1080p.")
    parser.add_argument("--library-move-protection",action="store_true",help="Capture the single exact organization move plan retained after destination choice.")
    parser.add_argument("--dataset-correction",action="store_true",help="Capture the Dataset-owned matching-image correction preview.")
    parser.add_argument("--source-correction",action="store_true",help="Capture paired Tag, Training TXT description, and managed-Metadata source corrections.")
    parser.add_argument("--training-caption-projection",action="store_true",help="Capture the Dataset-owned automatic training-caption rule diagnostic.")
    parser.add_argument("--training-candidate-plan",action="store_true",help="Capture the read-only training goal and selected-candidate plan.")
    parser.add_argument("--preparation-impact",action="store_true",help="Capture exact-scope policy impact and its read-only failure states.")
    parser.add_argument("--training-txt-export",action="store_true",help="Capture the Training TXT destination choice and protected adjacent exact plan.")
    parser.add_argument("--metadata-backup",action="store_true",help="Capture the Metadata protection, exact managed-field plan, and per-image result.")
    parser.add_argument("--knowledge-maintenance",action="store_true",help="Capture Tag Encyclopedia-owned System Knowledge maintenance.")
    parser.add_argument("--knowledge-rules-handoff",action="store_true",help="Capture the Tag Encyclopedia to Rules conflict workflow at 1080p.")
    parser.add_argument("--automation-rule-selection",action="store_true",help="Capture the Rules table multi-selection and complete-scope actions.")
    parser.add_argument("--recycle-recovery",action="store_true",help="Capture only the Recycle Bin, orphan audit, and permanent-delete review states.")
    parser.add_argument("--duplicates",action="store_true",help="Capture only the duplicate/similarity comparison and safe-resolution states.")
    parser.add_argument("--duplicate-preflight",action="store_true",help="Capture only the Ingest duplicate-preflight configuration, progress, summary, and handoff states.")
    parser.add_argument("--output",type=Path,default=OUTPUT,help="Write this run's report and captures to an unused directory. The default is a unique directory under logs/qt_ui_visuals.")
    options=parser.parse_args()
    if options.extended and not options.full: parser.error("--extended requires --full")
    focused_scopes=sum((options.relationship_workbench,options.removed_vocabulary,options.character_tag_links,options.default_workflows,options.vocabulary_category,options.public_about,options.settings_recovery,options.activity_progress,options.ai_baseline,options.ai_overview,options.ai_tabs,options.ai_components,options.onboarding_ai,options.design_language,options.ingest_inspector,options.dataset_layout,options.library_move_protection,options.dataset_correction,options.source_correction,options.training_caption_projection,options.training_candidate_plan,options.training_txt_export,options.metadata_backup,options.knowledge_maintenance,options.knowledge_rules_handoff,options.automation_rule_selection,options.recycle_recovery,options.duplicates,options.duplicate_preflight))
    focused_scopes+=int(options.preparation_impact)+int(options.automation_policy_layout)+int(options.settings_discovery)
    if focused_scopes>1 or focused_scopes and (options.full or options.extended):
        parser.error("Focused visual scopes cannot be combined with each other, --full, or --extended")
    print(
        "Visual scope: full release matrix (slow; can take several minutes)."
        if options.full else "Visual scope: 1080p main pages (fast smoke pass). Use --full selectively for layout/release gates."
        if not focused_scopes else
        "Visual scope: relationship workbench 1080p views only."
        if options.relationship_workbench else
        "Visual scope: Removed Vocabulary 1080p views only."
        if options.removed_vocabulary else
        "Visual scope: Character Tag Link 1080p views only."
        if options.character_tag_links else
        "Visual scope: shipped-value reset and future-default proposal views only."
        if options.default_workflows else
        "Visual scope: new-Tag missing-category 1080p views only."
        if options.vocabulary_category else
        "Visual scope: settings-recovery 1080p decision only."
        if options.settings_recovery else
        "Visual scope: shared activity timing 1080p state only."
        if options.activity_progress else
        "Visual scope: installed local AI 1080p review only."
        if options.ai_baseline else
        "Visual scope: Setup and Automation discoverability at 1080p only."
        if options.settings_discovery else
        "Visual scope: focused Automation policy layout at 1080p only."
        if options.automation_policy_layout else
        "Visual scope: reusable-policy ownership and contextual evidence import at 1080p only."
        if options.ai_overview else
        "Visual scope: aligned AI Tags and Descriptions settings at 1080p only."
        if options.ai_tabs else
        "Visual scope: AI component actions and manager at 1080p only."
        if options.ai_components else
        "Visual scope: first-run combined AI setup at 1080p only."
        if options.onboarding_ai else
        "Visual scope: shared status/action and empty-workspace language in dark mode."
        if options.design_language else
        "Visual scope: Ingest Summary and conditional Quick Review at supported 1080p."
        if options.ingest_inspector else
        "Visual scope: compact Dataset Browse library and Focused review layouts."
        if options.dataset_layout else
        "Visual scope: concise library destination choice and exact move plan."
        if options.library_move_protection else
        "Visual scope: Dataset matching-image correction preview at 1080p only."
        if options.dataset_correction else
        "Visual scope: paired, description, and managed-Metadata source corrections at 1080p only."
        if options.source_correction else
        "Visual scope: Dataset automatic training-caption diagnostic at 1080p only."
        if options.training_caption_projection else
        "Visual scope: read-only training goal and selected-candidate plan at 1080p only."
        if options.training_candidate_plan else
        "Visual scope: scoped preparation policy impact and failure states."
        if options.preparation_impact else
        "Visual scope: Training TXT destination and protected adjacent plan at 1080p only."
        if options.training_txt_export else
        "Visual scope: Metadata protection, exact plan, and result at 1080p only."
        if options.metadata_backup else
        "Visual scope: Tag Encyclopedia System Knowledge maintenance at 1080p only."
        if options.knowledge_maintenance else
        "Visual scope: Tag Encyclopedia to Rules conflict workflow at 1080p only."
        if options.knowledge_rules_handoff else
        "Visual scope: Rules table multi-selection at 1080p only."
        if options.automation_rule_selection else
        "Visual scope: Recycle Bin and orphan recovery at 1080p only."
        if options.recycle_recovery else
        "Visual scope: duplicate/similarity comparison and safe resolution at 1080p only."
        if options.duplicates else
        "Visual scope: Ingest duplicate preflight configuration, progress, summary, and handoff at 1080p only."
        if options.duplicate_preflight else
        "Visual scope: public dark About view only."
    ,flush=True)
    claim_output_directory(OUTPUT)
    _OUTPUT_OWNED=True
    print(f"Visual output: {OUTPUT}",flush=True)
    assert_test_paths_isolated()
    visual_default_relationships=(
        UI_TEST_USER_DATA.parent/"defaults"/"relationships.json"
    )
    visual_default_relationships.parent.mkdir(parents=True,exist_ok=True)
    visual_default_relationships.write_bytes(
        (DEFAULTS_DIR/"relationships.json").read_bytes()
    )
    started=time.perf_counter(); last_checkpoint=started
    report={
        "schema_version":2,"status":"running","scope":"full" if options.full else "main_pages",
        "extended":options.extended,"started_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "synthetic_fixture":True,"privacy_safe":True,
        "test_capabilities":{
            "private_maintainer_promotion":PRIVATE_MAINTAINER_PROMOTION_AVAILABLE,
        },
        "omitted_private_maintainer_views":list(
            () if PRIVATE_MAINTAINER_PROMOTION_AVAILABLE else PRIVATE_MAINTAINER_VIEWS
        ),
        "phase_timings":[],"screens":[],
        **build_test_evidence(ROOT,VERSION,Path(__file__)),
    }
    (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    def checkpoint(name):
        nonlocal last_checkpoint
        assert_test_paths_isolated()
        now=time.perf_counter(); elapsed=now-last_checkpoint; last_checkpoint=now
        report["phase_timings"].append({"phase":name,"seconds":round(elapsed,3),"captures":len(report["screens"])})
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":"running","last_phase":name,"elapsed_seconds":round(now-started,3),"captures":len(report["screens"])},indent=2)+"\n",encoding="utf-8")
        print(f"Visual phase: {name} ({elapsed:.2f}s, {len(report['screens'])} captures)",flush=True)
    app=QApplication(sys.argv); app.setStyle("Fusion"); app.setStyleSheet(APP_STYLESHEET)
    if os.name=="nt" and app.platformName()=="offscreen":
        # Qt's Windows offscreen backend does not discover native fonts. Keep
        # generated captures readable and record the exact rendering inputs.
        from tools.test_evidence import file_sha256
        font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
        font_files=[font_root/name for name in ("segoeui.ttf","segoeuib.ttf")]
        for font_path in font_files:
            if QFontDatabase.addApplicationFont(str(font_path))<0:
                raise RuntimeError(f"Visual font could not be loaded: {font_path.name}")
        app.setFont(QFont("Segoe UI",10))
        if not QFontMetrics(app.font()).inFontUcs4(ord("A")):
            raise RuntimeError("Visual font cannot render ordinary interface text.")
        report["rendering_font"]={"family":"Segoe UI","point_size":10,
            "files_sha256":{path.name:file_sha256(path) for path in font_files}}
    if options.settings_discovery:
        report["scope"]="settings_discovery"
        report["screens"]=capture_settings_discovery(app)
        drain_visual_background_work(app)
        report["requested_screens"]=[screen["name"] for screen in report["screens"]]
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if not report["issue_count"] and len(report["screens"])>=20 else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} settings discovery views; layout issues: {report['issue_count']}")
        if report["status"]!="passed":raise RuntimeError("Settings discovery visual gate failed")
        return
    if options.preparation_impact:
        report["scope"]="preparation_impact"
        report["requested_screens"]=[
            "1080p_preparation_impact_options", "1080p_preparation_impact_scope",
            "1080p_preparation_impact_review_dark", "narrow_preparation_impact_unavailable",
            "1080p_preparation_impact_stale",
        ]
        report["screens"]=capture_preparation_impact_views(app)
        drain_visual_background_work(app)
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if not report["issue_count"] and len(report["screens"])==5 else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} preparation impact views in {OUTPUT}")
        if report["status"]!="passed":raise RuntimeError("Preparation impact visual gate failed")
        return
    if options.onboarding_ai:
        report["scope"]="onboarding_ai"
        report["requested_screens"]=[
            "1080p_onboarding_ai_single_setup_path",
            "1080p_onboarding_ai_next_guard",
            "1080p_onboarding_ai_runtime_unavailable",
            "1080p_onboarding_ai_runtime_next_guard",
        ]
        report["screens"].extend(capture_onboarding_ai_setup(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==4
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],
            "elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),
            "issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(
            f"Captured {len(report['screens'])} onboarding AI views in {OUTPUT}"
        )
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("Onboarding AI visual gate reported layout issues.")
        return
    if options.duplicates:
        report["scope"]="duplicates"
        report["requested_screens"]=[
            "1080p_duplicate_exact_pixel_similarity_review",
            "1080p_duplicate_linked_comparison_and_safe_actions",
        ]
        report["screens"].extend(capture_duplicate_finder(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=("passed" if not report["issue_count"] and len(report["screens"])==2 else "failed")
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],"elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),"issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} duplicate-review views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":raise RuntimeError("Duplicate-review visual gate reported layout issues.")
        return
    if options.duplicate_preflight:
        report["scope"]="duplicate_preflight"
        report["requested_screens"]=[
            "1080p_preparation_steps_before_duplicates",
            "1080p_duplicate_preflight_exact_configuration",
            "1080p_duplicate_preflight_visual_opt_in",
            "1080p_duplicate_preflight_progress",
            "1080p_duplicate_preflight_summary",
            "1080p_duplicate_preflight_canonical_handoff",
        ]
        report["screens"].extend(capture_duplicate_preflight(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==6
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        print(
            f"Captured {len(report['screens'])} duplicate-preflight views in {OUTPUT}"
        )
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("Duplicate-preflight visual gate reported layout issues.")
        return
    if options.recycle_recovery:
        report["scope"]="recycle_recovery"
        report["requested_screens"]=[
            "1080p_recycle_empty","1080p_recycle_paged_recovery_held",
            "1080p_orphan_companion_report",
            "1080p_recycle_permanent_delete_exact_preview",
        ]
        report["screens"].extend(capture_recycle_recovery(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==4
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],"elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),"issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} recycle/recovery views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("Recycle/recovery visual gate reported layout issues.")
        return
    if options.library_move_protection:
        report["scope"]="library_move"
        report["requested_screens"]=[
            "1080p_choose_named_library",
            "1080p_library_move_exact_plan",
        ]
        report["screens"].extend(capture_library_move_protection(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==2
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],
            "elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),
            "issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(
            f"Captured {len(report['screens'])} exact organization move view in {OUTPUT}"
        )
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError(
                "Exact organization move visual gate reported layout issues."
            )
        return
    if options.dataset_layout:
        report["scope"]="dataset_layout"
        report["requested_screens"]=[
            "1080p_dataset_browse_compact_layout",
            "1080p_dataset_focused_compact_layout",
            "1080p_dataset_training_goal",
            "1080p_dataset_generation_goal",
            "1080p_dataset_generation_selected_scope",
            "1080p_concept_create",
            "1080p_concept_members",
            "1080p_dataset_compact_icon_navigation",
            "1080p_dataset_legacy_hidden_recovery",
            "1080p_dataset_summary_hidden",
            "1080p_ingest_summary_hidden",
            "narrow_dataset_gallery",
            "narrow_dataset_inspector_actions",
        ]
        report["screens"].extend(capture_dataset_compact_layouts(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==len(report["requested_screens"])
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],
            "elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),
            "issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(
            f"Captured {len(report['screens'])} Dataset responsive-layout views in {OUTPUT}"
        )
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError(
                "Dataset compact-layout visual gate reported layout issues."
            )
        return
    if options.knowledge_rules_handoff:
        report["scope"]="knowledge_rules_handoff"
        report["requested_screens"]=[
            "1080p_tag_rules_details","1080p_tag_rules_scoped_match",
            "1080p_tag_rules_rule_editor","1080p_tag_rules_save_retry",
            "1080p_tag_rules_saved","1080p_tag_rules_return",
            "1080p_tag_rules_no_match_details",
            "1080p_tag_rules_no_match",
        ]
        report["screens"].extend(capture_knowledge_rules_handoff(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==8
            else "failed"
        )
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],"elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),"issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} Tag-to-Rules views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("Tag-to-Rules visual gate reported layout issues.")
        return
    if options.automation_rule_selection:
        report["scope"]="automation_rule_selection"
        report["requested_screens"]=["1080p_automation_rules_goals",
                                     "1080p_automation_screen_incoming",
                                     "1080p_automation_caption_suggestions",
                                     "1080p_automation_screen_after_caption_suggestions",
                                     "1080p_automation_screen_editor",
                                     "1080p_automation_screen_tag_picker",
                                     "1080p_automation_screen_retry",
                                     "1080p_automation_screen_saved",
                                     "1080p_automation_screen_edit_cancelled",
                                     "1080p_automation_screen_stale_refusal",
                                     "1080p_automation_screen_reopened_current",
                                     "1080p_automation_screen_reconciled_saved",
                                     "1080p_automation_cross_store_hold",
                                     "1080p_automation_rule_multi_selection",
                                     "1080p_automation_conflicts_loading",
                                     "1080p_automation_conflicts_retry"]
        report["screens"].extend(capture_automation_rule_multi_selection(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==len(report["requested_screens"])
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],
            "elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),
            "issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(
            f"Captured {len(report['screens'])} Automation rule-selection and loading views in {OUTPUT}"
        )
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError(
                "Automation rule-selection visual gate reported layout issues."
            )
        return
    if options.knowledge_maintenance:
        report["scope"]="knowledge_maintenance"
        report["requested_screens"]=["1080p_knowledge_system_knowledge"]
        report["screens"].extend(capture_knowledge_maintenance(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==1
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],
            "elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),
            "issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(
            f"Captured {len(report['screens'])} Knowledge maintenance view in {OUTPUT}"
        )
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError(
                "Knowledge maintenance visual gate reported layout issues."
            )
        return
    if options.dataset_correction:
        report["scope"]="dataset_correction"
        report["requested_screens"]=[
            "1080p_dashboard_no_tag_updates","1080p_dashboard_pending_tag_updates",
            "1080p_image_tag_maintenance","1080p_image_tag_maintenance_empty",
            "1080p_dashboard_tag_recovery","1080p_dataset_without_maintenance_tab",
        ]
        report["screens"].extend(capture_dataset_correction(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==6
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],
            "elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),
            "issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(
            f"Captured {len(report['screens'])} Dataset correction view in {OUTPUT}"
        )
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError(
                "Dataset correction visual gate reported layout issues."
            )
        return
    if options.metadata_backup:
        report["scope"]="metadata_backup"
        report["requested_screens"]=[
            "1080p_metadata_backup_protection",
            "1080p_metadata_backup_plan",
            "1080p_metadata_backup_result",
        ]
        report["screens"].extend(capture_metadata_backup_plan(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==3
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],
            "elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),
            "issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(
            f"Captured {len(report['screens'])} Metadata backup views in {OUTPUT}"
        )
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError(
                "Metadata backup visual gate reported layout issues."
            )
        return
    if options.training_candidate_plan:
        report["scope"]="training_candidate_plan"
        report["requested_screens"]=[
            "1080p_training_candidate_goal",
            "1080p_training_candidate_goal_customized",
            "1080p_training_candidate_goal_selected_scope",
            "narrow_training_candidate_goal_matching_scope",
            "narrow_image_knowledge_summary_compact",
            "narrow_image_knowledge_summary_expanded",
            "1080p_training_candidate_plan",
            "1080p_training_caption_review",
            "1080p_training_caption_review_context",
            "narrow_training_caption_review_paged",
            "1080p_training_caption_review_held",
            "1080p_training_similarity_unavailable",
            "1080p_training_similarity_cached",
            "narrow_training_similarity_partial",
            "1080p_training_duplicate_comparison",
            "1080p_training_candidate_refreshing",
            "1080p_training_candidate_refresh_retry",
            "1080p_training_candidate_dataset_evidence",
            "1080p_training_candidate_permission_evidence",
            "1080p_training_candidate_setup",
            "1080p_training_candidate_configuration",
            "1080p_model_resources_empty",
            "1080p_model_resource_inspected",
            "1080p_training_configuration_model_identity",
            "1080p_model_resources_registered",
            "1080p_model_resource_changed",
            "1080p_training_candidate_configuration_advanced",
            "1080p_training_candidate_permission_disposition",
            "1080p_training_candidate_override",
            "1080p_training_candidate_draft_picker",
            "1080p_training_package_destination",
            "1080p_training_package_exact_preview",
            "1080p_training_package_source_neutral_preview",
            "1080p_training_package_verified_result",
            "1080p_trainer_preview_readiness",
            "1080p_trainer_preview_recipe",
            "1080p_trainer_preview_captions",
            "1080p_trainer_preview_differences",
            "1080p_trainer_preview_configuration",
            "1080p_trainer_preview_changed_recipe",
            "1080p_trainer_preview_stale_package",
            "1080p_training_package_recovery_attention",
            "1080p_training_package_comparison",
        ]
        report["screens"].extend(capture_training_candidate_plan(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"]
            and len(report["screens"])==len(report["requested_screens"])
            and {screen["name"] for screen in report["screens"]}==set(report["requested_screens"])
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],
            "elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),
            "issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(
            f"Captured {len(report['screens'])} training candidate plan views in {OUTPUT}"
        )
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError(
                "Training candidate plan visual gate reported layout issues."
            )
        return
    if options.training_txt_export:
        report["scope"]="training_txt_export"
        report["requested_screens"]=[
            "1080p_training_txt_export_destination",
            "1080p_training_txt_export_plan",
            "1080p_training_profile_manager_legacy",
        ]
        report["screens"].extend(capture_training_txt_export_plan(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==3
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],
            "elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),
            "issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(
            f"Captured {len(report['screens'])} Training TXT export views in {OUTPUT}"
        )
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError(
                "Training TXT export visual gate reported layout issues."
            )
        return
    if options.source_correction:
        report["scope"]="source_correction"
        report["requested_screens"]=[
            "1080p_source_correction_paired_preview",
            "1080p_source_correction_paired_result",
            "1080p_source_correction_txt_description",
            "1080p_source_correction_managed_metadata",
            "1080p_source_correction_metadata_result",
            "1080p_source_correction_editor_tags",
            "1080p_source_correction_editor_descriptions",
        ]
        report["screens"].extend(capture_source_correction(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==7
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],
            "elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),
            "issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(
            f"Captured {len(report['screens'])} source-correction views in {OUTPUT}"
        )
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError(
                "Source-correction visual gate reported layout issues."
            )
        return
    if options.training_caption_projection:
        report["scope"]="training_caption_projection"
        report["requested_screens"]=[
            "1080p_dataset_caption_rule_effects",
            "1080p_dataset_caption_rule_effects_running",
            "1080p_dataset_caption_rule_effects_resolved",
            "1080p_dataset_caption_rule_effects_conflict",
            "1080p_dataset_exact_training_exclusion",
            "1080p_dataset_training_inspector",
            "1080p_dataset_training_inspector_decisions",
        ]
        report["screens"].extend(capture_training_caption_projection(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==7
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],
            "elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),
            "issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(
            f"Captured {len(report['screens'])} Dataset caption diagnostic views in {OUTPUT}"
        )
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError(
                "Dataset caption diagnostic visual gate reported layout issues."
            )
        return
    if options.ingest_inspector:
        report["scope"]="ingest_inspector"
        report["requested_screens"]=[
            "1080p_ingest_summary_ready_without_review",
            "1080p_ingest_summary_readiness_details",
            "1080p_ingest_quick_review_finding",
        ]
        report["screens"].extend(capture_ingest_inspector(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==3
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],
            "elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),
            "issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(
            f"Captured {len(report['screens'])} Ingest inspector views in {OUTPUT}"
        )
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError(
                "Ingest inspector visual gate reported layout issues."
            )
        return
    if options.design_language:
        report["scope"]="design_language"
        report["requested_screens"]=[
            f"1080p_design_language_{name}_dark"
            for name in ("dashboard","ingest","dataset","review","automation","setup")
        ]
        report["requested_screens"].extend((
            "1080p_related_updates_zero_matches",
            "1080p_related_updates_pending", "1080p_related_updates_complete",
        ))
        report["screens"].extend(capture_design_language_sweep(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if not report["issue_count"] and len(report["screens"])==len(report["requested_screens"]) else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"]),"issues":report["issue_count"]},indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} design-language views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("Design-language visual gate reported layout issues.")
        return
    if options.automation_policy_layout:
        report["scope"]="automation_policy_layout"
        report["requested_screens"]=[
            "1080p_policy_ai_0","1080p_policy_ai_1","1080p_policy_ai_2","1080p_policy_ai_3",
            "1080p_policy_organization_0","1080p_policy_organization_1",
            "1080p_policy_related_tags","1080p_policy_preset_preview_dark",
            "1080p_policy_preset_preview_light","1080p_policy_preset_staged",
            "1080p_policy_readiness_unavailable","1080p_policy_discarded",
            "1080p_shared_prepare",
        ]
        report["screens"].extend(capture_automation_policy_layout(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if (
            not report["issue_count"]
            and len(report["screens"])==len(report["requested_screens"])
            and {screen["name"] for screen in report["screens"]}==set(report["requested_screens"])
        ) else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        print(json.dumps(report,indent=2))
        return 0 if report["status"]=="passed" else 1
    if options.ai_overview:
        report["scope"]="ai_overview"
        report["requested_screens"]=[
            "1080p_setup_ai_behavior_handoff",
            "1080p_setup_evidence_intake_handoff",
            "1080p_setup_library_check_handoff",
            "1080p_setup_export_content_handoff",
            "1080p_setup_organization_handoff",
            "1080p_automation_ai_behavior_preset",
            "1080p_automation_evidence_intake",
            "1080p_automation_library_checks",
            "1080p_automation_export_content",
            "1080p_automation_organization_policy",
            "1080p_automation_reusable_value_authority",
            "1080p_automation_reusable_value_migration_preview",
            "1080p_automation_reusable_value_semantic_review",
            "1080p_automation_reusable_value_authority_decision",
            "1080p_automation_conflict_rules",
            "1080p_automation_conflict_rule_editor",
            "1080p_review_conflict_guided_checks",
            "1080p_dataset_external_evidence_preview",
            "1080p_ingest_external_evidence_preview",
            "1080p_external_evidence_result",
        ]
        report["screens"].extend(capture_ai_overview_clarity(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed" if not report["issue_count"] and
            len(report["screens"])==len(report["requested_screens"]) else "failed"
        )
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"]),"issues":report["issue_count"]},indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} AI-overview views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("AI-overview visual gate reported layout issues.")
        return
    if options.ai_tabs:
        report["scope"]="ai_tabs"
        report["requested_screens"]=[
            "1080p_setup_ai_tags_consistency",
            "1080p_setup_ai_descriptions_consistency",
            "1080p_setup_ai_descriptions_advanced",
            "1080p_setup_ai_memory_on_demand",
            "1080p_setup_ai_memory_warm",
        ]
        report["screens"].extend(capture_ai_tab_consistency(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(
            len(screen["issues"]) for screen in report["screens"]
        )
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]=(
            "passed"
            if not report["issue_count"] and len(report["screens"])==6
            else "failed"
        )
        (OUTPUT/"report.json").write_text(
            json.dumps(report,indent=2)+"\n",encoding="utf-8",
        )
        (OUTPUT/"progress.json").write_text(json.dumps({
            "status":report["status"],
            "elapsed_seconds":report["elapsed_seconds"],
            "captures":len(report["screens"]),
            "issues":report["issue_count"],
        },indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} AI-tab views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("AI-tab visual gate reported layout issues.")
        return
    if options.ai_components:
        report["scope"]="ai_components"
        report["requested_screens"]=[
            "1080p_setup_ai_component_actions",
            "1080p_setup_ai_component_partial_actions",
            "1080p_choose_ai_tag_setup",
            "1080p_setup_ai_technical_inventory",
            "1080p_manage_ai_tag_components",
            "1080p_manage_ai_tag_runtime_failure",
            "1080p_setup_dependencies_standalone",
            "1080p_onboarding_wd_balanced_preset",
            "1080p_onboarding_wd_custom_preset",
            "1080p_onboarding_named_libraries",
            "1080p_onboarding_review_actions",
        ]
        report["screens"].extend(capture_ai_component_actions(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if not report["issue_count"] and len(report["screens"])==11 else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"]),"issues":report["issue_count"]},indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} AI-component views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("AI-component visual gate reported layout issues.")
        return
    if options.ai_baseline:
        report["scope"]="ai_baseline"
        report["requested_screens"]=[
            "1080p_setup_installed_ai_preflight",
            "1080p_setup_ai_baseline_evaluation",
        ]
        report["screens"].extend(capture_ai_baseline_evaluation(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if not report["issue_count"] and len(report["screens"])==2 else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"]),"issues":report["issue_count"]},indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} installed-AI views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("AI-baseline visual gate reported layout issues.")
        return
    if options.activity_progress:
        report["scope"]="activity_progress"
        report["requested_screens"]=[
            "1080p_activity_progress_eta","1080p_onboarding_setup_activity",
            "1080p_activity_task_queue",
            "1080p_activity_overall_and_concurrent","1080p_activity_overall_light",
            "1080p_activity_overall_color_blind",
            "1080p_onboarding_benchmark_failure",
            "1080p_editor_preparation_status_footer","1080p_editor_error_status_footer",
        ]
        report["screens"].extend(capture_activity_progress(app))
        drain_visual_background_work(app)
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if not report["issue_count"] and len(report["screens"])==len(report["requested_screens"]) else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"]),"issues":report["issue_count"]},indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} activity-progress views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("Activity-progress visual gate reported layout issues.")
        return
    if options.settings_recovery:
        report["scope"]="settings_recovery"
        report["requested_screens"]=["1080p_settings_recovery_required"]
        settings=AppSettings()
        settings._load_report=SettingsRecoveryReport(
            SettingsRecoveryState.DECISION_REQUIRED,
            "Synthetic visual fixture: the active settings are structurally invalid and "
            "no completely valid history snapshot is available.",
            "0"*64,128,"","",True,
        )
        dialog,_use_defaults,_close=build_settings_recovery_dialog(settings)
        dialog.show(); settle(app,60)
        report["screens"].append(capture(
            app,dialog,"1080p_settings_recovery_required",760,520,
        ))
        dialog.close()
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if not report["issue_count"] and len(report["screens"])==1 else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"]),"issues":report["issue_count"]},indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} settings-recovery view in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("Settings-recovery visual gate reported layout issues.")
        return
    if options.public_about:
        report["scope"]="public_media"
        report["requested_screens"]=["1080p_about_dark"]
        window=TagManagerWindow(); _ACTIVE_VISUAL_WINDOW=window
        apply_theme(app,"dark",False)
        about=window.about_dialog(); about.show(); settle(app,60)
        report["screens"].append(capture(app,about,"1080p_about_dark",620,300))
        about.close(); window.close()
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if not report["issue_count"] and len(report["screens"])==1 else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"]),"issues":report["issue_count"]},indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} public-media view in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("Public About visual gate reported layout issues.")
        return
    if options.relationship_workbench:
        report["scope"]="relationship_workbench"
        report["screens"].extend(capture_relationship_workbench(app))
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if not report["issue_count"] and len(report["screens"])==4 else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"]),"issues":report["issue_count"]},indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} relationship views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("Relationship workbench visual gate reported layout issues.")
        return
    if options.removed_vocabulary:
        report["scope"]="removed_vocabulary"
        report["screens"].extend(capture_removed_vocabulary(app))
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if not report["issue_count"] and len(report["screens"])==3 else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"]),"issues":report["issue_count"]},indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} Removed Vocabulary views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("Removed Vocabulary visual gate reported layout issues.")
        return
    if options.vocabulary_category:
        report["scope"]="vocabulary_category"
        report["screens"].extend(capture_vocabulary_category(app))
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if not report["issue_count"] and len(report["screens"])==3 else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"]),"issues":report["issue_count"]},indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} vocabulary Category views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("Vocabulary Category visual gate reported layout issues.")
        return
    if options.character_tag_links:
        report["scope"]="character_tag_links"
        report["screens"].extend(capture_character_tag_links(app))
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if not report["issue_count"] and len(report["screens"])==4 else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"]),"issues":report["issue_count"]},indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} Character Tag Link views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("Character Tag Link visual gate reported layout issues.")
        return
    if options.default_workflows:
        report["scope"]="default_workflows"
        report["requested_screens"]=[
            "1080p_restore_shipped_values","1080p_restore_shipped_values_advanced",
            *(() if not PRIVATE_MAINTAINER_PROMOTION_AVAILABLE else PRIVATE_MAINTAINER_VIEWS),
        ]
        report["screens"].extend(capture_default_workflows(app))
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
        report["elapsed_seconds"]=round(time.perf_counter()-started,3)
        report["status"]="passed" if not report["issue_count"] and len(report["screens"])==len(report["requested_screens"]) else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"]),"issues":report["issue_count"]},indent=2)+"\n",encoding="utf-8")
        print(f"Captured {len(report['screens'])} default-workflow views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed":
            raise RuntimeError("Default-workflow visual gate reported layout issues.")
        return
    scale_probe=GalleryScaleControl(24,168); initial_scale=scale_probe.current_data(); scale_probe.slider.setValue(max(0,scale_probe.slider.value()-1))
    if scale_probe.current_data()==initial_scale: raise RuntimeError("Gallery thumbnail slider does not change the live density.")
    range_probe=RangeCheckListWidget()
    for label in ("First","Filtered","Third","Fourth"):
        item=QListWidgetItem(label); item.setFlags(item.flags()|Qt.ItemIsUserCheckable); item.setCheckState(Qt.Unchecked); range_probe.addItem(item)
    range_probe.item(1).setHidden(True); range_probe.resize(240,180); range_probe.show(); settle(app,20)
    first_position=range_probe.visualItemRect(range_probe.item(0)).center(); first_position.setX(16)
    last_position=range_probe.visualItemRect(range_probe.item(3)).center(); last_position.setX(16)
    QTest.mouseClick(range_probe.viewport(),Qt.LeftButton,Qt.NoModifier,first_position)
    QTest.mouseClick(range_probe.viewport(),Qt.LeftButton,Qt.ShiftModifier,last_position)
    if ([range_probe.item(index).checkState() for index in range(4)]
            !=[Qt.Checked,Qt.Unchecked,Qt.Checked,Qt.Checked]):
        raise RuntimeError("Shared Shift-click checkbox ranges do not consistently skip filtered items.")
    range_probe.close()
    import qt_app.pages as setup_pages_module
    setup_pages_module.nvidia_gpu_profile=lambda _index=0:NvidiaGpuProfile(
        0,"Visual Test NVIDIA GPU",24*1024,
    )
    window=TagManagerWindow(); _ACTIVE_VISUAL_WINDOW=window; window.show(); settle(app)
    startup_ingest=OUTPUT/"startup_ingest_empty"; startup_ingest.mkdir(exist_ok=True)
    window.settings.ingest_directory=str(startup_ingest)
    window._start_ingest_refresh_once()
    if hasattr(window,"ingest_page"):
        raise RuntimeError("Startup eagerly constructed unopened Ingest.")
    window.navigation.setCurrentRow(1); settle(app)
    window.ingest_page.activate()
    deadline=time.perf_counter()+3
    while window.ingest_page._scan_task is not None and time.perf_counter()<deadline: settle(app,20)
    if window.ingest_page._loaded_folder!=str(startup_ingest.resolve()):
        raise RuntimeError("Opening Ingest did not inventory its configured folder.")
    original_registry=window.settings.library_registry()
    original_active_library_id=window.settings.active_library_id
    original_scope_ids=list(window.settings.library_scope_ids)
    window._library_scan_active=True; window._scan_cached_ready=False; window._scan_phase_label="Creating Image Knowledge"; window._update_recommended()
    if window.dashboard.recommended_button.isEnabled() or "Creating Image Knowledge" not in window.dashboard.recommended_text.text():
        raise RuntimeError("Dashboard does not align its recommendation with active first-scan initialization.")
    cached_profile=LibraryProfile.create(
        "Visual Cached Library",OUTPUT,LibraryRole.LOCAL_ONLY,
    )
    cached_registry=LibraryProfileRegistry((cached_profile,))
    window.settings.set_library_registry(
        cached_registry,active_library_id=cached_profile.stable_id,
    )
    window._refresh_library_scope_label()
    window.state.dataset.configure(
        cached_registry,preferred_library_id=cached_profile.stable_id,
    )
    cached_manager=window.state.dataset.manager(cached_profile.stable_id)
    cached_manager.root=OUTPUT
    cached_manager.images=[OUTPUT/"cached-library-image.png"]
    window._scan_cached_ready=True; window._update_recommended()
    if (not window.dashboard.recommended_button.isEnabled()
            or window.dashboard.recommended_button.text()!="Browse Saved Dataset"):
        raise RuntimeError("Dashboard does not keep cached browsing available during library validation.")
    window._library_scan_active=False; window._last_library_outcome="cancelled"; window._update_recommended()
    if window.dashboard.recommended_button.text()!="Resume Library Checks" or "paused safely" not in window.dashboard.recommended_text.text():
        raise RuntimeError("Dashboard does not expose safe recovery after a cancelled first scan.")
    window.settings.set_library_registry(
        original_registry,active_library_id=original_active_library_id,
    )
    window.settings.library_scope_ids=original_scope_ids
    window._refresh_library_scope_label()
    window.state.dataset.configure(
        original_registry,preferred_library_id=original_active_library_id,
        scope_library_ids=original_scope_ids,
    )
    window._scan_cached_ready=False; window._last_library_outcome=""; window._update_recommended()
    window.dashboard.set_vocabulary_notice(818)
    if window.dashboard.vocabulary_notice.isHidden() or "818 new SDXL Tag names" not in window.dashboard.vocabulary_notice_text.text():
        raise RuntimeError("Dashboard does not expose non-modal new-vocabulary review after a scan.")
    duplicate_workflows={"Open Ingest","Open Dataset","Continue Review","Open Knowledge"}
    if any(button.text() in duplicate_workflows for button in window.dashboard.findChildren(QPushButton)):
        raise RuntimeError("Dashboard duplicates the permanent workspace navigation with workflow cards.")
    window.dashboard.set_vocabulary_notice(0)
    if window.dashboard.overview.isVisible() or window.dashboard.library_state.text()!="No current or saved image-library view":
        raise RuntimeError("Dashboard presents stale overview authority before a library view is available.")
    checkpoint("application and window startup")
    # The supported desktop target starts at 1080p. 1440p also represents
    # the logical workspace commonly seen on scaled 4K displays, while the
    # final profile catches layouts that stretch poorly at native 4K.
    profiles=(("1080p",1920,1040),)
    workspace_names=("dashboard","ingest","dataset","review","knowledge","automation","setup",
                     "generate","training")
    if (len(workspace_names)!=len(window.PAGE_NAMES) or
            workspace_names[7:]!=tuple(label.casefold().replace(" ","_")
                                       for label in window.PAGE_NAMES[7:])):
        raise RuntimeError("Visual workspace inventory differs from navigation pages")
    if options.extended: profiles+=(('1440p_or_scaled_4k',2560,1400),('4k_native',3840,2120))
    for profile,width,height in profiles:
        for index,name in enumerate(workspace_names):
            window.navigation.setCurrentRow(index); settle(app,40)
            report["screens"].append(capture(app,window,f"{profile}_{name}",width,height))
    # Several pages intentionally populate secondary inventories in the shared
    # worker pool after first paint. Finish that hermetic fixture work before
    # asserting that a synthetic exclusive activity can claim the coordinator.
    drain_visual_background_work(app); settle(app,20)
    coordinator_deadline=time.perf_counter()+10
    while window.state.jobs.active() and time.perf_counter()<coordinator_deadline:
        app.processEvents(); time.sleep(.04); app.processEvents()
    active_fixture_jobs=window.state.jobs.active()
    if active_fixture_jobs:
        raise RuntimeError(
            "Visual fixture background jobs did not settle before the activity "
            "strip check: "+", ".join(
                f"{job.name} ({job.state}/{job.resource})"
                for job in active_fixture_jobs
            )
        )
    # Drain the shell's last polled snapshot as well as the actual jobs. Its
    # 250 ms timer can still show a just-finished component check; the activity
    # assertions below must start from the same empty coordinator state.
    window._sync_job_activity()
    if (
        window.ingest_page.count.isHidden()
        or window.ingest_page.count.text()!="0 incoming"
    ):
        raise RuntimeError("Ingest does not show the empty incoming-image count.")
    if (
        window.ingest_page.add_images_button.text()!="Add Images…"
        or {action.text() for action in window.ingest_page.add_images_button.menu().actions()}
        != {"Choose Image Files…","Choose Folder…"}
    ):
        raise RuntimeError("Ingest does not retain both file and folder Add Images choices.")
    if (window.dataset_page.workflow_tabs.isVisible() or window.dataset_page.gallery_toolbar.isVisible()
            or window.dataset_page.previous.isVisible() or window.dataset_page.next.isVisible()):
        raise RuntimeError("Dataset exposes browsing controls before a working library is open.")
    if window.automation_page.tabs.currentWidget() is not window.automation_page.rules_tab:
        raise RuntimeError("Rules & Automation no longer opens on its canonical rule workspace.")
    if hasattr(window.automation_page,"image_facts_tab"):
        raise RuntimeError("Rules & Automation still exposes Dataset's matching-image workflow.")
    rules_index=window.automation_page.tabs.indexOf(window.automation_page.rules_tab)
    if window.automation_page.tabs.tabText(rules_index)!="Rules":
        raise RuntimeError("Rules & Automation's canonical tab label is unclear or malformed.")
    dataset_matching=window.dataset_page.workflow_tabs.indexOf(
        window.dataset_page.image_identity_correction
    )
    if dataset_matching>=0 or hasattr(window.dataset_page,"matching_images_action"):
        raise RuntimeError("Dataset still exposes permanent conditional maintenance.")
    if str(window.review_page.health_filter.currentData())!="meaningful":
        raise RuntimeError("Review Center no longer defaults to meaningful decisions.")
    help_action=next((action for action in window.menuBar().actions() if action.text().replace("&","")=="Help"),None)
    help_menu=help_action.menu() if help_action is not None else None
    if any(action.text().replace("&","")=="Go" for action in window.menuBar().actions()):
        raise RuntimeError("The menu bar duplicates the permanent workspace navigation with a Go menu.")
    if help_menu is None or not any(action.text().replace("&","")=="Help for Current Page" for action in help_menu.actions()):
        raise RuntimeError("Contextual page help is not reachable from the Help menu.")
    if not any(action.text().replace("&","")=="Feedback…" for action in help_menu.actions()):
        raise RuntimeError("The shared private report workflow is not reachable from Help.")
    if not any(action.text().replace("&","")=="Export Collected Feedback…" for action in help_menu.actions()):
        raise RuntimeError("Collected feedback export is not reachable from Help.")
    if not any(action.text().replace("&","").startswith("What's New in CollectiGen v") for action in help_menu.actions()):
        raise RuntimeError("Current-version release notes are not reachable from the Help menu.")
    help_pages={
        "Dashboard":window.dashboard,
        "Ingest":window.ingest_page,
        "Dataset":window.dataset_page,
        "Review Center":window.review_page,
        "Rules & Automation":window.automation_page,
        "Tag Encyclopedia":window.knowledge_page,
        "Setup":window.setup_page,
    }
    page_help=next(action for action in help_menu.actions()
                   if action.text().replace("&","")=="Help for Current Page")
    if page_help.shortcut().toString()!="F1":
        raise RuntimeError("Current-page Help has lost its F1 shortcut.")
    for name,page in help_pages.items():
        header=page.findChild(PageHeader)
        if header is None or not header.help_text:
            raise RuntimeError(f"{name} has no current-page Help guide.")
        if header.findChildren(ContextHelpButton):
            raise RuntimeError(f"{name} duplicates menu guidance in its header.")
    reserve_visual_activity(app,window)
    window.state.update_long_operation("visual",3,10,"sample.png"); settle(app,20)
    assert_visual_activity_strip(window)
    window.state.finish_long_operation("visual"); settle(app,20)
    if window.activity_label.isVisible() or window.progress.isVisible():
        raise RuntimeError("The app-wide activity strip does not clear when work finishes.")
    operation_started,_=window.state.begin_long_operation("visual","Testing unknown progress"); settle(app,20)
    activity_text=(
        window.activity_label.completeText()
        if hasattr(window.activity_label,"completeText") else window.activity_label.text()
    )
    if (not operation_started or "Testing unknown progress" not in activity_text
            or "Testing unknown progress" not in window.activity_label.toolTip()
            or window.progress.maximum()!=100 or window.progress.value()!=0
            or window.progress.format()!="Elapsed 0s"):
        raise RuntimeError(
            "Unknown-length work does not retain its named phase in the "
            "app-wide activity strip: "
            f"started={operation_started!r}, activity={activity_text!r}, "
            f"tooltip={window.activity_label.toolTip()!r}, "
            f"progress={window.progress.value()!r}/{window.progress.maximum()!r}, "
            f"format={window.progress.format()!r}."
        )
    window.state.finish_long_operation("visual"); settle(app,20)
    checkpoint("main workspace pages")
    if not options.full:
        report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"]); report["elapsed_seconds"]=round(time.perf_counter()-started,3); report["status"]="passed" if not report["issue_count"] and len(report["screens"])==len(window.PAGE_NAMES) else "failed"
        (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"])},indent=2)+"\n",encoding="utf-8")
        window.close()
        print(f"Captured {len(report['screens'])} Qt views in {OUTPUT}")
        print(f"Layout issues reported: {report['issue_count']}")
        if report["status"]!="passed": raise RuntimeError("Visual smoke pass was incomplete or reported layout issues.")
        return
    dashboard_root=OUTPUT/"dashboard-library"; original_working_directory=window.settings.working_directory
    window.settings.working_directory=str(dashboard_root); window._update_recommended()
    window.navigation.setCurrentRow(0); settle(app,60)
    report["screens"].append(capture(app,window,"1080p_dashboard_configured_not_open",1920,1040))
    dashboard_root.mkdir(exist_ok=True)
    dashboard_profile=LibraryProfile.create(
        "Visual Dashboard Library",dashboard_root,LibraryRole.LOCAL_ONLY,
    )
    dashboard_registry=LibraryProfileRegistry((dashboard_profile,))
    window.settings.set_library_registry(
        dashboard_registry,active_library_id=dashboard_profile.stable_id,
    )
    window._refresh_library_scope_label()
    window.state.dataset.configure(
        dashboard_registry,preferred_library_id=dashboard_profile.stable_id,
    )
    dashboard_manager=window.state.dataset.manager(dashboard_profile.stable_id)
    dashboard_manager.root=dashboard_root
    dashboard_manager.images=[dashboard_root/f"image-{index}.png" for index in range(120)]
    dashboard_summary=DatasetSummary(images=120,captions=84,sidecars=105,reused_from_cache=120)
    window._authority_initialization_result=None; window._last_library_outcome=""; window.pending=0
    window._library_scan_active=True; window._scan_cached_ready=True; window._show_summary(dashboard_summary,checking=True)
    window.navigation.setCurrentRow(0); settle(app,60)
    report["screens"].append(capture(app,window,"1080p_dashboard_saved_checking",1920,1040))
    window._library_scan_active=False; window._last_library_outcome="ready"
    window._authority_initialization_result=ImageAuthorityInitializationResult(issues=[ImageAuthorityInitializationIssue(
        dashboard_root/"blocked.png","write_failed","Synthetic write failure","Restore access and retry.",blocking=True,
    )])
    window._show_summary(dashboard_summary); settle(app,60)
    report["screens"].append(capture(app,window,"1080p_dashboard_partial_error",1920,1040))
    window._authority_initialization_result=None; window.pending=37; window.dashboard.set_vocabulary_notice(818)
    window._update_recommended(); settle(app,60)
    report["screens"].append(capture(app,window,"1080p_dashboard_ready_notifications",1920,1040))
    apply_theme(app,"dark",True); settle(app,60)
    report["screens"].append(capture(app,window,"1080p_dashboard_ready_notifications_dark_color_blind",1920,1040))
    apply_theme(app,"light",False); window.dashboard.set_vocabulary_notice(0); window.pending=0
    window.settings.working_directory=original_working_directory
    window.state.dataset.clear(); window._last_library_outcome=""; window._update_recommended(); settle(app,40)
    metadata_result=ImageAuthorityInitializationResult(issues=[ImageAuthorityInitializationIssue(
        Path(f"sample-{index}.png"),"metadata_unavailable",
        "Image Knowledge was initialized, but Metadata could not be read: ExifTool could not open the shared image.",
        "Restore image access, then use Refresh Metadata.",blocking=False,
    ) for index in range(576)])
    metadata_title,metadata_message=authority_issue_dialog(metadata_result)
    metadata_dialog=QMessageBox(QMessageBox.Warning,metadata_title,metadata_message,QMessageBox.Ok,window)
    metadata_dialog.show(); settle(app,60)
    report["screens"].append(capture(app,metadata_dialog,"1080p_metadata_warning",760,520))
    metadata_dialog.close()
    release_notes=window.release_notes_dialog(); release_notes.show(); settle(app,60)
    report["screens"].append(capture(app,release_notes,"1080p_release_notes",760,620))
    release_notes.close()
    about=window.about_dialog(); about.show(); settle(app,60)
    report["screens"].append(capture(app,about,"1080p_about",620,300))
    about.close()
    apply_theme(app,"midnight",False)
    about_dark=window.about_dialog(); about_dark.show(); settle(app,60)
    report["screens"].append(capture(app,about_dark,"1080p_about_dark",620,300))
    about_dark.close(); apply_theme(app,"light",False)
    bug_form=BugReportDialog(
        app_root=ROOT,
        context_provider=lambda include:runtime_context(
            application_version="0.48.0",knowledge_version="visual",data_schema_version=7,
            page="Dataset",recent_events=({"event":"long_operation_changed","owner":"library","active":False},),
            jobs=({"name":"Refresh library","state":"failed","has_error":True},),
        ),
        settings_provider=lambda:{"ui_theme":"light","show_tooltips":True},
        screenshot_provider=lambda:b"",
        logs_dir=OUTPUT/"missing-logs",
        parent=window,
        summary="Library refresh stops",
        current_context="The saved view remains available, but checking stops with an error.",
        feedback_type="workflow",
    )
    bug_form.desired_result.setPlainText("The library should finish checking or explain a recovery step.")
    bug_form.steps_or_example.setPlainText("Open Dataset, choose Refresh Library, and wait for checking to finish.")
    bug_form.include_settings.setChecked(True)
    bug_form.show(); settle(app,60)
    report["screens"].append(capture(app,bug_form,"1080p_bug_report_form",820,690))
    bug_form.close()
    bug_prepared=prepare_bug_report(
        BugReportDraft(
            summary="Library refresh stops",
            current_context="The saved view remains available, but checking stops with an error.",
            desired_result="The library should finish checking or explain a recovery step.",
            steps_or_example="Open Dataset, choose Refresh Library, and wait.",
            feedback_type="workflow",
        ),
        runtime_context(
            application_version="0.48.0",knowledge_version="visual",data_schema_version=7,
            page="Dataset",recent_events=({"event":"long_operation_changed","owner":"library","active":False},),
            jobs=({"name":"Refresh library","state":"failed","has_error":True},),
        ),
        (
            BugReportAttachment(
                "settings_sanitized.json","application/json",
                b'{\n  "show_tooltips": true,\n  "ui_theme": "light"\n}\n',
                "Allowlisted presentation and capability settings.",editable_text=True,
            ),
        ),
    )
    bug_privacy=BugReportPrivacyDialog(
        bug_prepared,app_root=ROOT,development_inbox=OUTPUT/"development-inbox",parent=window,
    )
    bug_privacy.use_development_inbox.setChecked(True)
    bug_privacy.show(); settle(app,60)
    report["screens"].append(capture(app,bug_privacy,"1080p_bug_report_privacy",980,720))
    bug_privacy.close()
    feedback_ready,*_=build_feedback_ready_dialog(
        window,
        SimpleNamespace(
            saved_directory=OUTPUT/"feedback"/"CBR-VISUAL0000000001-library-refresh-stops",
            duplicate_of_report_id="",
            zip_path=OUTPUT/"feedback"/"CollectiGen_Report_CBR-VISUAL0000000001-library-refresh-stops.zip",
            tracking_warning="",
            zip_error="",
        ),
    )
    feedback_ready.show(); settle(app,60)
    report["screens"].append(capture(app,feedback_ready,"1080p_feedback_ready",980,620))
    feedback_ready.close()
    archive_feedback=UI_TEST_CACHE/"feedback-archive"
    first_feedback=save_bug_report(bug_prepared,archive_feedback)
    feature_feedback=prepare_bug_report(
        BugReportDraft(
            summary="Add a saved feedback view",
            current_context="Reviewers need to collect related ideas.",
            desired_result="Offer a bounded saved view for related feedback.",
            steps_or_example="Example: compare several workflow suggestions.",
            feedback_type="feature",
        ),
        bug_prepared.report["context"],
    )
    save_bug_report(feature_feedback,archive_feedback)
    record_report_export(
        first_feedback.directory,package_id="CFR-VISUALTEST0001",
        package_sha256="0"*64,package_kind="individual",
        exported_at="2026-07-28T12:00:00+00:00",
    )
    feedback_archive=FeedbackArchiveDialog(archive_feedback,window)
    feedback_archive.show(); settle(app,60)
    report["screens"].append(capture(app,feedback_archive,"1080p_feedback_archive",900,660))
    feedback_archive.close()
    vocabulary=NewVocabularyDialog([
        NewVocabularyItem("bangs",18,suggested_category="appearance",confidence=.98,sources=("TXT caption","Image metadata")),
        NewVocabularyItem("side lighting",12,suggested_category="lighting",confidence=.98,sources=("Image metadata",)),
        NewVocabularyItem("kemonomimi",5,suggested_category="appearance",confidence=.64,sources=("TXT caption",)),
        NewVocabularyItem("blue scarf",3,suggested_category="clothing",confidence=.64,sources=("AI: example/tagger",)),
    ],[("appearance","Appearance"),("clothing","Clothing"),("lighting","Lighting"),("uncategorized","Uncategorized")],window,
      knowledge_choices=[("animal_ears","animal ears"),("fox_ears","fox ears")])
    vocabulary.table.clearSelection(); vocabulary.table.topLevelItem(0).setSelected(True); vocabulary._set_selected_decision(vocabulary.ADD)
    if any(vocabulary.table.topLevelItem(index).flags() & Qt.ItemIsUserCheckable for index in range(vocabulary.table.topLevelItemCount())):
        raise RuntimeError("Vocabulary intake exposes redundant checkboxes alongside row selection.")
    if (not vocabulary.category.isEditable() or vocabulary.category.maxVisibleItems()>12
            or vocabulary.category.currentData()!="appearance"):
        raise RuntimeError("Vocabulary intake does not auto-select a searchable bounded category guess.")
    vocabulary.category.setCurrentIndex(vocabulary.category.findData("clothing")); vocabulary._apply_category()
    vocabulary.table.clearSelection(); vocabulary.table.topLevelItem(1).setSelected(True); vocabulary._set_selected_decision(vocabulary.IGNORE)
    decisions=vocabulary.decisions()
    if ([item.tag for item in decisions[vocabulary.ADD]]!=["bangs"]
            or [item.tag for item in decisions[vocabulary.IGNORE]]!=["side lighting"]
            or [item.tag for item in decisions[vocabulary.LATER]]!=["kemonomimi","blue scarf"]
            or decisions[vocabulary.ADD][0].suggested_category!="clothing"):
        raise RuntimeError("Vocabulary intake mixed decisions were not preserved.")
    if (vocabulary.table.topLevelItem(0).text(0)!="Remember Tag"
            or vocabulary.table.topLevelItem(1).text(0)!="Always Ignore Tag"
            or vocabulary.all_decision.itemText(vocabulary.all_decision.findData(vocabulary.ADD))!="Remember Tags"):
        raise RuntimeError("Vocabulary intake does not distinguish singular row decisions from plural bulk actions.")
    vocabulary.show(); settle(app,60)
    direct_row=vocabulary.table.topLevelItem(2)
    direct_position=vocabulary.table.visualItemRect(direct_row).center()
    direct_position.setX(vocabulary.table.columnViewportPosition(0)+80)
    QTest.mouseClick(vocabulary.table.viewport(),Qt.LeftButton,Qt.NoModifier,direct_position); settle(app,30)
    direct_editors=[editor for editor in vocabulary.table.viewport().findChildren(QComboBox) if editor.isVisible()]
    if not direct_editors:
        raise RuntimeError("Vocabulary Decision cells are not directly editable with one row click.")
    direct_editor=direct_editors[0]; direct_index=direct_editor.findData(vocabulary.ADD)
    direct_editor.setCurrentIndex(direct_index); direct_editor.activated.emit(direct_index); settle(app,20)
    if direct_row.data(0,Qt.UserRole+1)!=vocabulary.ADD:
        raise RuntimeError("Vocabulary direct Decision editing did not update the row outcome.")
    vocabulary._set_rows_decision([direct_row],vocabulary.LATER)
    category_position=vocabulary.table.visualItemRect(direct_row).center()
    category_position.setX(vocabulary.table.columnViewportPosition(4)+80)
    QTest.mouseClick(vocabulary.table.viewport(),Qt.LeftButton,Qt.NoModifier,category_position); settle(app,30)
    category_editors=[editor for editor in vocabulary.table.viewport().findChildren(QComboBox) if editor.isVisible()]
    if not category_editors:
        raise RuntimeError("Vocabulary Category cells are not directly searchable and editable.")
    category_editor=category_editors[0]; category_index=category_editor.findData("appearance")
    category_editor.setCurrentIndex(category_index); category_editor.activated.emit(category_index); settle(app,20)
    if (direct_row.data(0,Qt.UserRole+1)!=vocabulary.ADD
            or direct_row.data(0,Qt.UserRole+2)!="appearance" or "Chosen" not in direct_row.text(4)):
        raise RuntimeError("Vocabulary direct Category editing did not choose Remember Tag and persist the category.")
    vocabulary._set_rows_decision([direct_row],vocabulary.LATER)
    alias_position=vocabulary.table.visualItemRect(direct_row).center()
    alias_position.setX(vocabulary.table.columnViewportPosition(5)+100)
    QTest.mouseClick(vocabulary.table.viewport(),Qt.LeftButton,Qt.NoModifier,alias_position); settle(app,30)
    alias_editors=[editor for editor in vocabulary.table.viewport().findChildren(QComboBox) if editor.isVisible()]
    if not alias_editors:
        raise RuntimeError("Vocabulary Use Existing Tag cells are not directly searchable and editable.")
    alias_editor=alias_editors[0]; alias_index=alias_editor.findData("animal_ears")
    alias_editor.setCurrentIndex(alias_index); alias_editor.activated.emit(alias_index); settle(app,20)
    if (direct_row.data(0,Qt.UserRole+1)!=vocabulary.ALIAS
            or direct_row.data(0,Qt.UserRole+3)!="animal_ears"):
        raise RuntimeError("Vocabulary direct alias editing did not choose Use Existing Tag and persist the target.")
    vocabulary._set_rows_decision([direct_row],vocabulary.ADD)
    vocabulary.category.setCurrentIndex(vocabulary.category.findData("clothing")); vocabulary._apply_category()
    vocabulary.search.setText("blue scarf")
    vocabulary.decision_scope.setCurrentIndex(vocabulary.decision_scope.findData(vocabulary.VISIBLE_SCOPE))
    vocabulary.all_decision.setCurrentIndex(vocabulary.all_decision.findData(vocabulary.ADD)); vocabulary._apply_bulk_decision()
    if (vocabulary.table.topLevelItem(0).data(0,Qt.UserRole+1)!=vocabulary.ADD
            or vocabulary.table.topLevelItem(1).data(0,Qt.UserRole+1)!=vocabulary.IGNORE
            or direct_row.data(0,Qt.UserRole+1)!=vocabulary.ADD):
        raise RuntimeError("Vocabulary Set All Visible changed hidden rows or missed a visible row.")
    vocabulary._set_rows_decision([direct_row],vocabulary.ALIAS)
    direct_row.setData(0,Qt.UserRole+3,"animal_ears"); vocabulary._refresh_row(direct_row)
    if vocabulary.decisions()[vocabulary.ALIAS][0].alias_target_id!="animal_ears":
        raise RuntimeError("Vocabulary alias decision did not preserve its canonical target.")
    vocabulary.search.clear(); settle(app,20)
    report["screens"].append(capture(app,vocabulary,"1080p_vocabulary_decisions",1200,700))
    apply_theme(app,"dark",True); settle(app,60)
    if vocabulary.search.palette().color(QPalette.PlaceholderText).lightnessF()<.55:
        raise RuntimeError("Dark-theme search placeholders do not retain readable contrast.")
    report["screens"].append(capture(app,vocabulary,"1080p_vocabulary_decisions_dark_color_blind",1200,700))
    vocabulary.close(); apply_theme(app,"light",False); checkpoint("metadata, release-notes, About, and vocabulary dialogs")
    acceptance_probe=NewVocabularyDialog(
        [NewVocabularyItem("save handoff probe",1,suggested_category="uncategorized",confidence=.25)],
        [("uncategorized","Uncategorized")],window,
    )
    probe_row=acceptance_probe.table.topLevelItem(0)
    probe_row.setText(0,acceptance_probe.LABELS[acceptance_probe.ADD])
    probe_row.setData(0,Qt.UserRole+1,acceptance_probe.LATER)
    acceptance_probe._accept_decisions()
    if (acceptance_probe.result()!=QDialog.Accepted
            or [item.tag for item in acceptance_probe.decisions()[acceptance_probe.ADD]]!=["save handoff probe"]):
        raise RuntimeError("Vocabulary Save Decisions did not commit the displayed inline outcome before closing.")
    window.navigation.setCurrentRow(1); window.resize(1920,1040)
    if (
        window.ingest_page.stage_tabs.count()!=3
        or [
            window.ingest_page.stage_tabs.tabData(index)
            for index in range(3)
        ]!=["unprepared","partial","complete"]
        or window.ingest_page.state_filter.count()!=1
    ):
        raise RuntimeError("Ingest preparation stages are incomplete or unfocused.")
    if (window.ingest_page.state_filter_label.text()!="Refine stage"
            or window.ingest_page.state_filter_label.buddy() is not window.ingest_page.state_filter
            or window.ingest_page.state_filter.accessibleName()!="Ingest image state filter"
            or window.ingest_page.gallery_toolbar.accessibleName()!="Ingest gallery controls"):
        raise RuntimeError(
            "Ingest gallery controls do not expose a visible and accessible attached state filter."
        )
    ingest_gallery_layout=window.ingest_page.gallery_toolbar.parentWidget().layout()
    ingest_toolbar_index=ingest_gallery_layout.indexOf(window.ingest_page.gallery_toolbar)
    if (
        ingest_toolbar_index<0
        or ingest_toolbar_index+1>=ingest_gallery_layout.count()
        or ingest_gallery_layout.itemAt(ingest_toolbar_index+1).widget()
           is not window.ingest_page.gallery_scroll
    ):
        raise RuntimeError(
            "Ingest preparation or another control separates the gallery header from its cards."
        )
    ingest_partial=OUTPUT/"ingest_partial.png"; ingest_pixmap=QPixmap(640,480); ingest_pixmap.fill(QColor("#34506a")); ingest_pixmap.save(str(ingest_partial))
    ingest_missing=OUTPUT/"ingest_missing.png"; ingest_pixmap.fill(QColor("#503a56")); ingest_pixmap.save(str(ingest_missing))
    ingest_incomplete=OUTPUT/"ingest_incomplete.png"; ingest_pixmap.fill(QColor("#4b5137")); ingest_pixmap.save(str(ingest_incomplete))
    ingest_missing.with_suffix(".txt").unlink(missing_ok=True)
    ingest_record=ImageRecord(ingest_partial); ingest_record.annotation.sdxl_tags=[
        "general","solo","1girl","blue hair","green eyes","long hair","black coat","standing","looking down",
        "indoors","window","night","city lights","blue lighting","anime","smile","upper body","portrait","white shirt",
    ]
    ingest_record.annotation.plain_language=["A first confirmed sentence with visible subject detail.","A second confirmed sentence describing the scene clearly."]
    ingest_record.annotation.review_status="reviewed"; ingest_record.annotation.visual_style.relationship="original"
    ingest_record.modified=True; ingest_record.save_sidecar(force=True)
    expected_ingest_raw=ConfirmedTagIdentityService(window.state.knowledge).canonical_displays(
        ingest_record.annotation.all_structured_tags(),
        stored_ids=ingest_record.annotation.tag_identities,
    )
    expected_ingest_tags=TagOrderingService(window.state.knowledge,window.ingest_page.characters).order(
        [TagOrderCandidate(value,sequence=index) for index,value in enumerate(expected_ingest_raw)],
        canonicalize=False,deterministic=True,
    )
    window.ingest_page.current_record=ingest_record; window.ingest_page.current_report=None; window.ingest_page.update_summary()
    if (window.ingest_page.sdxl_summary.text()!="  •  ".join(expected_ingest_tags)
            or window.ingest_page.sdxl_summary.text()==", ".join(ingest_record.annotation.all_structured_tags())
            or window.ingest_page.plain_summary.text()!="• A first confirmed sentence with visible subject detail.\n\n• A second confirmed sentence describing the scene clearly."):
        raise RuntimeError("Ingest does not display confirmed tags in System Knowledge order or descriptions one line apart.")
    window.ingest_page.current_report=ImageEvidenceReport(ingest_record.image_path,[EvidenceSource(
        "Image Knowledge record",available=True,tags=list(ingest_record.annotation.sdxl_tags),
        plain_language=list(ingest_record.annotation.plain_language),
    )])
    window.ingest_page.populate_found()
    if (window.ingest_page.recommended_action or window.ingest_page.recommended_button.isVisible()
            or "image knowledge complete" not in window.ingest_page.recommendation.text().casefold()
            or "Move to…" not in window.ingest_page.recommendation.text()):
        raise RuntimeError("Ingest does not explain complete Image Knowledge and the selected-image library move.")
    window.ingest_page.current_report=ImageEvidenceReport(ingest_record.image_path,[EvidenceSource(
        "Image Metadata",available=True,tags=["shirt"],
    )])
    window.ingest_page.populate_inline_suggestions()
    if (window.ingest_page.inline_suggestions.topLevelItemCount()!=1
            or window.ingest_page.inline_suggestions.topLevelItem(0).text(0)!="shirt"):
        raise RuntimeError("Ingest Quick Import pruned a separately meaningful broad tag as caption redundancy.")
    window.ingest_page.current_record=None
    missing_record=ImageRecord(ingest_missing); missing_record.annotation.sdxl_tags=[]; missing_record.annotation.plain_language=[]
    missing_record.annotation.ai_evidence=[AIEvidence(
        model_id="visual/tagger",kind="sdxl_tags",
        created_at="2026-07-24T14:35:00+00:00",
        tags=[{"tag":"blue eyes","confidence":.94}],
    )]
    missing_record.modified=True; missing_record.save_sidecar(force=True)
    incomplete_record=ImageRecord(ingest_incomplete)
    incomplete_record.annotation.sdxl_tags=[
        *ingest_record.annotation.sdxl_tags,
        *(f"visual detail {index}" for index in range(1,11)),
    ]
    incomplete_record.annotation.review_status="needs_review"
    incomplete_record.annotation.visual_style.relationship="cross_source"
    incomplete_record.annotation.add_character()
    incomplete_record.modified=True; incomplete_record.save_sidecar(force=True)
    incomplete_record.export_caption(force=True)
    real_ingest_assess=window.ingest_page.workflow_states.assess
    incomplete_visual_state=ImageWorkflowState(
        "incomplete","orange","Incomplete image data","Visual fixture",69,False,
        score_components=(
            ImageWorkflowScoreComponent("authoritative_record",52,70),
            ImageWorkflowScoreComponent("review_resolution",17,30),
        ),
        score_issues=(ImageWorkflowScoreIssue(
            "missing_description","No useful plain-language sentence",10.5,
            "authoritative_record",
            "Write a concrete description of visible facts.",
        ),),
        next_image_knowledge_action=(
            "Write a concrete description of visible facts."
        ),
        training_export_health_state="missing",
        training_export_health_label="Missing",
        training_export_profile_id=(
            "collectigen.sdxl.tags-and-descriptions"
        ),
    )
    window.ingest_page.workflow_states.assess=lambda path,**kwargs:(
        incomplete_visual_state
        if Path(path)==ingest_incomplete else real_ingest_assess(path,**kwargs)
    )
    window.ingest_page.images=[ingest_partial,ingest_missing,ingest_incomplete]; window.ingest_page.page=0
    window.ingest_page._known_record_paths=set(window.ingest_page.images)
    window.ingest_page._state_cache={path:window.ingest_page._compute_state(path) for path in window.ingest_page.images}
    window.ingest_page.stage_tabs.setCurrentIndex(next(
        index for index in range(window.ingest_page.stage_tabs.count())
        if window.ingest_page.stage_tabs.tabData(index)=="partial"
    ))
    window.ingest_page.render_page(); settle(app,80)
    ingest_actions={button.text() for button in window.ingest_page.findChildren(QAbstractButton)}
    if (not {"Continue Preparation","Move to…"}.issubset(ingest_actions)
            or window.ingest_page.preparation_controls._scope_count!=2
            or "Actions" in ingest_actions):
        raise RuntimeError(f"Ingest omits a required selected-image action: {sorted(ingest_actions)}")
    if window.ingest_page.review_selected_button.isVisible():
        raise RuntimeError("Ingest duplicates single-image editor access with a visible batch-review action.")
    if hasattr(window.ingest_page,"selection_actions"):
        raise RuntimeError("Ingest retains the removed duplicate Actions menu.")
    window.ingest_page.selected={ingest_partial,ingest_missing}
    window.ingest_page.render_page(); window.ingest_page.update_selection(); settle(app,20)
    visible_selected_ingest_keys={
        str(path) for path in window.ingest_page.selected
    }.intersection(window.ingest_page.cards)
    selected_ingest_cards=[
        card for path,card in window.ingest_page.cards.items()
        if path in visible_selected_ingest_keys
    ]
    if (not selected_ingest_cards
            or {str(card.path) for card in selected_ingest_cards}
               !=visible_selected_ingest_keys
            or any(
                card.gallery_selection_count!=2
                or sum(action[0]=="review_selection" for action in card._file_actions)!=1
                for card in selected_ingest_cards
            ) or any(
                action[0]=="review_selection"
                for path,card in window.ingest_page.cards.items()
                if path not in visible_selected_ingest_keys
                for action in card._file_actions
            )):
        raise RuntimeError(
            "Ingest does not expose its exact multi-image review queue on selected-card context menus: "
            f"selected={sorted(path.name for path in window.ingest_page.selected)!r}, "
            f"visible={sorted(Path(path).name for path in window.ingest_page.cards)!r}, "
            f"actions={{{', '.join(f'{card.path.name}: '
                f'{[action[0] for action in card._file_actions]!r}'
                for card in window.ingest_page.cards.values())}}}."
        )
    if (window.ingest_page.preparation_controls.action_button.text()!="Prepare Selected Images"
            or window.ingest_page.preparation_controls._scope_count!=2):
        raise RuntimeError("Ingest preparation does not use the explicit multi-selection scope.")
    window.ingest_page.selected.clear()
    window.ingest_page.render_page(); window.ingest_page.update_selection(); settle(app,20)
    if (window.ingest_page.preparation_controls.action_button.text()!="Continue Preparation"
            or window.ingest_page.preparation_controls._scope_count!=2):
        raise RuntimeError("Ingest does not return preparation to the active stage when selection is empty.")
    if any(
        action[0]=="review_selection"
        for card in window.ingest_page.cards.values() for action in card._file_actions
    ):
        raise RuntimeError("Ingest keeps selection-only review actions after clearing selection.")
    if not window.ingest_page.cards or not all(card.allow_data_edit for card in window.ingest_page.cards.values()):
        raise RuntimeError("Ingest gallery cards lost the universal image-data editor action.")
    coverage_cards=[card for card in window.ingest_page.cards.values() if not card.knowledge_badge.isHidden()]
    if (len(coverage_cards)!=len(window.ingest_page.cards)
            or not all(card.knowledge_badge.width()==40
                       and "Tags:" in card.knowledge_badge.toolTip()
                       and "Descriptions:" in card.knowledge_badge.toolTip()
                       for card in coverage_cards)):
        raise RuntimeError("Ingest gallery cards do not expose compact saved T/D coverage.")
    if any(button.text().startswith("Edit image data") for button in window.ingest_page.findChildren(QAbstractButton)):
        raise RuntimeError("Ingest retains a redundant inspector editor button after direct gallery editing was restored.")
    if window.ingest_page.refresh_button.objectName()=="pageTitleButton" or not window.ingest_page.refresh_button.property("primary"):
        raise RuntimeError("Ingest scan action is not presented as a normal primary button.")
    if window.ingest_page.findChildren(ConfidenceLegend):
        raise RuntimeError("Ingest color guidance is not compact and on demand.")
    ingest_card=next(iter(window.ingest_page.cards.values()),None)
    if ingest_card:
        initial_height=ingest_card.sizeHint().height(); ingest_card.set_active_selected(True); settle(app,20)
        if not ingest_card.property("selected") or ingest_card.sizeHint().height()!=initial_height or not ingest_card._compact_mode:
            raise RuntimeError(f"Ingest active selection changes card sizing or loses compact presentation (selected={ingest_card.property('selected')}, height={initial_height}->{ingest_card.sizeHint().height()}, compact={ingest_card._compact_mode}).")
        ingest_card.set_note("A deliberately verbose internal status explanation that belongs in the tooltip")
        if "verbose" in ingest_card.status_label.text().casefold() or len(ingest_card.status_label.text())>32:
            raise RuntimeError("Compact gallery cards expose verbose status details.")
    report["screens"].append(capture(app,window,"1080p_ingest_grouped_gallery",1920,1040))
    add_source_root=OUTPUT/"add-images-source"; add_source_root.mkdir(exist_ok=True)
    add_source=add_source_root/"trip"/"sample.png"; add_source.parent.mkdir(parents=True,exist_ok=True)
    add_source.write_bytes(b"synthetic Add Images visual")
    add_source.with_suffix(".txt").write_text("synthetic caption",encoding="utf-8")
    add_members=tuple(
        TransferMember(
            source,startup_ingest/"trip"/source.name,
            source.stat().st_size,source.stat().st_mtime_ns,
        )
        for source in (add_source,add_source.with_suffix(".txt"))
    )
    copy_plan=VerifiedTransferPlan(
        add_source,startup_ingest/"trip",add_members,"copy","error",
        sum(member.size for member in add_members),50_000_000,(),True,
    )
    move_plan=VerifiedTransferPlan(
        add_source,startup_ingest/"trip",add_members,"rename","error",
        0,50_000_000,(),False,
    )
    add_source_profile=LibraryProfile.create(
        "Visual Team Share",add_source_root,LibraryRole.NETWORK_SHARED,
    )
    add_destination_profile=LibraryProfile.create(
        "Visual Private Work",startup_ingest,LibraryRole.LOCAL_ONLY,
    )
    add_plan=IngestImportPlan(
        startup_ingest,source_root=add_source_root,preserves_subfolders=True,
        items=[IngestImportItem(
            add_source,startup_ingest/"trip",copy_plan,move_plan,
            add_source_profile,
        )],
        unsupported=(add_source_root/"notes.pdf",),
        destination_profile=add_destination_profile,
        boundary_decision=LibraryBoundaryDecision(
            True,True,
            "This visual transfer crosses the Local Only boundary and requires exact confirmation.",
        ),
    )
    add_dialog=IngestImportPreviewDialog(add_plan,window); add_dialog.show(); settle(app,80)
    report["screens"].append(capture(app,add_dialog,"1080p_add_images_copy_preview",1080,760))
    add_dialog.boundary_confirmation.setChecked(True)
    add_dialog.action_combo.setCurrentIndex(1); settle(app,60)
    report["screens"].append(capture(app,add_dialog,"1080p_add_images_move_preview",1080,760))
    add_dialog.close()
    preparation_controls=window.ingest_page.preparation_controls
    if not all(group.isHidden() for group in (
        preparation_controls.sources_group,
        preparation_controls.generation_group,
        preparation_controls.application_group,
    )):
        raise RuntimeError("Ingest keeps preparation option panels above the gallery.")
    preparation_dialog,preparation_editor=(
        preparation_controls.create_options_dialog()
    )
    preparation_dialog.show(); settle(app,80)
    preparation_dialog_labels={
        label.text() for label in preparation_dialog.findChildren(QLabel)
    }
    preparation_dialog_actions={
        button.text() for button in preparation_dialog.findChildren(QAbstractButton)
        if not button.isHidden()
    }
    if not any("AI estimate" in text for text in preparation_dialog_labels):
        raise RuntimeError("Ingest preparation dialog omits its scoped AI estimate.")
    if not {"Start Preparation","Cancel"}.issubset(preparation_dialog_actions):
        raise RuntimeError("Preparation dialog omits its explicit start/cancel boundary.")
    if (
        {group.title() for group in (
            preparation_editor.sources_group,
            preparation_editor.generation_group,
            preparation_editor.application_group,
        )}!={"Sources","AI Analysis","Automatic Changes"}
        or not preparation_editor.confidence_detail.isHidden()
        or len(preparation_controls.summary.text())>=120
        or not all(control.toolTip() for control in (
            preparation_editor.read_external,
            preparation_editor.suggest_tags,
            preparation_editor.suggest_plain,
            preparation_editor.confirm_tags,
            preparation_editor.prepare_descriptions,
            preparation_editor.minimum_votes,
            preparation_editor.external_vote,
        ))
    ):
        raise RuntimeError(
            "Preparation options are not concise, grouped, and tooltip-explained."
        )
    preset_values={
        preparation_editor.confidence_preset.itemData(index)
        for index in range(preparation_editor.confidence_preset.count())
    }
    if preset_values!={"conservative","balanced","permissive","custom"}:
        raise RuntimeError(
            f"Preparation confidence presets are incomplete: {sorted(preset_values)}"
        )
    preparation_editor.confidence_preset.setCurrentIndex(
        preparation_editor.confidence_preset.findData("permissive")
    )
    settle(app,40)
    if (
        preparation_editor.confidence_detail.objectName()!="warningLabel"
        or preparation_editor.confidence_detail.text()
           !="⚠ One AI model may confirm Tags"
        or "TXT/Metadata does not add a vote"
           not in preparation_editor.confidence_detail.toolTip()
    ):
        raise RuntimeError("Permissive preparation is not visibly and precisely warned.")
    report["screens"].append(capture(
        app,preparation_dialog,"1080p_ingest_preparation_permissive",1040,520,
    ))
    preparation_editor.minimum_votes.setValue(4)
    preparation_editor.external_vote.setChecked(True)
    settle(app,40)
    if (
        preparation_editor.confidence_preset.currentData()!="custom"
        or preparation_editor.minimum_votes.value()!=4
        or not preparation_editor.external_vote.isChecked()
        or not preparation_editor.confidence_detail.isHidden()
        or "at least 4 independent votes"
           not in preparation_editor.minimum_votes.toolTip()
    ):
        raise RuntimeError("Custom preparation confidence is not explicit and editable.")
    report["screens"].append(capture(
        app,preparation_dialog,"1080p_ingest_preparation_custom",1040,520,
    ))
    preparation_dialog.close()
    settle(app,20)
    ingest_card_ids={path:id(card) for path,card in window.ingest_page.cards.items()}
    selection_started=time.perf_counter(); window.ingest_page.gallery._interact(str(ingest_missing),Qt.NoModifier.value)
    ingest_selection_seconds=time.perf_counter()-selection_started
    if ingest_selection_seconds>.20:
        raise RuntimeError(f"Ingest selection blocked the interface for {ingest_selection_seconds:.3f}s.")
    wait_for_ingest_inspection(app,window.ingest_page,ingest_missing,"Ingest selected-image fixture")
    if window.ingest_page.ai_time_estimate.isVisible():
        raise RuntimeError("Ingest keeps the preparation AI estimate above the gallery.")
    if window.ingest_page.cancel_batch_button.text()!="Cancel Safely" or window.ingest_page.cancel_batch_button.isVisible():
        raise RuntimeError("Ingest does not provide a contextual safe-cancel action for active preparation only.")
    if not window.ingest_page.review_scroll.isVisible() or window.ingest_page.next_step_tab.parent() is None:
        raise RuntimeError("Ingest selected-image context does not expose the unified Image data summary.")
    settle(app,120)
    if (window.ingest_page.gallery_scroll.horizontalScrollBar().maximum()!=0
            or window.ingest_page.gallery._columns!=window.ingest_page.gallery_columns()
            or ingest_card_ids!={path:id(card) for path,card in window.ingest_page.cards.items()}):
        raise RuntimeError(
            "Ingest gallery did not reflow after its selected-image sidebar opened "
            f"(scroll={window.ingest_page.gallery_scroll.horizontalScrollBar().maximum()}, "
            f"columns={window.ingest_page.gallery._columns}/{window.ingest_page.gallery_columns()})."
        )
    if window.ingest_page.review_scroll.horizontalScrollBar().maximum()!=0:
        scroll=window.ingest_page.review_scroll
        widest=sorted((
            (child.minimumSizeHint().width(),type(child).__name__,child.objectName(),str(child.text())[:90] if hasattr(child,"text") else "")
            for child in scroll.widget().findChildren(QWidget)
        ),reverse=True)[:8]
        raise RuntimeError(f"Ingest review pane requires horizontal scrolling at 1080p (viewport={scroll.viewport().width()}, content={scroll.widget().width()}, hint={scroll.widget().sizeHint().width()}, minimum={scroll.widget().minimumSizeHint().width()}, widest={widest}).")
    completed_description="A previously accepted AI description that is no longer authoritative."
    window.ingest_page.current_record.annotation.ai_evidence.append(AIEvidence(
        model_id=JOYCAPTION_MODEL,plain_language=completed_description,
        decisions={"plain_language":"accepted"},
    ))
    window.ingest_page.populate_inline_suggestions()
    if completed_description in {
        window.ingest_page.inline_suggestions.topLevelItem(index).text(0)
        for index in range(window.ingest_page.inline_suggestions.topLevelItemCount())
    }:
        raise RuntimeError("Ingest resurfaces completed AI evidence as a new recommendation after editor save.")
    first_import=window.ingest_page.inline_suggestions.topLevelItem(0)
    if (window.ingest_page.inline_suggestions.topLevelItemCount()<1
            or window.ingest_page.inline_suggestions.headerItem().text(2)!="Found in"
            or first_import.flags()&Qt.ItemIsUserCheckable
            or window.ingest_page.recommended_action!="editor"
            or not window.ingest_page.recommended_button.text().startswith(
                "Review Findings"
            )):
        raise RuntimeError(
            "Ingest Image data does not expose source provenance with a clear review path "
            f"(rows={window.ingest_page.inline_suggestions.topLevelItemCount()}, "
            f"header={window.ingest_page.inline_suggestions.headerItem().text(2)!r}, "
            f"checkable={bool(first_import.flags()&Qt.ItemIsUserCheckable)}, "
            f"action={window.ingest_page.recommended_action!r})."
        )
    report["screens"].append(capture(app,window,"1080p_ingest_selected_inspector",1920,1040))
    report["screens"].append(capture(app,window,"narrow_ingest_selected_inspector",900,700))
    if (
        not window.ingest_page.inspector_back_button.isVisible()
        or window.ingest_page.review_scroll.horizontalScrollBar().maximum()!=0
    ):
        raise RuntimeError(
            "Ingest's narrow selected-image layout does not provide a clean "
            "return path or requires horizontal scrolling."
        )
    window.resize(1920,1040); settle(app,80)
    deadline=time.perf_counter()+8.0
    while str(ingest_incomplete) not in window.ingest_page.gallery.cards and time.perf_counter()<deadline:
        settle(app,40)
    if str(ingest_incomplete) not in window.ingest_page.gallery.cards:
        raise RuntimeError("The incomplete-image fixture is absent after the Ingest gallery reflow.")
    window.ingest_page.gallery._interact(str(ingest_incomplete),Qt.NoModifier.value)
    wait_for_ingest_inspection(app,window.ingest_page,ingest_incomplete,"Ingest incomplete-image fixture")
    score_markers=(
        "Image Knowledge completeness:",
        "Components:",
        "Why it needs attention",
        "Next step",
        "Training Export Health",
        "does not lower Image Knowledge completeness",
    )
    deadline=time.perf_counter()+8.0
    score_explanation=""
    score_ready=False
    while time.perf_counter()<deadline:
        score_explanation=window.ingest_page.recommendation.text()
        if (window.ingest_page.current_path==ingest_incomplete
                and getattr(window.ingest_page.current_record,"image_path",None)==ingest_incomplete
                and getattr(window.ingest_page.current_report,"image",None)==ingest_incomplete
                and window.ingest_page._image_inspection_task is None
                and all(marker in score_explanation for marker in score_markers)):
            score_ready=True
            break
        settle(app,40)
    score_explanation=window.ingest_page.recommendation.text()
    if (not score_ready or window.ingest_page._pending_imports
            or not all(marker in score_explanation for marker in score_markers)
            or "Separate file/source checks" in score_explanation):
        raise RuntimeError(
            "Ingest does not keep Image Knowledge completeness and optional output health separate: "
            f"{score_explanation!r}; selected={window.ingest_page.current_path}, "
            f"record={getattr(window.ingest_page.current_record,'image_path',None)}, "
            f"report={getattr(window.ingest_page.current_report,'image',None)}, "
            f"findings={window.ingest_page._pending_imports!r}"
        )
    if window.ingest_page.review_scroll.horizontalScrollBar().maximum()!=0:
        raise RuntimeError("The expanded Ingest score explanation requires horizontal scrolling.")
    report["screens"].append(capture(app,window,"1080p_ingest_score_explanation",1920,1040))
    show_operation_in_progress(window.ingest_page,"Opening the remembered library")
    if window.statusBar().currentMessage()!="Already working: Opening the remembered library. You can keep reviewing while it finishes.":
        raise RuntimeError("A harmless background-work collision is not reported non-modally in the status bar.")
    if any(button.text().startswith("Advanced Actions") for button in window.ingest_page.findChildren(QAbstractButton)):
        raise RuntimeError("Ingest retains the redundant Advanced Actions disclosure.")
    move_labels={
        action.text() for action in window.ingest_page.organize_button.menu().actions()
        if not action.isSeparator()
    }
    if move_labels!={
        "Named Library…","Problems","Recycle Bin…","Choose Folder…",
    }:
        raise RuntimeError(f"Ingest Move to menu has inconsistent destinations: {sorted(move_labels)}")
    if (window.ingest_page.organize_button.text()!="Move to…"
            or window.ingest_page.organize_button.isVisible()!=(window.ingest_page.current_stage()=="complete")):
        raise RuntimeError("Ingest hides or misnames the completion destination menu below the gallery workflow.")
    window.ingest_page.selected={ingest_partial,ingest_incomplete}
    window.ingest_page.render_page(); window.ingest_page.update_selection(); settle(app,20)
    ingest_context_card=window.ingest_page.cards[str(ingest_incomplete)]
    ingest_action_menu,ingest_context_actions=ingest_context_card._build_context_menu()
    ingest_context_scopes=set(ingest_context_actions["file_actions"].values())
    expected_ingest_context_scopes={
        ("resize","selected"),
        ("library","selected"),("problems","selected"),
        ("recycle","selected"),("folder","selected"),
        ("review_selection","selected"),
    }
    ingest_context_labels={action.text() for action in ingest_action_menu.actions()}
    if (ingest_context_scopes!=expected_ingest_context_scopes
            or "Resize Selected Images…" not in ingest_context_labels
            or "Open Selected as Review Queue…" not in ingest_context_labels
            or "Move 2 Selected Images to…" not in ingest_context_labels):
        raise RuntimeError(
            "Ingest selected-card context actions lose their exact selected-image scope."
        )
    ingest_action_menu.popup(ingest_context_card.mapToGlobal(QPoint(0,ingest_context_card.height())))
    settle(app,50); action_size=ingest_action_menu.sizeHint()
    report["screens"].append(capture(app,ingest_action_menu,"1080p_ingest_context_actions_menu",max(320,action_size.width()),action_size.height()))
    ingest_action_menu.hide()
    ingest_move_menu=window.ingest_page.organize_button.menu()
    ingest_move_menu.popup(window.ingest_page.organize_button.mapToGlobal(QPoint(0,window.ingest_page.organize_button.height())))
    settle(app,50); move_size=ingest_move_menu.sizeHint()
    report["screens"].append(capture(app,ingest_move_menu,"1080p_ingest_move_to_menu",max(260,move_size.width()),move_size.height()))
    ingest_move_menu.hide()
    apply_theme(app,"dark",window.settings.color_blind_mode); settle(app,20)
    if "#aeb6c2" not in app.styleSheet():
        raise RuntimeError("Dark mode does not provide readable disabled-button text contrast.")
    if (not isinstance(window.ingest_page.organize_button,QPushButton)
            or not window.ingest_page.organize_button.property("primary")):
        raise RuntimeError("The Ingest completion destination is not a standard primary action.")
    settle(app,80); report["screens"].append(capture(app,window,"1080p_ingest_consolidated_actions",1920,1040))
    apply_theme(app,window.settings.ui_theme,window.settings.color_blind_mode); settle(app,20)
    previous_ingest_images=list(window.ingest_page.images)
    previous_ingest_states=dict(window.ingest_page._state_cache)
    attention_root=OUTPUT/"ingest_attention"
    attention_paths=[]
    for index,relative in enumerate((
        "set-a/snapshot.png","set-b/snapshot.png","set-c/invalid.png",
        "set-d/invalid.png","set-e/broken.png","set-f/unreadable.png",
    )):
        image=attention_root/relative; image.parent.mkdir(parents=True,exist_ok=True)
        attention_pixmap=QPixmap(480,360)
        attention_pixmap.fill(QColor(44+index*9,56+index*7,76+index*5))
        attention_pixmap.save(str(image)); attention_paths.append(image)
    attention_report=IngestAttentionReport.build(
        attention_root,
        [
            ImageAuthorityInitializationIssue(
                image,"invalid_sidecar",
                f"The existing Image Knowledge record was left unchanged: visual parser detail {index}.",
                "Repair or restore the existing .tags.json, then refresh the library.",
                blocking=True,
            )
            for index,image in enumerate(attention_paths)
        ],
    )
    window.ingest_page.images=list(attention_paths)
    window.ingest_page._state_cache={}
    window.ingest_page._set_attention_report(attention_report,True)
    window.ingest_page.render_page()
    window.ingest_page.review_attention()
    settle(app,80)
    if (window.ingest_page.attention_panel.isHidden()
            or window.ingest_attention_button.isHidden()
            or "2 more not shown" not in window.ingest_page.attention_summary.text()
            or window.ingest_page.image_name.text()!="set-a/snapshot.png"):
        raise RuntimeError("Ingest attention does not expose its bounded persistent recovery state.")
    visible_rechecks=[
        button for button in window.findChildren(QAbstractButton)
        if button.isVisible() and button.text()=="Scan Again"
    ]
    command_rechecks=[command for command in window.command_bar._commands
                      if command.source is window.ingest_page.refresh_button]
    if (len(command_rechecks)!=1 or len(visible_rechecks)>1
            or window.ingest_page.refresh_button.isVisible()):
        raise RuntimeError("Ingest attention duplicates its existing recheck action.")
    duplicate_notes={
        window.ingest_page.cards[str(path)].context_note.text()
        for path in attention_paths[:2]
    }
    if duplicate_notes!={"set-a/snapshot.png","set-b/snapshot.png"}:
        raise RuntimeError(
            f"Ingest attention does not disambiguate duplicate card names ({duplicate_notes})."
        )
    report["screens"].append(capture(app,window,"1080p_ingest_attention",1920,1040))
    apply_theme(app,"dark",True); settle(app,80)
    report["screens"].append(capture(app,window,"1080p_ingest_attention_dark_color_blind",1920,1040))
    high_contrast=QPalette()
    for role,color in (
        (QPalette.Window,"#000000"),(QPalette.WindowText,"#ffffff"),(QPalette.Base,"#000000"),(QPalette.AlternateBase,"#101010"),
        (QPalette.Text,"#ffffff"),(QPalette.Button,"#000000"),(QPalette.ButtonText,"#ffffff"),(QPalette.Highlight,"#ffff00"),
        (QPalette.HighlightedText,"#000000"),(QPalette.Mid,"#ffffff"),(QPalette.Midlight,"#ffffff"),(QPalette.PlaceholderText,"#d0d0d0"),
        (QPalette.ToolTipBase,"#ffffff"),(QPalette.ToolTipText,"#000000"),
    ):high_contrast.setColor(role,QColor(color))
    apply_theme(app,"system",True); app.setPalette(high_contrast); app.setStyleSheet(build_stylesheet("system",True)); settle(app,80)
    report["screens"].append(capture(app,window,"1080p_ingest_attention_high_contrast",1920,1040))
    apply_theme(app,window.settings.ui_theme,window.settings.color_blind_mode)
    window.ingest_page.images=[]
    window.ingest_page._scan_task=None
    window.ingest_page._batch_task=None
    window.ingest_page._state_scan_task=None
    window.ingest_page.review_attention(); settle(app,80)
    if (window.ingest_page.attention_review_outcome.isHidden()
            or "no longer in the current Ingest view" not in window.ingest_page.attention_review_outcome.text()
            or "Scan Again" not in window.ingest_page.attention_review_outcome.text()):
        raise RuntimeError(
            "Ingest attention does not explain why a retained report has no directly reviewable image."
        )
    report["screens"].append(capture(app,window,"1080p_ingest_attention_unavailable",1920,1040))
    window.ingest_page._set_attention_report(IngestAttentionReport(attention_root),False)
    window.ingest_page.images=previous_ingest_images
    window.ingest_page._state_cache=previous_ingest_states
    window.ingest_page.state_filter.setCurrentIndex(
        window.ingest_page.state_filter.findData("all")
    )
    window.ingest_page.render_page(); settle(app,40)
    projection_preview=ImageKnowledgeReconciliationService().preview(ingest_partial,include_metadata=True)
    visual_private=LibraryProfile.create(
        "Private Studio",OUTPUT/"private-library",LibraryRole.LOCAL_ONLY,
    )
    visual_destination=LibraryProfile.create(
        "Team NAS",OUTPUT/"library",LibraryRole.NETWORK_SHARED,
    )
    destination_registry=LibraryProfileRegistry((visual_private,visual_destination))
    open_library_dialog=LibraryScopeDialog(
        destination_registry,window,
        default_library_id=visual_private.stable_id,
        counts_by_id={visual_private.stable_id:124,visual_destination.stable_id:376},
    )
    open_library_dialog.show(); settle(app,80)
    report["screens"].append(capture(
        app,open_library_dialog,"1080p_filter_named_libraries",760,500,
    ))
    open_library_dialog.close()
    destination_dialog=LibraryDestinationDialog(
        destination_registry,window,
        active_library_id=visual_private.stable_id,source_count=2,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,
    )
    team_index=next((
        index for index in range(destination_dialog.destination.count())
        if "Team NAS" in destination_dialog.destination.itemText(index)
    ),-1)
    if team_index>=0:
        destination_dialog.destination.setCurrentIndex(team_index)
    destination_dialog.show(); settle(app,80)
    if (
        destination_dialog.storage_details.isVisible()
        or "verified copy" not in destination_dialog.guidance.text()
        or len(destination_dialog.guidance.text())>240
        or destination_dialog.continue_button.text()!="Review Move…"
    ):
        raise RuntimeError(
            "Named-library chooser does not keep the common decision concise "
            "with complete storage details collapsed."
        )
    report["screens"].append(capture(
        app,destination_dialog,"1080p_choose_named_library",700,380,
    ))
    destination_dialog.close()
    ready_digest="1"*64
    pending_digest="2"*64
    ready_target=OUTPUT/"library"/"general"/"Original character"/f"{ready_digest}{ingest_partial.suffix}"
    pending_target=OUTPUT/"library"/"general"/"Unsorted"/f"{pending_digest}{ingest_missing.suffix}"
    ready_transfer=VerifiedTransferPlan(
        ingest_partial,ready_target.parent,
        (TransferMember(ingest_partial,ready_target,2_048,0),),
        "copy_remove","error",2_048,10_000_000,(),False,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,image_sha256=ready_digest,
    )
    pending_transfer=VerifiedTransferPlan(
        ingest_missing,pending_target.parent,
        (TransferMember(ingest_missing,pending_target,1_024,0),),
        "copy_remove","error",1_024,10_000_000,(),False,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,image_sha256=pending_digest,
    )
    move_plan=LibraryMovePlan([
        LibraryMovePlanItem(
            ingest_partial,ImageWorkflowState("reviewed","green","Ready / high confidence","No blocking issue was found.",82,True),
            ready_target.parent,.98,("Rating: general","Character type: Original character"),(),(),projection_preview,[],None,ready_transfer,
        ),
        LibraryMovePlanItem(
            ingest_missing,ImageWorkflowState("incomplete","orange","Incomplete image data","Confirmed SDXL Tags are missing.",34,False),
            pending_target.parent,.55,("Rating: general",),("Visual style",),(),None,[],None,pending_transfer,
        ),
    ],visual_destination,LibraryBoundaryDecision(
        True,True,
        "This transfer crosses the Local Only boundary. Confirm the exact named destination and complete synthetic families.",
    ),LIBRARY_NAMING_IMAGE_HASH)
    move_dialog=LibraryMovePreviewDialog(move_plan,window); move_dialog.show(); settle(app,80)
    if move_dialog.boundary_confirmation is None or move_dialog.ready_button.isEnabled():
        raise RuntimeError("Move to Library does not gate an exact Local Only boundary preview.")
    report["screens"].append(capture(app,move_dialog,"1080p_move_to_library_preview",1040,850))
    apply_theme(app,"dark",True); settle(app,80); report["screens"].append(capture(app,move_dialog,"1080p_move_to_library_preview_dark_color_blind",1040,850)); move_dialog.close()
    apply_theme(app,window.settings.ui_theme,window.settings.color_blind_mode); settle(app,20)
    duplicate_transfer=VerifiedTransferPlan(
        ingest_partial,ready_target.parent,
        (TransferMember(ingest_partial,ready_target,2_048,0),),
        "copy_remove","error",2_048,10_000_000,(),False,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,image_sha256=ready_digest,
        duplicate_target=ready_target,
    )
    duplicate_plan=LibraryMovePlan([
        LibraryMovePlanItem(
            ingest_partial,ImageWorkflowState("reviewed","green","Ready / high confidence","No blocking issue was found.",82,True),
            ready_target.parent,.98,("Rating: general","Character type: Original character"),(),(),projection_preview,[],None,duplicate_transfer,
        ),
    ],visual_destination,None,LIBRARY_NAMING_IMAGE_HASH)
    duplicate_dialog=LibraryMovePreviewDialog(duplicate_plan,window)
    duplicate_dialog.show(); settle(app,80)
    if duplicate_dialog.ready_button.isEnabled() or duplicate_dialog.all_button.isEnabled():
        raise RuntimeError("Hash duplicate preview permits a second image authority.")
    report["screens"].append(capture(
        app,duplicate_dialog,"1080p_move_to_library_hash_duplicate",1040,680,
    ))
    duplicate_dialog.close()
    projection_dialog=_ProjectionBatchDialog([projection_preview],[ingest_missing.name],["ingest_missing.png: authoritative record is incomplete"],window)
    projection_dialog.show(); settle(app,80); report["screens"].append(capture(app,projection_dialog,"1080p_sync_confirmed_data_preview",920,620)); projection_dialog.close()
    ai_scope=[OUTPUT/f"ai-outcome-{index}.png" for index in range(5)]
    ai_dialog=RunAIDialog(
        window.state,window.settings,ai_scope,owner="dataset",scope="selection",
        parent=window,
    )
    ai_dialog.show(); settle(app,80)
    ai_configuration_capture=capture(
        app,ai_dialog,"1080p_run_ai_configuration",980,700,
    )
    if ai_configuration_capture["actual_size"][1]>700:
        raise RuntimeError(
            f"Run AI configuration exceeds its screen-bounded height: {ai_configuration_capture['actual_size']}."
        )
    report["screens"].append(ai_configuration_capture)
    ai_result=PreparationRunResult(images=5,outcomes=[
        PreparationImageOutcome(ai_scope[0],expected_ai_passes=2,tag_model_passes=1,description_model_passes=1,review_required=True),
        PreparationImageOutcome(ai_scope[1],expected_ai_passes=2,ai_passes_skipped=2),
        PreparationImageOutcome(ai_scope[2],expected_ai_passes=2,tag_model_passes=1,errors=["Description model was unavailable"]),
        PreparationImageOutcome(ai_scope[3],expected_ai_passes=2,tag_model_passes=2,conflicts_held=1,review_required=True),
        PreparationImageOutcome(ai_scope[4],expected_ai_passes=2,errors=["Image could not be read"]),
    ],review_paths=[ai_scope[0],ai_scope[3]])
    ai_dialog._show_result(ai_result); settle(app,80)
    ai_result_capture=capture(
        app,ai_dialog,"1080p_run_ai_per_image_results",980,700,
    )
    if ai_result_capture["actual_size"][1]>700:
        raise RuntimeError(
            f"Run AI results exceed their screen-bounded height: {ai_result_capture['actual_size']}."
        )
    report["screens"].append(ai_result_capture); ai_dialog.close()
    checkpoint("ingest actions and preparation")
    status_reference=OUTPUT/"status_reference.png"; status_pixmap=QPixmap(320,200); status_pixmap.fill(QColor("#27445c")); status_pixmap.save(str(status_reference))
    status_dialog=QDialog(window); status_dialog.setWindowTitle("Confidence border visual check"); status_layout=QVBoxLayout(status_dialog); status_layout.addWidget(ConfidenceLegend())
    cards=QHBoxLayout(); status_layout.addLayout(cards)
    for status in ("red","orange","yellow","green"):
        card=ImageCard(status_reference); card.set_visual_status(status,"Visual regression example"); cards.addWidget(card)
    selected=ImageCard(status_reference); selected.set_visual_status("green","Selected high-confidence example"); selected.set_active_selected(True); cards.addWidget(selected)
    if selected.visual_status!="green" or not selected.property("selected") or selected.status_frame.property("visualStatus")!="green":
        raise RuntimeError("Selecting an image replaced or obscured its status state.")
    selected.set_compact_mode(True); selected.set_content_rating("sensitive")
    if (not selected.status_label.isHidden() or not selected.rating_label.isHidden()
            or "sensitivity sensitive" not in selected.accessibleName().casefold()
            or "Sensitivity: Sensitive" not in selected.toolTip()):
        raise RuntimeError("Compact gallery cards repeat routine status text or hide it from accessible details.")
    default_edits=[]; selected.edit_requested.connect(default_edits.append); selected.activate_default()
    QTest.keyClick(selected,Qt.Key_Return)
    if default_edits!=[str(status_reference),str(status_reference)]:
        raise RuntimeError("Image cards do not expose the same editor handoff on double-click/default activation and Enter.")
    blurred=ImageCard(status_reference); blurred.set_content_blurred(True,"explicit"); blurred.set_note("Explicit content blurred by gallery preference"); cards.addWidget(blurred)
    if blurred.preview.graphicsEffect() is None:
        raise RuntimeError("Content-safety state does not apply a visible blur effect to the image preview.")
    status_dialog.show(); settle(app,120); report["screens"].append(capture(app,status_dialog,"1080p_confidence_borders",1180,420))
    blurred.reveal_content(); hide_menu,hide_actions=blurred._build_context_menu()
    if (hide_actions["hide_again"] is None
            or hide_actions["hide_again"].text()!="Hide Image Again"
            or hide_actions["reveal"] is not None):
        raise RuntimeError(
            "A revealed gallery card does not replace Reveal Blurred Image "
            "with Hide Image Again."
        )
    hide_menu.popup(blurred.mapToGlobal(blurred.rect().center())); settle(app,30)
    hide_size=hide_menu.sizeHint()
    report["screens"].append(capture(
        app,hide_menu,"1080p_revealed_image_hide_menu",
        max(360,hide_size.width()),hide_size.height(),
    ))
    hide_menu.hide(); blurred.hide_content_again()
    if blurred.preview.graphicsEffect() is None:
        raise RuntimeError("Hide Image Again did not immediately restore blur.")
    apply_theme(app,"light",True); settle(app,120); report["screens"].append(capture(app,status_dialog,"1080p_confidence_borders_color_blind",1180,420))
    apply_theme(app,window.settings.ui_theme,window.settings.color_blind_mode); status_dialog.close()
    checkpoint("confidence states")
    # Exercise the consolidated encyclopedia and its Automation-owned
    # maintenance handoff explicitly.
    class VisualKnowledgeIndex:
        extra_tags=[]

        @staticmethod
        def all_records():
            return [type("VisualCachedRecord",(),{
                "path":str(ingest_partial),
                "caption_exists":False,
                "sidecar_exists":False,
                "tags":["aqua shirt","blue hair","green eyes","long hair",*VisualKnowledgeIndex.extra_tags],
                "error":"",
                "tag_sources":{},
                "plain_language":[],
            })()]

        @staticmethod
        def records_by_path():
            return {
                Path(record.path):record
                for record in VisualKnowledgeIndex.all_records()
            }
    window.state.dataset.index=VisualKnowledgeIndex()
    window.navigation.setCurrentRow(4); window.resize(1920,1040); settle(app,60)
    knowledge=window.knowledge_page; settle(app,60)
    if window.navigation.item(4).text()!="Tag Encyclopedia" or knowledge.header.title.text()!="Tag Encyclopedia":
        raise RuntimeError("The tag-centered encyclopedia does not use its current navigation and page title.")
    report["screens"].append(capture(app,window,"1080p_knowledge_categories",1920,1040))
    visual_change=type("VisualKnowledgeChange",(),{
        "tag_id":"visual_safe_tag","display":"visual safe tag","area":"Category",
        "detail":"Assign reviewed category","discovery_name":"","target_id":"image",
    })()
    visual_safe_report=type("VisualKnowledgeReport",(),{"changes":[visual_change],"discovery_names":[]})()
    safe_dialog=KnowledgeSafeFixReviewDialog(visual_safe_report,knowledge.categories,window); safe_dialog.show(); settle(app,60)
    if (safe_dialog.apply_button.text()!="Apply Checked Fixes" or not safe_dialog.apply_button.isEnabled()
            or "Nothing is written until" not in next(label.text() for label in safe_dialog.findChildren(QLabel) if "Nothing is written" in label.text())):
        raise RuntimeError("System Knowledge safe fixes do not open one explicit non-mutating review surface.")
    report["screens"].append(capture(app,safe_dialog,"1080p_system_knowledge_safe_fixes",980,620)); safe_dialog.close()
    ordinary_tags=[
        tag for tag in sorted(knowledge.tags.tags.values(),key=lambda item:(item.category,item.display.casefold()))
        if not knowledge.categories.effective_semantic_role(tag.category)
    ]
    merge_pair=next(
        (first,second)
        for first in ordinary_tags for second in ordinary_tags
        if first.id!=second.id and first.category!=second.category
    )
    merge_dialog=TagIdentityMergeDialog(
        merge_pair,
        TagIdentityMergeService(knowledge.tags,knowledge.categories,knowledge.characters),
        use_summary="Current cached library impact: 12 confirmed image uses and 3 older or uncertain records. This merge changes no image data.",
        parent=window,
    )
    merge_dialog.survivor.setCurrentIndex(merge_dialog.survivor.findData(merge_pair[0].id))
    merge_dialog.show(); settle(app,80)
    if (not merge_dialog.conflict_scroll.isVisible() or merge_dialog.merge_button.isEnabled()
            or not merge_dialog._resolution_boxes):
        raise RuntimeError("Duplicate-tag merge preview does not require explicit reviewed conflict choices.")
    merge_capture=capture(app,merge_dialog,"1080p_knowledge_merge_duplicate_tags",860,620)
    if merge_capture["actual_size"][1]>620:
        raise RuntimeError(f"Duplicate-tag merge preview exceeds its screen-bounded height: {merge_capture['actual_size']}.")
    report["screens"].append(merge_capture); merge_dialog.close()
    category_workspace=knowledge.category_workspace
    if (category_workspace is None or knowledge.category_views.currentIndex()!=0
            or category_workspace.window() is not window
            or hasattr(knowledge,"tabs") or not knowledge.workbench.isVisible()
            or knowledge._workbench_scope()!="categories" or not category_workspace.search.isHidden()
            or knowledge.category_views.tabText(0)!="Category Structure"
            or knowledge.category_views.count()!=1 or not knowledge.category_views.tabBar().isHidden()):
        raise RuntimeError("Categories and Tags do not open in one category-centered Knowledge canvas.")
    if (not category_workspace.membership_chips.draggable or not category_workspace.membership_chips.manage
            or category_workspace.structure_tree.contextMenuPolicy()!=Qt.CustomContextMenu
            or category_workspace.views.property("learningTopicId")!="system-knowledge.category-workspace"):
        raise RuntimeError("Category Structure does not expose selectable draggable chips, right-click actions, or its stable Learning topic target.")
    visual_legacy_tag=next(
        tag for tag in knowledge.tags.tags.values() if tag.category=="character_identity"
    )
    visual_legacy_outfit=knowledge.characters.add_outfit("Visual legacy wrong-role outfit")
    knowledge.characters.outfits[visual_legacy_outfit.id].knowledge_tag={
        "tag_id":visual_legacy_tag.id,"status":"reviewed","basis":"visual_fixture",
    }
    knowledge.characters.save()
    bridge=CharacterTagBridge(knowledge.tags,knowledge.characters,knowledge.categories); bridge_report=bridge.report()
    bridge_dialog=CharacterTagBridgeDialog(bridge,knowledge.tags,knowledge.characters,categories=knowledge.categories,parent=window); bridge_dialog.show(); settle(app,80)
    visual_bridge_review=next(
        row for row in bridge_report.rows
        if row.status in {"ambiguous", "conflicting"}
    )
    bridge_index=bridge_dialog.model.index_for_id(visual_bridge_review.stable_id)
    if bridge_index.isValid():bridge_dialog.table.setCurrentIndex(bridge_index); settle(app,20)
    bridge_text=" ".join(label.text() for label in bridge_dialog.findChildren(QLabel))
    bridge_actions={button.text().replace("&","") for button in bridge_dialog.findChildren(QAbstractButton)}
    if (bridge_report.ready_count<=0 or bridge_report.linked_source_count<=0
            or bridge_report.linked_character_count<=0 or bridge_report.linked_outfit_count<=0
            or bridge_report.needs_review_count<1 or bridge_dialog.filter.currentData()!="review"
            or bridge_dialog.model.total_count!=bridge_report.needs_review_count
            or f"{bridge_report.linked_source_count:,} sources linked" not in bridge_text
            or "Tag creation and Character Knowledge linking are separate reviewed saves" not in bridge_text
            or "Save Verified Links" not in bridge_actions or "Compare and Choose Tag…" not in bridge_actions
            or not bridge_dialog.review_button.isEnabled()):
        raise RuntimeError(
            "Character Tag Links does not separate stored, ready, and "
            "review-required relationships: "
            f"ready={bridge_report.ready_count}, "
            f"linked_sources={bridge_report.linked_source_count}, "
            f"linked_characters={bridge_report.linked_character_count}, "
            f"linked_outfits={bridge_report.linked_outfit_count}, "
            f"needs_review={bridge_report.needs_review_count}, "
            f"filter={bridge_dialog.filter.currentData()!r}, "
            f"rows={bridge_dialog.model.total_count}, "
            f"review_enabled={bridge_dialog.review_button.isEnabled()}, "
            f"actions={sorted(bridge_actions)!r}."
        )
    report["screens"].append(capture(app,bridge_dialog,"1080p_knowledge_character_tag_links",1180,720)); bridge_dialog.close()
    identity_row=next(
        row for row in bridge_report.rows
        if row.entity_kind=="character" and row.status=="ready"
        and row.tag_ids[0]!=visual_legacy_tag.id
    )
    identity_record=knowledge.characters.characters[identity_row.entity_id]; identity_record.knowledge_tag={"tag_id":identity_row.tag_ids[0],"status":"reviewed","basis":identity_row.match_basis}
    knowledge.characters.save()
    VisualKnowledgeIndex.extra_tags=[knowledge.tags.tags[identity_row.tag_ids[0]].display]
    knowledge._ensure_tag_editor()
    knowledge.tag_search.setText(knowledge.tags.tags[identity_row.tag_ids[0]].display); knowledge.refresh_tags(); identity_index=knowledge.tag_model.index_for_id(identity_row.tag_ids[0]); identity_selection=knowledge.tag_list.selectionModel(); identity_selection.clearSelection(); identity_selection.select(identity_index,QItemSelectionModel.Select|QItemSelectionModel.Rows); identity_selection.setCurrentIndex(identity_index,QItemSelectionModel.NoUpdate); knowledge.show_tag(identity_index); knowledge.tag_editor_tabs.setCurrentIndex(knowledge.tag_identity_tab_index)
    identity_dialog=QDialog(window); identity_dialog.setWindowTitle(f"Edit SDXL Tag — {knowledge.tags.tags[identity_row.tag_ids[0]].display}"); identity_layout=QVBoxLayout(identity_dialog)
    identity_scroll=QScrollArea(identity_dialog); identity_scroll.setObjectName("tagDetailsScroll"); identity_scroll.setFrameShape(QFrame.NoFrame); identity_scroll.setWidgetResizable(True); identity_scroll.setWidget(knowledge.tag_editor_panel); identity_layout.addWidget(identity_scroll); knowledge.tag_editor_panel.show(); identity_dialog.show(); settle(app,80)
    knowledge.tag_editor_tabs.setCurrentIndex(0); settle(app,80)
    if knowledge.tag_gallery.parentWidget() is not knowledge.tag_basics_tab:
        raise RuntimeError("Exact-tag examples are not embedded in the shared Basics tab.")
    tag_basics_capture=capture(app,identity_dialog,"1080p_knowledge_tag_basics_gallery",980,650)
    if tag_basics_capture["actual_size"][1]>650:
        raise RuntimeError(f"Tag Details Basics exceeds its screen-bounded height: {tag_basics_capture['actual_size']}.")
    report["screens"].append(tag_basics_capture)
    appearance_record=knowledge.tags.tags[identity_row.tag_ids[0]]
    appearance_record.content_sensitivity.minimum_rating="general"
    appearance_record.content_sensitivity.classification_status="reviewed"
    appearance_editor=knowledge.tag_appearance_editor
    appearance_editor.refresh_context(tag_id=appearance_record.id,category_id=appearance_record.category)
    appearance_editor.scope.setCurrentIndex(appearance_editor.scope.findData("tag")); appearance_editor._scope_changed()
    appearance_editor._color_changed("background","#EAF2FF")
    appearance_payload=set_style_value(
        appearance_editor.store.snapshot(),"categories",appearance_record.category,
        "accent","#7A3E9D",
    )
    appearance_rule=new_sensitivity_rule("general"); appearance_rule["style"]={"border":"#2D7D46"}
    appearance_payload["rules"]=[appearance_rule]
    appearance_editor.store.save(appearance_payload)
    appearance_editor.refresh_context(tag_id=appearance_record.id,category_id=appearance_record.category)
    appearance_editor.preview_state.setCurrentIndex(appearance_editor.preview_state.findData("selected")); appearance_editor._refresh_preview()
    knowledge.tag_editor_tabs.setCurrentIndex(knowledge.tag_appearance_tab_index); settle(app,80)
    if (appearance_editor.allowed_scopes!=("tag",)
            or not appearance_editor.global_handoff.isVisible()
            or not appearance_editor.manage_global_button.isVisible()
            or not appearance_editor.preview_chip or "#EAF2FF" not in appearance_editor.preview_chip.styleSheet()
            or "Category preference" not in appearance_editor.sources.text()
            or "Conditional rule" not in appearance_editor.sources.text()
            or "SDXL Tag override" not in appearance_editor.sources.text()):
        raise RuntimeError("Tag Details Colors did not preserve its exact-tag/shared-workspace authority boundary and effective preview.")
    tag_colors_capture=capture(app,identity_dialog,"1080p_knowledge_tag_colors_mixed",980,650)
    if tag_colors_capture["actual_size"][1]>650:
        raise RuntimeError(f"Tag Details Colors exceeds its screen-bounded height: {tag_colors_capture['actual_size']}.")
    report["screens"].append(tag_colors_capture)
    knowledge.tag_editor_tabs.setCurrentIndex(knowledge.tag_identity_tab_index); settle(app,60)
    if (not knowledge.tag_editor_tabs.isTabVisible(knowledge.tag_identity_tab_index)
            or knowledge.tag_identity_tree.topLevelItemCount()!=1
            or knowledge.tag_identity_tree.topLevelItem(0).text(0)!="Character"):
        raise RuntimeError(
            "Tag Details does not expose its persisted typed Character relationship: "
            f"visible={knowledge.tag_editor_tabs.isTabVisible(knowledge.tag_identity_tab_index)}, "
            f"rows={knowledge.tag_identity_tree.topLevelItemCount()}, "
            f"first={knowledge.tag_identity_tree.topLevelItem(0).text(0) if knowledge.tag_identity_tree.topLevelItemCount() else 'none'}, "
            f"tag={identity_row.tag_ids[0]}, record={identity_record.id}, "
            f"stored={identity_record.knowledge_tag!r}."
        )
    tag_identity_capture=capture(app,identity_dialog,"1080p_knowledge_tag_identity",980,650)
    if tag_identity_capture["actual_size"][1]>650:
        raise RuntimeError(f"Tag Details Character Knowledge exceeds its screen-bounded height: {tag_identity_capture['actual_size']}.")
    report["screens"].append(tag_identity_capture)
    record_editor=knowledge.tag_identity_inline_editor
    if record_editor is None:
        raise RuntimeError("Linked Character Knowledge was not embedded in Tag Details.")
    if (not record_editor.embedded
            or record_editor.buttons is not None
            or record_editor.tabs is not None
            or record_editor.findChildren(QTabWidget)
            or not record_editor.name.isHidden()
            or not record_editor.aliases.isHidden()
            or "Changes save automatically" not in record_editor.status.text()
            or record_editor.source_tags.add_button.text()!="Choose Character Source…"
            or not record_editor.review_source_links.isVisible()
            or "Legacy Character Source" not in record_editor.source_link_status.text()):
        raise RuntimeError("Linked Character Knowledge is not consolidated in the tag-centered automatic editor.")
    linked_character_capture=capture(app,identity_dialog,"1080p_knowledge_linked_character_editor",980,650)
    if linked_character_capture["actual_size"][1]>650:
        raise RuntimeError(f"Linked Character Knowledge exceeds its screen-bounded height: {linked_character_capture['actual_size']}.")
    report["screens"].append(linked_character_capture)
    outfit_row=next(
        row for row in bridge_report.rows
        if row.entity_kind=="outfit" and row.status=="ready"
    )
    outfit_record=knowledge.characters.outfits[outfit_row.entity_id]
    outfit_record.knowledge_tag={
        "tag_id":outfit_row.tag_ids[0],
        "status":"reviewed",
        "basis":outfit_row.match_basis,
    }
    knowledge.characters.save()
    linked_outfit_tag=knowledge.tags.tags[outfit_row.tag_ids[0]]
    knowledge.tag_search.setText(linked_outfit_tag.display); knowledge.refresh_tags()
    linked_outfit_index=knowledge.tag_model.index_for_id(linked_outfit_tag.id)
    knowledge.show_tag(linked_outfit_index); knowledge.tag_editor_tabs.setCurrentIndex(knowledge.tag_identity_tab_index)
    identity_dialog.setWindowTitle(f"Edit SDXL Tag — {linked_outfit_tag.display}"); settle(app,80)
    if identity_scroll.verticalScrollBar().value()!=0:
        raise RuntimeError("Tag Details did not return to the top after switching linked Character Knowledge records.")
    outfit_editor=knowledge.tag_identity_inline_editor
    if (outfit_editor is None
            or outfit_editor.kind!="outfit"
            or not outfit_editor.embedded
            or outfit_editor.buttons is not None
            or not outfit_editor.name.isHidden()
            or not outfit_editor.aliases.isHidden()
            or not hasattr(outfit_editor,"source_tags")
            or not hasattr(outfit_editor,"characters")):
        raise RuntimeError("Linked outfit knowledge is not consolidated with source and character SDXL Tag links.")
    linked_outfit_capture=capture(app,identity_dialog,"1080p_knowledge_linked_outfit_editor",980,650)
    if linked_outfit_capture["actual_size"][1]>650:
        raise RuntimeError(f"Linked Outfit Knowledge exceeds its screen-bounded height: {linked_outfit_capture['actual_size']}.")
    report["screens"].append(linked_outfit_capture)
    claimed_identity_tags={
        str(record.knowledge_tag.get("tag_id") or "")
        for record in (*knowledge.characters.characters.values(),*knowledge.characters.outfits.values())
        if record.knowledge_tag.get("status")=="reviewed"
    }
    unlinked_tag=next(
        tag for tag in knowledge.tags.tags.values()
        if tag.category=="character_identity" and tag.id not in claimed_identity_tags
    )
    knowledge.tag_search.setText(unlinked_tag.display); knowledge.refresh_tags()
    unlinked_index=knowledge.tag_model.index_for_id(unlinked_tag.id)
    if not unlinked_index.isValid():
        raise RuntimeError("The synthetic unlinked Character Identity SDXL Tag was not materialized for visual review.")
    knowledge.show_tag(unlinked_index); knowledge.tag_editor_tabs.setCurrentIndex(knowledge.tag_identity_tab_index); identity_dialog.setWindowTitle(f"Edit SDXL Tag — {unlinked_tag.display}"); settle(app,80)
    if (not knowledge.tag_editor_tabs.isTabVisible(knowledge.tag_identity_tab_index)
            or knowledge.tag_identity_create_character.isHidden()
            or not knowledge.tag_identity_create_outfit.isHidden()
            or knowledge.tag_identity_inline_editor is not None):
        raise RuntimeError("An unlinked Character Identity SDXL Tag does not expose typed-record creation.")
    report["screens"].append(capture(app,identity_dialog,"1080p_knowledge_tag_identity_unlinked",980,650))
    create_character=CharacterRecordEditorDialog(CharacterRecordEditService(knowledge.characters,knowledge.tags,knowledge.categories),knowledge.tags,knowledge.categories,kind="Characters",tag_id=unlinked_tag.id,create=True,parent=identity_dialog); create_character.show(); settle(app,80)
    create_character.tabs.setCurrentIndex(0); settle(app,60)
    if (not create_character.windowTitle().startswith("Create Character for SDXL Tag — ")
            or create_character.name.text()!=unlinked_tag.display
            or create_character.create_button.text()!="Create Character Record"
            or create_character.source_tags.add_button.text()!="Choose Character Source…"
            or not create_character.review_source_links.isVisible()):
        raise RuntimeError("Character creation does not retain the existing SDXL Tag as its explicit entry point.")
    report["screens"].append(capture(app,create_character,"1080p_knowledge_create_character",900,680)); create_character.close()
    claimed_outfit_tags={
        str(record.knowledge_tag.get("tag_id") or "")
        for record in knowledge.characters.outfits.values()
        if record.knowledge_tag.get("status")=="reviewed"
    }
    unlinked_outfit_tag=next(
        tag for tag in knowledge.tags.tags.values()
        if tag.category=="character_outfit" and tag.id not in claimed_outfit_tags
    )
    knowledge.tag_search.setText(unlinked_outfit_tag.display); knowledge.refresh_tags()
    outfit_index=knowledge.tag_model.index_for_id(unlinked_outfit_tag.id); knowledge.show_tag(outfit_index)
    knowledge.tag_editor_tabs.setCurrentIndex(knowledge.tag_identity_tab_index); settle(app,80)
    if (knowledge.tag_identity_create_outfit.isHidden()
            or not knowledge.tag_identity_create_character.isHidden()):
        raise RuntimeError("An unlinked Character Outfit SDXL Tag does not expose only outfit creation.")
    create_outfit=CharacterRecordEditorDialog(CharacterRecordEditService(knowledge.characters,knowledge.tags,knowledge.categories),knowledge.tags,knowledge.categories,kind="Outfits",tag_id=unlinked_outfit_tag.id,create=True,parent=identity_dialog); create_outfit.show(); settle(app,80)
    if (not create_outfit.windowTitle().startswith("Create Outfit for SDXL Tag — ")
            or not hasattr(create_outfit,"characters")
            or create_outfit.create_button.text()!="Create Outfit Record"):
        raise RuntimeError("Outfit creation does not retain its typed character-association controls.")
    create_outfit.tabs.setCurrentIndex(1); settle(app,60)
    report["screens"].append(capture(app,create_outfit,"1080p_knowledge_create_outfit",900,680)); create_outfit.close()
    claimed_source_tags={
        str(record.knowledge_tag.get("tag_id") or "")
        for record in knowledge.characters.series.values()
        if record.knowledge_tag.get("status")=="reviewed"
    }
    unlinked_source_tag=next(
        tag for tag in knowledge.tags.tags.values()
        if tag.category=="copyright_series" and tag.id not in claimed_source_tags
    )
    knowledge.tag_search.setText(unlinked_source_tag.display); knowledge.refresh_tags()
    source_index=knowledge.tag_model.index_for_id(unlinked_source_tag.id); knowledge.show_tag(source_index)
    knowledge.tag_editor_tabs.setCurrentIndex(knowledge.tag_identity_tab_index); settle(app,80)
    if (knowledge.tag_identity_create_source.isHidden()
            or not knowledge.tag_identity_create_character.isHidden()
            or not knowledge.tag_identity_create_outfit.isHidden()):
        raise RuntimeError("An unlinked Character Source SDXL Tag does not expose only source creation.")
    create_source=CharacterRecordEditorDialog(CharacterRecordEditService(knowledge.characters,knowledge.tags,knowledge.categories),knowledge.tags,knowledge.categories,kind="Series",tag_id=unlinked_source_tag.id,create=True,parent=identity_dialog); create_source.show(); settle(app,80)
    if (not create_source.windowTitle().startswith("Create Character Source for SDXL Tag — ")
            or create_source.name.text()!=unlinked_source_tag.display
            or create_source.create_button.text()!="Create Character Source Record"):
        raise RuntimeError("Character Source creation does not retain its role-compatible SDXL Tag entry point.")
    create_source.tabs.setCurrentIndex(1); settle(app,60)
    report["screens"].append(capture(app,create_source,"1080p_knowledge_create_character_source",900,680)); create_source.close()
    identity_dialog.close(); identity_scroll.takeWidget(); knowledge.tag_editor_panel.hide(); knowledge.tag_editor_panel.setParent(knowledge.tag_splitter); knowledge.tag_splitter.addWidget(knowledge.tag_editor_panel)
    order_workspace=category_workspace.sequence; order_dialog=QDialog(window); order_dialog.setWindowTitle("Arrange Caption Order")
    order_layout=QVBoxLayout(order_dialog); order_workspace.setParent(order_dialog); order_layout.addWidget(order_workspace); order_workspace.show(); order_workspace.search.show()
    for button in (*order_workspace.move_buttons.values(),order_workspace.inherit):button.show()
    order_workspace.search.setText("eyes"); order_workspace.refresh(); order_dialog.show(); settle(app,60)
    multi_category=None
    for lane_index in range(order_workspace.tree.topLevelItemCount()):
        lane=order_workspace.tree.topLevelItem(lane_index)
        multi_category=next((lane.child(index) for index in range(lane.childCount()) if lane.child(index).childCount()>=2),None)
        if multi_category is not None:break
    if multi_category is None:
        raise RuntimeError("Caption Sequence search did not materialize a representative multi-selection state.")
    order_workspace.tree.clearSelection(); order_workspace.tree.setCurrentItem(multi_category.child(0)); multi_category.child(1).setSelected(True); order_workspace._move("start"); settle(app,60)
    if not order_workspace.session.has_changes or len(order_workspace.tree.selectedItems())!=2:
        raise RuntimeError("Caption Sequence did not stage and preserve a filtered multi-selection move.")
    report["screens"].append(capture(app,order_dialog,"1080p_knowledge_caption_order_filtered_multi",1120,720))
    category_workspace.discard_staged_changes(); order_dialog.close(); order_workspace.hide(); order_workspace.setParent(category_workspace.sequence_holder); order_workspace.search.hide()
    for button in (*order_workspace.move_buttons.values(),order_workspace.inherit):button.hide()
    category_workspace.search.clear(); settle(app,30)
    unicode_root=UI_TEST_USER_DATA/"caption_order_long_unicode"; unicode_root.mkdir(parents=True,exist_ok=True)
    unicode_defaults=unicode_root/"category_defaults.json"
    unicode_defaults.write_text(json.dumps({"schema_version":3,"categories":[
        {"id":"visual_context","name":"Contexte visuel — 視覚コンテキスト — Визуальный контекст","ordering":{"group":"scene","priority":500,"reviewed":True}},
        {"id":"cinematic_lighting","name":"Éclairage cinématographique très détaillé — 映画的な多言語ライティング","parent_id":"visual_context"},
    ]},ensure_ascii=False),encoding="utf-8")
    unicode_categories=CategoryRegistry(unicode_defaults,unicode_root/"categories.json")
    unicode_tags=TagDatabase(unicode_root/"tags.json"); unicode_tags.apply_category_ordering(unicode_categories)
    for name in (
        "多言語 cinematic rim lighting with an intentionally long descriptive SDXL Tag name — café — пример",
        "多言語 soft volumetric illumination across an exceptionally wide environmental composition",
        "多言語_supercalifragilistic_unbroken_identifier_for_horizontal_elision_verification",
    ):unicode_tags.add_known_tag(name,category="cinematic_lighting")
    for index in range(105):unicode_tags.add_known_tag(f"incremental marker {index:03d}",category="cinematic_lighting")
    unicode_tags.save(); unicode_dialog=QDialog(window); unicode_dialog.setWindowTitle("Caption Sequence — long and multilingual labels")
    unicode_layout=QVBoxLayout(unicode_dialog); unicode_workspace=TagOrderWorkspace(unicode_tags,unicode_categories); unicode_layout.addWidget(unicode_workspace)
    unicode_workspace.search.setText("多言語"); unicode_dialog.show(); settle(app,80)
    unicode_lane=unicode_workspace.tree.topLevelItem(0); unicode_category=unicode_lane.child(0) if unicode_lane is not None else None
    if unicode_category is None or unicode_category.childCount()!=3:
        raise RuntimeError("Caption Sequence did not render the synthetic long-name and Unicode fixture.")
    unicode_workspace.tree.setCurrentItem(unicode_category.child(0))
    if "多言語" not in unicode_category.child(0).data(0,Qt.AccessibleTextRole):
        raise RuntimeError("Caption Sequence dropped Unicode text from its accessible row description.")
    settle(app,30); report["screens"].append(capture(app,unicode_dialog,"1080p_knowledge_caption_order_long_unicode",1920,1040))
    unicode_workspace.search.setText("incremental marker"); settle(app,60)
    unicode_lane=unicode_workspace.tree.topLevelItem(0); unicode_category=unicode_lane.child(0) if unicode_lane is not None else None
    load_more=unicode_category.child(unicode_category.childCount()-1) if unicode_category is not None and unicode_category.childCount() else None
    if (unicode_category is None or unicode_category.childCount()!=101 or load_more is None
            or load_more.data(0,Qt.UserRole)!=("load_more","cinematic_lighting")
            or not load_more.text(0).endswith("more…")
            or "100 of 105 shown" not in load_more.text(1)):
        raise RuntimeError("Caption Sequence did not expose the bounded incremental Load more state.")
    unicode_workspace.tree.setCurrentItem(load_more); unicode_workspace.tree.scrollToItem(load_more); settle(app,30)
    report["screens"].append(capture(app,unicode_dialog,"1080p_knowledge_caption_order_incremental",1920,1040)); unicode_dialog.close()
    settle(app,60)
    structure=category_workspace.structure_tree
    if (not structure.rootIsDecorated()
            or structure.headerItem().text(0)!="Category Structure"
            or structure.headerItem().text(1)!="Direct / Total SDXL Tags"):
        raise RuntimeError("Knowledge flattens the configured category hierarchy or hides descendant counts.")
    def structure_category_item(category_id):
        pending=[
            structure.topLevelItem(index)
            for index in range(structure.topLevelItemCount())
        ]
        while pending:
            item=pending.pop()
            if category_workspace._key(item)==("category",category_id):return item
            pending.extend(item.child(index) for index in range(item.childCount()))
        return None
    appearance=structure_category_item("appearance")
    hair=structure_category_item("appearance_hair")
    if appearance is None or hair is None or hair.parent() is not appearance:
        raise RuntimeError("Knowledge does not render Appearance → Hair as an expandable category branch.")
    category_workspace.search.setText("Hair"); settle(app,30)
    filtered_appearance=structure_category_item("appearance")
    filtered_hair=structure_category_item("appearance_hair")
    if (filtered_appearance is None or filtered_hair is None
            or filtered_hair.parent() is not filtered_appearance):
        raise RuntimeError("Filtering the category tree loses the matching category's parent context.")
    category_workspace.search.clear(); settle(app,30)
    appearance=structure_category_item("appearance")
    if appearance is None:raise RuntimeError("Category Structure did not restore the Appearance branch after filtering.")
    nested=structure_category_item("appearance_hair") or appearance
    structure.setCurrentItem(nested); deadline=time.perf_counter()+5
    while (not category_workspace.gallery.cards or any(card.visual_status=="neutral" for card in category_workspace.gallery.cards.values())) and time.perf_counter()<deadline:settle(app,40)
    category_cards=list(category_workspace.gallery.cards.values())
    if (not category_cards or not all(card._compact_mode and card.visual_status!="neutral" for card in category_cards)
            or any(card.rating_label.isVisible() for card in category_cards)):
        raise RuntimeError("Category contextual examples do not use compact cached Image Knowledge status cards.")
    report["screens"].append(capture(app,window,"1080p_knowledge_category_structure",1920,1040))
    if not category_workspace.add_tag_button.isVisible() or not category_workspace.add_tag_button.isEnabled():
        raise RuntimeError("The selected category does not expose a visible Add Tag action.")
    add_source=next(record for record in category_workspace.session.all_tags() if record.category!=nested.data(0,Qt.UserRole)[1])
    add_dialog=AddTagToCategoryDialog(category_workspace.session.all_tags(),category_workspace.session,nested.data(0,Qt.UserRole)[1],parent=window)
    add_dialog.search.setText(add_source.display); add_dialog.show(); settle(app,50)
    add_item=add_dialog.results.topLevelItem(0)
    if (add_item is None or add_item.data(0,Qt.UserRole)!=add_source.id or add_dialog.create_button.isEnabled()):
        raise RuntimeError("Add Tag does not resolve an existing tag across categories before offering creation.")
    add_item.setSelected(True); add_dialog._update_actions()
    if not add_dialog.move_button.isEnabled() or not add_item.text(2):
        raise RuntimeError("Add Tag does not disclose the existing tag's current category or enable the exact move.")
    report["screens"].append(capture(app,add_dialog,"1080p_knowledge_category_add_tag",920,620)); add_dialog.close()
    filter_probe=category_workspace.membership_chips._chips[-1].value
    filter_generation=category_workspace._gallery_generation; category_workspace.membership_search.setText(filter_probe); settle(app,40)
    if (not category_workspace.membership_search.isVisible() or not category_workspace.membership_chips._chips
            or "category filter" not in category_workspace.membership_label.text()
            or category_workspace.selected_key!=nested.data(0,Qt.UserRole)
            or category_workspace._gallery_generation!=filter_generation):
        raise RuntimeError(
            "The direct-tag filter does not retain category and evidence context "
            "while narrowing bounded chips: "
            f"visible={category_workspace.membership_search.isVisible()}, "
            f"chips={len(category_workspace.membership_chips._chips)}, "
            f"label={category_workspace.membership_label.text()!r}, "
            f"selected={category_workspace.selected_key!r}, "
            f"expected={nested.data(0,Qt.UserRole)!r}, "
            f"gallery_generation={category_workspace._gallery_generation}/"
            f"{filter_generation}."
        )
    report["screens"].append(capture(app,window,"1080p_knowledge_category_tag_filter",1920,1040)); category_workspace.membership_search.clear(); settle(app,30)
    lifecycle_chips=category_workspace.membership_chips._chips[:2]
    if len(lifecycle_chips)<2:raise RuntimeError("Knowledge category fixture does not expose two tags for lifecycle menu review.")
    lifecycle_chips[0].selection_requested.emit(lifecycle_chips[0].value,Qt.NoModifier)
    lifecycle_chips[1].selection_requested.emit(lifecycle_chips[1].value,Qt.ControlModifier); settle(app,20)
    deadline=time.perf_counter()+3
    while category_workspace._gallery_task is not None and time.perf_counter()<deadline:settle(app,40)
    if (category_workspace.gallery.context_label.text()!="Examples using all 2 selected SDXL Tags"
            or category_workspace.gallery.open_dataset.isVisible()):
        raise RuntimeError("Multi-selected direct tags do not replace category-wide examples with an explicitly labelled all-tags gallery.")
    report["screens"].append(capture(app,window,"1080p_knowledge_tag_selected_examples",1920,1040))
    category_workspace._populate_actions_menu(); lifecycle_menu=category_workspace.actions_menu
    lifecycle_labels={action.text():action.isEnabled() for action in lifecycle_menu.actions()}
    if (not lifecycle_labels.get("Always Ignore 2 Selected Tags…")
            or not lifecycle_labels.get("Remove 2 Selected Tags from System Knowledge…")):
        raise RuntimeError("Knowledge Actions does not expose exact multi-selection tag lifecycle commands.")
    lifecycle_menu.popup(category_workspace.actions_button.mapToGlobal(QPoint(0,category_workspace.actions_button.height()))); settle(app,30)
    lifecycle_size=lifecycle_menu.sizeHint(); report["screens"].append(capture(app,lifecycle_menu,"1080p_knowledge_tag_lifecycle_actions",max(420,lifecycle_size.width()),lifecycle_size.height())); lifecycle_menu.hide()
    selected_lifecycle_records=[category_workspace._staged_tags().find(chip.value) for chip in lifecycle_chips]
    visual_removal_paths=(
        Path("C:/Visual Library/example portrait.png"),
        Path("C:/Visual Library/example scene.png"),
        Path("C:/Visual Library/example detail.png"),
    )
    visual_removal_preview=ImageTagRemovalPreview(
        tuple(ImageTagRemovalTarget(record.id,record.display) for record in selected_lifecycle_records),
        [
            ImageTagRemovalItem(path,f"visual-{index}","will_remove",tuple(record.display for record in selected_lifecycle_records))
            for index,path in enumerate(visual_removal_paths,1)
        ],
    )
    visual_removal_service=SimpleNamespace(
        preview=lambda *_args,**_kwargs:visual_removal_preview,
    )
    removal_dialog=ImageTagRemovalDialog(
        visual_removal_service,visual_removal_paths,
        tuple(record.id for record in selected_lifecycle_records),
        relationship_summary="2 incoming Tag relationships will be detached; 1 category base reference will return to inherited behavior.",
        parent=window,
    )
    removal_dialog.show(); settle(app,100)
    if (removal_dialog.details.topLevelItemCount()!=3
            or not removal_dialog.remove_button.isEnabled()
            or "raw evidence" not in " ".join(label.text() for label in removal_dialog.findChildren(QLabel)).casefold()):
        raise RuntimeError("Remove-everywhere preview does not disclose exact affected images, authority, and its explicit action.")
    report["screens"].append(capture(app,removal_dialog,"1080p_knowledge_remove_tag_everywhere",900,640)); removal_dialog.close()
    category_workspace.membership_chips._selected=[]; category_workspace.membership_chips._refresh_selection(); settle(app,20)
    category_workspace._populate_actions_menu(); category_lifecycle_menu=category_workspace.actions_menu
    category_delete=next((action for action in category_lifecycle_menu.actions() if action.text()=="Delete Category…"),None)
    if category_delete is None or not category_delete.isEnabled():
        raise RuntimeError("Knowledge Actions does not expose category deletion for the selected nested category.")
    category_lifecycle_menu.popup(category_workspace.actions_button.mapToGlobal(QPoint(0,category_workspace.actions_button.height()))); settle(app,30)
    category_lifecycle_size=category_lifecycle_menu.sizeHint(); report["screens"].append(capture(app,category_lifecycle_menu,"1080p_knowledge_category_lifecycle_actions",max(420,category_lifecycle_size.width()),category_lifecycle_size.height())); category_lifecycle_menu.hide()
    class DeferredRoutineSavePool:
        def __init__(self):self.tasks=[]
        def start(self,task):self.tasks.append(task)
    routine_pool=DeferredRoutineSavePool(); original_pool=category_workspace.pool
    source_tag_id=selected_lifecycle_records[0].id
    if not category_workspace.reload_from_live():
        raise RuntimeError("Category Workspace fixture could not reload current System Knowledge before its persisted-save test.")
    source_record=category_workspace.session._state.tags[source_tag_id]
    target_record=next(record for record in category_workspace.session.all_categories() if record.id!=source_record.category)
    category_workspace.pool=routine_pool
    if not category_workspace.apply_tag_category_change((source_record.id,),target_record.id) or len(routine_pool.tasks)!=1 or window.isEnabled():
        raise RuntimeError("Routine category move does not expose a bounded disabled-interaction Saving state before persistence completes.")
    settle(app,20); report["screens"].append(capture(app,window,"1080p_knowledge_category_move_saving",1920,1040))
    routine_pool.tasks.pop().run(); settle(app,50)
    while routine_pool.tasks:routine_pool.tasks.pop(0).run(); settle(app,20)
    if not window.isEnabled() or category_workspace.has_unsaved_changes():raise RuntimeError("Routine category move did not restore interaction after verified save.")
    undo_before=(
        category_workspace.session.can_undo,
        category_workspace.session.has_changes,
        category_workspace.save_in_progress,
    )
    category_workspace._undo()
    if len(routine_pool.tasks)!=1:
        raise RuntimeError(
            "Saved routine category move did not retain persisted Undo: "
            f"before={undo_before!r}, "
            f"after=(can_undo={category_workspace.session.can_undo}, "
            f"can_redo={category_workspace.session.can_redo}, "
            f"changed={category_workspace.session.has_changes}, "
            f"saving={category_workspace.save_in_progress}), "
            f"queued={len(routine_pool.tasks)}, status={category_workspace.status.text()!r}."
        )
    routine_pool.tasks.pop().run(); settle(app,50)
    while routine_pool.tasks:routine_pool.tasks.pop(0).run(); settle(app,20)
    category_workspace.pool=original_pool
    appearance=structure_category_item("appearance")
    if appearance is None:raise RuntimeError("Routine category persistence did not restore the Appearance category fixture.")
    nested=structure_category_item("appearance_hair") or appearance
    high_contrast=QPalette()
    for role,color in (
        (QPalette.Window,"#000000"),(QPalette.WindowText,"#ffffff"),(QPalette.Base,"#000000"),(QPalette.AlternateBase,"#101010"),
        (QPalette.Text,"#ffffff"),(QPalette.Button,"#000000"),(QPalette.ButtonText,"#ffffff"),(QPalette.Highlight,"#ffff00"),
        (QPalette.HighlightedText,"#000000"),(QPalette.Mid,"#ffffff"),(QPalette.Midlight,"#ffffff"),(QPalette.PlaceholderText,"#d0d0d0"),
        (QPalette.ToolTipBase,"#ffffff"),(QPalette.ToolTipText,"#000000"),
    ):high_contrast.setColor(role,QColor(color))
    apply_theme(app,"system",True); app.setPalette(high_contrast); app.setProperty("collectigenHighContrast",True); app.setStyleSheet(build_stylesheet("system",True)); refresh_all_tag_appearance_chips(); settle(app,80)
    report["screens"].append(capture(app,window,"1080p_knowledge_category_structure_high_contrast",1920,1040))
    apply_theme(app,window.settings.ui_theme,window.settings.color_blind_mode); refresh_all_tag_appearance_chips(); settle(app,40)
    structure.setCurrentItem(nested); settle(app,30)
    category_workspace.pool=routine_pool
    preview_color="#3A78B8"; category_workspace.category_color.setText(preview_color)
    category_workspace.color_policy.setCurrentIndex(category_workspace.color_policy.findData("own")); category_workspace._stage_details(); settle(app,50)
    if (preview_color not in category_workspace.category_color_swatch.styleSheet()
            or preview_color not in category_workspace.category_color_swatch.accessibleName()
            or len(routine_pool.tasks)!=1 or window.isEnabled()
            or knowledge.knowledge_staged_status.text()!="Saving System Knowledge…"
            or hasattr(knowledge,"knowledge_review_staged")):
        raise RuntimeError("Category Workspace does not expose the selected own color visually and accessibly.")
    routine_pool.tasks.pop().run(); settle(app,50)
    if not window.isEnabled() or category_workspace.has_unsaved_changes():
        raise RuntimeError("Routine category color did not complete its verified automatic save.")
    details_captured=[]; details_errors=[]
    details_watchdog=QTimer(); details_watchdog.setSingleShot(True)
    def close_stalled_details():
        details_errors.append(RuntimeError("Edit Category capture did not reach its expected dialog"))
        modal=app.activeModalWidget()
        if isinstance(modal,QDialog):modal.reject()
    details_watchdog.timeout.connect(close_stalled_details)
    def capture_category_details():
        details_dialog=app.activeModalWidget()
        if not isinstance(details_dialog,QDialog):
            details_errors.append(RuntimeError("Edit Category modal did not open for capture"))
            return
        details_watchdog.stop()
        try:
            section_titles={group.title() for group in details_dialog.findChildren(QGroupBox)}
            section_scroll=details_dialog.findChild(QScrollArea)
            if (not {"Basics","Appearance","Category meaning and classification options"}.issubset(section_titles)
                    or section_scroll is None or not category_workspace.basics_group.isVisible()
                    or not category_workspace.appearance_group.isVisible()
                    or not category_workspace.category_advanced_toggle.isVisible()
                    or not category_workspace.category_advanced_group.isHidden()):
                raise RuntimeError("Edit Category does not lead with Basics and Appearance while disclosing meaning options.")
            details_captured.append(details_dialog.windowTitle())
            report["screens"].append(capture(app,details_dialog,"1080p_knowledge_category_inheritance",940,760))
            if section_scroll.horizontalScrollBar().maximum()!=0:
                raise RuntimeError("Edit Category requires horizontal scrolling at its supported 1080p size.")
        except Exception as exc:
            details_errors.append(exc)
        finally:
            details_dialog.reject()
    details_watchdog.start(5000)
    QTimer.singleShot(80,capture_category_details); category_workspace._focus_category_details()
    details_watchdog.stop()
    if details_errors:raise details_errors[0]
    if not details_captured or not category_workspace.category_fields.isHidden():
        raise RuntimeError("Category details do not open from the focused advanced editor and return space to the main inspector.")
    category_workspace.selected_key=("category","character_identity")
    category_workspace.refresh_structure()
    category_workspace._show_details(category_workspace.selected_key,refresh_examples=False)
    protected_captured=[]; protected_errors=[]
    protected_watchdog=QTimer(); protected_watchdog.setSingleShot(True)
    def close_stalled_protected_details():
        protected_errors.append(RuntimeError("Protected Edit Category capture did not reach its expected dialog"))
        modal=app.activeModalWidget()
        if isinstance(modal,QDialog):modal.reject()
    protected_watchdog.timeout.connect(close_stalled_protected_details)
    def capture_protected_category_details():
        details_dialog=app.activeModalWidget()
        if not isinstance(details_dialog,QDialog):
            protected_errors.append(RuntimeError("Protected Edit Category modal did not open for capture"))
            return
        protected_watchdog.stop()
        try:
            copy=" ".join(label.text() for label in details_dialog.findChildren(QLabel))
            if (not category_workspace.category_parent.isHidden()
                    or category_workspace.category_parent_value.isHidden()
                    or "protected system category" not in copy.casefold()):
                raise RuntimeError("Protected Edit Category does not explain its fixed parent role.")
            protected_captured.append(details_dialog.windowTitle())
            report["screens"].append(capture(app,details_dialog,"1080p_knowledge_protected_category_details",940,760))
            protected_scroll=details_dialog.findChild(QScrollArea)
            if protected_scroll is None or protected_scroll.horizontalScrollBar().maximum()!=0:
                raise RuntimeError("Protected Edit Category requires horizontal scrolling at its supported 1080p size.")
        except Exception as exc:
            protected_errors.append(exc)
        finally:
            details_dialog.reject()
    protected_watchdog.start(5000)
    QTimer.singleShot(80,capture_protected_category_details); category_workspace._focus_category_details()
    protected_watchdog.stop()
    if protected_errors:raise protected_errors[0]
    if not protected_captured or not category_workspace.category_parent.isEnabled():
        raise RuntimeError("Protected semantic categories do not explain and enforce their fixed parent role.")
    category_workspace._undo()
    if len(routine_pool.tasks)!=1:raise RuntimeError("Saved routine category color did not retain persisted Undo.")
    routine_pool.tasks.pop().run(); settle(app,30); category_workspace.pool=original_pool
    policies={category_workspace.color_policy.itemData(index) for index in range(category_workspace.color_policy.count())}
    base_policies={category_workspace.base_tag_policy.itemData(index) for index in range(category_workspace.base_tag_policy.count())}
    sensitivity_policies={category_workspace.sensitivity_policy.itemData(index) for index in range(category_workspace.sensitivity_policy.count())}
    if (policies!={"own","parent","parent_lighter","none"}
            or base_policies!={"inherit","own","none"}
            or sensitivity_policies!={"inherit","own","none"}
            or category_workspace.category_color.placeholderText()!="#RRGGBB"
            or not category_workspace.gallery.isVisible()
            or any(button.isVisible() for button in order_workspace.move_buttons.values())):
        raise RuntimeError("Category Workspace does not expose color inheritance, the contextual gallery, or its quiet embedded sequence layout.")
    deep_root=UI_TEST_USER_DATA/"category_deep_hierarchy"; deep_root.mkdir(parents=True,exist_ok=True)
    deep_defaults=deep_root/"category_defaults.json"; deep_pattern_defaults=deep_root/"pattern_defaults.json"
    deep_categories=[]
    for depth in range(30):
        record={"id":f"deep_{depth:02d}","name":f"Deep level {depth:02d} — 階層"}
        if depth:record["parent_id"]=f"deep_{depth-1:02d}"
        else:record["color"]="#345678"
        deep_categories.append(record)
    deep_defaults.write_text(json.dumps({"schema_version":4,"categories":deep_categories},ensure_ascii=False),encoding="utf-8")
    deep_pattern_defaults.write_text(json.dumps({"schema_version":1,"patterns":[]}),encoding="utf-8")
    deep_registry=CategoryRegistry(deep_defaults,deep_root/"categories.json"); deep_tags=TagDatabase(deep_root/"tags.json"); deep_tags.apply_category_ordering(deep_registry)
    deep_tags.add_known_tag("deep relation marker",category="deep_29"); deep_tags.save(); deep_patterns=PatternRegistry(deep_pattern_defaults,deep_root/"patterns.json")
    deep_dialog=QDialog(window); deep_dialog.setWindowTitle("Category Workspace — deep hierarchy")
    deep_layout=QVBoxLayout(deep_dialog); deep_workspace=CategoryWorkspace(deep_tags,deep_registry,deep_patterns,image_index_provider=lambda:None); deep_layout.addWidget(deep_workspace)
    deep_workspace.selected_key=("category","deep_29"); deep_workspace.search.setText("Deep level 29"); deep_dialog.show(); settle(app,240)
    deep_item=deep_workspace.structure_tree.currentItem()
    if (deep_item is None or deep_item.data(0,Qt.UserRole)!=("category","deep_29")
            or "1 matching category" not in deep_workspace.status.text()
            or deep_workspace.membership_label.text()!="Direct SDXL Tags — 0 of 1 match the current search"
            or deep_workspace.session.path_label("deep_29").count(" → ")!=29):
        raise RuntimeError("Category Workspace did not preserve selection, path context, or honest results through a 30-level hierarchy.")
    deep_workspace.structure_tree.scrollToItem(deep_item); settle(app,30)
    report["screens"].append(capture(app,deep_dialog,"1080p_knowledge_category_deep_hierarchy",1920,1040)); deep_dialog.close()
    chip_category=max(category_workspace.session.all_categories(),key=lambda record:category_workspace.session.direct_tag_count(record.id))
    category_workspace.selected_key=("category",chip_category.id); category_workspace._show_details(category_workspace.selected_key); settle(app,30)
    chips=category_workspace.membership_chips._chips
    if len(chips)<3:raise RuntimeError("Category chip fixture does not expose a representative multi-selection state.")
    chips[0].selection_requested.emit(chips[0].value,Qt.NoModifier); chips[2].selection_requested.emit(chips[2].value,Qt.ControlModifier); settle(app,30)
    selected_tag_ids=tuple(category_workspace._staged_tags().find(value).id for value in category_workspace.membership_chips.selected_values())
    if (len(selected_tag_ids)!=2 or not category_workspace.change_tag_category_button.isEnabled()
            or category_workspace.edit_tag_button.isEnabled()
            or "2 direct SDXL Tags selected" not in category_workspace.status.text()):
        raise RuntimeError("Category chips do not preserve an exact non-contiguous multi-selection.")
    report["screens"].append(capture(app,window,"1080p_knowledge_tag_multi_selection",1920,1040))
    category_preview=TagCategoryChangeDialog([category_workspace.session._state.tags[value] for value in selected_tag_ids],category_workspace.session,window)
    preview_target=knowledge.categories.find_id_by_label("Composition"); category_preview.category.setCurrentIndex(category_preview.category.findData(preview_target)); category_preview._update_preview(); category_preview.show(); settle(app,50)
    selected_name_summary=" ".join(label.accessibleName() for label in category_preview.findChildren(QLabel) if label.accessibleName().startswith("Selected SDXL Tags:"))
    if (not category_preview.stage_button.isEnabled() or "saves one atomic Category Workspace transaction automatically" not in category_preview.preview.text()
            or not all(knowledge.tags.tags[value].display in selected_name_summary for value in selected_tag_ids)):
        raise RuntimeError("The Tags category preview does not disclose the complete automatic transaction.")
    report["screens"].append(capture(app,category_preview,"1080p_knowledge_tag_category_preview",760,430)); category_preview.close()
    aqua=knowledge.tags.find("aqua shirt")
    base=knowledge.tags.find("shirt") or knowledge.tags.add_known_tag("shirt",category=aqua.category,concept_id="shirt")
    base.concept_id="shirt"; aqua.parent_id=base.id
    knowledge.tag_search.setText("aqua shirt"); knowledge.refresh_tags(); aqua_index=knowledge.tag_model.index_for_id(aqua.id); knowledge.show_tag(aqua_index); settle(app,20)
    aqua_policy=knowledge._modifier_policy_service.effective_for_tag(aqua.id)
    aqua_policy_labels=[knowledge._modifier_group_label(group) for group in aqua_policy.groups]
    aqua_pattern_prefix=" ".join(f"[{{{label}}}]" for label in aqua_policy_labels)
    aqua_reuse_prefix="This tag can be specialized by "+", ".join(aqua_policy_labels)
    if (knowledge.tag_parent.values()!=(base.id,) or knowledge.tag_name.text()!="aqua shirt"
            or not aqua_policy_labels
            or not knowledge.tag_pattern_preview.text().startswith(aqua_pattern_prefix)
            or not knowledge.tag_reuse_summary.text().startswith(aqua_reuse_prefix)
            or knowledge.tag_effective_base.values()!=(base.id,)
            or hasattr(knowledge,"tag_concept")
            or hasattr(knowledge,"tag_order_reviewed") or hasattr(knowledge,"category_order_reviewed")):
        raise RuntimeError(
            "Knowledge does not expose its canonical Base SDXL Tag and "
            "priority-ordered reusable modifier policy through tag controls: "
            f"policy={aqua_policy.groups!r}, "
            f"pattern={knowledge.tag_pattern_preview.text()!r}, "
            f"summary={knowledge.tag_reuse_summary.text()!r}."
        )
    tag_dialog=QDialog(window); tag_dialog.setWindowTitle("Edit SDXL Tag — aqua shirt"); tag_layout=QVBoxLayout(tag_dialog); knowledge.tag_editor_panel.setParent(tag_dialog); tag_layout.addWidget(knowledge.tag_editor_panel); knowledge.tag_editor_panel.show(); knowledge.tag_editor_tabs.setCurrentIndex(1); tag_dialog.show(); deadline=time.perf_counter()+3
    summary_groups={group.title() for group in knowledge.tag_editor_tabs.widget(0).findChildren(QGroupBox)}
    relationship_groups={group.title() for group in knowledge.tag_editor_tabs.widget(1).findChildren(QGroupBox)}
    if ("Meaning && Usage" not in summary_groups or "Meaning && Usage" in relationship_groups
            or "Notes" in relationship_groups
            or not {"Names and aliases","How this tag is derived","Reusable variations","Semantic links"}<=relationship_groups):
        raise RuntimeError(
            "Tag Relationships are no longer grouped by their actual meaning and authority: "
            f"Basics={sorted(summary_groups)!r}, Relationships={sorted(relationship_groups)!r}."
        )
    while (not knowledge.tag_gallery.cards or any(card.visual_status=="neutral" for card in knowledge.tag_gallery.cards.values())) and time.perf_counter()<deadline:settle(app,40)
    tag_cards=list(knowledge.tag_gallery.cards.values())
    if (not tag_cards or not all(card._compact_mode and card.visual_status!="neutral" for card in tag_cards)
            or any(card.rating_label.isVisible() for card in tag_cards)):
        raise RuntimeError("SDXL Tag contextual examples do not use compact cached Image Knowledge status cards.")
    active_tag_path=str(tag_cards[0].path); QTest.mouseClick(tag_cards[0].preview,Qt.LeftButton,Qt.NoModifier); deadline=time.perf_counter()+3
    active_tag_card=knowledge.tag_gallery.cards.get(active_tag_path)
    while (active_tag_card is None or active_tag_card.visual_status=="neutral") and time.perf_counter()<deadline:
        settle(app,40); active_tag_card=knowledge.tag_gallery.cards.get(active_tag_path)
    if (active_tag_card is None or not active_tag_card.property("selected")
            or active_tag_card.status_frame.property("visualStatus")=="neutral"):
        raise RuntimeError("Knowledge example selection replaced or lost its Image Knowledge status border.")
    report["screens"].append(capture(app,tag_dialog,"1080p_knowledge_tag_relationships",980,650)); tag_dialog.close(); knowledge.tag_editor_panel.hide(); knowledge.tag_editor_panel.setParent(knowledge.tag_splitter); knowledge.tag_splitter.addWidget(knowledge.tag_editor_panel)
    if (knowledge.tag_save_status.text()!="Changes save automatically."
            or not knowledge.tag_create_button.isHidden()
            or any(button.text()=="Save SDXL Tag" for button in knowledge.findChildren(QAbstractButton))):
        raise RuntimeError("Existing Knowledge tag settings do not expose the automatic-save model clearly.")
    if (hasattr(knowledge,"tabs")
            or any(hasattr(knowledge,name) for name in ("people_kind","people_search","people_list","person_name","person_series"))
            or any(button.text().startswith("New automatic merge") for button in knowledge.findChildren(QAbstractButton))):
        raise RuntimeError("Knowledge still exposes a compatibility character browser or competing operational rule editor.")
    checkpoint("knowledge consolidated workspace")
    reference=OUTPUT/"editor_reference.png"
    pixmap=QPixmap(960,540); pixmap.fill(QColor("#27445c")); pixmap.save(str(reference))
    dataset_record=ImageRecord(reference); dataset_record.annotation=ImageAnnotation(reference.name)
    dataset_record.annotation.sdxl_tags=["outdoors","blue eyes","solo","1girl"]
    dataset_record.annotation.plain_language=[
        "A character standing outdoors and looking toward the viewer.","A second confirmed description.",
    ]
    dataset_record.modified=True; dataset_record.save(export_txt=False,force=True)
    automation_before=["shirt","blue shirt","eyes","blue eyes","solo"]
    clothing_after=["blue shirt","eyes","blue eyes","solo"]; automation_after=["blue shirt","blue eyes","solo"]
    automation_steps=[
        RuleStep("Merge: shirt, blue shirt → blue shirt",automation_before,clothing_after,1.0),
        RuleStep("Merge: blue eyes, eyes → blue eyes",clothing_after,automation_after,.98),
    ]
    automation=window.automation_page
    window.navigation.setCurrentRow(5); settle(app,80)
    automation.tabs.setCurrentWidget(automation.values_tab); settle(app,40)
    reusable_names=[
        automation.value_tree.topLevelItem(index).text(0)
        for index in range(automation.value_tree.topLevelItemCount())
    ]
    if len(reusable_names)!=len(set(reusable_names)):
        raise RuntimeError(f"Automation displays duplicate layered reusable-value rows: {reusable_names}")
    report["screens"].append(capture(app,window,"1080p_automation_reusable_values",1920,1040))
    automation.tabs.setCurrentWidget(automation.fact_expansion_tab); settle(app,40)
    automation.automation_settings_scroll.ensureWidgetVisible(
        automation.fact_expansion_enabled,0,24,
    ); settle(app,40)
    if (automation.fact_expansion_enabled.isChecked()
            or "Off by default" not in automation.fact_expansion_status.text()
            or automation.fact_expansion_depth.minimum()!=1
            or automation.fact_expansion_depth.maximum()!=3):
        raise RuntimeError(
            "Automation does not expose the deterministic fact-expansion policy "
            "as a bounded, default-off configuration."
        )
    report["screens"].append(capture(
        app,window,"1080p_automation_fact_expansion",1920,1040,
    ))
    correction_item=ImageIdentityCorrectionItem(
        reference,"synthetic-preview","will_change",
        (
            ImageIdentityCorrectionChange(
                "SDXL Tags","azure eyes","blue eyes","tag_blue_eyes",
                "canonical_spelling",
            ),
            ImageIdentityCorrectionChange(
                "Stable identity","retired_blue_eyes","tag_blue_eyes",
                "tag_blue_eyes","stable_id_redirect",
            ),
        ),
    )
    dataset_correction=window.dataset_page.image_identity_correction
    window.open_dataset_function(
        "dataset.image_facts.update_matching",
        {
            "origin":"tag_encyclopedia",
            "kind":"system_knowledge_identity",
            "stable_ids":("tag_blue_eyes","retired_blue_eyes"),
            "source_names":("azure eyes",),
            "label":"duplicate-tag merge into blue eyes",
        },
    )
    dataset_correction._matching_preview=ImageIdentityCorrectionPreview(
        10_000,42,[correction_item],current_count=39,
        target_ids=("tag_blue_eyes","retired_blue_eyes"),
        source_names=("azure eyes",),
    )
    dataset_correction._matching_by_path={str(reference):correction_item}
    dataset_correction._matching_selected={str(reference)}
    dataset_correction._render_matching_preview()
    dataset_correction._set_matching_status(
        "Preview checked 42 indexed candidates from 10,000 images: "
        "1 safe correction, 0 unresolved, 0 unavailable or read-only, and "
        "0 failed. Check the exact changes before applying."
    )
    settle(app,60)
    if (not window.dataset_page._image_tag_maintenance_dialog.isVisible()
            or dataset_correction.matching_tree.topLevelItemCount()!=1
            or "azure eyes" not in dataset_correction.matching_detail.toPlainText()
            or not dataset_correction.matching_apply_button.isEnabled()):
        raise RuntimeError(
            "Dataset does not expose the bounded matching-image correction preview."
        )
    report["screens"].append(capture(
        app,window.dataset_page._image_tag_maintenance_dialog,
        "1080p_image_tag_maintenance",1180,760,
    ))
    window.dataset_page._image_tag_maintenance_dialog.close()
    # Tag maintenance is a separate window and intentionally preserves the
    # originating page. Select Dataset before capturing its next workflow.
    window.navigation.setCurrentRow(2)
    settle(app,60)
    dataset=window.dataset_page
    visual_dataset_profile=LibraryProfile.create(
        "Visual Dataset",OUTPUT,LibraryRole.LOCAL_ONLY,
    )
    visual_dataset_registry=LibraryProfileRegistry((visual_dataset_profile,))
    window.settings.set_library_registry(
        visual_dataset_registry,
        active_library_id=visual_dataset_profile.stable_id,
    )
    window._refresh_library_scope_label()
    window.state.dataset.configure(
        visual_dataset_registry,
        preferred_library_id=visual_dataset_profile.stable_id,
    )
    visual_dataset_manager=window.state.dataset.manager(
        visual_dataset_profile.stable_id
    )
    visual_dataset_manager.root=OUTPUT
    visual_dataset_manager.images=[reference,status_reference,ingest_partial]
    window.state.dataset.set_library_availability(
        visual_dataset_profile.stable_id,"current",
    )
    dataset.set_dataset(window.state.dataset)
    projection_reference=reference
    if not dataset.open_function(
        "dataset.training_captions.preview",
        {
            "origin":"dataset_visual_fixture","paths":(str(projection_reference),),
            "scope_label":"one explicitly selected Dataset image",
        },
    ):
        raise RuntimeError("Dataset refused a current frozen training-caption scope.")
    training_projection=dataset.training_caption_projection
    training_projection._impacts=[
        RuleImpact(
            projection_reference,automation_before,automation_after,
            [step.label for step in automation_steps],.98,automation_steps,
        )
    ]
    training_projection._preview_run=True
    training_projection.family_filter.clear()
    training_projection.family_filter.addItem("All rule families","")
    training_projection.family_filter.addItem("Merge","Merge")
    training_projection._render(); settle(app,60)
    automation_actions={button.text() for button in automation.findChildren(QAbstractButton)}
    if (
        hasattr(automation,"preview_tab")
        or "Preview Training Projection" in automation_actions
        or "Apply Changes…" in automation_actions
    ):
        raise RuntimeError(
            "Rules & Automation still exposes the retired caption-projection job."
        )
    report["screens"].extend(capture_training_caption_projection_states(
        app,window,training_projection,projection_reference,
    ))
    rule_dialog=RuleEditorDialog(
        window,rule_type="Merge SDXL Tags",sources=["shirt","blue shirt"],target="blue shirt",
        known_tags=["shirt","blue shirt","watermark"],templates=["{color} shirt"],template_variables={"color":["blue","red"]},
    )
    rule_dialog.show(); settle(app,60)
    if rule_dialog.windowTitle()!="Automatic Rule" or rule_dialog.values()!=("Merge SDXL Tags",["shirt","blue shirt"],"blue shirt"):
        raise RuntimeError("The merge-rule editor does not preserve tag-aware selections.")
    if rule_dialog.rule_type.findText("Always ignore SDXL Tag")<0:
        raise RuntimeError("Rules & Automation does not expose a permanent tag-ignore rule.")
    if rule_dialog.rule_type.count()!=2:
        raise RuntimeError("The merge-rule editor still exposes redundant transformation types.")
    if "Training projection" not in rule_dialog.behavior_text.text() or "keep every valid fact" not in rule_dialog.behavior_text.text():
        raise RuntimeError("The automatic merge rule does not disclose its projection-only authority boundary.")
    rule_dialog.rule_type.setCurrentText("Always ignore SDXL Tag"); settle(app,20)
    second_source=rule_dialog.sources.takeTopLevelItem(1)
    if rule_dialog.target.isVisible() or "Incoming-evidence rejection" not in rule_dialog.behavior_text.text() or "never removed" not in rule_dialog.behavior_text.text():
        raise RuntimeError("The automatic ignore rule does not disclose its evidence-only authority boundary.")
    report["screens"].append(capture(app,rule_dialog,"1080p_ignore_rule_editor",700,430))
    rule_dialog.rule_type.setCurrentText("Merge SDXL Tags"); settle(app,20)
    rule_dialog.sources.addTopLevelItem(second_source)
    rule_dialog.sources.topLevelItem(1).setSelected(True); rule_dialog._wildcard_source()
    rule_dialog.target.setCurrentText("blue striped shirt"); rule_dialog._wildcard_target()
    if rule_dialog.values()!=("Merge SDXL Tags",["shirt","{color} shirt"],"{color} striped shirt"):
        raise RuntimeError("The merge-rule editor lost reusable wildcard template support.")
    report["screens"].append(capture(app,rule_dialog,"1080p_merge_rule_editor",700,430)); rule_dialog.close()
    window.navigation.setCurrentRow(5); settle(app,40)
    automation.tabs.setCurrentWidget(automation.rules_tab)
    automation.rule_goal_buttons["all"].click()
    automation.rule_suggestions_ready([MergeRuleCandidate("shirt","blue shirt",12,(reference.name,))]); settle(app,40)
    if not automation.suggestion_panel.isVisible() or automation.suggestion_tree.topLevelItem(0).text(2)!="12" or automation.rule_tree.headerItem().text(3)!="Origin":
        raise RuntimeError("Automation did not expose compact, origin-labelled merge suggestions.")
    automation.hide_rule_suggestions()
    if automation.diagnostic_conflict_tree.topLevelItemCount()==0 or not automation.diagnostic_conflict_tree.isVisible():
        raise RuntimeError("Automation Rules does not retain the read-only diagnostic image-conflict inventory.")
    automation.repository.user.data["merge_rules"].append({
        "remove":["shirt","blue shirt"],
        "replace":"blue shirt",
        "requires_review":True,
        "source":"visual_legacy_fixture",
    })
    automation.repository.user.save(); automation.refresh(); settle(app,40)
    legacy_candidate=next(
        candidate for candidate in automation.intent_migration.candidates()
        if candidate.storage=="automation" and candidate.target_tag=="blue shirt"
    )
    if not automation.intent_migration_panel.isVisible() or "older rule(s)" not in automation.intent_migration_status.text():
        raise RuntimeError("Automation does not surface ambiguous legacy rule intent for explicit review.")
    migration_dialog=RuleIntentMigrationDialog(automation.intent_migration,(legacy_candidate,),window)
    migration_dialog.show(); settle(app,60)
    migration_preview=migration_dialog.preview.toPlainText()
    if ("Confirmed Image Knowledge" not in migration_preview
            or "Training projection" not in migration_preview
            or "Incoming evidence" not in migration_preview
            or "Before:" not in migration_preview
            or "After:" not in migration_preview):
        raise RuntimeError("Legacy rule-intent review does not show the required before/after authority examples.")
    report["screens"].append(capture(app,migration_dialog,"1080p_automation_rule_intent_migration",940,660))
    migration_dialog.close()
    automation.repository.user.data["merge_rules"].append({
        "remove":["shirt","striped shirt","blue shirt"],
        "replace":"blue striped shirt",
        "intent":"training_projection",
        "source":"visual_overlap_fixture",
    })
    automation.repository.user.save(); automation.refresh(); settle(app,40)
    repair_candidate=next(
        candidate for candidate in automation.projection_repairs.candidates()
        if candidate.storage=="automation" and candidate.target_tag=="blue striped shirt"
    )
    if not automation.projection_repair_panel.isVisible() or "repeat a prerequisite" not in automation.projection_repair_status.text():
        raise RuntimeError("Automation does not surface safely composable related projection rules.")
    repair_dialog=ProjectionRuleRepairDialog((repair_candidate,),window)
    repair_dialog.show(); settle(app,60)
    repair_preview=repair_dialog.detail.toPlainText()
    if ("Before" not in repair_preview
            or "shirt + striped shirt + blue shirt" not in repair_preview
            or "After" not in repair_preview
            or "striped shirt + blue shirt" not in repair_preview):
        raise RuntimeError("Related-rule repair does not show exact before/after prerequisites.")
    report["screens"].append(capture(app,repair_dialog,"1080p_automation_related_rule_repair",1040,700))
    repair_dialog.close()
    report["screens"].append(capture(app,window,"1080p_automation_rules",1920,1040))
    window.open_knowledge_function(
        "knowledge.system_knowledge.safe_fixes",
        {"origin":"tag_encyclopedia","kind":"system_knowledge","review_view_id":"sensitivity"},
    )
    settle(app,60)
    maintenance=knowledge.system_knowledge_maintenance
    if (knowledge.workspace_stack.currentWidget() is not maintenance
            or not maintenance.return_button.isVisible()
            or "did not run a job" not in maintenance.status.text()):
        raise RuntimeError("The System Knowledge handoff does not preserve origin or remain non-mutating.")
    report["screens"].append(capture(app,window,"1080p_knowledge_system_knowledge",1920,1040))
    checkpoint("automation preview")
    dataset=window.dataset_page; window.navigation.setCurrentRow(2); window.resize(1920,1040)
    # Keep disposable layout fixtures independent from machine-local rating
    # exclusions. Content blur itself has a dedicated visual state above.
    window.settings.gallery_hidden_ratings=[]; window.settings.gallery_content_level="explicit"
    window.settings.gallery_blur_unknown=False
    window.content_safety.clear_cache()
    dataset.set_dataset(window.state.dataset)
    workflow_labels=[
        dataset.workflow_tabs.tabText(index)
        for index in range(dataset.workflow_tabs.count())
    ]
    workflow_visibility=[
        dataset.workflow_tabs.isTabVisible(index)
        for index in range(dataset.workflow_tabs.count())
    ]
    if (
        workflow_labels!=[
            "Browse library","Focused review","Review Caption Rules",
        ]
        or workflow_visibility!=[True,True,False]
        or dataset.workflow_tabs.currentWidget() is not dataset.browse_workflow
    ):
        raise RuntimeError(
            "Dataset's browse/review tabs or its "
            "context-only caption-rule workflow are not presented correctly: "
            f"labels={workflow_labels!r}, visible={workflow_visibility!r}."
        )
    dataset_commands=window.command_controller._page_bindings(dataset,2)
    dataset_commands=dataset_commands+[child for command in dataset_commands for child in command.children]
    supporting_goal_controls=(
        dataset.generation_selection_button,
        dataset.generation_new_button,
        dataset.training_resume_button,dataset.training_rules_button,
        dataset.concept_groups_button,dataset.concept_add_button,
    )
    if (
        any(control.isVisible() or not control.property("commandBarOwned")
            for control in supporting_goal_controls)
        or any(sum(command.source is control for command in dataset_commands)!=1
               for control in supporting_goal_controls)
    ):
        raise RuntimeError(
            "Dataset planner entry points do not have one shared ribbon home."
        )
    if (dataset.training_plan_button.isVisible()
            or any(command.source is dataset.training_plan_button for command in dataset_commands)):
        raise RuntimeError("Dataset retains the retired standalone training-plan launcher.")
    window.command_controller._show_dataset_goal("training"); settle(app,30)
    if (
        dataset.training_plan_button.text()!="Plan Training Dataset…"
        or any(control.isVisible() for control in supporting_goal_controls)
        or "exact scope" not in dataset.training_goal_scope.text()
    ):
        raise RuntimeError(
            "Dataset's training command does not retain its exact-scope guidance."
        )
    window.command_controller._show_dataset_goal("generation"); settle(app,30)
    if (
        dataset.generation_selection_button.text()!="Use Image Settings…"
        or dataset.generation_new_button.text()!="Open Generate"
    ):
        raise RuntimeError(
            "Dataset's generation goal does not distinguish selected-image settings from the canonical Generate handoff."
        )
    dataset.workflow_tabs.setCurrentWidget(dataset.browse_workflow); settle(app,30)
    if (
        dataset.stage_tabs.count()!=3
        or [dataset.stage_tabs.tabData(index) for index in range(3)]
           !=["unprepared","partial","complete"]
    ):
        raise RuntimeError("Dataset does not expose its three focused preparation stages.")
    dataset.stage_tabs.setCurrentIndex(next(
        index for index in range(dataset.stage_tabs.count())
        if dataset.stage_tabs.tabData(index)=="complete"
    ))
    set_dataset_layout_scope(dataset,(reference,status_reference,ingest_partial))
    # This layout fixture asserts the final nested status/selection borders, not
    # the separately covered asynchronous classification transition. Seed the
    # same real workflow-state service so capture timing cannot leave a neutral
    # placeholder card nondeterministically in the final-state assertion.
    for path in dataset.filtered:
        expected=dataset._workflow_family_fingerprint(path)
        workflow=dataset.workflow_states.assess_record(ImageRecord(path))
        dataset._refresh_cached_workflow_state(path,workflow=workflow,expected=expected)
    dataset.render_page()
    dataset_gallery_layout=dataset.gallery_toolbar.parentWidget().layout()
    dataset_toolbar_index=dataset_gallery_layout.indexOf(dataset.gallery_toolbar)
    if (
        dataset_toolbar_index<0
        or dataset_toolbar_index+1>=dataset_gallery_layout.count()
        or dataset_gallery_layout.itemAt(dataset_toolbar_index+1).widget()
           is not dataset.gallery_scroll
    ):
        raise RuntimeError(
            "Dataset preparation or another control separates the gallery header from its cards."
        )
    if not all(
        card.library_label.text()=="Visual Dataset"
        for card in dataset.cards.values()
    ):
        raise RuntimeError("Dataset cards do not show their named source library.")
    if hasattr(dataset,"selection_actions"):
        raise RuntimeError("Dataset retains the removed duplicate Actions menu.")
    dataset_card_action_ids={
        action[0] for card in dataset.cards.values() for action in card._file_actions
    }
    expected_dataset_card_actions={
        "resize","library","reorganize","recycle","ingest",
        "backup_metadata","export_training","add_to_collection",
    }
    library_action_labels={
        action.text() for action in dataset.library_actions.menu().actions()
        if not action.isSeparator()
    }
    expected_library_action_labels={
        "Import External Evidence…","Find Duplicate and Similar Images…",
        "Audit Folder Organization…","Open Problems Folder…",
        "Open Recycle Bin and Orphan Recovery…",
    }
    if (dataset_card_action_ids!=expected_dataset_card_actions
            or library_action_labels!=expected_library_action_labels):
        raise RuntimeError(
            "Dataset contextual image actions or maintenance-only Library "
            "Actions are incomplete or duplicated: "
            f"card_actions={sorted(dataset_card_action_ids)!r}, "
            f"library_actions={sorted(library_action_labels)!r}."
        )
    if (dataset.preparation_controls.action_button.text()!="Re-run Preparation…"
            or dataset.preparation_controls.action_button.isEnabled()):
        raise RuntimeError("Dataset Complete does not require an explicit preparation selection.")
    dataset_card_ids={path:id(card) for path,card in dataset.cards.items()}
    dataset.inspect_image(str(reference)); settle(app,120)
    wait_for_dataset_inspection(
        app,dataset,str(reference),"Dataset selected-image inspection",
    )
    if (dataset.gallery_scroll.horizontalScrollBar().maximum()!=0
            or dataset.gallery._columns!=dataset.gallery_columns()
            or dataset_card_ids!={path:id(card) for path,card in dataset.cards.items()}):
        raise RuntimeError(
            "Dataset gallery did not reflow after its selected-image sidebar opened "
            f"(scroll={dataset.gallery_scroll.horizontalScrollBar().maximum()}, "
            f"columns={dataset.gallery._columns}/{dataset.gallery_columns()})."
        )
    if (dataset.tabs.count()!=4 or dataset.tabs.tabText(0)!="Summary"
            or not dataset.tabs.tabText(1).startswith("Quick Review")
            or dataset.tabs.tabText(2)!="Training" or dataset.tabs.tabText(3)!="Issues"
            or "1girl, solo, blue eyes, outdoors" not in dataset.overview.toPlainText()
            or not all(value in dataset.overview.toPlainText() for value in (
                "A character standing outdoors and looking toward the viewer.",
                "A second confirmed description.",
            )) or not dataset.overview.edit_button.isVisible()
            or dataset.overview.source_details_text.isVisible()):
        raise RuntimeError(
            "Dataset did not preserve its Summary, Quick Review, Training, and "
            "Issues inspector views: "
            f"tabs={[dataset.tabs.tabText(index) for index in range(dataset.tabs.count())]!r}, "
            f"summary={dataset.overview.toPlainText()!r}."
        )
    if not dataset.cards or not all(card.allow_data_edit for card in dataset.cards.values()):
        raise RuntimeError("Dataset gallery cards lost the universal image-data editor action.")
    if any(button.text().startswith("Edit image data") for button in dataset.findChildren(QAbstractButton)):
        raise RuntimeError("Dataset retains a redundant inspector editor button after direct gallery editing was restored.")
    if dataset.state_filter.itemText(0)!="All complete images" or dataset.projection_filter.itemText(0)!="All TXT projections":
        raise RuntimeError("Dataset does not separate goal-oriented Image Knowledge states from TXT projection maintenance.")
    if "backup_metadata" not in dataset_card_action_ids:
        raise RuntimeError("Dataset selected-image maintenance omits the explicit Metadata backup action.")
    first_card=dataset.cards.get(str(reference))
    if first_card and (not first_card.property("selected") or first_card.visual_status=="neutral" or first_card.status_frame.property("visualStatus")=="neutral"):
        raise RuntimeError("Dataset active-image emphasis replaced its Image Knowledge status.")
    if first_card:
        selection_started=time.perf_counter(); QTest.mouseClick(first_card.preview,Qt.LeftButton,Qt.NoModifier)
        dataset_selection_seconds=time.perf_counter()-selection_started
        if dataset_selection_seconds>.20:
            raise RuntimeError(f"Dataset selection blocked the interface for {dataset_selection_seconds:.3f}s.")
        if dataset.batch_selected!={str(reference)}: raise RuntimeError("Gallery click did not create a quick single selection.")
        first_context_menu,first_context_actions=first_card._build_context_menu()
        if any(
            scope!="this" for _action_id,scope
            in first_context_actions["file_actions"].values()
        ):
            raise RuntimeError("Dataset single-card context actions widen beyond that image.")
        first_context_menu.close()
        if any(button.text()=="Review Data…" and button.isVisible() for button in dataset.findChildren(QPushButton)):
            raise RuntimeError("Dataset duplicates the established card editor route with a Review Data button.")
        if dataset.preparation_controls.action_button.text()!=\
                "Re-run Preparation (1)…":
            raise RuntimeError("Dataset preparation does not follow the explicit gallery selection.")
    second_card=dataset.cards.get(str(status_reference))
    if second_card:
        QTest.mouseClick(second_card.preview,Qt.LeftButton,Qt.ControlModifier)
        if dataset.batch_selected!={str(reference),str(status_reference)}: raise RuntimeError("Gallery Ctrl-click did not toggle a multi-selection.")
        if not first_card.property("marked") or not second_card.property("marked") or first_card.mark.isVisible() or second_card.mark.isVisible():
            raise RuntimeError("Multi-selection is not visibly carried by the gallery cards themselves.")
    third_card=dataset.cards.get(str(ingest_partial))
    if third_card:
        QTest.mouseClick(third_card.preview,Qt.LeftButton,Qt.ShiftModifier)
        if dataset.batch_selected!={str(status_reference),str(ingest_partial)}:
            raise RuntimeError("Gallery Shift-click did not select the expected contiguous range.")
    wait_for_dataset_inspection(
        app,dataset,str(dataset.current_path),"Dataset background image details",
    )
    settle(app,120); report["screens"].append(capture(app,window,"1080p_dataset_selected_gallery",1920,1040))
    report["screens"].append(capture(app,window,"narrow_dataset_selected_inspector",900,700))
    if not dataset.inspector_back_button.isVisible():
        raise RuntimeError(
            "Dataset's narrow selected-image layout does not provide a clean return path."
        )
    window.resize(1920,1040); settle(app,80)
    if any(button.text().startswith("More Bulk Actions") for button in dataset.findChildren(QAbstractButton)):
        raise RuntimeError("Dataset retains the redundant extra bulk-actions disclosure.")
    dataset_context_card=third_card or second_card or first_card
    dataset_actions_menu,dataset_context_actions=dataset_context_card._build_context_menu()
    if ({action_id for action_id,_scope in dataset_context_actions["file_actions"].values()}
            !=expected_dataset_card_actions
            or any(scope!="selected" for _action_id,scope
                   in dataset_context_actions["file_actions"].values())):
        raise RuntimeError(
            "Dataset selected-card context actions lose their exact selected-image scope."
        )
    dataset_actions_menu.popup(dataset_context_card.mapToGlobal(QPoint(0,dataset_context_card.height())))
    settle(app,50); dataset_actions_size=dataset_actions_menu.sizeHint()
    report["screens"].append(capture(app,dataset_actions_menu,"1080p_dataset_context_actions_menu",max(360,dataset_actions_size.width()),dataset_actions_size.height()))
    dataset_actions_menu.hide()
    online_only=OUTPUT/"visual-online-only.png"
    visual_dataset_manager.images.append(online_only)
    visual_dataset_manager.storage_states[online_only]=LibraryFileAvailability(
        LibraryFileState.ONLINE_ONLY,
        "The image is saved in the catalog but is not fully present on this computer.",
        "Make it available offline in the sync provider, then refresh this library.",
        False,
        False,
    )
    set_dataset_layout_scope(dataset,(reference,online_only))
    dataset.batch_selected={str(reference),str(online_only)}
    dataset.render_page(); dataset.inspect_image(str(online_only)); settle(app,120)
    held_card=dataset.cards.get(str(online_only))
    held_context_menu,held_context_actions=(
        held_card._build_context_menu() if held_card is not None else (None,{"file_actions":{}})
    )
    if (
        held_card is None or held_card.storage_readable or held_card.allow_data_edit
        or "Online-only" not in dataset.overview.toPlainText()
        or "1 unavailable" not in dataset.selection_label.text()
        or any(action.isEnabled() for action in held_context_actions["file_actions"])
        or dataset.preparation_controls.action_button.isEnabled()
        or dataset.inspector_external_button.isEnabled()
        or any(button.isEnabled() for button in dataset.inspector_write_buttons)
        or "actions are unavailable" not in dataset.editor_hint.text()
    ):
        raise RuntimeError(
            "Dataset does not disclose and safely hold an online-only image in a mixed selection."
        )
    if held_context_menu is not None:
        held_context_menu.close()
    report["screens"].append(capture(
        app,window,"1080p_dataset_online_only_selection",1920,1040,
    ))
    visual_dataset_manager.images=[reference,status_reference,ingest_partial]
    visual_dataset_manager.storage_states.pop(online_only,None)
    set_dataset_layout_scope(dataset,(reference,status_reference,ingest_partial))
    dataset.batch_selected=set(); dataset.inspect_image(str(reference),dataset_record)
    dataset.render_page(); settle(app,80)
    dataset_move_dialog=LibraryMovePreviewDialog(
        move_plan,window,source_context="the current library",
        include_projection_options=False,
    )
    dataset_move_dialog.show(); settle(app,80)
    dataset_move_dialog.help_button.click(); settle(app,40)
    dataset_move_help=dataset_move_dialog.help_button._help_dialog
    source_guidance=dataset_move_help.guide.toPlainText()
    dataset_move_help.close(); settle(app,40)
    if (
        dataset_move_dialog.sync_txt is not None
        or "current library" not in source_guidance
    ):
        raise RuntimeError(
            "Dataset move preview duplicated projection controls or lost its source context."
        )
    report["screens"].append(capture(
        app,dataset_move_dialog,"1080p_dataset_move_to_library_preview",1040,760,
    ))
    dataset_move_dialog.close()
    visual_profile=dataset.export_profiles.duplicate(
        dataset.export_profiles.resolve("collectigen.sdxl.tags-only"),
        "Visual test profile",
    ).profile
    training_export_dialog=_TrainingTXTExportDialog(
        dataset_record,dataset.characters,window.state.knowledge,
        dataset.settings.export_content_level,window,
        current_profile_id=visual_profile.profile_id,
        profile_store=dataset.export_profiles,
    )
    training_export_dialog.show(); settle(app,80)
    if "My profile" not in training_export_dialog.profile_choice.currentText():
        raise RuntimeError("Training TXT export does not expose the saved user profile.")
    report["screens"].append(capture(
        app,training_export_dialog,"1080p_training_txt_export_profile",760,470
    ))
    visual_training_backup=OUTPUT/"full-training-export-protected-backups"
    visual_training_backup.mkdir(parents=True,exist_ok=True)
    visual_training_source=OUTPUT/"full-training-export-library"
    visual_training_source.mkdir(parents=True,exist_ok=True)
    visual_training_reference=visual_training_source/reference.name
    visual_training_reference.write_bytes(reference.read_bytes())
    visual_training_record=ImageRecord(visual_training_reference)
    visual_training_record.annotation=copy.deepcopy(dataset_record.annotation)
    visual_training_record.modified=True
    visual_training_record.save(export_txt=False,force=True)
    visual_training_policy=ExternalWritePolicy(
        "always",str(visual_training_backup),
    )
    visual_training_registry=LibraryProfileRegistry((LibraryProfile.create(
        "Visual Training Source",visual_training_source,LibraryRole.LOCAL_ONLY,
    ),))
    training_destination_dialog=TrainingTXTExportDestinationDialog(
        visual_training_policy,visual_training_registry,window,
    )
    training_destination_dialog.show(); settle(app,80)
    if (
        training_destination_dialog.destination_mode!="adjacent"
        or not training_destination_dialog.continue_button.isEnabled()
    ):
        raise RuntimeError(
            "Training TXT destination choice lost its protected adjacent default."
        )
    report["screens"].append(capture(
        app,training_destination_dialog,
        "1080p_training_txt_export_destination",760,470,
    ))
    training_destination_dialog.close()
    visual_training_target=visual_training_reference.with_suffix(".txt")
    visual_training_target.write_text(
        "older caption",encoding="utf-8",
    )
    visual_boundary=visual_training_policy.boundary_for_pairs(
        visual_training_registry,
        ((visual_training_reference,visual_training_target),),
        backup_enabled=True,
    )
    training_export_plan=DatasetCaptionExportService(
        window.state.knowledge,dataset.characters,dataset.categories,
    ).preview(
        (visual_training_reference,),None,
        dataset_root=visual_training_source,
        profile=training_export_dialog.selected_profile(),
        destination_mode="adjacent",backup_enabled=True,
        backup_directory=visual_training_backup,
        external_policy_fingerprint=visual_training_policy.fingerprint(),
        privacy_confirmation_required=visual_boundary.confirmation_required,
        privacy_message=visual_boundary.message,
    )
    training_export_plan_dialog=TrainingTXTExportPlanDialog(
        training_export_plan,window,
    )
    training_export_plan_dialog.show(); settle(app,80)
    if training_export_plan_dialog.privacy_confirmation is not None:
        training_export_plan_dialog.privacy_confirmation.setChecked(True)
        settle(app,30)
    if (
        training_export_plan.write_count!=1
        or training_export_plan.items[0].disposition!="replace"
        or training_export_plan_dialog.tree.topLevelItemCount()!=1
        or not training_export_plan_dialog.export_button.isEnabled()
    ):
        raise RuntimeError(
            "Training TXT aggregate plan lost its exact replacement disclosure."
        )
    report["screens"].append(capture(
        app,training_export_plan_dialog,
        "1080p_training_txt_export_plan",1180,720,
    ))
    training_export_plan_dialog.close()
    profile_manager=ExportProfileManagerDialog(
        dataset.export_profiles,dataset_record,dataset.characters,
        window.state.knowledge,dataset.settings.export_content_level,window,
        current_profile_id=visual_profile.profile_id,
    )
    profile_manager.show(); settle(app,80)
    if (
        profile_manager.profile_list.count()!=len(dataset.export_profiles.all_profiles())
        or not profile_manager.save_button.isEnabled()
        or profile_manager.preview.toPlainText()!="1girl, solo, blue eyes, outdoors"
    ):
        raise RuntimeError("Training profile administration did not expose the editable saved profile and exact preview.")
    profile_manager.inclusion_checks["include_plain_language"].setChecked(True)
    profile_manager._save_profile(); settle(app,80)
    if (
        profile_manager.save_status.text()!="Saved Visual test profile v2."
        or profile_manager._current_profile.version!=2
        or "A character standing outdoors" not in profile_manager.preview.toPlainText()
    ):
        raise RuntimeError("Training profile administration did not save, version, and preview the changed profile.")
    report["screens"].append(capture(
        app,profile_manager,"1080p_training_profile_manager",1060,760
    ))
    profile_manager.close()
    training_export_dialog.close()
    dataset._invalidate_inspection_cache(reference)
    dataset.inspect_image(str(reference),dataset_record)
    wait_for_dataset_inspection(
        app,dataset,str(reference),"Dataset training projection explanation",
    )
    training_details=dataset.training_preview.toPlainText()
    if (
        "Projection summary" not in training_details
        or "Export Training TXT… previews the complete caption." not in training_details
        or "Projection decisions" not in training_details
        or "EMITTED" not in training_details
        or "Training Export Health:" not in training_details
        or dataset.training_preview.summary_card.isHidden()
        or dataset.training_preview.decisions_toggle.isHidden()
        or not dataset.training_preview.decisions.isHidden()
        or "Projection Decisions" not in dataset.training_preview.decisions_toggle.text()
        or "projection decisions" not in dataset.training_preview.decisions.accessibleDescription()
    ):
        raise RuntimeError(
            "Dataset Training does not keep its compact summary visible and exact decisions disclosed on demand: "
            +repr(training_details[:1200])
        )
    export_preview=dataset._training_export_profile().project(
        dataset_record.annotation,
        dataset.characters,
        dataset.state.knowledge,
    ).render()
    if export_preview and export_preview in training_details:
        raise RuntimeError(
            "Dataset Training repeats the complete projected caption from the export preview."
        )
    dataset.tabs.setCurrentWidget(dataset.training_preview); settle(app,80)
    dataset.training_preview.decisions_toggle.click(); settle(app,40)
    if (
        dataset.training_preview.decisions.isHidden()
        or "EMITTED" not in dataset.training_preview.decisions.toPlainText()
        or dataset.training_preview.decisions_toggle.text()!="Hide Projection Decisions"
    ):
        raise RuntimeError("Dataset Training projection decisions are not available through the disclosure control.")
    dataset.training_preview.decisions_toggle.click(); settle(app,40)
    report["screens"].append(capture(app,window,"1080p_dataset_training_preview",1920,1040))
    dataset.tabs.setCurrentWidget(dataset.issue_tab); settle(app,80)
    health_details=dataset.issue_details.toPlainText()
    if (
        "Image Knowledge completeness:" not in health_details
        or "Training Export Health —" not in health_details
        or "Metadata Backup Health —" not in health_details
        or health_details.count("does not lower Image Knowledge completeness") != 2
    ):
        raise RuntimeError(
            "Dataset Issues does not keep Image Knowledge and optional-output health separate: "
            +repr(health_details[:1600])
        )
    report["screens"].append(capture(app,window,"1080p_dataset_issues",1920,1040))
    dataset.workflow_tabs.setCurrentIndex(1); settle(app,80)
    report["screens"].append(capture(app,window,"1080p_dataset_focused_review",1920,1040))
    dataset.workflow_tabs.setCurrentIndex(0)
    checkpoint("dataset states")
    review=window.review_page; window.navigation.setCurrentRow(3); window.resize(1920,1040)
    for category_combo in (review.category,review.group_category):
        if (category_combo.completer().filterMode()!=Qt.MatchContains
                or category_combo.maxVisibleItems()!=12
                or category_combo.completer().maxVisibleItems()!=12
                or "any part of a category path" not in category_combo.lineEdit().placeholderText()):
            raise RuntimeError("Review Center category choices do not use the shared bounded contains-search contract.")
    category_probe_label=next(
        review.category.itemText(index)
        for index in range(review.category.count())
        if any(len(token)>=8 for token in re.findall(r"[A-Za-z]+",review.category.itemText(index)))
    )
    category_probe_token=max(
        re.findall(r"[A-Za-z]+",category_probe_label),key=len,
    )
    review.category.completer().setCompletionPrefix(category_probe_token[1:-1])
    category_completions=review.category.completer().completionModel()
    if category_probe_label not in {
        str(category_completions.index(row,0).data())
        for row in range(category_completions.rowCount())
    }:
        raise RuntimeError("Review Center category search does not match an interior category-name fragment.")
    image_task=ReviewTask(
        id="visual_image_question",task_type="image_question",title="Confirm missing tag: blue eyes",
        image_path=str(reference),description="The folder suggests this image should include the blue eyes tag.",
        details={"action":"add_sdxl_tags","values":["blue eyes"],"source":"folder organization","confidence":.95},
    )
    review.tasks.tasks[image_task.id]=image_task; review.questions.clear()
    item=QTreeWidgetItem((review.friendly_type(image_task.task_type),review.friendly_title(image_task))); item.setData(0,Qt.UserRole,image_task.id)
    review.questions.addTopLevelItem(item); review.questions.setCurrentItem(item); settle(app,120)
    report["screens"].append(capture(app,window,"1080p_review_image_question",1920,1040))
    merge_record=ImageRecord(reference); merge_record.annotation.sdxl_tags=["shirt","blue shirt","striped shirt","solo"]
    merge_record.modified=True; merge_record.save(export_txt=False,force=True)
    merge_rule=MergeRule("visual_merge_rule",["shirt","blue shirt","striped shirt"],"blue striped shirt",description="Keep the more specific combined clothing tag.")
    review.tags.merge_rules[merge_rule.id]=merge_rule
    merge_task=ReviewTask(
        id="visual_merge_question",task_type="merge_suggestion",title="Clean up clothing tags",
        image_path=str(reference),description="Replace overlapping clothing tags.",
        details={"rule_id":merge_rule.id,"location":"sdxl_tags","source_tags":merge_rule.source_tags,"target_tag":merge_rule.target_tag},
    )
    review.tasks.tasks[merge_task.id]=merge_task; review.questions.clear()
    item=QTreeWidgetItem((review.friendly_type(merge_task.task_type),review.friendly_title(merge_task))); item.setData(0,Qt.UserRole,merge_task.id)
    review.questions.addTopLevelItem(item); review.questions.setCurrentItem(item); settle(app,120)
    report["screens"].append(capture(app,window,"1080p_review_merge_cleanup",1920,1040))
    checkpoint("review image and merge questions")
    tag_task=ReviewTask(
        id="visual_tag_examples",task_type="new_tag",title="Review new tag: blue eyes",
        image_path=str(reference),details={"tag":"blue eyes","seen_count":1},
    )
    tag_task_two=ReviewTask(
        id="visual_tag_examples_two",task_type="new_tag",title="Review new tag: green eyes",
        image_path=str(reference),details={"tag":"green eyes","seen_count":1},
    )
    review.tasks.tasks[tag_task.id]=tag_task; review.tasks.tasks[tag_task_two.id]=tag_task_two; review.questions.clear()
    item=QTreeWidgetItem((review.friendly_type(tag_task.task_type),review.friendly_title(tag_task))); item.setData(0,Qt.UserRole,tag_task.id)
    second_item=QTreeWidgetItem((review.friendly_type(tag_task_two.task_type),review.friendly_title(tag_task_two))); second_item.setData(0,Qt.UserRole,tag_task_two.id)
    review.questions.addTopLevelItems((item,second_item)); review.questions.setCurrentItem(item); second_item.setSelected(True); settle(app,240)
    if (not review.examples_panel.isVisible() or not review.open_image.isHidden()
            or not review.shared_apply_button.isVisible() or not review.shared_apply_button.isEnabled()
            or review.editor.currentWidget() is not review.tag_editor
            or "2 exact SDXL Tags" not in review.tag_scope.text()
            or len(review.selected_tasks())!=2):
        raise RuntimeError("Review Center did not embed examples or expose a compatible multi-question exact-tag decision.")
    if not any(card.context_note.isVisible() and "Supports:" in card.context_note.text() for card in review.context_gallery.cards.values()):
        raise RuntimeError("Review Center shared evidence cards do not identify selected-tag coverage.")
    report["screens"].append(capture(app,window,"1080p_review_shared_decision",1920,1040))
    apply_theme(app,"dark",True); settle(app,100)
    report["screens"].append(capture(app,window,"1080p_review_shared_decision_dark_color_blind",1920,1040))
    apply_theme(app,window.settings.ui_theme,window.settings.color_blind_mode)
    safe_preview=ReviewSafeBatchPreview(
        knowledge_items=[ReviewSafeKnowledgeItem(
            tag_task.id,"new_tag",("blue eyes",),
            {"confidence":.98,"category":"appearance","reason":"Exact saved evidence"},"visual",
        )],
    )
    safe_dialog,_=review._safe_confirmation_box(safe_preview); safe_dialog.show(); settle(app,100)
    report["screens"].append(capture(app,safe_dialog,"1080p_review_safe_suggestions_confirmation",900,760))
    apply_theme(app,"dark",True); settle(app,100)
    report["screens"].append(capture(app,safe_dialog,"1080p_review_safe_suggestions_confirmation_dark_color_blind",900,760))
    safe_dialog.close(); apply_theme(app,window.settings.ui_theme,window.settings.color_blind_mode)
    guided_record=ImageRecord(reference); guided_record.annotation.source["candidate_findings"]=[{
        "kind":"tag","value":"visual synthetic species","sources":["Local AI"],
    }]
    guided_record.modified=True; guided_record.save_sidecar(force=True)
    review.tags.add_known_tag("visual synthetic species",category="species"); review.tags.save()
    guided=GuidedTagReviewDialog(window.state,review.categories,review.characters,window)
    guided.show(); settle(app,100)
    if (not guided.review_workspace.isHidden() or guided.empty_panel.isHidden()
            or guided.choice_results.topLevelItemCount()!=0):
        raise RuntimeError("Guided Tag Review does not begin with its queue-building empty state.")
    report["screens"].append(capture(app,guided,"1080p_review_guided_tag_empty",1240,790))
    guided.topic.setCurrentIndex(guided.topic.findData("species")); guided.choice_search.setText("visual synthetic species"); guided.refresh_choices()
    guided_entry=guided.service.entry_for_image(reference,"species")
    guided.entries=[guided_entry]; guided.position=0; guided._show_current(); settle(app,100)
    if (guided.candidates.topLevelItemCount()!=1 or guided.choice_results.topLevelItemCount()!=1
            or guided.no_value.text()!="No Applicable Value" or not guided.apply.isEnabled()):
        raise RuntimeError("Guided Tag Review does not expose the scoped proposal, known value, and distinct absence action.")
    report["screens"].append(capture(app,guided,"1080p_review_guided_tag_queue",1240,790))
    apply_theme(app,"dark",True); guided.gallery._refresh(); settle(app,220); report["screens"].append(capture(app,guided,"1080p_review_guided_tag_queue_dark_color_blind",1240,790))
    apply_theme(app,window.settings.ui_theme,window.settings.color_blind_mode); guided.close(); guided.pool.waitForDone(2000)
    checkpoint("review tag examples and guided queue")
    review.tasks.tasks.pop(image_task.id,None); review.tasks.tasks.pop(merge_task.id,None); review.tasks.tasks.pop(tag_task.id,None); review.tasks.tasks.pop(tag_task_two.id,None)
    review.tags.merge_rules.pop(merge_rule.id,None); review.refresh()
    editor_record=ImageRecord(reference)
    editor_record.annotation.sdxl_tags=["general","1girl","long hair","blue eyes","looking at viewer"]
    editor_record.annotation.uncategorized=["solo"]
    editor_record.annotation.scene["location"]=["outdoors"]
    editor_record.annotation.objects=[]
    visual_source_tag=window.state.knowledge.add_known_tag(
        "Visual Character Source",category="copyright_series",
    )
    visual_hero_tag=window.state.knowledge.add_known_tag(
        "Visual Character Hero",category="character_identity",
    )
    visual_rival_tag=window.state.knowledge.add_known_tag(
        "Visual Character Rival",category="character_identity",
    )
    visual_outfit_tag=window.state.knowledge.add_known_tag(
        "Visual Character Winter Outfit",category="character_outfit",
    )
    # Earlier Knowledge scenarios intentionally save through a separate
    # CharacterDatabase instance. Refresh the Ingest-owned instance before the
    # next write so the stale-file guard remains exercised instead of bypassed.
    window.ingest_page.characters.load()
    visual_source=window.ingest_page.characters.add_series(
        "Visual Character Source",
    )
    visual_hero=window.ingest_page.characters.add_character(
        "Visual Character Hero",series_id=visual_source.id,
    )
    visual_rival=window.ingest_page.characters.add_character(
        "Visual Character Rival",series_id=visual_source.id,
    )
    visual_outfit=window.ingest_page.characters.add_outfit(
        "Visual Character Winter Outfit",character_ids=[visual_hero.id],
        series_id=visual_source.id,
    )
    visual_source.knowledge_tag={
        "tag_id":visual_source_tag.id,"status":"reviewed",
    }
    visual_hero.knowledge_tag={
        "tag_id":visual_hero_tag.id,"status":"reviewed",
    }
    visual_rival.knowledge_tag={
        "tag_id":visual_rival_tag.id,"status":"reviewed",
    }
    visual_outfit.knowledge_tag={
        "tag_id":visual_outfit_tag.id,"status":"reviewed",
    }
    editor_record.annotation.sdxl_tags.extend((
        visual_hero_tag.display,visual_rival_tag.display,
        visual_outfit_tag.display,
    ))
    visual_object_identity=window.state.knowledge.add_known_tag(
        "Visual Test Shirt",category="test",
    )
    visual_object_fact=window.state.knowledge.add_known_tag(
        "Visual Test Button",category="test",
    )
    visual_object=editor_record.annotation.add_object(
        identity_tag_id=visual_object_identity.id,
        identity_tag=visual_object_identity.display,
    )
    visual_object.tags=[visual_object_fact.display]
    editor_record.annotation.tag_identities={
        normalize_tag(value):record.id
        for value in editor_record.annotation.all_structured_tags()
        if (record:=window.state.knowledge.find(value)) is not None
    }
    editor_record.annotation.plain_language=["A character standing outdoors and looking toward the viewer."]
    # Keep the shared source in the manual-review branch so this capture covers
    # the explicit suggestion and Add Suggested Tags action rather than the
    # default automatic source addition.
    editor_record.annotation.source["character_source_autofill"]={
        "version":1,"enabled":False,"excluded_tag_ids":[],
    }
    editor_record.annotation.source["rejected_tags"]=["signature"]
    editor_record.annotation.source["rejected_descriptions"]=["A discarded description."]
    editor_record.annotation.source["candidate_findings"]=[{
        "kind":"ambiguous","value":"person by river","sources":["External TXT"],
        "review_required":True,
    }]
    long_ai_description=(
        "A character standing outdoors wears a red scarf. "
        "She is looking toward the viewer. "
        "Trees and a bright sky fill the background. "
        "Soft daylight illuminates the scene."
    )
    editor_record.annotation.ai_evidence=[AIEvidence(
        model_id="visual/tagger",kind="sdxl_tags",tags=[
            {"tag":"blue eyes","confidence":.96},
            {"tag":"red scarf","confidence":.91},
            {"tag":"green jacket","confidence":.88},
            {"tag":"black gloves","confidence":.84},
            {"tag":"questionable","confidence":.82},
        ],
    ),AIEvidence(
        model_id=JOYCAPTION_MODEL,kind="plain_language",plain_language=long_ai_description,
    ),AIEvidence(
        model_id=JOYCAPTION_MODEL,kind="plain_language",
        plain_language="An older accepted description that should not return as a finding.",
        decisions={"plain_language":"accepted"},
    )]
    editor_record.annotation.add_generation_record(parse_generation_payload(
        "a character outdoors\nNegative prompt: blurry\nSteps: 24, Sampler: Euler a, Seed: 42, Size: 1024x1024",
        source="Visual test",source_field="Parameters",
    ))
    editor_settings=copy.deepcopy(window.settings); editor_settings.save=lambda *_args,**_kwargs:None
    editor_settings.gallery_hidden_ratings=list({
        *editor_settings.gallery_hidden_ratings,"explicit",
    })
    editor_content_safety=GalleryContentSafetyPolicy(
        editor_settings,window.state.knowledge,window.state.dataset
    )
    editor_content_safety._latest[str(editor_record.image_path)]="explicit"
    editor_content_safety._basis[str(editor_record.image_path)]=(
        "Synthetic explicit rating for protected-preview visual coverage"
    )
    editor=ImageDataEditor(
        editor_record,settings=editor_settings,parent=window,allow_ai=True,knowledge=window.state.knowledge,
        characters=window.ingest_page.characters,
        queue_index=1,queue_count=3,
        content_safety=editor_content_safety,
    )
    editor.show(); settle(app,60)
    checkpoint("editor startup and protected preview")
    if (editor.preview.image_label.graphicsEffect() is None
            or not editor.protected_preview.reveal_button.isVisible()
            or not editor.protected_preview.protection_status.text().startswith("Preview Blurred")):
        raise RuntimeError(
            "The universal editor does not start with the current content "
            "protection visibly applied."
        )
    report["screens"].append(capture(
        app,editor,"1080p_image_data_editor_protected_preview",1180,760,
    ))
    editor.protected_preview.reveal_button.click(); settle(app,30)
    if (editor.preview.image_label.graphicsEffect() is not None
            or not editor.protected_preview.protection_status.text().startswith("Temporarily Revealed")
            or editor.protected_preview.reveal_button.text()!="Hide Preview"):
        raise RuntimeError(
            "The universal editor does not expose a clear local temporary reveal."
        )
    report["screens"].append(capture(
        app,editor,"1080p_image_data_editor_temporary_reveal",1180,760,
    ))
    editor.prepare_for_privacy_capture(); settle(app,30)
    if editor.preview.image_label.graphicsEffect() is None:
        raise RuntimeError(
            "The universal editor did not restore protection for feedback capture."
        )
    if (
        editor._feedback_button is None
        or not editor._feedback_button.isVisibleTo(editor)
        or editor._feedback_button.text()!="Feedback\u2026"
    ):
        raise RuntimeError(
            "The universal editor does not expose its shared Feedback action."
        )
    visible_editor_tabs=[
        editor.tabs.tabText(index) for index in range(editor.tabs.count())
    ]
    if (editor.tabs.currentWidget() is not editor.image_data_tab
            or not editor.tabs.tabText(0).startswith("Image Knowledge")
            or hasattr(editor,"review_findings_tab")
            or editor.tabs.indexOf(editor.character_tab)<0):
        raise RuntimeError(
            "The universal editor does not open in the typed Image Knowledge "
            "workspace or does not expose the tag-rooted Character "
            f"tabs: {visible_editor_tabs!r}."
        )
    confirmed_review_tags={chip.value for chip in editor.tag_chips._chips}
    confirmed_tag_count=len(editor._current_confirmed_tags())
    if ("1girl" not in confirmed_review_tags
            or editor_record.annotation.plain_language[0] not in editor.prose.toPlainText()
            or editor.confirmed_tag_filter.currentData()!="all"
            or len(confirmed_review_tags)!=confirmed_tag_count
            or not all(not chip.remove_button.isHidden() for chip in editor.tag_chips._chips)
            or any(not chip.accessibleName().startswith("Confirmed SDXL Tag") for chip in editor.tag_chips._chips)):
        raise RuntimeError(
            "The typed Image Knowledge and Descriptions workspaces do not expose "
            "canonical confirmed Image Knowledge."
        )
    ignored_index=editor.tabs.indexOf(editor.ignored_tab)
    if (ignored_index<0 or editor.tabs.tabText(ignored_index)!="Ignored" or editor.ignored_items.topLevelItemCount()!=2
            or editor.ignored_items.headerItem().text(0)!="Information"
            or editor.restore_ignored_button.text()!="Restore Selected"
            or "signature" not in {editor.ignored_items.topLevelItem(index).text(0) for index in range(editor.ignored_items.topLevelItemCount())}
            or any(not editor.ignored_items.topLevelItem(index).text(1).startswith("Ignored ")
                   for index in range(editor.ignored_items.topLevelItemCount()))):
        raise RuntimeError("The universal editor does not expose per-image ignored findings for review.")
    if (hasattr(editor,"character_type") or hasattr(editor,"known_character")
            or not editor.tabs.tabText(editor.tabs.indexOf(editor.image_data_tab)).startswith("Image Knowledge")
            or not editor.tabs.tabText(editor.tabs.indexOf(editor.description_tab)).startswith("Descriptions")
            or not editor.tabs.tabText(editor.tabs.indexOf(editor.character_tab)).startswith("Characters")
            or not editor.description_tab.isAncestorOf(editor.prose)):
        raise RuntimeError("The editor does not keep review in focused, tag-rooted workspaces.")
    editor.tabs.setCurrentWidget(editor.character_tab); settle(app,40)
    if (editor._character_view.identity_count!=2
            or editor._character_view.ownership_state!="Ownership not specified"
            or editor._character_view.suggested_values!=(visual_source_tag.display,)
            or editor.character_facts.topLevelItemCount()!=3
            or not editor.stage_legacy_character_tags_button.isVisible()
            or not editor.review_character_ownership_button.isVisible()
            or not editor.review_character_ownership_button.isEnabled()):
        raise RuntimeError(
            "The Character view does not group multiple stable identity tags, "
            "retain unassigned ownership, and offer the reviewed source and "
            "optional exact-owner actions."
        )
    report["screens"].append(capture(
        app,editor,"1080p_image_data_editor_characters_multiple",1180,760,
    ))
    editor.stage_legacy_character_tags_button.click(); settle(app,40)
    character_groups={
        editor.character_facts.topLevelItem(index).text(0)
        for index in range(editor.character_facts.topLevelItemCount())
    }
    if character_groups!={
        visual_hero.name,visual_rival.name,"Shared Character Tags",
    }:
        raise RuntimeError(
            "A reviewed Character Source shared by multiple confirmed identities "
            f"was presented as one owner's fact: {character_groups!r}."
        )
    report["screens"].append(capture(
        app,editor,"1080p_image_data_editor_characters_shared",1180,760,
    ))
    visual_legacy=editor_record.annotation.add_character(
        character_id=visual_hero.id,role="foreground",
    )
    visual_legacy.outfit_ids=[visual_outfit.id]
    visual_legacy.tags["appearance"]=["blue eyes"]
    visual_legacy.extra_fields["future_visual_field"]={"keep":True}
    editor._working_characters=copy.deepcopy(
        editor_record.annotation.characters
    )
    editor._original_characters=[
        item.to_dict() for item in editor_record.annotation.characters
    ]
    editor._refresh_character_view(); settle(app,30)
    if (len(editor._character_view.legacy_contexts)!=1
            or not editor.legacy_character_group.isVisible()
            or editor.legacy_character_assignments.topLevelItemCount()!=1):
        raise RuntimeError(
            "The Character view does not preserve and present retained legacy "
            "ownership context."
        )
    apply_theme(app,"dark",True); settle(app,60)
    report["screens"].append(capture(
        app,editor,"1080p_image_data_editor_characters_legacy_dark_color_blind",
        1180,760,
    ))
    apply_theme(app,window.settings.ui_theme,window.settings.color_blind_mode)
    editor_record.annotation.characters=[]
    editor._working_characters=[]
    editor._original_characters=[]
    editor._undo_tag_change()
    editor._refresh_character_view()
    if (editor._source_autofill_state!=(False,frozenset({visual_source_tag.id}))
            or not editor.has_unsaved_changes()):
        raise RuntimeError("Undoing a suggested Character Source did not retain its explicit per-image exclusion.")
    # End the synthetic Character scenario with its original record baseline.
    # The following independent layout and Prepare checks require a clean editor;
    # Undo correctly leaves a durable source-automation override pending Save.
    editor._adopt_recovered_record(editor_record)
    editor.tabs.setCurrentWidget(editor.image_data_tab); settle(app,40)
    retained_objects=tuple(editor._working_objects)
    retained_object=(
        retained_objects[0] if len(retained_objects)==1 else None
    )
    retired_object_widgets=(
        "objects_tab","object_assignment","object_identity_chips",
        "object_tag_chips",
    )
    if (any(hasattr(editor,name) for name in retired_object_widgets)
            or retained_object is None
            or retained_object.id!=visual_object.id
            or retained_object.identity_tag_id!=visual_object_identity.id
            or retained_object.identity_tag!=visual_object_identity.display
            or tuple(retained_object.tags)!=(visual_object_fact.display,)):
        raise RuntimeError(
            "The universal editor does not preserve hidden per-image object ownership: "
            f"retired_widgets="
            f"{[name for name in retired_object_widgets if hasattr(editor,name)]!r}, "
            f"retained_objects={[item.to_dict() for item in retained_objects]!r}, "
            f"expected={visual_object.to_dict()!r}."
        )
    managed_tags={chip.value for chip in editor.tag_chips.container.findChildren(TagChip)}
    if not {"solo","outdoors"}<=managed_tags or len(managed_tags)!=len(editor._current_confirmed_tags()):
        raise RuntimeError("Image Knowledge omits confirmed tags stored in organized groups.")
    fitted=editor.preview.zoom_scale
    fitted_geometry=(editor.size(),editor.preview.viewport().size())
    editor.resize(
        max(1500, editor.width() + 200),
        max(900, editor.height() + 100),
    )
    settle(app,40)
    if editor.preview.zoom_scale<=fitted:
        raise RuntimeError(
            "The universal editor preview does not refit when its window grows: "
            f"before={fitted_geometry!r} at {fitted:.4f}, "
            f"after={(editor.size(),editor.preview.viewport().size())!r} "
            f"at {editor.preview.zoom_scale:.4f}."
        )
    refitted=editor.preview.zoom_scale; editor.preview.zoom_by(1.15)
    if editor.preview.zoom_scale<=refitted:
        raise RuntimeError("The shared single-image viewer cannot zoom in.")
    editor.preview.zoom_by(2.0); settle(app,20)
    horizontal=editor.preview.horizontalScrollBar(); vertical=editor.preview.verticalScrollBar()
    horizontal.setValue(horizontal.maximum()//2); vertical.setValue(vertical.maximum()//2)
    before_pan=(horizontal.value(),vertical.value())
    pan_start=editor.preview.viewport().rect().center(); pan_end=pan_start+QPoint(45,35)
    QTest.mousePress(editor.preview.viewport(),Qt.LeftButton,Qt.NoModifier,pan_start)
    QTest.mouseMove(editor.preview.viewport(),pan_end,20)
    QTest.mouseRelease(editor.preview.viewport(),Qt.LeftButton,Qt.NoModifier,pan_end)
    if before_pan==(horizontal.value(),vertical.value()):
        raise RuntimeError("The shared zoomed-image viewer cannot be panned by dragging.")
    editor.preview.fit_to_view(); editor.resize(1180,760); editor.tabs.setCurrentWidget(editor.image_data_tab)
    editor.tag_activity_tabs.setCurrentWidget(editor.available_tags_group); settle(app,40)
    checkpoint("editor preview interaction")
    chips=editor.tag_chips.container.findChildren(TagChip)
    if (not chips or not all(chip.remove_button.accessibleName().startswith("Remove SDXL Tag") for chip in chips)
            or not editor.tag_palette.isVisible()
            or not editor.image_data_tab.isAncestorOf(editor.tag_chips)
            or not editor.image_data_tab.isAncestorOf(editor.tag_palette)
            or editor.create_tag_button.text()!="Create New Tag\u2026"
            or editor.add_exact_tags_button.text()!="Paste Tag List\u2026"
            or not editor.available_tags_group.isAncestorOf(editor.create_tag_button)
            or not editor.available_tags_group.isAncestorOf(editor.add_exact_tags_button)
            or editor.tag_palette.filter_toggle.text()!="Filters…"
            or not editor.tag_palette.filters_panel.isHidden()
            or "reusable System Knowledge" not in editor.create_tag_button.toolTip()
            or "Paste comma-separated SDXL Tags" not in editor.add_exact_tags_button.toolTip()
            or not editor.new_tag_panel.isHidden()):
        raise RuntimeError("The Image Knowledge secondary workspaces do not expose stable-identity add and per-image remove actions clearly.")
    if ([editor.tag_palette.main.itemData(index) for index in range(3)]!=["__favorites__","__recent__","__all__"]
            or editor.tag_palette.main.accessibleName()!="Collection for all displayed Tags"
            or editor.tag_palette.child.accessibleName()!="Subcategory for both Tag panes"
            or "shared category and filters" not in editor.tag_palette.search.accessibleDescription()
            or editor.tag_palette.more.isVisible()!=(len(editor.tag_palette._records())>editor.tag_palette.limit)
            or "Showing" not in editor.tag_palette.count.text()):
        raise RuntimeError(
            "The Add Tags shared filters or paging controls are inconsistent: "
            f"main={editor.tag_palette.main.accessibleName()!r}, "
            f"child={editor.tag_palette.child.accessibleName()!r}, "
            f"count={editor.tag_palette.count.text()!r}, "
            f"more={editor.tag_palette.more.isVisible()}, limit={editor.tag_palette.limit}."
        )
    palette_chips=editor.tag_palette.container.findChildren(TagChoiceChip)
    if not palette_chips or any(chip.objectName()!="sdxlTagChip" or chip.label.text()!=chip.value for chip in palette_chips):
        raise RuntimeError("Known-tag palette results do not reuse the standard category-accented SDXL Tag chip presentation.")
    report["screens"].append(capture(app,editor,"1080p_image_data_editor_tag_palette",1180,760))
    editor.tag_palette.filter_toggle.setChecked(True); settle(app,30)
    if not editor.tag_palette.filters_panel.isVisibleTo(editor):
        raise RuntimeError("Add Tags does not reveal its compact category filters on demand.")
    report["screens"].append(capture(
        app,editor,"1080p_image_data_editor_tag_palette_filters",1180,760,
    ))
    editor.tag_palette.filter_toggle.setChecked(False); settle(app,20)
    image_chip=editor.tag_chips._chips[0]; image_menu=image_chip.image_actions_menu()
    image_labels=[action.text() for action in image_menu.actions() if not action.isSeparator()]
    if image_labels[:3]!=["Open Tag Details\u2026","Remove from This Image","Remove from This Image and Add to Its Ignore List"]:
        raise RuntimeError("Confirmed image tags do not expose explicit Tag Details and per-image remove/ignore actions.")
    image_menu.popup(image_chip.mapToGlobal(QPoint(0,image_chip.height()))); settle(app,30)
    image_menu_size=image_menu.sizeHint(); report["screens"].append(capture(app,image_menu,"1080p_image_data_editor_tag_actions",max(520,image_menu_size.width()),image_menu_size.height())); image_menu.hide()
    editor.add_exact_tags_button.click(); settle(app,30)
    if (not editor.new_tag_panel.isVisible() or editor.focusWidget() is not editor.new_tag
            or editor.add_tag_button.text()!="Resolve and Add"
            or "System Knowledge" not in editor.add_tag_button.toolTip()):
        raise RuntimeError("Paste Tag List does not reveal the compact stable-identity entry.")
    report["screens"].append(capture(app,editor,"1080p_image_data_editor_new_tag",1180,760))
    editor.new_tag_panel.hide()
    legacy_orphan="Legacy Orphan Visual"
    editor.current_tags.add(legacy_orphan)
    editor._refresh_tag_lists(); settle(app,30)
    orphan_chip=editor.tag_chips._chips[
        editor.tag_chips.index_of(legacy_orphan)
    ]
    orphan_labels=[
        action.text()
        for action in orphan_chip.image_actions_menu().actions()
        if not action.isSeparator()
    ]
    if (
        not editor.identity_repair_panel.isVisible()
        or "before this image can be saved"
        not in editor.identity_repair_status.text()
        or orphan_chip.stable_id
        or orphan_labels[0]!="Repair System Knowledge Identity\u2026"
    ):
        raise RuntimeError(
            "A legacy confirmed orphan does not expose the bounded identity "
            "repair state and repair-only chip action."
        )
    report["screens"].append(capture(
        app,editor,"1080p_image_data_editor_identity_repair",1180,760,
    ))
    editor.current_tags.remove(legacy_orphan)
    editor._refresh_tag_lists(); settle(app,20)
    palette_availability=editor.tag_palette.availability.currentData()
    editor.tag_palette.availability.setCurrentIndex(editor.tag_palette.availability.findData("eligible"))
    editor.tag_palette.search.setText("Visual Test Button"); settle(app,240)
    if (editor.tag_palette._empty_label is None
            or "already on this image" not in editor.tag_palette._empty_label.text()
            or "Availability" not in editor.tag_palette._empty_label.text()):
        raise RuntimeError(
            "An exact known-tag search hidden by palette eligibility looks like "
            "a failed search instead of explaining its current image state."
        )
    report["screens"].append(capture(
        app,editor,"1080p_image_data_editor_palette_hidden_match",1180,760,
    ))
    editor.tag_palette.search.clear()
    editor.tag_palette.availability.setCurrentIndex(editor.tag_palette.availability.findData(palette_availability))
    settle(app,20)
    checkpoint("editor tag palette states")
    editor.tabs.setCurrentWidget(editor.description_tab); settle(app,30)
    report["screens"].append(capture(app,editor,"1080p_image_data_editor_descriptions",1180,760))
    editor.tabs.setCurrentWidget(editor.image_data_tab); settle(app,20)
    editor._show_save_failure("read-only shared folder"); settle(app,40)
    save_footer=editor._window_status_footer
    if (not save_footer.context_summary.isVisible()
            or "pending edits remain" not in save_footer.context_summary.completeText()
            or not editor.save_failure_details_button.isVisible()):
        raise RuntimeError("The universal editor does not retain visible recovery guidance after a read-only save failure.")
    report["screens"].append(capture(app,editor,"1080p_image_data_editor_save_failure",1180,760))
    editor.save_status.hide(); editor.save_failure_details_button.hide()
    editor.tabs.setCurrentWidget(editor.image_data_tab); settle(app,60)
    checkpoint("editor descriptions and recovery")
    prepare_actions=[
        action.text() for action in editor.generate_ai_button.menu().actions()
        if not action.isSeparator()
    ]
    if (editor.generate_ai_button.text()!="Prepare Image…"
            or prepare_actions!=[
                "Read TXT / Metadata Only","Generate AI Tags Only",
                "Generate AI Descriptions Only","Generate All AI",
                "Force All AI Scans…",
            ]
            or editor.preparation_controls.focused_actions[
                "force_all_ai"
            ].isVisible()
            or editor.generate_ai_button.property("primary") is not True
            or editor.generate_ai_button.property("featured") is not True
            or editor.generate_ai_button.minimumHeight()<38
            or not editor.prepare_action_bar.isVisible()
            or editor.prepare_action_bar.parent() is not editor.editor_header
            or editor.editor_header.height()>60
            or editor.preview_title.completeText()!=editor.record.image_path.name
            or editor.preview_title.toolTip()!=editor.record.image_path.name
            or editor.tag_activity_tabs.currentWidget() is not editor.available_tags_group
            or editor.tag_activity_tabs.height()<170
            or not editor.suggest_ai_tags_button.isHidden()
            or not editor.suggest_ai_descriptions_button.isHidden()
            or editor.confirm_suggestions.text()!="Add Selected"
            or editor.confirm_description_suggestions.text()!="Use Selected…"
            or editor.dismiss_suggestions.text()!="Decide Later"
            or editor.discard_suggestions.text()!="Ignore Selected on This Image"
            or not editor.image_data_tab.isAncestorOf(editor.dismiss_suggestions)
            or not editor.image_data_tab.isAncestorOf(editor.discard_suggestions)):
        raise RuntimeError(
            "Per-image review is not kept in typed workspaces or AI generation "
            "is not consolidated under Prepare Image: "
            f"header_height={editor.editor_header.height()}, "
            f"review_height={editor.tag_activity_tabs.height()}, "
            f"actions={prepare_actions!r}."
        )
    if editor.has_unsaved_changes():
        raise RuntimeError(
            "The editor visual fixture retained a staged change after its "
            "Character scenario baseline was restored."
        )
    requested=[]; editor.ai_requested.connect(requested.append); editor._request_ai("tags"); settle(app,20)
    if requested!=["tags"] or not editor.isVisible() or not editor.ai_progress.isVisible():
        raise RuntimeError("Per-image AI actions close the editor instead of reporting in-place progress.")
    editor.set_preparation_progress(2,5,"Reviewing generated image facts")
    settle(app,20)
    from qt_app.components import window_status_footer
    editor_footer=window_status_footer(editor)
    if not editor_footer.isAncestorOf(editor.ai_progress) or not editor_footer.isAncestorOf(editor.preparation_phase):
        raise RuntimeError("Image preparation progress is outside the editor status footer.")
    report["screens"].append(capture(app,editor,"1080p_image_data_editor_preparation_footer",1180,760))
    editor.ai_failed(); settle(app,10)
    checkpoint("editor preparation action")
    tag_finding_values={
        chip.value for chip in editor.pending_tag_chips._chips
    }
    description_items=[
        editor.description_suggestions.topLevelItem(index)
        for index in range(
            editor.description_suggestions.topLevelItemCount()
        )
    ]
    description_finding_values={
        editor._suggestion_value(item) for item in description_items
    }
    finding_values=tag_finding_values|description_finding_values
    expected_sentences=(
        "A character standing outdoors wears a red scarf.",
        "She is looking toward the viewer.",
        "Trees and a bright sky fill the background.",
        "Soft daylight illuminates the scene.",
    )
    if (editor.tag_activity_tabs.indexOf(editor.pending_tags_page)<0
            or editor.pending_descriptions_group.isHidden()
            or hasattr(editor,"findings_empty")
            or "red scarf" not in finding_values
            or not set(expected_sentences)<=finding_values or long_ai_description in finding_values or "blue eyes" in finding_values):
        raise RuntimeError("The editor does not retain new AI evidence while filtering information the image already confirms.")
    if (len(description_items)!=len(expected_sentences)
            or tuple(editor._suggestion_value(item) for item in description_items)!=expected_sentences
            or editor.description_suggestions.headerItem().text(0)!="Description"
            or editor.description_suggestions.headerItem().text(1)!="Source"
            or editor.description_suggestions.headerItem().text(2)!="Review"
            or any(
                item.text(2)!="Alternative wording"
                for item in description_items[:2]
            )
            or any(
                item.text(2)!="New description"
                for item in description_items[2:]
            )
            or any(item.text(1)!="JoyCaption" for item in description_items)
            or any("fancyfeast/" not in item.toolTip(1) for item in description_items)
            or editor.description_suggestions.columnWidth(1)>200
            or not editor.description_tab.isAncestorOf(editor.description_suggestions)
            or not editor.image_data_tab.isAncestorOf(editor.pending_tag_chips)
            or hasattr(editor,"findings_group")
            or any(editor.description_suggestions.itemWidget(item,0) is not None or item.toolTip(0)!=item.text(0)
                   for item in description_items)):
        raise RuntimeError(
            "Plain Language findings are not concise, separated, independently reviewable sentence choices: "
            f"count={len(description_items)}, values={tuple(editor._suggestion_value(item) for item in description_items)!r}, "
            f"headers={(editor.description_suggestions.headerItem().text(0),editor.description_suggestions.headerItem().text(1))!r}, "
            f"labels={[(item.text(1),item.toolTip(1)) for item in description_items]!r}, "
            f"reviews={[item.text(2) for item in description_items]!r}, "
            f"description_tooltips={[item.toolTip(0) for item in description_items]!r}, "
            f"custom_widgets={[editor.description_suggestions.itemWidget(item,0) is not None for item in description_items]!r}, "
            f"width={editor.description_suggestions.columnWidth(1)!r}, "
            f"description_workspace={editor.description_tab.isAncestorOf(editor.description_suggestions)!r}, "
            f"tag_workspace={editor.image_data_tab.isAncestorOf(editor.pending_tag_chips)!r}"
        )
    editor.tabs.setCurrentWidget(editor.image_data_tab)
    editor.tag_activity_tabs.setCurrentWidget(editor.pending_tags_page)
    settle(app,30)
    conflict_index=editor.pending_tag_filter.findData("conflicts")
    editor.pending_tag_filter.setCurrentIndex(conflict_index); settle(app,30)
    pending_conflict_messages=tuple(dict.fromkeys(
        message
        for messages in editor._pending_conflicts.values()
        for message in messages
    ))
    if ({chip.value for chip in editor.pending_tag_chips._chips}!={"questionable"}
            or not pending_conflict_messages
            or not all(
                message in editor.pending_tag_conflict_status.text()
                for message in pending_conflict_messages
            )
            or not editor.pending_tag_conflict_status.isVisible()):
        raise RuntimeError(
            "Pending SDXL Tag conflicts are not isolated with a persistent "
            "explanation before review."
        )
    report["screens"].append(capture(
        app,editor,"1080p_image_data_editor_pending_conflicts",1180,760,
    ))
    checkpoint("editor pending findings and conflicts")
    conflict_prompt={}
    editor._diagnostic_conflict_context={
        "proposed":("questionable",),
        "replacements":(("general",0,False),),
    }
    def capture_conflict_resolution():
        dialog=next((
            widget for widget in QApplication.topLevelWidgets()
            if isinstance(widget,QMessageBox)
            and widget.windowTitle()=="Review SDXL Tag conflict"
        ),None)
        if dialog is None:
            conflict_prompt["error"]="The conflict-resolution dialog did not open."
            return
        conflict_prompt["labels"]={
            button.text().replace("&","")
            for button in dialog.buttons()
        }
        conflict_prompt["text"]=dialog.informativeText()
        report["screens"].append(capture(
            app,dialog,"1080p_image_data_editor_conflict_resolution",820,420,
        ))
        dialog.reject()
    QTimer.singleShot(30,capture_conflict_resolution)
    conflict_decision=editor._confirm_diagnostic_tag_conflicts((
        "Conflicting content ratings: general, questionable.",
    ))
    checkpoint("editor conflict decision dialog")
    editor._diagnostic_conflict_context={}
    if (conflict_prompt.get("error") or conflict_decision
            or conflict_prompt.get("labels")!={
                "Replace Conflicting Tags",
                "Add Both (Keep Conflict)",
                "Cancel",
                "Show Details...",
            }
            or "Proposed: questionable" not in conflict_prompt.get("text","")
            or "Existing involved: general" not in conflict_prompt.get("text","")):
        raise RuntimeError(
            "The shared conflict prompt does not disclose replace, keep-both, "
            f"and safe-cancel choices: {conflict_prompt!r}"
        )
    absence_prompt={}
    def capture_confirmed_absence_resolution():
        dialog=next((
            widget for widget in QApplication.topLevelWidgets()
            if isinstance(widget,QMessageBox)
            and widget.windowTitle()=="Reverse confirmed absence?"
        ),None)
        if dialog is None:
            absence_prompt["error"]="The confirmed-absence dialog did not open."
            return
        absence_prompt["labels"]={
            button.text().replace("&","")
            for button in dialog.buttons()
        }
        absence_prompt["text"]=dialog.text()+" "+dialog.informativeText()
        report["screens"].append(capture(
            app,dialog,
            "1080p_image_data_editor_confirmed_absence_resolution",
            820,420,
        ))
        dialog.reject()
    QTimer.singleShot(30,capture_confirmed_absence_resolution)
    absence_decision=editor._confirm_restore_absent_tags((
        "Visual Test Hat","Visual Test Cape",
    ))
    checkpoint("editor confirmed absence dialog")
    if (absence_prompt.get("error") or absence_decision
            or absence_prompt.get("labels")!={
                "Reverse Absence and Add","Cancel","Show Details...",
            }
            or "separate from an ignored suggestion"
            not in absence_prompt.get("text","")):
        raise RuntimeError(
            "The confirmed-absence prompt does not keep reversal distinct, "
            f"explicit, and safely cancellable: {absence_prompt!r}"
        )
    editor.pending_tag_filter.setCurrentIndex(
        editor.pending_tag_filter.findData("all")
    ); settle(app,20)
    range_chips=list(editor.pending_tag_chips._chips)
    if len(range_chips)<3:
        raise RuntimeError("The editor visual fixture does not provide enough findings to check Shift-click ranges.")
    range_chips[0].selection_requested.emit(
        range_chips[0].value,Qt.NoModifier
    )
    range_chips[-1].selection_requested.emit(
        range_chips[-1].value,Qt.ShiftModifier
    )
    if set(editor.pending_tag_chips.selected_values())!={
        chip.value for chip in range_chips
    }:
        raise RuntimeError("Shift-click does not select a contiguous finding range.")
    range_chips[0].selection_requested.emit(
        range_chips[0].value,Qt.NoModifier
    )
    range_chips[-1].selection_requested.emit(
        range_chips[-1].value,Qt.ShiftModifier
    )
    if set(editor.pending_tag_chips.selected_values())!={
        chip.value for chip in range_chips
    }:
        raise RuntimeError("Repeated Shift-click does not preserve a contiguous finding selection.")
    checkpoint("editor finding range selection")
    chosen_sentences=expected_sentences[:2]
    editor.pending_tag_chips.select_values(())
    editor.description_suggestions.clearSelection()
    description_items[1].setSelected(True)
    description_items[0].setSelected(True)
    description_use={}
    def capture_description_use():
        dialog=next((
            widget for widget in QApplication.topLevelWidgets()
            if isinstance(widget,QDialog)
            and widget.windowTitle()=="Edit confirmed descriptions"
        ),None)
        if dialog is None:
            description_use["error"]="The description replacement dialog did not open."
            return
        description_use["groups"]={
            group.title() for group in dialog.findChildren(QGroupBox)
        }
        buttons={
            button.text().replace("&",""):button
            for button in dialog.findChildren(QAbstractButton)
        }
        description_use["buttons"]=set(buttons)
        report["screens"].append(capture(
            app,dialog,"1080p_image_data_editor_description_replacement",
            920,520,
        ))
        buttons["Use New Only"].click()
    QTimer.singleShot(30,capture_description_use)
    editor._confirm_selected_description_suggestions(); settle(app,20)
    confirmed_descriptions=editor._descriptions(editor.prose.toPlainText())
    if (description_use.get("error")
            or description_use.get("groups")!={
                "Current Confirmed Descriptions (1)",
                "New Selected Descriptions (2)",
                "Confirmed Result (Editable)",
            }
            or description_use.get("buttons")!={
                "Use Edited Result","Use New Only","Keep Existing","Cancel",
            }
            or editor.tabs.currentWidget() is not editor.image_data_tab
            or confirmed_descriptions!=list(chosen_sentences)
            or "\n\n" in editor.prose.toPlainText()
            or editor.save_button.text()!="Save Changes" or not editor.pending_status.isVisible()):
        raise RuntimeError(
            "Replacing confirmed Plain Language does not require an exact "
            f"review decision and stage the selected source order: {description_use!r}."
        )
    editor.tabs.setCurrentWidget(editor.description_tab); settle(app,20)
    remaining_findings={
        editor._suggestion_value(
            editor.description_suggestions.topLevelItem(index)
        )
        for index in range(
            editor.description_suggestions.topLevelItemCount()
        )
    }
    if (set(chosen_sentences)&remaining_findings
            or not (set(expected_sentences)-set(chosen_sentences))<=remaining_findings):
        raise RuntimeError(
            "Used Plain Language remains available or removes unchosen sentences."
        )
    global_sentence=expected_sentences[2]
    global_item=next(
        editor.description_suggestions.topLevelItem(index)
        for index in range(
            editor.description_suggestions.topLevelItemCount()
        )
        if editor._suggestion_value(
            editor.description_suggestions.topLevelItem(index)
        )==global_sentence
    )
    editor.description_suggestions.clearSelection()
    global_item.setSelected(True)
    editor._ignore_selected_descriptions_everywhere(); settle(app,20)
    globally_ignored={value.casefold() for value in editor_settings.ignored_plain_language_sentences}
    remaining_after_global={
        editor._suggestion_value(
            editor.description_suggestions.topLevelItem(index)
        )
        for index in range(
            editor.description_suggestions.topLevelItemCount()
        )
    }
    if (global_sentence.casefold() not in globally_ignored or global_sentence in remaining_after_global
            or editor_record.annotation.ai_evidence[1].plain_language!=long_ai_description
            or "globally ignored description" not in editor.suggestion_status.text()
            or editor.ignore_button.text()!="Description Ignores…"):
        raise RuntimeError("A global Plain Language exclusion is not exact, reversible, or raw-evidence preserving.")
    checkpoint("editor description decisions")
    report["screens"].append(capture(app,editor,"1080p_image_data_editor_suggestions",1180,760))
    editor_settings.ignored_plain_language_sentences=[]; editor._refresh_suggestions()
    if global_sentence not in {
        editor._suggestion_value(
            editor.description_suggestions.topLevelItem(index)
        )
        for index in range(
            editor.description_suggestions.topLevelItemCount()
        )
    }:
        raise RuntimeError("Restoring a global Plain Language exclusion does not reveal retained evidence.")
    if not editor._restore_image_ignores({"signature"},{"a discarded description."}):
        raise RuntimeError("The universal editor could not restore ignored findings on this image.")
    if editor._ignored_tags() or editor._ignored_descriptions() or editor.ignored_items.topLevelItemCount():
        raise RuntimeError("Restored per-image findings remain in the image ignore list.")
    rating_source=window.state.knowledge.find("blue eyes")
    if rating_source is None:
        raise RuntimeError("The visual fixture is missing its reviewed rating source Tag.")
    original_sensitivity=copy.deepcopy(rating_source.content_sensitivity)
    rating_source.content_sensitivity=ContentSensitivity(
        "questionable",["synthetic visual coverage"],1.0,"reviewed",
    )
    editor._refresh_tag_lists(); editor._show_rating_conflict_tags(); settle(app,40)
    if (editor.rating_review_panel.isHidden()
            or editor.use_required_rating_button.text()!="Use Questionable Rating"
            or "Questionable rating rule for blue eyes" not in editor.rating_review_summary.text()
            or editor.rating_review_panel.height()>150
            or editor.confirmed_tags_group.isAncestorOf(editor.rating_review_panel)
            or set(editor.tag_chips.selected_values())!={"blue eyes"}
            or "No confirmed conflicts" in editor.confirmed_conflict_status.text()):
        raise RuntimeError(
            "The universal editor does not expose the reviewed rating conflict, "
            "its supporting Tag, and the direct staged decision: "
            f"hidden={editor.rating_review_panel.isHidden()}, "
            f"button={editor.use_required_rating_button.text()!r}, "
            f"summary={editor.rating_review_summary.text()!r}, "
            f"height={editor.rating_review_panel.height()}, "
            f"inside_confirmed={editor.confirmed_tags_group.isAncestorOf(editor.rating_review_panel)}, "
            f"selected={editor.tag_chips.selected_values()!r}, "
            f"conflicts={editor.confirmed_conflict_status.text()!r}."
        )
    report["screens"].append(capture(
        app,editor,"1080p_image_data_editor_rating_conflict",1180,760,
    ))
    rating_source.content_sensitivity=original_sensitivity
    editor.confirmed_tag_filter.setCurrentIndex(
        editor.confirmed_tag_filter.findData("all")
    )
    editor._refresh_tag_lists(); settle(app,30)
    proposed_tags=[*editor._current_confirmed_tags(),"questionable"]
    editor._approved_conflict_states.add(frozenset(
        normalize_tag(value) for value in proposed_tags
    ))
    if not editor._stage_add_tag("questionable"):
        raise RuntimeError(
            "The visual fixture could not stage an explicitly approved "
            "conflicting tag through the shared add contract."
        )
    editor._refresh_tag_lists(); editor._refresh_suggestions()
    editor.tabs.setCurrentWidget(editor.image_data_tab)
    editor.confirmed_tag_filter.setCurrentIndex(
        editor.confirmed_tag_filter.findData("conflicts")
    ); settle(app,40)
    confirmed_conflict_values={
        chip.value for chip in editor.tag_chips._chips
    }
    confirmed_conflict_messages=tuple(dict.fromkeys(
        str(match.message) for match in editor._conflicts_for_tags(
            editor._current_confirmed_tags()
        )
    ))
    if (confirmed_conflict_values!={"general","questionable"}
            or not confirmed_conflict_messages
            or not editor.confirmed_conflict_details.isVisible()
            or not all(
                message in editor.confirmed_conflict_details.text()
                and message in editor.confirmed_conflict_status.toolTip()
                for message in confirmed_conflict_messages
            )
            or "conflict" not in editor.tabs.tabText(
                editor.tabs.indexOf(editor.image_data_tab)
            ).casefold()):
        raise RuntimeError(
            "Confirmed conflicts are not isolated with a persistent Image Knowledge "
            "warning and tab-level notification."
        )
    report["screens"].append(capture(
        app,editor,"1080p_image_data_editor_confirmed_conflicts",1180,760,
    ))
    editor.tabs.setCurrentWidget(editor.metadata_tab); editor.reference_tabs.setCurrentIndex(0); settle(app,60)
    metadata_index=editor.tabs.indexOf(editor.metadata_tab)
    metadata_tabs=[
        editor.reference_tabs.tabText(index)
        for index in range(editor.reference_tabs.count())
    ]
    if (metadata_index<0 or editor.tabs.tabText(metadata_index)!="Metadata"
            or metadata_tabs!=["File","Sources","Generation","Exact Raw Metadata"]
            or "Dimensions:" not in editor.file_overview.toPlainText()
            or "960 × 540" not in editor.file_overview.toPlainText()
            or "Ambiguous cached source value" not in editor.sources.toPlainText()
            or "Structured generation settings" not in editor.generation_overview.toPlainText()):
        raise RuntimeError(
            "The universal editor Metadata tab does not separate file, source, "
            f"generation, and exact raw data clearly: {metadata_tabs!r}."
        )
    report["screens"].append(capture(app,editor,"1080p_image_data_editor_metadata_file",1180,760))
    editor.reference_tabs.setCurrentWidget(editor.sources); settle(app,30)
    report["screens"].append(capture(app,editor,"1080p_image_data_editor_metadata_sources",1180,760))
    editor.reference_tabs.setCurrentWidget(editor.generation_overview); settle(app,30)
    report["screens"].append(capture(app,editor,"1080p_image_data_editor_metadata_generation",1180,760))
    editor.tabs.setCurrentWidget(editor.image_data_tab)
    editor.tag_activity_tabs.setCurrentWidget(editor.available_tags_group)
    apply_theme(app,"dark",True); settle(app,60)
    report["screens"].append(capture(app,editor,"1080p_image_data_editor_tag_palette_dark_color_blind",1180,760))
    apply_theme(app,"system",False); settle(app,40)
    editor.prose.setPlainText("\n".join(editor.original_prose)); editor._refresh_suggestions()
    editor.done(QDialog.Rejected)
    checkpoint("editor metadata and close")
    complete_editor_record=ImageRecord(reference)
    complete_editor_record.annotation.source["candidate_findings"]=[]
    complete_editor_record.annotation.ai_evidence=[]
    complete_editor=ImageDataEditor(
        complete_editor_record,settings=editor_settings,parent=window,
        allow_ai=True,knowledge=window.state.knowledge,
        characters=window.ingest_page.characters,
        preparation_complete=True,
    )
    complete_editor.show(); settle(app,60)
    if (
        complete_editor.generate_ai_button.text()!="Re-run Preparation…"
        or complete_editor.generate_ai_button.property("secondaryLauncher")
           is not True
        or "This image is complete"
           not in complete_editor.generate_ai_button.toolTip()
        or complete_editor.save_button.text()!="No Changes to Save"
        or complete_editor.save_button.isEnabled()
        or bool(complete_editor.save_button.property("primary"))
    ):
        raise RuntimeError(
            "A complete image editor does not present preparation as an "
            "optional refresh and its unchanged record as a non-saveable state."
        )
    report["screens"].append(capture(
        app,complete_editor,"1080p_image_data_editor_complete",1180,760,
    ))
    complete_editor.done(QDialog.Rejected)
    checkpoint("complete editor preparation context")
    scoped_source_tag=window.state.knowledge.add_known_tag(
        "Visual Character Source",category="copyright_series",
    )
    scoped_character_tag=window.state.knowledge.add_known_tag(
        "Visual Character",category="character_identity",
    )
    scoped_outfit_tag=window.state.knowledge.add_known_tag(
        "Visual Character (winter)",category="character_outfit",
    )
    scoped_feature=window.state.knowledge.add_known_tag(
        "Visual Character Feature",category="test",
    )
    scoped_feature_detail=window.state.knowledge.add_known_tag(
        "Detailed Visual Character Feature",category="test",
    )
    scoped_feature_detail.parent_id=scoped_feature.id
    scoped_location=window.state.knowledge.add_known_tag(
        "Visual Street",category="test",
    )
    scoped_location_detail=window.state.knowledge.add_known_tag(
        "Visual City Street",category="test",
    )
    scoped_location_detail.parent_id=scoped_location.id
    scoped_object=window.state.knowledge.add_known_tag(
        "Visual Shirt",category="test",
    )
    scoped_object_detail=window.state.knowledge.add_known_tag(
        "Visual Blue Shirt",category="test",
    )
    scoped_object_detail.parent_id=scoped_object.id
    scoped_characters=window.ingest_page.characters
    scoped_source=scoped_characters.add_series("Visual Character Source")
    scoped_character=scoped_characters.add_character(
        "Visual Character",series_id=scoped_source.id,
    )
    scoped_outfit=scoped_characters.add_outfit(
        "Visual Character (winter)",
        character_ids=[scoped_character.id],
        series_id=scoped_source.id,
    )
    scoped_source.knowledge_tag={
        "tag_id":scoped_source_tag.id,"status":"reviewed",
    }
    scoped_character.knowledge_tag={
        "tag_id":scoped_character_tag.id,"status":"reviewed",
    }
    scoped_outfit.knowledge_tag={
        "tag_id":scoped_outfit_tag.id,"status":"reviewed",
    }
    scoped_record=ImageRecord(reference)
    scoped_record.annotation.source["candidate_findings"]=[]
    scoped_record.annotation.ai_evidence=[]
    scoped_record.annotation.objects=[]
    scoped_assignment=scoped_record.annotation.add_character(
        character_id=scoped_character.id,
    )
    scoped_assignment.outfit_ids=[scoped_outfit.id]
    scoped_assignment.tags["appearance"]=[scoped_feature_detail.display]
    scoped_record.annotation.scene["location"]=[scoped_location_detail.display]
    scoped_object_assignment=scoped_record.annotation.add_object(
        identity_tag_id=scoped_object_detail.id,
        identity_tag=scoped_object_detail.display,
    )
    editor_settings.fact_expansion_enabled=True
    editor_settings.fact_expansion_relationships=[
        "base","category_base","implies","attribute","character_identity",
        "character_source","character_outfit",
    ]
    editor_settings.fact_expansion_max_depth=1
    scoped_editor=ImageDataEditor(
        scoped_record,settings=editor_settings,parent=window,allow_ai=False,
        knowledge=window.state.knowledge,characters=scoped_characters,
    )
    scoped_editor.show(); scoped_editor.tabs.setCurrentWidget(scoped_editor.image_data_tab)
    scoped_editor.tag_activity_tabs.setCurrentWidget(
        scoped_editor.pending_tags_page
    )
    settle(app,80)
    scoped_suggestions=scoped_editor.related_tag_suggestions
    expected_scope="Character 1 — Visual Character — Visual Character Source"
    expected_feature_scope=f"{expected_scope} — Appearance"
    expected_location_scope="Image — Scene — Location"
    expected_object_scope="Object 1 — Visual Blue Shirt"
    if (len(scoped_suggestions)!=3
            or {
                expected_feature_scope,expected_location_scope,
                expected_object_scope,
            }!={item.scope for item in scoped_suggestions}
            or {"appearance","location","tags"}!={
                item.owner_group for item in scoped_suggestions
            }
            or any(not item.eligible for item in scoped_suggestions)
            or not any(
                item.tag_id==scoped_feature.id
                and item.scope==expected_feature_scope
                and item.owner_group=="appearance"
                and item.source=="Reviewed System Knowledge"
                for item in scoped_suggestions
            )
            or not any(
                item.tag_id==scoped_location.id
                and item.scope==expected_location_scope
                and item.owner_kind=="scene"
                and item.owner_group=="location"
                and item.source=="Reviewed System Knowledge"
                for item in scoped_suggestions
            )
            or not any(
                item.tag_id==scoped_object.id
                and item.scope==expected_object_scope
                and item.owner_kind=="object"
                and item.owner_id==scoped_object_assignment.id
                and item.owner_group=="tags"
                and item.source=="Reviewed System Knowledge"
                for item in scoped_suggestions
            )
            or not all(
                any(
                    f"Applies to: {expected}" in chip.toolTip()
                    for editor in scoped_editor.related_tag_editors
                    for chip in editor._chips
                )
                for expected in (
                    expected_feature_scope,expected_location_scope,
                    expected_object_scope,
                )
            )
            or any(
                "Policy path:" in chip.toolTip()
                for editor in scoped_editor.related_tag_editors
                for chip in editor._chips
            )):
        raise RuntimeError(
            "Typed character, exact object, and structured image System Knowledge "
            "relationships are not presented with their exact tooltip scopes: "
            f"suggestions={[(item.display,item.tag_id,item.scope,item.owner_kind,item.owner_id,item.owner_group,item.source,item.eligible) for item in scoped_suggestions]!r}; "
            f"tooltips={[chip.toolTip() for editor in scoped_editor.related_tag_editors for chip in editor._chips]!r}."
        )
    if (scoped_editor.review_tag_more_button.isHidden()
            or "Safe Related Tag" not in scoped_editor.safe_related_action.text()):
        raise RuntimeError(
            "The enabled deterministic fact-expansion policy does not expose its "
            "exact safe-add preview from the universal editor."
        )
    safe_preview_capture=[]
    def capture_safe_related_preview():
        dialog=next(
            (
                widget for widget in app.topLevelWidgets()
                if isinstance(widget,QDialog)
                and widget.windowTitle()=="Add Safe Related Tags"
            ),
            None,
        )
        if dialog is None:
            raise RuntimeError("The exact safe-related-tag preview did not open.")
        tree=dialog.findChild(QTreeWidget)
        if tree is None or tree.topLevelItemCount()==0:
            raise RuntimeError("The safe-related-tag preview does not list exact additions.")
        safe_preview_capture.append(capture(
            app,dialog,"1080p_image_data_editor_safe_related_preview",980,560,
        ))
        dialog.reject()
    QTimer.singleShot(0,capture_safe_related_preview)
    scoped_editor.safe_related_action.trigger()
    checkpoint("editor safe related dialog")
    if len(safe_preview_capture)!=1:
        raise RuntimeError("The safe-related-tag preview was not captured.")
    report["screens"].extend(safe_preview_capture)
    footer_before=scoped_editor.pending_tag_footer.geometry()
    scoped_editor.pending_tags_scroll.verticalScrollBar().setValue(
        scoped_editor.pending_tags_scroll.verticalScrollBar().maximum()
    )
    settle(app,40)
    related_rect=scoped_editor.pending_tag_chips.rect().translated(
        scoped_editor.pending_tag_chips.mapTo(
            scoped_editor.pending_tags_group,QPoint(0,0)
        )
    )
    action_rect=scoped_editor.pending_tag_actions_panel.rect().translated(
        scoped_editor.pending_tag_actions_panel.mapTo(
            scoped_editor.pending_tags_page,QPoint(0,0)
        )
    )
    if (
        not scoped_editor.pending_tag_footer.isVisibleTo(scoped_editor)
        or scoped_editor.pending_tag_footer.geometry()!=footer_before
        or not scoped_editor.pending_tags_page.rect().contains(action_rect)
        or related_rect.height()>220
        or len(scoped_editor.related_tag_editors)!=1
        or scoped_editor.related_tag_editors[0] is not scoped_editor.pending_tag_chips
        or not scoped_editor.pending_tag_filter_panel.isHidden()
        or scoped_editor.pending_tag_chips.isHidden()
    ):
        raise RuntimeError(
            "Related Tag chips are not top-packed or the fixed Review Pending "
            f"actions moved out of view: related={related_rect!r}, "
            f"actions={action_rect!r}, footer={footer_before!r}, "
            f"chip_rows={len(scoped_editor.related_tag_editors)!r}, "
            f"filter_hidden={scoped_editor.pending_tag_filter_panel.isHidden()!r}, "
            f"pending_chips_hidden={scoped_editor.pending_tag_chips.isHidden()!r}."
        )
    report["screens"].append(capture(
        app,scoped_editor,"1080p_image_data_editor_scoped_related_tags",1180,760,
    ))
    scoped_editor.done(QDialog.Rejected)
    checkpoint("editor scoped related tags")
    batch_primary_conflict=ImageTagConflict(
        "visual-content-rating",
        "Content rating conflict",
        "General and explicit cannot both describe the same image.",
        ("general","explicit"),
    )
    batch_related_conflict=ImageTagConflict(
        "visual-subject-count",
        "Subject count conflict",
        "Solo conflicts with a reviewed multi-subject count.",
        ("solo","2girls"),
    )
    batch_related_suggestion=RelatedTagSuggestion(
        tag_id="tag_solo",
        display="solo",
        supporting_tag_id="tag_explicit",
        supporting_display="explicit",
        path_ids=("tag_explicit","tag_solo"),
        path_displays=("explicit","solo"),
        relation_kinds=("implies",),
    )
    batch_paths=tuple(
        reference.with_name(f"visual_batch_{index}.png") for index in range(5)
    )
    batch_preview=ImageTagBatchPreview(
        "tag_explicit",
        "explicit",
        images=[
            ImageTagBatchImage(
                batch_paths[0],
                "visual-0",
                "will_add",
                related_suggestions={"related-solo":batch_related_suggestion},
                related_conflicts={"related-solo":(batch_related_conflict,)},
            ),
            ImageTagBatchImage(batch_paths[1],"visual-1","already_present"),
            ImageTagBatchImage(
                batch_paths[2],
                "visual-2",
                "conflict",
                conflicts=(batch_primary_conflict,),
            ),
            ImageTagBatchImage(
                batch_paths[3],
                "visual-3",
                "unavailable",
                error="The image is unavailable.",
            ),
            ImageTagBatchImage(
                batch_paths[4],
                "visual-4",
                "failed",
                error="Image Knowledge could not be read.",
            ),
        ],
        related=[
            ImageTagBatchRelated(
                "related-safe",
                "tag_breasts",
                "breasts",
                "Additional Implication",
                "explicit -> breasts",
                "Image-wide",
                "Reviewed System Knowledge",
                eligible_images=2,
            ),
            ImageTagBatchRelated(
                "related-solo",
                "tag_solo",
                "solo",
                "Additional Implication",
                "explicit -> solo",
                "Image-wide",
                "Reviewed System Knowledge",
                eligible_images=1,
                blocked_images=1,
                conflict_images=1,
            ),
            ImageTagBatchRelated(
                "related-blocked",
                "tag_general",
                "general",
                "Additional Implication",
                "explicit -> general",
                "Image-wide",
                "Reviewed System Knowledge",
                blocked_images=2,
                conflict_images=2,
            ),
        ],
    )

    class _VisualImageTagBatchService:
        def preview(self,*_args,**_kwargs):
            return batch_preview

    batch_dialog=ImageTagBatchDialog(
        _VisualImageTagBatchService(),
        batch_paths,
        "tag_explicit",
        parent=window,
    )
    batch_dialog.show(); settle(app,120)
    if (
        batch_dialog.preview is not batch_preview
        or "Will add: 1" not in batch_dialog.summary.text()
        or batch_dialog.related.topLevelItemCount()!=3
        or batch_dialog.related.topLevelItem(0).checkState(0)!=Qt.Unchecked
        or batch_dialog.related.topLevelItem(2).flags() & Qt.ItemIsEnabled
        or not batch_dialog.review_button.isEnabled()
        or not batch_dialog.apply_button.isEnabled()
    ):
        raise RuntimeError(
            "The selected-image tag preview does not expose safe counts, optional "
            "related facts, and conflict review at 1080p."
        )
    report["screens"].append(capture(
        app,batch_dialog,"1080p_image_tag_batch_preview",940,680,
    ))
    batch_dialog.close()
    checkpoint("editor batch tag preview")
    preferred_preview=PreferredCaptionPreparationPreview(
        preferred_model_id=JOYCAPTION_MODEL,
        preferred_model_revision="visual-revision",
        items=[
            PreferredCaptionPreparationItem(
                batch_paths[0],"a","fill_empty",
                "No confirmed Descriptions exist.",
                preferred_model_id=JOYCAPTION_MODEL,
            ),
            PreferredCaptionPreparationItem(
                batch_paths[1],"b","upgrade_prior",
                "Confirmed Descriptions exactly match one prior captioner result.",
                preferred_model_id=JOYCAPTION_MODEL,
                prior_model_id="florence-community/Florence-2-base-ft",
            ),
            PreferredCaptionPreparationItem(
                batch_paths[2],"c","needs_review",
                "Confirmed Descriptions are edited or cannot be attributed exactly.",
                preferred_model_id=JOYCAPTION_MODEL,
            ),
        ],
    )

    class _VisualPreferredCaptionService:
        @staticmethod
        def recover_interrupted():
            return []

        @staticmethod
        def preview(*_args,**_kwargs):
            return preferred_preview

    preferred_dialog=PreferredCaptionPreparationDialog(
        _VisualPreferredCaptionService(),batch_paths,parent=window,
    )
    preferred_dialog.show(); settle(app,120)
    if (
        preferred_dialog.preview is not preferred_preview
        or "Fill empty: 1" not in preferred_dialog.summary.text()
        or "Upgrade prior model output: 1" not in preferred_dialog.summary.text()
        or "Needs review: 1" not in preferred_dialog.summary.text()
        or not preferred_dialog.apply_button.isEnabled()
    ):
        raise RuntimeError(
            "The preferred-captioner preview does not expose its safe authority "
            "partition at 1080p."
        )
    report["screens"].append(capture(
        app,preferred_dialog,"1080p_preferred_caption_preparation",900,620,
    ))
    preferred_dialog.close()
    checkpoint("universal image-data editor")
    dependencies=DependencyDialog(window.settings,window)
    dependencies.show(); settle(app,60)
    if dependencies.details_panel.isVisible():
        raise RuntimeError("Technical dependency details should be collapsed for new users.")
    capability_buttons={"application":dependencies.app_button,"wd":dependencies.wd_button,"joy":dependencies.joy_button,"metadata":dependencies.exif_button}
    if any(not label.text().startswith(("Ready","Partially ready","Not set up")) for label in dependencies.capability_status.values()):
        raise RuntimeError("Component capabilities do not expose a clear readiness status.")
    readiness={key:dependencies.capability_status[key].text().startswith("Ready") for key in capability_buttons}
    if any(button.isVisible()==readiness[key] for key,button in capability_buttons.items()):
        raise RuntimeError("Capability setup and lifecycle actions do not match installed state.")
    if (
        not dependencies.import_pack_button.isVisible()
        or dependencies.import_pack_button.accessibleName()!="Import offline model pack"
        or not dependencies.local_exiftool_button.isVisible()
        or "offline Metadata support" not in dependencies.local_exiftool_button.accessibleName()
    ):
        raise RuntimeError("Offline model and Metadata recovery actions are not visible or accessibly named.")
    management_actions=(
        ("wd",dependencies.wd_manage_button,"Manage AI Tags…","Manage AI Tag components"),
        ("joy",dependencies.joy_manage_button,"Manage AI Descriptions…","Manage AI Description components"),
    )
    for _capability,button,expected_text,expected_name in management_actions:
        if not button.isVisible():
            raise RuntimeError("Optional AI components do not expose a discoverable management action.")
        if button.text()!=expected_text or button.accessibleName()!=expected_name:
            raise RuntimeError("AI Tag and AI Description component actions are not self-identifying.")
    headers=[dependencies.table.headerItem().text(index) for index in range(dependencies.table.columnCount())]
    if (
        "Version or model" not in headers or "Location" not in headers
        or "Disk use" in headers
    ):
        raise RuntimeError(
            "Technical dependency details should expose useful installed "
            "identity and location without a permanently empty disk-use column."
        )
    window.state.setup_queue._operations=[
        SetupOperation(
            "visual-running","setup_wd","Setting Up AI Tags",{},"wd",1,
            state="running",detail="Downloading and verifying WD EVA02 Large Tagger v3…",
        ),
        SetupOperation(
            "visual-waiting","setup_joy","Setting Up AI Descriptions",{},"joy",2,
            state="waiting",detail="Waiting behind Setting Up AI Tags in confirmed order.",
        ),
        SetupOperation(
            "visual-failed","setup_exiftool","Downloading and verifying ExifTool",{},"exif",3,
            state="failed",detail="The reviewed download source is offline.",
            error="The reviewed download source is offline.",
        ),
    ]
    dependencies.refresh_setup_queue()
    dependencies.queue_table.setCurrentItem(dependencies.queue_table.topLevelItem(2))
    settle(app,80)  # Allow the shared footer to adopt and reveal its queue controls.
    if (
        not dependencies.queue_group.isVisible()
        or dependencies.queue_table.topLevelItemCount()!=3
        or not dependencies.retry_setup_button.isEnabled()
        or dependencies.cancel_waiting_button.isEnabled()
    ):
        raise RuntimeError(
            "The confirmed Setup queue does not expose running, waiting, and independent retry states: "
            f"visible={dependencies.queue_group.isVisible()}, "
            f"rows={dependencies.queue_table.topLevelItemCount()}, "
            f"retry={dependencies.retry_setup_button.isEnabled()}, "
            f"cancel={dependencies.cancel_waiting_button.isEnabled()}."
        )
    report["screens"].append(capture(
        app,dependencies,"1080p_dependencies_queue",1180,760,
    ))
    dependencies.set_busy(True,"Checking components…")
    if (
        dependencies.progress.maximum()!=100
        or dependencies.progress.value()!=0
        or dependencies.progress.format()!="Checking components…"
    ):
        raise RuntimeError(
            "Component setup does not retain its named unknown-length phase."
        )
    phase="Verifying the combined AI environment before activation…"
    dependencies.task_progress(1,0,phase)
    if dependencies.status.text()!=phase or dependencies.progress.format()!=phase:
        raise RuntimeError("Component setup does not publish its current background phase.")
    report["screens"].append(capture(
        app,dependencies,"1080p_dependencies_progress",1180,760,
    ))
    dependencies.set_busy(False)
    dependencies.status.setText("JoyCaption ready · Restart to finish old-file cleanup.")
    report["screens"].append(capture(app,dependencies,"1080p_dependencies",1180,760))
    dependencies.details_toggle.setChecked(True); settle(app,80)
    if not dependencies.details_panel.isVisible():
        raise RuntimeError("Technical dependency details are no longer discoverable on demand.")
    report["screens"].append(capture(app,dependencies,"1080p_dependencies_details",1180,760))
    wd_confirmation_text=dependencies._wd_setup_confirmation([
        "Install the exact reviewed wd-cuda runtime profile with verified wheel hashes.",
        "NVIDIA CUDA/cuDNN packages use NVIDIA proprietary software terms. Review: https://docs.nvidia.com/cuda/eula/index.html",
    ])
    if ("Everything runs on this computer" in wd_confirmation_text
            or "AI Tag generation runs locally" not in wd_confirmation_text
            or "may connect to the internet" not in wd_confirmation_text):
        raise RuntimeError("SDXL Tag setup does not distinguish local analysis from component downloads.")
    wd_confirmation=QMessageBox(QMessageBox.Question,"Set Up AI Tags",wd_confirmation_text,QMessageBox.Yes|QMessageBox.No,dependencies)
    wd_confirmation.show(); settle(app,60)
    report["screens"].append(capture(app,wd_confirmation,"1080p_wd_setup_confirmation",980,520))
    wd_confirmation.close()
    dependencies.close()
    checkpoint("dependency dialogs")
    setup=window.setup_page
    window.navigation.setCurrentRow(6); window.resize(1920,1040)
    if setup.sections.count()!=7 or len(setup.settings_navigation._sections)!=7:
        raise RuntimeError("Setup does not expose all seven directly navigable sections.")
    if (
        [setup.ai_sections.tabText(index) for index in range(setup.ai_sections.count())]
        !=["Analyze Tags","Describe Images","Model Memory",
           "Generate && Remix","Upscale && Restore","Model Locations"]
        or setup.sections.tabBar().isVisible()
    ):
        raise RuntimeError("Setup must keep only one local AI detail tab level.")
    if (setup.apply_blur_label.text()!="Always blur (overrides the range)"
            or "Effective preview protection" not in setup.content_safety_note.text()
            or setup.blur_unknown.text()!="No dependable rating yet"):
        raise RuntimeError("Setup does not describe exact rating choices as gallery blur preferences.")
    next(iter(setup.wd_taggers.values())).setChecked(True)
    visible_windows={id(widget) for widget in app.topLevelWidgets() if widget.isVisible()}
    setup.open_dependencies("wd"); settle(app,60)
    if (
        setup.settings_navigation.current_section!="components_downloads"
        or setup.dependency_panel.isWindow()
    ):
        raise RuntimeError("AI component setup opened outside the unified Setup page.")
    if {id(widget) for widget in app.topLevelWidgets() if widget.isVisible()} != visible_windows:
        raise RuntimeError("Opening AI component setup created an unexpected top-level window.")
    visual_library_root=UI_TEST_USER_DATA/"visual-library-profiles"
    registry=setup.library_registry
    role_specs=(
        ("Private Studio",LibraryRole.LOCAL_ONLY),
        ("Team NAS",LibraryRole.NETWORK_SHARED),
        ("Synced References",LibraryRole.CLOUD_SYNCED),
        ("Archive Drive",LibraryRole.REMOVABLE_ARCHIVE),
    )
    for index,(name,role) in enumerate(role_specs):
        root=visual_library_root/f"library-{index}"
        root.mkdir(parents=True,exist_ok=True)
        if registry.find_root(root) is None:
            registry.add(LibraryProfile.create(name,root,role))
    local_profile=registry.find_root(visual_library_root/"library-0")
    setup.settings.set_library_registry(
        registry,active_library_id=local_profile.stable_id,
    )
    window._refresh_library_scope_label()
    window.state.dataset.configure(
        registry,preferred_library_id=local_profile.stable_id,
    )
    cloud_profile=next(
        profile for profile in registry.profiles
        if profile.name=="Synced References"
    )
    cloud_manager=window.state.dataset.manager(cloud_profile.stable_id)
    cloud_manager.summary=DatasetSummary(
        images=12,online_only=3,conflicts=1,read_only=1,
    )
    window.state.dataset.set_library_availability(
        cloud_profile.stable_id,"current",
    )
    setup.library_registry=registry
    setup._refresh_library_profiles(setup.settings.active_library_id)
    if setup.library_table.rowCount()<4 or "Local Only" not in setup.library_guidance.text():
        raise RuntimeError("Setup does not present all named library roles and active Local Only consequences.")
    cloud_status=next(
        setup.library_table.item(row,3).text()
        for row in range(setup.library_table.rowCount())
        if setup.library_table.item(row,0).text()=="Synced References"
    )
    if not all(value in cloud_status for value in (
        "Current","3 online-only","1 sync conflict","1 read-only",
    )):
        raise RuntimeError(
            f"Setup does not summarize current cloud-library limits: {cloud_status!r}"
        )
    setup_states=(
        ("getting_started",None,"getting_started"),
        ("updates_startup",None,"updates_startup"),
        ("appearance_accessibility",None,"appearance_accessibility"),
        ("libraries_storage",None,"libraries_storage"),
        ("ai","sdxl","ai_tags"),
        ("ai","descriptions","ai_descriptions"),
        ("ai","generation","generation"),
        ("ai","upscale","upscale"),
        ("ai","locations","model_locations"),
        ("components_downloads",None,"components_downloads"),
        ("performance_quality",None,"performance_quality"),
    )
    for section,subsection,name in setup_states:
        setup.show_section(section,subsection); settle(app,60)
        oversized=[button.text() for button in setup.findChildren(QPushButton)
                   if button.isVisible() and button.width()>550 and button.sizeHint().width()<400]
        if oversized: raise RuntimeError(f"Setup contains unexpectedly stretched actions: {oversized}")
        report["screens"].append(capture(app,window,f"1080p_setup_{name}",1920,1040))
    setup.show_section("library","organization"); settle(app,30)
    if not setup.open_organization_policy_button.isVisible():
        raise RuntimeError("Setup does not hand reusable folder policy to Rules & Automation.")
    window.navigation.setCurrentRow(5); settle(app,60)
    automation=window.automation_page
    automation.open_function("automation.organization"); settle(app,30)
    species_level=automation.organization_general_levels[-1]
    species_level.setCurrentIndex(species_level.findData("species"))
    species_check,species_name=automation.organization_container_controls["species"]
    species_check.setChecked(True); species_name.setText("Species Groups"); settle(app,60)
    if "Species Groups → Species value" not in automation.organization_route_preview.text():
        raise RuntimeError("Folder organization does not preview its category container before the concrete value.")
    if not automation.save_organization_policy.isEnabled():
        raise RuntimeError("Staged folder organization changes are not available to save explicitly.")
    report["screens"].append(capture(app,window,"1080p_automation_organization_policy",1920,1040))
    window.navigation.setCurrentRow(6); settle(app,30)
    setup.show_section("ai","sdxl")
    if setup.tagger_panel.isVisible()!=setup.tagger_toggle.isChecked():
        raise RuntimeError("AI Tag model choice disclosure is inconsistent.")
    if any(control.isVisible() for control in (
        setup.use_wd,setup.auto_run_wd,setup.auto_merge_ai,
        setup.prepare_confirm_tags,setup.prepare_confidence,
        setup.prepare_votes,setup.prepare_external_vote,
    )) or any(group.isVisible() for group in (
        setup.tag_generation,setup.tag_changes,setup.tag_defaults,
    )):
        raise RuntimeError(
            "Setup still exposes retired AI Tag behavior controls outside "
            "Rules & Automation."
        )
    if (
        setup.tag_model_panel.title()!="Tag Analysis Models"
        or "models installed and ready" not in setup.tag_model_status.text()
        or setup.manage_tag_components_button.parentWidget()
            is not setup.tag_model_panel
    ):
        raise RuntimeError(
            "Setup AI Tag model options are not concise and correctly grouped."
        )
    if not any('href="action:download"' in label.text() for label in setup.wd_tagger_status.values()):
        raise RuntimeError("A missing model card does not link its status to scoped setup.")
    setup.tagger_toggle.setChecked(True)
    setup_scroll=setup.ai_sections.currentWidget().findChild(QScrollArea)
    if setup_scroll: setup_scroll.ensureWidgetVisible(setup.tagger_panel)
    settle(app,80)
    best_fit_labels=[label for label in setup.tagger_panel.findChildren(QLabel) if label.text().startswith("Best for:")]
    if len(best_fit_labels)!=len(setup.wd_taggers):
        raise RuntimeError("Each local tagger does not explain its best-fit use.")
    report["screens"].append(capture(app,window,"1080p_setup_tagger_consensus",1920,1040))
    setup.tagger_toggle.setChecked(False)
    setup.show_section("ai","descriptions")
    if setup.advanced_ai.isVisible():
        raise RuntimeError("Advanced Plain Language controls are not collapsed by default.")
    if any(control.isVisible() for control in (
        setup.use_joy,setup.auto_run_joy,setup.prepare_descriptions,
    )) or any(group.isVisible() for group in (
        setup.description_generation,setup.description_changes,
    )):
        raise RuntimeError(
            "Setup still exposes retired Plain Language behavior controls "
            "outside Rules & Automation."
        )
    if (
        setup.joy_benchmark_panel.title()
            !="AI Description Model and Runtime"
        or setup.description_defaults.title()!="AI Description Style and Generation"
        or setup.manage_description_components_button.parentWidget()
            is not setup.joy_benchmark_panel
        or setup.ai_evaluation_button.isVisible()
    ):
        raise RuntimeError(
            "Setup AI Description model options are not concise and correctly grouped."
        )
    setup._suppress_dirty=True
    florence_index=setup.plain_language_model.findData(
        "florence-community/Florence-2-base-ft",
    )
    setup.plain_language_model.setCurrentIndex(florence_index)
    setup._plain_language_model_changed(florence_index)
    setup._suppress_dirty=False
    if (
        florence_index<0
        or setup.joy_prompt.isEnabled()
        or setup.joy_quantization.isEnabled()
        or not setup.joy_quality_button.isHidden()
        or not setup.joy_length_quality_button.isHidden()
    ):
        raise RuntimeError(
            "Florence-2 does not clearly disable JoyCaption-only controls."
        )
    setup_scroll=setup.ai_sections.currentWidget().findChild(QScrollArea)
    if setup_scroll: setup_scroll.ensureWidgetVisible(setup.plain_language_model)
    settle(app,60)
    report["screens"].append(capture(
        app,window,"1080p_setup_florence_caption_model",1920,1040,
    ))
    setup._suppress_dirty=True
    joy_index=setup.plain_language_model.findData(
        "fancyfeast/llama-joycaption-beta-one-hf-llava",
    )
    setup.plain_language_model.setCurrentIndex(joy_index)
    setup._plain_language_model_changed(joy_index)
    setup._suppress_dirty=False
    toggle=next((button for button in setup.findChildren(QAbstractButton) if button.text().startswith("Advanced Generation")),None)
    if toggle: toggle.setChecked(True)
    visual_gpu=NvidiaGpuProfile(0,"Visual Test NVIDIA GPU",16*1024)
    setup._joy_gpu_profile=visual_gpu
    setup._joy_nf4_ready=True
    blocker=QSignalBlocker(setup.joy_quantization)
    setup.joy_quantization.setCurrentIndex(
        setup.joy_quantization.findData("nf4")
    )
    del blocker
    setup._joy_previous_quantization="nf4"
    setup._update_joy_memory_guidance()
    setup_scroll=setup.ai_sections.currentWidget().findChild(QScrollArea)
    if setup_scroll: setup_scroll.ensureWidgetVisible(setup.advanced_ai)
    settle(app,80)
    report["screens"].append(capture(app,window,"1080p_setup_advanced_ai",1920,1040))
    quality_dialog=JoyCaptionQualityDialog(
        [reference],
        {
            "schema_version":1,
            "configuration":{
                "generation":{
                    "num_beams":4,
                    "max_new_tokens":256,
                    "do_sample":False,
                },
                "compared_modes":["bf16","nf4"],
            },
            "samples":[{
                "sample_number":1,
                "captions":{
                    "bf16":(
                        "A person stands outdoors in soft afternoon light, "
                        "wearing a blue jacket over a white shirt."
                    ),
                    "nf4":(
                        "A person wearing a blue jacket and white shirt stands "
                        "outside in gentle daylight."
                    ),
                },
            }],
        },
        window.settings,window,
        mode_orders=[("nf4","bf16")],
    )
    quality_dialog.show(); settle(app,80)
    if (
        quality_dialog.caption_groups[0].title()!="Caption A"
        or not quality_dialog.reveal_button.isEnabled()
    ):
        raise RuntimeError(
            "Caption quality review does not begin with blinded mode labels."
        )
    report["screens"].append(capture(
        app,quality_dialog,"1080p_setup_caption_quality_blind",1260,760,
    ))
    quality_dialog.reveal_button.click(); settle(app,60)
    if "4-bit NF4" not in quality_dialog.caption_groups[0].title():
        raise RuntimeError(
            "Caption quality review does not reveal the randomized mode."
        )
    report["screens"].append(capture(
        app,quality_dialog,"1080p_setup_caption_quality_revealed",1260,760,
    ))
    quality_dialog.close()
    length_dialog=JoyCaptionQualityDialog(
        [reference],
        {
            "schema_version":1,
            "comparison_kind":"token_limit",
            "variants":["tokens_256","tokens_100"],
            "variant_labels":{
                "tokens_256":"Up to 256 tokens",
                "tokens_100":"Up to 100 tokens",
            },
            "configuration":{
                "generation":{
                    "num_beams":4,
                    "quantization":"nf4",
                    "do_sample":False,
                },
                "compared_token_limits":[256,100],
            },
            "samples":[{
                "sample_number":1,
                "captions":{
                    "tokens_256":(
                        "A person stands outdoors in soft afternoon light, "
                        "wearing a blue jacket over a white shirt with trees "
                        "and a distant path visible behind them."
                    ),
                    "tokens_100":(
                        "A person wearing a blue jacket and white shirt stands "
                        "outside in gentle daylight."
                    ),
                },
            }],
        },
        window.settings,window,
        mode_orders=[("tokens_100","tokens_256")],
    )
    length_dialog.show(); settle(app,80)
    if (
        length_dialog.caption_groups[0].title()!="Caption A"
        or length_dialog.reveal_button.text()!="Reveal Limits"
    ):
        raise RuntimeError(
            "Caption length review does not begin with blinded limit labels."
        )
    report["screens"].append(capture(
        app,length_dialog,"1080p_setup_caption_length_blind",1260,760,
    ))
    length_dialog.reveal_button.click(); settle(app,60)
    if "Up to 100 tokens" not in length_dialog.caption_groups[0].title():
        raise RuntimeError(
            "Caption length review does not reveal the randomized limit."
        )
    report["screens"].append(capture(
        app,length_dialog,"1080p_setup_caption_length_revealed",1260,760,
    ))
    length_dialog.close()
    warning_dialog=QMessageBox(
        QMessageBox.Warning,
        "Full BF16 may not fit this GPU",
        setup._bf16_warning_text(visual_gpu),
        QMessageBox.Yes|QMessageBox.No,
        window,
    )
    warning_dialog.setDefaultButton(QMessageBox.No)
    warning_dialog.show(); settle(app,80)
    report["screens"].append(capture(
        app,warning_dialog,"1080p_setup_bf16_warning",760,500,
    ))
    warning_dialog.close()
    baseline_pending_count=len(setup._pending_section_changes("ai"))
    setup.wd_general.setValue(min(setup.wd_general.maximum(),setup.wd_general.value()+.05))
    setup.joy_prompt.setPlainText(
        "Describe only visible subjects, clothing, actions, lighting, and background details. "
        "Do not infer identity, intent, or hidden context; retain precise user-authored wording."
    )
    pending_summary,pending_details,pending_count=setup._pending_change_text()
    if (pending_count!=baseline_pending_count+2 or "General Tags minimum confidence" not in pending_summary
            or "Description instructions" not in pending_summary
            or setup.joy_prompt.toPlainText() not in pending_details):
        raise RuntimeError("Setup does not retain a bounded exact pending-change comparison.")
    leave_dialog,leave_buttons=setup._pending_changes_dialog(
        for_close=False,summary=pending_summary,details=pending_details,total=pending_count,
    )
    if ([leave_buttons[key].text() for key in ("save","discard","cancel")]
            !=["Save and Leave","Discard Changes","Return to Setup"]):
        raise RuntimeError("Setup navigation warning does not expose explicit save, discard, and return actions.")
    leave_dialog.show(); settle(app,80)
    report["screens"].append(capture(app,leave_dialog,"1080p_setup_pending_changes",1080,680))
    leave_dialog.close()
    apply_theme(app,"dark",True)
    close_dialog,close_buttons=setup._pending_changes_dialog(
        for_close=True,summary=pending_summary,details=pending_details,total=pending_count,
    )
    if ([close_buttons[key].text() for key in ("save","discard","cancel")]
            !=["Save and Close","Discard Changes","Cancel"]):
        raise RuntimeError("Setup close warning does not expose explicit save, discard, and cancel actions.")
    close_dialog.show(); settle(app,80)
    report["screens"].append(capture(app,close_dialog,"1080p_setup_pending_close_dark_color_blind",1080,680))
    close_dialog.close()
    high_contrast=QPalette()
    for role,color in (
        (QPalette.Window,"#000000"),(QPalette.WindowText,"#ffffff"),(QPalette.Base,"#000000"),(QPalette.AlternateBase,"#101010"),
        (QPalette.Text,"#ffffff"),(QPalette.Button,"#000000"),(QPalette.ButtonText,"#ffffff"),(QPalette.Highlight,"#ffff00"),
        (QPalette.HighlightedText,"#000000"),(QPalette.Mid,"#ffffff"),(QPalette.Midlight,"#ffffff"),(QPalette.PlaceholderText,"#d0d0d0"),
        (QPalette.ToolTipBase,"#ffffff"),(QPalette.ToolTipText,"#000000"),
    ):high_contrast.setColor(role,QColor(color))
    apply_theme(app,"system",True); app.setPalette(high_contrast); app.setStyleSheet(build_stylesheet("system",True))
    detail_dialog,_detail_buttons=setup._pending_changes_dialog(
        for_close=False,summary=pending_summary,details=pending_details,total=pending_count,
    )
    detail_dialog.show(); settle(app,40)
    details_button=next(
        (button for button in detail_dialog.findChildren(QAbstractButton)
         if "Details" in button.text()),
        None,
    )
    if details_button is None:
        raise RuntimeError("Setup pending-change warning does not offer the exact expandable comparison.")
    details_button.click(); settle(app,80)
    report["screens"].append(capture(app,detail_dialog,"1080p_setup_pending_changes_high_contrast_details",1080,760))
    detail_dialog.close()
    apply_theme(app,window.settings.ui_theme,window.settings.color_blind_mode); settle(app,40)
    setup._discard_section("ai")
    window.settings.gallery_content_level="sensitive"
    window.settings.gallery_hidden_ratings=["questionable","explicit"]
    window.settings.gallery_blur_unknown=True
    onboarding=OnboardingDialog(window.settings,window,reentry=True)
    if onboarding.pages.count()!=5 or onboarding.next_button.text() not in {"Next","Finish"}:
        raise RuntimeError("Guided setup does not expose its complete resumable five-step flow.")
    for index,name in ((1,"locations"),(2,"behavior"),(3,"components"),(4,"review")):
        onboarding.pages.setCurrentIndex(index); onboarding._page_changed(); onboarding.show(); settle(app,80)
        report["screens"].append(capture(app,onboarding,f"1080p_onboarding_{name}",980,720))
        if index==3:
            onboarding.ai_analysis_interest.setChecked(True); settle(app,80)
            report["screens"].append(capture(app,onboarding,"1080p_onboarding_components_expanded",980,720))
    onboarding.done(QDialog.Rejected)
    problems_fixture=OUTPUT/"problem_fixture"; problems_fixture.mkdir(exist_ok=True)
    problem_image=problems_fixture/"recoverable_image.png"; problem_pixmap=QPixmap(640,480)
    problem_pixmap.fill(QColor("#27445c")); problem_pixmap.save(str(problem_image))
    window.settings.problems_directory=str(problems_fixture)
    problems=ProblemsDialog(window.state,window)
    problems.show()
    deadline=time.perf_counter()+2.0
    while (problems._scan_task is not None or not problems.gallery.cards) and time.perf_counter()<deadline:
        settle(app,40)
    if not problems.gallery.cards or not all(card.allow_data_edit for card in problems.gallery.cards.values()):
        raise RuntimeError("Problems lost its safety-aware gallery or universal manual editor path.")
    first_problem=next(iter(problems.gallery.cards))
    problems.select_path(first_problem); settle(app,80)
    if not problems.context.isVisible() or not problems.edit_button.isEnabled():
        raise RuntimeError("Problems does not expose fast manual correction after image selection.")
    report["screens"].append(capture(app,problems,"1080p_problems",1180,760))
    problems.close()
    checkpoint("setup and problems views")
    apply_theme(app,"dark",False)
    for index,name in ((1,"ingest"),(2,"dataset"),(3,"review"),(4,"knowledge"),(5,"automation")):
        window.navigation.setCurrentRow(index); settle(app,50); report["screens"].append(capture(app,window,f"1080p_dark_{name}",1920,1040))
    report["screens"].extend(capture_training_scope_summary_views(app))
    report["screens"].extend(capture_preparation_impact_views(app))
    checkpoint("dark workspace consistency")
    report["issue_count"]=sum(len(screen["issues"]) for screen in report["screens"])
    expected_names={f"{profile}_{name}" for profile,_,_ in profiles for name in workspace_names}
    expected_names.update({
        "1080p_preparation_impact_options", "1080p_preparation_impact_scope",
        "1080p_preparation_impact_review_dark", "narrow_preparation_impact_unavailable",
        "1080p_preparation_impact_stale",
    })
    expected_names.update({
        "1080p_dashboard_configured_not_open","1080p_dashboard_saved_checking","1080p_dashboard_partial_error","1080p_dashboard_ready_notifications","1080p_dashboard_ready_notifications_dark_color_blind",
        "1080p_ingest_grouped_gallery","1080p_add_images_copy_preview","1080p_add_images_move_preview","1080p_ingest_preparation_permissive","1080p_ingest_preparation_custom","1080p_ingest_selected_inspector","narrow_ingest_selected_inspector","1080p_ingest_score_explanation","1080p_ingest_context_actions_menu","1080p_ingest_move_to_menu","1080p_ingest_consolidated_actions","1080p_ingest_attention","1080p_ingest_attention_dark_color_blind","1080p_ingest_attention_high_contrast","1080p_ingest_attention_unavailable","1080p_confidence_borders","1080p_revealed_image_hide_menu","1080p_confidence_borders_color_blind","1080p_knowledge_categories","1080p_knowledge_caption_order_filtered_multi","1080p_knowledge_caption_order_long_unicode","1080p_knowledge_caption_order_incremental","1080p_knowledge_category_structure","1080p_knowledge_category_add_tag","1080p_knowledge_category_tag_filter","1080p_knowledge_tag_selected_examples","1080p_knowledge_tag_lifecycle_actions","1080p_knowledge_remove_tag_everywhere","1080p_knowledge_category_lifecycle_actions","1080p_knowledge_category_move_saving","1080p_knowledge_category_structure_high_contrast","1080p_knowledge_category_inheritance","1080p_knowledge_protected_category_details","1080p_knowledge_category_deep_hierarchy","1080p_knowledge_tag_multi_selection","1080p_knowledge_tag_category_preview","1080p_knowledge_tag_relationships",
        "1080p_system_knowledge_safe_fixes","1080p_knowledge_merge_duplicate_tags","1080p_knowledge_character_tag_links","1080p_knowledge_tag_basics_gallery","1080p_knowledge_tag_colors_mixed","1080p_knowledge_tag_identity","1080p_knowledge_linked_character_editor","1080p_knowledge_linked_outfit_editor","1080p_knowledge_tag_identity_unlinked","1080p_knowledge_create_character","1080p_knowledge_create_outfit","1080p_knowledge_create_character_source",
        "1080p_dataset_caption_rule_effects","1080p_dataset_caption_rule_effects_running","1080p_dataset_caption_rule_effects_resolved","1080p_dataset_caption_rule_effects_conflict","1080p_dataset_exact_training_exclusion","1080p_automation_reusable_values","1080p_automation_fact_expansion","1080p_merge_rule_editor","1080p_ignore_rule_editor","1080p_automation_rules","1080p_automation_rule_intent_migration","1080p_automation_related_rule_repair","1080p_knowledge_system_knowledge","1080p_dataset_selected_gallery","narrow_dataset_selected_inspector","1080p_dataset_context_actions_menu","1080p_dataset_move_to_library_preview","1080p_image_tag_maintenance","1080p_training_txt_export_profile","1080p_training_txt_export_destination","1080p_training_txt_export_plan","1080p_training_profile_manager","1080p_dataset_training_preview","1080p_dataset_issues","1080p_dataset_focused_review","1080p_training_candidate_goal_selected_scope","narrow_training_candidate_goal_matching_scope","narrow_image_knowledge_summary_compact","narrow_image_knowledge_summary_expanded",
        "1080p_review_image_question","1080p_review_merge_cleanup","1080p_review_shared_decision","1080p_review_shared_decision_dark_color_blind","1080p_review_safe_suggestions_confirmation","1080p_review_safe_suggestions_confirmation_dark_color_blind","1080p_review_guided_tag_empty","1080p_review_guided_tag_queue","1080p_review_guided_tag_queue_dark_color_blind","1080p_image_data_editor_protected_preview","1080p_image_data_editor_temporary_reveal","1080p_image_data_editor_characters_multiple","1080p_image_data_editor_characters_shared","1080p_image_data_editor_characters_legacy_dark_color_blind","1080p_image_data_editor_tag_palette","1080p_image_data_editor_tag_palette_filters","1080p_image_data_editor_tag_actions","1080p_image_data_editor_new_tag","1080p_image_data_editor_identity_repair","1080p_image_data_editor_palette_hidden_match","1080p_image_data_editor_descriptions","1080p_image_data_editor_tag_palette_dark_color_blind","1080p_image_data_editor_save_failure","1080p_image_data_editor_confirmed_absence_resolution",
        "1080p_image_data_editor_suggestions","1080p_image_data_editor_description_replacement","1080p_image_data_editor_pending_conflicts","1080p_image_data_editor_conflict_resolution","1080p_image_data_editor_rating_conflict","1080p_image_data_editor_confirmed_conflicts","1080p_image_data_editor_metadata_file","1080p_image_data_editor_metadata_sources","1080p_image_data_editor_metadata_generation","1080p_image_data_editor_complete","1080p_image_data_editor_scoped_related_tags","1080p_image_data_editor_safe_related_preview","1080p_image_tag_batch_preview","1080p_preferred_caption_preparation","1080p_dependencies","1080p_dependencies_queue","1080p_dependencies_progress","1080p_dependencies_details","1080p_wd_setup_confirmation",
        "1080p_setup_getting_started","1080p_setup_updates_startup","1080p_setup_appearance_accessibility",
        "1080p_setup_libraries_storage","1080p_setup_ai_tags","1080p_setup_ai_descriptions",
        "1080p_setup_components_downloads","1080p_setup_performance_quality",
        "1080p_setup_generation","1080p_setup_upscale","1080p_setup_model_locations",
        "1080p_automation_organization_policy","1080p_setup_tagger_consensus","1080p_setup_florence_caption_model","1080p_setup_advanced_ai","1080p_setup_caption_quality_blind","1080p_setup_caption_quality_revealed","1080p_setup_caption_length_blind","1080p_setup_caption_length_revealed","1080p_setup_bf16_warning","1080p_setup_pending_changes","1080p_setup_pending_close_dark_color_blind","1080p_setup_pending_changes_high_contrast_details","1080p_problems",
        "1080p_onboarding_locations","1080p_onboarding_behavior","1080p_onboarding_components","1080p_onboarding_components_expanded","1080p_onboarding_review",
        "1080p_metadata_warning","1080p_release_notes","1080p_about","1080p_about_dark","1080p_bug_report_form","1080p_bug_report_privacy","1080p_feedback_ready","1080p_feedback_archive","1080p_vocabulary_decisions","1080p_vocabulary_decisions_dark_color_blind",
        "1080p_filter_named_libraries","1080p_choose_named_library","1080p_move_to_library_preview","1080p_move_to_library_preview_dark_color_blind","1080p_move_to_library_hash_duplicate","1080p_sync_confirmed_data_preview",
        "1080p_run_ai_configuration","1080p_run_ai_per_image_results",
        "1080p_dark_ingest","1080p_dark_dataset","1080p_dark_review","1080p_dark_knowledge","1080p_dark_automation",
    })
    expected_names.add("1080p_dataset_online_only_selection")
    expected_names.add("1080p_image_data_editor_preparation_footer")
    actual_names={screen["name"] for screen in report["screens"]}; report["missing_views"]=sorted(expected_names-actual_names); report["unexpected_views"]=sorted(actual_names-expected_names)
    report["expected_screens"]=sorted(expected_names)
    report["elapsed_seconds"]=round(time.perf_counter()-started,3)
    report["status"]="passed" if not report["issue_count"] and not report["missing_views"] and not report["unexpected_views"] and len(actual_names)==len(report["screens"]) else "failed"
    (OUTPUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    (OUTPUT/"progress.json").write_text(json.dumps({"status":report["status"],"elapsed_seconds":report["elapsed_seconds"],"captures":len(report["screens"]),"issues":report["issue_count"],"missing_views":report["missing_views"],"unexpected_views":report["unexpected_views"]},indent=2)+"\n",encoding="utf-8")
    drain_visual_background_work(app)
    window.close()
    assert_test_paths_isolated()
    print(f"Captured {len(report['screens'])} Qt views in {OUTPUT}")
    print(f"Layout issues reported: {report['issue_count']}")
    print(f"Elapsed seconds: {report['elapsed_seconds']:.2f}")
    if report["status"]!="passed": raise RuntimeError("Visual matrix was incomplete or reported layout issues.")


if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        drain_error=""
        try:
            app=QApplication.instance()
            if app is not None:
                drain_visual_background_work(app)
        except Exception as background_error:
            drain_error=f"{type(background_error).__name__}: {background_error}"
        if not _OUTPUT_OWNED:
            raise
        report_path=OUTPUT/"report.json"
        try: failed=json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {"schema_version":2}
        except (OSError,json.JSONDecodeError): failed={"schema_version":2}
        failed["status"]="failed"; failed["error"]=f"{type(exc).__name__}: {exc}"
        if drain_error:
            failed["background_drain_error"]=drain_error
        OUTPUT.mkdir(parents=True,exist_ok=True); report_path.write_text(json.dumps(failed,indent=2)+"\n",encoding="utf-8")
        (OUTPUT/"progress.json").write_text(json.dumps({"status":"failed","error":failed["error"]},indent=2)+"\n",encoding="utf-8")
        try:
            assert_test_paths_isolated()
        except Exception as isolation_error:
            failed["isolation_error"]=f"{type(isolation_error).__name__}: {isolation_error}"
            report_path.write_text(json.dumps(failed,indent=2)+"\n",encoding="utf-8")
            raise isolation_error from exc
        raise
