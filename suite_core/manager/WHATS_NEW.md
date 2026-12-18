# Suite Manager a.0.10.3 — 2026-12-18

- Fixed a failure to prepare an installed component when Windows staging paths grew too long. Paths built from the operation and entry ids could exceed the 260-character limit, stopping preparation with a file-not-found error and leaving the originals in place. Staging, publication and cleanup now use extended-length paths on Windows; every check still runs on the normal path and short paths behave as before.
- Candidate: distribution build, signing and installed qualification are tracked separately.

# Suite Manager a.0.10.2 — 2026-12-08

- Agents can act on the suite without the Manager window. A command surface lists available component releases, installs or updates a component through the same signature and staging checks the Manager uses, starts and stops module jobs, and reports installed versions and available updates. Every result is structured, and a refusal states its reason.
- Fixed release discovery when the public feed has grown large. Previously the release list could exceed the size the app accepts, so no offers appeared at all.
- An installed app stays verified after its AI runtime is set up. Previously the runtime was written inside the app's own files, which made the app fail its integrity check and disappear from Applications.
- Candidate: distribution build, signing and installed qualification are tracked separately.

# Suite Manager a.0.10.0 — 2026-11-22

- Accept a saved Train draft from the Manager window. Manager verifies the saved draft identity and opens Train's saved-draft review through the existing authenticated workflow route. Train's own catalog resolves the draft; only its identity crosses the boundary.
- Generate behavior and the guarded replacement entry are unchanged. Compatibility checks for saved workflow selections still run before health, and an unreadable or out-of-range selection still leaves recovery to the launcher.
- Source checkpoint only: distribution build, signing and installed qualification are tracked separately.

# Suite Manager a.0.9.0 — 2026-11-20

- Connect an external assistant from Settings → Shared software. Copy a read-only PowerShell check or a connection recipe for Codex or Hermes.
- Discover installed CollectiGen apps and look up their workflow guides through the new CLI or MCP connection.
- Review the help context before sending a question to a selected vLLM server. Offline guides remain available.

# Suite Manager a.0.8.2 — 2026-11-20

- Fixed a startup crash in the updated Manager that could leave the launcher waiting behind an error window.
- Dashboard links directly to available Manager updates. Settings has a dedicated Updates page. Confirm once to download, verify, install and reopen Manager.
- The launcher shows activity and elapsed time after Manager closes. If the installer takes longer to exit, the launcher keeps checking the same installation. Update failures show update-specific diagnostics.
- Restored the CollectiGen icon for the Windows launcher and Manager.

For this version, extract the complete Windows ZIP into a new writable folder and open **CollectiGen.exe**. The ZIP includes launcher 0.1.2.

# Suite Manager a.0.8.1 — 2026-11-20

- Dashboard shows current module activity and links verified update notices to the matching review.
- Applications lists Generate, Train, Media Organizer and Tag Encyclopedia in one place. Get, Install, Open and Update reflect each app's state.
- Shared software and Ollama are in Settings. Work stays inside each app.

This Manager update starts from Suite 0.8.0-alpha.1 with launcher 0.1.1. Review the update in Settings. Keep the original installation and Data backup until the updated Manager opens.

# Suite Manager a.0.8.0 — 2026-11-17

- Applications manages and opens independently versioned Generate and Train modules. Manager focuses on installation, updates, connections, shared settings and resources.
- Existing workflow drafts, model identities, run records and recovery stay in their canonical workspace. Reviewed model choices continue into a separate saved Generate draft.
- Shared model/settings edits wait while a workflow is open. Its original work and process must close safely before management resumes.
- Fixes a spurious connection error during workflow shutdown, including after cancelled preparation. Original process cleanup still completes before installation health can be confirmed.

- First-time workflow setup names the installation action shown in Applications.

Start with the complete Suite 0.8.0-alpha.1 Windows ZIP, which includes launcher
0.1.1. Extract it into a new, short writable folder, keep the folder together and
open CollectiGen.exe. An update of Manager alone does not replace an older
launcher. Close the existing Suite first, back up its Data folder and retain the
verified prior package before moving saved work. Keep an interrupted update or
recovery folder intact.

In Applications, install and open Generate or Train a.0.1.0 for that workflow.
Compatible backend resources are still required. The synthetic workflow checks
cover saved requests, preparation, cancellation, normal Close and scoped recovery;
they do not establish real model execution, training quality, video generation or
hardware compatibility. Each distribution's validation record states its exact
tested scope and remaining limitations. Installation, updates and restarts remain
explicit choices.

