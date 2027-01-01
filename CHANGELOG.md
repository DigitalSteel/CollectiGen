# Changelog

## Unreleased

- Organizer exposes six scoped typed reproducibility actions on the versioned schema-1 assistant catalog, guide and Manager discovery: list saved generation requests, explain reproducibility for one exact request by comparing recorded model, companion, LoRA, engine, seed, settings and input reference with admitted resources (reusing GEN-05, GEN-08 and MOD-01), preview an accepted substitution as a separate variation draft, apply it on exact approval, reopen and verify lineage, and undo. Complete, missing-evidence, ambiguous and substitution-required recipes are distinguished; missing evidence is never treated as a negative match and a name or filename heuristic never substitutes for an exact admitted resource ID. Only an explicitly accepted substitution creates a separate variation draft through the approval-gated store, with scope, session, source and original request/receipt rechecks, backup, atomic write, journal and read-back; the original saved request and receipt are preserved byte-for-byte and lineage verifies after reopen. Source-synthetic qualification only: no signing, install, publication, real library, model weights, pixels or job submission.

- Organizer exposes four typed readiness actions and five typed checkpoint-comparison actions on the versioned schema-1 assistant catalog, guide and Manager discovery. Readiness review reports subject, caption, coverage, variation and split-leakage evidence for one exact saved synthetic collection version and its goal, backed by the real core training-dataset analysis service: representative identities, uncertainty, suggested membership edits and an explicit route back to collection curation, with zero writes. Duplicate-heavy and imbalanced sets are flagged; fit sets read back as ready. Checkpoint comparison lists registered checkpoint identities and names the qualified local unsigned TRN-08 candidate (landing t_ba76b631 blocked) as a dependency instead of fabricating samples; it abstains on absent comparison, provenance mismatch, different held-out grid, settings mismatch, ties and absent samples, and explains identity, flexibility and recorded differences without a model-quality score. On exact approval only, one user-selected checkpoint is carried into one reviewable Generate draft through the approval-gated store, with backup, atomic write, journal, read-back and once-only reuse; changed checkpoints and changed results never overwrite a prior draft. Source-synthetic qualification only: no real samples, pixels, model, adapter, install, signing, package build, public push, job start or publication claim.

- Organizer exposes six scoped typed Train draft-preparation actions on the versioned schema-1 assistant catalog, guide and Manager discovery: list explicitly selectable synthetic collection versions, preview the exact scope, destination, prerequisites and effects of a handoff, open one reviewable Train draft on exact approval, verify the draft fingerprint and preserved source, cancel before approval, and reopen the canonical draft owner. Preview and every read are zero-write with no draft before approval; apply rechecks approval, scope, session, source, collection version and Train availability, opens the draft at most once and reuses it on a repeated approval. Missing Train holds with a route to Manager setup; install and job start stay separate user decisions. Source-synthetic qualification only: no signing, install, publish, real library, model or job start.

- Organizer exposes six scoped typed collection-curation actions on the versioned schema-1 assistant catalog, guide and Manager discovery: restate inclusion, exclusion and optional diversity/balance criteria from a natural-language goal, page bounded candidate IDs from an authorized synthetic library using tags, descriptions, provenance and permitted metadata, explain each inclusion or uncertain match, and preview the membership diff for a new or named collection. Missing evidence is an uncertain match, never a negative match; pixels are inspected only with explicit operator permission. The preview preserves unrelated and manually retained members and flags duplicates, coverage gaps and conflicting evidence. On explicit approval only the membership field is written through the ASSIST-05 approval-gated store, with a fresh source-library and named-collection version recheck immediately before commit and stale, scope, session, partial-failure and undo guards. Zero writes before approval; no vLLM prerequisite, and missing Train routes to Manager setup. Source-synthetic prototype; no real library, image pixels, model, adapter, signing, install or public release.

- Organizer exposes six scoped typed generation-outcome actions on the versioned schema-1 assistant catalog, guide and Manager discovery: list recorded results with saved requests, show exact request/result evidence, record a reviewed outcome (useful, failed or mixed) with optional structured reasons, apply the approved diff, reopen and undo. An agent can show the exact saved request and generated result identities and, on explicit approval, store one observed-generation-utility learning linked to the exact model name and hash, resource id and hash, adapter and version, prompt digest, settings digest and output identity, with sample size, uncertainty, version/freshness and a knowledge-boundary record. The learning is kept separate from reviewed tag definitions, Image Knowledge, training utility and community usage; no universal 'good tag' score is ever written to System Knowledge. Evidence reads and proposals are zero-write; the only write is the exact approved outcome-learning field through the ASSIST-05 approval-gated store, with stale, scope, session, partial-failure and undo guards. Local Only and unclassified results are never read. Source-synthetic prototype built on the Dev line because the GEN-07 Generate landing (t_64632e39) remains blocked on a published preimage and an admitted host; installed/native/package qualification remains open.

- Organizer exposes five scoped typed setup actions on the versioned schema-1 assistant catalog, guide and Manager discovery: list canonical Character/Outfit owners, propose a setup from reviewed evidence, apply the approved diff through the ASSIST-05 approval-gated store, reopen and undo. Proposals separate identity traits, Outfit items, description excerpts and optional scene/pose/style; they show supporting-image counts beside an owner-scoped eligible denominator, gaps and conflicting variants, with editable selections and zero writes. Generated pixels/prompts, popularity, stale or unreviewed rows, Local Only libraries and unattributed image-wide co-occurrence never become confirmed Image Knowledge. An exact approval token binds the diff to the user-selected scope; the existing Organizer transaction, stale guard, backup, atomic write and read-back are reused. Source-synthetic prototype; installed/native/package qualification remains open.

- Organizer exposes five scoped typed Ingest-review actions through the versioned schema-1 assistant catalog, guide and Manager discovery: list incomplete IDs, read evidence-backed proposals, propose corrections, apply approved changes, reopen and undo. Tag and description are judged separately; proposals write nothing. Writes require an exact token bound to the diff and the user-selected library, cohort, destination and approval session, with stale, expired-session, scope-mismatch and partial-failure refusals. Source-synthetic prototype evidence; no vLLM prerequisite, Local Only excluded, installed/package qualification remains open. The schema-1 action ID grammar now admits underscores in non-leading segments so the prototype's typed tool IDs publish unchanged; all prior IDs remain valid.

- Generate uses a scrollable layout for Video drafts in compact windows. Opening or reopening a draft focuses Prompt, with Save Draft and Close Workspace in the footer.

- Add a source-only Krea 2 package compatibility report with fresh verification, exact caption/role evidence and explicit unresolved setting/resource/recovery requirements. No connected UI, trainer, executable export, version or delivered application update. Fifteen generated core cases pass; actual host/package qualification remains open.

- Private roadmap lookup, archive validation and reference discovery preserve existing hierarchical IDs such as LRN-01G48B-F1, with exact child lookup and unchanged history safeguards.

- Shorten the private task brief to its existing 4 KiB context budget while retaining every field and authority, verification, UI, recovery and handoff duty. No product build or version change.

- Private roadmap tooling now applies the existing line budget to the planning preface, with an explicit omission notice and full-context readback. No application build or version change.

- Organizer 0.4.23 keeps Archive ZIP/history work responsive with retained write-entry and result custody. Close cannot discard accepted work; verified ZIP and optional history warnings remain separate, while unconfirmed creation never replays automatically. Generated component and signed package delivery qualify this bounded outcome; full ordinary/private/native/novice acceptance remains open.

- Organizer 0.4.22 loads saved Archive report metadata through existing read-only tasks with visible activity,explicit retry and current-result gating. Generated ownership/metadata/UI and signed delivery qualify this bounded outcome;async writes,full ordinary/actual/native/novice acceptance remain open.

- Organizer 0.4.21 preserves existing verified Archive completion when optional history recording raises an ordinary exception,with separate affected-report warnings and no re-export. Generated result/immutable evidence and signed delivery qualify this guard;full B1/actual/native/novice acceptance stays open.

- Organizer 0.4.20 makes Report Review and Privacy notices truthful before and after Save. Generated legacy evidence remains byte-exact/readable;new reviewed hashes,save/archive/tamper/dedup and component UI checks qualify the signed update. Broader actual-data/native/novice acceptance stays open.

- Organizer 0.4.19 preserves original report evidence by refusing selected-contained and existing bulk archive destinations before writing. Signed delivery: REL-02P1I1. Native aliases/races/concurrent no-clobber and actual-data/UI/novice criteria remain open.

- Organizer0.4.18 refuses Copy Report and Save Reviewed Report when current privacy validation fails, preserving correction/retry. Signed delivery is recorded under REL-02P1H1;real data/clipboard/writer/native/novice remain unqualified.

- Organizer 0.4.17 ships the original-owner relationship caller fence: stale completion callbacks stop after Knowledge source replacement. Exact signed package and GitHub/README delivery are recorded under REL-02P1F1; actual transaction/native/novice qualification remains open.

- Reconcile private Tag-removal completed rows with the fix already delivered in Organizer 0.4.16: show saved results before returning to the original owner, preserving Learning and recovery. No additional binary/version is created for source parity.

- Keep relationship-dialog completion bound to its original Knowledge stores and context; stop stale refresh/navigation after source replacement. Caller source is component-qualified; actual/native acceptance remains open.

- Add read-only Merge input inspection from Training, with cancellable file checks, exact identities and explicit holds for unqualified production operations. Originals remain unchanged.


- Hold disconnected Merge inputs with machine-local paths in metadata before creating portable output; preserve originals and portable unknown metadata. Production family operations remain unqualified.

- Private promotion now records verified participant/publication phases and holds fresh proposals on unresolved terminal evidence. Completion follows durable manifest/receipt read-back; exact post-write errors do not replay writes. Legacy receipts remain unmodified.

- Preserve final Close callbacks and queued actions when background shutdown is incomplete; refuse before cleanup and allow a deliberate retry after drain. Caller source is qualified; actual native shutdown acceptance remains open.

- Give checkbox, radio and report-list indicators explicit checked, partial, focused and disabled presentation in light, dark and midnight themes. Preserve system-native styling, existing labels and exact report selection/export scope.

- Explain before Create that reusable Tag knowledge saves independently and adding the Tag to an image requires a separate image Save. Reuse the fixed Tag authority summary without changing creation or image-save behavior.

- Keep independently saved Tag appearance, Character Knowledge and Allowed Details outcomes visible after discarding an ordinary Tag draft. Save Tag remains reachable but secondary on independent tasks; known completion states that image edits save separately.

- Ignore stale Tag example-query errors after the selected Tag changes or disappears, matching the existing success guard. Generated-data checks qualify cached examples and guarded proposal-review handoffs; actual proposal application and Metadata writes remain separate.

- Make Tag Details provenance source summaries explicitly plain text, matching their read-only details viewer. Four first-run parent checks and four reviewed frames preserve raw records and independent drafts; no library access or data-write behavior changes.

- Synchronize the existing Tag Details Help and offline guide with independent appearance/policy saves and uncertain outcomes. Topic revision3/cohort104; four first-run source checks and sixteen reviewed frames, with no new topic or execution authority.

- Guard independent chip-appearance saves and Manage Shared Colors with the stock reading/source checks. Retain separate profile autosave, verified readback and Tag/image drafts;12source cases pass with9reviewed captures. Native/package/novice and actual recovery remain separate.

- Resolve F11 source-test modal reentry: check queued matching destinations after Tag Details returns, scope the watchdog to the modal, and reject post-completion event pumping. Ten source cases pass; original application behavior and native/destination qualification limits remain unchanged.

- Qualify independent Allowed Details family/value and compatibility-batch source saves over synthetic stores. Ten exception-gated cases verify publication, readback and Tag-draft separation; broader workspace/native/novice acceptance remains open.

- Approved optional Character Other Names no longer cancel solely because Qt reorders unchanged child widgets. Tag Details still refuses changed decisions or source ownership. Source create/link/alias/readback checks pass; full native/novice acceptance remains open.

- Qualify the original independent Character Source, Character and Outfit save workflow over synthetic stores: typed facts persist through Tag-draft discard, and reading/invalid/stale guards retain data. Nine source cases pass; whole-editor feedback and native/novice acceptance remain open.

- Effective Base Tag result cards now respect their content minimum size, keeping empty-state headings, explanations and the Category Base action readable. Explicit/inherited results and separate Base override controls are preserved. Native/package/novice acceptance remains open.

- The derived Effective Base Tag card now uses the existing read-only editor mode, removing false remove/drag/drop controls while preserving the authored Base override. Source guards pass; empty-card layout and native/novice acceptance remain open.

- Existing-only Tag pickers now say “Choose an existing reusable Tag,” including their focused Help caption. Creation-enabled pickers retain their existing wording and behavior; the same conditional guide is reused. Native/package and independent novice acceptance remain open.

- Qualify original modifier slots through canonical set/replace/Not set, explicit suggestion decisions and retained image-editor work over synthetic data. Eight source cases pass; unresolved values survive. Result-card/independent novice and actual-data/native acceptance remain open.

- Qualify original Base override specificity and Also Means add/remove through existing pickers, canonical semantic storage and retained image-editor work over synthetic data. Eight source cases pass on the first final run; wider composition/native/novice acceptance remains open.

- Fix free-text Other Name completion cancelling its own review on focus change, and refresh Tag Details saved acknowledgement through the existing footer API. Verify canonical attach/removal and retained image-editor work over synthetic data; actual-data/native/novice qualification remains open.

- Qualify original preferred-name rename/collision and retained image-editor return over synthetic data. Stable identity and old spelling survive durable save; optional image updates remain explicit. Seven source cases pass; actual-data/native/novice acceptance remains open.

- Clarify Tag field saves versus separate Caption Arrangement/Character/appearance/policy authority in the existing Tag Details guide. Add connected original Category/safety control coverage over synthetic data; full installed/native/novice acceptance remains open.

- Clear only the resolved reading refusal after a verified Tag save, so saved acknowledgement becomes visible. Reuse the existing scoped notice helper; retain refused drafts, explicit retry and separate image-save authority. Two synthetic modal cases pass; actual-data/native/novice acceptance remains open.

- Exercise original reusable Tag creation entry/modal Create through synthetic storage and caller delivery into the actual image editor. Existing-record modal and installed/native/novice acceptance remain open.

- Exercise original saved Tag return into actual ImageDataEditor/TagPalette over synthetic data, preserving pending prose and image authority. Dialog entry and actual recovery/native/novice acceptance remain open.

- Exercise original ordinary Tag created-row insertion, stable selection and saved-edit mode through synthetic durable completion. Source-editor refresh and real-entry/native/novice acceptance remain open.

- Connect original Tag created-form save/request and verified completion to synthetic durable backend/adoption in ordinary and source-return contexts. Row/form-mode/source-refresh observers keep full visible/native acceptance explicit.

- Add original Tag created-result task coverage through canonical receipt storage and incremental owner-thread adoption, retaining unchanged record objects and stale-live refusal. Original created-form/visible/native acceptance remains open.

- Exercise the original existing-record Tag backend through verified temporary write/readback, retained backup, canonical reload and original GUI adoption/completion. Synthetic notes/rating and stale-source coverage does not qualify actual user-data/native acceptance.

- Add original Tag authority-adoption source composition coverage for live object identity, service rebinding, revision precedence and once-only completion over synthetic stores. Actual backend/saved-state/native acceptance remains open.

- Classify combined Tag detail/sensitivity edits correctly instead of reporting them as sensitivity-only. Reuse the strict existing predicate, retain adopted record/on_saved custody, and preserve pure sensitivity behavior. Six synthetic completion cases pass; full live adoption and actual saved-state/native acceptance remain open.

- Preserve uncertainty after Tag worker/recovery failure: say the save may have completed and retain the draft for review before deliberate retry. Keep known pre-admission rejection and known saved results distinct. Thirteen synthetic task/result cases pass; original writer and physical retirement remain unqualified.

- Qualify original Tag immutable save-request preparation, authority custody and refusal/currentness guards over explicit synthetic sources. No actual writer or saved/readback qualification is implied.

- Fix Tag row selection keeping the previous record in its editor when Qt current-row notification precedes selection notification. Reconcile the original stable selection, preserve held drafts and Character-save feedback, and retain canonical/raw evidence. Nine distinct synthetic cases pass; actual request/service/saved-state acceptance remains open.

- Add exact original Tag panel construction and field-signal source qualification with stock widgets and explicit synthetic dependencies. Keep actual saved/readback/native acceptance separate.

- Guard persistent Tag field saves while independent reading is unfinished, including the no-modal path. Retain pending fields and stop refused timer replay; keep original batch and save authority. Source-only qualification; full-panel/native acceptance remains open.

- Guard original embedded Character automatic saves with parent and child reading settlement. Keep refused edits local without timer replay, preserve admitted save results, and explain independent Character/Tag saves in the shipped guide. Source-only synthetic evidence; whole-panel/native/package acceptance remains open.

- Reconcile the six explicitly authorized Learning source handoffs: original prompt authoring, completed-import preview refusal, scoped selected-image Tag work, Tag Details saved returns, promotion admission and Pack read admission. Add five exact offline guides while preserving prior articles, unrelated source and original saved outcomes. The final affected phase has 504 distinct current passing synthetic cases; original failures and only their affected reruns remain retained. Actual/native, distribution and full LRN acceptance remain incomplete.

- Integrate the authorized AI memory-admission source dependency with exact-task override revocation on completion, cancellation and failure. Retain the reviewed Learning guidance/reading guards and synthetic source evidence; native, distribution and full Learning acceptance remain incomplete.
- Restore the canonical Learning Pack container source dependency and its single public-source allowlist entry. Synthetic ingress checks cover archive budgets, JSON depth and hostile envelopes; native extraction, distribution and full Learning acceptance remain unqualified.
- Raw Swarm model metadata details reuse the existing metadata Help/F1 guide and independent Learning Notes. Closing the read-only snapshot honors unresolved reading state before returning to its unchanged import review. No source read, metadata import or model operation is granted by reading; G104 retains source/native/package acceptance limits.

- Learning presentation corrections: Character headings identify create/edit mode and typed record; cleared protected previews keep loading/unavailable messages readable after font changes. Knowledge Pack held names retain explicit Hold reasons, with a local selected-text contrast repair that preserves theme backgrounds and handles palette changes. Eight affected G106 checks pass; earlier failures are retained as history. Shared theme, creation/import/media/runtime authority and full native/package acceptance remain unchanged. See LRN-01G105-G107.

- LRN milestone implementation, pending final validation: contextual video preview/transfer, generation draft, finishing and resource-pack/runtime guidance. Fresh-action/Close and picker/consent guards preserve independent notes; completed runtime-selection verification can return without replay. Existing Pause/Cancel/owned-stop protocols remain reachable. Synthetic definitions only; no actual media, runtime, transfer, recovery or reset operation executed.

- LRN milestone implementation, pending final validation: contextual reading for seventeen Training roles, six main grouped workflow guides and separate final-output registration guidance. Fresh-action/Close and picker-return guards retain original choices; reading from annotation or unfinished-review consent neither saves nor discards. Synthetic test definitions only; no actual training, probe, package/TXT publication, registration or recovery executed.

- LRN milestone implementation, pending final validation: exact Swarm companion/package, private configuration backup, model metadata/folders, existing-setup and preset-import reading guidance. Fresh-action/picker/parent-close guards preserve source consent and independent notes while keeping Cancel reachable. No Swarm connection, private/configuration/model read or transfer/recovery operation executed.

- LRN milestone implementation, pending final validation: exact resolution/resize and upscaler-model guidance, fresh-action and reading-aware Close guards, and retained completed model-selection verification without replay. Modeless Help keeps existing Cancel reachable. No resize, acquisition, runtime probe or recovery executed.

- LRN milestone implementation, pending final validation: exact Guided Setup and verified-update Help/F1, reading guards before fresh setup/save/acquisition decisions, and explicit confirmation reading without consent. Existing saved settings, model-use preference, setup jobs and updater retain separate authority. No download, hardware probe, reset or restart executed.

- LRN milestone implementation, pending final validation: exact reusable-vocabulary/Knowledge Help for sixteen dialog roles and separate image-review modes; shared lightweight reading preflight preserves staged choices and immediate-write boundaries. Fifteen source-qualified guides reuse the family-builder workflow. Per-screen test definitions are still in progress; no actual/native/package acceptance is claimed.

- LRN milestone implementation, pending final validation: exact Run AI, Prepare-result and Add-recovery reading routes; fresh-action/return guards retain original scope and leave active cancellation reachable. Temporary reading refusal preserves held memory requests. No inference, hardware probe, actual recovery/reset or native/package acceptance is claimed.

- LRN milestone implementation, pending final validation: exact offline Help/F1 for relationship migration and Modifier Role decisions; opt-in window-modal reading and original-choice completion guards. No actual relationship operation, reset, native/package qualification or completion claim.

- Guard relationship workbench filter, scope, paging, family and token gestures while reading is open. Abandoned debounce requests do not replay; Enter explicitly retries a held filter, and Preview cannot use a stale All filtered Tags scope. Preserve independent parent/sibling reading and original result diagnostics. Source/component verification only; exact guidance and actual qualification remain open.

- Preserve exact modifier decision write evidence when later semantic verification fails, and retain successful report outcomes before inventory or display. Late errors no longer claim unchanged state; uncertain completion blocks Close and Apply, with matching disabled actions. Source/component verification only; actual transaction/native/package qualification remains open.

- Guard relationship workbench Close and editor handoffs before routing flags change, retain failed return attempts, and qualify audit rows before display. Keep migration child reports distinct from verified transaction receipts and hold uncertain child completion without replay. Source/component checks only; remaining gestures, modifier producer custody and actual qualification stay open.

- Settle independent reading before building relationship batch plans in Names & Meaning, Reusable Details and Compatibility. Changed choices, sources or planner callbacks invalidate consent before Apply; abandoned requests never replay. Synthetic source checks only; remaining workbench reading integration and actual transaction qualification stay open.

- Retain original relationship Apply/Undo outcomes, including producer completion-error receipts, before following UI work. Keep known saved results and original Undo available after a display failure; hold uncertain or foreign outcomes and prevent reentrant writes/Close. Source checkpoint only; broader draft, handoff, migration and reading integration remains unfinished.

- Retain a returned relationship batch receipt when a following service reload or admission cleanup fails. Apply/Undo expose the exact result and original cause through a completion error, without repeating or rolling back the writer. Controlled producer checks only; parent UI consumption and actual transaction qualification remain pending.

- Guard exact relationship batch preview consent and Load More while independent reading or the supplied plan/source changes. Cancel is the default; abandoned requests do not replay or roll back child choices. Controlled preview checks only; parent apply/Undo, exact guidance and actual transaction qualification remain pending.

- Add exact Recycle/orphan recovery Help, F1 and offline guidance, plus paged read-only inspection of original task, checked receipt and reported History outcomes. Reading and Learning Notes remain separate from recovery commands; inspection repeats no operation. Source/component checks only; actual/native qualification remains pending.

- Guard Recycle reads, previews, pickers, confirmations and History returns while independent reading or source choices change. Abandoned requests do not replay; original outcomes and child-saved settings remain retained. Controlled source checks only; actual/native qualification remains pending.

- Preserve original Recycle task and partial restore, route and orphan receipts through late errors, uncertain startup and Close. Keep cancellation and owner cleanup tied to the original operation; independent reading can hold a return. Source/component checks only; actual/native qualification remains unfinished.

- Retain the original permanent-delete receipt when a later Recycle progress or display update fails. Keep exact returned operation records separate from task signals and hold further deletion after an uncertain receipt. Source/component verification with fake operations only; actual deletion and connected guidance remain unqualified.

- Add exact offline Preparation Impact guidance and Help/F1. Inspect original assessment counts and diagnostics without repeating a check or starting preparation; keep independent notes and changed scopes separate. Clarify the return action and remove repeated footer status. Source/component verification only; actual/native qualification remains open.

- Preserve original Preparation Impact assessments through Close, independent reading, uncertain startup and display failure. Request cancellation without losing the completion observer; changed scopes and incomplete reports cannot become current counts. Source/component checks only; exact guidance and actual/native qualification remain open.

- Add exact offline guidance for organizing model files. Finish independent reading before choices, moves, recovery or leaving; inspect retained original outcomes without repeating operations, and reload recorded state explicitly when permitted. Guard parent completion and keep stale previews separate from returned results. Source/component verification only; actual move/native qualification remains open.

- Retain original model move and recovery outcomes when Close, a late task error, display failure, or a following registry read interrupts completion. Keep uncertain startup owned and prevent repeated cancellation. Source/component checks only; connected guidance and actual move/native qualification remain open.

- Clarify source qualification limits in held-out validation, Anima and saved Training review guides while preserving their existing instructions. Keep actual native execution and installed-package acceptance explicitly separate.

- Add exact offline guidance for saved Training history and guard list actions while independent reading is open. Keep Forget limited to list pointers, recheck source and selection before acting, and show the next step in a full-width summary. Source/component verification only; actual index/native acceptance remains open.

- Guard Training history completion and cancellation while independent reading is open. Retained results can be reviewed without repeating list changes; followup reads check the original source and require explicit Refresh after abandonment. Source/component verification only; full guidance and actual index/native acceptance remain open.

- Retain actual Training history returns and known Forget/recovery revisions through Close or display failure. Preserve the original task when startup is uncertain, and freeze the submitted index so a parent change cannot redirect work or cancellation. Source/component checks only; reading/followup guidance and actual index/native qualification remain open.

- Add exact saved-Training-review Help/F1/offline guidance and reading guards before actions. Original recovery facts or held diagnostics can be reviewed and closed without reopening a run or repeating recovery; changed sources cannot become a new retry context. Source/component checks only; actual worker/native and normal packaged acceptance remain open.

- Preserve the original retained-Training task when startup is unconfirmed, and retain actual recovery and saved-index results through Close or late terminal errors. Checked result review does not repeat recovery or duplicate an onward run request. Source/component verification only; exact guidance and actual worker/native acceptance remain open.

- Connect Anima actions and late Setup returns to independent reading guards, preserve known run evidence on source changes, and offer exact reopen for held preparations. Add exact Anima Help/F1/offline guidance and a clear current action. Source/component verification only; actual worker/native and packaged acceptance remain open.

- Retain actual Anima operation returns before terminal delivery and validate their exact run/resource/model bindings before acknowledgement. Preserve accepted facts independently of UI rendering and attempt notifications once. Review Returned Result restores checked UI state without repeating preparation,training or registration;resource-to-retained reads settle once after acknowledgement. Synthetic source verification only;actual worker/resource/native acceptance remains open.

- Keep Anima task ownership on uncertain startup and refuse every dialog result while work,acknowledgement or matching stopped-process evidence is unresolved. Independent reading precedes close cancellation;delivered projection errors remain retained without retry. Show the full hold/recovery instruction in the main review. Synthetic source verification only;actual trainer/resource/native qualification remains open.

- Show held-out validation activity and elapsed wait while its original UI work or acknowledgement remains owned,including cancellation and uncertain startup. Keep unknown totals honest and distinguish an explicit recovery handoff from proof of a stopped process. Preparation cancellation now refers to the original work,not an assumed process tree. Source/component verified only;actual evaluator/drain qualification remains open.

- Add exact held-out validation Help/F1 and offline guidance,with one readiness/prepare/start step and optional recovery tools. Finish independent reading before intents,cancellation and results;changed sources hold new actions while known returns remain retained. Learning Note Save stays independent of measurement. Source/component verified only;actual evaluator/native and normal-entry acceptance remain open.

- Preserve returned held-out execution/recovery outcomes and exact reports through late terminal errors,rendering and notification failures. Bind recovery to the retained review and measurement to its stopped process;keep uncertain outcomes held with explicit recovery available. Synthetic source verification only;actual evaluator/native qualification remains open.

- Retain known held-out validation preparation reviews through late cancellation/failure and uncertain startup without retry. Preserve original product/candidate checks and retained-review acknowledgement. Refuse every dialog result while process ownership is unresolved;readiness changes cannot erase the recovery hold. Explicit recovery remains available. Synthetic source verification only;no evaluator,actual review write or recovery executed.

- Add exact comparison Help/F1 and offline guidance with distinct observation and Learning Note authority. Show the current template/adopt/save/queue/preview step and one primary action;keep recovery and selected-sample tools in an optional disclosure. Preserve fixed settings and prior bundled topics. Source/component verification only;actual storage,Generate/native and novice acceptance remain open.

- Guard comparison actions and late filename/template/parent returns with reading and exact-source checks. Retain known saves without replacing a newer review;prevent stale template/group callbacks from replaying navigation. Show source-hold instructions beside disabled actions and cancellation only for real owned work. Controlled source verification only;actual storage/Generate/native acceptance remains open.

- Settle independent reading before comparison observation decisions,cancellation and Close/result delivery. Abandon refused Close while retaining known saves and queues;emit shell readiness only after the dialog actually finishes. Preserve synchronous Save-then-navigation and drain. Controlled source verification only;actual worker/storage and native acceptance remain open.

- Retain known training-comparison saves,observations and prepared queues through Close and terminal failure/cancellation without reopening Generate or replaying navigation. Preserve the exact submitted observation baseline and hold uncertain startup without retry. Controlled source verification only;actual persistence/recovery/native qualification remains open.

- Add exact checkpoint-export Help/F1 and offline guidance. Group export and registration as steps with one current primary action;keep Generate visible and comparison/held-out validation in an optional disclosure. Explain source holds beside disabled controls. Synthetic source verification only;actual export/native qualification remains open.

- Settle reading before checkpoint filename selection,registration review and optional Generate/comparison/validation handoffs. Reject changed source after reading or filename choice while retaining known results. Preserve Generate workspace confirmation without replaying the handoff. Controlled source verification only;actual exports remain unqualified.

- Keep Training shutdown pending when checkpoint reading refuses Close. Late refusal abandons readiness until explicit retry;completed work still retains its acknowledgement. Defer synchronous completion notification so the caller can connect. Controlled controller-source verification only;normal shell/native qualification remains open.

- Finish independent reading before checkpoint-export Close,cancellation or result delivery. New reading at task return abandons the earlier Close request without losing known export/registration acknowledgements. Dialog-source verification only;controller shutdown integration and actual exports remain unqualified.

- Retain returned checkpoint export and registration acknowledgements when Close or cancellation delivery follows completed work. Hold uncertain startup and acknowledgement failures without automatically retrying. Controlled source verification only;actual exports and saved recovery remain unqualified.

- Add contextual Fast-copy Help/F1 and offline guidance for preparation,pins,cleanup,recovery and folder setup. Keep Cleanup state and size visible at1080width;notes retain separate Save authority. Actual cache operations remain unqualified by this source checkpoint.

- Guard Fast-copy archive choices,cache previews and navigation before independent reading changes. Preserve the caller request for explicit retry;keep required Model Type and Media editors visible with full-label tooltips. Synthetic source verification only;actual cache operations remain unqualified.

- Settle independent reading before Fast-copy prepare,pin-release,cleanup,recovery and folder-setup handoffs. Recheck proposal,consent and owner before dispatch;late folder-setup reading prevents automatic reload. Actual cache mutations and saved recovery remain unqualified by this source checkpoint.

- Keep Fast-copy cache Cancel Safely and Back to Models behind independent-reading choices. Refused reading at task return abandons the earlier close continuation;normal task callbacks are not replayed after a close request. Actual cache task and saved recovery qualification remain open.

- Add contextual model-artwork guidance and reading guards for source choices,reload,cancel and recovery intents. Group source actions near their choices and disclose recovery separately. Empty read-only artwork no longer claims a saved association. Actual worker and saved-artwork qualification remain open.

- Keep model-artwork Apply and Close behind independent-reading choices. A changed review requires a fresh selection;refused reading at task return abandons the earlier close intent instead of replaying it. Actual worker and saved-artwork qualification remain open.

- Settle parent-window reading before Knowledge Pack export inspection,destination choice and publication intent. Drop nested requests and require a fresh deliberate action after late reading refusal. Clarify retained open-review choices versus retrying an ended action. Actual ZIP publication remains unqualified by this source checkpoint.

- Add contextual Help/F1 and offline guidance to complete Knowledge Pack export review. Explain whole-pack scope,read-only row details,content ratings versus privacy,and approval versus file creation and sharing. Preserve paging,selection and independent-note choices;actual export qualification remains open.

- Keep Knowledge Pack export approval bound to the reviewed complete plan while independent reading finishes. Reject empty,blocked or changed reviews,retain stale guidance through paging,and publish only one dialog result. Actual Pack planning,privacy and file publication remain outside this source checkpoint.

- Preserve existing future-default exclusion ledgers when they are unreadable,malformed or incompatible. Refuse replacement until reviewed,retain valid extension fields,and reject ambiguous new review identities. Focused tests connect the original exclusion confirmation to a synthetic saved ledger;actual promotion and native recovery remain unqualified.

