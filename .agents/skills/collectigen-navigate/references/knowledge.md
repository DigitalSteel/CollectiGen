# Knowledge and review

Contracts: `docs/KNOWLEDGE_ARCHITECTURE.md`, `docs/KNOWLEDGE_WORKBENCH.md`,
`docs/KNOWLEDGE_PACKS.md`, `docs/UI_AND_DATA_DESIGN.md`. Search vocabulary:
Image Knowledge, System Knowledge, annotation, finding, evidence, Tag Details,
Review Center, rule intent, reconciliation, projection.

| Concern | Entry points and ownership | Direct checks to inspect |
| --- | --- | --- |
| Shared Tag picker identity-return custody | `qt_app/tag_relationship_editor.py::TagReferencePickerDialog.identity_outcomes` exposes append-only raw returned review/resolution objects; `qt_app/tag_relationship_editor.py::TagReferencePickerDialog.identity_uncertainty` retains unreturned saved-state uncertainty and blocks further identity resolution in that picker; selected/created accessors and canonical writers remain unchanged | `tests/test_learning_tag_picker_identity_returns_ui.py`; `docs/KNOWLEDGE_ARCHITECTURE.md` |
| Safe-fix checked review reading | `qt_app/knowledge_maintenance.py::KnowledgeSafeFixReviewDialog` preserves checked intent,current in-memory report and one frozen result;`qt_app/system_knowledge_maintenance_widget.py::SystemKnowledgeMaintenanceWidget._apply_safe_fixes` retains actual write authority; `qt_app/system_knowledge_maintenance_widget.py::SystemKnowledgeMaintenanceWidget._set_status` refreshes the bound footer and successful apply invalidates consumed report rows; owning activity uses stock bar/monotonic elapsed after normal dispatch | `tests/test_learning_safe_fix_review_ui.py`; `tests/test_learning_safe_fix_guidance_ui.py`; `tests/test_learning_safe_fix_connected_ui.py`; `tests/test_learning_safe_fix_activity_ui.py`; `docs/KNOWLEDGE_ARCHITECTURE.md` |
| Tag Details reading lifetime adapter | `qt_app/knowledge_page.py::_TagDetailsDialog` settles independent reading before original close callback and one result;page factory/save services retain effect authority | `tests/test_learning_tag_details_owner_ui.py`; `docs/KNOWLEDGE_ARCHITECTURE.md` |
| Selected Tag Category-change reading | `qt_app/knowledge_page.py::TagCategoryChangeDialog` guards editable destination/index/fallback and deferred stock normalization before one current result;original Category Workspace owns automatic transaction and Undo | `tests/test_learning_tag_category_change_ui.py`; `docs/KNOWLEDGE_ARCHITECTURE.md` |
| Modifier value-scope reading and checkbox lifetime | `qt_app/knowledge_page.py::ModifierValueScopeDialog` restores prior scope choices before reading-sensitive intent,keeps emitting checkbox rows alive and preserves canonical policy serialization;Tag Details owns saving | `tests/test_learning_modifier_value_scope_ui.py`; `docs/KNOWLEDGE_ARCHITECTURE.md` |
| Outer modifier compatibility reading and returned choice | `qt_app/knowledge_page.py::ModifierCompatibilityDialog` captures shared picker identity outcomes/uncertainty before late guards,settles reading before draft intent and resumes a retained choice explicitly;canonical parent policy save/Undo unchanged | `tests/test_learning_modifier_compatibility_ui.py`; `docs/KNOWLEDGE_ARCHITECTURE.md` |
| Modifier compatibility load custody | `qt_app/knowledge_page.py::ModifierCompatibilityDialog` freezes load context and retains attempted task/raw delivered outcome until callable marker before row projection or completion; `qt_app/workers.py::AsyncCallTask` retains cancellation/final marker; `qt_app/components.py::IndeterminateActivityBar` supplies unknown-length feedback; parent save/Undo unchanged | `tests/test_learning_modifier_load_custody_ui.py`; `docs/KNOWLEDGE_ARCHITECTURE.md` |
| Exact modifier compatibility batch reading | `qt_app/knowledge_page.py::ModifierCompatibilityBatchPreviewDialog` retains immutable all-row scope while settling reading before paging and Apply/Back; `qt_app/knowledge_page.py::ModifierCompatibilityDialog._review_staged_changes` retains outer reviewed-save handoff; `qt_app/components.py` retains the public paged-result API | `tests/test_learning_modifier_batch_preview_ui.py`; `docs/KNOWLEDGE_ARCHITECTURE.md` |
| Category Tag choice reading and retained restoration return | `qt_app/knowledge_page.py::AddTagToCategoryDialog` guards search,selection and move/create/returned-restoration intent; `qt_app/knowledge_page.py::KnowledgePage._add_tags_to_category` supplies guarded workspace refresh before Close or validated continuation; `qt_app/category_workspace.py::CategoryWorkspace` and shared identity review retain actual transaction authority | `tests/test_learning_add_category_tags_ui.py`; `docs/KNOWLEDGE_ARCHITECTURE.md` |
| Stale Image Knowledge recovery reading and decisions | `qt_app/image_data_editor.py::ImageRecordRecoveryDialog` guards conflict drafts,bulk confirmation and results; `qt_app/image_data_editor.py::ImageDataEditor._recover_stale_record` and `core/image_record_recovery.py::ImageRecordRecoveryService` retain actual saved/discard/backup/recovery authority | `tests/test_learning_image_record_recovery_ui.py`; `tests/test_history_editor.py`; `docs/KNOWLEDGE_ARCHITECTURE.md` |
| Selected image-fact context reading and staged placement | `qt_app/image_data_editor.py::ImageContextAssignmentDialog` guards draft,picker and results; `qt_app/image_data_editor.py::ImageDataEditor._set_selected_context` and `core/image_contexts.py::move_image_facts` retain parent placement/save authority; `qt_app/tag_relationship_editor.py::TagReferencePickerDialog` supplies confirmed owner choices | `tests/test_learning_image_context_ui.py`; `tests/test_image_context_editor.py`; `tests/test_tag_reference_picker_layout_ui.py` |
| Per-image Character Ownership reading and staged intent | `qt_app/image_data_editor.py::CharacterOwnershipDialog` reuses exact Help/F1/Library and pre-proposal/result reading; `qt_app/image_data_editor.py::ImageDataEditor._review_character_ownership` and `core/character_ownership.py::CharacterOwnershipService` retain working annotation and editor Save authority | `tests/test_learning_character_ownership_ui.py`; `tests/test_character_ownership_ui.py`; `docs/KNOWLEDGE_ARCHITECTURE.md` |
| Category-member Broader Tag override preview | `qt_app/category_workspace.py::CategoryBroaderTagResetDialog`; `qt_app/category_workspace.py::CategoryWorkspace._reset_member_broader_tag_overrides` reuse exact Help/reading and current plan/session/selection guards before the existing transaction; `core/tag_order_workspace.py::TagOrderWorkspaceSession.preview_member_broader_tag_reset` owns eligibility | `tests/test_learning_category_member_reset_ui.py`; `docs/LEARNING_CATEGORY_MEMBER_RESET_GUIDANCE.md`; actual reset/save/native/package unqualified |
| Category creation reading and saved completion | `qt_app/category_workspace.py::CategoryCreationDialog` reuses stock exact Help/reading and retains known saved results before guarded completion; `qt_app/category_workspace.py::CategoryWorkspace.create_category_dialog` owns the existing verified save and separate pending Tag decisions | `tests/test_learning_category_creation_ui.py`; `docs/LEARNING_CATEGORY_CREATION_GUIDANCE.md`; actual catalog transaction/native/package acceptance remains separate |
| Offline instructional topic search | `core/learning_topic_search.py::LearningTopicIndex` indexes supplied immutable `LearningTopic` records with stock SQLite FTS5; construction, rebuild, search and close belong to one thread | `tests/test_learning_topic_search.py`; bounded instructional-search limits below |
| Offline instructional cohorts, Learning Packs and private reading state | `core/learning_library.py::LearningLibrary`; `core/learning_help_catalog.py::help_guide_topics` retains unrecorded legacy-guide evidence; `core/learning_library.py::parse_cohort`; `core/learning_library.py::inspect_pack`; `core/learning_library.py::write_pack_file` preserve separate content and reading state; shipped cohort is `resources/learning/bundled_topics.json` | `tests/test_learning_library.py`; `tests/test_learning_bundled_topics.py`; `docs/LEARNING_LIBRARY_CONTRACT.md`  One reviewed shipped identity snapshot is owned by `tests/test_learning_bundled_topics.py`;the current immutable extension and retained-fixture policy are recorded in the linked cohort ownership contract; dialog tests keep their own topic/body/context checks. See `docs/LEARNING_COHORT_TEST_OWNERSHIP.md`. Four current review guides have separate source/editorial bodies and provenance guarded by `tests/test_learning_review_guide_editorial.py`; see `docs/LEARNING_REVIEW_GUIDES_EDITORIAL.md`. Twelve source-boundary repairs and shared footer/restart checks use `tests/test_learning_boundary_repairs_ui.py`; see `docs/LEARNING_BOUNDARY_REPAIRS.md`. Original entry,novice,layout and package acceptance stay separate |
| Active image detail occurrence field (source candidate) | `qt_app/tag_identity_review.py::RetiredImageTagDialog` uses the original exact native occurrence combo with visible required-choice guidance and read-only occurrence fact context; no selection, writer or global-restoration authority change | `tests/test_active_detail_scope_ui.py`; `tests/test_active_detail_owner_context_ui.py`; `tests/test_active_detail_keyboard_ui.py` (activation-assisted source only); `docs/DETAIL_KEYBOARD_SCALE_EVALUATION.md`; `docs/ACTIVE_DETAIL_OCCURRENCE_GUIDANCE.md`; `docs/OCCURRENCE_FACT_CONTEXT.md`; shared native UI delta is a preimage-guarded patch, full F1/Q journey remains partial |
| Post-detail recent-Tag preference custody (source candidate) | `core/tag_preference_publication.py::TagPreferenceIntent`; `core/tag_preference_publication.py::publish_tag_preferences` reuse the native field-only writer under its lock; `qt_app/refinement_preferences.py::EditorTagPreferencePublication` owns IO delivery, explicit retry and physical Close custody, not image Save | `tests/test_tag_preference_publication.py`; `tests/test_editor_refinement_preferences.py`; `docs/REFINEMENT_PREFERENCE_PUBLICATION.md`; full journey remains partial |
| Foreground native refinement representation (source candidate) | `core/refinement_observation_request.py::NativeObservationRequest` retains immutable lifecycle envelopes for worker serialization; `core/relation_native_snapshot.py::NativeRefinementSnapshot` retains full evidence and an immutable review projection; no new staging authority | `tests/test_refinement_observation_scale.py`; `tests/test_refinement_observation_request.py`; `docs/REFINEMENT_FOREGROUND_CORRECTION.md`; full acceptance remains FLOW-04B1R2B2Q |
| Post-decision editor observation/staging continuation (source candidate) | `qt_app/refinement_observation.py::EditorRefinementObservation.stage_after_decisions` preserves consequential decisions, reobserves on the coordinator and compares exact bindings before prepared scoped/Undo bookkeeping; observation is not atomic staging admission | `tests/test_editor_refinement_revalidation.py`; `docs/EDITOR_FINAL_OBSERVATION_EVALUATION.md`; shared-editor delta is a guarded patch artifact, remaining qualification FLOW-04B1R2B2Q |
| Initial editor refinement observation (source bridge candidate) | `qt_app/refinement_observation.py::EditorRefinementObservation`; `qt_app/refinement_observation.py::prepare_editor_observation` use detached native input, coordinated IO and retained result/Close custody; final original staging revalidation stays separate | `tests/test_editor_refinement_observation.py`; `docs/EDITOR_INITIAL_OBSERVATION_EVALUATION.md`; guarded shared-editor bridge artifact, final continuation remains FLOW-04B1R2B2 |
| Optional physical-drain progress retention | `qt_app/job_progress.py::WindowJobProgress`; `qt_app/job_progress.py::bind_job_progress` retain exact operation cleanup feedback through an explicit nonblocking drain guard; optional cancel_tooltip describes an owner-wired action and restores its prior hint after drain; Close/result custody stays with the caller | `tests/test_job_progress_drain.py`; `tests/test_job_progress_ui.py`; `docs/REFINEMENT_PROGRESS_DRAIN_EVALUATION.md`; `docs/REFINEMENT_RETAINED_CLOSE_HINT.md`; editor integration remains FLOW-04B1R2B |
| Detached native refinement read component (not activated in Qt) | `core/refinement_observation_request.py::prepare_native_observation`; `core/refinement_observation_request.py::observe_native_request`; `core/refinement_observation_request.py::NativeObservationRequest` detach loaded values, acquire native admission on the worker and return the canonical snapshot; no write/staging authority | `tests/test_refinement_observation_request.py`; `docs/REFINEMENT_READ_REQUEST_EVALUATION.md`; connected editor work remains FLOW-04B1R2 |
| Shared selected-history comparison and admitted editor recovery | `core/history_browser.py::HistoryBrowser`; `qt_app/history_versions_dialog.py::HistoryVersionsDialog`; `qt_app/help_content.py::section_help` resolves the exact Image Knowledge guide; `qt_app/history_task_lifetime.py::HistoryTaskLifetime`; `qt_app/history_domain_panel.py::HistoryDomainPanel`; `qt_app/collection_history_panel.py::CollectionHistoryPanel`; `qt_app/history_workspace_dialog.py::HistoryWorkspaceDialog`; `qt_app/history_workflow.py::close_history_dialogs`; `qt_app/history_workflow.py::history_dialogs_busy` retain requested-close ownership through independent reading refusal; `qt_app/image_data_editor.py::ImageDataEditor` preserves explicit capture through refresh/recovery; standalone/hosted history results veto known tasks and recheck reading/current context; Image Knowledge task returns wait for original scoped physical drain and retain raw effects | `tests/test_history_browser.py`; `tests/test_history_versions_ui.py`; `tests/test_learning_history_completion_ui.py`; `tests/test_learning_history_workspace_ui.py`, `tests/test_learning_typed_history_guidance_ui.py`, `qt_app/history_versions_dialog.py::HistoryVersionsDialog._history_reading_boundary`, `tests/test_learning_typed_history_decisions_ui.py`, `qt_app/history_domain_panel.py::HistoryDomainPanel.history_decision`; `tests/test_learning_history_task_lifetime_ui.py`; `tests/test_learning_history_followon_ui.py`; `tests/test_learning_history_intent_ui.py`; `tests/test_learning_history_guidance_ui.py`; `tests/test_learning_typed_history_lifetime_ui.py`; `tests/test_history_editor.py` |
| Per-image conflict decisions and exact saved-history review | `core/conflict_review.py::ConflictReviewService`; `qt_app/conflict_review_dialog.py::ConflictReviewDialog`; `qt_app/review_page.py::ReviewCenterPage` retain fixed operation scope and drain native save/recovery jobs | `tests/test_history_conflict_review.py`; `tests/test_conflict_review_ui.py`; `tests/test_learning_conflict_review_ui.py`; `tools/history_conflict_visual.py` |
| Guided Tag Review decisions and exact saved-history scope | `core/guided_review.py::GuidedReviewService`; `qt_app/guided_review_dialog.py::GuidedTagReviewDialog`; `qt_app/review_page.py::ReviewCenterPage` retain operation targets through completion, partial TXT failure, and cancellation; dialog results veto known owned tasks and recheck reading/current owner before one completion; exact role Help and reading preflight protect queue choices, decisions, history and handoffs | `tests/test_history_guided_review.py`; `tests/test_learning_guided_review_completion_ui.py`; `tests/test_learning_guided_review_guidance_ui.py`; `tests/test_guided_review.py`; `tools/history_guided_visual.py`; `tests/test_history_connected_workflow.py` |
| Remove Everywhere image facts and global retirement boundary | `core/image_tag_removal.py::ImageTagRemovalService`; `qt_app/image_tag_removal_dialog.py::ImageTagRemovalDialog` groups consequences/counts and exact plaintext outcomes; `qt_app/category_workspace.py::CategoryWorkspace` distinguishes saved image corrections from reusable-Tag save/Undo outcomes; `qt_app/knowledge_page.py::KnowledgePage._open_tag_removal_history` retains fixed-operation scope through the active Image Knowledge panel and drains partial image work before global retirement | `tests/test_history_tag_removal.py`; `tests/test_history_tag_removal_entry_journey_ui.py`; `tests/test_image_tag_removal.py`; `tools/history_tag_removal_visual.py` |
| Native removal observations (not linked retirement authority) | `core/image_tag_removal.py::ImageTagRemovalEvidence`; `core/image_tag_removal.py::ImageTagRemovalService.verify_evidence` retain exact entity/record/head observations and verify them without rebinding | `tests/test_history_tag_removal.py` |
| Private bounded removal child execution and lost-outcome observation | `core/tag_removal_execution.py::RemovalChildExecutor.execute` owns a detached reviewed preview and reserves a zone-local child before admission; `core/tag_removal_execution.py::RemovalChildExecutor.open_selected` reopens only that named admitted child; `core/tag_removal_execution.py::RemovalChildExecutor.reconcile` distinguishes native removal saves from baselines without replay/recovery; `core/tag_removal_continuation.py::RemovalContinuationStore` retains sealed membership and exact outcomes | `tests/test_tag_removal_execution.py`; `tests/test_tag_removal_continuation.py`; `tests/test_history_tag_removal.py` |
| Native Category payload preview (not recovery admission) | `core/tag_order_workspace.py::TagOrderWorkspaceSession.transaction_payloads` has explicit Patterns-aware native mode and relationship-file absence; `core/pattern_registry.py::PatternRegistry.user_payload` shares the native writer serializer | `tests/test_category_workspace.py`; `tests/test_tag_order_workspace.py`; `tests/test_tag_template_organization_apply.py` |
| Typed Category retirement observation and early hold (no replay resolver) | `core/category_retirement.py::classify_category_retirement` checks exact selected before/after/backup bytes; `core/category_retirement.py::preflight_category_retirements` holds unresolved typed attempts before application startup or direct Category legacy recovery writes | `tests/test_category_retirement.py`; `tests/test_category_workspace.py`; `tests/test_automation_rule_conversion.py` |
| Private selected terminal retirement restart observation (no reference release) | `core/category_retirement_resume.py::prepare_completed_retirement_resume` reconstructs the original source pin from the current native source recipe and exact recorded before hashes, then loads/rechecks detached saved authority without replay, recovery or adoption | `tests/test_category_retirement_resume.py`; `tests/test_category_retirement.py`; `tests/test_category_retirement_handoff.py` |
| Clean detached native retirement plan and private publication (no UI retry) | `core/tag_order_workspace.py::TagOrderWorkspaceSession.prepare_tag_retirement` rejects unrelated drafts/stale sources and retains one detached native removal; `core/tag_order_workspace.py::TagOrderWorkspaceSession._publish_prepared_tag_retirement` verifies that exact owner/plan and calls `core/category_retirement.py::_publish_native_retirement` under admission, retaining the reference across successful worker return; `core/category_retirement.py::CategoryRetirementPlan` freezes native bytes/source identities; `core/automation_rule_conversion.py::CategoryRetirementAdmissionError` routes the opaque fast reference hold | `tests/test_category_retirement.py`; `tests/test_tag_workspace_rebase.py`; `tests/test_automation_rule_conversion.py` |
| Private completed Category retirement application handoff (no replay UI) | `core/category_retirement_handoff.py::adopt_completed_retirement` revalidates terminal evidence and installs prepared native authority into existing shared objects; `core/category_retirement_handoff.py::live_authority_pin` detects native drafts; `core/app_state.py::AppState._complete_category_retirement` owns thread/exclusive-operation admission and post-adoption events | `tests/test_category_retirement_handoff.py`; `tests/test_workspace_commands.py` |
| Per-image editor and saved facts | `qt_app/image_data_editor.py::ImageDataEditor`; `qt_app/image_data_editor.py::reconcile_embedded_with_preview` distinguishes pending editor save from optional Metadata-only update; `core/annotation.py::ImageAnnotation`; `core/image_record.py::ImageRecord` | `tests/test_typed_image_knowledge.py`; `tests/test_image_context_editor.py`; `tests/test_image_save_confirmation_ui.py` |
| Saved Image Knowledge capture and typed selected restoration | `core/image_knowledge_history.py::HistoryWriteContext`; `core/image_knowledge_history.py::ImageKnowledgeHistory`; `core/history_versions.py::HistoryStore` keep scoped immutable history separate from current sidecar authority | `tests/test_image_knowledge_history.py`; `tests/test_history_versions.py`; `tests/test_history_legacy.py` |
| Evidence and explicit decisions | `core/source_inspection.py::ImageEvidenceInspector`; `core/image_fact_decisions.py::ImageFindingDecisionService`; `core/generation_metadata.py` | `tests/test_image_fact_decisions.py` |
| Exact source correction and per-image training exclusion history | `core/source_correction.py::SourceCorrectionHistory`; `core/metadata_source_correction.py::ManagedMetadataCorrectionService`; `core/projection_exclusion.py::TrainingProjectionExclusionService`; `qt_app/dataset_page.py::DatasetPage._open_source_correction_scope` freeze explicit capture and retain exact private source/record recovery | `tests/test_history_source_correction.py`; `tests/test_history_source_ui.py`; `tests/test_source_correction_ui.py`; `tools/history_source_visual.py` |
| Confirmed-data target review and Metadata projection/reconciliation | `qt_app/downstream_review_dialog.py::DownstreamReviewDialog` owns Related Updates exact Help and reading before scope/revision signals;parent/store/Dataset jobs retain persistence and recovery. `qt_app/dataset_page.py::_ProjectionBatchDialog` owns exact Help/reading/result before downstream writes; `core/image_knowledge_reconciliation.py::ImageKnowledgeReconciliationService`; `core/metadata_sync.py`; `core/metadata_source_correction.py` | `tests/test_learning_related_updates_ui.py`; `tests/test_learning_projection_batch_ui.py`; `tests/test_image_knowledge_health.py`; `tests/test_metadata_sync_managed_fields.py`; `tests/test_metadata_source_correction.py` |
| Unintegrated linked Knowledge writer admission | `core/knowledge_write_admission.py::KnowledgeWriteAdmission` binds fixed canonical participants, reuses process exclusion and holds all unresolved linked receipts; no writer enrollment or recovery execution | `tests/test_knowledge_write_admission.py` |
| Knowledge incarnation codec foundation | `core/knowledge_lifecycle.py::LifecycleEnvelope`; `core/tag_storage_decode.py::KnowledgeLifecycleCodec`; `core/tag_database.py::TagDatabase`; `core/category_registry.py::CategoryRegistry` preserve already-enrolled identities, retirement and redirect evidence; unknown or untyped changes hold writes. No live enrollment or shared-writer rollout | `tests/test_knowledge_lifecycle.py`; `tests/test_knowledge_lifecycle_storage.py`; `tests/test_tag_storage_decode.py` |
| Complete Knowledge Pack export review | `qt_app/knowledge_pack_dialog.py::KnowledgePackExportDialog` offers exact complete-pack Help/F1/offline guidance and guards reading,current completeplan/model and once-only approval;stockpaging/selecteddetails never narrow packscope. `core/knowledge_pack.py::KnowledgePackExportPlan` supplies frozen review DTO; `qt_app/knowledge_pack_actions.py::export_pack` settles exactwindow reading before inspection/destination/publication and drops nested intents;actual core/source/privacy/destination qualification remains open | `tests/test_learning_pack_export_review_ui.py`; `tests/test_learning_pack_export_guidance_ui.py`; `tests/test_learning_pack_export_caller_ui.py` |
| Future-defaults promotion review reading | `qt_app/knowledge_promotion_dialog.py::KnowledgePromotionDialog` offers exact future-defaults Help/F1/offline context and settles independent reading before checked/bulk/filter choices and original promotion/exclusion calls;revalidates source/targets after confirmation and retains known outcomes without replay. `core/knowledge_promotion.py::KnowledgePromotionService` retains writer/backup/privacy authority | `tests/test_learning_promotion_review_ui.py`; `tests/test_learning_promotion_guidance_ui.py`; `tests/test_learning_promotion_exclusions_ui.py` |
| Reusable vocabulary and relationships | `qt_app/knowledge_page.py::KnowledgePage` owns guarded Tag Details save, four named relationship tasks, independent Allowed Details policy recovery, draft discard, selected-Tag refresh, conflict-rule handoff, and one independently saved missing-Tag return to a held Rule draft; `core/tag_database.py::TagDatabase`; `core/category_registry.py`; `core/knowledge_relationships.py`; `core/knowledge_promotion.py` | `tests/test_knowledge_workbench.py`; `tests/test_tag_meaning_journey_ui.py`; `tests/test_knowledge_relationships.py`; `tests/test_knowledge_promotion.py`; `tests/test_automation_ownership.py` |
| Relationship batch preview consent | `qt_app/relationship_workbench.py::RelationshipBatchPreviewDialog` freezes original supplied plan and parent source, settles stock reading before results and Load More, and keeps Cancel as default; `core/relationship_batch.py::RelationshipBatchPlan` and parent workbench retain transaction authority | `tests/test_learning_relationship_batch_preview_ui.py` |
| Relationship batch returned-receipt custody | `core/relationship_batch.py::RelationshipBatchService` preserves returned Apply/Undo results before service reload and admission exit; `core/relationship_batch.py::RelationshipBatchCompletionError` carries the exact result/action and original cause without writer retry; parent UI consumption remains LRN-01G102A2 | `tests/test_relationship_batch_return_custody.py` |
| Relationship workbench Apply/Undo return custody | `qt_app/relationship_workbench.py::RelationshipWorkspaceDialog` retains raw and checked successful/error-carried results before UI work, preserves original Undo input, holds uncertainty and busy/foreign completion; three-tab plan builders settle reading and retain original choices/planners through consent;idle results/handoffs stage flags only after reading;audits qualify original rows and migration retains reported bool/error before reload;native/direct draft,paging,token and debounce guards preserve explicit intent and independent parent/sibling reading;A2/A2M bounded source complete; A3 exact guidance/original inspection authored with root validation pending; B actual qualification remains held | `tests/test_learning_relationship_workbench_custody_ui.py`; `tests/test_learning_relationship_workbench_intents_ui.py`; `tests/test_learning_relationship_workbench_returns_ui.py`; `tests/test_learning_relationship_workbench_gestures_ui.py` |
| Modifier decision returned-write custody | `core/modifier_role_decisions.py::ModifierRoleDecisionService.apply` retains the exact public workspace write return across semantic read-back errors through `core/modifier_role_decisions.py::ModifierRoleDecisionCompletionError`; `qt_app/relationship_workspace.py::RelationshipMigrationReportDialog` retains original typed/error-carried outcomes before inventory/UI and holds uncertain completion without retry;actual qualification remains LRN-01G102B | `tests/test_modifier_role_return_custody.py`; `tests/test_learning_modifier_role_return_ui.py`; `docs/TAG_RELATIONSHIP_SYSTEM.md` |
| Focused category details and automatic save feedback | `qt_app/category_workspace.py::CategoryWorkspace._focus_category_details` presents the existing session in `qt_app/category_workspace.py::CategoryDetailsDialog` with exact Help,reading-safe pending drafts and completion-aware cleanup; `core/tag_order_workspace.py::TagOrderWorkspaceSession` retains save and rollback authority through its Category Workspace alias | `tests/test_category_workspace.py`; `tests/test_category_details_journey_ui.py`; `tests/test_learning_category_details_completion_ui.py`; `tests/test_learning_category_details_draft_ui.py`; `tests/test_learning_category_details_guidance_ui.py`; actual transactions/recovery/native/package remain unqualified |
| Review questions, library-scope recovery, and durable outcomes | `qt_app/review_page.py::ReviewCenterPage` requests the canonical `qt_app/main_window.py::TagManagerWindow.choose_library` chooser when saved questions are out of scope; `core/image_questions.py::ImageQuestionService`; `core/review_queue.py::ReviewTaskDatabase` | `tests/test_review_center_stability.py`; `tests/test_review_one_pending_tag_ui.py`; `tests/test_review_queue_incremental_outcomes.py` |
| Global incoming-description ignore review | `qt_app/automation_page.py::AutomationPage._open_description_exclusions` opens `qt_app/description_exclusions_dialog.py::DescriptionExclusionsDialog`; `core/description_exclusions.py::restore_description_exclusions` preserves current unrelated settings and save rollback; exact Help/F1 and shared reading retain checked/search scope and note authority | `tests/test_description_exclusions.py`; `tests/test_description_exclusions_dialog.py`; `tests/test_learning_description_ignores_ui.py`; `docs/LEARNING_DESCRIPTION_IGNORES_CONTEXT.md` |
| Separate export-content and external-write protection policy tasks | `qt_app/automation_page.py::AutomationPage._build_settings_navigation` routes independent Export Content and File Protection sections; existing `AppSettings` writes retain staged versus immediate authority | `tests/test_rules_export_protection_journey_ui.py`; `tests/test_automation_behavior.py`; `tests/test_automation_ownership.py` |
| Diagnostic conflict rule authoring | `qt_app/conflict_rule_workspace.py::ConflictRuleWorkspaceDialog` adds exact authoring Help/F1/Library/Find/Return and settles reading before Save/Reset and retains known saved identity through refresh with no-repeat Finish; `core/relationship_workspace.py::RelationshipWorkspaceService` retains canonical transaction authority | `tests/test_conflict_rule_workspace_ui.py`; `tests/test_learning_conflict_authoring_lifetime.py`; `tests/test_learning_conflict_authoring_ui.py` |
| Legacy authority/meaning/compatibility review reading | `qt_app/reusable_value_migration_dialog.py::ReusableValueAuthorityDecisionDialog`; `qt_app/reusable_value_migration_dialog.py::ReusableValueSemanticReviewDialog`; `qt_app/reusable_value_migration_dialog.py::ReusableValueMigrationPreviewDialog` use stock contextual Help and `LearningOwnerDialog` completion; canonical immutable `core/reusable_value_authority.py::ReusableValueFamilyAudit` / `core/reusable_value_authority.py::ReusableValueMigrationPreview` describe review only; actual Automation transaction unchanged | `tests/test_learning_legacy_value_review_batch_ui.py`; `docs/LEARNING_LEGACY_VALUE_REVIEW_BATCH_GUIDANCE.md`; no actual migration/retirement/binding write; original-entry/native/novice/editorial acceptance partial |
| Reviewed rules and automation | `qt_app/automation_page.py::AutomationPage._select_rule_goal` presents the ordinary Rules entry; `qt_app/automation_page.py::RuleEditorDialog` retains same-store legacy/template merge drafts, exact authoring Help/F1, reading-before-callback guards and locked known-saved Finish; `ReusableValueEditorDialog` adds list-specific Help,void-success preflight and canonical temporary save/reopen evidence while `qt_app/main_window.py::TagManagerWindow.create_rule_tag` opens one canonical missing Tag and returns without saving the Rule; `_focus_conflict_tree` scopes a Tag handoff to the relevant conflict list and clears a stale selection on no-match; `ReusableValueEditorDialog` retains legacy-list edits through refusal; `RuleIntentMigrationDialog` adds exact migration reading and guarded detached proposal handoff,with parent-owned apply/semantic restore; `core/automation_repository.py::AutomationRuleRepository` saves Automation rules and guards list-name collisions; `core/automation_repository.py::combine_rule_layers` combines captured layers without I/O; `core/tag_database.py::TagDatabase.replace_merge_rule_verified` saves modern System Knowledge rules in place; `core/automation_rule_conversion.py::classify_rule_conversion` classifies exact pair states, `plan_user_literal_merge_to_knowledge` previews one detached literal move, `RulePairAdmission` holds enrolled startup/native saves/bound evaluators on opaque pending work, and `SyntheticRuleConversionSandbox` exercises isolated byte-pair transaction/recovery only; none enables production cross-store edits; `core/automation_rules.py`; `core/rule_intents.py` | `tests/test_automation_ownership.py`; `tests/test_learning_rule_editor_ui.py`; `tests/test_learning_legacy_values_ui.py`; `tests/test_learning_rule_intent_ui.py`; `tests/test_automation_rule_conversion.py`; `tests/test_automation_rule_multi_delete.py`; `tests/test_automation_repository.py`; `tests/test_rules_reusable_values_journey_ui.py`; `tests/test_automation_behavior.py` |

