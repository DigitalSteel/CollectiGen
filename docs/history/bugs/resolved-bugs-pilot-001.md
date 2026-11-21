# resolved-bugs-pilot-001 documentation history

Archived 2026-08-28. Payloads below preserve their reviewed source bytes exactly; the live documents remain authoritative for current status and scope.

<a id="bug-100-history"></a>
<!-- collectigen-history:start bug:BUG-100 -->
### BUG-100 — Review Center retains obsolete unknown-tag questions

- **Reported:** 2026-08-04
- **Area:** Review Center saved queue; Tag Encyclopedia/System Knowledge
  reconciliation
- **Severity:** Medium
- **Observed:** Tags already recognized and organized in Tag Encyclopedia still
  appeared as **Unknown SDXL Tag** questions after the Review Center queue was
  loaded, making the page look disconnected from reviewed System Knowledge.
- **Expected:** Reloading the saved queue should retire only pending unknown/new
  Tag questions whose exact stored Tag value now resolves to a canonical System
  Knowledge identity or declared alias. Preserve the original evidence and a
  stable-ID resolution record; do not guess from question-title text, scan image
  sources, rewrite Image Knowledge, or dismiss genuinely unresolved values.
- **Disposition:** Fixed in the existing `REV-03` / `UX-01` queue-maintenance
  boundary. This is not a second recognition
  database or a competing review workflow.
- **Candidate correction:** `ReviewTaskDatabase` performs exact identity
  reconciliation after the queue and System Knowledge load. Review Center
  reports the number of obsolete questions cleared in its freshness line, and
  a focused regression protects canonical/alias matches while leaving unrelated
  and title-only questions pending. Final pre-manual verification passes all
  1,196 current tests through the documented fresh-process split, including the
  semantic Descriptions-tab restoration check. Bounded Related Tags and fixed
  Tag Details status captures plus the seven-page 1080p smoke pass report no
  layout issues.
- **Status:** Resolved
- **Recommended reasoning effort:** Medium, because the exact reconciliation is
  bounded but must not discard ambiguous review evidence.
- **Verification:** Focused exact/alias queue reconciliation, the complete
  1,196-test split gate, bounded supported-1080p captures, and live review.
- **Checkpoint:** Approved `v0.78.0` checkpoint.


<!-- collectigen-history:end bug:BUG-100 -->