# Suite Manager a.0.7.11 — 2026-11-14

- Restores the existing Anima worker program and a required Training execution/readiness source file in Manager packages. These files were referenced by the reviewed Training services but omitted from the frozen export.
- Preserves existing model/runtime qualification, selected-resource, preparation, cancellation and recovery checks. This packaging fix does not change the trainer or start a model/training run.

Use Manager's reviewed update when offered. The existing automatic-upgrade floor remains a.0.7.9. Older launchers require the complete Windows ZIP; an update of Manager alone keeps the installed launcher.

No Reader/C3A, real-library, model or trainer execution is included in this packaging qualification.

# Suite Manager a.0.7.10 — 2026-11-14

- Speeds up Organizer installation, opening and status checks by avoiding repeated reads of the same running executables.
- Retains signed package verification, cancellation, saved connections and normal recovery.

Use the full Windows ZIP once to receive the updated launcher as well as Manager.
Close Manager first and keep your existing Data folder and verified prior copy.
Do not replace a folder while an update or recovery operation is active.

Candidate: final source/native/package checks and signed publication are tracked
separately. No Reader/C3A, real-library, model or trainer execution is included.

# Suite Manager a.0.7.9 - 2026-11-14

- Fixes a Windows error that could stop a Manager update before the updated app opened.
- Keeps the verified prior Manager and its saved settings available through Repair if an update cannot start.

Updating from a.0.7.8 or earlier: use the full Windows ZIP so the launcher is updated too. Close Manager first, back up the current Suite folder, and keep your Data folder. If an update is already stopped in recovery, keep that folder intact and extract the new ZIP into a separate folder. Component-only updates retain the older launcher.

Module downloads and updates remain available through Suite Manager.

# What's New - a.0.7.8 (embedded 0.7.8-alpha.1) - 2026-11-14

- Training restores the original trainer software lifecycle: reviewed managed installation, existing software verification, offline import/export, repair, activation and rollback. Setup uses Manager-local stock queue, generations, health and recovery services; training still needs its own review.
- Saved Setup Operations reconnects retained work or prepares an explicit retry review. Opening Setup starts no downloads or recovery work; Cancel targets only the selected original operation.
- Closing a setup review can leave confirmed work in the same Manager queue. Manager Close cancels and waits for that queue and retained native owners. Local resource choices are saved only after verified existing software or explicit activation.

Candidate implementation; final checks and signed package delivery remain pending. No model, trainer, Reader/C3A or real-library trial was run during implementation.

# What's New - a.0.7.7 (embedded 0.7.7-alpha.1) - 2026-11-14

- Local Description Settings can save your choices and open Manager caption component setup. Check readiness, then explicitly review component installation or the selected model download. Opening the review starts no download or image analysis.
- Image-derived Setup suggestions use the original JoyCaption/Florence service in Manager's admitted Python worker. The caption store is separate from Video and Organizer; saved model choices, purpose prompts, source checks and reviewable uncertain proposals remain with the original workflow.
- Caption setup and analysis retain their contained process and download descendants through Cancel/Close. The package includes the already pinned pip wheel required by worker setup; no new updater or module is introduced.

Candidate implementation: final source/package validation and delivery are recorded separately. No model/trainer, Reader/C3A or real-library execution is authorized by opening these tools.

# What's New - a.0.7.6 (embedded 0.7.6-alpha.1) - 2026-11-13

- Use Organizer Prompt Catalog in Generate to import reusable Tag names, aliases and Character/Outfit prompt choices exported by Organizer a.0.5.6. Search Tags on Request or browse associated, other and generic Outfits in Advanced; saving a draft retains those choices.
- Create Generation Setup offers manual authoring or one selected image. Review saved text and recorded settings before choosing what to keep; choosing an image starts no analysis.
- Local description settings return to the same unfinished image setup with its name and edits retained. A compatible local caption runtime and model are still required for optional image suggestions; saved text and manual authoring remain available.
- The selected-image reference uses the shared unknown-rating blur and temporary Reveal/Hide controls.

Signed component discovery, explicit installation confirmation and existing recovery remain unchanged. No model or trainer runs automatically.

# What's New - a.0.7.5 (embedded 0.7.5-alpha.1) - 2026-11-13