Knowledge Pack sharing uses `qt_app/knowledge_pack_actions.py::import_pack`
and `qt_app/knowledge_pack_actions.py::export_pack` from the Rules ribbon;
`qt_app/knowledge_pack_dialog.py::KnowledgePackImportDialog` owns inspection-only
hold filtering and full selected decisions, and `KnowledgePackExportDialog`
reviews the whole export. `core/knowledge_pack.py` retains the sole plan/write
and recovery authority. Checks: `tests/test_knowledge_pack_relationships.py`,
`tests/test_knowledge_pack_records.py`, and
`tests/test_knowledge_pack_review_journey_ui.py` (visible Rules entry, exact
saved completion and separate bounded hold component).

Shipped-value review separates dialog intent from restore execution.
`qt_app/default_overrides_dialog.py::DefaultOverridesDialog` owns exact Help,
reading settlement before mode/result and generated snapshot review. Restore uses
`core/default_overrides.py::DefaultOverrideService` and
`core/default_overrides.py::recover_interrupted_default_override_restores`.
Both retain rule-pair admission through synchronization, writes and recovery;
`qt_app/knowledge_page.py::KnowledgePage.show_default_overrides` presents review
and truthful refusal. Detached reading checks: `tests/test_learning_default_overrides_ui.py`.
Restore checks remain `tests/test_default_overrides.py`.