- Add contextual Help/F1 and offline guidance for future-defaults proposals. Explain selected-field scope,hidden checked rows,exact exclusions,backups and local reusable-record reconciliation while preserving reviewed choices. Applying a proposal remains separate from publishing a release. Actual promotion/recovery qualification remains open.

- Preserve future-defaults review choices through independent reading and recheck proposals before applying or recording exclusions. Keep completed results and backup details visible when closing waits for reading;prevent repeated effects from the same completed or uncertain review. Actual promotion and recovery remain unqualified by this source checkpoint.

- Show maintenance activity and elapsed time in the original footer during queued and running scans or checked fixes. Unknown totals remain explicit,reduced motion keeps elapsed feedback,and existing terminal/error paths retire the display. No new cancellation,worker or transaction authority.

- Keep System Knowledge maintenance footer status current through scan,Saved,stale and failure outcomes,and clear consumed proposal rows after successful saving. Connected synthetic tests verify checked saves,backups,rollback and independent-note refusal;production/native/package and delayed-activity acceptance remain open.

- Add exact safe-fix review Help/F1 and offline Learning guidance. Explain grouped Tag proposals,duplicate discovery cleanup,independent notes,and the parent Saved/recovery status while preserving checked choices. Actual maintenance/recovery and packaged acceptance remain unqualified by this source checkpoint.

- Preserve checked safe-fix review choices through independent reading. Reject changed reports and empty Apply requests,retain one exact accepted subset,and allow cancellation of stale reviews. Existing maintenance transactions and recovery remain unchanged and unqualified by this source checkpoint.

- Guard Tag Details Close callbacks and result delivery behind independent reading and current owner/save checks. Retain callback proposals until normal return and final checks;refusal or errors preserve the draft without automatically replaying a callback. Connected editor save/recovery qualification remains open.

- Add selected-Tag Category-change Help and offline guidance. Preserve typed and committed destination choices through independent reading refusal,including later focus-loss normalization. Validate a meaningful current target before returning;existing workspace transactions and Undo remain unchanged and unqualified here.

- Explain broad modifier scopes,Category branches and exact Tag exceptions in contextual Help and offline reading. Settle independent reading before scope intent;keep checkbox rows alive through signal delivery. Existing policy serialization and parent saving remain unchanged;actual transactions and packaged acceptance remain unqualified.

- Add exact modifier-compatibility Help/F1/offline guidance and reading guards before policy intent. Retain every reported picker identity outcome independently of staging;refused choices resume deliberately without reopening the picker. Actual identity/policy transactions and native/package acceptance remain unqualified.

- Retain every returned shared Tag picker identity outcome independently of its modal result. Keep unconfirmed saved state separate and stop further identity resolution in that picker while allowing existing Tag selection. No identity writer or restoration algorithm change;actual transactions remain unqualified.

- Retain compatibility-policy load tasks and delivered results until callable completion. Close settles reading before cancellation and waits safely;stale or failed presentation remains recoverable. Add stock moving activity and elapsed feedback. Ambiguous start acceptance and physical pool drain remain unqualified.

- Add exact modifier-compatibility batch Help/F1/offline guidance. Preserve independent reading before paging or Apply/Back;refuse empty or stale preview acceptance while keeping policy save and Undo with the existing owner. Source/synthetic qualification only.

- Add Category Tag Help/F1/offline guidance and preserve query,selection and returned restoration through reading guards. Saved-return Close refreshes the owning workspace without moving a Tag;Continue also validates its destination. Source/synthetic qualification only;actual Category and identity transactions remain unqualified.

- Add exact stale Image Knowledge recovery Help/F1/offline guidance and retain conflict choices while independent reading settles. Bulk confirmation now states its immediate save-attempt consequence;actual save/discard/recovery stays with the existing parent service.

- Let shared Tag-picker names fill the available row width so ordinary names remain readable by default;category sizing,filtering and stable-ID selection stay unchanged.

- Add exact image-context Help/F1/offline guidance and preserve the current placement draft while independent reading settles. Owner-picker return rechecks current source metadata;Set Context remains a proposal to the editor,not a record save.

- Add exact Character Ownership Help/F1/offline guidance and preserve the current unstaged fact/group/owner proposal when reading prevents a change or completion. Stage Ownership still returns a proposal to the editor;it is not an image-record save.

- Add exact image-change goal Help/F1/offline guidance and preserve the selected intent while reading or notes prevent a choice change or completion. The four existing resize/detail/variation/transformation routes remain unchanged;no image or model operation is started by the chooser.

- Clear invalid evidence-preview counts and label pending/cancelled/failed summaries so a retained previous preview is explicit. Existing import-plan and intake authority remain unchanged.

- Add exact Saved History Workspace Help/F1 and offline guidance for Collection decisions/current-state recording and Organization/Recycle families. Workspace notes now protect hosted Image Knowledge actions too;one F1 dispatcher preserves the nearest guide. Source/isolated reading qualification only.

- Guard typed history commands and choice proposals before independent reading closes; preserve refused choices and require deliberate retry. Source component checkpoint only; no actual restore/reset or native qualification.

- Preserve saved-history workspace scope and cached comparisons when independent reading refuses a domain change or Close;retain caller ownership until a requested close actually completes. Source/memory slice only;typed decision guards and workspace guide remain pending (LRN-01G75C2/LRN-01G75D).

- Add exact Image Knowledge History & Versions Help/F1 and offline guidance for selected scope,explicit comparison choices and recovery limits;connect independent notes to the reading guards. Source/synthetic qualification only;actual history and packaged acceptance remain separate (LRN-01G75C1).

- Preserve Image Knowledge history choices when independent reading refuses to close;settle reading and recheck current scope before target/category/load/compare/review/restore/index/recovery intent. Synthetic source slice only;exact guide and Help route remain pending under LRN-01G75C1.

- Connect an Image Knowledge history comparison to its exact choice-review task without dropping ownership;preserve newer review work when the older comparison finishes. Memory/source correction only;actual history operations remain unqualified (LRN-01G75B1R1).

- Retain typed saved-history results through original worker drain and guarded display;freeze exact provider inputs and keep the workspace owned during Collection member-load handoffs. Memory/source qualification only;actual history and packaged acceptance remain pending (LRN-01G75B2).

- Retain Image Knowledge history returns until the original coordinated worker physically drains;preserve returned facts through cancellation and display failure,and prevent stale context or ambiguous results from replaying an action. Memory/source qualification only;typed domains,actual history and package composition remain pending (LRN-01G75B1).

- Keep history review completion behind known owned tasks and original reading/context checks;commit workspace closed state only when a result is delivered. Local empty-widget/memory qualification only;actual history operations and packaged acceptance remain pending (LRN-01G75A).

- Add exact Guided Tag Review Help/F1 and offline guidance;settle independent reading before queue choices,decisions,confirmations,history,handoffs and stopping. Preserve returned facts and require deliberate retry. Local synthetic source/isolated-note qualification only;actual image/history and packaged acceptance remain pending (LRN-01G74C).

- Retain Guided Tag Review results through cancellation and background completion;verify the exact work lease before release and show unresolved work without automatic retries. Local memory/source qualification only;real image/history and packaged acceptance remain pending (LRN-01G74B).

- Correct Guided Tag Review recovery documentation: distinguish retained history-backed decisions and unverified Training TXT from legacy attempted rollback;Review Saved Changes opens exact history rather than immediate undo (LRN-01G74D).

- Keep Guided Tag Review open through known owned work and preserve reading/current-owner checks before one dialog result. Source completion guard only;task admission,physical drain and decision guidance remain pending (LRN-01G74A).

- Add exact Generation Setup starting-choice guidance and reading-safe optional identity loading/completion;keep Manual available and the next-editor decision separate from save/generation. Local synthetic source qualification only (LRN-01G73A).

- Repair the editorial assertion map for the existing Character Source and Category Details save-authority statements;preserve their reviewed guide bodies and runtime behavior (LRN-01G70B/LRN-01G71B2).

- Keep Learning Library reading,source review,private notes and progress within the tested1080p source viewport;share existing panel space and restore unchanged filters after work. Local source qualification only (LRN-01G72C).

- Add exact Saved Generation Work guidance and reading guards before browser,sharing,recovery and selected navigation decisions;retain existing setup-export guide and operation authority. Local synthetic source qualification only (LRN-01G72C).

- Preserve returned Saved Generation Work read/import/export/reconcile evidence before cancellation,closing or presentation decisions;keep selected navigation separate. Local synthetic source qualification only (LRN-01G72B).

- Retain Saved Generation Work task ownership through uncertain startup and guarded completion;preserve terminal status during cancellation. Synthetic source qualification only;actual saved-work and release qualification remain pending (LRN-01G72A).

- Add autosaving Category Details guidance and contextual Help;review reading before proposed Base application and preserve separate note,Category and image save decisions. Local source checkpoint only (LRN-01G71B2).

- Retain Category corrections when reading blocks a pending save;avoid a second teardown flush and preserve the original editor through interrupted completion and recovered context review. Local source checkpoint only (LRN-01G71B1).

- Require Category Details reading and save readiness before every completion route,including direct accept/done;prevent duplicate or stale closure. Local source checkpoint only (LRN-01G71A).

- Add Character Source guidance and settle reading before create,restore,link review and parent timer/handoff intent. Reusable Source,Character and image saves stay separate. Local source checkpoint only (LRN-01G70B).

- Retain Character Source and restoration results through reading holds and failed presentation; explicitly use a saved result without repeating creation. Local source checkpoint only (LRN-01G70A).

- Explain Category-member Broader Tag previews and preserve reading before scope changes or reset intent. Local source checkpoint only (LRN-01G69A).

- Add Category creation guidance and protect reading notes and saved results through deliberate Finish. Local source checkpoint only (LRN-01G68A).

- Add exact-copy recovery guidance, protect reading notes before new intent, and show original work progress without discarding returned effects. Local source checkpoint only (LRN-01G67C3).

- Preserve exact-copy operation returns across cancellation and failed presentation; hold uncertain or mismatched results for refresh instead of repeating work. Local source checkpoint only (LRN-01G67C2).

- Keep exact-copy recovery owned when launch is uncertain: block replacement work, preserve Stop/Close observation and consume deferred parent Close once. Local source checkpoint only (LRN-01G67C1).

- Show known-folder source read/check activity, elapsed time and the existing Stop action; keep uncertain startup as explicit attention. Local source checkpoint only (LRN-01G67B2B).

- Add exact known-model-folder Help/F1 guidance and reading guards before folder decisions. Parent preview/reload/setup handoff now requires actual current acceptance; captured import folders are labeled separately. Source component checkpoint only (LRN-01G67B2A).

- Model-note Close consent now follows the exact pending draft and Close attempt; stale or duplicate child callbacks cannot discard later edits. Source component verification only (LRN-01G66A2C1).

- Keep the original known-folder read observed when startup is uncertain, and
  hold parent closure until that child can retire. Definite non-admission still
  allows retry;confirmed read-only Close keeps its existing detach behavior.
  A refused known-folder Close no longer reuses note-discard permission later.
  Unavailable startup error details still retain the original work.
  Physical/native recovery and broader known-folder guidance remain unqualified.

- Add exact Help/F1 guidance to selected model-file review, distinguishing
  registration from adding or updating an import choice. Confirmation, Back,
  paging and Close preserve unfinished reading. Empty reviews cannot confirm
  and direct you back to file review. Source component qualification is partial.

- Keep model-selection recovery specific to the completed operation: import
  proposals and installed-pack previews name their own next action. Reload
  invalidates stale pack previews; stopped saves clear retired-edit notices and
  hold model choice and registration until the saved catalog is refreshed.
  Qualified with synthetic source widgets; real-entry acceptance remains open.

- Keep coordinated work and completion delivery running when a status receiver
  fails. Notification diagnostics stay separate from the operation's result,
  error and state; completed model choices and effects remain intact.

- Preserve exact model-task ownership when background launch is uncertain.
  Definite pre-launch failures release capacity for an explicit retry; uncertain
  launches retain their observer and cannot be falsely reported as drained.
  Source qualification remains partial; original-owner recovery limits stay open.

- Show model-selection work phases, elapsed time and measured progress. Stop Work
  keeps the review open; Stop and Close requests closure. Completed effects stay
  visible in More Status and are retained through stopping. Source qualification
  remains partial; uncertain admission recovery is still open.

- Add contextual model-selection guidance and reading/return guards. Keep model
  edits and completed effects separate; explicit held-choice retry checks the
  same file without recording the selection twice. Source qualification remains
  partial, including uncertain startup admission and actual packaged use.

- Retain completed selector preference, managed-pack registration and verified-
  selection history outcomes through cancellation/Close. Retire only the submitted
  preference draft; keep newer edits. No model choice is returned while closing.

- Keep Models return choices private until every acceptance guard passes. Child
  review closure requests an explicit retry; stale model/import/guidance/resource
  choices remain held. Preserve registration facts and retained generation review
  reuse. This is source component evidence, not native/model execution qualification.

- Settle Models reading before Close flags, cancellation, note prompts and child
  teardown. Keep busy or closing owners from accepting or starting new work;
  preserve registration acknowledgements during the cooperative Close drain.

- Preserve completed Models registration acknowledgements through cooperative
  cancellation and Close without accepting a model choice or replaying UI
  followups. Source component checks only; native registration remains unqualified.

- Keep import choices and steps readable with expanded options/exact details,
  and keep the complete dialog frame inside the supported screen work area.

- Add main import guidance and reading guards before new work and late handoffs;
  preserve acknowledged results,safe cancellation and Close drain. Prevent stale
  draft-row selection callbacks during removal.

- Reconcile offline-guide qualification tests with exact dated headings and
  explicit constant/grouped source declarations; preserve shipped guide text.

- Add saved-import and exact-split choice guidance; settle reading before
  publishing picker results while preserving selection and paging drafts.

- Give Learning topics more reading space by default, bounded by the available
  screen area, while retaining source details, navigation and manual resizing.

- Add Required Model Resources guidance and settle reading before publishing
  Import/recommendation choices or closing; keep resource cancellation independent.

- Add model-planning Help and keep selected settings empty while reading or a
  resource child holds acceptance; settle reading before new planning/update intent.

- Add Model Usage guidance and preserve reading notes before reviewed preference,
  refresh, preparation and Close actions; refused actions require deliberate retry.

- Preserve acknowledged Model Usage preference results when closing the dialog;
  confirmed changes finish before Close, and queued cancellations stay distinct.

- Explain source and compatibility limits in twelve review guides, with a
  pointer to their source details and the current workflow readiness messages.

- Clarify four review guides and make their source and review details easier
  to distinguish from the instructions for the current decision.

- Add shared new/saved Add Images guidance and preserve the saved-batch
  choice while independent reading remains unsettled.

- Consolidate shipped Learning identity expectations into one reviewed test
  snapshot while preserving dialog-specific guidance checks.

- Add contextual source-protection guidance and preserve review intentions
  while reading remains unsettled in Metadata backup and correction dialogs.

- Add shared Help and reading-aware completion to legacy value authority,
  stable-meaning and compatibility reviews while retaining their review gates.

- Add shared contextual guidance to training override,permission,preset,
  saved-value and draft reviews while preserving their existing decisions.

- Explain setup export formats and prompt sharing through contextual Help;
  finish reading before continuing or cancelling the export review.

- Add setup-review Help and reading guards before reviewed Apply or exact-location
  handoff;keep prompt choices and separate Models outcomes,and fit compact review.

- Freeze setup-application review guidance and separate Apply/Models-location reading scope.

- Add Remix-mask Help and reading guards before Apply and exact-source
  document import/export,preserving canvas behavior and source protection.

- Freeze exact Remix-mask guidance and scoped Apply/import/export reading contracts.

- Add local Help and reading-aware completion to saved-text copy editing,
  preserving the original text and parent replacement review.

- Freeze saved-text-copy modal Help reuse and reading-aware completion scope.

- Add image-finishing Help and scoped reading guards;retain notes through
  terminal close with deliberate retry while cancellation stays available.

- Freeze image-finishing Learning guidance and a terminal note-retention
  boundary that preserves cancellation and deliberate Close retry.

- Add saved-alternatives Help and scoped reading guards before group/result
  decisions;preserve Favorite rollback and independent Pause/Cancel/shutdown.

- Freeze alternatives-group Learning guidance and scoped reading boundaries,
  retaining checkbox recovery and available Pause/Cancel behavior.

- Add image-request Help and scoped reading guards before named draft/setup/
  readiness actions;preserve automatic draft saving and generation services.

- Freeze image-request workspace Learning guidance and named-action scope,
  preserving automatic draft saving and canonical generation authority.

- Connect source-image examples to existing Character/Outfit Help and preserve
  independent reading before closing the protected preview.

- Freeze supporting source-image preview guidance scope using the existing
  Character/Outfit guide and protected-view/source authority.

- Add shared Folder Locations task/save guidance and scoped reading preflights;
  preserve specific Fast Storage Help and independent settings authority.

- Freeze shared Folder Locations guidance and reading-preflight scope while
  preserving existing Fast Storage Help and separate settings/history authority.

- Update the stale projection-repair live-corpus test expectation while retaining
  exact guide/context checks and historical cohort evidence.

- Clarify external-evidence preview primary emphasis by phase using stock Qt
  styling;retain existing enabled states and parent import authority.

- Add exact external-evidence preview guidance and reading guards before source
  inspection,intent changes and parent plan delivery;actual intake remains separate.

- Freeze source guidance and reading-guard scope for external-evidence preview;
  actual intake and parent recovery remain separate and unqualified here.

- Repair two Learning related-topic links to the installed image-fact guide;
  preserve article bodies,private-note guards and separate image authority.

- Reconcile retained Learning context identities and freeze two missing related-
  topic repairs;full application/package acceptance remains incomplete.

- Review full profile-manager guide scrolling and built-in/legacy source states
  in both themes;retain full application/package/novice acceptance limits.

- Add exact Training Profile manager Help and reading guards before Duplicate,
  Save and Delete;preserve canonical profile storage and separate TXT authority.

- Freeze G46 training profile-manager guidance and reading-authority Plan;
  canonical profile writes and actual Training TXT export remain separate.

- Enable stock keyboard navigation and selection in source Help and Learning
  readers while retaining read-only content and existing reading guards.

- Record H2 source keyboard comparison and freeze the minimal H2A stock reading
  correction; no application behavior change or full acceptance claim.

### Gallery duplicate-options guidance - 2026-10-30

- Add exact Help/F1 and Learning guidance for exact-only or visual candidate choices.
  Preserve local range/tuple and later check authority;honor independent notes/search
  before modal completion. Source/helper checkpoint;full entry/package acceptance open.

- Freeze G45 gallery duplicate-options guidance/reading Plan and executable G45A
  boundary. Dynamic factory remains outside the193class census;planning only.

### Optional duplicate-preflight guidance - 2026-10-30

- Add exact Help/F1 and offline Library guidance for preparation/gallery duplicate
  checks. Keep preparation scope unchanged and settle reading before new intent,
  cancellation or handoff;offer deliberate Resume after refused initial start.
  Source/component checkpoint;normal entry/global/package qualification open.

### Ingest preflight exit readiness - 2026-10-30

- Keep Ingest busy while duplicate preflight retains nested work or reading;
  recheck exit readiness after safe outer completion. Preserve results and deliberate
  retry. Source/component checkpoint;full Ingest/global/package acceptance open.

- G44A2 source admission completed; freeze narrow Ingest preflight lifetime/queued completion correction under G44A2A. Preserve unrelated queue changes; planning only, no runtime qualification.

### Preflight nested result ownership - 2026-10-30

- Retain preflight ownership when nested duplicate review or notes refuse closure.
  Preserve accepted results,deliberate retry and read-only cancellation;refresh the
  waiting instruction in the existing footer. Source correction;original Ingest/
  native/package acceptance remains open.

### Duplicate preflight owner evaluation - 2026-10-30

- Record premature outer completion/lifecycle mutation across nested duplicate-
  review refusal. Generated diagnostic evidence only;parent correction and original
  Ingest ownership admission remain queued. No application behavior changed.

### Duplicate-review guidance - 2026-10-30

- Add exact Help/Learning guidance for duplicate scope,evidence,mark/history and
  recycle preview/partial outcomes. Settle reading before new intent and idle
  Close while preserving accepted results and preventing automatic replay.
  Source checkpoint;normal-entry/native/package/novice acceptance remains open.

### Partial duplicate-recycle results - 2026-10-30

- Retain confirmed,unconfirmed and unattempted family outcomes after interruption.
  Preserve known notifications through refresh failure and hold resolution until
  a successful fresh render. Source correction;actual-data/package gates open.

### Duplicate-review accepted results - 2026-10-30

- Keep accepted Mark Distinct/recycle results observable through Close;preserve
  read-only search cancellation. Show scoped waiting and explicit uncertain
  outcomes. Source correction;partial-family/native/package acceptance open.

### Distinct History guidance - 2026-10-30

- Add exact Help for kept-distinct decisions and settle reading before Remove
  Mark or idle Close. Keep an already accepted result observable when later notes
  need saving. Source checkpoint;actual-history/native/package acceptance open.

### Distinct-history result custody - 2026-10-30

- Keep an accepted Remove Mark result visible before closing Distinct History;
  show scoped progress and distinguish confirmed removal from uncertain outcomes.
  Refresh the remaining pair's reason and Remove action together. Source repair;
  real-history/native/package acceptance remains open.

### Related Updates checklist guidance - 2026-10-30

- Explain saved reminders,optional dismissal and separate recovery through exact
  Help/F1 and Learning Library. Settle reading before checklist review/dismissal
  requests or Close. Source checkpoint only;actual saved updates and native/
  packaged acceptance remain unqualified.

### AI Tag setup-choice guidance - 2026-10-30

- Explain presets,matching votes and later acquisition through exact Help/F1 and
  Learning Library. Settle reading before returning a choice;clarify the empty
  model selection. Source checkpoint only;actual setup/native/package acceptance
  remains unqualified.

### Shipped-value reset guidance - 2026-10-30

- Explain selected-setting versus entire-record reset scope through exact Help/F1
  and Learning Library. Reading settles before reset intent changes or a result
  returns. Source checkpoint only;actual resets and native/package acceptance
  remain unqualified.

### Confirmed-data synchronization guidance - 2026-10-30

- Explain preview states and TXT/Metadata target choices through exact Help/F1
  and Learning Library. Reading settles before returning a Sync choice. Qualify
  recovery wording and distinguish the primary Sync action. Source checkpoint;
  actual synchronization and native/package acceptance remain open.

### Training TXT profile-choice guidance - 2026-10-30

- Explain the first-image projection,profile choice and independent profile
  saves through exact Help/F1 and Learning Library. Reading settles before
  Continue or Manage Profiles. Source checkpoint only;actual export and packaged
  acceptance remain open.

### Image Tag maintenance guidance - 2026-10-30

- Explain checked correction scope,independent Tag restoration and exact saved
  review through Help/F1 and Learning Library. Page-selection controls now name
  their displayed-page scope. Source checkpoint only;native/package acceptance
  remains open.

### Image Tag maintenance reading ownership - 2026-10-30

- Preserve scope,checked corrections and exact saved review while local reading
  refuses a new action or Close. Existing native retry and cancellation remain
  available. Source prerequisite only;exact maintenance Help and native/package
  acceptance remain pending.

### Remembered exception guidance - 2026-10-30

- Add exact Help for checked forgetting,image history/possible TXT refresh and
  separate hidden-search recovery. Preserve choices through reading refusal and
  retry;make decision names and Keep/Forget scope readable. Source checkpoint
  only;native/package and shared indicator acceptance remain open.

### Conflict-authoring guidance - 2026-10-30

- Add exact Help for diagnostic families,matching scope,confirmed exceptions,
  personal overrides and saved Finish. Reading preserves the same rule draft
  and uses existing Save/Reset safeguards. Source checkpoint only;native and
  packaged acceptance remain open.

### Conflict-authoring saved completion - 2026-10-30

- Settle reading before rule Save/Reset and retain known results through refresh
  failures. Finish completes saved/reset work without another write;default
  restoration keeps further edits separate. Source checkpoint only;native and
  packaged acceptance remain open.

### Conflict review guidance - 2026-10-30

- Add exact Help for diagnostic findings,reasoned image decisions and separate
  rule/history authority;settle reading before effects and retain completion
  ownership. Show full read-only/long decision evidence and honest queue counts.
  Source checkpoint only;native and packaged acceptance remain open.

### Training Collections guidance - 2026-10-30

- Add exact Help for collection membership,rules,history and frozen training
  review,with guarded reading return and explicit retry. Keep rule-preview
  classifications readable. Source checkpoint only;actual native/package
  acceptance remains open.

### Collections reading ownership prerequisite - 2026-10-30

- Preserve collection owner lifetime through reading refusal and retained work.
  Internal source prerequisite only;connected Help and native/package acceptance
  remain pending.

### Command discovery guidance - 2026-10-30

- Explain action versus location/dialog reveal with exact Help;settle reading
  before accepted closure schedules one existing command callback. Source
  checkpoint only;native/package acceptance remains open.

### Character Tag-link guidance - 2026-10-30

- Add exact Help and reading guards before reviewed links,explicit whole-report
  batch scope and retained independently saved Tags. Refresh local footer feedback
  after successful retries. Source checkpoint only;native/package acceptance open.

### Category Base discovery guidance - 2026-10-30

- Add exact discovery Help and guarded candidate handoff,with clear recovery for
  an empty report. Source checkpoint only;actual editor/native/package acceptance
  remains open.

### Component-management guidance - 2026-10-30

- Add exact management Help and guarded reading/action handoff;show runtime-check
  progress and retain physical-return custody. Remove a duplicate Repair control
  that briefly obscured its runtime label. Source checkpoint only;actual Setup,
  native runtime and package acceptance remain open.

### Reviewed feedback archive guidance - 2026-10-30

- Add Archive Help and explicit selected scope,guarded reading and responsive
  source discovery/export/tracking. Preserve a known local archive through history
  failure and finish once. Source checkpoint only;native/package acceptance open.

### Feedback archive destination preservation - 2026-10-30

- Refuse bulk ZIP output inside selected report folders or at existing files,
  preserving reviewed originals and requiring a new destination. Intermediate
  source qualification only;native path/race and packaged acceptance remain open.

### Reviewed local feedback guidance - 2026-10-30

- Add report/privacy Help and offline guidance,guarded reading and responsive
  source preparation/save waits. Preserve a known local report through optional
  ZIP/tracking failure and return it once;refuse stale Copy after failed review.
  Intermediate source checkpoint only;full native/package acceptance remains open.

### Related rule repair guidance - 2026-10-29

- Add focused repair Help/F1 and an offline article explaining proof,checked
  scope and qualified recovery. Reading vetoes precede proposal completion;
  accepted IDs are frozen once and the parent remains the verified writer.
  Source component qualification only;full LRN/native/package gates stay open.

### Interrupted rule repair recovery - 2026-10-29

- Hold pending rule repair/restore work and offer explicit validated rollback
  through the existing Automation panel. Preserve newer records and failed
  evidence;show phase/elapsed activity and finish safely before closing.
  Qualified only with generated unbound source stores;native/enrolled recovery
  remains held. No full LRN,application-version,package or release claim.

### Reviewed projection-repair proof - 2026-10-29

- Refuse rule repairs when supporting defaults,user rules or System Knowledge
  change after review,including refreshed proof under the same candidate ID.
  The parent applies the frozen review;backups and semantic Undo remain.
  Source component qualification only;interrupted recovery/native/package gates
  remain open. No full LRN milestone or application-version checkpoint is declared.

### Legacy rule-meaning guidance - 2026-10-29

- Add exact migration Help/F1 and offline guidance,guard reading before proposal handoff,and retain one detached checked-meaning decision. Give the before/after example more space. Existing parent apply/restore stays authoritative;temporary source checks only,native/package acceptance remains open.

### Legacy rule-list guidance - 2026-10-29

- Add list-specific Help/F1 and offline guidance. Reading guards precede Save List;confirmed saves lock the draft and Finish/Close acknowledges once. Failed saves retain correction and explain Cancel/reopen. Temporary source flow only;native/package qualification and two baseline corpus-check findings remain open.

### Automatic rule guidance - 2026-10-29

- Add exact Help/F1 and offline rule-authoring guidance. Reading vetoes precede rule saves;confirmed publication locks the editor and Finish/Close acknowledges it without saving twice. Temporary source-store checks only;native/package acceptance remains open.

- Local SwarmUI preset setup now offers focused offline Help, protects reading before save/Close, and waits for source reads to stop safely. Confirmed saves lock all setup controls and Finish closes without another save. Source-qualified only; native/package acceptance remains open.

### Character and Outfit setup guidance - 2026-10-29

- Add role-specific Help/F1 for saved owner details,optional image evidence and retained copies that need fresh review. Reading preserves authored choices and preflights Save/Close before search/session effects. Reuse the canonical save with scoped activity and a locked,known-saved completion state across all authored tasks. Generated temporary Knowledge/source checks only;actual libraries,images,models,native and package acceptance remain open.

### Image setup guidance and saved completion - 2026-10-29

- Add exact Help/F1 for chosen saved text,uncertain image suggestions and recorded settings. Reading preserves the reviewed setup and preflights Save/Close. Parent-owned local saves show scoped activity and retain confirmed publication separately from closing,including terminal delivery during shutdown. Synthetic source/temp-store evidence only;actual image analysis,native entry and packaged acceptance remain open.

### Manual setup guidance and guarded save - 2026-10-29

- Add exact Help/F1 for authoring reusable generation setups, with optional settings and deliberate blank-negative intent. Reading preserves the reviewed draft. Resolve notes/search before saving; show local-save activity and elapsed time, and acknowledge a saved setup separately from finishing its dialog. Source-component checks use temporary stores;native entry,real resources and packaged acceptance remain open.

### Caption comparison contextual Learning source - 2026-10-29

- Add exact Help/F1 for blinded caption review, memory modes versus token limits, per-sample reveal, and deliberate Close. Reading preserves supplied captions and review state;no score,preference-save,aggregate Copy or model execution is implied. Source-component evidence only;actual Setup/model/native/package acceptance remains open.

### Caption comparison temporary-state cleanup - 2026-10-29

- Clear temporary caption/path/preview references when the comparison dialog closes successfully, including when its Qt parent keeps the dialog alive. Retain the comparison while reading notes or search refuse Close. Explicit privacy discard stays unconditional. Verified with fabricated source-component comparisons;native Setup/model execution and secure memory erasure remain unqualified.

### Installed-AI result review Learning source - 2026-10-29

- Add exact Help/F1 for temporary model-result ratings and deliberate aggregate Copy. Preserve session/reviews while reading refuses normal Close;retain unconditional explicit privacy discard. Privacy capture masks output and restores configured image protection,not an all-images-hidden guarantee. Synthetic source-component evidence only;no model/resource execution or native clipboard qualification.

### Destination chooser contextual Learning source - 2026-10-29

- Add local Help/F1 that reuses the existing Move article. Preserve destination,naming and reading notes/search before returning Review Move. No new article or context ID. Source component evidence only;actual Dataset preview,providers,transfers and package qualification remain open.

### Image-library filter contextual Learning source - 2026-10-29

- Add exact Help/F1 for the first-library and app-wide All/subset filter states. Preserve checks and reading notes/search before publishing either Apply scope or the folder-handoff request. Source component evidence only; real Root/settings/folder selection and package qualification remain open.

### Named-library definition contextual Learning source - 2026-10-29

- Add exact Help/F1 for Name, Folder, Type and Share safety, keeping definition Save distinct from transfers. Preserve drafts and reading notes/search before publishing the candidate profile. Source component evidence only; native Setup, real settings persistence and package qualification remain open.

### Global description ignore contextual Learning source - 2026-10-29

- Add exact Help/F1 explaining incoming-only ignore policy and search-hidden checked restoration. Preserve reading notes and physical search work; retain checked state on failed saves and show truthful explicit retry results. Source component evidence only; native/settings-storage/package qualification remains open.

### Preferred-description pending feedback source - 2026-10-29

- Show phase, selection scope and elapsed time before preview/Apply waits, using shared indeterminate activity when totals are unknown. Preserve actual image totals, cancellation/drain and note authority; stop feedback on physical completion/failure. Native/package qualification remains open.

### Preferred-description contextual Learning source - 2026-10-29

- Add exact Help/F1 for attribution holds, eligible Apply and exact saved-history review. Preserve reading notes before cancellation/Close and retain physical task drain. Synthetic source evidence only; native Root and clean export/package acceptance remain open.

### Prompt preset contextual Learning source - 2026-10-29

- Add exact Prompt Presets and Wildcards Help/F1 guidance, preserving preview, model binding and separate save/execution authority. Guard editor and parent shutdown before reading-note loss or obsolete close continuations. Source component route verified through Generate to Apply; native Root and clean export/package acceptance remain open.

### Instructional owner completion source - 2026-10-29