- Settings can save your theme, color-blind status colors and tooltips, apply them now and remember them at the next launch. Other modules keep their own preferences.
- The original launcher can retry an interrupted startup-record write for the same paused updated Manager. Existing prior-version repair remains available after a failed startup.
- Current build identifies the bundled Python/Qt runtime and package version. Windows executable signing remains separate from verified release metadata.

# What's New - a.0.7.4 (embedded 0.7.4-alpha.1) - 2026-11-13

- Applications discovers newer signed Reader and Media Organizer releases from GitHub without requiring a new Manager build for each module update. Review the selected version and confirm installation.
- Publisher signatures, compatible upgrade paths, exact review revalidation and existing installation/recovery ownership remain in effect.

# What's New - a.0.7.3 (embedded 0.7.3-alpha.1) - 2026-11-13

- Closing Manager can cancel Organizer app-status verification while retaining its original worker. If health publication has started, the existing transaction and readback finish before closing.
- Applications offers signed Media Organizer a.0.5.4, including native Copy and recovery to reused paths. Review and confirm the offered update.
- Generate and Training remain available. Full suite parity and actual failed-update rollback remain incomplete.

# What's New - a.0.7.2 (embedded 0.7.2-alpha.1) - 2026-11-13

- Applications now offers signed Media Organizer a.0.5.3, which retains Copy Undo after the first automatic saved-data initialization of a Manager result. Review and confirm the update before installing it.
- The installed-Organizer startup fix and existing Generate and Training workspaces remain included. Full suite parity and actual failed-update rollback remain incomplete.

# What's New - a.0.7.1 (embedded 0.7.1-alpha.1) - 2026-11-13

- Opening an installed Media Organizer now allows its signed-package review to finish before the startup reply expires. The same startup request and recovery controls remain in use.
- Existing Generate and Training workspaces and confirmed Reader/Organizer installation remain available. Full all-in-one parity and actual failed-update rollback remain incomplete.

# What's New - a.0.7.0 (embedded 0.7.0-alpha.1) - 2026-11-13

- Training can find interrupted packages by their intended save location and package name. Choose Review Interrupted Training Package, then Choose Package Location. Browse Exact Receipt remains available for advanced selection.
- Searches show activity and elapsed time with Cancel Safely. Close or an ended session cannot reopen a late review. The existing receipt review changes no package files; recovery writes stay with the original package workspace.
- Applications continues to offer signed Reader a.0.3.1 and Organizer a.0.5.2. Automatic Manager updates support a.0.6.7 and newer;older launchers need the full ZIP in a fresh folder. Full all-in-one parity and actual failed-update rollback remain incomplete.

# What's New - a.0.6.10 (embedded 0.6.10-alpha.1) - 2026-11-13

- Applications offers signed Media Organizer a.0.5.2 through the existing confirmed installer. It includes copy-only Manager result previews, explicit Retry after busy file work, and clearer copied-family Undo through Recycle.
- Existing Reader installation, Generate/Training workspaces and the Manager update route from a.0.6.7 remain available. Older launchers need the full ZIP in a fresh folder. Full suite parity and actual failed-update rollback remain incomplete.

# What's New - a.0.6.9 (embedded 0.6.9-alpha.1) - 2026-11-13

- Training Package Review now shows the target model, included and excluded image counts, training/validation/holdout split, and the available next preparation action.
- The review distinguishes verified package files from unchecked trainer and model readiness. Return and recovery guidance now name the Training workspace.
- Uses the existing Manager update route from a.0.6.7 and newer. Full suite parity and actual failed-update rollback remain unqualified.

# What's New - a.0.6.8 (embedded 0.6.8-alpha.1) - 2026-11-13

- Saved Training and SDXL-preparation history controls use Manager's existing compact button sizing so Refresh, Forget and recovery captions fit the host fonts.
- Saved-list transactions and retained review/output files stay with their existing owners. The published a.0.6.7 list actions already passed isolated recovery, Forget and saved-state reopening.
- Older launchers a.0.6.6 and earlier still need the fresh full ZIP. In-place update and rollback qualification from the fixed a.0.6.7 baseline remains open until its actual checks finish.

# What's New - a.0.6.7 (embedded 0.6.7-alpha.1) - 2026-11-13

- Manager update admission checks SDK files at the locations used by the stock installer, while retaining every signed application-file check.
- If the installed update is rejected before Manager starts, the original launcher can offer Repair to prior Manager after confirming its processes closed.
- Older Suite Manager launchers need the fresh full ZIP to receive these launcher fixes. Full all-in-one parity and actual installed-update/rollback qualification remain open until their checks finish.