The universal image editor edits per-image authority; the Knowledge workspace
edits reusable vocabulary. Imported/AI evidence is not confirmed image data.
Training captions are selective projections of full knowledge (follow
[Training, models and generation](creation.md)), not a replacement schema.
Automatic question freshness goes through the derived refresh coordinator in
[Shell and shared UI](shell.md); it is distinct from acquiring new evidence.

## Structured global-data history

| Concern | Entry points and ownership | Direct checks to inspect |
| --- | --- | --- |
| Explicit typed global history and exact pending receipts | `core/structured_history.py::StructuredHistoryStore`; `core/structured_history.py::DomainScopeRef`; `core/structured_history.py::DomainState` store approved immutable evidence and verify canonical read-back; domain adapters retain canonical write authority | `tests/test_structured_history.py`; `tests/test_structured_history_configuration.py` |


Completed-Pack inverse feasibility and read-only admission scope:
`docs/COMPLETED_PACK_UNDO_PLAN.md` owns the SUITE-06A brief and exact production
blockers. `core/knowledge_pack.py::select_enrolled_completed_pack` and
`core/knowledge_pack.py::undo_enrolled_completed_pack` remain sandbox-guarded;
The existing selected native recovery route authorizes pending imports only.
Reuse the native engine; no marker removal, UI activation or production inverse
is implied by the read-only review step.