- Include legacy Help search in the existing owner Close preflight, retaining originating drafts/results until physical search return and explicit retry. Record the finite Help-producer inventory without claiming universal context coverage. Source-only checks; native shutdown and clean export/package remain open.

### Components contextual Learning source - 2026-10-29

- Add exact Components Help/F1 guidance for Install or Repair, Offline Transfer and Technical Inventory. Keep reading distinct from acquisition, executable and pack decisions; protect descendant notes before setup Close effects. Source components only; native service/operations and clean export/package acceptance remain open.

### Fast Storage contextual Learning source - 2026-10-29

- Add a versioned Fast Storage guide and exact Help/F1 scope to the existing policy editor. Preserve ordinary/advanced drafts and guard descendant Learning notes before Folder Locations completion. Source-only evidence; real settings/cache, native Root and clean export/package acceptance remain open.

### Passive notice Learning entry source - 2026-10-29

- Add opt-in Root Notice Help for warning/error footers, opening existing general troubleshooting. Preserve exact notice text, reading queries and notes. Source components only; native Root/global-shell and clean export/package acceptance remain open.

### Problems Learning guidance source - 2026-10-29

- Add Problems Help/F1 with a dedicated versioned offline recovery topic. Explain Edit, Generate, Location History and Organize as separate reviewed choices; preserve the previous24 articles. Source guidance only; native recovery, full contextual coverage and package qualification remain open.

### Learning guide completion source fix - 2026-10-29

- Preserve child Library notes and physically running local Help searches before a guide finishes through Escape or other ordinary result routes. Reuse existing Close checks and require deliberate retry after refusal. Source component qualification only; native/shared-shell and package acceptance remain open.

### Learning plain-owner completion source fix - 2026-10-29

- Preserve child Learning notes and physical work before plain section-dialog completion. Reuse the existing guard for Feedback owners without adding Feedback controls to other dialogs. Source qualification only; native owner workflows and packaging remain open.

### Exact Learning page context source fix - 2026-10-29

- Preserve exact Learning context when workspace Help includes additional guidance such as the image-badge legend. All nine page headers supply explicit workspace IDs; original guides and drafts stay unchanged. Source component fix only; native Root/pages and package acceptance remain open.

### Focused Learning F1 source routing - 2026-10-29

- F1 selects explicitly bound inline Help within the focused section, then retains the existing page fallback elsewhere. Five existing guides and Learning topics are reused; working drafts stay unchanged. Source component qualification only; native Root/owners and package acceptance remain open.

### Learning note lifetime source fix - 2026-10-29

- Keep inline workflow dialogs open when a Learning Library note refuses to close or its save/read work has not finished. Preserve failed-save drafts and the original completion result; resolve Help and retry the original action. Source fix only; native owner and package qualification remain open.

### Inline Learning guidance source - 2026-10-29

- Open dedicated guidance from Related Tag Suggestions, the image editor, Move to Library and AI description/tag-model Help. Keep each original guide available, preserve all prior articles and show an honest fallback for unknown contexts. Source joins only; normal-page and package qualification remain open.

### Learning Library connected source - 2026-10-29

- Connect offline topic reading, filters, related topics, personal notes and saved reading, with reviewed Learning Pack transfer and scoped recovery. Existing Help opens the relevant guidance; the Library has its own guide and F1 route. Preserve unsaved notes through failures and Close. Source candidate only; complete contextual, normal-entry and package qualification remain open.

### Learning Library content and storage source - 2026-10-29

- Add a dated offline instructional cohort with explicit AI authorship/source editorial review, plus canonical safe Learning Pack transfer and separate notes, bookmarks and reading history. Preserve shipped content, prior revisions and user state through guarded updates/recovery. Source services only; connected UI, complete contextual and package qualification remain pending.

### Local Help search progress source - 2026-10-29

- Show the active guide scope, elapsed time and honest unknown-total activity while local Help searches or stops. Keep cancellation and Close feedback until the original worker drains; preserve queries, exact results and explicit retry. Source candidate; normal-root and package acceptance remains open.

### Local Help provenance source - 2026-10-29

- Disclose exact selected-guide source, revision, author/reviewer, license and declared applicability on demand. Keep unknown dates explicit, show actual recorded as-of dates and allow keyboard reading of long details. Source candidate; root/F1, CJK font and packaged acceptance remain open.

### Image detail review source: occurrence fact context - 2026-10-29

- Show existing confirmed facts for the selected occurrence with a bounded summary and optional full disclosure. Explain when facts do not distinguish owners; preserve explicit selection, scope and separate Save. Source candidate; visual recognition/full workflow/package qualification remains open.

### Image detail review source: consistent pre-staging refusal guidance - 2026-10-28

- Explain preparation and changed-binding/policy refusals with the existing recovery summary and full reason disclosure. Keep cancellation and errors after possible staging distinct; no automatic retry or repair. Source candidate; full workflow/package acceptance remains open.

### Image detail review source: failed-read recovery guidance - 2026-10-28

- Explain that a failed observation added no detail, retain its exact reason in More Status, and describe explicit recovery without automatically retrying or discarding a draft. Source candidate; full workflow/package acceptance remains open.

### Image detail review source: clear local action hierarchy - 2026-10-28

- Emphasize Review Details for one selected Tag and keep Set Context secondary. Preserve existing multiple-selection gates, scope, cancellation, Undo and separate Save. Source candidate; full workflow/package acceptance stays open.

### Shared Tag selection source: reliable selection mark - 2026-10-28

- Use the standard Qt Apply icon for selected Tag chips so feedback does not rely on a font check glyph. Preserve existing selection, focus and accessible state. Source candidate; full workflow/package qualification remains open.

### Image detail review source: explicit occurrence guidance - 2026-10-28

- Label the exact-occurrence choice and explain that other occurrences stay unchanged. Preserve explicit choice before adding a detail, existing Undo and separate image Save. Source candidate; full F1/journey/package qualification remains open.

### Image detail review source: accurate retained Close hints - 2026-10-28

- Explain that closing waits for recent-Tag saving rather than interrupting the write, and restore the ordinary Close hint after completion. Other progress callers retain their existing stop wording. Source candidate; full journey/package qualification stays open.

### Tag chip source: stable readable theme defaults - 2026-10-28

- Keep selected Tag labels readable after focus and busy/re-enabled states by using canonical application theme defaults. Preserve explicit Tag color choices and existing selection/Save behavior. Source candidate; full F1/journey/package qualification remains open.

### Image detail review source: retained preference saving - 2026-10-28

- Save recent/favorite Tags after detail review without blocking the editor on storage waits. Keep separate image Save/Undo, show guarded explicit retry after failure, and wait for preference publication before Close. Source candidate; full UI, package and deployment qualification remain open.

### Image detail review source: foreground scale correction - 2026-10-28

- Keep full native lifecycle evidence on the existing worker and use an immutable review projection so opening detail choices avoids repeated large-payload decoding. Source candidate only; remaining refresh, visual, Save, package and deployment qualification stay open.

### Training source: review and retry action emphasis - 2026-10-28

- Match primary-action emphasis to required review, failed draft-save retry and package readiness; preserve existing choices, authority and recovery. Source-only checkpoint; connected typed handoff and full UI/package qualification remain open.

### Encyclopedia source: reviewed completed user import restore - 2026-10-26

- Add explicit completed-import choice, complete bounded before/current comparison and whole-import confirmation through the existing native inverse and retained worker.
- Preserve exact receipts, later-correction refusals, interrupted recovery and native saved versus actual Reader refresh outcomes; explicit Reload never repeats Restore.
- Source light/dark small/larger/1080p, saved/reopen/Close and recovery checks pass. Correct shared saved-open context rendering. Original compiled/package/live qualification remains open; no release version or installed artifact claim.

### Manager source 0.6.9 reader visibility correction - 2026-10-25

- Keyboard focus reveals the complete Tag connection review reader in smaller windows while action, recovery and status controls remain accessible.
- Corrected exact-size regression fixtures and clipping guard;191 focused tests and small/larger original native routes pass scoped visual acceptance. Qualified source is pushed; full journey/package gates remain open.

### Developer tooling: finite keyboard reader witness - 2026-10-26 UTC

- Add explicit measured-reader traversal, text/focus/start/end/preservation guards and admission negatives, reusing the existing original keyboard recipe.
- Focused/native technical checks pass; actual reader is clipped to71/190 logical pixels despite internal max0. L1/L2A remain incomplete and unpublished; L3 owns one pane correction. Application bytes/version are unchanged.

### Developer tooling: measured viewport candidate - 2026-10-26 UTC

- Add one explicit 1280x720 keyboard recipe with per-capture client/screen/DPR/pixel checks and negative admission/oracle tests. Application bytes/version are unchanged.
- Focused and native technical checks pass; actual returned-review legibility fails at this size. Keep SUITE-05L1 incomplete and this candidate unpublished; bounded stock-keyboard reading work follows under L2A.

### Developer tooling: bounded keyboard connection review - 2026-10-26 UTC

- Add a finite actual-focus keyboard review/return recipe with pinned synthetic inputs, negative oracle guards, exact saved-byte preservation and normal retirement evidence.
- Fix its observer Close snapshot binding; retain failed evidence. Focused tests and one native route pass. Application bytes/version and broader journey/scale qualification are unchanged.

### Manager 0.6.8 plain Apply cancellation helper - 2026-10-25

- Explain possible pre-start cancellation and waiting for work already started, retaining saved changes and available recovery information. Operation behavior and guards are unchanged.
- Focused checks, readable dark/light source UI review and saved-open/normal Close smoke pass. Full journey and packaged qualification remain open.

### Manager 0.6.7 catalog/draft hierarchy - 2026-10-25

- Show accepted catalog context before optional connection draft editing. Reuse the shared disclosure while preserving fields, review/approval, selection and explicit connection authority; clarify first-use connection guidance.
- Focused and original saved-open/keyboard roundtrip source checks pass with saved-byte preservation and normal Close. Full journey and packaged qualification remain open.

### Manager 0.6.6 connected-result guidance - 2026-10-25

- Connected Tag catalogs offer guidance consistent with existing observations, approved receipts and recovery authorization. A late Cancel plainly explains the retained saved connection.
- Focused result-matrix and original saved-open/late-Cancel source checks pass. Full journey and packaged qualification remain open.

### Manager 0.6.5 saved-open feedback - 2026-10-25

- Show truthful saved-open activity and elapsed time; keep existing safe Cancel usable while pending mutations and foreign/closing work remain guarded. Cancellation requests wait for original settlement.
- Extend the finite harness with original pre/post-start Cancel routes, exact saved/draft preservation and process retirement. Focused and dark/light native source checks pass; full journey/package qualification remains open.

### Manager 0.6.4 source action reachability - 2026-10-25

- Catalog Preview, reviewed approval/Apply and selected import recovery stay visible while settings and details scroll. Existing shared Review details disclosure retains keyboard access and draft/approval guards.
- Focused, dark/light original-entry Apply/reopen, saved-byte and normal-Close checks pass. This is a source-only bounded UI checkpoint; broader journey, slow-phase and packaged acceptance remain incomplete.

### Manager read-only Close recovery regression - 2026-10-25 (developer tooling)

- Add pinned original-entry cancellation-before-admission and deadline/visible renewed-Close cases to the existing finite harness. Require final policy acknowledgement separately from actual process retirement and exact saved-byte preservation.
- Both native cases pass. Application bytes/version are unchanged; full journey and packaged acceptance remain incomplete. Return to the existing parent acceptance reconciliation rather than repeating diagnosis.

### Manager observer failure cleanup - 2026-10-25 (developer tooling)

- Retain observer failures once, bypass expired route deadlines during cleanup, and wait for original drain before one guarded Close. Rejected Close checkpoints once without retry or force-exit.
- An explicit original-entry negative cleanup test passes while its recipe stays failed. Application bytes/version remain unchanged; the independent cancelled-open Close incident stays under SUITE-05E2.

### Manager connected catalog context - 2026-10-25

- Source Manager `0.6.3-alpha.1` shows accepted native source/catalog folders separately from the editable connection draft. Open saved connection preserves that draft and its creation choice.
- Focused and original-entry context/saved-byte/normal-Close checks pass. A separate cancelled-open Close hold exposed by failed test cleanup remains under SUITE-05E; full Manager and packaged acceptance stay incomplete.

### Manager personal catalog preservation recipe - 2026-10-25 (developer tooling)

- Add an admitted original-entry Apply route with a nonempty personal native record, unknown fields, exact-byte checks and separate-process saved reopening.
- Guard the existing native read lock narrowly; retain failed evidence. Application bytes/version are unchanged. The preservation witness passes; broader Manager journey review stays partial.

### Manager connection-refusal guidance - 2026-10-25

- Source checkpoint `0.6.2-alpha.1` directs a failed connection review back to source/folder/creation controls and the enabled Review connection action. It preserves stale/pending and saved-write guidance.
- Eleven focused checks and an original-entry Windows refusal/Close pass; bounded settled-status review accepted. No new binary or whole-journey acceptance. SUITE-05B2 tracks the missing nonempty personal-data preservation witness after successful Apply.

### Canonical Manager catalog acceptance recipe - 2026-10-25 (developer tooling)

- Add a pinned, opt-in original Manager source-entry stale-review recipe with pre-mutation admission, fresh audited profiles, real captures/JUnit and original owner cleanup.
- Correct exact JUnit matching for literal-dot paths while refusing wrong modules. Preserve full-journey review limits and skip native runs without explicit admission; application version/bytes are unchanged.

### Manager stale-review guidance - 2026-10-25

- Manager source checkpoint `0.6.1-alpha.1` directs stale reviews to refresh and a fresh review; selected recovery guidance requires an observed pending import receipt.
- Preserve saved-write warnings against applying again. Focused checks and both affected Windows source states pass; full journey and compiled release acceptance remain separate.

### Original Manager catalog transaction evidence - 2026-10-25 (developer qualification)

- Exercise original non-demo source entry through visible connection/Apply, saved reopening, stale protection and selected interrupted recovery with audited generated catalogs and normal owner drain.
- Retain partial journey review and register narrow stale-guidance and runner-provenance follow-ups. No application behavior or binary release changed.

### Organizer exact source qualification - 2026-10-25 (developer checkpoint)

- Publish the default-free Organizer 0.4.8 source checkpoint after 72 isolated focused tests and exact package-source/inventory checks; preserve explicit omitted companion and acceptance limits.
- Close SUITE-04's selected startup/package boundary, retaining failed evidence, generated-profile recovery and unavailable real repair separately. No new binary release or application change.

### Fresh Organizer startup observation - 2026-10-25 (developer tooling)

- Require the deferred visible onboarding branch and saved Skip result before fresh probe acceptance; title readiness alone is insufficient.
- Label skipped setup and process-attempt counts explicitly, without claiming complete component readiness. One fresh host run passes; application/package inputs are unchanged.


### Organizer relocated-profile acceptance - 2026-10-25 (developer tooling)

- Add receipt-bound generated-profile reopen admission, stale/reparse guards and loaded/saved settings checks to the existing packaged probe.
- Verify one retained package at a relocated path with ordinary Close. Retain managed-sandbox process-launch failure separately from the passing host run; no application release or runtime rebuild.


### Organizer selected runtime guidance - 2026-10-25

- Organizer `0.4.8-alpha.1` explains missing, unreadable or invalid selected runtime policy files with the selected profile/root and truthful repair availability, without exposing the raw exception. Missing repair tools refuse explicit requests before process launch.
- Preserve interpreter admission and normal validation behavior; no automatic repair, policy inference or runtime installation.


### Organizer admitted ExifTool binding - 2026-10-25

- Organizer `0.4.7-alpha.1` passes the admitted runtime tool to the canonical dependency service. Guided Setup retains that service context through initial inspection, refresh and its existing benchmark queue.
- Keep explicit configured tools and full-app defaults unchanged. Missing selected tools cannot silently fall back to system PATH. Local package qualification and source publication remain separate gates.


### Organizer extracted-entry harness - 2026-10-25 (developer tooling)

- Observe finite loaded source inputs for stock package preparation and add an isolated bundled-interpreter startup/Close probe with synthetic profiles, target-widget captures, saved-state and worker-drain evidence.
- Fail acceptance on blocked subprocesses or uncaught callbacks even after a clean Qt exit. Current package qualification remains blocked by ExifTool selection outside the admitted runtime; no application release.


### Organizer source startup harness - 2026-10-25 (developer tooling)

- Add an opt-in actual source-entry startup/Close recipe with guarded synthetic profiles, saved-state and worker-drain evidence, plus focused error-contract checks. Retain source/component and package qualification separately; no application release.

### Delayed Reader progress harness - 2026-10-25 (developer tooling)

- Add an opt-in exact-source Qt review for delayed phase/activity, cancellation, reconciliation and synthetic recovery in light/dark themes. Source identity guards preserve fixture/profile boundaries; no application release or packaged timing claim.

### Packaged Reader return acceptance - 2026-10-25 (developer tooling)

- Add an opt-in original-bound packaged pytest recipe with actual JUnit, visible-control readiness, target-only captures, saved-context/catalog checks and normal process retirement.
- Confirm existing finishing feedback without a new progress implementation; retain failed readiness attempts and keep full journey review limitations explicit. No application release or version change.


### Acceptance capture isolation - 2026-10-25 (developer tooling)

- Replace the unsafe stock screenshot path with original-bound target-window surface capture, without desktop-copy fallback or input injection.
- Refuse native file dialogs and foreign/changed windows; preserve target DPI coordinates and validate PNG evidence. Synthetic occlusion and actual Qt capture pass separately from full application acceptance.

### Suite harness infrastructure - 2026-10-24 (local verification tooling)

- Map suite areas, existing source suites, standalone components and UI journeys to their accountable harnesses; fail on missing routing and unsafe references.
- Keep source, native, packaged, visual and hardware evidence separate. Image-generation, local-AI and Model Chat live recipes remain explicit roadmap gaps.
- Retain checkpoint timeout-cleanup failures and stop subsequent checks without automatic retries. This is not an application release or suite acceptance.

- Make Tag removal entry scannable, with an explicit Review Affected Images action and honest image-change consequences. Saved and failed reusable-Tag removal now retain visible saved-image counts and distinguish Category Undo from image-fact restoration. A synthetic visible-control journey verifies cancellation, native saved completion and reusable-Tag save failure; large-batch and restart continuation remain incomplete.

- Keep completed image Tag removals available for review when their saved
  history or current image data cannot be verified. Do not report them as ready
  for reusable Tag removal while that verification is held.

- Keep automatic Character Knowledge setup and reviewed Tag links protected
  while related rule recovery is pending. Background setup retains the exact
  profile; a held setup leaves the saved Tag intact and explains how to retry.

- Preserve checked Future Defaults proposals when related rule recovery prevents
  applying them. Promotion now retains the actual profile's protection through
  rollback and final completion publication.

- Keep Other Names, Base & Composition, and Constraints saves and Undo protected
  while related rule recovery is pending. Refuse mismatched Knowledge profiles
  before writing, and retain protection through verified reload and completion.

- Keep empty Tag Details examples compact: show one useful status instead of a
  repeated message, blank gallery and disabled Dataset action. Matching examples
  still provide the same cards, paging and Dataset access.

- Keep Broader Tag and Also Means batch saves and Undo protected while related
  rule recovery is pending, including verified reloads and completion handling.

- Preserve Allowed Details drafts and saved authority when related recovery
  blocks a save or Undo. Unconfirmed saves show review guidance without promising
  that nothing was written.

- Keep reusable Tag creation, Undo and recovery blocked while related rule
  recovery is pending, without changing saved Knowledge or operation history.

- Explain held Knowledge Pack recovery before startup exits, with an optional
  copyable diagnostic and clear guidance to preserve recovery records.

- Make Knowledge Pack reviews easier to scan: inspect Needs attention separately,
  read full selected consequences, and keep whole-pack scope explicit. Imports
  that cannot be confirmed preserve diagnostics without promising unconditional
  rollback.
- Recover interrupted Knowledge Pack imports only from verified backups and
  exact before/after states. Preserve newer or uncertain changes, resume partial
  restoration safely, and block another import while recovery needs attention.
- Build and verify Knowledge Pack exports before replacing the selected ZIP.
  Failed exports preserve existing packs; files created during a new export
  are not silently overwritten.
- Refuse Knowledge Pack export while related rule recovery is pending, keeping
  the selected output untouched and avoiding a misleading success message.
- Keep Knowledge Pack import and interrupted-import recovery blocked while
  related rule-conversion recovery is pending.
- Retain rule-recovery save protections when applying Review decisions,
  including detached save results and rollback after a failed save.
- Read the full selected Training finding beside its correction action, without
  resizing narrow table columns. Long titles wrap in a bounded summary; exact
  evidence remains in the candidate table.
- Keep your pending Review answer and category after a recovered save failure.
  Retry without re-entering valid choices; changed categories or known Tags
  require a fresh selection instead of silently substituting another option.
- Identify completed Fast copies by model names instead of hashes. Put Archive
  preservation, pin-release and compatibility limits first; exact preparation
  receipts and paths remain available in one details view.
- Name image-save Metadata decisions explicitly: Continue Save or Return to
  Editor keeps the pending-save consequence clear. Ingest's optional update
  instead offers Update Metadata or Skip Metadata without undoing saved data.
- Keep Training review navigation and actions visible while scrolling long
  setup details. A concise goal/scope header replaces repeated status blocks;
  exact provenance and saved-draft differences remain in Manifest Preview.
- Keep your customized Training review open when package-destination selection
  is cancelled or preview cannot start. Retry with the same unsaved choices;
  only successful preview submission closes the review.
- Identify saved Fast-storage operations by their recorded model filenames,
  state, time and unique reference. Show interrupted work first and page older
  history without reading model files or changing recovery approval.
- Keep interrupted-package recovery usable when background work cannot start:
  show the search failure beside restored location and exact-receipt choices,
  allowing a deliberate retry without closing the finder or changing files.
- Refresh saved Add Images counts after exact-family recovery, so completed
  families no longer appear to need recovery. Continuing untouched images
  still requires a separate fresh review and approval.
- Name interrupted training-package recovery by its actual consequence:
  remove incomplete staging, finish publication, or finalize the receipt.
  Require fresh review if the phase changes, keep original images untouched,
  and offer Return to Saved Drafts after verified cleanup without rebuilding.
- Review every planned Training TXT result with paging, search and result
  filters. Read the selected exact caption and target without changing export
  scope; separate destination and protection details into labeled rows.
  Keep export completion, cancellation and recovery status visible when
  returning to Caption Review instead of publishing only to a hidden header.
- Simplify Prepare Images with clear AI Analysis choices and optional reuse
  and confirmation tuning. Keep effective Force and vote choices visible
  when tuning is collapsed, without changing one-run or saved-default behavior.
  Separate scope, unchanged source files, AI work, prior coverage and reuse into
  readable lines rather than joined paragraphs; keep estimates distinct from
  remaining work and prior coverage distinct from freshness.
- Prevent restoring shipped settings while rule recovery is pending, and
  explain a refused restore without incorrectly claiming that files were recovered.
- Review setup exports before writing a new file, with prompt sharing explicitly
  opt-in. Export literal text and basic settings as SwarmUI preset JSON; model,
  Remix and finishing choices stay native-only rather than being silently lost.
- Find local Help by named topic or search within the guide, with visible
  previous/next matches and no-match recovery. Clarify caption review, model
  folder save scopes and the supported SwarmUI preset-combination route.
- Make Dataset caption-rule review easier to follow with a concise result
  summary, a named Read Problems view, exact-image correction and same-scope
  retry. Keep optional filters one disclosure away. Preview now excludes rules
  requiring manual review and distinguishes hidden effects from no changes.
- Show the current caption-preview recovery or completion notice in the footer
  instead of leaving a previous library scan message as the visible result.
- Restore verification checkpoint admission by assigning optional AI runtime
  import checks to the Setup/AI suite. Clarify safe interruption checkpoints
  and ordinary-work evidence for development-agent model routing.
- Refresh development-agent guidance for GPT-6.1 Sol and the September 29
  OpenAI updates, including supported routing, API/client boundaries,
  retired-model guidance, and targeted image-evidence re-evaluation.
- Hold bound duplicate-Tag identity merges, their rollback, and direct
  interrupted recovery behind pending rule-conversion admission before any
  backup or global Knowledge write. Cross-store rule Save remains unavailable.
- Hold Category Workspace save and rollback, detached reload, and direct
  interrupted recovery behind the same pending rule-conversion admission as
  System Knowledge. A pending conversion now refuses before category backups
  or writes; cross-store rule Save remains unavailable.
- Pair each selected image in the SDXL training-package review with its exact
  caption and a guarded read-only image preview. A changed or missing packaged
  image or caption is held for re-verification; source Image Knowledge and the
  frozen package remain untouched.
- Lead the SDXL trainer preview with its training goal, exact image roles and
  next caption-review step. Keep unverified user decisions visible while moving
  the full technical readiness list one disclosure away; direct image review
  opens an exact packaged caption without changing training data.
- Open Trainer Setup from a prepared training run even when Setup has not been
  visited yet. On that first visit, name the existing-trainer route directly;
  returning keeps the selected image/caption package and pending run choices.
- Return from a verified local Trainer Setup save to the pending training run
  with its choices intact and a visible, separate Use Saved Training Setup step.
  Refresh the shared footer at that handoff so it does not retain an old status.
- Keep an entered training run name and output folder when loading a saved local
  trainer for SDXL or Anima. After SDXL preparation, lead with Review Training
  Run instead of offering a redundant second preparation action.
- Add a read-only semantic plan for one guarded Rules type change: a reviewed
  literal User training-projection rule can be compared with its proposed
  System Knowledge form without writing either store. Cross-store Save remains
  unavailable until production recovery and admission are complete.
- Fix structured reusable Tag template approval's semantic read-back so a
  reviewed pattern can save and reopen. Keep approval limited to a disabled
  template for image identification and training-caption preparation, clarify
  rollback feedback, and put the saved list and concise guidance first.
- Split Build Reusable Tags into named Pattern and Limits tasks, keeping
  validation and Preview visible. Explain its reviewed-vocabulary role in
  image identification and training captions without implying it tags images.
- Show missing image Tags as a preparation need rather than a red data problem
  in Ingest and Dataset. Keep true conflicts red, pending findings reviewable,
  and training readiness unchanged; adapt safe cached card states on restart.
- Keep a verified Generate result in view when Ingest lacks its Incoming Images
  folder. A contextual folder action opens only that saved preference, then
  requires a deliberate fresh Send; no image is imported by saving the folder.
- Make stopped or failed Models folder reviews show their reason and direct
  Retry Folder Review / Choose Another Folder actions, without an empty
  assignment grid or misleading scanning message. Retry still requires a fresh
  review and separate registration approval.
- Give Anima's missing saved-trainer state the same guarded Trainer Setup return
  as SDXL. Keep the run destination visible, place manual software folders one
  disclosure away, and show a local repair action without starting preparation.
- Separate Trainer Setup's advanced software, offline-transfer, recovery and
  license tasks; keep exact generation export/rollback choices together and
  offer a direct Recovery route after a failed review. Summarize export scope
  without a long JSON/path block while retaining the exact path in plan details.
- Separate Models' placement/retention review from successful-use history, with
  task-local confirmation and preserved unsaved choices across a separate save.
  Align the advanced storage button label with the shared UI style.
- Clarify that Get Upscaler Models installs local ESRGAN AI Upscale resources;
  generative upscale is a separate one-image Resize-to-Generate workflow with
  its own model and runtime review.
- Separate Generate Advanced into Reusable Prompt Text and Full Request JSON
  tasks, keeping each Apply/Discard choice with its own pending work while
  preserving the same saved image draft.
- Keep an unfinished local Training preparation open while its user visits
  Trainer Setup and explicitly returns. Missing saved trainer selections no
  longer appear available, incomplete requests cannot begin preparation, and
  expert software paths remain in Advanced.
- Split Tag Details relationships into named, content-sized tasks, remove a
  redundant two-line Details toggle, and keep an unsaved Tag draft intact if
  the separately saved Allowed Details policy is refused. Policy feedback now
  names the separate Save Tag boundary.
- Separate Guided Setup's Locations step into Image Libraries, Incoming &
  Recovery, and AI Model Folder tasks under its existing single checklist Save.
  A failed validation selects the field to correct; edits mark prior checks stale.
- Keep Video's exact submitted-job recovery available after editing a new draft.
  Recovery uses the original job context without submitting the edited draft, and
  gives way to result actions once the old job is verified.
- Separate Rules' Export Content and File Protection into named destinations.
  Export changes retain their explicit Save while file-protection mode changes
  state that they save immediately; search and contextual handoffs reach each task.
  A successful export-save retry clears its superseded failure notice.
- Give Review Center a direct Choose Libraries action when saved questions are
  outside the included scope. Cancelling keeps the scope unchanged; applying a
  selection refreshes the current Review page without deciding any question.
- Give Describe Images separate Description Style and Model & Device tasks.
  Switching retains pending choices under the same Save AI Configuration;
  Setup search and image-description setup open the relevant task directly.
- Keep a legacy/template Rule draft open when it needs a missing literal Tag.
  Create one Tag through canonical Tag Details, then return for a separate Rule
  Save; cancelling either editor leaves the other authority unchanged. The
  unsupported cross-store rule conversion remains blocked.
- Split Character/Outfit setup into Saved Details, Image Suggestions, and Edit
  Setup tasks with independent scroll areas. The name and Review action remain
  visible, copied details open the editable task, and exact model controls stay
  available there without crowding source selection.
- Split Create Generation Setup from Image into Prompt Text, Image Suggestions,
  and Models & Settings. The selected source, review status and Save action
  stay visible while choices persist between tasks; exact model controls remain
  available within the model task.
- Separate Components & Downloads into Install or Repair, Offline Transfer,
  and Technical Inventory. Setup search selects the right task; contextual AI
  setup still opens focused, and rejected offline packs retain an explicit
  retry path without changing the installed model.
- Make older retained trainer setups reachable from Setup's Advanced Recovery
  section with bounded pages and full generation IDs. Rollback and export still
  require their separate exact review; browsing does not activate a trainer.
- Split the local SwarmUI preset importer into Source Presets, Model Matches,
  and Reusable Setup destinations. Choosing a source opens the editable setup;
  optional exact matching and source recovery remain one click away without
  mixing all three tasks in a long scroll.
- Restore preparation test fixtures to the current Ingest/Dataset setup-return
  contract, so fingerprint and cache-only checks exercise the real call boundary.
- Split Prepare Images into named Preparation Steps and Duplicates destinations.
  The duplicate choices remain summarized beside the fixed Start and Save
  Defaults controls; switching destinations preserves one-run choices.
- Separate Generate's new Alternatives group form from saved-group review.
  Reopening a group now shows its own summary and candidates without presenting
  unrelated unsaved comparison choices as if they governed that group.
- Separate Anima run review into Local Setup, Training Settings and Model
  Preparation. An interrupted resource preparation now opens its protected
  recovery controls directly, without scrolling past unrelated settings.
  Package-locked values remain available under Fixed Package Settings while
  the two adjustable run options stay visible.
- Separate Generate Video's request/output, registered models, and local runtime
  setup into named destinations while retaining one draft and the independent
  local-setup save. Contextual setup and model-recovery shortcuts select the
  relevant destination before focusing a control.
- Keep Generate result actions and protected previews bound to the explicitly
  opened recent job. Switching jobs now clears stale pixels, holds actions
  until recovery, and keeps the job selector above the preview.
- Split local SwarmUI setup into Connect, Run, Models and Maintenance tasks;
  keep the return to an unfinished image request visible across task changes.
  Setup search opens the relevant task instead of a long mixed action list.
- Split Training Run and Evaluate into named goal-led tasks. Empty Experiments
  now returns directly to Prepare Training; filtered-empty results clear their
  filters without obscuring saved runs. Prepare-only catalog guidance no longer
  appears on Run or Evaluate, while active work remains visible.
- Make Training Setup's saved-plan review scannable: compare setting, request,
  and state in one table; inspect full reasoning and corrections for the selected
  row; separate workload, storage, and unmeasured limits.
- Add a synthetic, isolated two-store rule-conversion recovery prototype while
  keeping cross-store edits unavailable until production admission is complete.
- Hold detached Tag Details saves before backup or write when rule-conversion
  recovery is pending, matching the native System Knowledge writer.
- Stop unused folder-editor labels from painting behind Setup navigation when
  its individual folder groups are presented as named tasks.
- Keep the current next step clear on a new image request; reveal named draft
  saving when work exists and group Open Draft and Export with optional file
  actions. Submission retains its review and readiness gates.
- Restore the selected comparison candidate as a separate image draft without
  losing the saved group or original request.
- Let combined SwarmUI presets resolve conflicting main-model and VAE source
  references by an explicit contributing preset and exact registered copy.
  Changing the source clears its old match; unsupported LoRA lists stay inert.
- Let a reviewed local SwarmUI preset optionally match its main model and VAE
  to exact registered copies before saving a reusable setup. Keep source names
  as local evidence, label the import's three working areas, and leave LoRA
  lists and other unsupported references inert.
