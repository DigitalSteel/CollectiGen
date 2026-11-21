#!/usr/bin/env python3
"""Report the next deterministic KM-04 Meaning & Usage review cohort."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.default_sync import load_effective_tag_defaults
from core.reviewed_tag_semantics import (
    load_reviewed_tag_semantic_audits,
    rank_reviewed_tag_semantic_candidates,
)


def _wiki_items(path: Path):
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Malformed wiki JSON on line {line_number:,}: {exc}"
                ) from exc
            if not isinstance(item, dict):
                raise ValueError(
                    f"Wiki JSON line {line_number:,} must contain one object."
                )
            yield item


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Rank effectively Uncategorized shipped Tags with placeholder notes "
            "and an exact live page in the reviewed wiki source."
        )
    )
    parser.add_argument("--wiki", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=50)
    options = parser.parse_args()
    if options.limit < 1:
        parser.error("--limit must be a positive integer")

    effective = load_effective_tag_defaults(ROOT / "data" / "defaults")
    if effective.findings:
        raise ValueError(
            "Default Tag layers have unresolved identity findings: "
            + " ".join(effective.findings[:3])
        )
    audits = load_reviewed_tag_semantic_audits(
        ROOT / "tools" / "tag-semantic-audits"
    )
    all_candidates = rank_reviewed_tag_semantic_candidates(
        effective.tags,
        audits,
        _wiki_items(options.wiki),
        limit=None,
    )
    ranked = all_candidates[: options.limit]
    payload = {
        "schema_version": 1,
        "effective_tag_count": len(effective.tags),
        "reviewed_tag_count": sum(
            len(audit.get("decisions", ())) for audit in audits
        ),
        "exact_unresolved_candidate_count": len(all_candidates),
        "limit": options.limit,
        "ranked_tags": [
            {
                "tag": candidate.tag,
                "observation_count": candidate.observation_count,
            }
            for candidate in ranked
        ],
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