Read-only completed receipt review is now
`core/knowledge_pack.py::review_completed_knowledge_pack_import`, returning
`core/knowledge_pack.py::CompletedPackImportReview`; focused generated native
checks: `tests/test_completed_pack_review.py`. Ordinary admission and native
validators remain authoritative; this API grants no inverse/restore capability.


Native completed-user-Pack inverse/restart entry points:
`core/knowledge_pack.py::undo_completed_knowledge_pack_import` and
`core/knowledge_pack.py::recover_completed_knowledge_pack_inverse` use the typed
selected-admission owner in the existing catalog admission module; they never
activate an ordinary UI route. Direct generated/fault/cold-process checks:
`tests/test_completed_pack_inverse.py`. Exact scope remains in the Undo plan.


Selected completed-import host bridge: the original native adapter's
review_completed_import / undo_completed_import / observe_completed_inverse /
recover_completed_inverse and controller request_completed reuse native A/B1,
selected session, retained executor and stock publication. Distinct inverse
observations never grant default-import or Reader write authority. No Qt command
is activated. Direct generated host/reopen/fault checks:
`tests/test_completed_pack_host.py`; scope remains in the completed-Pack plan.


Completed user-import source UI (SUITE-06C3):
`suite_core/encyclopedia/catalog_ui.py::EncyclopediaCatalogHost.show_completed_import`
connects the Home entry to
`qt_app/completed_pack_restore_dialog.py::CompletedPackRestoreDialog` through the
same controller/executor and actual Reader delivery acknowledgement. Read-only
receipt rows and complete bounded comparison reuse
`core/knowledge_pack.py::list_completed_knowledge_pack_imports` and
`core/knowledge_pack.py::compare_completed_knowledge_pack_import`.
Visible generated restore/reopen/recovery/cancel and component scope checks:
`suite_core/tests/test_completed_pack_restore_ui.py`. Existing native inverse,
identity and later-correction admission remain authoritative; source UI evidence
does not qualify a compiled artifact or live catalog.