- Separate contextual Folder Locations into named tasks; a workflow handoff
  opens its relevant task, retains other drafts, and reveals the responsible
  task after a failed Save.
- Give Setup's Libraries & Storage separate named tasks for image libraries,
  image folders, two history stores and resize versions, while keeping each
  folder task's Save and status in reach and preserving pending choices.
- Split Model Locations into named folder, Fast storage and analysis tasks.
  Model settings retain one shared draft and visible Save; invalid Fast
  settings lead back to that task without losing pending changes.
- Separate Add Images preview destination, readiness, and disk-space facts so
  Copy/Move decisions are easier to scan without hiding exact paths.
- Keep long status errors brief in the footer while preserving their complete
  diagnostic under More Status. Saved Add review now points to its next action.
- Make full Prepare Images' future-defaults save explicit with a checked option;
  clearing it keeps the reviewed choices for this run only. A failed save
  restores in-memory defaults and does not start preparation.
- Present duplicate-preflight scope, result, fingerprint work and Dataset
  coverage as separate scan-friendly facts; name the final action Start
  Preparation while retaining the exact-scope confirmation.
- Avoid loading ONNX Runtime to match existing AI Tag evidence. If its native
  module cannot load during new tagging, show repair and restart steps, retain
  existing results, and offer Repair alongside Uninstall for an installed
  shared AI Tag runtime.
- In Manage AI Tags, check native ONNX loading in a read-only child of the
  current Python runtime. Distinguish installed files from a verified import,
  show a repairable failure in the component row, and keep model execution
  unclaimed.
- When AI Tag native loading fails during Ingest or Dataset preparation, offer
  a direct focused Setup action after any partial result. Keep the selected
  in-session review choices, verify sources on return, and require a fresh
  Start; do not imply those transient choices survive an application restart.
  Show the observed failure in Setup and Manage AI Tags until a fresh runtime
  check replaces it, with readable component rows and one emphasized Repair.
- Clarify Model Locations' cache limit and SSD reserve, including a positive
  first-use tiered default and an advanced no-fixed-cap option that still
  enforces free-space protection. Preview where main models, LoRAs, VAEs and
  text encoders will be placed, and explain failed saves before leaving.
- Remove the redundant SwarmUI connection-details toggle on Dashboard; show
  only distinct version, update, job and resource facts inline.
- Explain how to recover when a saved Add Images source intentionally changed:
  discard all unstarted saved families, then choose the changed files through a
  fresh Add Images preview. Completed files and receipts stay intact.
- Separate the safe completed result from the next choices when saved Add
  review finds a changed source, so the recovery action is easier to scan.
- Show one actionable Add Images recovery route while a saved transfer is held;
  keep the saved-batch details fallback only when no exact recovery action is
  available. Do not present a second review dialog whose only choice is Close.
- Restore progress updates when a saved Add Images preview is reopened in a
  new Ingest page, including after an application restart.

## v0.100.0-alpha.1 — 2026-09-28

- Give a loaded Dataset search a visible Retry Search after failure, cancellation,
  or changed-scope results. Keep its query, stage, filters, selection and previous
  images while labeling those images as previous results until a retry succeeds;
  checking or unavailable libraries keep their separate recovery guidance.
- Open Tag Encyclopedia with a clear choice to find a Tag or browse categories,
  without selecting an arbitrary category or showing its edit controls and
  examples before the user chooses one. Saved search and category context remain.
- Keep online-only or otherwise unavailable Character/Outfit suggestion sources
  out of sidecar byte reads during discovery, Save recheck, and source preview.
  Local sources still use exact hashes; unavailable rows remain visible as
  excluded coverage and require a fresh review when their availability changes.
- Show a clear selection prompt in populated Models Browse until a model is chosen,
  instead of empty Notes and origins controls; show collection counts once while
  preserving folder-limit guidance.
- Let ordinary Add Images pause between image families and reopen its saved
  remainder from Ingest. A fresh exact preview retains the chosen Copy/Move
  method and folder layout; changed bytes or destinations and uncertain
  attempts hold the batch, while completed images are never replayed. Exact
  paths and an unstarted-only discard stay behind review.
- Describe a stopped Add Images transfer accurately: completed images remain,
  but an interrupted family needs review before a fresh preview. Do not imply
  the current selection can be resumed after the active image finishes.
- Keep registered-model Browse focused on search and selection, with optional
  view/folder controls and a visible way to clear a hidden folder filter.
- Recurring image ideas in a Character or Outfit Generation Setup can now show
  their own original wording and protected source examples before you copy them.
  Changed source files are held for refresh without altering the setup draft.
- Canceling a saved Generation Setup review from Generate now returns without
  leaving an unused image request. If the setup changes between selection and
  review, the temporary request closes and the user can retry from Generate.
- When a selected Video model file changes before Preview Setup, name the
  affected component and its re-selection step without losing the video draft
  or the other chosen models.
- Explain an existing Rules edit's storage change when its type, match template
  or result template changes, and keep Save unavailable until the draft stays
  with its saved authority. The original rule remains unchanged; safe
  cross-storage conversion is not yet available.

- Hold Generate checks, submission and setup saving when a visible Request value is invalid; Show Next Step reveals the field to correct instead of silently using the previous valid value.

- Make Generate's Advanced outfit selector a browse-only three-scope view; preserve checked choices, authored outfit text, pending JSON and saved-draft authority while switching groups.

- Show selected-image Tags and Descriptions by their text in Generate's optional fragment review; remove inapplicable empty controls and prevent no-op Apply from claiming a prompt change.

- Retain unapplied Generate Advanced JSON through ordinary request edits and refreshes; show its pending state, require confirmation before replacing newer choices, and allow explicit discard without losing the current request.

- Save and reopen unfinished Video ideas, including prompt-only and source-bound Animate drafts, without requiring models before saving; exact execution readiness remains separate.

- Keep unsaved model name and Favorite edits while browsing the shared picker; expose pending edits and require explicit save or discard before using a model or closing it.

- Hide Training Evaluation's template-creation action after a fixed comparison is saved or reopened; returning from Generate now points to applicable result review instead of hidden adoption controls. Until results are verified, show queue guidance instead of empty comparison previews and disabled observation fields.

- Let users explicitly place recurring image-wide setup ideas into Character traits or Outfit details; neutral prompt text remains the default and the choice does not assert image ownership.

- Limit the first Video workflow's model picker to its exact qualified Wan2.2 components; explain missing matches, reject inapplicable saved choices before runtime setup, and give reopened text/video-source drafts distinct next-step guidance while retaining expert model management.

- Offer Character and Outfit setup users a short, optional list of recurring image-wide prompt ideas when no owner-assigned starter exists; keep uncertain ownership explicit, individual evidence accessible, and reviewed save unchanged.

- Make image-guided Generate requests lead with their selected task and redraw consequence instead of a conflicting generic Intent choice; keep strength, model and output customization available, and prevent source-free reproduction without a recorded generation source.

- After organizing registered model files, show a completed-result summary and a clear return to Models instead of leaving the now-inapplicable move controls in the primary-action position.

- Lead Models Planning with training/generation goals and a compact selected-model summary; keep the existing browser and notes one optional action away, keep selection-only Verify in Local Models, and place reviewed-setup continuation beside its decision.

- Distinguish the shared footer's expandable status history from a screen's own Details controls with More Status / Less Status wording.

- Keep Video model replacement focused on search, compatible choices, current/companion selections and Use; disclose folder/view controls, exact details and model management on demand without losing pending edits or an active folder filter.

- Lead a new Generate request with the image prompt that the generator actually receives; keep planning notes and avoid instructions optional, and guide an empty prompt before model/runtime setup without losing exact saved fields.

- Keep AI Upscale model choice, acquisition and readiness visible while placing its exact file controls on demand; Preview now clearly states that it checks the selected model and runtime itself.

- Add one guided inspected-image choice in Dataset and Ingest for faithful enlargement, limited AI detail enlargement, close variation, or substantial change; preserve direct shortcuts and open only the existing protected Resize or source-bound Generate review.

- Show readable registered model names before local runtime setup in Video, with exact copyable IDs one disclosure away; keep saved draft identities and execution gates unchanged.

- Give Ingest the same compact inspected-image Image Actions entry as Dataset for edit, resize, remix, animate, and reusable setup; keep checked batch scope separate and show busy refusal.

- Offer a checkable Character appearance or Outfit clothing starter from details assigned together in recurring reviewed images; keep conflicting looks unchosen and individual evidence and custom settings optional before the existing reviewed setup save.

- Start an image-origin Remix without a recorded seed using one saved, reviewable random seed; Show Next Step now reveals a hidden exact-size field before focusing it.

- Put Remix and Animate in the Dataset inspected-image actions alongside Resize and setup creation, preserving the exact source and opening separate drafts without launching generation.

- Give a truly empty Review Center the full decision pane without redundant queue controls; retain filters, paging and Completed history whenever scoped questions exist.

- Build a reusable Generation Setup directly from selected saved Character or Outfit Tags and descriptions, even without an image library. Keep image-derived suggestions optional and separately labeled, retain authored edits when owner or image evidence changes, and review application to a separate draft.

- Hold Return to Preparation in Setup when a selected image has become unavailable; show restore-or-refresh guidance beside the Return action, retain per-run choices, and allow cancelling the source check without starting image work.

- Focus Setup Components on the AI capability requested by an interrupted image-preparation review, with the other component and offline tools one disclosure away; restore the ordinary full view on return.

- Combine supported literal text and settings from ordered SwarmUI preset blocks behind an optional review; require explicit choices for conflicting values, retain selected-source details locally, and keep unsupported resource/task fields inert.

- Keep explicitly selected Character/Outfit setup details when authored prompt text merely contains the same words; skip only complete duplicate entries and report when nothing changed.

- Keep the selected SwarmUI preset's local source and omission details with its reviewed Generation Setup; reopen them on demand after the original file is gone, while native setup export still excludes that evidence.

- Choose a managed image draft before opening its Generate workspace; cancelling, finding no drafts, or selecting changed saved bytes leaves existing work untouched, with Start New Image available from the empty list.

- Suggest repeated shared Character/Outfit clothing details even when images tag additional clothing differently; distinguish these partial looks from exact repeated sets before editable Generation Setup save.

- Focus missing-model Setup on the requested AI capability when launched from a task, with the full component and offline-transfer workspace one click away; returning still requires an explicit new Run.
- If a selected image disappears while Run AI is in model Setup, hold the run and explain how to refresh and reselect it. Ingest and Dataset now use the same initial-run wording instead of calling every attempt a retry.
- Closing missing-model Setup without installing anything keeps the Run AI choices and now explains that Run AI can reopen Setup; no analysis begins until the user explicitly runs again after readiness.

- Offer exact recurring clothing groups from reviewed Character/Outfit evidence as explicit, editable Generation Setup prompt suggestions without creating Outfit facts.

- Show Video's local setup progress before its technical form; keep exact configuration, optional model-storage tools and recovery accessible without crowding the default request.

- Keep Video's default request focused on task, prompt and a native-clip summary; disclose optional temporal and final-output settings, hide inapplicable source/draft rows, and keep long exact model identities copyable without sideways scrolling.

- Keep an initial selected-image Run AI review intact when missing-model setup opens. Returning never launches AI automatically or retains its provisional history admission; a separate Run rechecks image scope, model readiness and history storage before work.

- Keep Video Generate focused on its current step while disclosing the original advanced stage actions; surface applicable cancellation, recovery and verified results, and link retained model preparation directly to recovery.

- Open a saved video draft directly from Generate's Video landing before creating a workspace. Cancelled or invalid file choices leave existing drafts intact; valid typed requests retain exact temporal/model values, with unsupported future fields held for inspect-and-save rather than execution.

- Let Generate choose a saved Generation Setup before opening a separate new image draft. A focused browser keeps creation available when empty, avoids incidental drafts on cancel or unreadable selections, and sends the chosen setup through the existing explicit application review; in-request Apply remains available for advanced merges.

- Expose existing reviewed Character and Outfit setup suggestions from Generate's Create Generation Setup entry, with an exact searchable identity choice alongside manual authoring and no automatic generation or Image Knowledge changes.
- Keep a selected-image Prepare Images review available when an AI model needs Setup: Components opens with a model choice, and Return to Preparation rechecks scope and retains per-run choices without downloading or starting image work automatically.
- Guide a held Training package to possible source drafts, recheck the selected draft and exact destination, and pin its receipt through a separate guarded Recover decision; keep new Build controls out of recovery review.
- Find interrupted Training packages by their intended output location, review the exact saved receipt before recovery, and guide commit-ready work back through its saved plan instead of offering a no-op Recover action.
- Let Character and Outfit setup suggestions show a protected source-image example on request, while keeping authored setup text and requiring a fresh review if that image changed.
- Show Run AI for explicitly selected Ingest and Dataset images, and keep a failed-only retry review available when another task temporarily blocks the new run.
- Let a completed mixed Run AI result offer a separately reviewed failed-only retry, preserving the original per-image report and history while rechecking scope before a new run. The retry inherits submitted choices, can be changed or cancelled, and does not replay partial or conflicted images.
- Give Training Evaluation a contextual return from Generate, explicit adoption of the reviewed fixed request, and a clear reopen path if Generate closes; hide empty comparison-result controls until a saved evaluation is loaded.
- Reconcile Character/Outfit setup suggestions with recurring tags and descriptions: the guided reviewed route already saves reusable prompt parts, while semantic description grouping, new canonical Outfit discovery, and durable per-trait provenance remain separate open work.
- Give Dataset no-result views a contextual recovery: clear active search/detail filters without changing stage, or explicitly browse a populated preparation stage when current counts qualify it. Checking and unavailable libraries no longer masquerade as an empty stage.
- Let Generate create a canonical editable Generation Setup from one selected local SwarmUI JSON preset. Preview literal supported fields and held omissions, recheck the file before save, and offer separate reviewed use in a saved draft; composition, export and live import remain open.
- Surface positively reviewed, owner-assigned conflicting looks as optional Character/Outfit setup focus choices, keep all observed details as the default, and hold save on changed relationship rules without losing authored text.
- Keep Character/Outfit setup suggestions focused on selectable details and eligible-image count; disclose detailed source coverage and optional look explanation on demand, warn about incomplete evidence, and show prompt-part placement only when it can change.
- Hold canonical startup, explicitly bound Rules/Tag saves and active rule evaluators when rule-conversion recovery is pending; keep the screening edit draft and original intact. Cross-store conversion remains unavailable.
- Lead Character/Outfit setup suggestions with details supported by multiple images when available; keep one-image details one click away, and keep a checked one-image choice visible when the list is condensed again.
- Add exact two-store state classification for future recoverable Automation rule-type conversion; conversions remain held before any write.
- Start Character/Outfit setup suggestions with optional prompt fields collapsed, open them when selected details are copied in, and keep manual editing one disclosure away without clearing its text. Distinguish prompt-text presets from saved Generation Setups in Request labels.
- Keep a saved Training draft and destination available for a visible fresh package-preview retry after cancellation or pre-write failure; recheck sources and protection before a separate Build decision.
- Let Character/Outfit setup reviewers optionally focus suggestions on a named observed Outfit or exact owner-assigned appearance/clothing detail, without treating absent tags as opposites. Reuse the reviewed source capture, preserve authored setup text on focus changes, and keep image-wide context labeled separately.
- Offer a saved Character/Outfit setup directly for reviewed use in a separate new image draft or keep it for later; clarify that direct owner-assigned traits may be suggested from one image while repeated description text needs multiple images.
- Keep a reviewed Models-to-Generate recommendation available at the top of Setup when the user chooses Return to Setup with pending changes; resume the same review and recheck authority on another explicit Continue.
- Quiet Models Start's selection-only Verify action and simplify Generate Request around prompt, main model guidance, and desired output. Keep exact size/finishing, optional LoRA/VAE, and reusable setup/comparison controls in named disclosures with saved choices summarized; fit the shared Tasks footer count without clipping.
- Carry a reviewed Models image-generation recommendation through an explicit Continue into a new Generate draft, preserving existing drafts and holding on pending notes, changed evidence or unresolved Setup changes. Restore the Planning ribbon action and keep exact resource readiness separate from guidance.
- Let Character/Outfit setup reviewers explicitly choose which prompt part receives an image-wide tag or description excerpt, while keeping its owner-uncertain evidence label; keep the Use action visible when evidence is expanded.
- Bound Character/Outfit source hashing to four ordered read-only prefetches within each checked library, reducing two synthetic 10,000-sidecar discovery runs to about 18–19 seconds while retaining exact stale-save hashes, Stop and scope limits.
- Offer bounded exact recurring excerpts from reviewed image descriptions in Character/Outfit setup review, with distinct-image counts and source sentences; keep them image-wide, unchecked and editable, and avoid duplicating a detail when stronger owner-assigned evidence covers the same images.
- Stream Character/Outfit evidence only from checked named libraries in the real federated Dataset, leaving large unchecked indexes unopened while preserving exact source rechecks, cancellation and setup drafts.
- Name the selected Character or Outfit in the reusable-setup heading and owner-assigned evidence label, including after an owner refresh, while keeping the guided scope and expert settings layout unchanged.
- Exercise Character/Outfit setup suggestions against 10,000 synthetic indexed image sidecars, including cancellable discovery and exact changed-source refusal before save; retain measured scan variability as open responsiveness work, separate from human usability acceptance.
- Refresh synthetic Dataset and Ingest workflow fixtures for the federated dataset and typed initialization contracts, restoring their intended assertions without changing production behavior.
- Hide the empty Generation Setup review summary until Review, clear it when manual or Character/Outfit choices change, and retain it for an exact failed-save retry. The fixed action row and disclosed expert settings remain in place.
- Stream Character/Outfit suggestion scans through bounded index batches so Stop and the selected-scope limit can take effect before the full index is decoded; source-sidecar review and stale-save checks remain exact.
- Hold exact transfer recovery when rollback encounters a reappeared source, missing or changed published target, or staging cleanup failure; these cases no longer look like an ordinary cancelled or failed family.
- Lay the durable Add Images batch-intent and exact child-receipt foundation for a future explicit Continue Remaining Images review. Retain folder scope, reserve each attempt before transfer, and close only a fully receipted batch; uncertain or damaged evidence stays held, with no automatic replay or new user-facing continuation yet.
- Suggest a reusable Generation Setup from a Character or Outfit's recurring reviewed Image Knowledge in explicitly chosen libraries. Keep owner-assigned details separate from image-wide co-occurrence, show distinct-image support and coverage, keep recurring descriptions visible amid many tags, let users select/edit parts, and hold save when sources change; applying the saved setup remains a separate Generate review.
- Keep single-file model registration in a focused file, family and type review; disclose exact identity and full collection browsing on demand, preserve the pending decision through recheck, then return to the selected registered model.
- Lead image-derived Generation Setup creation with saved appearance text and prompt-part choices; recorded model and sampling controls remain available below them, and no recorded settings are preselected.
- Keep the selected image visible in the image-derived Generation Setup composer through a bounded content-safety-protected preview. A changed source refuses the preview, and source pixels never enter the saved setup.
- Pin faithful Resize's Saved Versions receipt and transferable image family through Ingest preview, cancellation, retry and copy Apply. Refuse changed results and historical reviewed-sidecar versions without rewriting protected files; keep blocked import review compact with an actionable recovery reason.
- In a partial Generation Setup apply review, name existing destination components that the setup leaves in place and point to Request for removal; hide the prompt-replacement choice when the setup contains no prompt text. The merge remains deliberate and readiness still requires a fresh check.
- Let a selected image's faithful Resize result reach source-preserving Ingest review even when Ingest was not opened before; retain a cancelled copy for fresh retry, keep new derivative copies unreviewed with lineage, and show Review Added Images across preparation filters. Exact saved-version details and recovery stay in Saved Versions, and closing during Ingest's state check waits for its terminal result.
- Keep exact proposed image-setup settings out of the initial choice view until Review; name optional image analysis as a separate prompt-part suggestion that does not run when opened.
- From an image-analysis preset, open missing AI model controls in Setup and return to the same pending Rules review; model readiness refreshes without silently staging or saving automatic behavior.
- After applying a Generation Setup, distinguish a model recorded in the draft from one verified as registered and runnable; clear outdated trigger-word suggestions instead of asking the user to choose an already-recorded model.
- Let image-derived Generation Setups trim a reviewed saved Tag or Description into an editable character, scene, pose/action, style or unclassified prompt part; keep the source unchanged and uncheck the whole-text choice to avoid duplicates.
- Let an image-derived Generation Setup omit individual exact recorded model components or choose registered checkpoint, LoRA and VAE replacements through the shared picker, with a reviewed selected-component merge and no model guess from pixels.
- Put Resize This Image in Dataset's inspected-image Image Actions menu, using the existing exact-image Resize review and busy guard while retaining the card context action.
- Compare faithful Resize, local AI Upscale and generative redraw in one selected-image Resize choice. Generative upscale opens a separate exact-source Generate draft, hides irrelevant Resize controls, returns to retained choices without a Resize job, and lets expert strength edits commit without mid-typing refresh.
- Name the safe Back-and-reopen route when an exact model-copy review becomes stale after a registry edit; verify recovery of two missing saved-setup components without changing the Generate draft or unrelated registry work.
- Offer optional purpose-targeted local suggestions for image-derived Generation Setups when JoyCaption supports instructions. Review, edit, reassign, use or discard each uncertain answer separately; Florence remains unclassified, and manual prompt editing stays one disclosure away.
- Let a saved Generation Setup locate an unavailable exact LoRA or other registered component even when the setup also contains a checkpoint. Multiple missing components have an explicit choice; exact-copy approval rechecks the full setup without applying it or claiming generator readiness.
- Let image-derived Generation Setups explicitly adjust selected exact LoRAs' image and text strengths behind the existing disclosure. Untouched recorded values stay exact, and review shows authored before/after changes without rewriting source evidence.
- Keep an image-based Generation Setup intact when optional local description analysis is unavailable. Its visible Setup handoff returns to the same choices after the normal pending-change decision, rechecks the selected image, and requires a deliberate retry.
- Identify optional image-setup suggestions as uncertain local proposals and disclose their exact analysis model on demand, without confusing it with the image's generating model.
- Keep Add Images retry, retained-selection explanation, and folder correction together in an inline Ingest recovery panel. Ingest and Dataset now distinguish batch selection from the image being inspected.
- Image-derived Generation Setups can explicitly request a local, proposal-only caption, edit or split its uncertain text into checked prompt parts, then save and apply the reviewed setup without changing Image Knowledge or inferring model identity. The optional editor now scrolls within the supported viewport.
- Keep the window and Dataset scan owner alive through queued library completion and native thread cleanup. Closing during a scan now waits for that boundary; synthetic UI teardown no longer deletes a window whose close was deferred.
- Add a direct Create Generation Setup route in Generate for source-free reusable prompt ideas. Optional exact models, LoRA strengths and settings stay behind one disclosure; selected parts save to the canonical setup store and apply through a separate reviewed new draft. Older flat setups remain readable.
- Keep manual and selected-image Generation Setup editors open until their local save is confirmed. Failed saves preserve the name and choices for retry; an interrupted completion retries the same exact setup instead of creating a duplicate, while a changed source image blocks stale publication.
- Image-derived Generation Setups now let users disclose recorded LoRAs and include each exact LoRA separately; excluded LoRAs stay out of the saved setup and new draft while chosen strengths are retained.
- Keep first-use Dataset and Training empty states focused on their next action: Dataset no longer repeats its no-library heading, and Training hides zero-page navigation, unused scope text, and disabled preparation until saved work exists.
- A failed exact-model choice now keeps the pending selection and offers contextual Locate Exact Copy instead of leaving a technical error as the only next step. The copy chooser opens near an available registered folder; cancellation changes nothing, and an approved exact location still requires a fresh Use Model.
- Add selective manual Generation Setup saving and a guided selected-image route from Ingest or Dataset. Users choose one recorded settings source and saved Tag/Description text, review exact proposed parts on demand, save the canonical setup, and deliberately apply it to a separate new draft; source pixels and generator readiness do not transfer.
- An unconnected SwarmUI model import now opens the canonical Setup controls and returns to the same unsaved import. The return retains exact choices but requires a fresh source read and combined-plan approval; it does not connect or register automatically.
- Keep caption-merge suggestions within Build Training Captions or Browse All Rules when switching Rules goals, including results that arrive after a switch. Screen Incoming Tags restores its own inventory and action; returning to captions retains the suggestions, while a deliberately hidden set stays hidden.
- Make Review Center queue-save failures explicitly unconfirmed until Reload Queue checks the saved result; clear superseded failure notices after verified completion. Keep transient queue diagnostics out of decisions and exact cleanup fingerprints, clarify Reject Suggestion versus Disable Rule, and show the disabled-rule outcome in Completed history without an unusable Reopen action.
- Ingest's complete-image next step now follows the actual card selection: it asks users to select an inspected image before Move to… becomes available, and distinguishes a different selected batch. The guidance updates immediately when selection changes.
- Make Generate Alternatives explain a missing generator or model check beside its candidates and return from Readiness to the same saved group. Before results exist, hide empty preview and later-stage controls while retaining expert comparison and exact details.
- Name the Generate Alternatives candidate handoff "Create Draft from Candidate" and open a separate, saveable draft only after the new workspace is ready. The original request and saved group remain unchanged; readiness and generation are not carried over.
- Give an empty configured Ingest folder direct file and folder choices beside its next-step explanation, using the same guarded Add Images preview as the ribbon command.
- Guide an empty Dataset library into Ingest or a different library with contextual actions, while distinguishing inventory checking from a library needing refresh. Ingest now offers a direct first-folder action and a focused view of the existing guarded storage editor before Add Images becomes available.
- Hide Dataset's inactive image inspector when a loaded library contains no images; the remembered inspector choice returns when images become available.
- Place Training's first collection-management action in its empty-state explanation, with the same Dataset handoff and automatic saved-collection refresh; the bottom action returns when collections exist.
- Give Dataset's no-library view a direct Choose Libraries action that reuses the shared library-scope dialog and saves through its existing owner. Cancel leaves the view unchanged; a loaded empty library gets one contextual gallery message rather than a duplicate result banner.
- Keep Generate's empty-state guidance next to Start New Image/Video and hide the blank draft selector until a draft exists. A retained workspace still shows its task guidance and exact draft selector; returning to empty restores the compact entry.
- Let Tag Encyclopedia's category editor lead with Basics, Appearance and effective policy summaries. Exact Base, reusable-value, sensitivity and relationship-maintenance controls stay one named disclosure away, while Category Base review handoffs reveal them directly; saves and recovery still use the same Category Workspace session.
- Keep Tag Encyclopedia category validation, save and recovery feedback inside the Edit Category Details dialog. Close waits for an active autosave and asks before discarding an invalid correction; failed saves still reload verified live System Knowledge rather than replaying stale edits.
- Prevent an existing Rules & Automation legacy value list from being renamed over another list, including a built-in, empty override, or equivalent case spelling. Edit name and values in one retained dialog; collision and stale-save errors stay beside Save with the draft intact, while a successful verified save reselects the exact list. Existing wildcard consumers are not silently rewritten.
- Discard late Add Images and Move to Library preview results after cancellation or shutdown instead of opening stale review or error dialogs. Keep the exact Add Images retry selection; show Move's fresh-retry guidance beside its action, and release deferred-close activity after preview work drains. Transfer application and its receipts are unchanged.
- Apply Saved Setup in Generate now offers Locate Exact Copy when its single registered checkpoint is unavailable. A mismatched file stays refused; an exact verified location is added only by explicit approval, then rechecked in the same setup review. Cancelling the review preserves the request but does not undo the separate Models location update.
- After cancelling a Training package preview, the selected saved draft or collection now names its existing retry control and explains that retry rechecks the source and destination; it does not reuse the cancelled preview.
- Training package results now lead with outcome, destination and the next action. Exact fingerprints, ordinary recovery receipt paths and trainer compatibility guidance remain one named disclosure away; recovery-required warnings, receipt and action stay visible by default.
- Cancelling read-only Training package preparation now discards a late result or failure instead of opening a stale review. A connected saved-draft route cancels, deliberately retries, builds a verified package, and reopens that exact result; cancellation does not hide an already-started publication receipt.
- Cancelling Training dataset planning now prevents a late completed plan from opening and treats cancellation during collection resolution as a safe stop, not a plan failure. Training keeps the selected collection or draft and names the retry action.
- Cancelling a Training saved-item check now points to the matching Prepare Training or Resume Draft retry action, without suggesting an unnecessary list refresh or opening a partial plan.
- Training now explains when a selected collection changed, and its visible Refresh keeps that collection selected while updating its saved-image count. Preparing again rechecks exact membership before opening a plan; a connected synthetic route saves and reopens the refreshed frozen selection.
- Keep AI Tag model cards within the normal Setup window when expert choices expand; readiness, benchmark and source links wrap instead of forcing horizontal scrolling. A connected Setup route verifies visible model choice, explicit save/reopen, and discard of a later runtime edit without losing the saved configuration.
- When registration of one inspected model fails after the file changes, Models retains that exact path and offers Recheck This File. It clears the stale preview, shows the failure beside the file name, and requires a fresh inspection and deliberate type/family review before registration.
- Generate's Required Model Resources review now carries forward the exact registered main-model location selected in the draft when its declaration is unambiguous. Fresh file verification remains explicit; a changed companion blocks return until a restored exact file is rechecked.
- AI Tag setup now summarizes the selected model before expanding its detailed cards and runtime controls. The choice disclosure stays available, opens when ready models have no selection, and names pending changes before Save AI Configuration.
- Finishing Guided Setup no longer stages an unrelated AI memory-mode change. Opening AI Tools with a ready lower-VRAM model can still present the NF4 recommendation as a reviewable pending change; saved choices and other pending edits remain intact.
- Guided Setup now names the selected library's current folder availability and offers a read-only Check Again. Invalid changed locations no longer let Save and Continue Later or Skip for Now silently drop those choices.
- Keep empty Training collections on an image-adding path instead of offering a blocked plan. Training goal review discloses optional model/caption/output choices; plan review keeps Save Draft and failure/retry status visible while placing extra evidence behind one action. Saved expert settings can still be compared, cancelled or restored without losing the draft.
- Closing a dialog immediately no longer leaves a deferred Feedback-button installation targeting the deleted window.
- In Dataset, keep bulk preparation available but secondary while a single selected image is being inspected, so its direct Edit Image Data correction remains the clear next action; multi-image preparation retains its usual emphasis.
- In Generate guidance, show a concise catalog status instead of an empty companion table when none are recorded; opening the expert Generation Preview brings its comparison and Restore action into view without an extra scroll.
- In Generate's supported SDXL recommendation, compare current, recommended and pending sampling settings, then deliberately Restore Recommendation before applying. Cancel leaves the request unchanged; saving and reopening retains only the reviewed changes.
- Let a saved model import correct changed selected files while explicitly omitting one wholly unstarted optional SwarmUI folder-sharing step. Existing SwarmUI settings remain unchanged; revised file, move and planned Fast consequences still need separate review and approval.
- Open an interrupted Fast operation directly from its saved combined import into the exact native Recovery review. Cancelling returns to the same import; completing native recovery still requires a separate explicit Resume Saved Import. No other operation is selected or resumed automatically.
- Keep the Models command bar within a 1920-pixel window and show only the primary Local Models actions by default. Supporting commands remain reachable through More Commands and Find Commands; Storage keeps Fast-copy management visible.
- Let Ingest recheck and deliberately reconcile one still-held Add Images family after restart. A fresh exact-family check gates recovery, changed evidence stays held, other families and unattempted images are not replayed, and the selected saved result refreshes in Ingest.
- Keep exact-image correction visible in Ingest after its facts are complete. Remove the obsolete whole-image Mark Reviewed control from ordinary Ingest and Dataset flows; library moves and local readiness never require it. Preserve historical review-status data without presenting a new human-review claim.
- Avoid duplicate Ingest edit actions after importing one image: the exact-image action takes precedence while its inspector is open, the latest-import shortcut returns for other selections or batch review, and completed moves remove stale shortcut targets.
- Explain why an interrupted Add Images family remained held after startup recovery. Keep the short cause visible in Ingest and the exact startup reason with recorded paths behind details; do not imply a fresh file check or resume unattempted images.
- Let Tag Details discard only unsaved Tag-field changes without closing or changing the last saved record. Close still saves a valid pending draft; Character Knowledge and Category Workspace remain separate saved authorities.
- From a completed Review Center Tag decision, save a meaning correction in the shared Tag Details and reopen it without changing the historical decision. If the Tag workspace is still updating, editing waits for a deliberate retry instead of racing the refresh.
- Keep Tag Details' successful-save summary readable in its footer and place the full downstream status behind the existing Show Details action.
- Route interrupted Fast-copy work from Models Storage to a plain-language Recovery review. Keep exact receipts and paths available on demand, require explicit resumption, and preserve the Models selection and pending notes on return.
- Lead Models Fast cleanup with a reviewed space goal and least-used eligible-copy recommendation, with protected originals and exclusions clear, exact choices disclosed, and a cleanup-specific result/recovery path. Unknown usage never authorizes a recommendation; explicit cleanup remains the only deletion action.
- After manual-folder registration, offer an optional contextual path to set missing Model Folder Locations for the registered families and review exact organization for the batch; an unrelated saved family destination does not imply readiness. Registration and cancellation still leave source files in place. Hide the picker-return action when Models was opened directly from Setup.
- After an explicit model organization move, show the completed or partial result on return to Models. Keep the registration follow-up for an incomplete batch; a connected Setup route now verifies moved files and reopened saved locations.
- Show the exact selected confirmed facts in Set Image Context and explain that placement changes stay staged until Save Changes, with Undo Tag Change available before saving.
- Let a reusable Generate setup save and reapply an exact registered checkpoint even when no generator-executable model name has been bound; applying it clears a stale executable name from another draft and still requires explicit review before use.
- Show exact interrupted Add Images outcomes after restart: completed, rolled back, or still held. Ingest offers a readable recovery review with recorded family details on demand, keeps unsafe file work paused for held families, and never claims unattempted images were resumed.
- Keep an Add Images selection when its Ingest destination is missing before or during preview. Show a contextual folder correction action and persistent guidance; after saving a new location, require a fresh exact preview before any copy or move.
- Keep Models import step consequences readable by default: show a short selected-step summary and put complete paths, resource IDs and receipts behind the shared exact-details disclosure. Fast cleanup still opens exact victims for review.
- Simplify Generate's Recommended Setup default to the goal, readable selected model, target and review action. Keep exact model controls and technical details one customization action away, with required resources and recovery directly reachable; correct the pre-review footer's Training label.
- Show a saved Generate draft's exact checkpoint label in the managed draft browser instead of incorrectly saying no model is chosen; unmatched exact-resource references are flagged for review.
- Let Required Model Resources return explicitly chosen registered companion identities to the originating recommendation without claiming file verification or preparation. A changed registry/profile or known failed file holds the return; cancellation leaves the draft untouched. Generate guidance preserves exact resource roles and readable labels.
- Show the exact selected registered model's safe display label in Generate Request, Review and reopened drafts. Keep the generator's executable name, verified identity and preflight unchanged.
- Carry accepted Generate drafts, reusable setups and saved alternatives through their dialogs; Models' ambiguous model-to-Generate handoff now returns the verified declaration instead of stopping at the result check.
- Return a selected registered model from Models to its originating picker without applying it; require an explicit declaration choice when ambiguous and verify exact bytes at Use Model. Generate now accepts the verified picker result on the real route.
- Label Review Center's compatible multi-question action as a preview before its exact-scope confirmation.
- Call Review Center's question-only completion action Complete Question instead of Mark Reviewed, and explain that it does not mark an image reviewed. Legacy projection history now describes the saved outcome instead of showing raw decision keys; a failed save keeps its question visible with recovery guidance.
- Remove unreachable whole-image Mark Reviewed writers and busy-state guards from Ingest and Dataset. Keep previously saved review provenance and guarded image-history behavior; this does not change sharing policy.
- Keep saved Review Center confidence separate from the current local meaning suggestion; opening a question no longer rewrites its queued evidence in memory.
- Show newly saved Review Center decisions in Completed history without carrying pending-only queue-quality filtering across, clear a superseded save-failure notice after a successful retry, and route completed exact Tag correction to shared Tag Details instead of misleading Reopen; history now describes saved outcomes without raw decision keys.
- Distinguish a failed single Review Center Tag decision from a shared decision and keep recovery-aware guidance visible without claiming an unverified rollback.
- Use the saved local generator endpoint when opening a new Generate request; an unreadable connection record directs the user to Setup before Check Generator.
- Refresh Training's saved collection list after returning from Dataset collection management, keeping the current search, page and surviving selection without requiring a manual Refresh.
- Keep an interrupted Add Images transfer visible even when no family completed.
  A read-only exact receipt explains recorded paths and restart recovery, while
  new Add Images work stays paused until recovery is checked.