# What's New - a.0.6.6 (embedded 0.6.6-alpha.1) - 2026-11-13

- Manage Manager-owned Training history with Forget From This List and Recover Saved List. Forget preserves run files; list recovery retains the original guarded transaction.

# What's New - a.0.6.5 (embedded 0.6.5-alpha.1) - 2026-11-12

- Plan a Remix and Plan Remix from Verified Result open separate image drafts while retaining existing image/video work. Source-change checks and cancellation still apply.

# What's New - a.0.6.4 (embedded 0.6.4-alpha.1) - 2026-11-12

- The default Organizer installer offer targets signed a.0.5.1, including changed-result recovery guidance.

- Generate and Manager update actions wrap to fit the available window width.
- Tab leaves the read-only update notes for the next action.
- Original draft, confirmation, update and recovery handlers are retained.

# What's New - a.0.6.3 (embedded 0.6.3-alpha.1) - 2026-11-12

- Restored contextual Generate and Training Help through the Help ribbon and F1.
- Explain data preparation in Organizer and execution/review in Manager while retaining open work.

# What's New - a.0.6.2 (embedded 0.6.2-alpha.1) - 2026-11-12

- Fixed Apply giving up before the launcher finished checking a signed update.
  Manager waits for the original reply without submitting the update twice.
- Apply shows that the staged update is being checked before Manager closes.
  Nothing is replaced until the original launcher accepts the operation.

# What's New - a.0.6.1 (embedded 0.6.1-alpha.1) - 2026-11-12

- Use Saved Setup opens a separate image draft while retaining your current
  image and video drafts. You no longer need to close another image first.
- Choosing a setup still requires explicit review and Apply. Cancelling the
  picker or review preserves existing work; changed setups require a fresh review.

Unpublished package candidate. The correction passed focused offscreen source
checks; signed package delivery and successor update/recovery remain pending.
This does not qualify model execution, older portable migration or full suite parity.

# What's New - a.0.6.0 (embedded 0.6.0-alpha.1) - 2026-11-11

- Opening Organizer keeps Manager's bundled DLL paths out of the child
  environment so Organizer can initialize its own packaged Qt runtime.
- Dashboard refreshes the generator card when startup finishes and points to
  Organizer installation instead of calling the published app in development.
- Manager startup accepts normal Windows casing for CollectiGen.exe and its
  folder, keeping the canonical entry binding; renamed entries remain refused.
- Training preparation can receive the signed packaged worker through the
  original Manager session; trainer launch remains a separate user action.
- Dataset status stays owned by its page during first startup, so background
  status feedback cannot leave a separate window alive after Close.
- Applications offers signed Media Organizer a.0.5.0 through the existing
  download, review and confirmed-install workflow.
- Training packages retain the saved caption-assessment context. Current plans
  and legacy plans remain readable without dropping their source identity.
- Training lists open run, setup and comparison reviews. Return to the selected
  original review without creating another review or restarting its work.
- Generate keeps multiple image and video drafts in the original workspace
  switcher. New plans and model-guided requests preserve open drafts; Close
  consults every retained request before releasing its original jobs.
- Generate and Training now have dedicated sidebar workspaces. Their existing
  dialogs, saved work and controllers are retained; comparisons return to Training.
- Training plans retain reviewed relationship constraints when the optional legacy conflicts file is absent; rebuild older saved plans to refresh their caption context.

- Caption checks accept Organizer defaults without optional rule files, retain typed relationship constraints and detect rule-file changes during review.

- Saved Training drafts retain the context reference needed for caption comparison in Manager; older drafts remain readable.

- Generate planning from a registered LoRA keeps its exact LoRA role in the new
  draft; it no longer treats that selection as a checkpoint. Checkpoint choice
  and generator readiness remain separate.
- Applications opens the original local Models workspace for registration, notes,
  storage and model-guided planning. Reviewed guidance opens a new Generate draft;
  a busy or changed review can return to Models.
- Training History can import an unlisted saved Validation review, recheck its
  retained measurement and add it to History without starting a new evaluation.
- Verified Results keeps image/receipt actions above the preview and explains
  the result review. Updated Organizer accepts its receipt through normal Ingest
  copy review, preserving the source and generation lineage.
- Dashboard shows saved local-generator status and routes to Setup, image
  drafts or generation work without contacting or starting SwarmUI.
- Generator Setup now includes the original connect/install, run/status,
  models/import and maintenance sections. Setup uses Manager's model registry,
  preferences and presets, and Return keeps the same generation draft.
  Generate accepts both checked existing and managed local installations.
