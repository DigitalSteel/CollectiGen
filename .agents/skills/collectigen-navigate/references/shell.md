# Shell and shared UI

Read `docs/UI_AND_DATA_DESIGN.md` for component and command placement rules;
`docs/ARCHITECTURE.md` explains runtime boundaries. Search vocabulary: shell,
Ribbon, page preparation, shared state, background coordinator, progress.

| Concern | Entry points and ownership | Direct checks to inspect |
| --- | --- | --- |
| Startup and page handoff | `Start_CollectiGen.bat` selects the project environment for source checkouts and the qualified bundled runtime for packages; `qt_main.py`; `qt_app/main_window.py::TagManagerWindow` seals worker-constructed state on GUI adoption with `core/app_state.py::AppState._bind_knowledge_authority_thread`; `core/app_state.py::AppState` owns shared services and events | `tests/test_portable_runtime.py`; `tests/test_workspace_commands.py`; `tests/test_navigation_profile_progress.py`; `tests/test_dataset_page_preparation.py` |
| Held Knowledge Pack startup recovery | `core/knowledge_pack.py::KnowledgePackRecoveryHold` retains typed diagnostic-only failure; `qt_main.py::_present_startup_failure` presents `qt_app/startup_recovery.py::StartupRecoveryDialog` before exit, with native fallback; no restore/delete authority in Qt | `tests/test_startup_recovery_ui.py`; native legacy-hold case in `tests/test_knowledge_pack_relationships.py` |
| Dashboard workflow guidance and saved runtime status | `qt_app/pages.py::DashboardPage` preserves library/review dispatch and projects the canonical SwarmUI snapshot; no second job or readiness authority | `tests/test_dashboard.py`; `tests/test_swarm_runtime_ui.py`; `tests/test_guided_setup_journey_ui.py`; `tools/dashboard_visual.py`; `docs/DASHBOARD_WORKFLOW_REVIEW.md` |
| Guided Setup first-run location tasks | `qt_app/onboarding_dialog.py::OnboardingDialog` presents named library, incoming/recovery, and AI model folder tasks under one `core/onboarding.py::checkpoint_onboarding` save; `qt_app/main_window.py::TagManagerWindow.open_guided_setup` owns Dashboard/Setup entry | `tests/test_onboarding.py`; `tests/test_guided_setup_journey_ui.py` |
| Sidebar order and stable page identity | `qt_app/navigation_icons.py::PageNavigationList` translates visual rows to canonical page indices; `qt_app/main_window.py::TagManagerWindow` owns presentation order and guarded page dispatch | `tests/test_navigation_icons.py`; `tests/test_design_language.py`; `tests/test_training_workspace_navigation.py` |
| Primary Generate, AI Setup and image handoff | `qt_app/generation_page.py::GenerationPage`; `qt_app/generation_workflow.py::open_generation_workspace`; `qt_app/pages.py::SetupPage` | `tests/test_generation_page.py`; `tests/test_generation_workflow.py`; `tests/test_setup_polish.py`; `tools/generate_section_visual.py` |
| Workflow defaults, immediate preference recovery and video setup entry | `qt_app/pages.py::SetupPage` routes to existing policy/runtime editors; `qt_app/pages.py::SetupPage.open_video_setup` opens the canonical video draft at Local Setup; `qt_app/settings_navigation.py::SettingsNavigator` reveals existing controls | `tests/test_setup_polish.py`; `tests/test_settings_navigation.py`; `tests/test_video_setup_ui.py`; focused settings-discovery visual scope |
| Destination chooser reading before move preview | `qt_app/dataset_page.py::DatasetPage.move_selected_to_library` opens `qt_app/library_profile_dialog.py::LibraryDestinationDialog`,then passes destination/naming to `DatasetPage._begin_library_move_preview`; short local Help/F1 reuses the existing library-move topic and preflights notes/search before result publication. Actual preview/transfer remains separately owned | `tests/test_learning_library_destination_ui.py`; `docs/LEARNING_LIBRARY_DESTINATION_CONTEXT.md` |
| First library and application-wide filter reading | `qt_app/main_window.py::TagManagerWindow.choose_library` consumes `qt_app/library_profile_dialog.py::LibraryScopeDialog` scope IDs or folder handoff; existing registry validation and known counts retain scope authority. Exact Help/F1 and shared reading preflight precede both result channels; native Root/settings/folder selection is separate | `tests/test_learning_library_scope_ui.py`; `tests/test_library_profiles.py`; `docs/LEARNING_LIBRARY_SCOPE_CONTEXT.md` |
| Named-library definition reading | `qt_app/pages.py::SetupPage.add_library` and `SetupPage.edit_library` consume `qt_app/library_profile_dialog.py::LibraryProfileDialog` validated candidates; `core/library_profiles.py::LibraryProfileRegistry.validate` retains identity/root authority. Exact Help/F1 and shared reading preflight precede profile-result publication; native Setup persistence is separately owned | `tests/test_library_profiles.py`; `tests/test_learning_library_profile_ui.py`; `docs/LEARNING_LIBRARY_PROFILE_CONTEXT.md` |
| Setup and contextual Folder Locations task navigation | `qt_app/pages.py::SetupPage` presents named library/storage tasks; `qt_app/folder_locations.py::FolderLocationsDialog` honors Learning descendants before existing settings confirmation; `qt_app/folder_locations.py::FolderLocationsWidget` retains each folder group's draft, Save, Discard and status; its common overview Help and scoped reading guards settle six storage intents while composed Fast Storage retains specific F1, while `open_folder_locations` selects one modal task for workflow handoffs; `qt_app/settings_navigation.py::SettingsNavigator` selects the exact Setup task before revealing a setting | `tests/test_setup_storage_sections_journey_ui.py`; `tests/test_folder_locations_dialog_journey_ui.py`; `tests/test_folder_locations_ui.py`; `tests/test_learning_storage_context_ui.py`; `tests/test_learning_folder_locations_ui.py`; `docs/LEARNING_FOLDER_LOCATIONS_GUIDANCE.md`; `docs/LEARNING_STORAGE_CONTEXT.md`; `tests/test_settings_navigation.py`; `tests/test_structured_history_locations_ui.py` |
| Rules AI model prerequisite and return | `qt_app/main_window.py::TagManagerWindow.open_automation_ai_setup` opens the exact Setup analysis tab; `qt_app/pages.py::SetupPage.set_automation_return_available` shows a guarded return while `qt_app/automation_page.py::AutomationPage.refresh_behavior_prerequisites` preserves the policy draft | `tests/test_automation_ai_setup_journey_ui.py`; `tests/test_automation_behavior.py` |
| Prepare Images missing-model or native-runtime return | `qt_app/ingest_page.py` and `qt_app/dataset_page.py` retain an accepted exact-scope review in `qt_app/preparation_controls.py::PreparationControls`; `qt_app/pages.py::SetupPage.open_dependencies` focuses the requested model in embedded `qt_app/dependency_dialog.py::DependencyDialog` with other tools disclosed, and clears focus on return; `qt_app/main_window.py::TagManagerWindow.open_preparation_ai_tag_runtime_setup` opens focused Setup after a runtime failure, while `offer_preparation_setup_return` leads to a fresh review, never an automatic run | `tests/test_preparation_setup_return_journey_ui.py`; `tests/test_preparation_impact_ui.py`; `tests/test_setup_polish.py` |
| Components and offline-transfer task navigation | `qt_app/dependency_dialog.py::DependencyDialog` owns Components guidance; `qt_app/dependency_dialog.py::WdSetupSelectionDialog` separately owns AI Tag choice Help/reading-before-result with no acquisition authority; DependencyDialog offers explicit Components Help/focused F1 via `qt_app/help_content.py::section_help` and protects Learning descendants before custom Close side effects; it owns Install or Repair, Offline Transfer and Technical Inventory task panes with shared queue/status; `qt_app/pages.py::SetupPage` search selects the pane before focusing its existing action, while contextual `open_dependencies` begins in Install or Repair | `tests/test_settings_navigation.py`; `tests/test_learning_components_context_ui.py`; `docs/LEARNING_COMPONENTS_CONTEXT.md`; `tests/test_model_packs.py`; `tests/test_learning_wd_setup_choice_ui.py`; `tests/test_setup_polish.py`; `tests/test_ai_run_dialog.py` |
| Primary Training and Dataset handoff | `qt_app/main_window.py::TagManagerWindow.open_training_workspace`; `qt_app/training_workspace.py::create_training_page` | `tests/test_training_workspace_navigation.py`; `tests/test_training_page.py` |
| Ingest video catalog and playback lifecycle | `qt_app/ingest_page.py::IngestPage.open_ingest_videos`; `qt_app/video_ingest_dialog.py::VideoIngestDialog`; `qt_app/video_preview_dialog.py::VideoPreviewDialog` | `tests/test_video_ingest_ui.py`; `tests/test_video_preview_dialog.py`; `tools/video_ingest_visual.py` |
| Commands and common controls | `qt_app/workspace_commands.py`; `qt_app/secondary_workspace_commands.py`; `qt_app/command_bar.py`; `qt_app/components.py` | `tests/test_dialog_commands.py`; `tests/test_workspace_commands.py`; `tests/test_secondary_workspace_commands.py` |
| Workspace and local Help | `qt_app/help_content.py::workspace_help`; `qt_app/help_content.py::section_help`; `qt_app/components.py::ContextHelpDialog` navigates rendered headings and literal guide matches without changing working data; `qt_app/components.py::ContextHelpButton`; `qt_app/main_window.py::TagManagerWindow.show_current_help`; `docs/HELP_MAINTENANCE.md` defines content handoffs | `tests/test_design_language.py`; `tests/test_context_help_navigation.py`; `tests/test_help_navigation_journey_ui.py`; `tools/help_visual.py` |
| Selected Help provenance (source candidate) | `qt_app/learning_help_search.py::LearningHelpSearchDialog` uses the shared disclosure for exact selected topic evidence; `docs/LEARNING_HELP_PROVENANCE.md` retains the guarded patch and qualification boundary | `tests/test_learning_help_provenance_ui.py` |
| Connected offline Learning Library (source candidate) | `qt_app/learning_library_dialog.py::LearningLibraryDialog`; `qt_app/learning_library_dialog.py::LearningTopicReader` reuse shared Help/search activity with exact workspace/explicit inline context, safe reading, private notes and reviewed Learning Pack operations; existing excerpt/provenance/note panels share vertical space, and busy progress temporarily hides disabled filter rows without changing their choices; the topic reader has a larger stock screen-bounded default without changing Help/content authority; `qt_app/learning_help_search.py::show_learning_library` shares cached context/direct-topic entry; `qt_app/components.py::StatusFooter.enable_notice_learning` opts Root passive warning/error notices into general troubleshooting without copying notice text; `qt_app/learning_help_search.py::close_learning_libraries` honors marked Library and legacy Help-search Close before owner shutdown; `qt_app/dialog_lifetime.py::LearningOwnerDialog.done` gates marked Library/search descendants before plain/Feedback dialog results; `qt_app/components.py::show_focused_context_help` resolves explicit nearest focused scopes through the original Help buttons; `qt_app/components.py::PageHeader` forwards explicit workspace IDs through composed guides; `qt_app/components.py::ContextHelpDialog.done` honors owned Library/search Close before guide results | `tests/test_learning_library_dialog_ui.py`; `tests/test_learning_library_scale_ui.py`; `tests/test_learning_reader_viewport_ui.py`; `docs/LEARNING_READER_VIEWPORT.md`; `tests/test_learning_related_topic_repair_ui.py`; `docs/LEARNING_RELATED_TOPIC_REPAIR_PLAN.md`; `tests/test_learning_library_entry_ui.py`; `tests/test_learning_notice_ui.py`; `docs/LEARNING_NOTICE_ENTRY.md`; `tests/test_learning_inline_context_ui.py`; `tests/test_learning_dialog_owner_ui.py`; `tests/test_learning_focused_help_ui.py`; `tests/test_learning_page_context_ui.py`; `tests/test_learning_plain_owner_ui.py`; `tests/test_learning_guide_completion_ui.py`; `tests/test_learning_owner_search_ui.py`; `docs/LEARNING_OWNER_SEARCH_COMPLETION.md`; `docs/LEARNING_CONTEXT_INVENTORY.md`; `docs/LEARNING_GUIDE_COMPLETION.md`; `docs/LEARNING_PLAIN_OWNER_COMPLETION.md`; `docs/LEARNING_PAGE_CONTEXT.md`; `docs/LEARNING_FOCUSED_HELP.md`; `docs/LEARNING_OWNER_COMPLETION.md`; `docs/LEARNING_CONTEXT_EXTENSION.md`; `docs/LEARNING_LIBRARY.md`; `docs/LEARNING_LIBRARY_COMPLETION_AUDIT.md` |
| Local Help wait progress (source candidate) | `qt_app/learning_help_search.py::LearningHelpSearchDialog` presents original AsyncCallTask lifetime with stock activity and Qt elapsed time; `docs/LEARNING_HELP_SEARCH_PROGRESS.md` defines scope and retained evidence | `tests/test_learning_help_progress_ui.py` |
| Exact image-to-video and Problems repair entry | `qt_app/gallery.py::ImageCardGrid`; `qt_app/problems_dialog.py::ProblemsDialog` offers explicit Problems Help/F1 via `qt_app/help_content.py::section_help`; `qt_app/video_generation_workflow.py::open_video_generation_workspace`; `qt_app/generation_workflow.py::open_generation_workspace` | `tests/test_video_image_handoff.py`; `tests/test_problems_generation_handoff.py`; `tests/test_learning_problems_context_ui.py`; `docs/LEARNING_PROBLEMS_CONTEXT.md`; `tools/problems_repair_visual.py` |
| Gallery, thumbnails and selection | `qt_app/gallery.py::ImageCardGrid`; `qt_app/gallery_filters.py`; `qt_app/content_safety.py` | `tests/test_gallery_filters.py`; `tests/test_gallery_interaction_performance.py`; `tests/test_protected_previews.py` |
| Jobs, cancellation and delivery | `core/background_jobs.py::BackgroundJobManager` owns resource slots; notification diagnostics stay separate from worker result/error/state; `core/background_jobs.py::JobProgress.admission_unconfirmed` retains uncertain thread launch until exact original entry; `qt_app/workers.py::CoordinatedCallTask` bridges Qt delivery | `tests/test_background_jobs.py`; `tests/test_background_admission_failures.py`; `tests/test_background_notification_failures.py` |
| Exact foreground job progress | `qt_app/job_progress.py::bind_job_progress` binds one existing coordinated job to its owning window footer, retaining terminal delivery on cancellation | `tests/test_job_progress_ui.py`; `tests/test_status_footer.py` |
| Cached projections after changes | `core/derived_refresh.py::DerivedRefreshCoordinator` consumes authority events through the shared job coordinator | `tests/test_derived_refresh.py`; `tests/test_derived_refresh_diagnostics.py` |