- Keep the selected images or folder available for a fresh Add Images preview
  after preview failure or safe cancellation; retry never reuses a transfer
  approval or repeats a partially applied copy.
- Recheck or exclude a changed SwarmUI import file without losing other choices;
  the corrected plan needs approval. A saved direct-registration or exact
  leaf-move import can revise only an unstarted held selection while preserving
  completed receipts and other destinations. Unstarted plain Fast preparation
  can omit excluded files after separate approval without removing existing Fast
  copies. Companion-qualified work, cleanup, acquisition and shared folders
  remain gated.
- In Models folder review, Review Held Files now reaches checked blockers first
  and steps through other held rows across filters and pages. The hold reason
  remains visible even when detection has a suggestion; excluding a changed
  file retains it for later review while the unchanged subset can register.
- Split a reviewed multi-file model import into exact, disjoint choices without
  rescanning or changing files. Mixed image/video organization now points to
  this visible action, and each resulting choice requires an explicit media
  destination before its combined plan can be reviewed.
- Continue a saved SwarmUI model import from a bounded list of recorded plans,
  showing source and recorded progress before opening one. The list reads no
  model file or live source; direct plan browsing remains available for expert
  recovery, and Resume still rechecks the current authorities.
- Show each saved import step's recorded state instead of the same status for
  completed and unstarted work. After Stop, Review Remaining Work now explains
  when nothing has changed and leaves Resume available; changed choices still
  require separate review and approval.
- Keep Tag Details open until its guarded close/save succeeds before taking a
  conflict-rule handoff. Open Rules on the Tag's scoped, clearable conflict list;
  a Tag with no rule clears stale selection and offers a new rule. Keep conflict
  list actions close to the list and preserve the rule draft after a failed save.
  Tag Details consistently says that Tag edits require Save Tag and renders its
  Meaning & Usage heading without a stray keyboard mnemonic.
- Keep Rules & Automation edits open until their save succeeds. Modern merge
  rules now retain identity through one verified System Knowledge write;
  cross-store rule-type changes and repository rules needing new Knowledge Tags
  are held before either saved authority changes while recoverable conversion
  work remains open. Changing an existing rule's type explains that limit before
  Save without hiding the advanced control.

- Add a collapsed, keyboard-operable **Show Exact Paths** panel to Add Images
  and Move to Library previews. Selecting a row reveals every planned image
  and sidecar source/destination, including renamed targets, before Apply
  without filling the default tables with long paths.

- Keep the combined Models import's first screen focused on reading a source
  and choosing existing files. Show detailed tables only once there is a
  choice or saved plan, with downloads and storage changes in a discoverable
  disclosure. Synthetic UI coverage now follows missing-destination recovery
  through the real Folder Locations editor, fresh review, apply and saved reopen.
- Setup's SwarmUI import choice now leads through recorded-folder selection,
  exact-file review, registration and saved readback. Editing media on one
  import choice keeps that choice selected. Optional
  settings collapse after review so exact consequences have room; an advanced
  Video/Wan route now refuses a changed source before approval, rereviews, then
  verifies the chosen destination and retained result.
- Completed imports no longer display stale Resume instructions. Reopened saved
  work focuses recorded steps instead of leaving a blank draft table above them.

- Keep **Start New Image** on its new Request even when older generation jobs
  exist; retained jobs remain available through Results. Put optional prompt
  Tag suggestions, presets and regional prompts behind one Request disclosure,
  below the goal, prompt, model and seed fields.

- Align optional Ingest **Mark Reviewed** with non-blocking Image Knowledge
  readiness warnings. After a completed Move to Library, **Open in Dataset**
  waits for the library check and keeps the exact image selected while Dataset
  loads its initial status results. Guard overlapping refresh admission during
  pending Qt thread completion and retire the shell's progress subscription
  on close.

- Clarify the Move to Library preview when organization details are missing,
  and call a passing Local Only safety check ready for that library rather than
  ready to share. The synthetic first-library test now yields to background
  Python work and waits for Dataset work before teardown, enabling its full
  visible route and 1080p decision/result captures without tracing.

- Keep checked files and model type/family assignments after a stale folder
  registration attempt. A visible recheck holds changed files for deliberate
  exclusion or rescan, so an unsaved review can recover without starting over.

- Make first-library setup a single clear folder choice, with later filtering
  kept out of the empty dialog. Ingest now offers optional Mark Reviewed for a
  complete image without making it a move requirement, and retains Add Images
  selections behind a visible retry when another task or missing Ingest folder
  prevents the preview from starting.

- Give an empty Models collection direct existing-file, folder and SwarmUI
  import choices. Reuse an explicitly read SwarmUI folder inventory in the
  model picker, clarify model type versus family, and include Krea among named
  image families. Optional import organization now shows destination readiness
  and an explicit Images/Video choice for each batch; video/custom choices
  cannot silently use an image destination or Fast preparation. In-place
  registration remains separate.

- Clarify that a bulk Models registration applies to every checked file,
  including files outside the current folder/filter view, by showing that
  hidden checked count beside the global action. An exact-scope, paged review
  shows selected files and declarations before registration or import planning;
  cancel keeps the file-review draft intact.

- Disclose optional Models detection and folder-tuning controls separately.
  Checked scope, declarations, recovery and the final action stay visible.

- Open populated Models on a goal-first Start view: add existing files, choose
  models for a task, or manage storage. Direct browsing stays one click away;
  task-specific model pickers keep their existing entry and pending choices.

- Open Rules & Automation with a goal choice for caption rules, incoming-Tag
  screening, conflict checks or automatic behavior. Keep the full rule inventory
  one click away and prevent hidden selections from becoming edit/delete targets.

- Keep the guided incoming-Tag screening editor open with its choices after a
  failed save. Show the error beside Retry/Cancel, preserve unrelated newer
  rules, and refuse to replace a rule that changed while the editor was open.

- Offer an exact **Open in Dataset** result beside Ingest Move History after a
  completed Move to Library. Held moves and destinations outside the included
  Dataset view cannot be opened as if they were confirmed results.

- Put Ingest's existing **Add Images…** command in the default Home ribbon and
  clarify its empty state: **Add Images…** starts the guided import, while
  **Scan Again** detects files placed in the configured folder externally.
  Remove the incorrect promise that new arrivals are watched automatically;
  suppress empty-only filters and the unselected summary after a successful
  empty scan, restoring them when incoming images appear.

- Show a clear first step when the Models registry has loaded empty: inspect an
  existing model file through the same guarded action as the ribbon. Keep this
  guidance out of loading/failure, Planning, provider and storage views; return
  to the normal browser once a model is registered.

- On an empty Dataset with no library, direct first-time users to the visible
  Dashboard library action instead of showing a stale search retry or pending
  results. Extend planned UI journey reviews beyond Models to the main
  image-intake, generation, training and tag/rule workflows.

- Make Models section guidance match the active Local Models, Provider Evidence,
  Planning or Storage goal, and keep registration-only family/type declarations
  out of the ordinary browsing view until a file is being reviewed.

- Require every UI change or inspection to check goal-led novice clarity,
  accessible expert customization without default clutter, and consistency with
  the nearest mature section. New or materially changed routes must exercise
  visible controls from the real entry through saved completion and recovery.
  Add five honest planned Models journeys and a validator that prevents component
  or screenshot evidence from being mislabeled as a passing user workflow.

- Stop queued model-browser scrolling when its window closes, so delayed view
  updates cannot run after the browser has finished.

- Review and import preview artwork from a matching registered model in an
  enrolled SwarmUI folder. Saved previews remain available without reconnecting;
  missing or unsupported artwork can be replaced with a chosen local image.

- Browse the main Models collection as Cards, Thumbnails, List or Details List,
  with folder navigation and a separate saved layout. Keep pending notes and
  scanned-file assignments while changing views, filters or pages.

- Choose local preview artwork for registered models, review and replace it, and
  browse protected cached previews in Cards, Thumbnails, List and Details List.
  Repair unavailable previews or reopen interrupted work without changing the
  original image. SwarmUI/provider artwork import remains separate.

- Review one model import from an enrolled SwarmUI setup: register selected files,
  organize them, acquire exact missing resources, prepare Fast copies and update
  model folders. Reopen saved work, review changed remaining steps and exact
  least-used cleanup, and resume without repeating completed operations.

- Bind model registration, download, move, Fast preparation and SwarmUI folder
  operations to exact retained recovery references before their file or API
  effects. This supplies recovery support for the combined import workflow.
- Save and reopen unfinished model-file reviews with checked files and family/type
  assignments intact. Recheck exact saved files before registration, reconcile
  already-registered copies and retain held files after partial completion.
- Require persistent external-use pins when sharing prepared Fast model folders
  with SwarmUI. Another runtime's temporary reservation can no longer substitute
  for protection that lasts until the user confirms external use has finished.
- Prepare the exact supported Wan video model set with reviewed Fast-storage
  capacity and least-used cleanup. Keep its inputs protected between clips,
  recover interrupted preparation, and stop the exact owned runtime before
  releasing its reservation. Verified clips contribute optional successful-use
  history. The new protected runtime still requires native qualification.
- Browse draft and saved prompt presets in Cards, Thumbnails, List or Details
  List, with logical name groups, prompt summaries and saved view preferences.
  Open a selected preset explicitly while preserving pending editor changes.
- Opt into making room with least-used Fast copies before preparing a complete
  supported model set. Review exact copies and usage evidence; Keep Warm models,
  active inputs and Archive originals stay protected. Interrupted work resumes
  the same recorded cleanup and preparation.
- Keep prepared models on Fast storage between sessions with reviewed Keep Warm
  choices for a model and its known companions. Review capacity and placement
  suggestions using optional local successful-use history, also offered in Setup.
- Prepare the exact supported Anima training resources under the storage policy,
  retain their protection through run/result review, and reopen or safely discard
  preparation. GPU-busy retries reuse the same prepared run; native qualification
  remains a separate requirement.
- Save reusable prompt presets in a shared collection and import reviewed SwarmUI
  presets from Setup or Generate. Preview supported prompt and setting changes,
  keep local corrections, and recover interrupted collection saves.
- Review selected SwarmUI model favorites and appearance from Setup or Models.
  Match favorites to registered files, preserve local choices, and reopen
  previous import outcomes. Registration and metadata review stay connected.
- Choose image aspect ratios and final sizes, swap orientation, or keep custom
  pixels beside the generation size. Local suggestions preserve your request
  until applied, and finishing choices distinguish refinement from resizing.
  Qualified memory observations show their measured range when available.
- Review metadata from an enrolled SwarmUI setup for a selected registered model.
  Match its exact file, compare source claims, and import them without replacing
  your notes or declared model family/type. Unchanged repeat imports do nothing;
  imported evidence remains visible in Models and model selection.
- Review required model resources from Models, model selection or model guidance.
  Choose registered files, verify exact workflow requirements, review missing-file
  acquisition, and preview Fast preparation for the selected set. Unknown profiles
  stay unqualified; downloads, registration and copying each remain explicit.
- Review exact model moves and interrupted-operation recovery from Models.
  Setup now offers optional Archive and Fast Storage folders, capacity and
  placement policies; saving preferences leaves existing files in place.
  Prepare selected models as verified Fast copies, review manual pins and
  cleanup, and recover interrupted copies at their original destinations.

- A separate SwarmUI folder review qualifies prepared copies and replaces
  managed roots and role folders with current Fast locations. Companion
  completeness and independently configured backend paths remain unverified.
- Browse models in Cards, Thumbnails, List or Details List with saved view
  preferences, sizes, sorting and folder depth. Selection and pending edits
  survive view changes; preview artwork remains unavailable without a
  qualified source.

- Review scanned model files in a dedicated registration view, assign Model
  Family and Model Type by folder or selected files, and use explicitly reviewed
  detection suggestions. Exact duplicate copies and evidenced related versions
  remain distinct; detection never removes or replaces a model.
- Keep model scan progress and cancellation visible in the working window,
  including file counts and the current phase. Background job counts now explain
  that they describe submitted jobs rather than every step in an operation.
- Suggest saved CollectiGen model folders in SwarmUI's existing folder review,
  retaining before/after review and recovery before any configuration change.

- Review native Recycle restores and routes in History & Versions before moving
  complete image families. Completed actions retain exact return and repeat
  recovery, while changed placement, collisions and uncertain records are held.
- Preserve already-enrolled Tag and Category lifecycle identity during supported
  storage rewrites; unsupported schemas and unqualified identity changes refuse
  saving. Live enrollment and the remaining global-history writers are not yet enabled.

- Review the exact completed Add or Move batch from Ingest and Dataset, including
  partial results, and review a selected Problems image's location history.
  Recycle completions open their exact retained records without auto-selection.
  Restored imported copies can re-enter ordinary verified organization.
- Explicitly record a Training Collection's current saved state after a capture
  gap, with paged comparison and clear missing-history disclosure. Recording
  preserves unsaved editor drafts and does not rewrite the saved Collection.

- Browse saved Training Collection versions in the shared History & Versions
  workspace and restore selected details or exact membership decisions while
  preserving later unrelated changes. Configured saves retain linked recovery;
  capture Off is checked against saved settings through the complete update.
  File organization history also supports retaining an unchanged imported copy
  in Recycle and restoring its exact copied identity.

- Add explicit private Global Data History locations and domain selection in
  Setup. Capture remains off by default; disabled and retired stores stay
  protected. Collection saves now use this explicit enrollment; the separate
  policy adapter and remaining history domains are still in progress.

- Preserve saved image history through exact Training TXT and managed Metadata
  corrections, including paired fact changes, and per-image training exclusions.
  Interrupted corrections retain private recovery; previews distinguish external
  backups from configured saved-history protection.

- Keep saved image history connected through managed Metadata writes and exact
  protected restores. Unsupported formats or changed evidence are held, and
  interrupted pre-move projection stops before moving the image.

- Review exact saved image changes after a partial Remove Everywhere operation;
  interrupted or cancelled image work keeps the reusable Tag available.

- Configure explicit per-source saved-data history locations in Setup, with
  separate private storage, retained-store protection and independent Save/Discard.
  Ingest and Dataset now open contextual saved-history comparison for selected
  images and exact completed edits, preparation, Tag corrections and reviewed
  per-image conflict decisions.

- Interrupted conflict decisions retain completed images and open exact
  saved-history comparison or image recovery. Participating saved changes retain
  guarded capture and explicit interrupted-write recovery.

- Connected-writer verification is recorded in the History & Versions contract;
  consolidated acceptance and the later organization/visual milestones remain.

- Review exact saved Guided Tag Review decisions, with explicit recovery when
  Image Knowledge was saved but its Training TXT projection could not finish.

- Preserve saved-data history through verified image moves and returns from
  Problems or Recycle. Copies receive their own identity. Interrupted transfers
  retain exact recovery evidence and hold when files or storage authority change.

- Review the recovery coverage of a selected SwarmUI configuration backup while
  offline, with verified archived bytes and explicit gaps in installation recovery.

- Distinguish observed SwarmUI runtime paths from unverified original launch
  arguments in Installation Review.

- Preview and create a separate optional SwarmUI companion package when the
  reviewed developer candidate is available. Reopen packages for verification
  and read-only recovery review, including while disconnected.

- Recover interrupted local model-guidance updates with an honest saved outcome,
  reload the current evidence, and retain expert choices for a fresh plan.

- Reconnect an exact copy of a registered single-file model from Models or the
  shared picker. Verify its identity before adding a location, preserve notes
  and lineage, and recover interrupted registry updates without substituting
  another model or moving files.

- Review known model folders and their recorded sources from Models, optionally
  read connected SwarmUI folders, and explicitly preview and register selected
  files. Return to the previous selection with pending notes retained.

- Recognize an optional read-only SwarmUI identity companion during Installation
  Review, with bounded responses and stock behavior when it is unavailable.
  Companion installation and live-host qualification remain separate.

- Inspect ordered model parents, derived children, operation evidence and
  recorded references in Models. Return to the original search and retain
  pending notes through relationship navigation and reload, with explicit
  recovery when records change or disappear.
- Choose a trained model's recorded package to verify and inspect its frozen
  image identities, captions and settings, then return to Models with notes
  and selection retained.

- Keep generation memory readings fresh and distinguish unqualified history
  from exact request evidence. Show a known memory limit during readiness review
  and check again before execution; positive free memory still does not promise fit.
- Keep Lower Memory from enlarging an already-small draft while preserving the
  requested final size and explicit preview/apply choice.

- Include required ComfyUI code, migration files and installed stock assets in
  selected video dependency packs, and handle larger embedded runtimes while
  preserving file verification and recovery.

- Find current workflow guidance through Help and F1 in all nine sections,
  including Training, with local Help in Models and Regional Prompts. Keep
  detailed explanations in shared guides while preserving immediate decisions
  and recovery feedback on the working screen.

- Inspect images, videos and unexpected media together from Ingest or Dataset
  with type filters, counts and protected video playback. Still-image intake
  now rejects disguised videos, animated images and invalid image content.
- Keep extracted frames from the same source video together in recommended
  training splits, retaining their lineage through saved plans and packages.
  Hold ambiguous video-adjacent companions out of image-orphan cleanup.

- Preview a Lower Memory generation preset with a smaller base canvas and
  faithful final resizing. Show observed time and retained-file size only when
  completed jobs match the current request and GPU; memory fit stays explicit.
- Compare two settings in saved grids of up to 32 sequential image candidates.
  Place and review up to two rectangular prompts for supported new SDXL images,
  with clear recovery when recipes or output settings change the canvas.

- Keep Review selections and unfinished answers when reloading unchanged
  questions. Clarify generated-image and training-caption routes, add Clear
  Filters, and protect completed history from queue-noise dismissal.
- Show unavailable evidence confidence honestly and explain failed Review saves
  or missing related images. Remove the obsolete hidden caption-regeneration
  control while retaining older projection questions and their history.

- Open an exact Tag or alias directly from Encyclopedia search with Enter,
  retaining its category and selection on return. Copy selected Tag names from
  the active category canvas. Clarify saving and how vocabulary relates to
  Training and Generate; clear stale controls and examples for empty filtered
  searches and show refresh failures beside their retry action.

- Find pending Dashboard reviews before optional guidance, follow the Dataset,
  Training, Generate and Ingest workflow, and distinguish saved SwarmUI
  connection observations from exact request readiness. Expand connection
  details without starting work. Optional Tag-name review and recovery now
  explain why they appear and use matching panels. The workspace guide lives
  in Dashboard Help instead of occupying the page.

- Place Rules & Automation and Setup below Generate and Training in the sidebar,
  and distinguish Generate with a wand-and-sparkles icon.

- Find preparation, analysis, generation and training defaults from Setup, with
  a direct local video setup route and clear per-plan preset ownership. Restore
  previous preferences when an automatic settings save fails, preserving staged
  AI edits.

- Preview image-analysis presets as readable current/proposed values, stage
  explicitly, and discard pending AI or Prepare changes without touching other
  policy drafts. Keep pending edits through background readiness checks and
  distinguish analysis defaults from Training presets and Generation recipes.

- Review newly added images directly from Ingest without losing gallery filters
  or selection. Keep selections outside current filters visible and clearable.
- Open the dedicated Training and Generate sections from Dataset, with clearer
  selected-image actions. Return videos and extracted frames to Ingest even
  before its first visit, preserving exact results for retry when it is busy.

- Preview local Training starting points and lower-memory changes before applying
  them. Keep external trainer plans explicit and show training-image exposures,
  batch/accumulation explanations and adapter-specific workload limits.
- Align Anima guidance with supported local settings. Replace broad training
  time/VRAM guesses with unavailable states until evidence exists, and retain
  optional process-bound memory observations from SDXL trials without claiming fit.

- Organize Training into Prepare, Run and Evaluate. Protect unsaved experiment
  notes and evaluation observations, including when closing the app.
- Search and filter saved experiments, compare settings side by side, and
  reopen Anima and validation reviews through Run History. Recover an uncertain
  Anima start before attempting any new run.
- Select and review fixed comparison settings explicitly, then prepare missing
  samples in recoverable Generation queue batches with a separate launch review.

- Preview Quick Preview, Balanced and Final Output image plans before applying
  their model-sized canvas and finishing choices. Show current free GPU memory
  separately from unproven request fit, and recheck it when queued work starts.
- Deliver memory-failure receipts directly to generation recovery, retain the
  draft, and guide deliberate changes without automatic retries. Clarify that
  alternatives run one at a time and video setup's free-space limit is disk space.

- Retain valid image drafts locally for Resume Image Draft, protect unfinished
  edits on close, and start new source-free image drafts with a saved random seed.
- Route final-output blockers back to the size controls. Browse older saved
  drafts, setups and comparison groups with bounded search and page navigation.
- Reveal newly indexed companions and label unknown compatibility. Keep faithful
  resizing at the source aspect ratio and allow native-size generative refinement.
- Guide local video setup with path pickers and reusable settings; protect video
  drafts when closing, replacing them or exiting the app.

- Give image results and queue actions a dedicated home, separate from generator
  readiness. Browse named saved setups and alternative groups, with explicit
  import/export, protected previews and current LoRA choices.
- Add references without replacing earlier choices, with individual previews,
  Replace and Remove. Finish single results or selected alternatives through the
  same chooser, preserving each winner's size with aspect lock and scale presets.
- Reopen saved image/video finishes, adjust video frame and trim sliders, and keep
  an extracted frame in Ingest with its exact video lineage and review status.

- Explore saved groups of generation alternatives or compare seeds, prompts,
  steps, guidance, Remix strength and LoRA weights. Review the group, pause
  after the current image, reconcile interrupted work and retry proven failures.
- Compare selected results with protected previews, mark favorites and defer
  expensive finishing until choosing winners. Save and preview reusable model,
  sampling and output setups with scene prompts kept separate.
- Finish selected winners as separate faithful resized versions, or carry their
  exact settings into a native-size Remix draft with the desired final size.
- Combine up to four exact PNG visual references on the supported Swarm path.
  Add rectangle/ellipse mask tools and reusable mask import/export.
- Extract an observed video frame for Remix or a new image-to-video request,
  or trim a verified constant-cadence silent clip. Preserve source/frame lineage
  and review trimmed results through Ingest.

- Name training experiments, keep notes and favorites, compare exact run
  settings and retained outcomes, and clone frozen plans into new drafts. Export
  verified checkpoints separately and compare fixed prompts, seeds and LoRA
  strengths through Generate.
- Show retained training measurements and offer explicit bounded trials. Reopen
  exact training and evaluation reviews with their failure/recovery state intact.
- Restore qualified SDXL training after shared resource/configuration changes,
  backed by fresh native baseline and stopped-trial checks.
- Evaluate a frozen SDXL validation split against an exact result or exported
  checkpoint, with measured loss kept separate from visual quality. Train the
  qualified Anima Base recipe with explicit resource selection, then register
  and reopen its verified result. Include the required training assets in future
  portable packages.

- Fix a startup crash caused by deleted File/Help menu actions. Development
  launches now use the project environment when available.
- Fix ambiguous model selection, preserve image drafts when switching to video,
  and keep verified generation results available when Ingest is busy. Output
  summaries now distinguish generative detail changes from faithful resizing.
- Release Ingest's busy state when an import preview cannot start, and reliably
  finish video-preview shutdown when its worker exits before the close timer.
- Keep folder-setting changes local to their Setup panel when discarding edits.

- Generate short silent Wan2.2 videos from text or one image through a reviewed,
  isolated local Comfy runtime. Save video drafts, review source cropping and
  temporal settings, recover exact jobs, preview results, and return verified
  clips to Ingest. The initial recipe is limited to its qualified hardware,
  canvas and frame-count bounds.
- Choose the final image/video size separately from the model canvas. Supported
  image requests can use an explicit model-budgeted detail pass; faithful final
  resizing preserves originals and records exact source/output lineage. Add
  prompt presets/wildcards, canvas expansion, and reviewed compatible control/
  reference components to the existing generation workflow.
- Preview and export a selected offline video dependency pack from reviewed
  runtime/model resources, with hash verification, no-clobber publication and
  interrupted-copy recovery. Missing license evidence and independent offline
  qualification stay visible.

- Add **Animate This Image…** to image menus and **Repair in Generate…** to
  Problems. Both create a separate draft from the selected image and preserve
  the original; verified results return to Ingest for review.

- Open Generate as a primary section with independent drafts, shared prompt Tag
  suggestions and right-click Remix from Ingest or Dataset. Review an exact
  source image, paint an editable area, or choose generative upscale; supported
  local Swarm SD1/SDXL requests retain verified outputs and return them to Ingest.
  Masked edits preserve protected pixels and retain the original generator output.
- Separate AI analysis, generation, upscaling and model locations in Setup.
  Preview image/video family folders without moving existing models; use exact
  model metadata and labeled folder hints for reviewable setup recommendations.
  Start optional Civitai metadata lookup from a selected model's full hash.

- Open Training as a primary workspace for Dataset collections, saved training
  drafts, trainer setup, open run reviews and history. Keep the current data
  review and exact settings when switching sections. Collection membership
  remains in Dataset, and model browsing reuses the shared Models workspace.
- Reopen and verify existing training packages, inspect interrupted-package
  receipts, and keep Training status and cancellation tied to its own work.
  Registered-model lineage stays open until the separate generation plan opens.
- Include local video playback in the default app runtime. Review video clips
  and exact temporal lineage from Ingest; verified outputs copy with their own
  unreviewed temporal record. Decoding has bounded memory, cancellation and a
  hard timeout, with exact-timestamp seeking and changed-file checks.
  Source installations now require Python 3.11 or newer for the default decoder.
- Restore the shared activity strip promptly when new work begins after idle;
  progress no longer waits for an unrelated layout event to become visible.

- Fix generation connection/model binding, stale preflight results and next-step
  navigation when retained jobs exist. Keep busy requests stable, carry exact
  model roles from Models/training, and preserve generated originals when copying
  to Ingest. Outcome reviews now verify the completed Ingest transfer as well as
  image bytes and lineage.

- Make generation model choices explicit: Choose Main Model, Add LoRA and
  Choose VAE replace the normal Resource role dropdown. Show current additions
  and a direct Review / Remove Models action; keep uncommon components in Expert Settings.

- Browse registered models through category tabs, folders, cards or a list, with
  sorting and a details pane. The empty picker now offers Find Existing Models,
  starting from configured model locations for explicit preview and registration.
  Generation correctly passes its model-folder settings into the picker.

- Allow generation planning from Local Only images, unclassified local files,
  and images with blurred thumbnails. Local work remains available without
  changing display preferences; remote generation and sharing protections remain.

- Recheck generated images and their Image Knowledge before sending them to
  Ingest. Changed or unavailable results stay in the generation workspace for
  recovery and review instead of being accepted from an earlier verification.

- Pause SwarmUI source updates until verified installation backup and rollback
  are supported. Review Update explains the recovery gap and keeps the current
  generation workflow available; checking for updates remains supported.
  Late update-check results preserve changed or disconnected connections.

- Save reviewed SwarmUI source and extension-folder revisions when connecting an
  installation. Review Installation compares them later, including offline,
  and distinguishes changed, added, removed and unavailable observations.
  Git metadata inspection now rejects unsafe references and oversized files.

- Check the selected local port before starting SwarmUI and retain its launcher
  while it initializes. Startup retries cannot launch a second copy while that
  launcher is active; slow startup keeps Check Connection available. IPv6
  connections now start on the selected IPv6 loopback address.

- Prepare verified recovery copies from saved SwarmUI configuration backups,
  including while disconnected. Review a new private destination, create the
  files, and verify them again after reopening. Existing runtime files stay unchanged.

- Open or resume CollectiGen generation work from the Dashboard, including
  retained results while the generator is offline. Closing an active generation
  window keeps its progress and result available when reopened. Recover results
  explicitly and send verified images through the normal Ingest review.

- Show a specific compatibility review when SwarmUI cannot supply the required
  generation API, with an explicit connection recheck from the Dashboard.
  Display RAM and GPU memory observations from the last check. Pending health
  checks preserve a changed or disconnected connection instead of overwriting it.

- Add explicit local backups of selected SwarmUI settings and backend files.
  Review exact files before copying, reopen and verify saved copies offline,
  compare originals, and inspect interrupted copies without replacing runtime files.
  Installation review now includes supported RAM, GPU and server-wide work readings.

- Review and connect existing SwarmUI model folders from local generation Setup.
  Preview exact changes, retain a local baseline, verify saved values, and
  restore only the affected folders. Interrupted writes stay visible for a
  read-only recovery check; model files and unrelated settings remain in place.

- Add a read-only Review Installation view to local SwarmUI Setup, separating
  live runtime information from saved and unavailable details.
  Keep inspection beside local logs without changing the installation.

- Show whether an existing SwarmUI installation has tracked source changes.
  Keep connection enrollment responsive while rechecking the installation.
  Clean source alone does not enable updates while installation recovery is missing.

