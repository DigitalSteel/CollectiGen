"""Provider-independent vision interface for ASSIST-05.

The default provider is source-synthetic and needs no server: it classifies the
decoded visible pixels of a synthetic PNG against deterministic prototypes.
vLLM and LM Studio adapters implement the same interface and are registered as
interchangeable, but are deliberately NOT a prerequisite for this slice.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

from . import fixture


class ProviderNotQualified(RuntimeError):
    """Raised when a provider that needs an external server is selected here."""


@dataclass(frozen=True)
class Judgment:
    abstain: bool
    concept: str | None
    tag: str | None
    description: str | None
    confidence: float
    reason: str
    features: dict
    evidence: dict


def _features(grid: list[list[tuple[int, int, int]]]) -> dict:
    flat = [px for row in grid for px in row]
    nonwhite = [px for px in flat if px != fixture.WHITE]
    colours: dict[tuple[int, int, int], int] = {}
    for px in nonwhite:
        colours[px] = colours.get(px, 0) + 1
    dominant = max(colours, key=colours.get) if colours else None
    coords = [(x, y) for y, row in enumerate(grid) for x, px in enumerate(row) if px != fixture.WHITE]
    if coords:
        xs = [x for x, _ in coords]
        ys = [y for _, y in coords]
        bbox = [min(xs), min(ys), max(xs), max(ys)]
        fill = round(len(coords) / (len(grid) * len(grid[0])), 3)
    else:
        bbox, fill = None, 0.0
    return {
        "grid_size": [len(grid[0]), len(grid)],
        "distinct_colours": len(colours),
        "dominant_colour": list(dominant) if dominant else None,
        "dominant_colour_share": round(max(colours.values()) / len(nonwhite), 3) if nonwhite else 0.0,
        "nonwhite_bbox": bbox,
        "nonwhite_fill_ratio": fill,
    }


@runtime_checkable
class VisionProvider(Protocol):
    name: str
    model: str
    server: str | None

    def judge(self, image_path: Path) -> Judgment: ...


class SourceSyntheticPixelProvider:
    """Qualified in this slice. Reads real pixels; no model server involved."""

    name = "source-synthetic-pixel-prototype"
    model = "pixel-prototype-v1"
    server = None

    def judge(self, image_path: Path) -> Judgment:
        raw = Path(image_path).read_bytes()
        grid = fixture.decode_png(raw)
        features = _features(grid)
        matches = [name for name, concept in fixture.CONCEPTS.items()
                   if grid == fixture.concept_grid(name)]
        evidence = {
            "image_sha256": fixture.sha256(raw),
            "decoded_pixels_sha256": fixture.sha256(
                fixture.canonical([[list(px) for px in row] for row in grid])),
            "classification": "exact decoded-pixel prototype match",
        }
        if len(matches) == 1:
            concept = matches[0]
            knowledge = fixture.CONCEPTS[concept]
            return Judgment(
                abstain=False, concept=concept, tag=knowledge["tag"],
                description=knowledge["description"], confidence=1.0,
                reason="Decoded pixels match exactly one synthetic visible prototype.",
                features=features, evidence=evidence,
            )
        return Judgment(
            abstain=True, concept=None, tag=None, description=None, confidence=0.0,
            reason=("Ambiguous identity: decoded pixels match no known visible prototype "
                    "and carry no dominant colour or stable shape; abstain rather than guess."),
            features=features, evidence=evidence,
        )


class _ServerBackedProvider:
    """Common adapter shape for interchangeable external providers."""

    def __init__(self, server: str, model: str) -> None:
        self.server = server
        self.model = model

    def judge(self, image_path: Path) -> Judgment:
        raise ProviderNotQualified(
            f"{self.name}/{self.model} needs a qualified server at {self.server}. "
            "ASSIST-03 server selection is deliberately not a prerequisite for this "
            "slice; use the source-synthetic provider or qualify this adapter first."
        )


class VLLMProvider(_ServerBackedProvider):
    name = "vllm"


class LMStudioProvider(_ServerBackedProvider):
    name = "lm-studio"


# Interchangeable by interface; only the source-synthetic provider is qualified here.
PROVIDERS: dict[str, type] = {
    "source-synthetic": SourceSyntheticPixelProvider,
    "vllm": VLLMProvider,
    "lm-studio": LMStudioProvider,
}


def select(name: str = "source-synthetic", **kwargs):
    if name not in PROVIDERS:
        raise KeyError(f"Unknown provider: {name}")
    cls = PROVIDERS[name]
    if name == "source-synthetic":
        return cls()
    return cls(server=kwargs.get("server", "unconfigured"), model=kwargs.get("model", "unconfigured"))


def qualification_record(provider: VisionProvider, harness: str) -> dict:
    return {
        "provider": provider.name,
        "server": provider.server,
        "model": provider.model,
        "harness": harness,
        "vllm_required": False,
        "interchangeable_providers": sorted(k for k in PROVIDERS if k != "source-synthetic"),
        "note": ("No external model server or network request was used. vLLM and LM "
                 "Studio are interchangeable through VisionProvider but were not "
                 "qualified in this source-synthetic slice."),
    }