Cold-page preparation and Qt widget construction have separate owners. Follow
the page's preparation function and shell delivery before changing startup.
Derived refresh rebuilds caches; it does not authorize Metadata import, AI
execution, or edits to portable Image Knowledge. For per-image editing, follow
the shared editor in [Knowledge and review](knowledge.md).

## Global saved-data history foundations

| Concern | Entry points and ownership | Direct checks to inspect |
| --- | --- | --- |
| Retained global-history reads and current saved Off admission | `core/structured_history_configuration.py::StructuredHistoryConfigurationService` separates read descriptors from write authority, caches bounded replay progress, and holds the settings writer through admitted Off Collection updates | `tests/test_collection_history_browser.py`; `tests/test_structured_history_workflow.py` |
| Explicit global-data enrollment | `core/structured_history_configuration.py::StructuredHistoryConfigurationService`; `qt_app/structured_history_locations.py::StructuredHistoryLocationsEditor`; `core/folder_locations.py::save_structured_history_folders` keep profile/domain authority separate from image history, with default Off and retained-store protection | `tests/test_structured_history_configuration.py`; `tests/test_structured_history_locations_ui.py`; `tools/folder_locations_visual.py` |


Report/privacy reading and local result:
`qt_app/bug_report_dialog.py::_FeedbackReadingDialog` owns shared reading/worker
completion guards;`qt_app/bug_report_dialog.py::_publish_reviewed_report` coordinates
canonical report/ZIP writers while retaining known publication. Report form,
privacy and Archive opt in;Archive also preserves stock FeedbackEnabledDialog
dispatch. `qt_app/bug_report_dialog.py::FeedbackArchiveDialog._load_reports` owns
deferred metadata work;`qt_app/bug_report_dialog.py::_record_archive_exports`
records optional history after acknowledged export. Exact Help/context reuse
shared readers;checks:`tests/test_learning_feedback_report_ui.py` and
`tests/test_learning_feedback_archive_ui.py`.