- Training comparisons can open their saved batch in Generate's normal queue.
  Review the candidates and explicitly Start through the checked local generator.
  Open drafts are preserved and every queued image rechecks the connection.
  Reviewing a single image also keeps Return to Training Comparison available;
  closing Generate restores the saved comparison.
  Registered Training results and evaluation checkpoints keep their exact run
  and LoRA when opening a comparison, with return to Manager Applications.
- Held-out Validation can verify an anchored Training result after application
  code updates, using its saved result receipt and current output files.
- Saved held-out Validation opens its chart and per-image measurements from
  Training History. New Validation reviews use the current Training workspace.
- Training Experiments keeps run names, notes and favorites, compares retained
  runs, and clones a run into a new draft. Export the draft for editing through
  Organizer's Dataset Plans workflow; the updated Organizer package is required.
- Find and review the published Reader and Organizer packages from Manager,
  then confirm installation in the component workspace.
- Use the Tag Database workspace to review available content, preview changes
  and apply them while preserving local corrections.
- Prepare SDXL Training, run the reviewed local trainer and register the finished
  LoRA. Reopen saved Training runs from History to review results and recovery.
- Save and reopen Generate work, reconnect generation backends, and review
  retained queue results and interrupted-work recovery.

This is an unpublished alpha package candidate. It is not full all-in-one parity.
The first managed baseline uses a new writable installation; migration from the
older portable Manager and installed self-update remain separately qualified.

# What's New - a.0.5.1 (embedded 0.5.1-alpha.1) - 2026-10-18

- Dashboard now lists Tag Encyclopedia Reader, with a pointer to Applications.
- The Reader card says Find reader before checking for a release, then Install when a release is available. Downloading app files still requires installation confirmation.

This Windows x64 portable Alpha supports fresh installations with Reader a.0.3.1 only. Legacy Reader upgrade and rollback through Manager are excluded. Organizer downloads and Manager self-update remain unavailable. Keep backups; extract into a new writable folder. The executable is not Authenticode-signed.

# What's New - a.0.5.0 (embedded 0.5.0-alpha.1) - 2026-10-14

- Review an explicitly configured Reader or Organizer release before installing or updating it. The version, verified notes and confirmation stay together.
- Pending setup, opening, update, restoration and Close show their phase, activity and elapsed time. Use Cancel where it is available; Close waits for work to settle safely. Optional Details retain the original connection and recovery reasons.
- Open Reader and Organizer deliberately, then close their windows normally to finish setup. Recovery retains the selected catalog and protected settings.
- Connect a Tag Database and preview changes before applying supported content updates. Local corrections remain protected; unsupported or stale inputs stop for review.
- Help and release history use the same current version labels as the application.

Alpha evaluation software for Windows 11 x64 portable use. Component downloads
require an explicitly configured verified release feed. Manager self-update is
unavailable. Keep backups and use test copies when evaluating catalog changes.
The Windows executable is not Authenticode-signed and has no installer.

# What's New - a.0.4.1 (embedded 0.4.1-alpha.1) - 2026-10-12

- Fixed a startup error in the previous alpha candidate that could prevent Manager from opening.

This unsigned correction has not established the full reader workflow or clean-machine compatibility. The default package continues to connect existing approved reader packages. Automatic Encyclopedia acquisition and native updates remain unavailable. Preserve earlier copies and recovery records.

# What's New - a.0.4.0 (embedded 0.4.0-alpha.1) - 2026-10-12

- Applications search and status filters now include Tag Encyclopedia. Its card shows the next supported action, with connection and release tools under Options.
- Dependencies shows supplied status and blockers, with links to the existing setup or recovery workspace. Returning from that workspace lets you review its status again.
- Fixed first-party release discovery rejecting valid GitHub download links.

The default launch connects existing approved reader packages. Automatic acquisition requires a separately admitted original-root profile and remains unavailable by default. Saved reader changes may require a Manager restart before Launch. Native installation, ordinary launch/close, updates and clean-machine compatibility remain separately qualified.

# What's New - a.0.3.2 (embedded 0.3.2-alpha.1) - 2026-10-11

- Fixed a reader setup settings mismatch that could prevent saving an Encyclopedia connection in portable Manager. Saved connections use the companion settings file while preserving the original startup configuration.

Connect an already installed Encyclopedia from Applications, save it, then restart Manager before Launch. Automatic reader download/install and native application updates remain unavailable. This unsigned local candidate has not established clean-machine compatibility.

