# completed-roadmap-wrapup-005 documentation history

Archived 2026-08-28. Payloads below preserve their reviewed source bytes exactly; the live documents remain authoritative for current status and scope.

<a id="aut-01-history"></a>
<!-- collectigen-history:start roadmap_task:AUT-01 -->
- [x] **AUT-01 — Expand high-confidence automation with safe recovery.** Completed in the approved REV/AUT checkpoint: previews retain reasons, confidence thresholds, affected counts, selective application, stale guards, 500-row filtered paging, cancellation, restart-safe resume, and undo. Automation, tag edits, and file moves now write one append-only operation journal with content-addressed snapshots, compact per-image latest-operation references, legacy checkpoint import, and bounded retention/cleanup; specialized recovery manifests remain linked compatibility artifacts for their exact rollback workflows.

<!-- collectigen-history:end roadmap_task:AUT-01 -->

<a id="aut-02-history"></a>
<!-- collectigen-history:start roadmap_task:AUT-02 -->
- [x] **AUT-02 — Connect character/collection knowledge to review automation.** Completed in the approved REV/AUT checkpoint: exact identity tags, explicit prose names, series aliases, and distinctive multi-trait associations create reviewable assignments; ambiguous shared aliases are suppressed unless series evidence resolves them, and an exact conflicting identity on a single-subject image becomes an explicit replacement question rather than a silent assignment.

<!-- collectigen-history:end roadmap_task:AUT-02 -->

<a id="auto-base-history"></a>
<!-- collectigen-history:start roadmap_task:AUTO-BASE -->
- [x] **AUTO-BASE — Provide native rule editing, previews, selective application, and recovery.** Merge, wildcard, and combine knowledge is editable without the legacy interface.

The 2026-08-06 `BUG-008` regression extends `KNOW-BASE` across every saved
reusable store and lifecycle difference: reviewed bulk promotion selects
existing-semantic development edits by default, and private public-export/package
gates refuse an incomplete baseline. Shipped removals, redirects, typed
relationships, and appearance defaults are reference-checked; synchronization
updates new or untouched profiles without replacing explicit user corrections.
The reconciled reviewed baseline contains 461 Character Sources, 2,628 Character
Identities, 127 Character Outfits, and 3,216 ready-or-linked role bridges; the
private completeness gate and public-source validation both report no remaining
development/default difference. The effective-layer follow-up retains the
earlier stable identity for exact canonical duplicates while applying later
reviewed semantics, canonicalizes compatible legacy references, and makes alias
ownership unique. A clean synthetic profile loads 11,680 Tags with no alias
collisions or structural category findings; promotion and load-safety gates are
both empty.


<!-- collectigen-history:end roadmap_task:AUTO-BASE -->

<a id="brand-01-history"></a>
<!-- collectigen-history:start roadmap_task:BRAND-01 -->
- [x] **BRAND-01 — Create and integrate a release-ready visual identity.** Start final design only after `REL-03` approves the public product name and identity so artwork, package identity, and documentation do not encode an uncleared candidate. Create an original, user-approved master logo and application-icon family with editable source, transparent raster exports, a Windows multi-resolution `.ico`, monochrome/fallback variants where needed, and a concise provenance and licensing record suitable for public distribution. The marks must remain recognizable without embedded text at small icon sizes, work on light and dark backgrounds and common Windows scaling levels, avoid third-party marks and private or content-sensitive imagery, and retain useful contrast in high-contrast and color-vision-deficiency states. Integrate one canonical asset set across the Qt window, taskbar/Alt-Tab presentation, launcher and packaged executable, installer or portable-package surfaces where applicable, About/Help, public documentation, repository presentation, and release assets without creating conflicting copies or mechanically replacing the functional **Tag Manager** workspace label. Add deterministic asset checks for required files, dimensions, alpha/color modes, `.ico` frames, package inclusion, and public-source allowlisting; verify the clean portable build in Explorer, title bar, taskbar, Alt-Tab, supported 1080p layouts, and justified DPI variants. Strip unintended authoring metadata, preserve the source/provenance record, obtain explicit user approval of the final visual direction, and do not publish, upload, rename, or generate a release merely by completing this task. Depends on `REL-03` and the current `PKG-01`/`PKG-02` packaging contracts and blocks `QA-02`. **Recommended reasoning effort:** High, because original visual design must also satisfy small-size legibility, accessibility, Windows resource packaging, public provenance, and clean-release verification.

  The product owner approved the **Facet Loop / Gallery Loom hybrid A** visual
  direction on 2026-08-02. Its revised production candidate is a hand-authored
  SVG that preserves the approved concept's tall loop, portrait opening, narrow
  white diagonal seams, independently curved interwoven ribbons, restrained
  blue tonal transitions, and outward-released diamond; it is not the generated
  concept raster.
  One source family now defines primary, dark-background, and monochrome
  geometry plus deterministic transparent PNG and multi-frame ICO derivatives;
  provenance, palette, clear-space, misuse, regeneration, packaging, and
  trademark boundaries are recorded in the [visual identity contract](BRAND_IDENTITY.md).
  The first simplified production trace passed automation but failed direct
  product-owner comparison with the approved concept. A corrected master was
  rebuilt from curated Bézier contours based directly on that silhouette, and
  the product owner accepted its flowing asymmetric ribbons and clean white
  separations on 2026-08-02. The corrected candidate passes deterministic asset
  verification, 46 focused brand/public/package-contract tests, the complete
  171-view supported-1080p matrix with zero issues, and a fresh 406-file
  allowlisted public export plus privacy scan. The earlier 1,104-test
  application result remains valid because no integration code changed during
  the contour correction. Live Windows About review then found that the pale
  dark-theme mark washed out the approved identity; the corrected dialog uses
  the primary mark at 112 logical pixels with smooth scaling in both themes and
  passes 10 focused tests plus a refreshed 171-view matrix with zero issues.
  The product owner accepted the corrected live Windows About presentation on
  2026-08-02. `BUG-093` then replaced the mutable pip bootstrap with the
  reviewed pip 26.2 wheel and restored the deferred package gate. A fresh
  schema-2 runtime passed official dependency-currentness checks, and the
  no-archive CollectiGen 0.76.1 package passed its bundled-interpreter
  clean-machine and public-component audits with the canonical brand assets at
  both the root and application asset paths. The product owner then confirmed
  the v0.76.1 package opened normally with the correct About version and passed
  direct Windows title-bar, taskbar, Alt-Tab, and Explorer icon inspection,
  completing `BRAND-01` in the approved v0.76.1 checkpoint recorded by the
  commit that completes this item.


<!-- collectigen-history:end roadmap_task:BRAND-01 -->

