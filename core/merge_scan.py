from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from .image_record import ImageRecord
from .merge_review import find_suggestions
from .review_queue import ReviewTaskDatabase
from .tag_database import TagDatabase


@dataclass(frozen=True)
class MergeScanResult:
    scanned: int = 0
    created: int = 0
    matched: int = 0
    errors: int = 0


class MergeReviewScanService:
    """Count legacy projection matches without queuing Image Knowledge cleanup."""

    def __init__(self, knowledge: TagDatabase, reviews: ReviewTaskDatabase) -> None:
        self.knowledge = knowledge
        self.reviews = reviews

    def scan(
        self,
        images: Iterable[str | Path],
        *,
        progress: Callable[[int, int, str], None] | None = None,
        checkpoint_size: int = 500,
    ) -> MergeScanResult:
        paths = [Path(value) for value in images]
        rules = [rule for rule in self.knowledge.merge_rules.values() if rule.enabled]
        known_tags=[record.display for record in self.knowledge.tags.values()]
        for rule in rules:
            known_tags.extend([*rule.source_tags,rule.target_tag])
        scanned = matched = errors = 0
        for index, image in enumerate(paths, start=1):
            try:
                record = ImageRecord(image,known_tags=known_tags)
                matched += len(find_suggestions(record, rules))
                scanned += 1
            except Exception:
                errors += 1
            if progress:
                progress(index, len(paths), image.name)
        return MergeScanResult(scanned=scanned, created=0, matched=matched, errors=errors)
