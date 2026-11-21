# LRN-01A — Existing offline index evaluation

Parent: [LRN-01](ROADMAP.md). PLAN-01 selection, frozen 2026-10-29 UTC.
Phase: Evaluate. Owner: current roadmap chat; documentation/evaluation only.

## Frozen outcome and checks

Reconcile the existing `core/learning_topic_search.py` and
`core/learning_help_catalog.py` before adding another instructional store.
The stock path is Python SQLite FTS5, immutable supplied topics and disposable
in-memory indexes; Help adapts supplied text without reading files or inventing
review provenance. No custom search engine or new application code is needed.

Pass this child only if the existing focused core tests pass and a synthetic
40,000-topic corpus builds and searches offline, repeats deterministic results,
retains exact topic evidence, refuses a 40,001-topic replacement while retaining
the old index, and rebuilds a deliberately damaged disposable index from the
same supplied content. Record timings as observations, not a responsiveness SLA.
Record exact tested source/test/script identities. Failure remains evidence;
fixes require an appropriately scoped implementation child.

Only this document and isolated roadmap hunks are owned. Synthetic checks use
the project interpreter; no root, Reader, Qt screen, retained fixture, installed
corpus, live library, shared cache or Local Only access. Application source and
existing untracked tests are inspected/tested but are not adopted or committed.

## Parent reconciliation and dependencies

Existing core owners cover deterministic literal search, synonyms, filters,
immutable evidence, revision/date qualifications, cancellation, bounded input,
replacement recovery and single-thread lifecycle. Existing tests include a
10,000-topic observation. Help's separate adapter explicitly marks date and
author/reviewer/license as unrecorded; content hashes are not approval.

Unfinished parent criteria remain: reviewed versioned instructional coverage,
exact contextual routes across all relevant states, cross-links,
bookmarks/history, safe Learning Pack updates preserving notes/trusted content,
accessible reading, visible stale/conflicting applicability, and connected
no-network UI/package acceptance. These do not become passed from core tests.
MOD-02 supplies applicable structured recipe evidence when explanations need it;
it does not block this synthetic index evaluation. The older C14 scheduling
preference is not a technical dependency on all main workflows. C3A remains
blocked with its fixtures and no-probe/Root/Reader boundary unchanged.

Product fit: reuse offline instructional search to help users find recovery and
workflow guidance while preserving content provenance, user notes and separate
Image/System Knowledge authority. This evaluation publishes no content or build.

## Results

Completed at source/component level on 2026-10-29 UTC against checkout
`fef27741` plus the exact uncommitted input identities below. The existing core
owners are untracked source in this shared checkout, not a published artifact.

- `python -m pytest -q tests/test_learning_topic_search.py tests/test_learning_help_catalog.py`
  using the project interpreter: **27 passed in 1.09 s**. The retained run also
  wrote JUnit XML; its one `record_property`/xunit2 warning affects report
  properties, not test assertions. No failure was retried or concealed.
- The frozen synthetic `evaluate.py`: **passed** all capacity, exact-evidence,
  Unicode/filter, deterministic-repeat, oversized-replacement preservation and
  damaged-index rebuild assertions with Python socket/DNS entry points denied.
- 40,000-topic build: **0.630 s**; common-term query: **0.084 s**;
  full rebuild: **0.638 s**. One local synthetic observation, not a UI latency,
  production corpus, memory ceiling or packaging guarantee.

Evidence: `.tmp/lrn01a-index-evaluation/` contains the script, `results.json`,
`scale.log`, `core-tests.log` and `core-tests.xml`. SHA-256 input identities:

| Input | SHA-256 |
| --- | --- |
| `core/learning_topic_search.py` | `76dcdf4fd6666ede923569e968b7ec388688ac6f93f59d5608eb4ff4fd8ba9a6` |
| `core/learning_help_catalog.py` | `4760a89115a20d735c209717e0df3281f52dcdadd57b0b5491e504ac4f941448` |
| `tests/test_learning_topic_search.py` | `a55a3b33ecc4a6cff21df2947b9f9e189dc5e200772112be95cfeba7818b3f0d` |
| `tests/test_learning_help_catalog.py` | `98733b057184b115f89eee5f30da60929df82a7c4c8364a14dd71c5ae0e90d09` |
| `.tmp/lrn01a-index-evaluation/evaluate.py` | `514aa469262d518fd06a2fea9ba08cec704f18084bbb7ffbdbb3f18b6ee11e7d` |

Self-review: no new engine, orchestration, content authority or source patch was
needed. Existing cancellation/invalid-input/lifecycle and revision/date checks
passed alongside the new scale experiment. This closes only LRN-01A; visible
metadata qualification, contextual navigation, packaged/offline acceptance and
all other parent criteria above remain open. No native/Qt/human acceptance is
inferred. The Codex app check reported 26.1023.51421/build22530 up to date;
read-only chat status showed this roadmap chat active and no second active
CollectiGen chat in the returned list. The shared index was initially empty.

No deployment, export, version increment or public CI is applicable to this
source-only evaluation; it creates no runnable checkpoint. Broader source/export
ownership remains unresolved. No application code or existing test is committed.

## Next narrow action

After evaluation, reconcile the existing Help reader's visible handling of
unrecorded provenance against LRN-01 before selecting a separate UI child.
Do not duplicate the index, start pack imports or claim parent completion.