- Add confirmed Stop and Restart controls and a local, read-only diagnostic log
  viewer to SwarmUI Setup. Stop and restart recheck server identity and
  server-wide work immediately before sending; unavailable status blocks the
  action. Retain uncertain outcomes for an explicit connection check and keep
  changed servers behind connection review.

- Save a generation plan before opening local generator Setup and return to
  the same request afterward. Preserve prompts, settings, resources and source
  context; require fresh connection, model binding and preparation checks.
  Cancelled or failed saves keep the request open.

- Clarify actions and next steps across Models, Rules, Review Center, training
  history, package creation and Setup. Keep model registration beside its preview,
  training-history opening at the lower-right, and empty-state guidance specific
  to the current workflow. Keep rule actions beside their own list and simplify
  Recycle Bin count labels while retaining exact previews and recovery warnings.
- Preserve separate generation roles when they use the same model file, and
  let users remove a selected resource from Review. Resource changes require
  preparation again. Reviewed questions retain their original confidence instead
  of displaying an automatic 100%.
- Place Create Resized Versions at the lower-right and clarify that saving
  resolution settings covers both preferred dimensions and automatic resizing.

- Start Training Collections with Create Collection at the top left and continue
  with Build Training Data at the bottom right. Keep save and selected-image
  actions at the bottom right of their sections, simplify empty states, and
  allow collection details to be cancelled without losing the saved selection.

- Preview and restore the recommendation saved with a training plan from
  Configure Training Handoff. Show exact changed values and their reasons,
  preserve model identity and other personal choices, and keep fresh advice
  separate. Cancelling preserves the plan. Unrelated edits also retain exact
  saved learning rates and the full supported seed range.

- Offer optional verified downloads for Real-ESRGAN x4plus, Anime6B and Remacri,
  with task guidance and visible license terms. Reach the same model setup from
  resizing, automation, Setup, model selection and Models. Register compatible
  existing Safetensors files offline, and distinguish installed models from
  runtime readiness. Model weights remain optional; generative resize is unavailable.

- Add focused code-navigation maps and a repository skill for locating shared
  services, UI owners, contracts, and tests. Navigation changes are maintained
  with their code; a read-only validator detects missing paths and definitions.

- Fix resolution review and resizing for images in the configured Ingest folder
  when it is outside named libraries. Distinguish unknown-folder errors from
  Local Only restrictions, and keep protected resize versions outside Ingest.

- Separate resolution work into compact dimension review, manual resizing with
  saved versions, and policy/automation settings under Rules & Automation.
  **Continue to Resize…** opens the resize window directly; returning to
  dimensions preserves the resize draft. Remove redundant summary rows and
  **Show Next Step…** buttons. Preview and creation remain separate choices.

- Present Simple Resize (Lanczos), AI Upscale (ESRGAN), and unavailable advanced
  generative resizing explicitly. Put model selection beside its field with
  shared Models access and a read-only model/runtime check.

- Load image dimensions automatically when opening Resolution review, reusing
  the filter's unchanged results. Show loading, completion and retry states;
  dimension inspection keeps blurred images blurred and resizing retains its
  access check. Clear Dataset's completed dimension-scan message.

- Start trainer preparation with **Set this up for me** and follow the reviewed
  plan through installation, verification, and trainer selection. **Advanced
  setup** keeps existing installations, manual export, offline packs, and recovery
  available. Complete license notices now open in scrollable details instead of
  overwhelming the main page; installation and activation remain separate choices.

- Choose **Same Seed**, **Specific Seed**, or **Random Seed** directly when
  planning generation. Random choices keep their exact number in the saved
  plan; **New Random Seed** chooses another variation. Same Seed is unavailable
  when the source image has no recorded seed.

- Return to the same Training Collection when cancelling its training-goal
  dialog, with Build Training Data ready to use again.
- Preserve exact generation sampling values when editing unrelated fields,
  including seed zero and unspecified settings. Show Next Step now reveals and
  focuses the next decision without activating it.

- Avoid rebuilding the ribbon for temporary page selections while a workspace
  finishes loading. Keep the selected workspace and update its commands once
  when the prepared page replaces its loading view.

- Reduce repeated caption-rule matching while preparing training data. Captions,
  rule explanations and package source-validation checks are preserved.

- Reduce repeated filesystem checks while preparing training packages. Source
  changes, redirected paths and interrupted publication retain their existing
  validation and recovery checks.

- Organize training images in **Training Collections**. Create a collection,
  right-click selected Dataset images to add them, then **Build Training Data**
  from its full membership with a separate training goal, model/profile and
  output choice for each plan.
- Optionally include collection images using confirmed tags or reviewed
  description words and phrases. Preview rules before saving; exclusions win
  automatic matching. Removed images stay in the collection's **Ignored Images**
  view, where they can be viewed and restored without changing source files.

- Check for cancellation throughout training-package manifest validation, so
  large-package checks can stop sooner. Cancelling verification of an already
  current package now returns a cancelled result while preserving the package.

- Reduce pauses when opening Rules by allocating compatibility details only
  when needed. Legacy-source disclosure and exact rule selection are preserved.

- Reduce temporary memory when preparing Tag Encyclopedia's editable Category
  Workspace by sharing empty fields as each staged Tag is copied. Relationship
  provenance, edits, undo history and saved knowledge remain unchanged.

- Open the Rules conflict list with less background work by preparing only its
  relationship rows and the compatibility indexes those rows need. Exact rule
  selection, disabled history and editing behavior are preserved.

- Avoid a second installed-component scan on the interface thread when Setup's
  background check finishes. Reuse the prepared readiness result so navigating
  Setup stays responsive while its component controls update.

- Load diagnostic conflict rules in the background when opening Rules &
  Automation. Keep other controls available, discard outdated results, and
  offer a local retry when the list cannot be loaded. Search, disabled history
  and exact rule editing retain their existing behavior.
  Shared task-progress updates now group their paint changes so intermediate
  range and value updates do not repeatedly repaint the window.

- Prepare Dataset knowledge and initial readiness in the background when first
  opening the page. Show loading progress, retain requested command handoffs,
  and discard preparation if its inputs change or opening is cancelled.

- Keep image scope, chosen model or resize method, result destination, readiness
  and the next decision visible in generation, training and resolution dialogs.
  Generation's expert sampling controls can be revealed without changing the
  request. Model selection distinguishes the current and pending choices;
  **Use Model** verifies and applies, while Cancel preserves the current choice.
  **Show Next Step…** reveals existing decisions without starting work.

- Reuse verified Review dependencies during unchanged image-result refreshes,
  avoiding repeated saved-record parsing while retaining changed-source checks,
  queue recovery and resolved or dismissed decisions.

- Separate previous Tag-update recovery from the Dashboard's pending updates.
  Related Updates always opens its saved-work checklist. Optional caption,
  Metadata and organization reminders offer **Dismiss Reminder** without
  changing files; newer reminders and Tag recovery remain protected.

- Bring Ingest and Dataset search, stage and detail/resolution filters into
  **Search & Filters** above the gallery. Remove individual active filters or
  clear all refinements while keeping the current stage and selection. Ingest
  adds filename search; **Review Resolution…** remains in the ribbon.
- Separate resolution inspection from resizing. Inspect Dimensions shows
  read-only results; Resize Images guides size/method choices, preview and
  creation. Automatic rules and saved-version recovery remain separate.

- Reduce repeated Ingest counts: stage totals stay in tabs, preparation scope
  stays beside its options, and button labels stay concise. The gallery shows
  the incoming total and adds a matching count only when filters narrow a stage.

- Manage local SwarmUI from a dedicated **Components & Downloads → Local
  Generation** tab and a shared Dashboard card. Inspect and explicitly adopt an
  existing install, prepare a fresh install from an exact pinned source commit,
  edit its loopback endpoint, start or reconnect it, check and request updates,
  and disconnect without deleting SwarmUI or user files. Models remain in the
  CollectiGen model library and are never downloaded implicitly.
- SwarmUI startup remains visibly **Starting** while its Comfy backend initializes;
  CollectiGen keeps checking, distinguishes a live server from a missing or
  disabled backend, and routes backend configuration to the running SwarmUI
  instead of silently trying to launch a second instance.
- SwarmUI update discovery and the reviewed server-update request use the current nested API while
  retaining compatibility with its earlier flat response. Backend number `0`
  is now labeled as an identifier rather than looking like an empty count.

- Organize Models and Resolution work with compact local ribbons. Find a
  command in either window without starting work; previews, consent, saving,
  cancellation and result recovery stay beside their context.
- Find template tools and Knowledge Packs in the Automation ribbon, grouped
  Knowledge tools in Tag Encyclopedia, and both queue refresh choices in Review.
  Setup's logs and feedback tools share Help.

- Choose model folders in a purpose/family/folder table with Browse and Remove
  actions. Keep one default folder and add optional overrides for upscalers,
  generation models, adapters and supporting resources without editing JSON.

- Manage persistent folders in **Setup → Libraries & Storage**, including
  protected backups, analysis/acquired models and protected resize versions.
  **Setup Folders…** opens the same editor from Models, resizing and Automation.
  Existing files stay in place. Changing an automatic resize destination turns
  that direction off until you review and enable it again.

- Automatic image-result refresh reuses its database connection for saved rule
  results while retaining exact source checks. Bounded diagnostics distinguish
  cache reuse from remaining refresh work and explain full-scope fallbacks.

- Find supporting commands in a compact ribbon with labeled outline icons.
  Primary workflow actions stay beside the content, and moved commands have
  one visible home. Help and F1 retain workspace guidance.
- Find commands and settings with **Ctrl+K**, including partial names and small
  typing errors. Results show their location and availability; settings open
  at their existing controls without changing values. Related expert settings
  stay together. Model provider actions are grouped beside their evidence.
- Prevent a shared tooltip event-filter error during UI layout changes.
- Ingest's **Add Images…** dropdown now lives under **Import**, alongside
  external evidence; its file/folder choices and transfer previews are preserved.
- Reclaim workspace space by removing large page titles already shown in the
  ribbon, while retaining contextual information, actions and Help.
- Place the workspace name at the left of the ribbon command row in bold,
  separated from clickable commands by a vertical divider.
- Open Dataset planners from **Training** and **Generate** in the ribbon.
  Training groups planning/drafts, caption review and concept actions with
  dividers. **Resume Training Draft** and **Manage Concepts** clarify their
  purpose; the former launcher panels are removed while selection stays visible.
- Ingest and Dataset's Summary command now says **Show Summary** when hidden
  and **Hide Summary** when visible.
- Ingest and Dataset keep resolution review under **Resolution** in the ribbon.
  Resolution filtering joins **Search & Filters** beside the gallery;
  image scope and resizing confirmations are preserved.

- Models now verifies and registers installed WD, JoyCaption and Florence model
  packs with exact content identities. Setup can choose those verified packs
  through the shared selector while retaining its existing Save and component
  management actions.
- Model guidance adds typed companion requirements and separate generation
  previews. Applying a reviewed preview preserves source prompts and evidence;
  unavailable resources and unqualified adapters remain visible blockers.

- Choose exact registered model resources from a shared role/family picker in
  Models, training plans, generation and AI resizing. Search notes and sources,
  save friendly names and favorites, and revisit recent verified choices.
  Review complete generation resource sets without treating selection as adapter
  compatibility or launching a job.
- Repair public-source CI to use exported tools and the canonical test inventory,
  remove a public README link to a maintainer-only resolution document, and
  include the required resolution modules in source exports.

- Filter Ingest and Dataset by pixel dimensions, set preferred ranges, and
  preview resizing. Create original-preserving Lanczos versions with verified
  recovery, Undo/Restore and Ingest handoff. Local ESRGAN 4x supports exact
  Safetensors model identity, shared GPU scheduling and tiled cancellation.
  Two synthetic Remacri GPU cases passed; user quality/workflow review remains.
  Automatic directions are independently off by default.

- Create named training concept groups from Dataset with optional descriptions
  and explicit image membership. Reuse images across groups without moving them
  or changing confirmed facts. Prepare independent training plans from frozen
  concept snapshots, with missing/replaced-image checks and guarded save recovery.

- Put **Prepare for training** and **Generate images** beside Dataset browsing.
  Keep caption-rule diagnostics under training preparation, show selected versus
  matching scope, and preserve gallery/search state across the existing planners.
  Verified trained resources offer **Generate with this model**, carrying exact
  identity, role and lineage into a plan without submitting generation. LoRAs
  remain available for neutral export while the current live adapter lacks support.

- Build separate generation plans for reproduction, reviewed variations or new
  goals from Image Data, selected Dataset images, Models or Setup. Preserve exact
  source Metadata, inspect changes and readiness, select reviewed prompt fragments,
  and save/reload or export a complete neutral request without a running generator.
- Add an explicit local SwarmUI connection and a bounded single-image adapter,
  with exact model binding, deliberate submission, retained recovery and verified
  results for normal Ingest. A small SDXL generation and Ingest return passed local
  qualification; consolidated user review remains pending. Graphs, extra resources
  and unsupported settings retain export.
- Record useful, failed or mixed outcomes against verified request/resource
  identities and normal Ingest lineage. Later guidance reports scoped observations
  and sample sizes without changing prompts or confirmed image facts.

- Organize model folders in Setup's Models workspace with exact identities,
  duplicate locations, tags, notes and attributed lineage. Preview optional
  Civitai/Hugging Face evidence and exact staged acquisitions with explicit
  network consent, offline caches, no overwrites and retained recovery.
- Plan target-specific datasets using dated model guidance and Setup's machine
  evidence. Carry SDXL or Anima caption profiles and reviewed configurations
  together into Dataset, preserve expert settings, and keep unsupported or
  unavailable execution honest. Import reviewed local guidance updates without
  changing shipped knowledge or confirmed image facts.

## v0.99.0-alpha.1 — 2026-09-13

- Include the reviewed Star Butterfly Character, named Character Source and
  representative-Tag links in fresh-profile defaults, preserving existing aliases.

- Automatically set up an editable Character or Character Source record when
  its Tag designation is saved or Character Knowledge is opened. Reuse reviewed
  links, attach one exact match, or create a minimal record; keep ambiguous
  matches for review. Keep record editing beside the category, explain
  Character Source as series/world/origin, and label evidence as References.

- Stop suggesting Box solely from Drawer: a sliding furniture compartment
  does not establish a separate box. Retain independently supported box Tags.

- Open Knowledge provenance records immediately from **View Details…** in a
  resizable, read-only viewer, removing the second **Show Details…** step.

- Stop suggesting Shirt from Crop Top, including through Crop Top Overhang.
  Clarify that cropped construction and a loose projecting hem can describe a
  hoodie or sweater. Keep the overhang-to-crop-top relationship and separately
  confirmed garment facts.

- Show one pending Tag chip when incoming evidence and an image-wide related
  suggestion identify the same Tag, including aliases. Keep both explanations,
  correct the review count, and preserve separate owner-specific suggestions.

- Stop flagging recognized character and series titles as sentence-like Tags.
  Genuine confirmed-value warnings identify the affected Tag or Description,
  offer **Review Value** in the image editor, and affect only that T/D half.
  Explain when review is still required despite a 100/100 completeness score.

- Stop suggesting Animal solely from Animal Focus: animal-like fictional
  creatures can be the main subject without representing a real animal species.
  Keep Feral and Animal Focus compatible and preserve confirmed image Tags.

- Distinguish unassigned hair lengths on multi-subject images from definite
  conflicts. Image Knowledge shows an informational ownership check for Tags
  that may describe different people; same-person conflicts retain warnings.
  Preserve both confirmed facts and existing owner/exception decisions.

- Group Personification, Humanization, Animalization, and Furrification under
  Appearance → Form & Portrayal, together with machinery personification
  (Mecha Musume), with Appearance caption ordering. Preserve
  their distinct meanings, source-context requirements, and personal overrides.

- Flag competing feral versus furry or reviewed humanlike animal-character Tags
  on the same character, including feral/furry derivatives and cat, dog, fox,
  and wolf girl/boy forms. Preserve separate subjects, accepted exceptions,
  compatible anatomy, and the broader anthropomorphic meaning.

- Clarify Character Source choices: **Use Selected Source** applies the
  highlighted result; **Create New Source** sits beside the exact typed-name
  preview. Keep immediate reusable-source saves and image Save Changes clear.
  Pressing Enter in search no longer also activates the selected-result button.

- Stop suggesting Open Mouth from Parted Lips: the reviewed meanings distinguish
  a slight lip separation from an open mouth. Preserve independently supported
  mouth-shape suggestions and already-confirmed image facts.

- Align completed Ingest's Move to action with primary apply controls, remove
  redundant Ingest/Dataset Actions buttons, and correct overlapping Review
  preview controls, clipped preparation status and repeated explanatory text.
- Correct native accessibility notifications that could crash Image Data and
  Tag Encyclopedia, and limit exact derived refreshes to requested cache rows.
- Keep active Ingest status work when changing filters, move Review Apply
  transactions off the UI thread, and retain verified read-only browsing when
  library checks are cancelled without silently starting followup scans.

- Choose On Demand, Keep Warm, or Preload After Startup for local AI model memory.
  Reuse compatible loaded models across preparation runs, see live memory status
  and idle expiry, and release models with Free AI Memory. Other GPU workflows
  reclaim cached models through the shared job manager.
- Release warm AI models before the first-run benchmark so retained models do
  not compete with its cold measurement for GPU memory.
- Cancel queued Tag-chip scroll updates safely when their editor closes.
- Include reviewed Character/Source naming and eight Tag category, identity,
  and alias improvements while preserving existing merge aliases and provenance.
- Ship a concise version-specific guide and testing checklist with validated
  links, keeping maintainer documentation out of the tester package.

- Organize reviewed legacy Tags into their semantic families and place source-year
  labels under Source Metadata. Add four distinct reusable descriptions, retain
  exact alternate names, and merge the extra metallic-luster typo identity.
  Preserve personal overrides, ambiguous review terms, and consumer policies.

- Keep duplicate Tag merges scoped to the survivor, donor identities, and
  matching cached names. Preserve unrelated image status and the refreshed
  Tag Encyclopedia workspace; retain recovery when cache evidence is unavailable.
- Retain local code-only tracebacks for native crashes during normal startup
  and use, including windowless launches. Preserve recent traces across restart;
  diagnostic setup failure does not block the app.

- Fix dragging caption-order categories or Tags beside a compatible row in
  another output group. Confirm the group change, honor above/below placement,
  and keep the moved row visible. Explain refused moves and unchanged positions;
  preserve Parent categories, Tag membership, Undo, and the existing save path.

- Guide Related Updates through a persistent checklist with the saved changes,
  current-scope checks, and separate optional Tag recovery. Complete verified
  already-current caption/Metadata steps without a no-op write; retain partial,
  blocked and newer work. Fix the caption preview Apply button and explain busy
  caption updates.

- Finish Tag name, category, notes, and Other Name edits together with **Save Tag**
  in Tag Details. Keep close/save recovery, skip a redundant review of the same
  Tag's former preferred name, and open Character Knowledge after saving a
  character category.
- Refresh affected image dependencies after Tag edits and indexed new-name
  creation without discarding unrelated Ingest/Dataset status. Prevent nested
  saves during alias review; keep unknown coverage conservative.

- Find Setup and automation settings through searchable section lists. Remove
  redirect-only sections, make Components & Downloads directly accessible,
  and group runtime choices separately from performance comparisons.
- Manage ignored Descriptions without opening an image, configure evidence
  reading in Prepare defaults, and find Knowledge Packs beside reusable Tags.
  Keep pending edits when moving between settings and show each Save scope.
- Fix AI configuration saving after the preparation-default additions, retaining
  saved automation policies and completing the normal saved-state update.

- Preserve completed image results when updating from the older fixed conflict
  clues to editable clues with the same defaults. Accept both saved receipt
  formats across startup, Ingest, and Dataset without clearing their caches;
  actual rule and source changes still require current results.

- Place Apply below the matching-image review at the section's bottom-right.
  Automatically check remaining work after applying or restoring Tag links,
  wait through busy library work, and clear Dashboard's pending cleanup notice
  once verification finds nothing left. Keep recovery available with an
  explanation when reopening the completed review.

- Split crowded AI/Prepare and folder-organization settings into focused tabs;
  keep Save and status visible while their contents scroll.
- Expose fingerprint creation and AI result reuse duration in Prepare defaults.
  Offer the same fingerprint choice in Ingest, Dataset, and the Image Data editor,
  and support Months (30 days) alongside Hours and Days for AI reuse.

- Open one selected conflict rule in a focused, scrollable editor with visible
  Save/Cancel. Keep search and disabled-rule history in Rules & Automation.
  Explain matching modes and expose editable per-rule single-subject clues,
  count clues, and blockers instead of hiding the fallback Tag lists in code.
  Use shared Image Data Tag chips and the searchable palette for conflict,
  exception, clue, and merge/ignore input lists; retain validated wildcard
  template controls. Preserve unsupported scopes instead of silently changing
  them to image-wide matching.

- Keep a visible **Create New Source…** action in the Character Source picker.
  It points to the name field while empty, then uses the existing verified
  create-and-select workflow once a new source name is entered.
- Show cached exact-duplicate and visual-candidate badges on Ingest cards after
  a completed duplicate check. Gallery rendering never starts a scan; Scan
  Again, no-match results and reviewed-distinct decisions retire outdated badges.
- Simplify duplicate review into two-image Sets with protected pair thumbnails,
  one linked comparison, visible T/D coverage, per-image Keep/Recycle choices,
  one choice-sensitive action, image context menus and aligned detail lists.
  Restore completed same-scope results when the window reopens, replace last-only
  Undo with reviewed-distinct history, and use a conservative adjustable 95%
  visual-similarity default while always including exact matches.

## v0.98.0-alpha.1 — 2026-09-11

- Separate available alpha features from planned generation, video and broader
  training support in About.

- Improve Anohana naming and Nagatoro aliases without changing their stable
  identities, preserving reviewed definitions and active Tag lifecycles.

- Check selected or all incoming images against included Dataset libraries
  before preparation. Distinguish byte-identical and decoded-pixel matches,
  optionally include visually similar candidates, and review the summary before
  continuing preparation unchanged or opening duplicate review.

- Keep the categories chosen while remembering new Tags when opening their
  meaning questions in Review Center. Refresh verified matching images after
  vocabulary additions and their Keep decisions instead of invalidating the
  whole library.
- Create missing duplicate fingerprints during Ingest preparation by default,
  reusing valid entries and refreshing changed images. Turn this step off when needed.
- Check one Ingest image or the selected set for duplicates from the gallery
  context menu without starting preparation.
- Find gallery move destinations in one expandable menu that identifies the
  current image or selected-image count.
- Collapse or expand the Ingest and Dataset summaries with matching icon toggles;
  choose Dataset libraries from the footer without a repeated header button.
- Switch between Compact and Expanded navigation with one standalone toggle;
  remove the repeated dropdown and View-menu choices.
- Simplify left navigation to Expanded and Compact Icons, center compact rows,
  and use consistent theme-aware line icons. Restore old Hidden preferences as
  Compact Icons.

## v0.97.0-alpha.1 — 2026-09-11

- Compute one caption projection per training candidate and reuse it for readiness
  and TXT health, preserving source verification, stale guards and recovery.
- Classify stylized blush-sticker cheek marks as Facial Mark without implying
  emotion or physical adhesive material. Set cleavage cutout to a sensitive
  reusable minimum with its suggestive-clothing flag; stronger independent
  image evidence still raises the overall rating.

- Open Image Data with one complete character-panel refresh and indexed category
  anchor lookup, avoiding intermediate renders and a scan of every known Tag.

- Keep the Ingest Summary readable at its narrowest supported pane width,
  preserving wrapped text and the user's Show/Hide choice.

- Reflow Ingest and Dataset gallery columns when Summary changes the viewport width,
  retaining existing cards and the selected images.

- Add remembered Expanded, Compact Icons, and Hidden modes to the shared left
  navigation across every section. Ingest and Dataset now remember separate
  Summary visibility choices, and selecting an image no longer changes gallery
  width by opening a side pane.

- Add **Reorganize Selected Images…** to Dataset selection and image-card
  actions. Reapply current folder and filename preferences through the existing
  verified family-move preview, including same-folder hash renames and Undo.

- Remove the duplicated **Image Knowledge complete** status block from the
  inspector Summary when the user is already browsing Dataset's Complete stage.
  Keep incomplete, warning, loading, and held status guidance visible.

- Refresh pending Tag suggestions once after a Tag edit, preserving selection
  and scroll position. Reuse the selected category instead of repeatedly
  searching the full category list while updating Tag Details.

- Preserve exact hash-locked brand SVG bytes in fresh Windows checkouts.

- Retain compatible saved results across restarts and unaffected image status
  when restoring retired Tag relationships. Stabilize legacy retirement records
  on reload and show the refresh reason and phase in the Tasks panel.

- Remove the permanent Correct image facts tab and matching-image command from
  Dataset. Dashboard opens Tag maintenance in a separate window when an update
  is pending, with conditional access to the last correction's recovery.

- Restore Asian and 42 other useful Tags retired too broadly, including human,
  broad footwear and swimsuit construction. Separate known personal background
  from Species, preserve context requirements, and keep personal removals under
  explicit Restore with corrected records.

- Add local SDXL 1.0 LoRA training from a verified package. Review images,
  captions, settings, resources and output before starting; monitor progress,
  cancel and explicitly resume supported checkpoints. Verify results before
  registering model lineage. Keep manual packages for unsupported configurations.

- Set up managed or compatible existing trainer software, save resource
  locations and use offline packs. Review installation, activation, repair and
  rollback. Recover a retained process even when its package has changed or gone
  missing; restore the package before verifying output or resuming training.

- Qualify the first training profile for the exact official SDXL 1.0 base,
  rank 32, BF16 training, FP16 output and gradient checkpointing. This provides
  a foundation for newer model support; it is not a quality recommendation.

- Preserve active search and category filters when a new SDXL Tag is saved,
  while keeping its saved identity open in the editor. Ignore a delayed editor
  scroll callback after its window has been deleted.

- Keep repeated Tag creation responsive in large vocabularies by reusing
  unchanged knowledge records and preparing refreshed indexes in bounded steps.
  Extend verified new-Tag indexes without rebuilding unchanged ownership, avoid
  duplicate palette renders, and reduce temporary sorting and alias allocations.
  Preserve staged category edits, undo history, image drafts and verified-save
  recovery when saved inputs change or the editor closes.

- Reuse unaffected image readiness after Tag, category and identity changes.
  Let preparation safely pause background status checks, preserve progress,
  and show advancing finalization without repeating completed image work.

- Save Tag Details in the background with visible progress, verified recovery,
  and preserved drafts on failure. Reuse prepared image-editor Tag palettes,
  check cached rename/alias impact off-thread, and avoid rebuilding an unchanged
  Category Workspace when closing Tag Details. Build the initial pending Tag
  list once after related suggestions are ready. Reuse Tag identity lookups
  within each conflict check without retaining stale results across edits.

- Qualify the internal save/resume hooks with generated SDXL GPU training,
  exact continuation and recovery after cancellation or interrupted writes.
  Keep selected-resource and application training qualification separate.

- Prevent tiny temporary windows while opening image and Tag editors. Keep
  removed previews and issue controls owned until deletion, load Tag Details
  once per navigation, and handle footer cleanup during repeated editor use.

- Stop suggesting sitting from every sitting split, or tongue out from every
  `^q^` face. These Tags allow alternatives that do not establish those facts.

- Keep images with missing or filler-only Descriptions in Partially Prepared,
  even when their Tags earn a high completeness score. Refresh older cached
  readiness results and explain the missing Description in Ingest.

- Reuse unchanged startup and Ingest status, adapt compatible saved Description
  results, repair only missing dependency coverage, and avoid repeatedly
  searching the entire Review queue during refresh finalization.

- Preserve exact image scope after large background refreshes and retain
  verified unchanged preparation statuses instead of triggering another
  full-library classification pass.

- Add a right-click and keyboard actions menu to Tags to Review, with Tag Details
  for known tags and the applicable existing review commands.

- Allow related Tag suggestions to be ignored on the current image, with batch
  Undo, saved suppression, and restoration from Ignored. Correct raised-arm/hand
  and decorative cheek-mark relationships that suggested unsupported Tags.

- Avoid duplicate character sentences when descriptions already use the plain
  name of a character with a parenthetical Tag qualifier. Omit those qualifiers
  from automatic wording while preserving confirmed source attribution and edits.

- Add internal trainer save/load hooks with exact resume-position checks and
  independently retained checkpoint journals. Preserve completed checkpoints
  after stopped writers or torn later records; application training remains gated.

- Make What's New focus on available features, improvements, and bug fixes,
  with clearer current notes and no internal training or test-maintenance entries.

- Bind SDXL prerequisite admission and new checkpoint companions to the exact
  continuation policy, recipe, resources and current software evidence. Reject
  changed contracts before inspecting optimizer/RNG payloads; preserve legacy
  checkpoints and keep selected training and application resume gated.

- Add local affected-check reports with guarded evidence reuse, fresh per-module
  test processes, and opt-in Qt fixture cleanup. Review shipped knowledge changes
  and direct dependencies for product fit, completeness, and exact source evidence
  without re-reviewing unchanged unrelated records.

## v0.96.0-alpha.1 — 2026-09-09

- Add a versioned, generated-only training resume adapter with exact progress
  and image order. Isolate data-loader and console logging randomness, verify
  retained checkpoints, and compare uninterrupted and resumed training without
  enabling application launch.

- Add bounded, receipt-bound training-state recovery checks and a generated
  fresh-process restore experiment. Detect incomplete state and silent RNG
  restore failures; this internal TRN-04 work enables no application launch.

- Preserve progress and Cancel controls when a panel moves out of a dialog
  that closes before its new window attaches the shared status footer.
  Keep mixed dialog action rows stable so existing Close buttons remain valid.
- Refresh release fixtures and public documentation for the current workflows.
  Accept equivalent documentation line endings without weakening archive-byte
  integrity checks, and retain the exact completed-task history route.

- Exercise the pinned SDXL trainer's complete generated fresh-run loop, including
  image/caption preparation, VAE and text encoders, gradient accumulation and
  verified intermediate/final LoRA saves. Use explicit UTF-8 console output on
  Windows. This internal TRN-04 qualification retains normal connectivity;
  learned-resource training, state resume and application launch remain gated.

- Qualify generated SDXL U-Net LoRA updates on the local GPU in FP16 and BF16,
  with unchanged base weights, finite saved adapters, verified read-back and
  post-process output hashes. Retain normal connectivity and exact process,
  cancellation and stale-evidence checks. This internal TRN-04 milestone does
  not yet enable application training, managed setup or model registration.

- Fill 416 missing color Tags across 42 footwear, clothing and accessory
  families, including sneakers, sandals, boots, camisoles, aprons and jackets.
  Preserve existing Tags and add scoped Color relationships and precise
  construction definitions. Footwear replacement choices now resolve to built-in
  exact Tags; personal overrides and image confirmation remain authoritative.

- Keep completed Ingest library/folder moves on an exact source/destination
  refresh path, preserving unrelated cached images and avoiding library-wide
  derived repair, automatic AI and duplicate intermediate Dataset resets.
  Simplify the final move preview with visible destination, count, filenames
  and warnings; move technical transfer/policy guidance into Help without an
  inline details section.

- Offer retired-Tag replacement review for incoming Tags as well as confirmed
  Image Knowledge. Add Selected opens the same choices; blue/pink footwear
  includes an explicit create-or-select sneaker option. Replacement ignores the
  old suggestion on this image, preserves raw evidence, and supports Undo/Save.
- Stop suggesting demon and monster from demon girl or demon boy alone. Preserve
  independently supported demon-to-monster relationships and personal overrides.


- Bind SDXL prerequisite admission to normal-connectivity tokenization and the
  exact runtime evidence. Package, recipe and selected resources are rechecked;
  legacy or stale results cannot grant training readiness. Correct the trainer
  preview's obsolete network-denial requirement. Generated native tokenization
  passes; training, managed setup and verified outputs remain TRN-04 work.
- Move the T/D badge legend into page Help. Badge tooltips focus on the image's
  coverage, findings, and recorded AI scan dates.

- Keep sensitivity-only Tag saves on the targeted content-rating refresh path.
  Preserve readiness-cache reuse, skip unrelated gallery/lookup rebuilding,
  and ignore duplicate unchanged saves. Rename-derived refreshes now combine
  stable-ID dependencies with indexed old/new spellings and reuse the cached
  impact audit. Rename readiness still uses a global context fingerprint;
  this does not claim that all rename-triggered status checks are eliminated.

- Complete reviewed built-in Tags for lavafall, licking breast, yellow platform
  sandals, and Judy Hopps with her Zootopia source. Add precise definitions,
  aliases, categories, and scoped relationships. Preserve the reviewed sensitive
  minimum for nude, questionable minimum for no panties, and explicitly
  unclassified no nipples; clothing or absent anatomy alone does not establish
  stronger sexual content.