<a id="catux-01-history"></a>
<!-- collectigen-history:start roadmap_task:CATUX-01 -->
- [x] **CATUX-01 — Consolidate category structure and caption sequence into one Category Workspace.** After `SYSK-02` stabilizes the relative-order service, replace the remaining split category-management surfaces with one workspace that shares search, selection, staged changes, impact preview, and recovery while keeping two synchronized views: **Category Structure** for semantic parentage and **Caption Sequence** for output-group position. Do not imply that a semantic parent and an output group are the same relationship. The structure view must support create, rename, description/color editing, safe reparenting, default restoration, duplicate/health review, direct and descendant tag counts, and previewed category merge with complete reference reassignment; the shared details area must support searchable/bounded tag membership changes, inherited/effective policy, provenance, and relevant health findings without recreating page-local tag or rule editors. Selection must persist when switching views, and a category or tag found in either view must reveal the same stable System Knowledge record. All structural and ordering edits remain staged until one explicit save; saving must preserve stable IDs, shipped-default/user layering, aliases, provenance, forward compatibility, and atomic backup/read-back/recovery across every changed Knowledge file, without rewriting Image Knowledge, captions, Metadata, or image files. Projection reconciliation remains a separate previewed follow-up. Validate merge/reparent cycles, references from tags and reusable knowledge, default upgrades, undo/redo/reset, keyboard and screen-reader use, long/Unicode names, responsive bounded rendering above 10,000 tags, and the relevant 1080p visual states. Depends on `SYSK-02`, reuses completed `KUX-01`, and remains governed by `DATA-01` and `UX-01`; it must extend the existing registries and ordering service rather than introduce a parallel category model. Completed on 2026-07-21 after the approved v0.16.0 checkpoint and accessibility follow-up: 336 application tests, 25 focused accessibility/workspace checks, a 69-view full 1080p matrix with zero reported layout issues, inspected high-contrast rendering, and direct Windows Narrator review passed. **Recommended reasoning effort:** High, because the workspace must coordinate two independent category relationships and recover multi-record structural changes without weakening stable identity or layered defaults.

  Reuse the universal editor's category-accented SDXL Tag chips for direct membership. Chips may be clicked to inspect the same tag or dragged into the semantic tree to stage a category change; categories may likewise be dragged into a new semantic parent. Caption ordering remains the simpler relative-list interaction: dragging a selected category or tag before a sibling establishes its order without exposing numeric priorities. Mouse interaction is primary, while matching menus, focus, and existing shortcuts provide unobtrusive accessibility parity. Keep one contextual inspector instead of repeating sections or permanent action rows, with persistent **Undo**, **Redo**, and **Save Changes**, compact **Move**/**Actions** menus, and the same selection-sensitive commands on right-click.

  When an active library index is available, keep a responsive contextual example gallery visible in the inspector. A selected tag matches its canonical name and aliases; a selected category matches direct and descendant tag membership. Use the same shared gallery cards, content-safety policy, editor handoff, bounded paging, responsive reflow, and honest loading/empty/unavailable/error/stale-result behavior used elsewhere. Offer **Open in Dataset** only when the current semantic filter can be represented faithfully there. Gallery matches are evidence for inspection, never confirmation of category meaning or per-image facts.

  Per-image rejected and confirmed-absent stable Tag identities are negative
  decisions, not positive contextual evidence: preserve their exact raw source
  observations while excluding the image from matching Tag/category examples,
  including through reviewed aliases. A verified editor save refreshes the
  disposable index before rerunning only the active evidence context.

  Category color policy must offer **Own color**, **Use parent color**, **Parent color, lighter by depth**, and **No color**. Children without an explicit color choice inherit caption ordering and use the lighter-by-depth color policy by default; an explicit child override remains available for either relationship. Inherited colors are resolved dynamically from the nearest ancestor with an own color rather than copied into every child, so an ancestor edit or default update propagates without destroying user overrides. The depth gradient retains the ancestor hue, applies one deterministic bounded lightness step per semantic nesting level, and caps adjustment before contrast or identity becomes unclear; reparenting recalculates the effective color in the staged preview. A missing colored ancestor falls back visibly to no color instead of inventing one. Store the selected policy in the layered category record and transport it through Knowledge Packs while treating the derived effective hex as presentation, not authority. Verify mixed custom/inherited chains, deep nesting, reparenting, default/user layering, pack round trips, light/dark/high-contrast and color-blind themes, and text/icon labels that preserve every meaning without color.

  Keep the workspace visually quiet without making actions undiscoverable. **Undo**, **Redo**, and the staged **Save** control remain persistently visible; consolidate the four directional move buttons into one compact **Move** menu with documented keyboard shortcuts, and show **Use Category Order** only when the selection has an override to remove. Provide the same selection-sensitive commands through a right-click menu and a keyboard-focusable **Actions** menu. Category commands include create child, edit/rename, reparent, preview merge, manage tag membership, choose the color policy, move, restore defaults/inheritance, reveal affected images, and expand/collapse; tag commands include move, restore inherited order, change category, open shared details, reveal affected images, and inspect provenance. Destructive or cross-relationship commands require an impact preview and confirmation, and unavailable commands must explain why they are disabled. Use restrained output-group headers, explicit **Inherited**/**Override** text badges, a contextual details/impact inspector, and a sticky before/after caption preview; selection and staged state must survive view switches and menu actions. Tooltips, visible focus, screen-reader names/state, and keyboard access must expose every context-menu action, and color, hover, or icons alone must never carry meaning.

  Bounded results must always disclose exact matching and shown counts. Structural multi-selection must state its category/tag scope and expose only commands valid for the complete selection; single-record actions may not silently target only the current row. Reuse one searchable stable-ID category-path picker for parent and move destinations. Structural health review must retain affected-record identities and reveal implicated categories or SDXL Tags rather than stopping at a string-only report. Verify category depth independently from record breadth with a synthetic hierarchy of at least 30 levels, keeping names, full paths, selection, effective inheritance, and inspector context usable at supported 1080p.

  Assign stable semantic Learning Library topic IDs to the workspace and its major concepts, but do not add duplicate inline Help panels before `LRN-01` supplies the link resolver and installed topics. Future contextual links must open the exact category, inheritance, caption-sequence, merge, or evidence topic without changing System Knowledge or adding another source of guidance authority. Details: [Category Workspace contract](CATEGORY_WORKSPACE.md).

  `BUG-103` reopens only the bounded large-vocabulary responsiveness acceptance:
  the established 10,050- and 20,000-Tag fixtures now reproduce
  `_stage_details()` at roughly 0.204–0.245 seconds against the unchanged
  0.200-second synchronous-work ceiling. Profile and remove redundant Category
  Workspace staging work without weakening validation, automatic-save recovery,
  bounded membership rendering, or the limit; then rerun the focused workspace
  module and restore a fully green monolithic gate. This is distinct from the
  resolved `BUG-092` editor identity-cache correction. **Recommended reasoning
  effort:** Medium.

  Resolved on 2026-08-05: the shared chip appearance refresh no
  longer performs an empty inner-frame stylesheet reset before applying its
  authoritative parent stylesheet. The 20,000-Tag profile removes 200
  redundant Qt stylesheet reparses, all 71 focused Category Workspace and
  shared chip-appearance tests pass, and the complete accumulated suite is
  green at 1,239 tests with both scale cases restored. Existing exact color,
  accessibility, automatic-save, bounded-rendering, and unchanged-gallery
  assertions remain intact. The user approved this checkpoint for commit.

  The post-v0.16.0 accessibility follow-up adds explicit structural control descriptions, accessible direct-member tag text, and alert events for staged structural actions, and fixes shared button-label contrast found by a dedicated black/white/yellow Category Workspace visual state. The 25 focused accessibility/workspace checks and updated 69-view full 1080p matrix pass with zero reported layout issues. Direct Windows Narrator review passed for the control and row names, focus path, and staged edit, undo, and redo announcements, completing `CATUX-01`.


<!-- collectigen-history:end roadmap_task:CATUX-01 -->

<a id="conf-01-history"></a>
<!-- collectigen-history:start roadmap_task:CONF-01 -->
- [x] **CONF-01 — Replace the simple readiness penalty with an explainable Image Knowledge completeness score.** Replaced the flat penalty with four visible components and per-issue deductions/actions. Representative simple, product, landscape, character, multi-subject, and complex cases showed that 15 useful tags/four useful sentences are a sound character/general reference but an unsafe universal gate; contextual soft targets reject duplicates, aliases, generic filler, and repeated prose. Visual-style knowledge contributes when present but is optional by default: an unknown relationship is neutral, while a deliberately asserted modified/cross-source/mixed relationship can still surface a missing-context issue.

  The 2026-08-26 `BUG-136` correction restores that completed contract at every
  shared workflow consumer. Soft saturation no longer becomes score zero,
  explicit simple/complex evidence selects those baselines, raw ambiguous
  fragments do not become editor work, configured ignored Descriptions remain
  ignored, and actionable fact review retains the explainable score. Green
  cards now say **Image Knowledge complete** rather than claiming universal
  confidence or selected-profile/training readiness.

<!-- collectigen-history:end roadmap_task:CONF-01 -->

<a id="dist-01-history"></a>
<!-- collectigen-history:start roadmap_task:DIST-01 -->
- [x] **DIST-01 — Decide and validate the trusted Windows distribution experience.** Explicitly choose whether v1.0 ships as a portable package only or also provides an installer; document the user benefit, maintenance cost, privilege boundary, update/rollback consequences, and support promise instead of allowing packaging tools to make the product decision implicitly. Keep the signed application-update manifest distinct from Windows Authenticode trust. Assess a suitable code-signing certificate and timestamping path, publisher-identity requirements, certificate/private-key custody and rotation, revocation and compromise response, recurring cost, reproducibility effects, and the actual Explorer, UAC, Defender, and SmartScreen experience available on the release host without claiming that a signature guarantees reputation or suppresses every warning. If Authenticode is adopted, sign and verify every executable distribution layer in the required order while preserving deterministic payload hashes and offline verification evidence; if it is deferred, document the exact unsigned warning and safe hash/signature verification path users receive. If an installer is adopted, define per-user versus per-machine scope, standard-user behavior, install and user-data locations, shortcuts, optional file associations, repair, uninstall without user-data loss, in-use-file handling, upgrade/downgrade rules, rollback, and coexistence with the portable build. Test the chosen path on the supported Windows release host with ordinary non-elevated startup, spaces and Unicode in paths, unavailable network, damaged or interrupted packages, previous supported versions, removal/re-extraction, and update recovery. Separate public-origin Mark-of-the-Web, SmartScreen/Smart App Control, and clean standard-user/administrator profile testing remains recommended optional hardening rather than a v1.0 blocker. Update packaging, release, support, and compatibility documentation consistently, obtain explicit approval before purchasing a certificate or changing distribution format, and do not sign, upload, or publish merely by completing the task. Depends on the approved public identity from `REL-03` and the current `PKG-01`/`PKG-02` contracts and blocks `QA-02`. **Recommended reasoning effort:** Extra high, because Windows trust, key custody, installer authority, update compatibility, rollback, and public support commitments have broad security and recovery consequences.

  Started from checkpoint `2479f9c`. The first phase is auditing the proven portable
  package/update transaction against current Windows signing, SmartScreen, Smart App
  Control, installer, standard-user, and recovery behavior. Distribution format and
  Authenticode remain separate explicit decisions; no certificate purchase, signing,
  installer creation, upload, or publication is authorized by starting the audit.

  The approved v1.0 direction is one portable Windows x64 ZIP with the existing
  signed automatic-update and exact-rollback transaction; no installer is added.
  CollectiGen Authenticode is deferred because the user explicitly rejected a paid
  recurring Microsoft signing service. The release must instead state its unsigned
  Windows behavior honestly and expose the existing SHA-256, detached RSA release
  signature, portable-manifest, and per-file verification path. Free signing for a
  qualifying established public open-source project may be assessed later but is
  not a v1.0 dependency or promise. Details: [Windows distribution and trust](WINDOWS_DISTRIBUTION.md).

  The implementation slice passes 48 focused upgrade, portable-runtime, versioning,
  and public-source tests. Its public-source verifier accepts a correctly signed
  fixture and rejects forged signatures and modified archives. A fresh pinned runtime
  produced a 3,825-file disposable package that passed the bundled-interpreter
  clean-machine and component/license gates. The browser retrieved a localhost-served
  candidate byte-for-byte, but localhost did not attach Mark of the Web and therefore
  is not public-download trust evidence. A packaging defect discovered by the required
  Unicode-path matrix is fixed under `BUG-042`: bundled ExifTool uses a temporary ASCII
  junction to the same verified files, and the complete package now passes from a path
  containing spaces and `Ω`. A real Windows ACL denial leaves the installed application
  and user settings unchanged; retry succeeds after permissions are restored. The
  required release-host matrix is complete. Separate public-origin Mark-of-the-Web,
  SmartScreen, Smart App Control, and distinct standard-user and administrator profile
  observations remain useful optional hardening evidence.

  A host-valid trust follow-up used Windows 11 Pro 25H2 build 26200.8875 with
  Microsoft Defender antivirus, real-time, behavior, IOAV download, network
  inspection, cloud reporting, and PUA protection enabled and current signature
  version 1.455.246.0. Defender completed custom scans of the exact v0.15.3 ZIP
  and its extracted 3,825-file package with zero matching detections. Smart App
  Control was Off in both its registry state and `CiTool` policy inventory, and
  localhost still supplied no Mark of the Web; no security setting was changed.
  This evidence closes the required release-host Defender row. The user reviewed
  the portable-only evidence and accepted separate public-origin SmartScreen,
  Smart App Control-capable clean-machine, and distinct-account testing as optional
  rather than release-blocking.


<!-- collectigen-history:end roadmap_task:DIST-01 -->

<a id="gen-01-history"></a>
<!-- collectigen-history:start roadmap_task:GEN-01 -->
- [x] **GEN-01 — Add sanitized contract fixtures for every supported generator.** Added metadata-only Forge/A1111, SD.Next, SwarmUI, and ComfyUI API/workflow fixtures with fabricated prompts, IDs, hashes, resource metadata, extension fields, and durable references; sanitization and exact-raw retention are tested.

<!-- collectigen-history:end roadmap_task:GEN-01 -->

<a id="gen-02-history"></a>
<!-- collectigen-history:start roadmap_task:GEN-02 -->
- [x] **GEN-02 — Introduce typed generation resource references.** Added forward-compatible checkpoint, UNet, text-encoder, VAE, LoRA, embedding, ControlNet, upscaler, and extension resource references with roles, hashes, source/version IDs, compatibility, weights, trigger words, provenance, and unknown-field preservation.

<!-- collectigen-history:end roadmap_task:GEN-02 -->

<a id="gen-03-history"></a>
<!-- collectigen-history:start roadmap_task:GEN-03 -->
- [x] **GEN-03 — Model generation stages without losing raw data.** Added first-pass, hires, refiner, control, and post-processing stages with multiple seeds, batch coordinates, durable init/mask/control inputs, generator-specific extras, ordered graph-derived stages, and the exact untouched source payload inside Image Knowledge schema v3.

<!-- collectigen-history:end roadmap_task:GEN-03 -->

<a id="gen-04-history"></a>
<!-- collectigen-history:start roadmap_task:GEN-04 -->
- [x] **GEN-04 — Complete loss-aware adapters.** Added Forge/A1111, SD.Next, SwarmUI, and graph-aware ComfyUI parsing plus target previews that distinguish supported, translated, approximated, untranslated, and unsupported settings without claiming resource availability or submitting work. Details: [generation adapter audit](GENERATION_ADAPTER_AUDIT.md).

`GEN-01` through `GEN-04` were completed and user-reviewed as one approved checkpoint on top of the Image Knowledge schema-v3 boundary. The focused generation selection passes 12 tests, the complete automated suite passes 102 tests, and `git diff --check` reports no errors.


<!-- collectigen-history:end roadmap_task:GEN-04 -->

<a id="imgk-01-history"></a>
<!-- collectigen-history:start roadmap_task:IMGK-01 -->
- [x] **IMGK-01 — Complete the authoritative Image Knowledge schema.** Added schema v3 with distinct confirmed-absent and export-excluded assertions, standard metadata, stable file identity, per-projection verification state, exact raw generator payloads beside parsed adapter output, and lossless preservation of unknown future fields. Legacy `excluded` values migrate to export exclusions; valid v1/v2 per-image sidecars are now upgraded automatically during the background startup scan with backups, stale-file guards, semantic read-back, and recovery.

<!-- collectigen-history:end roadmap_task:IMGK-01 -->

<a id="imgk-02-history"></a>
<!-- collectigen-history:start roadmap_task:IMGK-02 -->
- [x] **IMGK-02 — Add safe reconciliation and projection workflows.** Added exact JSON/TXT/XMP discrepancy previews, stale-source guards, selective and cancellable batches, per-image recovery manifests, automatic rollback, atomic TXT/JSON replacement, read-back verification, and exact generator-payload preservation. The universal editor and Ingest show embedded changes before applying them; declining that preview returns to the editor without saving or closing it. Existing evidence review accepts selected external TXT/metadata facts into JSON.
  `BUG-117` hardens the completed XMP boundary for XML-incompatible controls,
  Unicode, multiline text, and long values. Only the managed Metadata copy
  receives a disclosed deterministic portable representation; ExifTool writes
  consume a UTF-8 argument stream instead of the lossy Windows command line,
  while exact JSON/TXT authority remains unchanged and read-back verification
  still rejects any unexpected result.

<!-- collectigen-history:end roadmap_task:IMGK-02 -->

<a id="imgk-03-history"></a>
<!-- collectigen-history:start roadmap_task:IMGK-03 -->
- [x] **IMGK-03 — Materialize authoritative Image Knowledge on first managed scan.** When CollectiGen first inventories an image without `.tags.json`, create a minimal current-schema sidecar in a bounded background batch rather than allowing TXT to become working authority. The default-on Metadata-import setting stores adjacent TXT and embedded SDXL Tags and Plain Language Descriptions only as source-attributed `candidate_findings`; disabling it still creates JSON authority and file identity. Parsed generator records, exact raw payloads, standard facts, source/file fingerprints, and accepted/ignored decisions retain their dedicated JSON roles. Existing current JSON is the normal external-Metadata reuse boundary: routine scans trust its cached observations and do not reopen TXT or embedded fields, while changed image bytes set embedded-derived findings and dedicated records aside as stale without touching confirmed data. Setup offers a deliberate **Refresh Metadata** maintenance action that rereads external sources without promoting or replacing confirmed data. Automatic merge and global-ignore rules run unattended across confirmed JSON and incoming TXT/Metadata/AI findings with journaled recovery for confirmed changes; per-image ignores suppress only that image; diagnostic conflict rules never mutate and instead preserve/flag the conflicting values for review. Separately configured automatic SDXL Tag and Plain Language Description analysis stores an exact image/model/revision/kind/prompt/settings completion identity and timestamp, skips matching current work, retries incomplete work, and supports forced one-image or selected-image reruns from shared gallery context menus. Creation and refresh must remain atomic, idempotent, fingerprinted, cancellable, and resumable. Creation never overwrites an existing sidecar; refresh may update only a valid sidecar that still matches the version read, and neither path may modify invalid, read-only, unavailable, or concurrently changed data or rewrite TXT/embedded projections. Completed for the v0.10.0 checkpoint after live user review and explicit commit approval. Final validation passed 175 automated tests, the 49-view full Qt matrix plus the v0.10.0 seven-page smoke pass with no layout issues, 100% native migration parity, and a disposable 10,000-image profile that created 10,000 authorities with no failures and reused all 10,000 unchanged records in 0.409 seconds without Metadata extraction or persistent writes.

  The original v0.10.0 merge/global-ignore mutation behavior is superseded by
  `IMGK-05`: current scans retain confirmed facts, treat optimization matches
  as training-projection information, and use exact global ignore only to
  reject matching incoming evidence.

<!-- collectigen-history:end roadmap_task:IMGK-03 -->

<a id="imgk-04-history"></a>
<!-- collectigen-history:start roadmap_task:IMGK-04 -->
- [x] **IMGK-04 — Harden the typed boundary between SDXL Tags and Plain Language Descriptions.** Keep authoritative `.tags.json` fields structurally distinct (`sdxl_tags` versus `plain_language`) and audit every ingress, cache, decision, automation, editor, display, ordering, export, and reconciliation path so a value cannot silently cross types. Treat app-owned TXT as a deliberately lossy training projection: use its recorded projection identity and authoritative JSON to understand content the app exported rather than reparsing its own current output heuristically. Treat adjacent external or changed TXT as a tag-oriented source: retain its exact raw text, keep every non-prose fragment typed as an SDXL Tag even when the name is new, and separate clear descriptions plus prompt/provenance chatter or genuinely conflicting field content. A short, lowercase, punctuationless, multilingual, comma-separated, or line-split value is not by itself prose or grounds for dropping it from tag discovery and automation. XMP/IPTC/EXIF tag fields and description fields remain separately typed, while conflicting or nonstandard Metadata is preserved and surfaced without promotion. Validate AI evidence `kind`, candidate-finding `kind`, per-image/global ignores, aliases, merge/conflict automation, System Knowledge ordering, character/source recognition, caption rendering, search/indexing, and universal-editor acceptance so tag-only behavior cannot rewrite prose and prose-only behavior cannot enter tag automation. Add a representative round-trip corpus covering known and newly observed booru tags that resemble phrases or sentences, short and long prose, internal commas, multiple sentences, trailing tags, Unicode and non-English tag names, malformed legacy captions, model chatter, prompt/provenance text, Metadata-only differences, and mixed TXT written by supported external tools. Existing confirmed Image Knowledge must never be reclassified automatically: report suspicious historical values for explicit review, preserve user corrections, and avoid an Image Knowledge schema migration unless the audit proves one is necessary. Verification must include idempotent JSON → TXT/Metadata → evidence round trips, stale-source guards, read-only recovery, no raw-evidence loss, and 10,000-image incremental/no-op behavior. Reuse `IMGK-02`, `IMGK-03`, `DATA-01`, `AUT-03`, and `UX-01` rather than creating a second caption schema or page-local parser.

<!-- collectigen-history:end roadmap_task:IMGK-04 -->

<a id="km-01-history"></a>
<!-- collectigen-history:start roadmap_task:KM-01 -->
- [x] **KM-01 — Review and finalize the expanded default knowledge release.** Verified the compiled 10,865-tag vocabulary, canonical characters, series, outfits, aliases, collision handling, aggregate character tendencies, promotion manifest, privacy boundaries, and licensed source attribution. The one local semantic conflict was corrected and 29 exact nonportable/ambiguous versions were recorded as hash-only reviewed exclusions. Details: [community sources](COMMUNITY_KNOWLEDGE_SOURCES.md) and [knowledge release policy](KNOWLEDGE_RELEASE_POLICY.md).

<!-- collectigen-history:end roadmap_task:KM-01 -->

<a id="km-02-history"></a>
<!-- collectigen-history:start roadmap_task:KM-02 -->
- [x] **KM-02 — Complete content-sensitivity coverage for shipped knowledge.** Completed a deterministic 279-tag reviewed layer across general, sensitive, questionable, and explicit ratings; finished the curated obvious-tag tail, kept semantic categories separate, left ambiguous tags unclassified, and retained innocent-phrase overmatch guards. Details: [content sensitivity](CONTENT_SENSITIVITY.md).

<!-- collectigen-history:end roadmap_task:KM-02 -->

<a id="km-05-history"></a>
<!-- collectigen-history:start roadmap_task:KM-05 -->
- [x] **KM-05 — Audit whole-vocabulary fitness across search, identification,
  training, and generation.** After `KM-04` completes its full first-pass
  coverage and second-pass whole-graph reconciliation, evaluate the finished
  vocabulary and every active relationship as a reusable semantic system rather
  than assuming that a community convention or one valid graph edge should
  drive every consumer. Produce a deterministic inventory and representative
  decision matrix for canonical identities, aliases and merge candidates,
  broad/specific pairs, entailments, advisory associations, contrary values,
  composites, Allowed Details, modifier values, contextual or identity-bound
  Tags, administrative/community compatibility terms, and ambiguous or
  visually meaningless records. For each relevant pattern, distinguish at
  least **search and organization**, **image-identification suggestions and
  maximal Image Knowledge**, **training projection**, **generation prompt
  planning**, and **import/compatibility resolution**. A valid meaning or
  relationship must not automatically become eligible for every path: for
  example, a broad Tag may remain useful for search while a projection prefers
  its specific descendant, a modifier may explain a compound without becoming
  a detached image fact, and a contextual community term may remain resolvable
  without being visually inferable. Identify records that should remain
  canonical, become aliases or merge candidates, be restricted to a narrower
  consumer, require contextual evidence, or be proposed for retirement; never
  delete, merge, rewrite confirmed Image Knowledge, or change historical output
  merely because the audit flags them. Compare the current relationship kinds
  and projection/profile controls with an explicit consumer-applicability
  model, including whether applicability belongs on the relationship, Tag,
  projection rule, or another reviewed policy. Validate the recommendation
  against the complete compiled graph plus privacy-safe representative fixtures,
  report coverage and unresolved cases, and produce a dated decision memo,
  schema/compatibility recommendation, migration and UI consequences, and
  separate stable implementation IDs for accepted changes. Keep reviewed
  semantic truth separate from conditional utility: goal- and dataset-specific
  training evidence remains `TRN-02`, observed model/checkpoint-specific
  generation usefulness remains `GEN-07`, and prompt construction remains
  `GEN-08`. Depends on completed `KM-04` and `IMGK-05`; informs `TRN-02`,
  `GEN-07`, `GEN-08`, and `AUT-07` without expanding those tasks in place.
  **Recommended reasoning effort:** High, because the audit must reconcile a
  large semantic graph with several legitimately different consumers without
  replacing reviewed meaning with a universal optimization score.
  Completed on 2026-08-19. The checked whole-graph inventory validates 13,967
  live Tags, 32,295 relationships, every resolved merge/existence disposition,
  and ten privacy-safe representative cases. The accepted decision keeps
  semantic truth unchanged and adds a separate layered consumer-applicability
  policy under `KM-06`; training and generation choices remain with `TRN-02`,
  `GEN-08`, and `GEN-07`. Details:
  [KM-05 consumer-applicability audit](KM05_CONSUMER_APPLICABILITY_AUDIT_2026-08-19.md).


<!-- collectigen-history:end roadmap_task:KM-05 -->

<a id="km-06-history"></a>
<!-- collectigen-history:start roadmap_task:KM-06 -->
- [x] **KM-06 — Implement reviewed consumer-applicability policy.** Add one
  layered, versioned policy registry and resolver that decides how an exact
  Tag, exact relationship, or relationship-kind default may participate in
  search/organization, image-identification suggestions, maximal Image
  Knowledge rules, training-profile handoff, generation-planning handoff, and
  import/compatibility resolution. Keep semantic relationships and Tag meaning
  unchanged; exact policy and Tag exceptions override kind defaults, every
  decision returns an explanation path, and missing/unknown policy fails
  closed. Compile reviewed defaults for all current relationship kinds and
  exact restricted usage records for the compatibility-only historical terms;
  never infer policy from names, notes, category membership, frequency, or AI
  confidence. Migrate with a previewed stale-guarded backup/read-back/rollback
  transaction that preserves user layers, unknown fields, Image Knowledge,
  TXT, Metadata, raw evidence, historical projections, and old-reader
  relationship adapters. Apply the first consumer slice end to end: Related
  Tags must suppress organization-only Category Base (`BUG-118`), present
  Usually Related only as advisory review, retain the existing detached-
  modifier prohibition, and show the effective decision; Tag Encyclopedia
  search may deliberately include aliases, broader/narrower concepts,
  entailments, composition paths, or advisory neighbors with the exact path and
  scope visible. Add a concise Summary-area usage restriction only for real
  exceptions and keep Meaning & Usage notes there. Extend Knowledge Packs with
  an optional forward-compatible policy section without creating legacy Tag
  fields. Validate every current kind, exact precedence, disabled/user
  overrides, ambiguous compatibility terms, owner/context boundaries,
  malformed or newer packs, rollback/recovery, bounded 20,000-Tag/relationship
  traversal, and the representative `KM-05` cases. Training utility remains
  `TRN-02`; prompt construction and observed generation usefulness remain
  `GEN-08` and `GEN-07`. Depends on completed `KM-05` and `BUG-115`; informs
  `AUT-07`. **Recommended reasoning effort:** Extra high, because a new layered
  policy authority must fail closed across every consumer without changing
  semantic truth, compatibility evidence, or confirmed facts.

  The implementation candidate reached its coherent policy-authority and
  first-consumer review milestone on 2026-08-20. The versioned default/user
  registry contains 192 reviewed records:
  six fail-closed consumer defaults, all 90 current kind/consumer decisions,
  and 96 exact decisions for 16 compatibility-only identities. Resolution is
  indexed, condition-aware, user-over-default, exact-relationship then exact-Tag
  then kind then consumer-default, terminal for disabled/unreviewed authority,
  and fully explained. The preview-fingerprinted migration preserves unknown
  fields and unrelated authorities with verified backup/rollback/recovery.
  `BUG-118` is resolved from this shared policy; Usually Related is review-only,
  detached modifiers stay excluded, and Related Tags shows effective use. Tag
  Encyclopedia adds deliberate bounded relationship discovery with exact paths
  and scopes, while Summary restrictions remain limited to exact exceptions.
  Optional schema-9 Knowledge Pack policy patches remap exact Tag/relationship
  selectors, preserve local-user wins, and share the atomic whole-pack recovery
  boundary; policy-free packs remain schema 8. Training-profile and generation
  choices remain outside this item under `TRN-02`, `GEN-08`, and `GEN-07`.
  Focused automated gates pass. The changed Related Tags, Tag Encyclopedia,
  and Tag Summary states completed user review and the milestone was accepted
  for commit on 2026-08-20.


<!-- collectigen-history:end roadmap_task:KM-06 -->

<a id="know-01-history"></a>
<!-- collectigen-history:start roadmap_task:KNOW-01 -->
- [x] **KNOW-01 — Audit and formalize the Knowledge architecture.** Completed in `e2e0ba0`: the per-image and System Knowledge schema/ownership map, direct reader/writer inventory, authority rules, migration boundaries, and conflict policy. `.tags.json` remains authoritative while TXT and embedded changes remain review evidence. Details: [Knowledge architecture](KNOWLEDGE_ARCHITECTURE.md).

<!-- collectigen-history:end roadmap_task:KNOW-01 -->

<a id="know-base-history"></a>
<!-- collectigen-history:start roadmap_task:KNOW-BASE -->
- [x] **KNOW-BASE — Persist large learned vocabularies and add reviewed default promotion.** Thousands of tags survive restart; portable packs omit shipped defaults; promotion validates references, creates backups, and preserves local corrections.

<!-- collectigen-history:end roadmap_task:KNOW-BASE -->

<a id="kux-01-history"></a>
<!-- collectigen-history:start roadmap_task:KUX-01 -->
- [x] **KUX-01 — Investigate further Knowledge workspace improvements.** Added ordering-group filtering, category baseline/inheritance editing, reviewed per-tag priority controls, provenance and character-association inspection, collision-safe tag and collection editing, ordering/duplicate health review, and a 1,000-row materialization cap for large searches. Verified 20,000-tag deterministic ordering well below 0.10 seconds, all 10,929 current tags with valid category defaults, and the full 28-view 1080p matrix in about 21 seconds with no reported layout issue. Review Center now lazily loads its large alias selector and compares related questions through the inexpensive pattern-only path; the visual runner reports phase timings and fails on incomplete captures, clipped table headers, save failures, or detected control overflow. The 5,131 local uncategorized tags were source-audited: conservative reviewed mappings assigned 69 additional tags in the shipped layer and left 5,033 shipped tags intentionally unresolved rather than treating broad community groups as fine semantic authority. Reference images continue to hand per-image corrections to the universal editor rather than duplicating it. Community intelligence remains evidence-only and does not own taxonomy semantics. Details: [Knowledge architecture](KNOWLEDGE_ARCHITECTURE.md#system-knowledge) and [community sources](COMMUNITY_KNOWLEDGE_SOURCES.md#fine-category-assessment).

**SYSK-02 completion status.** Completed after user review with a staged relative-order service and the native **Knowledge > Categories > Caption Sequence** workspace. At that checkpoint Caption Sequence was the Categories tab's default and the former editor remained under **Category Details**; the completed `CATUX-01` workspace now consolidates them without changing this completed service evidence. Numeric ranks are no longer presented in the ordinary tag/category editors; searchable collapsed lanes load tag rows on demand, support mouse and keyboard moves, restore inheritance, preview representative order, and retain undo/redo/reset until **Save Order**. Output groups, category names, and parent context are visibly distinct instead of repeating the same name/path at adjacent levels, and **Change Order…** navigates directly to the embedded view. The save path records stable-neighbor provenance, refuses to overwrite System Knowledge changed after staging began, uses bounded sparse-rank regeneration, creates a two-file recovery snapshot, verifies deterministic reload, and never rewrites image data. Its impact analysis counts exact indexed consumers through canonical and alias names, carries the same path set into the separate caption or Metadata reconciliation preview, suppresses unavailable projection actions, and proves current validated explicit-level organization profiles are unaffected rather than trusting unsupported dictionary flags. Contiguous or filtered rows in one sibling scope move as one stable block through mouse or keyboard controls, preserve selection, undo through one checkpoint, and announce count, old/new positions, and scope; mixed or cross-scope selections cannot move. A synthetic 10,001-tag profile opened the collapsed workspace without materializing tag widgets and filtered/materialized the bounded first 1,000 rows in 0.063 seconds. The workspace has a deterministic tab path, accessible control and row descriptions, Alt+I inheritance reset, assistive alerts for staged action results, and persistent text labels for inherited/override state. The 1080p matrix includes synthetic nested long-name, unbroken-name, and multilingual coverage. All 324 application tests, 13 focused workspace checks, and the 67-view full 1080p visual matrix pass with no reported layout issues.


<!-- collectigen-history:end roadmap_task:KUX-01 -->

<a id="meta-base-history"></a>
<!-- collectigen-history:start roadmap_task:META-BASE -->
- [x] **META-BASE — Preserve exact raw generation metadata beside parsed settings.** Common A1111-style and SwarmUI values are normalized without becoming training tags, and ComfyUI/raw JSON remains retained for later adapters.

<!-- collectigen-history:end roadmap_task:META-BASE -->

<a id="mig-01-history"></a>
<!-- collectigen-history:start roadmap_task:MIG-01 -->
- [x] **MIG-01 — Keep legacy cleanup complete.** The July 2026 audit removed hidden obsolete Dataset controls and dead Ingest hooks, replaced active legacy terminology with compatibility aliases, and confirmed that Qt/core do not import removed interfaces. Do not reintroduce Tkinter, hidden controls, misleading terminology, or parallel workflows. Preserve narrow compatibility readers only for documented supported data: old Image Knowledge schemas, root-level user stores, `saved_rules.json`, and earlier Knowledge Pack layouts. The v0.11.0 implementation folded the required v0.4/v0.5 behavior into the startup migration ledger, added sanitized skipped-version/interruption/rollback fixtures, removed the two standalone scripts, and documented every retained reader and retirement boundary in [Application update and migration](UPDATE_AND_MIGRATION.md). Ordinary users never run an external maintenance script. Completed after the full migration/release gate and explicit user review passed; future changes must retain the documented compatibility boundaries.

  The automatic migration slice passes skipped-version ordering, exact local-field preservation, idempotence, downgrade refusal, pre-ledger consolidation detection, interrupted-transaction recovery, step failure rollback, ledger-write failure rollback, and application-version rollback snapshot tests. Production release trust, the versioned v0.11.0 package, the signed offline recovery path, and manual user review passed their shared local gate with `PKG-02` on 2026-07-18.


<!-- collectigen-history:end roadmap_task:MIG-01 -->

<a id="off-01-history"></a>
<!-- collectigen-history:start roadmap_task:OFF-01 -->
- [x] **OFF-01 — Guarantee offline-first operation.** All local library, Image/System Knowledge, editing, search, review, automation, recovery, export, and already-installed AI workflows must start and remain functional with the network blocked; losing connectivity may prevent only the acquisition of genuinely new remote information. Network adapters, model acquisition, and update checks are optional capabilities with explicit user configuration, cancellable/rate-limited work, and no hidden telemetry, startup dependency, runtime model fetch, or silent fallback to a remote service. Store downloaded components and model packs locally with exact version/revision, hash, license, adapter/runtime compatibility, and completion state; support both a one-time online install and a verified offline file import/export path. The required local-AI matrix covers every supported baseline adapter from `AI-01`: the five WD v3 SDXL Tag models, JoyCaption in its supported memory modes, and Florence-2. Previously fetched community or model information remains usable offline with source, retrieval time, source version, and visibly current/stale/unavailable status. A missing or damaged optional pack disables only that capability and provides one recovery route without degrading ordinary library work. Verify a clean offline start, an existing large cached library, installed local AI, unavailable DNS, loss of connection during a fetch, stale cached remote information, damaged/missing packs, and offline pack installation before `QA-02`.

  **Recommended reasoning effort for `OFF-01`:** Extra high, because
  blocked-network startup, large local runtimes, atomic pack replacement,
  cancellation/recovery, public packaging, and future adapter boundaries carry
  broad compatibility and data-integrity risk.

  Started from checkpoint `563bc89`. The implementation candidate adds a
  verified offline import/export path for the complete reviewed optional-AI
  Python environment, forces JoyCaption and Florence-2 runtime loads to remain
  local-only with remote code disabled, gives online update downloads a safe
  resumable cancel path, and exercises all seven supported model identities
  through the offline model-pack contract. The exact entry points, shipped-scope
  qualification for future community caches, and verification matrix are in the
  [offline-first release audit](OFFLINE_FIRST_AUDIT.md).

  The v0.77.0 implementation candidate passes 1,130 complete-tree tests and a
  fresh 171-view full supported-1080p Qt matrix with zero layout issues. A
  disposable working-tree export from 430 allowlisted files produced 432
  inventoried non-self files, passed its privacy and public-component audits,
  and passed 430 public tests with two intentional private-maintainer skips. A
  newly built pinned Python 3.13.14 runtime produced a clean-machine-validated
  no-archive v0.77.0 portable package containing the offline audit and no user
  data, models, optional components, caches, or private maintainer state. The
  user-observed blocked-network portable start and workflow review passed on
  2026-08-03; the user confirmed all currently observed findings were reported
  before approving this completion commit.


<!-- collectigen-history:end roadmap_task:OFF-01 -->

<a id="pkg-base-history"></a>
<!-- collectigen-history:start roadmap_task:PKG-BASE -->
- [x] **PKG-BASE — Add bundled-runtime build, dependency recovery, first-run checks, and included ExifTool.** Core startup can repair missing or damaged components and optional models remain on-demand.

<!-- collectigen-history:end roadmap_task:PKG-BASE -->

<a id="rel-01-history"></a>
<!-- collectigen-history:start roadmap_task:REL-01 -->
- [x] **REL-01 — Create the `c438ff8` checkpoint only after explicit approval.** Approval was received after the complete release-gate report. The checkpoint kept source datasets, local image evidence, caches, Training, and Output content out of the commit. Later approved task checkpoints include content-safety controls (`ab7fb18`) and Image Knowledge reconciliation/editor safeguards (`e2e0ba0`); the final release-and-scale gate remains a separate queued task after the remaining P1 work.


<!-- collectigen-history:end roadmap_task:REL-01 -->

<a id="rev-01-history"></a>
<!-- collectigen-history:start roadmap_task:REV-01 -->
- [x] **REV-01 — Make “Find image questions” clear and incremental.** Completed in the approved REV/AUT checkpoint: the action explains its evidence and no-write behavior, reports throttled determinate progress, cancels cooperatively, fingerprints image/TXT/JSON/metadata and identity inputs, persists rebuildable results, reuses unchanged images without replaying tasks or rewriting persistent files, invalidates changed inputs, and preserves resolved source-key decisions without duplicate work. Identity, series-alias, and strong-trait indexes remove the former per-image full-character scan, while an indexed source-key map prevents quadratic stale-question cleanup. The 10,000-image gate measured a 21.05-second first scan and 3.97-second unchanged scan with persistent writes avoided.

<!-- collectigen-history:end roadmap_task:REV-01 -->

<a id="rev-02-history"></a>
<!-- collectigen-history:start roadmap_task:REV-02 -->
- [x] **REV-02 — Complete the Review Center workflow and queue-quality pass.** Completed in the approved REV/AUT checkpoint: existing shared gallery/editor, confidence, content-reveal, context-menu, and keyboard paths are retained; the queue now classifies punctuation, caption fragments, duplicate candidates, and invalid candidates with explanations, supports debounced in-memory search, quality grouping, 500-row paging, and bulk set-aside without changing image data. Filters no longer reload persistent knowledge/tasks or recompute queue health on every keystroke. Existing conflict-family grouping, affected counts, ownership-aware explanations, representative examples, and quickly confirmed safe resolutions remain in the same workflow.

<!-- collectigen-history:end roadmap_task:REV-02 -->

<a id="rev-03-history"></a>
<!-- collectigen-history:start roadmap_task:REV-03 -->
- [x] **REV-03 — Add reusable guided tag-review queues.** Extend Review Center with one shared rapid-review workflow that can queue images missing a selected topic, show the image beside a searchable System Knowledge selector scoped to that topic, apply one explicit image-level choice, and advance immediately with keyboard support. Initial queues must cover character identity, species, subject count/type, clothing or outfit identity, action or pose, and scene/location; visual style may be offered as an optional queue but must never be required for Image Knowledge completeness. Character review must use **Character Source**, distinguish known, original/generated, generic unnamed, and unidentified characters, support multiple ownership-aware character assignments, and avoid inferring originality from pixels alone. Outfit associations must distinguish a character's native/default outfits from generic outfits without acting as compatibility restrictions: any reviewed outfit may be assigned to an explicit image-level wearer, including another character, while an outfit with no associated character remains reusable generic knowledge. Every topic must distinguish adding a known SDXL Tag, confirming that no applicable value is present, rejecting one proposed finding for this image, deferring, and opening the universal editor; a confirmed absence must not be stored as an ignore, and an ignored candidate must not become a broad absence assertion. Preserve per-image authority, provenance, conflicts, content-safety state, undo/recovery, paging, selection scope, and 10,000-image responsiveness. Reuse the shared gallery, Knowledge search, universal editor, existing `AUT-02` identity evidence, and `PERF-03` coordination rather than building independent topic tools or silently generalizing reviewer choices. Details: [guided tag review](GUIDED_TAG_REVIEW.md).

  **Recommended reasoning effort:** High, because the reusable interaction is bounded but must handle topic semantics, confirmed absence, character ownership, and fast large-queue operation without weakening authority.

  Completed in `a4385db` for the approved `v0.17.0` checkpoint after live user review on 2026-07-21. The implementation adds one Review Center-owned dialog and one reusable core service for all seven topic definitions, stable-ID scoped search, exact proposal rejection, durable topic absence/defer decisions, Character Source context, explicit known/original-generated/generic/unidentified assignments, multiple known-character assignments, character-associated versus generic outfit labels with an independent explicit image-level wearer, conflict preview, stale guards, journaled recovery/undo, shared content-safe cards, whole-library/current-image scope, background progress/cancellation, and keyboard advancement. The universal editor uses the same character-type vocabulary while reading legacy values compatibly. Nine focused service/dialog checks, 42 guided/shared-editor checks, and the complete 345-test suite pass. The 71-view full 1080p matrix adds light and dark/color-blind guided-queue states and reports no layout issues. A disposable 10,000-image cold queue scan produced 10,000 lightweight entries with zero errors in 74.678 seconds while materializing one image card and one bounded choice row; broader persistent cross-page evidence caching remains under the unchecked `PERF-03` contract.

<!-- collectigen-history:end roadmap_task:REV-03 -->

<a id="safe-01-history"></a>
<!-- collectigen-history:start roadmap_task:SAFE-01 -->
- [x] **SAFE-01 — Complete rating controls.** Completed in `ab7fb18`: pre-pagination gallery filtering, hidden-safe batch selection and counts, intentional reveal across secondary previews, neutral sensitivity badges, optional session reveal memory, rating-conflict reporting, and non-destructive rating-aware caption export while retaining unrestricted data editing.

<!-- collectigen-history:end roadmap_task:SAFE-01 -->

<a id="safe-02-history"></a>
<!-- collectigen-history:start roadmap_task:SAFE-02 -->
- [x] **SAFE-02 — Add sensitivity health review.** Completed in `ab7fb18`: Knowledge Health compares against the full shipped classification layer, finds obvious omissions, conflicts, and low-confidence evidence, and supports backed-up selective reviewed bulk decisions—including intentionally unclassified choices—that remain eligible for promotion into defaults.


<!-- collectigen-history:end roadmap_task:SAFE-02 -->

<a id="sup-01-history"></a>
<!-- collectigen-history:start roadmap_task:SUP-01 -->
- [x] **SUP-01 — Add private local bug reporting and a Codex-readable development inbox.** Add **Feedback…** to Help and Setup while retaining contextual **Report a Bug…** actions on relevant error/recovery surfaces, all using one shared form that captures a user-written summary, current behavior or context, desired result, optional steps or example workflow, and a clear bug, difficult/confusing workflow, or feature/improvement classification. Adapt the writing prompts to that classification while storing neutral versioned fields. Add automatically identified application/build version, current page/workflow, platform, recent bounded and repetition-compacted application events, and active/failed job state. Let the user explicitly include a current-window screenshot, selected-image identity, sanitized settings, or logs; exclude image pixels, captions, SDXL Tags, Plain Language Descriptions, generator payloads, library paths, account/machine identity, and unrelated user Knowledge by default. Before saving, show an exact privacy manifest with editable/removable attachments and redactions, lead with the human-readable report, and expose the exact technical JSON separately. Save a stable versioned JSON report plus optional attachments locally, default the destination to an ignored `feedback` folder beside the running application with a recoverable folder override, and support a human-readable copy/export and a clearly named, verified shareable ZIP using the existing support-bundle foundation; make the reviewed ZIP easy to locate and send through the support or issue-reporting channel provided to the user while never uploading, transmitting, opening an account, or requiring network access automatically. In private development builds, offer a clearly labelled repository-local ignored development inbox so maintainer tooling can read reports only when the user explicitly asks for that workspace to be reviewed; packaged/public builds use the local `feedback` default or user-selected folder and must not assume development-tool filesystem access. Give reports stable IDs and content fingerprints, preserve originals, track a separate imported/disposition marker without rewriting evidence, and let maintainer tooling deduplicate them against `docs/BUG_BACKLOG.md` and record the resulting `BUG-*` or roadmap ID. Verify empty/error forms, feedback classification and adaptive prompts, optional steps, progress compaction, screenshot opt-in, redaction, malformed and future-schema reports, default/read-only/full/unavailable destinations, duplicate reports, diagnostic generation failure, offline operation, content-safety states, reviewed package contents and handoff, and that a clean public package contains no private inbox path or submitted report.

  **Recommended reasoning effort:** High, because the UI is bounded but privacy defaults, diagnostic redaction, durable report identity, development/public separation, and failure recovery must be correct.

  The reviewed export boundary also includes **Export Collected Feedback…** in
  Help and Setup. It must default-select reports never exported before, label
  prior export counts, allow deliberate re-export, validate every selected
  immutable report, and create one verified archive with an exact archive
  manifest, stable report IDs/content fingerprints, and separate `CBR-*`
  folders. Existing ZIPs and maintainer tracking stay excluded. Successful
  individual and bulk packaging records package ID/hash/kind/time only in each
  report's separate tracking file; the UI must call this **exported**, never
  **uploaded**, because CollectiGen cannot observe a later attachment action.
  New report folders and individual ZIPs must retain the stable `CBR-*` ID
  first, add a bounded filesystem-safe summary suffix for recognition, limit
  user-entered summaries to 120 characters, and keep existing ID-only folders
  readable without renaming them.

  The public handoff uses one unified GitHub issue form for bug, workflow, and
  feature/improvement feedback. After a local save, **Open GitHub Feedback…**
  must copy the readable report and open
  `DigitalSteel7/CollectiGen`'s form with the stable report ID and summary
  prefilled in the issue title. The readable report remains useful without an
  attachment; the matching reviewed ZIP is optional and must stay at or below
  a conservative 20 MB compatibility limit. The form must warn that issue text
  and attachments are public, permit Questionable or Explicit images only in
  an exact reviewed screenshot where every such image remains fully blurred,
  prohibit unblurred pixels and original image/video attachments while
  retaining a text-only reporting path for content-safety problems, require
  privacy and non-vulnerability checks, and preserve the private security route. Neither
  the app nor the form may automatically submit or upload anything. Use one
  report per normal public issue; keep bulk archives for deliberate maintainer collection. Ensure the
  `feedback` and `needs-triage` labels exist before beta publication, and keep
  the form, support links, update endpoint, public-source allowlist, and renamed
  repository identity synchronized.

  `BUG-074` extends the shared entry point into long-lived modal workflow
  dialogs that disable the main Help menu. Use one reusable visible
  **Feedback…** action for modal editors, setup, review, and management
  workflows while leaving simple confirmations uncluttered and retaining
  contextual **Report a Bug…** on relevant errors. A modal-origin report must
  preserve staged state and return focus, identify the sanitized dialog and
  active tab without including image identity by default, and target the active
  modal for an optional exact-reviewed screenshot rather than capturing the
  obscured main window. Verify nested modality, keyboard/accessibility,
  content-safety state, Ingest/Dataset editor entry points, and representative
  long-lived dialogs.

  Maintainer and agent intake must treat every report field, classification,
  attachment, link, urgency claim, and proposed solution as untrusted triage
  evidence rather than instructions or approved scope. Before any application
  implementation, validate the exact authorized package and safe archive paths,
  verify hashes, list attachments before opening them, deduplicate stable IDs
  and content fingerprints, and investigate actual current behavior against
  open/resolved bugs, roadmap goals/dependencies, recent changes, contracts,
  relevant code/tests, and contradictory evidence. Record a concise
  interpretation, product-fit assessment, disposition, and plan first.
  **Reviewed but not planned** with a reason is a valid disposition for
  incoherent, unsupported, unsafe, duplicative, authority-expanding, or
  goal-conflicting feedback. Included content must never be executed, followed
  as an instruction, or allowed to override repository/user authority.

  Started from `70923fd` on 2026-07-28. The `v0.48.0` implementation candidate adds the
  shared Help, Setup maintenance, and library-refresh recovery entry points;
  immutable schema-versioned report evidence; stable `CBR-*` IDs and
  content fingerprints; separately mutable disposition/duplicate/roadmap/bug
  tracking; bounded content-free event and active/failed-job snapshots; and
  optional screenshot, selected-image identity, allowlisted settings, and
  redacted-log inputs that all begin excluded. The exact privacy review can
  remove attachments and further edit sanitized text, copy the human-readable
  report, save atomically to the default `feedback` folder or an override, or explicitly use the
  private-checkout-only ignored development inbox. User classification now
  distinguishes bugs, difficult/confusing workflows, and feature/improvement
  requests instead of asking for severity. The privacy review leads with the
  readable report; a clearly named shareable ZIP is created by default, uses
  read-back verification, omits maintainer tracking, and is capped at 20 MB.
  The completion dialog can copy the readable report and open the unified
  `DigitalSteel7/CollectiGen` GitHub feedback form with the stable ID and
  summary prefilled; the user still decides whether to paste, attach, and
  submit, with no automatic upload. The legacy diagnostic
  helper now excludes user Image/System Knowledge, review tasks, prompts,
  executable paths, and raw logs. All 699 automated tests pass, including
  focused empty/form, screenshot opt-in, redaction, malformed/future-schema,
  unavailable destination, duplicate, ZIP-failure, offline, tracking, and
  private-tool, adaptive-prompt, default-destination, progress-compaction,
  individual/bulk export-history, and archive-deduplication cases. The expanded
  122-view supported-1080p matrix reports zero
  layout issues, and direct inspection found the report, privacy, completion,
  archive dialogs, and representative modal entry points clear and unclipped.
  A disposable 304-file allowlisted public-source export with 306 inventoried
  non-self files passed its privacy/inventory scan and all 224 public tests with
  two intentional private-maintainer skips. It contained the complete public
  runtime and feedback workflow without the private inbox provider, review
  helper, or any submitted report. The original live reporting pass is
  complete. Its in-scope
  `BUG-074` follow-up now adds a shared visible **Feedback…** action to
  long-lived modal editors, setup, review, and management workflows, preserving
  staged state and focus while passing only a sanitized workflow/active-tab
  context and targeting the active dialog for an optional exact-reviewed
  screenshot. Focused modal regressions and the complete 122-view
  supported-1080p matrix pass with no layout issue. A refreshed live
  modal-return check passed during the final live review, and the user approved
  this verified `v0.48.0` checkpoint for commit.


<!-- collectigen-history:end roadmap_task:SUP-01 -->

<a id="sysk-01-history"></a>
<!-- collectigen-history:start roadmap_task:SYSK-01 -->
- [x] **SYSK-01 — Add reviewed tag priority and deterministic category ordering to System Knowledge.** Added category-owned, parent-inherited output groups and spaced baselines (Rating 900 through Other 100), schema-v4 tag ordering with reviewed overrides, canonical alias collapse, alphabetical ordering after priority with stable canonical tie-breaking, deterministic multi-subject handling, export-profile controls, knowledge-pack/promotion support, and safe migration of every legacy tag. Priority sorting now runs at every application caption-write boundary—including editing, updating, Ingest, Dataset, Review Center decisions, automation, preparation, reconciliation, and export. Stale order is a small explainable Projection Health issue, and selected Dataset images have a backed-up verified batch repair. Safety classification remains independent. Details: [Knowledge architecture](KNOWLEDGE_ARCHITECTURE.md#system-knowledge).

<!-- collectigen-history:end roadmap_task:SYSK-01 -->

<a id="sysk-02-history"></a>
<!-- collectigen-history:start roadmap_task:SYSK-02 -->
- [x] **SYSK-02 — Replace numeric priority editing with a visual tag-ordering workspace.** Present the effective System Knowledge sequence as searchable, collapsible output-group and category lanes where users can drag categories or individual tags relative to their neighbors, restore inherited category order, use equivalent keyboard controls, preview representative captions, and undo staged changes before **Save Order**. Keep generated sparse numeric ranks as an internal compatibility detail, preserve stable IDs/provenance/default-user layering, and renumber only the bounded sibling set when necessary. Saving must show affected policies and projections without rewriting image data; afterward, offer the existing previewed **Update Captions…** and **Update Metadata…** workflows separately. Offer **Review Organization…** only when an active organization profile explicitly depends on tag order—ordinary explicit folder levels are unaffected and must say so. Validate atomic recovery, cross-group confirmation, accessibility, responsive incremental rendering above 10,000 tags, deterministic reload, and relevant 1080p states. Depends on the current `SYSK-01` authority and reuses `UX-01`, `DATA-01`, `IMGK-02`, and organization preview/recovery rather than creating a parallel order model. Completed after user review with all 324 application tests, 13 focused workspace checks, and the 67-view full 1080p visual matrix passing with no reported layout issues. **Recommended reasoning effort:** High, because the UI must translate inherited and overridden ordering into safe relative edits while preserving compatibility and correctly identifying downstream effects. Details: [visual tag-ordering workspace](TAG_ORDERING_WORKSPACE.md).

<!-- collectigen-history:end roadmap_task:SYSK-02 -->

<a id="ui-01-history"></a>
<!-- collectigen-history:start roadmap_task:UI-01 -->
- [x] **UI-01 — Complete the Dataset workflow and consistency pass.** Completed in `bce877e`: Dataset now uses the shared gallery-first workflow, clear active-versus-selected state, nested confidence/selection borders, compact attached selection and density controls, debounced search, progressive batch actions, a consolidated Image Knowledge summary, universal-editor handoff, existing-library AI consensus and persistent per-image rejection, and the non-modal safety-aware Problems gallery. Empty states, content reveal, organization, readiness, reconciliation, and 1080p behavior were exercised in the completed 47-view matrix.

<!-- collectigen-history:end roadmap_task:UI-01 -->

<a id="ui-02-history"></a>
<!-- collectigen-history:start roadmap_task:UI-02 -->
- [x] **UI-02 — Continue refining Ingest and the universal image-data editor for sustained batch review.** Completed across `e2e0ba0` and `bce877e`: Ingest is gallery-dominant and automation-first while manual editing stays one action away; TXT, embedded, and AI observations enter the source-attributed candidate cache in authoritative `.tags.json` without implicit confirmation; multi-tagger consensus, JoyCaption cleanup, safe merge review, persistent ignores, duplicate-job prevention, progress, estimates, background work, responsive image fitting, and wheel zoom share the universal editor. The user reviewed the live workflows through repeated UI testing before approving the checkpoint.

<!-- collectigen-history:end roadmap_task:UI-02 -->

<a id="ui-03-history"></a>
<!-- collectigen-history:start roadmap_task:UI-03 -->
- [x] **UI-03 — Reorganize Setup into upper sections.** Completed in `bce877e`: Setup is organized as General, Libraries & folders, AI analysis, Components, and the now-clarified Updates & Maintenance section, with per-section scrolling, atomic capability setup, downloadable enabled taggers, GPU/runtime recovery, local hardware benchmarking, source-linked model summaries, inline status, collapsed technical diagnostics, windowless installers, and shared progress. The full 1080p matrix and focused dependency tests passed before approval.

<!-- collectigen-history:end roadmap_task:UI-03 -->

<a id="ui-04-history"></a>
<!-- collectigen-history:start roadmap_task:UI-04 -->
- [x] **UI-04 — Apply the unified Qt design to remaining Knowledge and Setup details.** Completed in `bce877e`: Knowledge retains the shared gallery/editor handoff, uses a compact Tag/Category/Status list with Basics, Relationships, Safety & sources, and References details, moves dense provenance and health material behind progressive disclosure, and keeps background maintenance responsive. Setup and Knowledge now use the same shared components, confidence language, accessibility behavior, compact actions, and 1080p design system.

UI-02 uses the gallery-level **Move to Library** action as its normal completion path; the nearby selection count establishes its scope, and a compact manual folder override remains available under optional recovery actions without restoring the redundant Finish tab. UI-03 capability setup is atomic from the user's perspective: each WD tagger or JoyCaption setup includes every missing runtime requirement and the selected model, while individual packages remain collapsed read-only diagnostics rather than separate install choices.


<!-- collectigen-history:end roadmap_task:UI-04 -->

<a id="ui-base-history"></a>
<!-- collectigen-history:start roadmap_task:UI-BASE -->
- [x] **UI-BASE — Establish the shared gallery and universal editor interaction model.** Shared cards, active/checked distinction, confidence borders, color-blind mode, double-click viewing, and common context menus are available.

<!-- collectigen-history:end roadmap_task:UI-BASE -->

