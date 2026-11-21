# LRN-01G19 — three library chooser dispositions

Plan-only source review at3892ad0a,2026-10-29. This closes a concrete G15 census
triage outcome, not full contextual coverage. The
[review receipt](patches/LRN-01G19-triage-review.json) pins exact source and stock
rg/AST accounting. Application source, corpus and profiles are unchanged.

| Class | Actual source role | Content and next disposition |
| --- | --- | --- |
| LibraryOpenDialog | Legacy single-library chooser. Stock symbol search finds only its declaration in qt_app/suite_core production Python; existing tests construct it directly. | Retain it. No new guide or UI entry is justified without a current caller. Static search is not proof against dynamic external use and grants no deletion authority. |
| LibraryScopeDialog | Active TagManagerWindow.choose_library entry: first-folder handoff or whole-app All Libraries/explicit subset result. | Proven distinct guidance gap. Freeze G19A below. Existing definition, model-storage and move articles do not explain application-wide filter scope, first-library branch or empty-tuple All semantics. |
| LibraryDestinationDialog | Active DatasetPage named-library move entry returns destination/naming, then _begin_library_move_preview; it does not itself execute the move. | Existing inline storage/naming details and learning:library-move are reusable. Register G19B for a bounded exact-entry/reuse decision; do not presume another article is needed. No destination implementation is included in G19A. |

The active filter belongs to a native Root caller which remains held; its actual
lightweight tracked dialog can be implemented and checked independently using
explicit synthetic registry/counts. This does not turn source joining into
native routing or real settings acceptance. Root, Dataset and existing move-test
files have unrelated dirty work. Source references neither transfer ownership
nor authorize invoking their normal application workflows.

G18A already covers named-definition editing; do not reopen it or conflate its
Save with filter Apply, first-folder selection or destination Review Move.
Existing first-run named-library registration defects have ONB-01/LIB-01 owners
in BUG_BACKLOG; this is contextual reading, not a second onboarding redesign.

G19A's [frozen contract](LEARNING_LIBRARY_SCOPE_CONTEXT.md) is the next executable
outcome. Preserve both result channels before adding reading: filter IDs and
choose_folder must not publish while notes or search refuse completion. No new
result protocol, automatic retry, registry store or native folder chooser is
needed. G19B remains independent of any C3A trial and needs its own narrow reuse
review before coding. Do not mutate G15's historical census or infer one article
per remaining declaration. No full-context/novice/native/package acceptance.

Product fit: users can understand the image-library view they are choosing while
reading, definition persistence and actual file transfers keep separate authority.
C3A and retained fixtures remain untouched, with no probes or Root/Reader trials.

## G19B destination reuse decision

[Source decision](LEARNING_LIBRARY_DESTINATION_CONTEXT.md) confirms that existing
inline details plus learning:library-move suffice for the instructional content.
G19B1 adds only short local control orientation,shared Help/F1 and result guards;
no duplicate article or new Learning ID is justified. Dynamic plan-specific
preview Help remains separate and unchanged. All32 records/25 contexts stay
unchanged by this planning outcome. No actual preview,move or native host runs.
