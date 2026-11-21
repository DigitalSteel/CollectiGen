from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from .folder_audit import FolderAuditAnalyzer, folder_context
from .image_record import ImageRecord
from .source_inspection import ImageEvidenceInspector
from .tag_collection import normalize_tag
from .tag_database import MergeRule, TagDatabase


@dataclass(frozen=True)
class AttentionReason:
    code: str
    message: str
    weight: int


@dataclass
class ImageAttention:
    image: Path
    reasons: list[AttentionReason] = field(default_factory=list)

    @property
    def score(self) -> int:
        return sum(reason.weight for reason in self.reasons)


class ImageAttentionService:
    """Rank images by how much useful cleanup or missing-data work they need."""

    FOLDER_WEIGHTS = {
        "missing_caption": 100,
        "unreadable_annotation": 100,
        "rating_mismatch": 35,
        "missing_character": 35,
        "missing_style": 25,
    }

    def __init__(
        self,
        dataset_root: Path,
        tag_database: TagDatabase,
        merge_rules: Iterable[MergeRule] = (),
        conflict_groups: Iterable[Iterable[str]] = (),
    ) -> None:
        self.dataset_root = Path(dataset_root)
        self.tags = tag_database
        self.folder_audit = FolderAuditAnalyzer(dataset_root, merge_rules)
        self.conflict_groups = [
            {normalize_tag(value) for value in group if str(value).strip()}
            for group in conflict_groups
        ]
        self.inspector = ImageEvidenceInspector(knowledge=tag_database)

    def analyze(self, image: Path) -> ImageAttention:
        image = Path(image)
        reasons: list[AttentionReason] = []
        seen_codes: set[str] = set()

        def add(code: str, message: str, weight: int) -> None:
            if code not in seen_codes:
                reasons.append(AttentionReason(code, message, weight))
                seen_codes.add(code)

        for issue in self.folder_audit.audit(image):
            add(issue.code, issue.message, self.FOLDER_WEIGHTS.get(issue.code, 15))
        try:
            record = ImageRecord(image)
        except Exception as exc:
            add("unreadable_annotation", f"Image data could not be read: {exc}", 100)
            return ImageAttention(image, reasons)

        if image.with_suffix(".txt").exists() and not image.with_suffix(".tags.json").exists():
            add("missing_sidecar", "No structured JSON sidecar has been created.", 20)
        structured = record.annotation.all_structured_tags()
        normalized = {normalize_tag(value) for value in structured}
        if not record.annotation.sdxl_tags and not record.annotation.uncategorized:
            add("missing_sdxl", "No SDXL tag data is recorded.", 50)
        if not record.annotation.plain_language:
            add("missing_plain_language", "No plain-language caption is recorded.", 8)

        context = folder_context(image, self.dataset_root)
        if context.character and not record.annotation.characters:
            add("unassigned_character", "The folder names a character, but no structured character slot is assigned.", 30)
        if context.style and record.annotation.visual_style.relationship == "unknown":
            add("unknown_style_relationship", "The image style has not been classified as original, modified, or cross-source.", 12)

        unknown = [value for value in structured if self.tags.find(value) is None]
        uncategorized = [
            value for value in structured
            if (known := self.tags.find(value)) is not None and known.category == "uncategorized"
        ]
        if unknown:
            add("unknown_tags", f"{len(unknown)} tag(s) are not yet known to CollectiGen.", min(30, 5 + len(unknown)))
        if uncategorized:
            add("uncategorized_tags", f"{len(uncategorized)} known tag(s) still need categories.", min(20, 3 + len(uncategorized)))

        for index, group in enumerate(self.conflict_groups):
            if len(group) >= 2 and group.issubset(normalized):
                add(f"conflict_{index}", "Conflicting tags are present: " + ", ".join(sorted(group)) + ".", 40)

        report = self.inspector.inspect(image, include_metadata=False)
        json_source = next((source for source in report.sources if source.name == "JSON sidecar"), None)
        txt_source = next((source for source in report.sources if source.name == "TXT caption"), None)
        if json_source and json_source.available and txt_source and txt_source.available:
            json_tags = {normalize_tag(value) for value in json_source.tags}
            txt_tags = {normalize_tag(value) for value in txt_source.tags}
            difference = json_tags.symmetric_difference(txt_tags)
            if difference:
                add("source_disagreement", f"TXT and JSON disagree about {len(difference)} tag(s).", min(25, 8 + len(difference)))
            if txt_source.ambiguous_fragments:
                add("ambiguous_txt_evidence",f"TXT has {len(txt_source.ambiguous_fragments)} untyped fragment(s) needing review.",25)
        return ImageAttention(image, reasons)

    def rank(
        self,
        images: Iterable[Path],
        progress: Callable[[int, int, str], None] | None = None,
    ) -> list[ImageAttention]:
        image_list = list(images)
        total = len(image_list)
        results = []
        for index, image in enumerate(image_list, start=1):
            results.append(self.analyze(image))
            if progress:
                progress(index, total, image.name)
        return sorted(
            (item for item in results if item.score > 0),
            key=lambda item: (-item.score, str(item.image).casefold()),
        )