Reader optional-content presentation context (public-source only): the original
shared TagDatabasePane accepts Reader framing from EncyclopediaCatalogHost while
Manager and entry-recovery retain its default presentation. This does not bind
the Reader view as an import connection or change controller/consent authority.
See `docs/READER_CONTENT_WORKSPACE_CLARITY_PLAN.md` and the scoped C2A result
under docs/patches for exact public source and checks; divergent private runtime
is not upgraded by that public patch. Reuse the existing selectors, fixed actions
and review-reader fit rather than introducing another pane or worker.


Projection-repair freshness: `core/projection_rule_repair.py::ProjectionRuleRepairReview`
binds candidates and all supporting authority bytes/loaded payloads;
`ProjectionRuleRepairService.review` freezes that boundary and `ProjectionRuleRepairService.apply`
requires it. `qt_app/automation_page.py::AutomationPage.review_projection_rule_repairs`
retains the same review through checked-ID handoff. Checks:
`tests/test_projection_rule_repair.py`; contract: `docs/LEARNING_PROJECTION_REPAIR_CONTEXT.md`.
This does not qualify interrupted recovery, native admission or Image Knowledge writes.


Interrupted projection repair source boundary:
`core/projection_rule_repair.py::ProjectionRuleRepairService.pending_operations`
holds new repair work;`core/projection_rule_repair.py::ProjectionRuleRepairService.recover_interrupted`
owns explicit validated before-state recovery. The existing panel routes through
`qt_app/automation_page.py::AutomationPage.undo_projection_rule_repair` and
`qt_app/automation_page.py::AutomationPage._projection_recovery_complete`.
Source checks:`tests/test_projection_rule_repair.py`;contract:
`docs/LEARNING_PROJECTION_REPAIR_RECOVERY_EVALUATION.md`.
Bound native authority remains held;no automatic startup or Root/Reader claim.


