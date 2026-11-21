# FLOW-04B1R2B2QR refresh and preference evaluation

2026-10-28; source `fc9f7b58`. Bounded Evaluate result: local refresh passes for
this fixture, but foreground preference IO wait qualification fails. No runtime
code changed. Product fit: keep reviewed fact staging responsive while retaining
original image decisions, native settings recovery and honest saved-state claims.

## Reuse and scope

Reused scaled_profile/native_editor/coordinated fixtures, native 20k enrollment,
visible review/choice/Undo controls, the actual editor continuation, full
_refresh_suggestions/_refresh_related_tags/_refresh_tag_lists and the original
AppSettings save/load/history writer. Settings save is bound explicitly to a fresh
synthetic test destination. No existing user settings/profile or cache was opened.
An ordinary default fixture has settings=None; this evaluation supplies real native
settings to avoid treating its no-op persistence as evidence of responsiveness.

Two real source-component Stage/Undo cycles per theme measured the existing
methods, exact native preference read-back and unchanged image/sidecar bytes. The
editor is already prepared/shown synthetically; there is no gallery/package/native
entry acceptance. Fresh enrolled data contains 20,004 Tags, one Category, three
relationships and two exact source occurrences. No retained native host is reused.

| Maximum measured foreground call | Dark | Light |
| --- | --- | --- |
| Full suggestion refresh | 8.13 ms | 7.71 ms |
| Related refresh | 7.39 ms | 7.73 ms |
| Tag-list refresh | 20.96 ms | 26.53 ms |
| Preference persist, ordinary local IO | 26.86 ms | 9.90 ms |
| Preference persist, injected 350 ms storage delay | 360.80 ms | 362.33 ms |

The first four rows fit the frozen 250 ms component maximum in these samples.
They overlap/nest and must not be summed as an end-to-end measurement. Preferences
read back exactly and include white boots; Stage/Undo leaves original image and
sidecar bytes unchanged. Each source component test completes normal Close.
Dark: one case, 10.07s; light: one case, 8.67s. No unrelated suite was rerun.

## Failed criterion and correction boundary

Every native preference save runs on the UI thread. After the Stage/Undo cycles,
a direct call to the same production persistence helper uses an injected 350 ms
sleep before the original isolated settings save. The call takes 361/362 ms;
a 10 ms Qt timer delivers zero callbacks during each call. This establishes its
synchronous IO wait, not real disk latency or a complete delayed staging journey.
The harness exits successfully because it observed the expected failing criterion;
foreground_io_wait_qualified=false is a qualification failure, not a pass.

The original helper also catches OSError/AttributeError without reporting them
(source-inspected, not fault-executed here). A correction must preserve exact
settings ownership and surface a truthful persistence outcome. Do not move a
shared mutable AppSettings wholesale to a worker or use an old full-file snapshot
that overwrites unrelated settings. Existing AppSettings native writer lock,
history/read-back and managed-settings protection remain authoritative. Inspect
its existing bounded patch/merge seams before adding any narrow owner method.

Next FLOW-04B1R2B2QPR is the bounded implementation: defer only post-detail-stage
preference publication through existing IO coordination with immutable intended
recents/favorites and native guarded publication. Preserve in-memory convenience,
exact image stage/Undo and worker/Close custody. Qualify delayed IO responsiveness,
concurrent unrelated settings preservation, read-back, failure/retry and Close/drain.
No alternate writer, new scheduler, automatic uncertain retry or global settings
refactor. Freeze owned source/hunks and settle the exact native settings seam first.
Existing full refresh need not be refactored based on these passing sparse samples.

## Visual review and remaining acceptance

Both 1920x1080 staged captures were inspected against the existing mature image
identity-repair/editor surface. Save Changes/Undo and pending status remain visible;
Review Details is accessible. Existing F1 action hierarchy/occurrence guidance and
light selected-chip black-background contrast remain visibly unresolved. Keep them
under the existing Q/F1 owner; no duplicate defect or incidental layout edit.
No new layout/copy was introduced. This is not the ordered UI journey receipt.

Dense graph/large rendered inventories, p95 or controlled storage studies, full
keyboard/scaling/owner-shutdown states and Save acceptance remain unqualified.
Observation is not atomic freshness at staging or native first-write safety. Q
stays partial; Save stays S. This evaluation warrants no deployment, version bump,
public export/push or CI claim. Codex is up_to_date 26.1023.50603/build22391; no
competing active owner was found. C3A, retained fixtures, failed startup,
Root/Reader/probes, Local Only and shared caches stayed untouched.