# What's New - a.0.3.1 (embedded 0.3.1-alpha.1) - 2026-10-11

- After saving a new Encyclopedia selection, Manager clearly asks you to restart before launching it. Launch stays unavailable until that exact reader is admitted at startup.
- Switching to another reader, including a changed package in the same folder, keeps the restart guidance visible. Reopening the saved connection after restart restores Launch for the admitted reader.

This unsigned local candidate connects already installed readers. Automatic Encyclopedia download/install remains unavailable; native application updates, public release and clean-machine compatibility remain separately qualified.

# What's New - a.0.3.0 (embedded 0.3.0-alpha.1) - 2026-10-11

- Applications > Encyclopedia lets you connect an already installed standalone reader. Review its folder, save the connection, then restart Manager to launch that selected reader.
- Open saved connection restores your selection. Manager keeps reader work supervised while closing; Cancel Close returns to the same window.
- Databases continues to offer separate connection review, content preview, Apply, recovery and Reload for an enrolled Tag catalog.

This unsigned local candidate does not download or install Encyclopedia automatically. Native application updates, public release and clean-machine compatibility remain separately qualified.

# What's New - a.0.2.16 (embedded 0.2.1-alpha.16) - 2026-10-11

- Databases lets you select an approved local Tag source and create a new catalog or open an enrolled catalog. Review and confirm the connection, then preview and apply the content separately.
- Reopen the saved catalog, recover an interrupted import, or reload saved changes after a snapshot refresh fails. Closing retains admitted work until it finishes.
- Capability summaries describe the selected catalog and keep unavailable behavior and its reasons visible. Connection settings remain accessible beside the selected catalog.

This is an unreleased source checkpoint. Portable startup and clean-machine behavior remain separately qualified. Native application updates and public release remain unavailable.

# What's New - a.0.2.15 (embedded 0.2.1-alpha.15) - 2026-10-10

- Direct GGUF chat now allows replies up to 512 tokens. The shorter 32-token limit belongs to explicit proof runs.
- This unsigned manual candidate uses ordinary entries and starts with empty conversations. Review the fixed installed files, Load model, then Open Chat to send your own message.

The admitted Qwen/runtime profile remains CPU only: 2 threads, 4096 context and one slot. Reply limits are not adjustable here. Synthetic streaming checks passed at 512 tokens; real-model 512-token behavior, ordinary manual startup/navigation/Close, GPU operation and clean-machine compatibility remain unverified. The earlier exact-profile native lifecycle proof used 32 tokens. Native updates and public release remain unavailable.

# What's New - a.0.2.14 (embedded 0.2.1-alpha.14) - 2026-10-10

- Standalone Manager entry offers an existing GGUF file directly, with a separately selected installed llama-server. No model copy, Ollama import or download.
- Review checks the selected files and server version. Load uses a bounded CPU-only plan; Chat and Stop keep the original process owned through completion.

The selected Qwen GGUF completed a bounded CPU-only frozen Manager load, reply, reload and owned shutdown through the normal root with the retained llama-server runtime. An admitted direct-runtime profile fixes the reviewed files. The alpha14 manual artifact uses 2 CPU threads, 4096 context, one slot and a fixed maximum of 32 reply tokens; these limits are not adjustable there. Ordinary manual startup, navigation and Close were not accepted; exact development actors were cleaned up separately and its failed ledger was preserved. GPU operation and other models/runtimes are not qualified. Existing-backend chat source integration remains separate; native updates and public release remain unavailable.

# What's New - a.0.2.13 (embedded 0.2.1-alpha.13) - 2026-10-10

- Open Chat from Applications > Ollama after refreshing a configured backend and choosing an already loaded model.
- Replies appear as they arrive. Stop cancels this request; New Chat clears the conversation. Messages stay in memory.
- Closing Manager waits for chat work to finish safely. After an interrupted request, refresh the backend before sending again.

Source integration is under verification. Direct GGUF loading, packaged inference, native updates and public distribution remain separately qualified.

# What's New - a.0.2.12 (embedded 0.2.1-alpha.12) - 2026-10-10

- If Manager encounters a problem while approved Tag work is pending, the same window keeps its status, cancellation and recovery controls available.
- Close waits for the original Tag operation to settle; Cancel Close keeps its saved outcome and original failure available for review.

Available only with an explicitly supplied approved Tag host. The default entry has no catalog connected. Native updates and public distribution remain separately qualified.