Repair reading/proposal context:
`qt_app/automation_page.py::ProjectionRuleRepairDialog._settle_repair_reading`
and `qt_app/automation_page.py::ProjectionRuleRepairDialog.done` reuse shared
reader lifetime guards and freeze one checked-ID proposal. Exact Help and offline
context live in `qt_app/help_content.py` and `qt_app/learning_help_search.py`;
checks:`tests/test_learning_projection_repair_ui.py`.
The Automation parent remains the sole repair writer;reading notes are separate.


Category Base discovery reading:
`qt_app/category_base_discovery_dialog.py::CategoryBaseDiscoveryDialog` owns
report-only exact guidance and guarded once-only candidate handoff;
`qt_app/category_base_discovery_dialog.py::CategoryBaseDiscoveryDialog._settle_reading`
settles note/search authority before publishing selection. Existing main-window
handoff remains separate from Category editor confirmation and writes.
Checks:`tests/test_learning_category_base_discovery_ui.py`;
contract:`docs/LEARNING_CATEGORY_BASE_DISCOVERY_PLAN.md`. No actual catalog/editor
or native acceptance follows from generated DTO/fake-consumer evidence.


Character Tag-link reading:
`qt_app/character_tag_bridge_dialog.py::CharacterTagBridgeDialog._settle_reading`
guards picker,preview,confirmation,effect,Feedback and completion while retaining
multi-save/applied semantics. The dialog owns exact Help and global-ready scope;
`core/character_tag_bridge.py` remains the canonical native admission/writer owner.
Checks:`tests/test_learning_character_tag_links_ui.py`;
contract:`docs/LEARNING_CHARACTER_TAG_LINKS_PLAN.md`. Generated DTO/fake effects
do not qualify actual page/editor/native persistence or package acceptance.

## Milestone contextual reading

The canonical `docs/ROADMAP.md` LRN root retains priority, holds and actual
qualification. The frozen execution record is
[LEARNING_MILESTONE_EXECUTION_PLAN.json](../../../../docs/LEARNING_MILESTONE_EXECUTION_PLAN.json).
G103 source/content/test authoring does not qualify native operations or packages.

| Boundary | Source owners | Focused checks and contract |
| --- | --- | --- |
| Fresh action/choice and ordinary completion | `qt_app/dialog_lifetime.py::settle_learning_action`; `qt_app/dialog_lifetime.py::learning_dialog_choices`; `qt_app/dialog_lifetime.py::LearningOwnerDialog`; `qt_app/components.py::ContextHelpButton` preserves its default behavior and offers opt-in modal reading | `tests/test_learning_vocabulary_guidance_ui.py`; `tests/test_learning_setup_decision_guidance_ui.py`; `docs/LEARNING_LIBRARY_CONTRACT.md` |
| Exact source guides and context aliases | `qt_app/help_content.py::section_help`; `qt_app/learning_help_search.py`; grouped goal guides retain distinct native write/return authorities | `tests/test_learning_bundled_topics.py`; `docs/HELP_MAINTENANCE.md` |
| Relationship original result and decision reading | `qt_app/relationship_workbench.py::RelationshipWorkspaceDialog`; `qt_app/relationship_workbench.py::RelationshipBatchPreviewDialog`; `qt_app/relationship_workspace.py::RelationshipMigrationReportDialog`; `qt_app/relationship_workspace.py::ModifierRoleDecisionDialog` | `tests/test_learning_relationship_workbench_guidance_ui.py`; `tests/test_learning_relationship_migration_guidance_ui.py` |
| Preparation, resolution and resource reading | `qt_app/ai_run_dialog.py::RunAIDialog`; `qt_app/preparation_result_dialog.py::PreparationResultDialog`; `qt_app/resolution_dialog.py::ResolutionDialog`; `qt_app/resolution_models_dialog.py::UpscalerModelsDialog` retain original service/Cancel/result owners | `tests/test_learning_preparation_guidance_ui.py`; `tests/test_learning_resolution_guidance_ui.py` |
| Swarm, Training and video joins | Existing named source owners in the frozen root inventory retain transaction, worker, decoder and recovery authority; new guides are goal-grouped and source-only | `tests/test_learning_swarm_transfer_guidance_ui.py`; `tests/test_learning_training_guidance_ui.py`; `tests/test_learning_video_guidance_ui.py` |

Review the exact source/choice before an effect. Reading refusal is not queued
work or a stale-request verdict. Existing Stop/Cancel remains accessible where
required. A completed verification can retain its original selection for a
later deliberate return; it does not qualify a different source or replay it.
UI journeys and final receipts distinguish source fixtures, actual operations,
normal entry, native lifetime, package and independent novice evidence.

LRN source-composition dependency: `core/ai_runtime_residency.py` owns measured-memory admission and lease cleanup; `core/ai_interrogation.py` propagates the reviewed task choice; `core/preparation_workflow.py::UnifiedPreparationService.run` uses stock ExitStack to revoke each selected backend override at task exit. The underlying runtime behavior remains with BUG-309 / AI-01 / PERF-03 / GEN-09. Focused synthetic coverage is `tests/test_ai_runtime_residency.py` and `tests/test_preparation_memory_task_scope.py`; qualification and exclusions are in `docs/LEARNING_RUNTIME_SOURCE_INTEGRATION.md`. This source route does not qualify physical GPU memory, native execution, private/default inspection or packaging.

LRN remaining-source handoffs: `qt_app/organizer_prompt_dialog.py` owns prompt
draft/review/manual transfer guidance; `core/generation_prompt_profiles.py` and
`core/organizer_prompt_export.py` retain rendering and create-only export.
`qt_app/image_tag_batch_dialog.py` and `qt_app/image_tag_removal_dialog.py` reuse
`qt_app/history_task_lifetime.py::HistoryTaskLifetime`, canonical execution scopes
in `core/background_jobs.py` and `qt_app/workers.py::CoordinatedCallTask`.
`qt_app/knowledge_page.py` retains original Tag Details saved-return/link and
promotion entry; `core/knowledge_editor_context.py` supplies only explicit path
context. Ordinary Pack export reads use `core/catalog_admission.py` and
`core/catalog_identity_codec.py`; no mutation/session facade is adopted.
The restore dialog owns reading; the untracked host correction remains a
pinned narrow source patch, not a complete native Suite source
checkpoint. Scope, focused checks and unqualified levels are recorded in
`docs/LEARNING_REMAINING_SOURCE_HANDOFFS.md`. C3A and fixtures remain excluded.