Bulk feedback destination preservation:
`core/bug_report.py::export_feedback_archive` refuses selected-report-contained
and existing destinations before loader/writer effects;generic ZIP writing and
tracking remain separate. Checks:`tests/test_feedback_archive_destination.py`.


Installed AI component-management reading:
`qt_app/capability_manager_dialog.py::CapabilityManagerDialog` owns exact Help,
read-before-action/Feedback guards and physical fake-check-qualified delivery;
`qt_app/capability_manager_dialog.py::CapabilityManagerDialog._poll_runtime_check`
retains custody until callable return. Existing DependencyDialog confirms and
dispatches effects separately. Checks:`tests/test_learning_component_management_ui.py`;
contract:`docs/LEARNING_COMPONENT_MANAGEMENT_PLAN.md`. Actual native check and
dirty parent/service/worker source are not qualified by the generated handoff.


Command discovery reading:
`qt_app/command_bar.py::CommandSearchDialog._settle_reading` guards activation
and completion;accepted closure precedes one existing deferred invoke.
`qt_app/command_bar.py::UiCommand.invoke` retains the fresh authority gate;
`qt_app/command_bar.py::DialogCommandController` retains dialog-local reveal.
Checks:`tests/test_learning_command_search_ui.py` and `tests/test_command_bar.py`;
contract:`docs/LEARNING_COMMAND_SEARCH_PLAN.md`. Generated commands/fake callbacks
do not qualify actual shell/page/native commands or package acceptance.

Shared selection indicator source presentation:
`qt_app/theme.py::build_stylesheet` uses embedded glyphs from
`qt_app/indicator_resources.py`; `tools/generate_indicator_resources.py::main`
rebuilds them with installed Qt rcc.
`tests/test_shared_indicator_contrast_ui.py` and
`docs/SHARED_INDICATOR_CONTRAST.md` retain palette/state and generated Archive
keyboard/saved-scope evidence; system-native and release gates remain separate.

Final Close drain custody:
`qt_app/main_window.py::TagManagerWindow.closeEvent` refuses the final incomplete
Boolean drain before owner cleanup. `tests/test_global_close_drain_custody.py`
extracts this exact method onto inert/generated hosts;
`docs/REFINEMENT_GLOBAL_CLOSE_CUSTODY.md` preserves actual/native limits.