# What's New - a.0.2.11 (embedded 0.2.1-alpha.11) - 2026-10-10

- With an explicitly connected approved Tag catalog, Databases offers preview, reviewed Apply, cancellation, recovery and saved-result reload.
- Closing waits for Tag work to finish. Cancel Close keeps its progress and recovery controls available.
- Media Organizer details show its current source version and date.

The default entry has no approved Tag catalog connected. Combining this Tag host with owned failed-entry recovery requires separate qualification. Automatic updates and public distribution remain separate.

# What's New - a.0.2.10 (embedded 0.2.1-alpha.10) - 2026-10-10

- When a local runner exits during startup, Manager keeps recovery available so Stop can finish its cleanup.
- Runner status distinguishes an exited runner awaiting cleanup from a running or fully stopped runner.
- Startup diagnostics retain the original failure to help explain an unsuccessful start.
- Repeated reviewed starts use the same retained deployment owner and separate attempt identities.
- Failed-entry recovery keeps one visible Manager surface, original controls and cleanup evidence; codes are available in Details.

Unreleased fixes for explicitly qualified local runner packages. The exact private existing-profile lifecycle acceptance passed.
New installations, model/Hermes actions, automatic updates and distribution remain separately qualified.

# What's New - a.0.2.9 (embedded 0.2.1-alpha.9) - 2026-10-09

- Starting a reviewed local Ollama runner no longer fails while Manager is finishing its startup checks.
- A running runner is shown correctly. Stop remains available, and a stopped runner can be started again.
- Closing Manager explains when the runner still needs to be stopped. Once Stop finishes, Manager closes normally without leaving its runner behind.

Available only with an explicitly configured, qualified local runner package.
New installations, model installation and Hermes actions remain unavailable until
separately qualified. Automatic updates and public distribution remain separate.

# What's New - a.0.2.8 (embedded 0.2.1-alpha.8) - 2026-10-09

- Owned Ollama starts can reuse an explicitly reviewed, verified local model cache. Unknown, incomplete or changed cache contents remain blocked.
- Cancelled or expired starts stop before launching a process.
- Stop closes the runner Manager started together with its inference processes, preserving recovery ownership and cached model files.

This is an unreleased source checkpoint. These runtime changes do not enable cached-model controls in a packaged application. Model installation and Hermes actions remain unavailable; automatic updates and distribution remain separately qualified.

# What's New - a.0.2.7 (embedded 0.2.1-alpha.7) - 2026-10-09

- With an explicitly supplied qualified Ollama package and installation permission, Applications > Model runners offers installation review, progress, Cancel and recovery.
- Review local key creation before starting the owned runner. Stop targets only the runner Manager started; external connections remain independent.
- Failed status delivery retains the runner for explicit Stop and reconciliation instead of leaving controls permanently busy. Closing waits for retained work and process ownership.

This is an unreleased source checkpoint. The default entry has no qualified package and keeps installation unavailable. Production host/package selection, packaged and real GUI qualification remain pending. Model installation and Hermes agent actions remain unavailable until separately qualified.

# What's New - a.0.2.6 (embedded 0.2.1-alpha.6) - 2026-10-09

- Find Ollama connection tools and model observations in Applications > Model runners. Servers opens the same workspace.
- The connection editor uses clear Save and Cancel actions. Saving a connection keeps metadata access separate; saved choices can be reloaded and reconciled explicitly.
- Model summaries and inventory remain readable in narrower or shorter windows, with scrolling to reach the full workspace.

This is an unreleased source checkpoint. Install new remains unavailable; packaged and real-provider qualification remain pending.

# What's New - a.0.2.5 (embedded 0.2.1-alpha.5) - 2026-10-08

- Dashboard separates applications, connections, this computer and jobs into concise summaries, with further information under Details.
- Light and dark themes keep application symbols, status badges and controls readable. Cards use more consistent spacing and action placement.
- Application descriptions wrap in narrower windows. Expanded Details stay inside their cards and scroll to the end; collapsing restores the compact layout.
- Everday is described as a dating and simulation game with AI characters in Games.
- Normal navigation keeps demo and debug controls out of the way.
- Servers opens correctly. Unavailable measurements and connections remain clearly marked.

# What's New - a.0.2.4 (embedded 0.2.1-alpha.4) - 2026-10-08