- Add an internal native SDXL loading qualification that uses the selected
  installed trainer runtime with normal network access, shared process recovery
  and exact input checks. Generated-only loading checks no longer require
  AppContainer/WFP or forced offline environment overrides. Existing diagnostic
  receipts remain unchanged; application training launch is still unavailable.

- Hide Image Knowledge Tag source-removal buttons unless one selected Tag has
  an exact matching Training TXT or managed Metadata value. Each source action
  appears independently; its correction preview and Save behavior are unchanged.

- Make Dataset background readiness use the same current TXT/Metadata findings
  as image inspection, so obsolete pending source findings do not keep complete
  images partial until clicked. Recheck older saved-only status projections once;
  retain unchanged restart reuse, unreadable-source findings and image evidence.
  Queue and coalesce edit-triggered refreshes instead of reading sources on Qt.

- Stop Ingest and Dataset from overwriting each other's saved image-status
  results. Keep separate bounded cache entries across restarts, preserve
  existing cached rows during upgrade, and retain the scan reason in progress
  details when a new classification is needed.

- Classify empty Image Knowledge records as **Unprepared** in Ingest and
  Dataset when no Tags or Descriptions are saved or pending. Keep pending
  evidence, saved content and other diagnostics in **Partially Prepared**;
  gallery counts and restored assessments use the same rule.

- Keep concurrent scan progress rows in a stable order during updates, so
  task labels, counts and elapsed times no longer swap back and forth.

- Add an internal generated-only trainer compatibility candidate using LPAC and
  exact sandbox-scoped persistent Windows traffic blocks. Unmodified Python
  startup, generated SDXL model loading, root/child file and traffic controls,
  cancellation, deadlines and controller-failure recovery pass. Generated loading
  has a separate evidence schema and explicit qualification command; training launch and general offline
  readiness remain held. No application workflow or alpha version changes.

- Make T/D gallery colors independent: pending Tags with no Descriptions show
  yellow T and black D. Attributed Tag conflicts affect T only; general image
  problems remain on the border and in hover/accessibility details.

- Flag competing breast-size Tags for a single subject through the shared
  diagnostic conflict rules. Separate confirmed subject owners remain valid;
  unclear ownership stays reviewable, and no image Tags are removed automatically.

- Skip the Prepare results popup after a successful single-image run, including
  Prepare Image from the editor. Keep refreshed findings available for review;
  batches, cancellation, conflicts, and failures retain their result summary.

- Consolidate Review Pending Tags into one selectable, scrollable chip list.
  Tooltips explain incoming evidence or the exact relationship and owner scope;
  mixed selections retain staged Add Selected, drag/drop, and one-step Undo.

- Show **Clear Character Identity** inside Characters only when there is identity
  or source data to clear. Remove the redundant **Edit Character Tags** button.
  Compact the empty pending Descriptions section, group its review actions,
  and show source-removal buttons only for a matching selected finding.
  Remove the blanket **Clear Confirmed Data** footer button. Confirmed prose
  now has a focused **Description Actions > Clear Descriptions…** command with
  confirmation and Undo; Tag removal and character correction stay in their sections.

- Stop suggesting `jewelry` from `choker` alone. Specific choker Tags still
  suggest `choker`; separately supported jewelry relationships remain available.
  Existing confirmed image Tags and personal relationship overrides are preserved.

- Replace gallery AI scan-age labels with an always-lettered T/D circle.
  Green means complete saved coverage, yellow pending review, red a problem,
  black nothing saved or pending, and gray partial or unassessed coverage.
  Keep recorded AI dates on hover; loading no longer claims a scan never ran.

- Omit repeated **Needs review** captions from Ingest's Unprepared cards and
  **Problem** captions from Partially Prepared cards. Retain colored status
  badges/borders, full hover and accessible detail, and underlying blockers.

- Remove the dedicated Move to row from Unprepared and Partially Prepared
  Ingest views. Offer destinations through image right-click options and the
  selected-image Actions menu; retain Complete's primary move button and Undo.

- Compact the complete-image Ingest summary into a short status and next step.
  Keep AI coverage and human-review explanations under **Readiness Details**,
  leaving confirmed Tags and Descriptions closer to the top of the inspector.

- Keep long tooltips compact and wrapped near the hovered control. Reduce
  repeated Tag category and gallery guidance, retain full accessible detail,
  and apply the saved tooltip preference as soon as the app opens.
  Image cards show their current status or specific finding, without score
  boilerplate, retired whole-image review notes, or generic destination advice.

- Show the Image Data editor's Tag panes side by side at its normal 1180×760
  size, with Add Tags/Review Pending on the left and existing Tags on the right.
  Wrap actions within each pane and retain stacking for narrower workspaces.

- Remove the legacy whole-image review requirement from library moves,
  including cloud and shared folders. Destination rating exceptions now show
  policy warnings with a **Move with Warnings** action. Retain actual finding
  blockers, prohibited-content safeguards, Local Only consent, and verified
  transfer/recovery checks; moving never marks Image Knowledge reviewed.

- Unify operational feedback in a distinct status footer for each window.
  Main scans and queued tasks appear in the main footer; Image Data preparation
  and dialog work use their own window. Keep footer actions on the right and
  passive notifications in the same area, with full details available. Include
  previously invisible automatic refresh jobs in background progress.
  Keep the footer compact with overall progress by finished task count, up to
  two aligned active-task bars, and a complete expandable task list. Waiting
  work shows its state instead of an idle progress bar; queued Setup work is
  counted once as it starts running. Use matching filled buttons and move
  supporting status messages into Show Details.

- Speed up Image Data and Tag creation: load Ingest context and previews in the
  background, keep the latest inspection and reject stale results. Render initial
  Tag chips once and wait safely for first-use editor loading. Creation avoids
  rebuilding hidden Tag Details, scanning image usages or synchronously rebuilding
  the Category Workspace. Saved-source guards, retry and image Save/Cancel remain.

- Make image Tag review use side-by-side panes when space allows: Review
  Pending/Add Tags on the left and confirmed Tags on the right. Keep search,
  categories, conflicts and Favorites/Recent together above both panes, with
  shared filtering and stable state across tabs. Preserve divider proportions,
  narrow-window stacking, visible review actions and staged edits; disclose
  full conflict explanations from the compact summary.

- Preserve completed Dataset and Ingest status checks in bounded disk
  checkpoints, including cancellation and worker failure. Reuse status across
  tag-observation counter and JSON-formatting changes, while tracking shipped
  character relationships that affect caption health. Dataset explains missing,
  outdated or unavailable saved status. Ingest keeps saved display status
  separate from completion of configured automatic preparation.

- Fix Dataset remaining at **checking** when opened during startup validation.
  Retain the pending image-status filter and resume it when background work
  finishes, with current-scope checks and clear waiting or retry messages.

- Shorten character setup from the image editor: open the reusable Tag form
  directly, keep Character Source on the character's Identity tab, and create
  and select a missing source from its search results. Return to the image
  after successful Tag creation and staging. Source/character records retain
  verified independent saves, duplicate review and the image Save/Cancel boundary.

- Fix saving staged image edits before **Prepare Image** when the sidecar
  changed after the record was loaded. Use the existing recovery review before
  preparation starts; preserve pending edits and newer saved Image Knowledge.

- Fix saving after Image Knowledge changes while the editor is open: merging
  removed Tags, fields or character entries no longer produces an internal
  object value or a bogus Tag-identity error. Preserve pending edits, reviewed
  conflict choices and the existing verified recovery transaction.

- Fix Image Knowledge remaining incomplete after a resolved character/source
  review. Aliases, stored identities, source-specific deferrals and edited
  descriptions now share the same review calculation; unnamed subject details
  need no invented identity. Dataset refreshes the card and Issues from current
  source evidence, retaining real pending findings and separate output health.

- Show retired Tags still on an image with their recorded removal reasons and
  reviewed replacement choices. Replace or remove them as an undoable image edit;
  **Restore Globally…** is a separate, explicit System Knowledge action.
  Missing alternatives use the existing confirmed Tag-creation workflow.

- Add **Clear Character Identity** to the image editor: one undoable correction
  for character/source Tags, named associations and matching descriptions.
  Preserve appearance/outfit facts and raw evidence; clean safe name/source
  wording and report whole-sentence removals where needed to avoid fragments.
  Save retains per-image rejections and turns automatic identity additions off.

- Stop suggesting or safely expanding `animal` solely from confirmed `bug` or
  `insect`, including butterfly paths through `insect`. Preserve the taxonomy
  for search and all already-confirmed Image Knowledge.

- Stage a confirmed character's reviewed, unambiguous source Tag and add missing
  character identity to image descriptions. Separate image controls and durable
  removal/edit overrides preserve manual choices, existing prose, raw AI evidence
  and Save/Cancel. Ambiguous, conflicting, ignored or review-only relationships
  stay held. When the character is already named, insert a missing confirmed source
  after it; preserve existing source wording.
- Show the real image-save failure, name unresolved Tag values, and focus the
  identity-repair action instead of reporting every refusal as lost write access.
  Character recognition now follows stored stable identities and merge redirects.

- Fix training package export after changing the target model family,
  version or base identity. Refresh split recommendations from the same
  inspected images while preserving explicit roles, exclusions, permission
  review and duplicate evidence. Invalid overrides remain blocked.

- Add package-specific image policy review to the trainer preview, with crop,
  transparency and unmeasured-case filters. Preserve exact captions and roles,
  and show finite reference predictions separately from actual trainer evidence.
  Training and dataset-parser readiness remain held; no files are changed.

- Add a distinct registry-read trainer-sandbox qualification candidate with
  exact policy receipts and generated file, socket and recovery controls.
  Full generated loading remains held at Python's asynchronous-runtime import;
  both tested Python versions reproduce the hold. Preserve offline and training
  launch gates; no installer or alpha build is enabled.

- Complete the authorized generated trainer-startup capability comparison:
  registry-read permission alone resolves manifest activation and starts the
  unmodified copied Python interpreter; COM alone does not. Keep production
  sandbox policy, offline readiness and training launch unchanged.

- Add generated Windows startup regression controls that isolate the stricter
  trainer sandbox hold to manifest activation despite successful file reads.
  Record reviewed managed trainer installation as remaining Setup work;
  no installer, broader permissions or training launch is enabled.

- Add an explicit least-privileged Windows loading policy with read-only
  loopback-exemption checks and verified package-access controls. Native
  startup testing identifies an access-denied boundary on the qualification
  host, so this stricter mode remains unqualified; no fallback or training
  readiness is granted. Ordinary restricted loading remains separate.

- Qualify complete generated SDXL component loading inside the Windows
  restricted process, with verified software copies, read-only inputs and
  exact result and recovery receipts. This internal check preserves the
  remaining offline, learned-model compatibility and training-launch gates.

- Add an internal Windows restricted-process foundation using generated
  inputs, verified process tokens, isolated work permissions and recoverable
  profile cleanup. Native tests check local network delivery and file access.
  Complete offline model loading and managed training remain unavailable.

- Bind a verified training package and exact recipe to registered SDXL
  resources, complete tokenizer structure and measured tokenizer behavior.
  Fresh package/component rechecks reject stale evidence. This internal
  prerequisite check preserves separate learned-model, offline and launch
  gates; the trainer preview retains its existing holds.

- Check generated SDXL encoder and conditioning values against independent
  numerical references in the contained trainer runtime. This internal F32
  calibration strengthens compatibility evidence while selected resources,
  offline execution and training retain their separate readiness gates.

- Qualify generated dataset token arrays against both actual SDXL encoder
  input-embedding tables in one contained run, preserving exact image/caption
  pairs and package settings. This internal check uses generated resources;
  learned-model compatibility, offline execution and training remain held.

- Add a contained package-specific preparation check for measured, unchanged
  RGB PNG images. Verify exact captions, pixels and every repeated exposure
  against a fresh package replica; retain crop, transparency and unsupported
  settings as holds. This internal check does not enable training.

- Qualify native dataset settings and actual batches from a verified generated
  training package. Preserve exact captions, role counts and package files;
  retain crop and transparency warnings. User datasets and training stay held.

- Measure the pinned trainer's actual generated image/caption batches, including
  bucket crop, resizing, alpha loss, text preprocessing and paired repeat counts.
  Keep exact package-policy verification and managed training unavailable until
  their remaining gates pass; original images and Image Knowledge stay intact.

- Qualify complete generated SDXL and standalone VAE loading through bounded
  local tensor reads and explicit CPU assembly. Exact values survive all
  conversions and VAE replacement; missing, changed or unsupported inputs hold.
  Selected learned models, offline execution and training remain unqualified.

- Add a contained generated-file decoding check for local training prerequisites.
  Tiny F16/BF16/F32 tensors retain exact CPU values and bytes; missing, changed
  and corrupt inputs hold without fallback. Full model loading, compatibility,
  offline execution and training remain unqualified.

- Add an internal full SDXL tensor-layout check before model loading. A pinned
  public meta-tensor experiment established 2,513 checkpoint/248 VAE shapes;
  the contained component reader reports structural mismatches without changing
  resources. Actual weight loading, compatibility and training remain unverified.

- Bind selected local SDXL tokenizer behavior to a fresh component selection
  through contained profile, runtime and final component checks. Unsupported
  configurations and stale inputs hold; generated fixtures passed the complete
  internal CLI. Model loading and training remain unavailable.

- Qualify the pinned SDXL trainer's two-encoder caption chunking, padding and
  truncation using generated local tokenizer files in the contained runtime.
  The internal probe binds exact semantic checks to software/process evidence;
  real component compatibility, model loading and managed training stay held.

- Check explicitly selected SDXL base/VAE identities and two local tokenizer
  file sets in a contained, cancellable helper. This internal prerequisite tool
  detects missing or changed inputs without discovery, downloads or component
  loading; semantic compatibility and managed training remain unqualified.

- Contain trainer source inspection, software inventory capture and parser
  preparation in recoverable helper processes. Stalled selected-software reads
  can be cancelled before a trainer starts; exact preflight evidence remains
  distinct from training readiness.

- Observe the parser's live native modules and match selected module filenames
  to verified software inventories before acknowledging parser completion.
  Keep external OS dependencies and unobserved runtime behavior explicit;
  this internal qualification does not enable training.

- Isolate trainer input verification in owned helper processes so blocked input
  reads cannot prevent controller cancellation or deadlines. Preserve GPU holds,
  crash recovery and exact verification receipts; managed training remains
  unavailable pending the remaining training checks.

- Bind the selected trainer environment and base Python to complete software
  inventories, with byte and directory drift checks, cancellation and shared
  verification deadlines. This internal tool preserves legacy process
  recovery and does not enable training or claim complete runtime/offline readiness.

- Add strict SDXL LoRA setting validation and an internal, contained parser
  qualification tool. The pinned installed parser passed four synthetic config
  round trips under a recorded package-metadata profile. Complete runtime code,
  offline model loading and managed training remain unqualified.
- Add an internal Windows trainer-process owner, qualified with synthetic child
  processes for cancellation, crashes, bounded private evidence and recovery.
  This does not enable training; runtime, output and user-facing launch gates
  remain pending.
- Review an SDXL LoRA trainer proposal after creating or verifying a training
  package. Inspect exact captions and roles, adjust bounded recipe settings,
  and see every translated, approximate or unsupported request with its next
  action. Package/model identity is rechecked; training remains unavailable
  pending trainer, tokenizer, geometry, machine and recovery qualification.
- Choose and register an exact local `.safetensors` base model from Training
  Setup. Search registered identities, reverify local availability and carry the
  full file fingerprint into the portable training handoff. Family declarations and
  trainer compatibility remain separate from verified file identity.
- Add a shared private model registry with cancellable inspection, stale guards,
  recoverable writes and verified package/parent/output lineage for future
  adapters. This adds no model loading or trainer execution.
- Complete the internal trainer adapter investigation: record exact Kohya_ss,
  sd-scripts and OneTrainer source boundaries, loss-aware synthetic configuration
  checks, and the proposed SDXL LoRA execution/recovery contract. No trainer
  execution, installation, downloads or application behavior changes are added.

## v0.95.0-alpha.1 — 2026-09-06

- Inspect the selected training image in **Caption Review**: see its intended
  package caption, declared goal and profile, and each recorded source fact's
  emitted, combined, omitted or held treatment with exact owner and reason.
- Page through long captions and large fact sets, return to the same protected
  image preview, and open the existing Image Knowledge editor when a fact needs
  inspection. Refresh holds clear stale text and preserve the frozen plan.
- Keep model-token measurement and training-quality effects explicitly unknown.
  Goal-specific questions guide review without scoring, rewriting or removing
  facts. Caption rotation and trainer execution remain unavailable.

## v0.94.0-alpha.1 — 2026-09-05

- Search large Datasets in the background while keeping the interface usable.
  Repeated searches reuse normalized filename, Tag and Description data;
  changed library data invalidates the saved search view.
- Page and select incoming images without repeatedly sorting the entire
  inventory. Current image states and exact preparation scope remain visible.
- Navigation qualification now reports its current phase during long runs.
  Existing responsiveness limits and verification requirements are unchanged.

## v0.93.0-alpha.1 — 2026-09-05

- Review cached byte matches, identical decoded pixels and possible visual
  similarity alongside your training candidates. Coverage and unchecked images
  stay visible; similarity leaves inclusion and split choices under your control.
- Compare the exact training scope in Duplicate Review, mark intentional
  differences, then return to the same plan with refreshed image evidence.
  Filter and page related pairs, or jump directly to either candidate.
- Saved training drafts and packages retain the exact comparison snapshot.
  Older drafts remain readable; missing or stale cache entries stay unchecked.

## v0.92.0-alpha.1 — 2026-09-05

- Preview the impact of Prepare options on the exact Ingest or Dataset scope.
  Inspect planned steps and current Description eligibility, review needs,
  unchanged results and unavailable images before starting. Future AI output
  remains explicitly unknown.
- Filter the read-only results by outcome and page through exact image details.
  Checks run in the background, cancel safely and discard results after scope
  or model configuration changes. Previewing saves nothing and runs no AI.
- Clarified that full Prepare saves defaults on Start before checking whether
  the run can proceed; focused actions use temporary choices. Accepted runs
  retain the exact image scope shown in the options dialog.

## v0.91.0-alpha.1 — 2026-09-05

- Dataset's Summary groups current Image Knowledge state, confirmed Tags and
  Descriptions, Characters and source availability. Compact previews expand
  to every fact; exact source identities and paths stay in Source Details.
  Edit Image Data opens the established editor directly.
- Plan Training Dataset now offers exact Selected Images and Matching Results
  counts, including matches across gallery pages. The read-only plan freezes
  the chosen ordered image identities while keeping the originating view.
  Changed libraries, searches or scopes cannot deliver an obsolete plan.
- Empty Complete views without a backing index avoid full-library scans;
  empty-record stage counts use the catalog size directly. Synthetic 20,000-
  image operation checks protect this fast path and its authority boundary.
- Expanded synthetic journey and visual gates cover matching scope across
  pages, narrow goal selection and long Image Knowledge disclosures.

## v0.90.0-alpha.1 — 2026-09-05

- Correct Image Knowledge directly from a training candidate or finding and
  return to the same review. The canonical editor opens in the background;
  this route keeps image bytes, embedded Metadata and Training TXT unchanged.
- Refresh changed candidate evidence without rereading unchanged images.
  Shared knowledge changes reassess the exact frozen selection. Draft identity,
  overrides, configuration and valid permission decisions remain intact, while
  dataset observations and affected readiness update together.
- Cancelled, failed or stale refreshes retain the previous review with a retry
  and a package hold. Closing unfinished refresh work explicitly discards its
  unsaved plan changes while keeping saved image corrections and drafts.
- Fixed Enter in training search/page input closing the review, and fixed
  indexed Dataset startup failing while restoring cached workflow state.
- Added a versioned synthetic Dataset-to-training journey gate with actual
  editor saving, draft/package preview, 10,000/20,000-candidate work bounds,
  measured input feedback and rejection of stale or incomplete test evidence.

## v0.89.0-alpha.1 — 2026-09-04

- Reduced cold Dataset stage-filtering work for large libraries by reusing a
  single exact cached availability snapshot and skipping readiness-cache
  restoration when no index exists. Unchecked and unavailable files retain
  their holds, and action preflights still verify current storage authority.
- Made training candidate review searchable and paged. Finding jumps now open
  the exact page directly, with at most 100 candidate rows and one shared
  protected image preview. Filters and page changes leave the frozen training
  selection intact, and overrides retain the selected image on its page.
- Training review now leads with a short status and next action. Candidate
  overrides sit beside the review, permission and configuration actions live
  in their respective tabs, and detailed limitations remain in Manifest Preview.
- Added named performance gates and a workflow evidence composer that verifies
  required visual, navigation, large-library and automation reports against
  their current application sources and runners. Missing, stale or failed
  required evidence cannot qualify a candidate.

- Clarified planned machine-aware beginner guidance: goal-specific configuration
  recommendations, local capability and measurement evidence, understandable
  tradeoffs, and preserved expert settings across training and generation.
- Added planned model/method/workflow knowledge and video investigation to the
  roadmap, connecting beginner training and generation guidance to explicit
  generator/trainer integration and selective capability-reuse evaluations.
  This documentation update adds no runtime model, tool, or video support.
- Recorded the fast, modern, user-controlled automation and quick manual-review
  interface goal, with a roadmap-linked audit of prior alpha screenshots,
  current workflows, and performance/test evidence. Recommendations remain
  planned work; this documentation batch changes no application behavior.
- Clarified the primarily offline image-to-training-and-generation product
  direction, optional internet enrichment, and README workflow navigation.
  This documentation update does not add training or generation integrations.
- Added a read-only training candidate planner. It freezes only the explicit
  image selection and records the goal, exact profile projection, stable
  library identity or content hash, decoded pixel details, concrete reasons,
  byte-identical groups, and explained overrides in a reproducible preview. It
  neither writes a package nor changes the source library, and keeps Image
  Knowledge completeness separate from dataset readiness.
- Added **Plan Training Dataset…** to Dataset selections. A short goal and
  caption-profile step runs the frozen candidate inspection in the background,
  then shows layered evidence and a source-neutral manifest preview. Changed
  selections and cancellation are held without writing files, and large plans
  use bounded candidate pages and a compact fingerprinted summary.
- Training candidate reviews now allow one explicit include/exclude and
  training/validation/holdout override per image with a required reason. Users
  can atomically save the exact source-neutral plan as a recoverable draft and
  later rebuild only its stable library identities from current source bytes;
  unresolved local-only identities never broaden into a partial selection.
- Training plans now recommend deterministic training, validation, and holdout
  roles by stable hash while keeping byte-identical sources in one group.
  A dedicated Dataset Evidence view names split integrity, exact-caption
  diversity, caption-term co-occurrence, resolution/aspect balance, and
  filename leakage with counts and reasons rather than a quality score. Missing
  derivative and perceptual relationship authority remains visibly unverified.
- Training plans now keep creator/source, license, consent or use restrictions,
  and real-person/privacy evidence in a separate source-neutral layer. Raw
  Metadata, generator provenance, content ratings, and Image Knowledge never
  imply permission. A required-reason user disposition is bound to the exact
  included images and evidence, acknowledges unknowns before proceeding, and
  resets after relevant changes without claiming legal clearance.
- Training drafts now carry a versioned trainer-neutral handoff configuration.
  Training Setup explains target/profile compatibility, base-model
  lineage, resolution and crop implications, captions and stable trigger/class
  terms, repeats, validation, regularization limits, expected outputs, and
  approximate time/disk/VRAM needs. Defaults cite their scope and reason,
  advanced changes require an explanation, and the manual package makes no
  unsupported Kohya_ss or OneTrainer claim.
- Completed the training-package handoff. Preview names every image,
  caption, transform, role, exclusion, generated file, destination, and lineage
  record. Creation uses private staging, a durable recovery receipt, no-replace
  publication, full read-back, unchanged-source checks, and Local Only
  confirmation when needed. Existing packages can be verified or compared.
  Recovery of an interrupted commit-ready stage requires the same live
  candidate plan. Nothing installs or runs a trainer.
- Dataset now keeps preparation as the primary action in **Unprepared** and
  **Partially Prepared**. Training TXT filtering and selected-image export stay
  in **Complete**, and leaving that stage clears any hidden Training TXT filter
  so it cannot silently narrow incomplete images.
- Made the final **Move to Library** preview easier to scan. It now leads with
  the destination and ready/held counts, gives the exact family table most of
  the window, keeps detailed paths and safety reasoning inspectable, and places
  the unchanged Local Only confirmation directly before one primary move
  action.
- Changed default organization routing so a missing value skips that folder
  level and continues in configured order at the nearest resolved parent. The
  named fallback folder is an explicit opt-in, and multiple confirmed values at
  one level form one normalized, alphabetically ordered destination component.
- Move previews now separate blockers from preferences already applied
  automatically. Each named library now has an explicit conservative-by-default
  choice to accept a confirmed in-policy content rating without the separate
  whole-image review marker; missing, over-limit, suspected, and prohibited
  safety cases remain protected. Zero-ready previews lead to the exact held
  images without an irrelevant privacy checkbox or duplicate move scope, and
  show where destination safety preferences are saved.
- Completed a cross-application workflow and layout review covering all seven
  workspaces. It confirms where commands belong, how context moves between
  pages, and how compact, full, empty, error, and recovery states fit together;
  the remaining clean-machine and direct accessibility checks stay reserved
  for the final beta gate.
- Made the image editor respond to the current image state. It labels
  preparation as an optional re-run when the image is already complete, and
  replaces its save action with disabled **No Changes to Save** until an edit
  is staged.

## v0.88.0-alpha.2 — 2026-09-03

- Added a persistent trust-until-changed workflow index for Ingest and Dataset.
  After the first classification, unchanged image families restore their
  preparation stage and readiness without reparsing TXT or Image Knowledge.
  Image, TXT, or sidecar size/timestamp changes invalidate only that image;
  relevant rules or preparation-policy changes invalidate the derived
  projection without changing portable image data.
- Hardened warm startup around that projection. Inventory discovery now reports
  processed counts and elapsed time before a total is known and remains
  cancellable; saved libraries become browse-ready after signature validation,
  while preparation, moves, edits, and other writes remain paused until startup
  initialization finishes. External image/TXT/sidecar changes invalidate only
  their family before Dataset publishes it as current, and disposable cache
  write failures no longer discard usable in-memory results.
- Refocused Ingest and Dataset around **Unprepared**, **Partially Prepared**,
  and **Complete** stages. The navigation rail is narrower, resizable, and
  remembered; narrow workspaces switch cleanly between gallery and inspector;
  contextual state filters have stronger visual ownership; and Ingest's final
  **Move to Library** action is promoted to the same hierarchy as preparation.
- Made Dataset's detail filters and default preparation scope follow the active
  stage. Unprepared and Partially Prepared can now prepare their visible stage
  without a manual selection, while Complete requires an explicit selection.
  Scope/context changes cancel stale status and editor work, and multi-image
  Quick Review now uses the same prepared asynchronous editor handoff as direct
  editing.
- Made Ingest's Complete stage lead with selection-scoped **Move to…** and keep
  optional **Re-run Preparation…** beside it as a secondary action. Its refresh
  menu now distinguishes re-reading external evidence, refreshing reusable AI
  results, and deliberately forcing every AI scan.
- Kept long image counts fully visible by sizing the shared preparation
  launcher for its rendered label and split-menu affordance across Ingest,
  Dataset, and the image editor.
- Kept visible gallery cards stable while background Image Knowledge and
  sensitivity checks finish. Dataset no longer loses its first-page status
  scan behind content-rating work, and rating publication updates existing
  cards and previews instead of blanking, rebuilding, and re-decoding the page.
- Stopped gallery sizing and split-pane resizing from flooding the interface
  with redundant work. Thumbnail size now previews continuously but rebuilds
  the visible page only after the drag settles, while Dataset and Ingest
  coalesce resize/splitter bursts into one frame-bounded layout update.
- Shortened Tag Encyclopedia's cold-open preparation by using bounded
  128-record cooperative checkpoints instead of yielding every 16–32 records.
  The worker also prepares the immutable 10,000-Tag category/search index. The
  loading shell now truthfully reports workspace construction, and the first
  category's potentially large details wait for an explicit selection so the
  usable page can paint first.
- Removed the blank pause while opening Dataset's image-data editor. Automation,
  relationship, category, and 20,000-Tag palette preparation now stays in the
  existing background handoff, and the prefetched preview supplies dimensions
  without decoding the full image again on the interface thread.
- Made the Dataset usable in narrower windows: the gallery and inspector switch
  to clear **Inspect Image** / **Back to Images** views instead of crushing each
  other, selection controls reflow, preparation text remains readable, and the
  old expanding image-action grid is now one **Image Actions** menu. The app can
  be resized to 900 × 600 while retaining its 1600 × 900 default.
- Fixed two supported-height edge cases found by the complete UI audit. Compact
  page headers move long status text onto a wrapped row so Dataset's **Library
  Actions** label cannot be squeezed, and a rating-review panel revealed after
  the image editor opens remains content-sized instead of taking over the Tag
  workspace.
- Fixed Dataset **Quick Review** counting stale cached TXT/Metadata findings
  that the image-data editor correctly suppressed. Selected-image inspection
  now validates cached source attribution in its background worker and reuses
  that report when opening the editor, avoiding a second Metadata read on the
  interface thread.
- Removed interface-thread file work from Dataset batch apply/Undo, Ingest
  selection and review marking, Review Center Tag decisions, Character
  autosave, and Problems recovery actions. These workflows now acknowledge
  clicks immediately, show truthful busy/progress state, reject stale results,
  preserve partial recovery, and wait at safe boundaries during close.
- Reduced repeated high-cardinality UI work. Review Center reuses its filtered
  queue and related-family indexes; Category Workspace and Tag Palette debounce
  typeahead and reuse normalized projections; and gallery **Show More** appends
  only new cards instead of rebuilding prior thumbnails. New synthetic
  regressions cover 20,000 Tags/tasks and delayed storage.
- Fixed assigned Character Outfits disappearing from training captions. Current
  projection format 6 emits the Outfit's reviewed representative Tag for the
  actual wearer plus reviewed components, records an actionable hold instead of
  inventing an unlinked Tag, and preserves older formats for reproducibility.
  Legacy custom profiles are visibly identified and can be duplicated directly
  to the current format, so users define an outfit once and assign it anywhere.
- Added a reviewed reusable Black Rock Shooter Outfit Tag and component
  collection as the first complete cross-wearer training example. Corrected
  `no shirt` to Sensitive because an absent shirt does not by itself imply
  nudity or exclude swimwear, support garments, jackets, or clothed contexts.

## v0.88.0-alpha.1 — 2026-09-03

- Hardened Review Center decisions after a native crash during live review.
  Outcomes now use verified incremental queue writes, with an exact recovery
  copy during the one-time format upgrade. Image changes save off the interface
  thread, closing waits for writes, selection renders once, and large previews
  decode to a bounded size. If an image saves but its queue outcome does not,
  the question stays open with recovery guidance.
- Fixed Review Center first-open stalls by moving queue loading,
  character knowledge, and interrupted-decision recovery behind live measured
  progress. Opening one question also no longer derives suggestions for every
  uncached queue item, and its full-resolution preview decodes in the background
  with an immediate loading state and stale-result rejection.
- Fixed **Prepare Image** from the modal image-data editor so work progress and
  start refusals remain visible in that editor, while completion and error
  dialogs open in front of it instead of behind it.
- Fixed Review Center character assignments that were blocked by an unrelated
  confirmed Tag whose stored System Knowledge identity had later been removed.
  The scoped assignment now preserves that Tag and its repair question exactly,
  avoids an unchanged TXT export, skips unnecessary full-vocabulary resolution,
  and refreshes only Review state instead of reloading System Knowledge.
- Reworked Review Center's selected-image presentation. The image in question
  now uses the Image Data editor's protected fit-and-zoom preview beside the
  proposed change, while **Related images** shows every other cached database
  match. Duplicate identity labels are collapsed, Confidence is narrower, and
  **Recheck Questions** is directly available without a redundant disclosure.
- Repaired Review Center's conflict-check entry points. The launcher now renders
  its ampersand correctly; the rule chooser is searchable, limited to 12 visible
  results, and distinguishes repeated rule families by their involved Tags.
  **Review Safe Tag Changes** now states that it covers only high-confidence Tag
  interpretations and explicitly safe Tag cleanup—not 99%-confidence character
  or other image-information proposals in the ordinary queue.
- Clarified Dashboard and Review Center queue totals as unreviewed suggestions
  and evidence rather than images or errors. The nearby explanation now names
  common contents and warns that one image can contribute several review items.
- Simplified **Move to Library** and **Reorganize Image** to a destination choice
  followed by one exact preview. Relocation no longer opens a separate backup
  dialog, requires a backup folder, or mixes in TXT/Metadata synchronization.
  Complete families still use stale checks, verified transfer, rollback, the
  operation journal, and Undo; content-replacement workflows retain backups.
