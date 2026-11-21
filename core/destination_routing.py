from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .character_database import CharacterDatabase
from .image_record import ImageRecord
from .tag_collection import normalize_tag
from .evidence_resolver import EvidenceResolver


RATING_VALUES = ("general", "sensitive", "questionable", "explicit")
STYLE_VALUES = ("photorealistic", "realistic", "semi-realistic")


@dataclass
class DestinationSuggestion:
    destination: Path | None
    confidence: float
    reasons: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    ambiguous: bool = False

    @property
    def ready(self) -> bool:
        return self.destination is not None and not self.missing and not self.ambiguous


def _existing_child(parent: Path, name: str) -> Path:
    if parent.is_dir():
        wanted = normalize_tag(name)
        try:
            match = next((item for item in parent.iterdir() if item.is_dir() and normalize_tag(item.name) == wanted), None)
        except OSError:
            match = None
        if match:
            return match
    return parent / name


class DestinationSuggestionEngine:
    def __init__(self, working_root: Path, characters: CharacterDatabase, profile=None) -> None:
        self.root = Path(working_root)
        self.characters = characters
        self.profile = profile

    def suggest(self, image: Path) -> DestinationSuggestion:
        if self.profile is not None:
            from .organization import OrganizationRouter
            routed=OrganizationRouter(self.root,self.characters,self.profile).suggest(image)
            return DestinationSuggestion(
                routed.destination,routed.confidence,routed.reasons,routed.missing,False
            )
        record = ImageRecord(image)
        reasons: list[str] = []
        missing: list[str] = []

        assertions = EvidenceResolver().analyze(image, self.root)
        rating_assertion = assertions["rating"]
        if rating_assertion.conflict:
            return DestinationSuggestion(None, rating_assertion.confidence, ["Rating evidence conflicts."], ["rating"], True)
        rating = rating_assertion.value or ""
        if rating:
            sources = sorted({item.source for item in rating_assertion.evidence if item.value == rating})
            reasons.append(
                f"Rating: {rating} ({rating_assertion.confidence * 100:.0f}%, {', '.join(sources)})"
            )
        else:
            missing.append("rating")

        destination = _existing_child(self.root, rating) if rating else None
        style_assertion = assertions["visual_style"]
        if destination is not None and style_assertion.value and not style_assertion.conflict:
            style = style_assertion.value
            destination = _existing_child(destination, style)
            sources = sorted({item.source for item in style_assertion.evidence if item.value == style})
            reasons.append(
                f"Visual style: {style} ({style_assertion.confidence * 100:.0f}%, {', '.join(sources)})"
            )
        elif style_assertion.conflict:
            missing.append("one unambiguous visual style")

        assigned = []
        for slot in record.annotation.characters:
            if not slot.character_id:
                continue
            character = self.characters.characters.get(slot.character_id)
            if character:
                assigned.append(character)

        if assigned and destination is not None:
            destination = _existing_child(destination, "Specific Character")
            series_ids = {
                self.characters.character_source_id("character", character.id)
                for character in assigned
                if self.characters.character_source_id("character", character.id)
            }
            if len(series_ids) == 1:
                series = self.characters.series.get(next(iter(series_ids)))
                if series:
                    destination = _existing_child(destination, series.name)
                    reasons.append(f"Confirmed series: {series.name}")
            elif len(series_ids) > 1:
                destination = _existing_child(destination, "Crossover")
                reasons.append("Assigned characters come from multiple series.")
            else:
                missing.append("character source series")

            names = [character.name for character in assigned]
            if names:
                destination = _existing_child(destination, " and ".join(names))
                reasons.append("Confirmed character(s): " + ", ".join(names))

        evidence_confidence = rating_assertion.confidence
        if style_assertion.value:
            evidence_confidence = min(evidence_confidence, style_assertion.confidence)
        confidence = evidence_confidence if destination else 0.25
        return DestinationSuggestion(destination, confidence, reasons, missing, style_assertion.conflict)