The optional `instruction_guard` in `qt_app/character_record_editor.py` connects
original embedded autosave to the Tag Details reading owner. Logical task custody
is in `qt_app/knowledge_page.py`; resolved-notice cleanup is in
`qt_app/dialog_lifetime.py::clear_learning_action_notice`. Original-widget tests:
`tests/test_learning_embedded_character_admission_ui.py`. Scope and unqualified
levels: `docs/LEARNING_EMBEDDED_CHARACTER_READING.md`.

Persistent no-modal Tag admission uses the same original context/flush helper in
`qt_app/knowledge_page.py`. Exact source tests:
`tests/test_learning_persistent_tag_admission_ui.py`. Qualification boundary:
`docs/LEARNING_PERSISTENT_TAG_READING.md`.

Original Tag panel construction and stock field wiring are exercised in
`tests/test_learning_original_tag_panel_ui.py`; exact qualification and remaining
service/record-loading gates: `docs/LEARNING_ORIGINAL_TAG_PANEL.md`.

Original record projection and stable selection source coverage:
`tests/test_learning_original_tag_record_ui.py`, with explicit adapters and
remaining service/save limits in `docs/LEARNING_ORIGINAL_TAG_RECORD.md`.

Original immutable Tag request preparation source coverage:
`tests/test_learning_tag_request_preparation_ui.py`; exact synthetic authority
limits and next result-delivery boundary: `docs/LEARNING_TAG_REQUEST_PREPARATION.md`.

Original Tag task/result and recovery custody source coverage:
`tests/test_learning_tag_task_delivery_ui.py`; controlled execution boundaries
and unqualified physical/saved criteria: `docs/LEARNING_TAG_TASK_DELIVERY.md`.

Original Tag verified completion and typed publication source coverage:
`tests/test_learning_tag_verified_completion_ui.py`; explicit adopted-map
boundaries and remaining live adoption: `docs/LEARNING_TAG_VERIFIED_COMPLETION.md`.

Original Tag inline live-authority adoption source coverage:
`tests/test_learning_tag_authority_adoption_ui.py`; exact committed method and
synthetic/live-data distinction: `docs/LEARNING_TAG_AUTHORITY_ADOPTION.md`.

Original Tag backend/readback/adoption source coverage:
`tests/test_learning_tag_backend_completion_ui.py`; explicit temporary storage
and remaining full-workflow gates: `docs/LEARNING_TAG_BACKEND_COMPLETION.md`.

Original Tag created-result task/adoption source coverage:
`tests/test_learning_tag_created_delivery_ui.py`; actual temporary receipt and
remaining created-form boundary: `docs/LEARNING_TAG_CREATED_DELIVERY.md`.

Original Tag created-form save-chain source coverage:
`tests/test_learning_tag_created_form_ui.py`; connected original preparation and
remaining consumer observers: `docs/LEARNING_TAG_CREATED_FORM.md`.

Original ordinary Tag created-row/mode source coverage:
`tests/test_learning_tag_created_row_ui.py`; original result/selection consumers
and partial visible qualification: `docs/LEARNING_TAG_CREATED_ROW.md`.

Original saved Tag source-editor return coverage:
`tests/test_learning_tag_source_return_ui.py`; actual ImageDataEditor/TagPalette
and preserved image authority: `docs/LEARNING_TAG_SOURCE_RETURN.md`.

Original Tag creation modal/caller-delivery source coverage:
`tests/test_learning_tag_create_dialog_ui.py`; original entry/Create and actual
image-editor return boundary: `docs/LEARNING_TAG_CREATE_DIALOG.md`.

Original existing-record Tag modal Save/reading/Close source coverage:
`tests/test_learning_tag_edit_dialog_ui.py`; stable entry and retained draft
through synthetic backend/source refresh: `docs/LEARNING_TAG_EDIT_DIALOG.md`.

Original Tag direct basic controls and separate caption handoff coverage:
`tests/test_learning_tag_basic_controls_ui.py`; actual persistent/modal save
authorities: `docs/LEARNING_TAG_BASIC_CONTROLS.md`.

Original Tag preferred-name/collision/source-return coverage:
`tests/test_learning_tag_identity_return_ui.py`; stable canonical rename/readback,
original optional image Not Now and guarded Cancel/Inspect handoffs.
`docs/LEARNING_TAG_IDENTITY_RETURN.md` retains the source-only boundaries.

Original Other Names attach/remove and stable review source coverage:
`tests/test_learning_tag_other_names_ui.py`; shared free-text ingress and stock
footer summary/reparent checks. `docs/LEARNING_TAG_OTHER_NAMES.md` pins exact
source/rollback identities and actual-data/native limits.

Original specificity/entailment picker/save/return source coverage:
`tests/test_learning_tag_meaning_links_ui.py`; visible Base override under Base
& Composition and Also Means under Meaning Links.
`docs/LEARNING_TAG_MEANING_LINKS.md` retains presenter and novice/native limits.

Original named modifier slot/canonical save/return source coverage:
`tests/test_learning_tag_modifier_values_ui.py`; actual composition/base
presenters, explicit suggestions and unknown-value preservation.
`docs/LEARNING_TAG_MODIFIER_VALUES.md` records reviewed synthetic policy scope
and separate result-card/policy/native/novice limits.

Original picker mode-accurate caption and focused Help source regression:
`qt_app/tag_relationship_editor.py::TagReferencePickerDialog.__init__`;
`tests/test_learning_tag_picker_mode_heading_ui.py` and existing
`tests/test_tag_reference_picker_layout_ui.py`; scope/rollback in
`docs/LEARNING_TAG_PICKER_MODE_HEADING.md`.

Original derived Effective Base read-only presentation regression:
`qt_app/knowledge_page.py::KnowledgePage._build_tags` reuses existing
`TagReferenceEditor.set_read_only`; coverage in
`tests/test_learning_effective_base_read_only_ui.py` with the optional generated
Category-base fixture in `tests/test_learning_tag_modifier_values_ui.py`.
Scope, retained empty-layout finding and rollback:
`docs/LEARNING_EFFECTIVE_BASE_READ_ONLY.md`.

Original Effective Base card minimum-size/resize regression:
`qt_app/knowledge_page.py::KnowledgePage._build_tags` applies the stock card
layout constraint; `tests/test_learning_effective_base_layout_ui.py` covers
empty/explicit/inherited modal sizing and refresh. Evidence/rollback and next
source authority: `docs/LEARNING_EFFECTIVE_BASE_LAYOUT.md`.

Original F08 independent typed Character save/discard source integration:
`qt_app/knowledge_page.py::KnowledgePage._set_tag_identity_inline_editor` and
`KnowledgePage._inline_character_record_saved` connect
`qt_app/character_record_editor.py::CharacterRecordEditorDialog` to
`core/character_record_edit.py::CharacterRecordEditService`.
`tests/test_learning_character_independent_save_ui.py` covers generated typed
service/readback and parent discard/reading/stale boundaries;
`docs/LEARNING_CHARACTER_INDEPENDENT_SAVE.md` retains execution and limits.

Original F09 saved-Tag Character continuation and owning context guard:
`qt_app/knowledge_page.py::KnowledgePage._complete_character_creation_decision`
uses canonical Character bridge/create and optional alias services;
`KnowledgePage._tag_learning_context` preserves authored state independent of
QObject traversal order. `tests/test_learning_character_continuation_ui.py` and
`docs/LEARNING_CHARACTER_CONTINUATION.md` retain source integration and limits.