- Applications groups the existing catalog by task with a category list, while retaining search and installation-status filters.
- Application cards show declared roles. Agent and model-runner groups stay empty unless the supplied catalog identifies matching applications.
- Details links to declared related components when matching catalog information is available; compatibility and installation remain unknown.

# What's New - a.0.2.3 (embedded 0.2.1-alpha.3) - 2026-10-08

- Servers brings local computer measurements and existing backend connections into a separate section with compact cards and expandable Details.
- Dashboard summarizes observations and links to Servers. Expired or unavailable measurements remain unknown; held jobs stay visible without an invented server assignment.
- The sidebar selects sections. The command bar offers supported actions for the current section, with View, Help and command search still available.
- Connect existing Ollama opens the metadata connection editor. Saving a connection and refreshing metadata remain separate actions; this does not install Ollama.

# What's New - a.0.2.2 (embedded 0.2.1-alpha.2) - 2026-10-08

- Applications offers compact cards with readable requirements and expandable Details.
- Catalog review fits narrower windows, and Settings groups connection, model, appearance and build information.
- Local backend setup keeps deliberate Save separate from Refresh; appearance remains session-only.

This is an unreleased source candidate. Normal component installation and managed execution remain unavailable by default. Native saved-workflow, recovery and portable qualification remain pending.

# What's New - a.0.2.1 (embedded 0.2.1-alpha.1) - 2026-10-08

- Application cards are smaller and easier to scan, with category icons and Details for requirements and availability.
- Catalog review controls fit narrower windows; disconnected catalogs keep review details out of the default view.
- Settings groups backend connections, model observations, appearance and build details consistently.
- Dependencies separates build information from supplied component requirements without implying that setup actions are available.

# What's New - a.0.2.0 (embedded 0.2.0-alpha.1) - 2026-10-07

- Local Ollama setup saves connection settings explicitly and refreshes metadata only when requested. A delayed or refused refresh keeps previous dated results visible and offers retry.

No new user-visible component lifecycle capability is enabled by this source proposal. Normal component installation and managed sessions remain unavailable; their saved-workflow and safe-close recovery still need native acceptance.

# What's New - a.0.1.22 (embedded 0.1.0-alpha.22) - 2026-10-08

- No new user-visible capability in this development checkpoint. Media Organizer remains In development; application launches remain unavailable through the default Manager entry.

# What's New - a.0.1.21 (embedded 0.1.0-alpha.21) - 2026-10-07

- Expand or collapse the sidebar with one click; the View menu uses the same control.
- Applications shows Media Organizer and Everday as In development. Databases shows the default Tag Catalog. These cards stay separate from installed and downloadable components; Install explains why it is unavailable.
- Page headings and spacing are consistent, empty pages use clearer wording, and the color-blind palette shows On or Off.
- Portable build details display the packaged runtime information when valid build metadata is included.

# What's New - a.0.1.20 (embedded 0.1.0-alpha.20) - 2026-10-06


- Help offers Review diagnostics before saving an explicitly selected ZIP. No information is uploaded.
- Preview existing safe Manager diagnostics and runtime versions, choose what to include, cancel an unwanted preview, and save to a new filename. Unavailable records and save failures stay visible.
- No diagnostics are read until Preview is chosen. Startup capture stays disabled; raw application logs are excluded.

# What's New - a.0.1.19 (embedded 0.1.0-alpha.19) - 2026-10-06


- Dashboard offers Refresh local resources to read this computer's CPU, RAM and NVIDIA GPU usage. Nothing is sampled until you click Refresh.
- Measurements show their source and time; expired or unavailable values stay unknown. Cancel discards the result, and close waits for the measurement worker to finish.
- Demo remains synthetic. Existing Databases preview controls remain available.

# What's New - a.0.1.18 (embedded 0.1.0-alpha.18) - 2026-10-06


- Databases uses the same prominent heading and content spacing as Dashboard.
- With a configured preview provider, request a catalog preview, review content versions and protected edits, or discard the preview. Apply remains unavailable.

# What's New — a.0.1.17 (embedded 0.1.0-alpha.17) — 2026-10-06

- Databases uses the same prominent heading and content spacing as Dashboard.
- Request and discard background catalog previews when an approved host route is supplied. Review content versions and protected edits; Apply remains unavailable.
- Canceled Ollama refreshes no longer reappear as retained models after a later failed refresh.
- A timed-out inventory refresh can be retried explicitly. When refresh is unavailable, Settings explains how to recover.
- Settings shows installed and loaded Ollama models separately, with metadata health, observation dates and freshness.
- Current build details remain separate from release history.
