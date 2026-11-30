"""Bounded, decode-free library clip listing for ordinary paged browsing.

The ordinary image library still owns still-image records. This module only
finds video clip paths in the same included library roots and reads the
existing per-clip temporal companion for duration, review state and recorded
audio evidence. It never opens or decodes media bytes and never writes a
record.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Iterable, Mapping

from .dataset_scope import DatasetScope
from .verified_transfer import VerifiedTransferEngine
from .video_asset import VideoAssetRecord

CLIP_EXTENSIONS = frozenset({".mp4"})
DEFAULT_CLIP_LIMIT = 10_000


@dataclass(frozen=True)
class LibraryClip:
    path: Path
    duration_seconds: float | None
    review_status: str
    supported: bool
    detail: str = ""
    audio_status: str = "unknown"
    source_lineage: str = "unknown"
    timeline_lineage: str = "unknown"

    @property
    def duration_label(self) -> str:
        seconds = self.duration_seconds
        if seconds is None:
            return "Duration unknown"
        total = int(round(seconds))
        hours, remainder = divmod(total, 3600)
        minutes, secs = divmod(remainder, 60)
        if hours:
            return f"{hours}:{minutes:02d}:{secs:02d}"
        return f"{minutes}:{secs:02d}"

    @property
    def audio_label(self) -> str:
        return {
            "present": "Audio present",
            "absent": "No audio",
            "unknown": "Audio unknown",
        }.get(self.audio_status, "Audio unknown")

    @property
    def review_label(self) -> str:
        return {
            "unregistered": "No temporal record",
            "unsupported": "Unsupported record",
            "invalid": "Record needs attention",
            "needs_review": "Needs review",
            "reviewed": "Reviewed",
            "rejected": "Rejected",
        }.get(self.review_status, self.review_status.replace("_", " ") or "Unknown")

    @property
    def generation_source(self) -> str:
        """Recorded generation source the lineage cue actually claims.

        ``text_to_video`` or ``image_to_video`` only when the companion carries
        an explicit recorded source and a timeline the cue can state; a derived
        clip keeps its recorded source. Everything else is ``unknown``, so
        filtering on this key returns exactly the clips whose card shows the cue.
        """
        if self.source_lineage not in ("text_to_video", "image_to_video"):
            return "unknown"
        if self.timeline_lineage not in ("original", "derivative"):
            return "unknown"
        return self.source_lineage

    @property
    def lineage_label(self) -> str:
        """Compact read-only summary of the lineage the companion recorded.

        Only a supported temporal record with an explicit recorded source
        contributes a claim. A derived clip keeps the recorded trim relation
        visible. Anything absent, partial or unreadable stays unknown.
        """
        source = {
            "text_to_video": "Text-to-video",
            "image_to_video": "Image-to-video",
        }.get(self.generation_source)
        if source is None:
            return "Lineage unknown"
        if self.timeline_lineage == "derivative":
            return f"{source} (trimmed)"
        return source


@dataclass(frozen=True)
class LibraryClipInventory:
    rows: tuple[LibraryClip, ...]
    complete: bool
    issues: tuple[str, ...] = ()

    def by_path(self) -> dict[str, LibraryClip]:
        return {str(row.path): row for row in self.rows}


def discover_library_clips(
    roots: Iterable[str | Path], *, should_cancel=None,
    limit: int = DEFAULT_CLIP_LIMIT,
) -> LibraryClipInventory:
    """Return clip rows for the included roots in stable path order.

    Bounds the number of retained rows and the directory entries visited.
    Unregistered clips stay visible with an explicit review state instead of
    being silently treated as stills.
    """
    if type(limit) is not int or not 1 <= limit <= DEFAULT_CLIP_LIMIT:
        raise ValueError("Clip listing must be between 1 and 10,000 items.")
    rows: list[LibraryClip] = []
    issues: list[str] = []
    seen: set[str] = set()
    complete = True
    visited = 0

    def cancelled() -> bool:
        return bool(should_cancel and should_cancel())

    for raw_root in roots:
        if cancelled():
            raise InterruptedError("Library clip listing was cancelled.")
        root = Path(raw_root)
        if not root.is_dir() or VerifiedTransferEngine._redirected(root):
            # A skipped library means the listing cannot claim to be complete;
            # otherwise an unavailable library looks exactly like an empty one.
            issues.append(f"{root.name or root}: library is unavailable or redirected.")
            complete = False
            continue
        try:
            ignored = {name.casefold() for name in DatasetScope(root).ignored_directory_names}
        except (OSError, ValueError):
            issues.append(f"{root.name or root}: library cannot be inspected.")
            complete = False
            continue
        pending = [root]
        while pending:
            if cancelled():
                raise InterruptedError("Library clip listing was cancelled.")
            current = pending.pop()
            try:
                with os.scandir(current) as entries:
                    for entry in entries:
                        if cancelled():
                            raise InterruptedError("Library clip listing was cancelled.")
                        visited += 1
                        if visited > limit * 10:
                            issues.append(
                                "Clip listing limit reached. Choose a narrower included library."
                            )
                            return LibraryClipInventory(tuple(rows), False, tuple(issues))
                        path = Path(entry.path)
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                if (
                                    entry.name.casefold() not in ignored
                                    and not VerifiedTransferEngine._redirected(path)
                                ):
                                    pending.append(path)
                                continue
                        except OSError:
                            continue
                        if path.suffix.casefold() not in CLIP_EXTENSIONS:
                            continue
                        key = os.path.normcase(os.path.abspath(str(path)))
                        if key in seen:
                            continue
                        seen.add(key)
                        rows.append(_clip_row(path, issues))
                        if len(rows) >= limit:
                            issues.append(
                                "Clip listing limit reached. Some clips are not shown."
                            )
                            return LibraryClipInventory(tuple(rows), False, tuple(issues))
            except OSError:
                issues.append(f"{current.name or current}: folder cannot be inspected.")
                complete = False
    rows.sort(key=lambda row: str(row.path).casefold())
    return LibraryClipInventory(tuple(rows), complete, tuple(issues))


def _clip_row(path: Path, issues: list[str]) -> LibraryClip:
    companion = path.with_name(path.name + ".video.json")
    if not companion.is_file():
        return LibraryClip(path, None, "unregistered", False,
                           "No temporal companion is recorded beside this clip.")
    try:
        record = VideoAssetRecord.read(path)
        duration = record.asset.timing.duration if record.asset is not None else None
        status = str(record.payload.get("review_status") or "unknown")
        if not record.supported:
            return LibraryClip(path, _seconds(duration), "unsupported", False,
                               "The temporal record version is not readable by this workflow.")
        source_lineage, timeline_lineage = clip_lineage(record)
        return LibraryClip(path, _seconds(duration), status, True, "",
                           clip_audio_status(record), source_lineage, timeline_lineage)
    except (OSError, UnicodeError, ValueError, KeyError, TypeError) as exc:
        issues.append(f"{companion.name}: {exc}")
        return LibraryClip(path, None, "invalid", False,
                           "The temporal companion needs attention; the clip was not read.")


def clip_lineage(record: VideoAssetRecord) -> tuple[str, str]:
    """Two recorded lineage facts from the companion already in hand.

    Returns ``(source_lineage, timeline_lineage)``. The source is
    ``text_to_video`` or ``image_to_video`` only when the companion carries
    the explicit ``generation.source_image`` record Ingest requires; a missing,
    empty or unfamiliar value stays ``unknown``. The timeline is ``derivative``
    only with a retained derivation mapping, ``original`` for a record that
    never gained one, and ``unknown`` when derivative evidence and its mapping
    disagree. No clip bytes are opened, no filename is consulted and nothing is
    written.
    """
    if not record.supported:
        return "unknown", "unknown"
    payload = record.payload
    generation = payload.get("generation")
    if not isinstance(generation, Mapping):
        return "unknown", "unknown"
    if "source_image" not in generation:
        source_lineage = "unknown"
    elif generation["source_image"] is None:
        source_lineage = "text_to_video"
    elif (
        isinstance(generation["source_image"], Mapping)
        and "original_lineage" in generation["source_image"]
    ):
        source_lineage = "image_to_video"
    else:
        # Absent, empty or unfamiliar source evidence is not a lineage claim.
        source_lineage = "unknown"
    derivatives = payload.get("temporal_derivations", [])
    if not isinstance(derivatives, (list, tuple)):
        timeline_lineage = "unknown"
    elif len(derivatives):
        timeline_lineage = "derivative"
    elif generation.get("finishing") is not None or generation.get("native_output") is not None:
        # Derivative evidence exists without its retained frame mapping.
        timeline_lineage = "unknown"
    else:
        timeline_lineage = "original"
    return source_lineage, timeline_lineage


def clip_audio_status(record: VideoAssetRecord) -> str:
    """Three-state audio evidence from the companion already in hand.

    Reads only the record's own verified temporal metadata. No clip bytes are
    probed, opened or decoded. ``absent`` needs positive silence evidence; a
    missing, unfamiliar or partial record stays ``unknown`` so absence of proof
    never reads as absence of sound. An explicit audio stream in the record
    reads ``present`` even when the planned policy says silent.
    """
    if not record.supported:
        return "unknown"
    asset = record.asset
    if asset is None:
        return "unknown"
    probe = asset.probe_provenance if isinstance(asset.probe_provenance, Mapping) else {}
    raw = asset.raw_metadata if isinstance(asset.raw_metadata, Mapping) else {}
    observed = _observed_audio(probe, raw)
    if observed is not None:
        return observed
    # The sealed decoder admits exactly one video stream and refuses any audio
    # stream, so a complete decode plus the recorded silent policy is positive
    # evidence of a silent clip. Either fact alone is not enough.
    generation = record.payload.get("generation")
    request = generation.get("request") if isinstance(generation, Mapping) else None
    policy = request.get("audio_policy") if isinstance(request, Mapping) else None
    if (isinstance(policy, str) and policy.strip().casefold() == "silent"
            and probe.get("full_decode") is True):
        return "absent"
    return "unknown"


def _observed_audio(probe: Mapping, raw: Mapping) -> str | None:
    """Read an explicit stream inventory, or None when none was recorded.

    A key that is present but unreadable returns ``unknown`` so incomplete
    evidence suppresses the silent-policy fallback instead of proving silence.
    """
    for source in (probe, raw):
        if "audio_stream_count" in source:
            count = source["audio_stream_count"]
            if type(count) is int and count >= 0:
                return "present" if count else "absent"
            return "unknown"
        if "streams" in source:
            streams = source["streams"]
            if not isinstance(streams, (list, tuple)):
                return "unknown"
            kinds = []
            for item in streams:
                kind = item.get("type", item.get("codec_type")) if isinstance(item, Mapping) else None
                if not isinstance(kind, str) or not kind.strip():
                    return "unknown"
                kinds.append(kind.strip().casefold())
            return "present" if "audio" in kinds else "absent"
        if "audio_streams" in source:
            audio_streams = source["audio_streams"]
            if not isinstance(audio_streams, (list, tuple)):
                return "unknown"
            return "present" if audio_streams else "absent"
    return None


def _seconds(value) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