Original F10 independent Allowed Details policy integration:
`qt_app/knowledge_page.py::KnowledgePage._save_reuse_policy`,
`KnowledgePage._review_tag_value_scopes` and
`KnowledgePage._apply_modifier_compatibility_request` retain the canonical
`core/allowed_dimension_policy.py::AllowedDimensionPolicyService` authority.
`tests/test_learning_independent_policy_save_ui.py` checks compiled bindings,
Qt callback failures, canonical completion/readback and independent Tag drafts;
`docs/LEARNING_INDEPENDENT_POLICY_SAVE.md` retains scope/evidence/limits.

F11 explicit Automation/matching source qualification:
`tests/test_learning_explicit_automation_handoff_ui.py` checks modal-scoped
completion/reading/drift and rejects post-completion event pumping.
`tests/test_learning_tag_details_factory_ui.py::test_alias_matching_dispatch_requires_actual_completion_after_explicit_retry`
checks queued dispatch only after the original modal returns.
`docs/LEARNING_EXPLICIT_AUTOMATION_HANDOFF.md` retains evidence and native/destination limits.

F12 independent chip appearance source workflow:
`qt_app/tag_appearance_editor.py::TagAppearanceEditor._appearance_action_context`
and `TagAppearanceEditor._commit` use stock reading guards before the existing
`core/tag_appearance.py::TagAppearanceProfileStore` transaction.
`qt_app/knowledge_page.py::KnowledgePage._open_tag_color_workspace` owns the guarded
shared entry; `tests/test_learning_independent_appearance_ui.py` and
`docs/LEARNING_INDEPENDENT_APPEARANCE.md` retain generated profile/draft evidence.

F13 distinct source outcome custody:
`tests/test_learning_tag_distinct_outcomes_ui.py` applies explicit Qt exception
capture to the controlled original `KnowledgePage._start_tag_record_save`
checks in `tests/test_learning_tag_task_delivery_ui.py`;
`docs/LEARNING_TAG_DISTINCT_OUTCOMES.md` separates logical custody and actual
recovery/physical retirement, retaining F11 Close and F12 discard evidence.

F14 existing Tag Details guide/reader workflow:
`qt_app/help_content.py` and the existing learning:tag-details topic loaded by
`core/learning_library.py::bundled_cohort` retain one exact guide body.
`tests/test_learning_tag_guidance_ui.py` uses the original factory Help/F1/Find/Return
case in `tests/test_learning_tag_details_factory_ui.py`;
`docs/LEARNING_TAG_GUIDANCE.md` retains source/reader and comprehension limits.

F15 direct provenance source boundary:
`qt_app/knowledge_page.py::KnowledgePage.view_tag_provenance` retains the accepted
read-only disclosure. `tests/test_learning_tag_provenance_source_ui.py` exercises
its original View Details/Close route over generated records;
`docs/LEARNING_TAG_PROVENANCE_SOURCE.md` separates parent-summary, examples and
proposal/metadata authority from this viewer and retains raw-field/draft evidence.

F15 parent provenance summary literal text:
`qt_app/knowledge_page.py::KnowledgePage._build_tags` uses the existing viewer
PlainText contract for its source summary;
`tests/test_learning_tag_provenance_summary_ui.py` and
`docs/LEARNING_TAG_PROVENANCE_SUMMARY.md` retain original projection/draft proof
and direct-viewer AST reuse; examples/proposals remain a separate F15 boundary.

F15 generated examples and proposal-entry source guards:
`qt_app/knowledge_page.py::KnowledgePage._load_tag_examples` and
`qt_app/knowledge_page.py::KnowledgePage._tag_examples_failed` bind query errors
to the current existing Tag and generation. Original proposal entry remains in
`qt_app/knowledge_page.py::KnowledgePage._review_current_tag_meanings` and
`qt_app/knowledge_page.py::KnowledgePage._review_current_tag_broader`.
`tests/test_learning_tag_examples_proposals_ui.py` and
`docs/LEARNING_TAG_EXAMPLES_PROPOSALS.md` retain generated-query/queue proof;
actual downstream writes, native and independent novice gates remain separate.

Tag draft and independent saved-outcome presentation:
`qt_app/knowledge_page.py::KnowledgePage._refresh_tag_authority_status` and
`qt_app/knowledge_page.py::KnowledgePage._remember_tag_independent_save` reuse
original dialog/task actions and verified completion consumers, with only
current-record transient UI state.
`tests/test_learning_tag_outcome_clarity_ui.py` and
`docs/LEARNING_TAG_OUTCOME_CLARITY.md` retain source qualification and limits.

Tag creation-ready image-save consequence:
`qt_app/knowledge_page.py::KnowledgePage._refresh_tag_authority_status` uses its
existing fixed summary to explain reusable knowledge versus image Save before
Create. `tests/test_learning_tag_create_consequence_ui.py` and
`docs/LEARNING_TAG_CREATE_CONSEQUENCE.md` retain generated original-entry proof;
actual image Save/native/independent novice gates remain separate.

Promotion isolated saved/recovery qualification:
`tests/test_learning_promotion_isolated_workflow.py` exercises original
`qt_app/knowledge_promotion_dialog.py::KnowledgePromotionDialog` and
`core/knowledge_promotion.py::KnowledgePromotionService` over generated stores.
`docs/LEARNING_PROMOTION_ISOLATED_WORKFLOW.md` retains real backup/readback/rollback
evidence and the terminal-manifest/original-entry limits; private capability stays
outside public-source export.

Promotion terminal evidence and fresh admission:
`core/knowledge_promotion.py::KnowledgePromotionService.inspect_promotion_recovery`
classifies versioned local receipts without repair or replay; original apply holds
unresolved operations. `tests/test_learning_promotion_terminal.py` and
`docs/LEARNING_PROMOTION_TERMINAL_EVALUATION.md` pin generated terminal/retry
evidence and explicit original-host/native/package limits.

Legacy Knowledge Pack core artifact qualification:
`tests/test_learning_pack_export_legacy_workflow.py` reuses the generated-record
root builder and original `core/knowledge_pack.py::plan_knowledge_pack_export` /
`core/knowledge_pack.py::export_knowledge_pack` through real non-enrolled admission.
`docs/LEARNING_PACK_LEGACY_EXPORT_EVALUATION.md` separates exact local ZIP/failure
evidence from original UI/enrolled/current-dirty/private/publication boundaries.

Saved source-caller Knowledge Pack route:
`tests/test_learning_pack_export_saved_caller_ui.py` connects original
`qt_app/knowledge_pack_actions.py::export_pack` and review to a real Qt widget
chooser and generated saved ZIP. `docs/LEARNING_PACK_SAVED_CALLER_EVALUATION.md`
separates this proxy-host legacy route from normal/enrolled/native/private and
current-dirty helper acceptance; no Root/Reader test is launched.

Relationship caller original-source return fence (source component):
`qt_app/knowledge_page.py::KnowledgePage.show_relationship_workspace`;
`tests/test_relationship_caller_source_ui.py`; `docs/RELATIONSHIP_CALLER_HANDOFF.md`.
Only the caller method is reconciled;actual Knowledge transactions remain G102B.


## Category Details Close-event error admission

`qt_app/category_workspace.py::CategoryDetailsDialog.closeEvent` refuses the Qt
Close event before existing reading/save/cleanup readiness can raise. Original
authorities and pending-cleanup decisions remain unchanged. Generated source
checks: `tests/test_category_close_event_error.py`; original completion/reading
controls: `tests/test_learning_category_details_completion_ui.py`. These tests do
not perform an actual Category save,discard,reset or native Root/Reader trial.