- JoyCaption's shipped default and every description preset now permit only
  high-confidence recognition of a known character and franchise from
  distinctive visual evidence. They otherwise require visible-trait wording,
  prohibit style-only identity guesses, and preserve customized instructions
  while upgrading an exact copy of the former default.
- AI Tag component setup now opens an explicit model-plan chooser before its
  final download review. It offers Fastest, Balanced, the new **Highest
  Published-F1 Pair (Slower)**, Most Capable, and Custom choices; shows every
  model's installed/download state; explains model count, consensus votes, and
  cost tradeoffs; and saves only the exact confirmed selection.
- Optimized **Components & Downloads** so capability status and actions share
  compact inline rows instead of a wide empty action rail. Completed operations
  now appear as content-sized **Recent setup results** with result-tense labels
  and no inapplicable queue controls, so settled setup no longer looks pending.
- Fixed a conflict handoff where Ingest could report that a confirmed rating
  was weaker than its reviewed Tags while **Edit Image Data** claimed there
  were no conflicts. A compact decision strip now names the responsible Tags
  and lets the user stage the stronger rating or focus the exact Tags to fix;
  nothing is committed until **Save Changes**.
- Tightened the image editor layout: **Prepare Image** uses the former empty
  header row, the filename elides in one preview label, and an empty **Review
  Pending** pane stays compact. Pending Tags scroll above a fixed action footer,
  so selected chips no longer become separated from their relevant buttons by
  a large empty gap.
- Removed the per-image **Mark Reviewed** gate from routine local readiness.
  Images with no unresolved findings, structural blockers, or conflicts can now
  proceed through Move to Library without a ceremonial manual click. The saved
  human-review status is not changed, and external sharing retains its separate
  explicit-review safety gate.

- Fixed startup vocabulary **Always Ignore Tag** decisions so they save through
  the verified Rules & Automation repository with an explicit incoming-evidence
  rejection meaning, preventing newly created rules from immediately returning
  as legacy **Needs review** entries.
- Guided Setup now finishes optional local-AI setup through one clearly
  confirmed path. It distinguishes a selected preset from installed components
  and explains incompatible Python versions before any download begins.
- Fixed repository tests incorrectly collecting copied test files from retained
  release exports.
- Simplified Setup's AI controls. Tag model choices are visible together, while
  Description presets preview only their instructions and length before you
  apply them. Advanced controls now include concise tooltips, and ordinary
  descriptions have enough room to finish without hiding the length limit.
- Added focused test suites for faster checks after isolated changes. Their
  manifest validates the complete private inventory and the deliberately
  reduced public-export inventory separately; the full suite remains the final
  release check.
- Added visible **Help** buttons to complex workspaces and AI settings. Labels
  and notes are shorter, step-by-step guidance opens in a scrollable guide, and
  **F1** still opens help for the current page.
- Aligned Category Workspace save-status coverage with the concise release copy
  so the complete release gate no longer fails on an obsolete status phrase.

- Prepared the first public Community alpha candidate with exact SemVer
  prerelease handling across release notes, packaging, public media, and the
  user-selected prerelease update channel. Unordered GitHub prereleases now
  resolve to the highest valid SemVer instead of whichever result appears
  first. Setup keeps a manual update check and adds an opt-in startup check;
  both display the verified signed release notes before asking whether to
  download and prepare an update.
- Refreshed the portable core-runtime contract to Python 3.13.15, pip 26.2.1,
  PySide6 Essentials and shiboken6 6.11.2, Pillow 12.3.0, and ExifTool 13.59,
  with exact hashes and updated Qt attribution evidence.
- Reframed public documentation for an unsigned, portable-only Windows 11 x64
  alpha: local and telemetry-free by default, no bundled optional AI models,
  no installer or paid offer, best-effort prerelease support, explicit backup
  guidance, and separate approval gates for signing, GitHub configuration,
  uploads, publication, and announcement.
- Hardened the candidate after its final code audit: fresh alpha profiles now
  discover later prereleases by default without onboarding-preset coupling,
  every public update prompt says prerelease/alpha rather than exposing the
  internal `beta` compatibility value, Metadata writes have a bounded ExifTool
  timeout, and damaged portable runtimes no longer fall through to modifying a
  system Python environment.
- Added public Windows test/release-audit CI, CodeQL analysis, and Dependabot
  configuration, corrected the documented hash-locked runtime input, and made
  dependency-download identification follow the application version.
- Made public pytest release verification independent of test-module order by
  selecting Qt's headless backend in repository-wide bootstrap before any test
  can create the process-wide application instance.

## v0.87.0 — 2026-08-31

- Added a compact Dashboard **Setup needs attention** notice for missing
  Incoming Images, Problems, and Recycle Bin locations. It explains the blocked
  workflow, opens Guided Setup directly at Locations, refreshes after setup
  changes, and leaves missing-library guidance solely in the primary **Library
  status** panel.

- Completed `SAFE-03` and `SAFE-04`: prohibited-content safety is now separate
  from the four-level sensitivity scale. Shared gallery cards show an accessible
  upper-left red flag for confirmed or suspected reviewed-rule matches; AI and
  imported evidence remains explicitly unconfirmed and opens the existing
  correction path. Named-library moves add an exact hash-bound destination
  preflight, hold risky families from non-local storage, and permit inward moves
  from cloud/shared storage to Local Only review without silent deletion,
  reporting, upload, or evidence promotion. Added `SAFE-05` to evaluate other
  narrow, action-specific high-severity abuse-prevention rules separately.
- Planned `ALPHA-01`, the dedicated first-public-alpha gate. It is narrower than
  the feature-complete `QA-02` beta gate but still requires a clean dependency-
  refreshed checkpoint, fresh-history sanitized export, complete source/package
  and license checks, exact signed artifacts, hardened GitHub configuration,
  public-origin Windows verification, honest alpha/support disclosures, and a
  separate approval stop before every external or publishing action.
- Planned `BUS-01`, a commercial open-source distribution boundary that keeps
  GitHub as the AGPL Community home, places any future direct checkout outside
  the offline application, sells verified Official builds, updates, and defined
  support without activation or expiry, defers Studio claims to `COLLAB-01`, and
  treats Steam only as a later DRM-free secondary storefront after separate
  legal and technical review. No storefront, price, payment code, account, sale,
  or publication is created by this documentation milestone.
- Extended ongoing `UX-01` with a three-slice modern-density and discoverability
  plan. CollectiGen will use a Comfortable default density with optional Compact
  mode, one recognizable page/action hierarchy, visible routes to common
  commands, adaptive navigation and inspectors, and qualitative unfamiliar-user
  walkthroughs in addition to the existing supported-1080p visual gates.
- Refined `BUG-171`: Dataset's selected-image **Training** tab now keeps the
  named profile, emitted/combined/omitted counts, Training Export Health, and
  export-preview direction visible in one compact summary. The exact per-fact
  projection audit remains available through a counted accessible disclosure
  instead of filling the default inspector view.
- Fixed `BUG-170`: preserve reviewed broad taxonomy for discovery, but stop
  Related Tags and deterministic safe-add from presenting `beetle`, `insect`,
  or `animal` solely because `firefly` is confirmed, or generic `object on
  head` solely because `eyewear on head` is confirmed.
- Fixed `BUG-169`: Review Center now consumes the universal editor's scoped
  Image Knowledge change event. Visible related-image cards refresh their saved
  status immediately, and an indexed evidence change rebuilds the selected
  question's related-image set without losing the current queue selection.
- Fixed `BUG-168`: **Keep Both / Mark Distinct** now returns control to the
  duplicate-review window immediately while two bounded concurrent freshness
  probes, the atomic reviewed-decision write, and result regrouping run through
  the shared background coordinator with visible phase status. Shared-drive
  validation and the current-content decision guard remain intact, and Undo uses
  the same non-blocking refresh path. Full-resolution comparison previews also
  decode off the interface thread when the next result set is selected.
- Refined `UX-01` duplicate review into one list/detail workspace instead of
  separate **Set Gallery** and **Compare & Evidence** tabs. The member gallery
  and linked comparison remain visible together, detailed evidence is disclosed
  on request, repeated copy and long actions are condensed, and one temporary
  reveal control now protects or reveals both comparison previews together.
- Fixed `BUG-167`: Ingest now hides **Quick Review** when no actionable
  findings exist and restores it with an exact count only when review work is
  present. The selected-image Summary is divided into status, counted confirmed
  Tags, counted confirmed Descriptions, and source sections, with a scannable
  completeness hierarchy. A review-only 90/100 record now offers **Mark
  Reviewed**, which changes only the latest Image Knowledge review status and
  does not write TXT, Metadata, or image pixels.
- Refined `UX-01` and the `BUG-162` tooltip recurrence in the universal image
  editor: pending findings and marked Related Tags now share one top-packed
  **Tags to Review** flow, one scope-aware **Add Selected** action, and one undo
  for mixed selections. Pending-only controls disappear without pending evidence,
  **Why Suggested...** is contextual, safe-add moves under **More**, and ordinary
  hover help keeps concise semantic/path context while raw policy diagnostics
  require explicit technical disclosure.
- Fixed `BUG-166`: preserve the reviewed `breath → steam` relationship for
  taxonomy and discovery, but an exact consumer-policy exception now prevents
  Related Tags and deterministic safe-add from presenting generic `steam` as a
  second image fact solely because localized visible `breath` is confirmed.
- Resolved `BUG-157` with an explicit final authority decision for legacy
  wildcard lists that cannot or should not become stable Tag bindings. Every
  value and consumer must be reviewed with a recorded rationale before the list
  can be retained as a distinct lexical type; lists with no current consumer
  may instead be retired through one stale-guarded, backed-up, semantically
  verified transaction with restart recovery and exact undo.
- Added explicit per-value meaning review for complete unscoped legacy wildcard
  families. Each lexical value must be confirmed as the same stable Tag identity
  across visible consumer examples before the ordinary guarded companion preview
  and persistence path becomes available; incomplete, unused, or partially
  reviewed families remain held.
- Added guarded `BUG-157` stable-ID companion persistence for fully resolved
  legacy wildcard families. Apply revalidates the exact preview against current
  rules, Tags, and category authority, preserves every legacy string and future
  field, writes one backed-up user-layer transaction with semantic read-back,
  records durable provenance/history, recovers interrupted saves, and offers
  exact undo that refuses to overwrite newer edits.
- Added the next preview-only `BUG-157` step: a selected legacy wildcard list
  can now show proposed companion stable Tag IDs, exact held reasons, active
  consumer rules, deterministic plan identity, and bounded before/after
  projection parity. The review has no Apply action and performs no write.
- Began the reviewed `BUG-157` legacy-value authority audit. Rules & Automation
  now separates exact-string wildcard compatibility lists from stable reviewed
  Tag templates and reports each list's active legacy-rule consumers plus canonical, alias,
  collision, missing, and tombstoned Tag resolution without changing matching or
  persistence.
- Clarified `BUG-156` policy ownership in Rules & Automation: the canonical
  **Behavior & Policies** workspace is split into four task-oriented sections,
  Setup and contextual handoffs open the exact responsible control, and existing
  staged and immediate save boundaries remain unchanged.
- Fixed the `BUG-020` recurrence in Rules & Automation: wheel gestures over any
  combo, integer, or decimal field in the long Automation settings form now
  scroll the page without changing or saving the hovered value, while deliberate
  keyboard, dropdown, and arrow-button editing remains available.
- Fixed `BUG-159`: damaged, unreadable, stale, and future-schema missing-tag
  exception files now fail visibly and remain byte-exact. Valid decisions use
  one backed-up atomic transaction with semantic read-back, rollback, restart
  recovery, unknown-field retention, and stable library-relative identity;
  Dataset blocks dependent review and editing before image data can change.
- Fixed `BUG-158`: ordinary Automation rule, built-in disablement, and reusable-
  value edits now use one stale-guarded verified user-layer transaction per
  action. Concurrent changes are preserved and reloaded for review; malformed,
  unavailable, and future-schema sources remain byte-exact and read-only; edits
  and renames cannot strand a completed delete phase; and successful writes keep
  the existing backup, atomic replacement, semantic read-back, rollback, and
  unknown-field guarantees.
- Fixed `BUG-160`: Character Source, Character, and Outfit saves now publish as
  one stale-guarded, recoverable transaction. Exact backups, atomic replacement,
  relationship-aware read-back, complete rollback/restart recovery, and a shared
  writer/loader lock prevent partial cross-file Character Knowledge revisions;
  invalid cross-entity storage now fails closed while unknown future fields are
  preserved.

## v0.86.0 — 2026-08-30

- Extended reviewed Color System Knowledge with a distinct stable `teal` value
  and 50 exact scoped variants—including `teal skirt` and `teal bra`—for every
  family that already supported the complete ordinary color palette. Partial
  and source-specific families remain unchanged; exact Modifier Value and
  Broader Tag paths prevent detached-color suggestions, and bare `teal` no
  longer aliases the image-wide `aqua theme` identity.
- Added the reviewed `canine muzzle` face identity with `canine snout` as its
  exact Other Name and a Broader Tag path to `snout`. The distribution review
  retained the stronger evidence-backed shipped `furry` and `furry hybrid`
  definitions and recorded exact exclusion fingerprints for two stale private
  overrides. The public-source allowlist now also includes the teal semantic
  audit required to reproduce the distributable defaults.
- Refined `UX-01` in the universal image-data editor: Related Tags now appear
  compactly inside **Review Pending** instead of owning a separate tab. The
  combined review count stays visible, while each related Tag keeps its exact
  relationship path, source, scope, policy context, and blocked reason in its
  tooltip/accessibility description and the existing detailed path inspector.
  The complete Review Pending page scrolls under compression so its chips,
  status, and actions remain separate at supported editor sizes.
- Fixed `BUG-164`: Related Tags no longer offers `bone` when `skull` is already
  confirmed. The reviewed semantic audit now keeps the two independently
  taggable facts distinct instead of treating skeletal composition as a safe
  Broader Tag implication.
- Fixed `BUG-165`: the valid `lily pad → leaf` and `reflective water →
  reflective liquid` taxonomy relationships remain searchable, but exact
  relationship policies no longer offer their generic endpoints as additional
  image facts.
- Fixed `BUG-163`: Related Tags no longer offers the deprecated broad `bangs`
  Tag when a precise reviewed subtype such as `parted bangs` is already
  confirmed. The Broader Tag relationship remains available for taxonomy,
  search, imported evidence, and already-confirmed Image Knowledge; one exact
  consumer-policy exception now prevents only new image-identification
  suggestions.
- Fixed a `BUG-072` recurrence where the universal editor could show a
  confirmed image rating while its cache-only preview remained blurred as
  **No Dependable Rating Yet**. The protected preview now uses the exact loaded
  editor record without lowering stronger cached protection or bypassing
  pending, unavailable, or unreadable freshness checks. The exact affected-
  image open, close, and reopen review now passes.
- Fixed `BUG-162`: shared SDXL Tag tooltips now prioritize reviewed Meaning &
  Usage and category context, keep workflow provenance additive, and omit
  routine appearance-resolution diagnostics while retaining genuine safety
  warnings. The universal editor's Add Tags workspace now scrolls as a bounded
  page under compression so search guidance, filters, results, and actions do
  not overlap.
- Completed `PERF-01`'s bounded whole-application responsiveness audit. The
  shared scheduler now admits work from bounded data queues, starts threads
  only for admitted jobs, prioritizes visible work, prunes retained history,
  and cancels queued/orphaned work without late publication. Page and tab
  construction defers hidden or catalog-wide work, galleries materialize
  incrementally, Dataset cache refreshes batch their aggregate rebuild, and
  repeated System Knowledge projections reuse stable relationship, identity,
  and specificity indexes.
- Fixed `BUG-155`: the final privacy-safe 10,000/20,000-record navigation gate
  keeps every cold event-loop gap below 250 ms and every warm handler below
  30 ms, attributes longer cold preparation to named progress, avoids warm
  resubmission, bounds cards/queues/history, and cancels contending work within
  the interaction budget. The full supported-1080p matrix passes all 179 views
  with no layout issue.
- Hardened duplicate review at 10,000 images with independent candidate and
  visual-probe budgets, frequent comparison cancellation checkpoints, honest
  density truncation reasons, bounded memory evidence, and no rejected-pair
  growth in the accepted-result set.

## v0.85.0 — 2026-08-29

- Added `DUP-01` duplicate and similarity review in Dataset. Incremental local
  byte, decoded-pixel, and rotation/crop-aware perceptual fingerprints keep
  exact evidence separate from visual candidates across current filters,
  selections, libraries, Tags, Ingest, and folders. Paged safety-aware sets,
  linked comparison, Image Knowledge/provenance evidence, explicit reference
  choice, durable reviewed-distinct decisions, universal editing/organization,
  and the existing verified Recycle Bin family flow provide safe resolution
  without automatic removal or knowledge merging.
- Fixed `BUG-161`: duplicate scope preparation and comparison no longer block
  the Qt thread, changed-image fingerprinting uses up to four bounded workers,
  and a packed corroborated-band candidate index keeps the visible default
  similarity range bounded with phase progress and cancellation. Bounded bulk
  cache reads, 128-row write transactions, large-file cancellation checkpoints,
  and one-pass result assembly further reduce cold, warm, and many-family work.
- Mitigated the severe `BUG-155` cold-navigation stall: Tag Encyclopedia core
  relationship and editable-session preparation now runs through the shared CPU
  coordinator behind a truthful loading page, while Qt widget construction
  stays on the interface thread. A privacy-safe 10,000/20,000-record profiler
  now guards cold/warm page and representative tab timing; shorter cold-page
  gaps remain open under the app-wide `PERF-01` audit.

## v0.84.0 — 2026-08-29

- Added the complete `ORG-01` Recycle Bin and orphan-recovery workflow. Setup
  now validates a separate writable machine-local recycle role; Dataset and
  Ingest move exact complete families through the existing verified journal;
  one paged review restores origins, routes to Ingest or named libraries, and
  offers a fresh every-file permanent-delete confirmation with Cancel as the
  default. A bounded report-only orphan audit explains ambiguous and protected
  companions before explicitly selected verified orphans can enter Recycle.

## v0.83.0 — 2026-08-28

- Made the reviewed Tag-semantic compilation check reproduce the exact
  timestamp-free defaults in sanitized public source while retaining strict
  operator-timestamp comparison in the private maintainer checkout. Reviewed
  relationship reconciliation follows the same boundary without treating JSON
  key order as semantic. No distributable Tag fact is omitted from either comparison
  (`BUG-154`, `REL-02` / `KM-04`).
- Made the relationship-authority audit explicitly aware of its complete
  maintainer-source and sanitized public-source profiles. Public verification
  may omit only the reviewed private Knowledge-promotion writer and fails if
  that private source leaks into the export (`BUG-153`, `REL-02` / `DATA-01`).
- Corrected a `BUG-094` public-source recurrence found by the v0.83.0 release
  gate. The reviewed allowlist now includes the already-tracked compiled-
  relationship reconciliation module required by shipped relationship code;
  the privacy-clean export must run its ordinary test suite before packaging.
- Kept the default public-source test command inside the reviewed `tests/`
  boundary by excluding the standalone Qt visual runner from pytest's module
  filename pattern and making the shared Knowledge-workbench test respect the
  deliberate absence of the private future-default proposal action. The visual
  matrix remains an explicit release gate, while the two tests for the private
  effective-vocabulary audit remain active only in the maintainer checkout
  (`BUG-152`, continuing `REL-02`).
- Fixed the documented public-source build launcher so a direct release command
  resolves the repository's validation modules before preparing a privacy-clean
  export (`BUG-151`, continuing `REL-02`).
- Renamed Dashboard's mixed library-state panel from **Recommended action** to
  **Library status**, with **Included libraries** as the card subject. Opening,
  checking, cached, unavailable, and ready states now read as current state;
  their contextual button remains the next available step when one exists
  (`BUG-150`, `UX-01` / `PERF-03`).
- Simplified Guided Setup's final Review step to one completion path. **Skip for
  Now** and **Save and Continue Later** remain available while choices are still
  being made, but the final step now presents only Feedback, Back, and Finish
  (`BUG-149`, `ONB-01` / `UX-01`).
- Replaced Guided Setup's single **Default image library** folder field with
  the canonical named-library workflow. First run can now add, edit, classify,
  remove, and choose the initial-focus default among multiple Local Only,
  Network / Shared, Cloud Drive / Synced Folder, and Removable / Archive peer
  libraries; Incoming Images, Problems, and AI model files remain separate
  machine locations (`BUG-148`, `ONB-01` / `LIB-01` / `UX-01`).
- Fixed fresh Windows checkout packaging so Git preserves LF bytes for the
  hash-locked core runtime lock, runtime source-pin contract, and repository
  license evidence. The strict component audit still compares exact reviewed
  bytes, while the public-source export now carries the checkout policy needed
  to reproduce those hashes (`BUG-143`, continuing `PKG-01`).
- Made first-run local-AI setup visibly active during work whose total is not
  yet knowable. A theme-aware moving segment and monotonic elapsed time replace
  the static empty progress bar, then yield to the ordinary measured progress
  bar as soon as a real total is available (`BUG-144`, `ONB-01` / `UX-01`).
- Fixed the optional first-run AI speed test's disposable-image generator so
  every drawn shape has valid coordinates. Benchmark failures now explain that
  setup remains usable and offer the Hardware Benchmark retry path instead of
  exposing a raw imaging-library exception (`BUG-145`, `ONB-01` / `UX-01`).
- Fixed the standalone **Setup and dependencies** layout so capability cards
  cannot collapse underneath their action rail. The content body now scrolls
  when needed, the footer stays available, and technical table headers retain
  readable minimum widths (`BUG-146`, `ONB-01` / `UX-01`).
- Replaced the fixed first-run two-tagger recommendation with **Fastest**,
  **Balanced (Recommended)**, **Most Capable (Slowest)**, and **Custom** AI Tag
  choices. Each shortcut discloses its model count, consensus threshold, and
  speed/storage tradeoff; Custom edits the existing model and vote settings.
  Ready selections no longer offer setup again, and the two Review actions now
  open the distinct AI Tags or AI Descriptions manager directly (`BUG-147`,
  `ONB-01` / `AI-01` / `UX-01`).

## v0.82.0 — 2026-08-28

- Completed `AUT-07` with **Build Reusable Tags…** and format-v2 template
  editing in Rules & Automation. Stable Tag chips, typed reviewed modifier
  selectors, exact order, repeated/required slots, exclusions, forbidden
  combinations, and complete valid multi-slot subset closure are previewed in a
  bounded cancellable worker before one versioned approval. Multi-dimension
  organization retains every typed modifier and composite-anchor relationship,
  derives one deterministic Category destination, and can review an exact
  proposed Category Base before the existing stale-safe three-store transaction.
  **Create and Add Projection Rule…** publishes one owner-scoped parameterized
  maximal-compatible export rule after materialization; confirmed Image
  Knowledge remains unchanged, and missing/conflicting/unknown-owner scopes are
  held. The same reviewed graph supplies bounded association suggestions with
  exact paths and absent/rejection guards. Generation and fact-expansion
  policies are enabled separately with durable scope/cap reviews; generation
  reuses the atomic organization journal, startup recovery, operation history,
  and exact Undo. The sanitized public-source allowlist includes each new
  runtime module explicitly. The 220-test affected boundary and final
  repository gate (2,591 passed, one expected skip) are clean.
- Fixed fresh portable startup so the genuinely-new-profile decision is
  captured before migrations and System Knowledge initialization create normal
  profile files. Guided Setup now opens automatically on the first launch;
  completed, skipped, resumed, and upgraded profiles retain their existing
  behavior (`BUG-140`, `ONB-01`).
- An unset Incoming Images folder no longer resolves to the application
  directory or inventories bundled interface assets. Ingest stays at an
  explicit zero-image setup state until a folder is selected (`BUG-141`).
- New profiles now default to hash-based filenames and the reviewed folder
  policy shown in Guided Setup: Rating → Visual Style → Species for ordinary
  images; Rating → Visual Style → Character Source → Character for known
  characters; `Unsorted` for missing information; and only the Specific
  Character Source and Specific Species containers enabled. Existing saved
  organization and filename policies are preserved.
- Simplified Guided Tag Review into an explicit choose-topic, build-queue,
  review-one-image flow. Decision controls remain hidden until a queue item is
  active, the known-value count no longer overlaps its table, and primary
  decisions are separated from secondary repair actions (`BUG-142`).
- Kept **What's New** focused on user-visible application changes. Private
  repository access and token-handling guidance remains a maintainer concern
  and is no longer displayed as an alpha release note.

## v0.81.0 — 2026-08-27

[Full history](docs/history/changelog/changelog-v0.81.md#v0810-history).

## v0.80.14 — 2026-08-12

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v08014-history).

## v0.80.13 — 2026-08-12

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v08013-history).

## v0.80.12 — 2026-08-12

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v08012-history).

## v0.80.11 — 2026-08-12

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v08011-history).

## v0.80.10 — 2026-08-12

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v08010-history).

## v0.80.9 — 2026-08-12

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0809-history).

## v0.80.8 — 2026-08-12

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0808-history).

## v0.80.7 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0807-history).

## v0.80.6 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0806-history).

## v0.80.5 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0805-history).

## v0.80.4 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0804-history).

## v0.80.3 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0803-history).

## v0.80.2 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0802-history).

## v0.80.1 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0801-history).

## v0.80.0 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0800-history).

## v0.79.10 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v07910-history).

## v0.79.9 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0799-history).

## v0.79.8 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0798-history).

## v0.79.7 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0797-history).

## v0.79.6 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0796-history).

## v0.79.5 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0795-history).

## v0.79.4 — 2026-08-11

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0794-history).

## v0.79.3 — 2026-08-10

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0793-history).

## v0.79.2 — 2026-08-10

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0792-history).

## v0.79.1 — 2026-08-10

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0791-history).

## v0.79.0 — 2026-08-10

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0790-history).

## v0.78.0 — 2026-08-05

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0780-history).

## v0.77.1 — 2026-08-03

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0771-history).

## v0.77.0 — 2026-08-03

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0770-history).

## v0.76.2 — 2026-08-02

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0762-history).

## v0.76.1 — 2026-08-02

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0761-history).

## v0.76.0 — 2026-08-02

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0760-history).

## v0.75.0 — 2026-08-02

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0750-history).

## v0.74.0 — 2026-08-02

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0740-history).

## v0.73.0 — 2026-08-02

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0730-history).

## v0.72.0 — 2026-08-02

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0720-history).

## v0.71.0 — 2026-08-01

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0710-history).

## v0.70.0 — 2026-08-01

[Full history](docs/history/changelog/changelog-v0.70-v0.80.md#v0700-history).

## v0.69.0 — 2026-08-01

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0690-history).

## v0.68.0 — 2026-08-01

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0680-history).

## v0.67.0 — 2026-08-01

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0670-history).

## v0.66.4 — 2026-08-01

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0664-history).

## v0.66.3 — 2026-08-01

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0663-history).

## v0.66.2 — 2026-08-01

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0662-history).

## v0.66.1 — 2026-07-31

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0661-history).

## v0.66.0 — 2026-07-31

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0660-history).

## v0.65.0 — 2026-07-31

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0650-history).

## v0.64.0 — 2026-07-31

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0640-history).

## v0.63.0 — 2026-07-31

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0630-history).

## v0.62.0 — 2026-07-31

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0620-history).

## v0.61.0 — 2026-07-31

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0610-history).

## v0.60.0 — 2026-07-31

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0600-history).

## v0.59.0 — 2026-07-31

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0590-history).

## v0.58.2 — 2026-07-31

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0582-history).

## v0.58.1 — 2026-07-31

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0581-history).

## v0.58.0 — 2026-07-30

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0580-history).

## v0.57.0 — 2026-07-30

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0570-history).

## v0.56.0 — 2026-07-30

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0560-history).

## v0.55.0 — 2026-07-30

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0550-history).

## v0.54.0 — 2026-07-30

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0540-history).

## v0.53.0 — 2026-07-30

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0530-history).

## v0.52.1 — 2026-07-30

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0521-history).

## v0.52.0 — 2026-07-30

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0520-history).

## v0.51.5 — 2026-07-29

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0515-history).

## v0.51.4 — 2026-07-29

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0514-history).

## v0.51.3 — 2026-07-29

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0513-history).

## v0.51.2 — 2026-07-29

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0512-history).

## v0.51.1 — 2026-07-29

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0511-history).

## v0.51.0 — 2026-07-29

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0510-history).

## v0.50.1 — 2026-07-29

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0501-history).

## v0.50.0 — 2026-07-29

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0500-history).

## v0.49.0 — 2026-07-29

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0490-history).

## v0.48.6 — 2026-07-29

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0486-history).

## v0.48.5 — 2026-07-29

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0485-history).

## v0.48.4 — 2026-07-28

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0484-history).

## v0.48.3 — 2026-07-28

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0483-history).

## v0.48.2 — 2026-07-28

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0482-history).

## v0.48.1 — 2026-07-28

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0481-history).

## v0.48.0 — 2026-07-28

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0480-history).

## v0.47.0 — 2026-07-28

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0470-history).

## v0.46.0 — 2026-07-27

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0460-history).

## v0.45.0 — 2026-07-27

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0450-history).

## v0.44.0 — 2026-07-27

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0440-history).

## v0.43.3 — 2026-07-27

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0433-history).

## v0.43.2 — 2026-07-27

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0432-history).

## v0.43.1 — 2026-07-27

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0431-history).

## v0.43.0 — 2026-07-27

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0430-history).

## v0.42.1 — 2026-07-26

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0421-history).

## v0.42.0 — 2026-07-26

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0420-history).

## v0.41.0 — 2026-07-26

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0410-history).

## v0.40.5 — 2026-07-25

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0405-history).

## v0.40.4 — 2026-07-25

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0404-history).

## v0.40.3 — 2026-07-25

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0403-history).

## v0.40.2 — 2026-07-25

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0402-history).

## v0.40.1 — 2026-07-25

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0401-history).

## v0.40.0 — 2026-07-25

[Full history](docs/history/changelog/changelog-v0.40-v0.69.md#v0400-history).

## v0.39.0 — 2026-07-25

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0390-history).

## v0.38.0 — 2026-07-25

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0380-history).

## v0.37.0 — 2026-07-24

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0370-history).

## v0.36.0 — 2026-07-24

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0360-history).

## v0.35.0 — 2026-07-24

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0350-history).

## v0.34.0 — 2026-07-24

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0340-history).

## v0.33.0 — 2026-07-24

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0330-history).

## v0.32.0 — 2026-07-24

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0320-history).

## v0.31.1 — 2026-07-24

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0311-history).

## v0.31.0 — 2026-07-24

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0310-history).

## v0.30.0 — 2026-07-23

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0300-history).

## v0.29.0 — 2026-07-23

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0290-history).

## v0.28.0 — 2026-07-23

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0280-history).

## v0.27.0 — 2026-07-23

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0270-history).

## v0.26.0 — 2026-07-22

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0260-history).

## v0.25.0 — 2026-07-22

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0250-history).

## v0.24.0 — 2026-07-22

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0240-history).

## v0.23.0 — 2026-07-22

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0230-history).

## v0.22.0 — 2026-07-22

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0220-history).

## v0.21.0 — 2026-07-22

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0210-history).

## v0.20.0 — 2026-07-21

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0200-history).

## v0.19.5 — 2026-07-21

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0195-history).

## v0.19.4 — 2026-07-21

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0194-history).

## v0.19.3 — 2026-07-21

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0193-history).

## v0.19.2 — 2026-07-21

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0192-history).

## v0.19.1 — 2026-07-21

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0191-history).

## v0.19.0 — 2026-07-21

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0190-history).

## v0.18.0 — 2026-07-21

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0180-history).

## v0.17.0 — 2026-07-21

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0170-history).

## v0.16.1 — 2026-07-21

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0161-history).

## v0.16.0 — 2026-07-21

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0160-history).

## v0.15.3 — 2026-07-20

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0153-history).

## v0.15.2 — 2026-07-20

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0152-history).

## v0.15.1 — 2026-07-20

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0151-history).

## v0.15.0 — 2026-07-20

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0150-history).

## v0.14.0 — 2026-07-20

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0140-history).

## v0.13.1 — 2026-07-19

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0131-history).

## v0.13.0 — 2026-07-19

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0130-history).

## v0.12.0 — 2026-07-19

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0120-history).

## v0.11.1 — 2026-07-18

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0111-history).

## v0.11.0 — 2026-07-18

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0110-history).

## v0.10.0 — 2026-07-18

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v0100-history).

## v0.6.0

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v060-history).

## v0.4.0

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v040-history).

## v0.5.0

[Full history](docs/history/changelog/changelog-v0.4-v0.39.md#v050-history).
