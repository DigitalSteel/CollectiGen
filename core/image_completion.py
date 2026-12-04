from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from .batch_preparation import BatchPreparationService, ImagePreparationItem
from .image_attention import ImageAttentionService, AttentionReason
from .tag_database import TagDatabase


@dataclass
class CompletionSuggestion:
    code: str
    label: str
    confidence: float
    source: str
    safe_automatic: bool = False


@dataclass
class ImageCompletion:
    image: Path
    state: str
    score: int
    reasons: list[AttentionReason] = field(default_factory=list)
    suggestions: list[CompletionSuggestion] = field(default_factory=list)
    preparation: ImagePreparationItem | None = None

    @property
    def state_label(self) -> str:
        return {
            "ready": "Ready",
            "incomplete": "Incomplete",
            "confirmation": "Needs confirmation",
            "problem": "Problem",
        }.get(self.state,self.state.replace("_"," ").title())

    @property
    def next_action(self) -> str:
        if self.state == "problem":
            return "Inspect the recorded error."
        safe=[item.label for item in self.suggestions if item.safe_automatic]
        if safe:
            return safe[0]
        if self.suggestions:
            return self.suggestions[0].label
        return "No missing information was detected."


class SmartCompletionService:
    """Turn shared evidence and audit results into one prioritized work queue."""

    def __init__(
        self,
        dataset_root: Path,
        tag_database: TagDatabase,
        *,
        merge_rules=(),
        conflict_groups=(),
    ) -> None:
        self.attention=ImageAttentionService(
            dataset_root,tag_database,merge_rules,conflict_groups,
        )
        self.preparation=BatchPreparationService(tag_database)

    def analyze(self,image:Path) -> ImageCompletion:
        attention=self.attention.analyze(image)
        codes={reason.code for reason in attention.reasons}
        needs_source_check=bool({
            "missing_caption","missing_sidecar","missing_sdxl",
            "missing_plain_language","source_disagreement",
        } & codes)
        # Ranking must stay fast on very large libraries. Embedded metadata is
        # inspected only after the user opens or explicitly prepares an image.
        prepared=self.preparation.assess(image,include_metadata=False) if needs_source_check else None
        suggestions=[]
        if prepared:
            if prepared.can_prepare_from_txt:
                suggestions.append(CompletionSuggestion(
                    "prepare_txt","Prepare its Image Knowledge record from the existing TXT caption.",
                    1.0,"TXT caption",True,
                ))
            if prepared.metadata_can_fill_gap:
                suggestions.append(CompletionSuggestion(
                    "review_metadata","Review embedded metadata that may fill a missing field.",
                    0.78,"Image metadata",False,
                ))
            if not prepared.has_tags and not prepared.metadata_tags:
                suggestions.append(CompletionSuggestion(
                    "analyze_tags","Ask the WD tagger for possible SDXL tags.",
                    0.0,"AI analysis",False,
                ))
            if not prepared.has_prose and not prepared.metadata_prose:
                suggestions.append(CompletionSuggestion(
                    "analyze_description","Ask a caption model for a plain-language description.",
                    0.0,"AI analysis",False,
                ))
        if "unassigned_character" in codes:
            suggestions.append(CompletionSuggestion(
                "confirm_character","Confirm the character suggested by folder placement.",
                0.55,"Folder placement",False,
            ))
        if "unknown_style_relationship" in codes:
            suggestions.append(CompletionSuggestion(
                "confirm_style","Classify the image as original, modified, or cross-source style.",
                0.55,"Folder placement",False,
            ))

        if "unreadable_annotation" in codes:
            state="problem"
        elif suggestions or attention.reasons:
            state="incomplete" if any(
                code in codes for code in ("missing_caption","missing_sidecar","missing_sdxl","missing_plain_language")
            ) else "confirmation"
        else:
            state="ready"
        safe_bonus=20 if any(item.safe_automatic for item in suggestions) else 0
        return ImageCompletion(Path(image),state,attention.score+safe_bonus,attention.reasons,suggestions,prepared)

    def rank(
        self,
        images:Iterable[Path],
        progress:Callable[[int,int,str],None]|None=None,
        *,
        include_ready:bool=False,
    ) -> list[ImageCompletion]:
        paths=list(images); results=[]
        for index,image in enumerate(paths,1):
            completion=self.analyze(image)
            if include_ready or completion.state != "ready":
                results.append(completion)
            if progress:
                progress(index,len(paths),image.name)
        return sorted(results,key=lambda item:(-item.score,str(item.image).casefold()))
