from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .dataset_scope import DatasetScope
from .folder_audit import folder_context
from .image_record import ImageRecord
from .tag_collection import normalize_tag


@dataclass
class CharacterReferenceImage:
    image: Path
    sdxl_tags: list[str]
    plain_language: list[str]
    character_ids: list[str]
    folder_character: str = ""
    folder_series: str = ""
    style_relationship: str = "unknown"
    style_source_ids: list[str] = None
    style_tags: list[str] = None
    outfit_ids: list[str] = None

    def __post_init__(self) -> None:
        self.style_source_ids = list(self.style_source_ids or [])
        self.style_tags = list(self.style_tags or [])
        self.outfit_ids = list(self.outfit_ids or [])


class CharacterReferenceIndex:
    """Searchable character-centric view rebuilt from portable image sidecars."""

    def __init__(self, dataset_root: Path, *, include_subfolders: bool = True) -> None:
        self.dataset_root = Path(dataset_root)
        self.include_subfolders = include_subfolders
        self.items: list[CharacterReferenceImage] = []

    def build(self) -> list[CharacterReferenceImage]:
        self.items = []
        for image in DatasetScope(
            self.dataset_root, include_subfolders=self.include_subfolders
        ).iter_images():
            try:
                record = ImageRecord(image)
                context = folder_context(image, self.dataset_root)
                self.items.append(
                    CharacterReferenceImage(
                        image=image,
                        sdxl_tags=list(record.annotation.sdxl_tags),
                        plain_language=list(record.annotation.plain_language),
                        character_ids=[
                            value.character_id for value in record.annotation.characters
                            if value.character_id
                        ],
                        folder_character=context.character or "",
                        folder_series=context.series or "",
                        style_relationship=record.annotation.visual_style.relationship,
                        style_source_ids=list(record.annotation.visual_style.source_series_ids),
                        style_tags=list(record.annotation.visual_style.style_tags),
                        outfit_ids=[
                            outfit_id for value in record.annotation.characters
                            for outfit_id in value.outfit_ids
                        ],
                    )
                )
            except Exception:
                continue
        return self.items

    def search(
        self,
        *,
        character_id: str = "",
        character_name: str = "",
        series_name: str = "",
        style_relationship: str = "",
        style_source_id: str = "",
        outfit_id: str = "",
        required_tags: list[str] = None,
        excluded_tags: list[str] = None,
        text: str = "",
    ) -> list[CharacterReferenceImage]:
        required = {normalize_tag(value) for value in (required_tags or []) if value.strip()}
        excluded = {normalize_tag(value) for value in (excluded_tags or []) if value.strip()}
        character_key = normalize_tag(character_name)
        series_key = normalize_tag(series_name)
        text_key = text.strip().casefold()
        results = []
        for item in self.items:
            tags = {normalize_tag(value) for value in item.sdxl_tags}
            if character_id and character_id not in item.character_ids:
                if not character_key or character_key not in {
                    normalize_tag(value) for value in item.folder_character.split(" and ")
                }:
                    continue
            elif character_key and not character_id and character_key not in {
                normalize_tag(value) for value in item.folder_character.split(" and ")
            }:
                continue
            if series_key and normalize_tag(item.folder_series) != series_key:
                continue
            if style_relationship and item.style_relationship != style_relationship:
                continue
            if style_source_id and style_source_id not in item.style_source_ids:
                continue
            if outfit_id and outfit_id not in item.outfit_ids:
                continue
            if required and not required.issubset(tags):
                continue
            if excluded.intersection(tags):
                continue
            if text_key:
                haystack = " ".join([
                    item.image.name, *item.sdxl_tags, *item.plain_language,
                    item.folder_character, item.folder_series, *item.style_tags,
                ]).casefold()
                if text_key not in haystack:
                    continue
            results.append(item)
        return results

    @staticmethod
    def common_tags(items: list[CharacterReferenceImage], limit: int = 50) -> list[tuple[str, int]]:
        counts: Counter[str] = Counter()
        display: dict[str, str] = {}
        for item in items:
            for tag in {normalize_tag(value): value for value in item.sdxl_tags}.values():
                key = normalize_tag(tag)
                counts[key] += 1
                display.setdefault(key, tag)
        return [(display[key], count) for key, count in counts.most_common(limit)]
