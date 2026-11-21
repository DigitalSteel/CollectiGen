# resolved-bugs-low-reference-002 documentation history

Archived 2026-08-28. Payloads below preserve their reviewed source bytes exactly; the live documents remain authoritative for current status and scope.

<a id="bug-131-history"></a>
<!-- collectigen-history:start bug:BUG-131 -->
### BUG-131 — Find New Knowledge reports collection questions outside current scope

- **Reported:** 2026-08-24 during the post-milestone `KM-03` collection
  workflow audit
- **Area:** Find New Knowledge summary, named-library scope, and Review Center
  routing
- **Severity:** Medium; no authority is changed, but the entry report can promise
  questions that the correctly scoped Review Center does not show.
- **Observed:** Find New Knowledge counted every pending `collection_member`
  question across all named libraries. Review Center filters those same rows by
  the current included-library scope, so the reported count could be larger or
  become zero after navigation. With no saved rows, the report also said Local
  Knowledge was current even though no fresh collection scan had run.
- **Expected:** Count saved collection questions through the same current-scope
  rule, describe zero as no saved findings waiting, and identify **Check
  Character Collections…** as the action that performs a fresh current-index
  scan.
- **Resolution:** The summary intersects every collection question's stable
  source scope with the included named-library scope, retains unknown-scope
  compatibility questions, and uses saved-queue/fresh-scan wording instead of a
  false freshness claim.
- **Roadmap ID:** `KM-03`, retaining `LIB-01` named-library scope semantics
- **Verification:** The route regression includes simultaneous in-scope and
  out-of-scope pending questions and proves the summary reports only the visible
  one; all 61 affected tests pass.
- **Status:** Resolved
- **Checkpoint:** Authorized local `KM-03` corrective milestone.


<!-- collectigen-history:end bug:BUG-131 -->

