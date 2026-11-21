# Connected Learning Library source review

Coordinator heuristic review, 2026-10-29; no independent novice study. This is a
source candidate with an incomplete parent receipt. The exact receipt pins
sources, inspected captures, synthetic execution and retained JUnit results.

## Review boundary and product fit

Existing shared Help/search/reader, activity, Qt worker lifetime, stock safe
rendering, SQLite FTS5 and transactional reading authority are reused. The
Library improves offline learning and personal continuity while notes, content,
Image/System Knowledge and automation remain separate. Packs use explicit
review and scoped recovery. No Root, native Reader, user library, shared cache,
Local Only content or retained C3A fixture was inspected or executed.

## Findings and disposition

| ID and state | Finding, evidence and disposition |
| --- | --- |
| G-R1, reader qualifications | Earlier reader hid origin/support qualifications behind its parent. Fixed: visible provenance/review/date/installed-compatibility banner in the article reader; dark/light unknown/deprecated/unsupported cases retained. |
| G-R2, return controls | Earlier reader exposed two competing return buttons. Fixed: one Return to Library action; the redundant Library action is hidden. Related Topic remains a distinct legitimate branch. |
| G-R3, import/recovery completion | Search refresh erased the saved outcome. Fixed: retain committed activation result alongside refreshed results or refresh failure. Pack tests assert the result and actual state. |
| G-R4, unsaved note lifetime | Block edits during a physically pending write; reject pack activation that removes a topic with a pending draft, and require affected drafts saved before cohort recovery. Explicit stale-note comparison remains available. |
| G-R5, Library self Help | The new workspace lacked guidance for its own controls. Fixed: versioned nineteenth article, Using This Library and F1; public file guide is an exact mirror. F1 tests wait for actual replacement reader and normal window activation rather than accepting stale state. |
| G-R6, long title at 1.5 text stress | Visual inspection found a valid 234-character heading clipped despite passing geometry. Fixed with a bounded stock read-only, keyboard-selectable title field; Ctrl+End reaches its actual end while article/actions stay visible. An initial stock scroll-area attempt did not satisfy the key route and was replaced. |
| G-R7, empty and closing copy | Earlier Library inherited Select a guide and retained You can stop or close after Close. Fixed: topic terminology and explicit Closing when the current operation finishes. |
| G-R8, visual clutter | Reviewed filters above bounded results, optional source/notes disclosures, stable bottom reading/Close actions and separately reviewed pack operations. Secondary actions remain accessible; mutually exclusive disclosures prevent stacked detail panes. Read Topic is the result action; Find Topics is the query action. No arbitrary single action is imposed across these different states. |
| G-R9, exported recovery path | A long retained-file path was clipped in a plain status label. Fixed: bounded stock read-only result field with keyboard selection/scrolling, exact backup-path assertion and Ctrl+End route. The review destination and final backup remain distinct. |

The closest mature reference is the existing contextual Help reader and local
Help search: topic picker, attached literal Find, contextual footer and persistent
Close. Library adds separate named notes/content authorities because the user can
save reading state and explicitly transfer content. It does not put image editing
or model execution into Help. Article title/source stay plain text; untrusted
Markdown cannot load external or local resources.

## Evidence limits and retained failures

The 40,000-topic UI case initially starved its CPU-bound worker under QTest.qWait.
Replacing only that dedicated test's wait with processEvents plus a short Python
sleep passed within the same 40-second bound (6.515 seconds for its phases in
the discriminating run). This is synthetic component evidence, not native speed.
No timeout extension or native probe supplied the result.

Retain all failed/intermediate runs. The geometry helper first imported ssl after
the no-network socket guard replaced socket.socket; importing the existing helper
before that guard fixed the test-only conflict. One interrupted combined attempt
reused an already populated capture destination and hit intentional overwrite
assertions; later runs reserve new directories. The first own-F1 test observed a
deleted prior reader because it did not await replacement; exact new-reader and
active-window checks now exercise the actual key route. No failed record was
overwritten or relabeled passed.

All executed reading-state and pack files were synthetic. The shared shell smoke
is triggered by the root Close join but remains held under no-Root authority.
AST and generic-owner tests do not substitute for it. Global source map debt is
retained; the owned map row introduces zero semantic diagnostics in the bounded
before/after comparison. A whole map pass is not claimed.

Root/F1 from normal application entry, every status/warning/advanced-term link,
native DPI/assistive technology/CJK fonts, all slow-phase capture combinations,
actual package/deployment/recovery and clean export composition remain incomplete.
The component-source manifest is foreign/untracked and untouched; proposed
additional paths and exact two-join scratch forward/inverse recovery are retained.
No app version bump, release, public push or CI success is claimed by this source
checkpoint. See the [full completion audit](../LEARNING_LIBRARY_COMPLETION_AUDIT.md).
