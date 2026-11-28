"""Bounded, on-demand decode of the retained image and the current image.

Retained bytes always come from :func:`core.image_backup.retained_image_bytes`,
which re-verifies the retained member against its receipt. Current bytes come
from :func:`core.image_backup.compare_current_image_bytes`, which requires an
explicitly admitted current file that matches the recorded source identity.
This module only turns already-verified bytes into a small preview image: it
never scans the backups root and never opens a path it was not handed.
"""

from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize, Qt
from PySide6.QtGui import QImage, QImageReader

MAX_THUMBNAIL_EDGE = 320
MAX_PREVIEW_PIXELS = 40_000_000
SUPPORTED_FORMATS = frozenset({b"png", b"jpeg", b"webp"})

# Counts real decode attempts so tests can prove opening or filtering the
# browser does not decode the whole retained root.
decode_invocations = 0


class RetainedPreviewUnavailable(ValueError):
    """A user-facing reason the retained image cannot be shown."""


def _as_bytes(value) -> bytes:
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value)
    if isinstance(value, QByteArray):
        return bytes(value.data())
    raise RetainedPreviewUnavailable("The image bytes are unavailable.")


def _decode_bounded(data, *, subject: str, max_edge: int) -> QImage:
    global decode_invocations
    decode_invocations += 1
    if not isinstance(max_edge, int) or max_edge <= 0:
        raise RetainedPreviewUnavailable("The thumbnail size limit is invalid.")
    raw = _as_bytes(data)
    if not raw:
        raise RetainedPreviewUnavailable(f"The {subject} is empty.")

    buffer = QBuffer()
    buffer.setData(QByteArray(raw))
    if not buffer.open(QIODevice.ReadOnly):
        raise RetainedPreviewUnavailable(f"The {subject} bytes could not be opened.")
    try:
        reader = QImageReader(buffer)
        reader.setDecideFormatFromContent(True)
        reader.setAutoTransform(True)
        if not reader.canRead():
            raise RetainedPreviewUnavailable(
                f"The {subject} file is not a supported single-frame image."
            )
        image_format = bytes(reader.format()).lower()
        if image_format and image_format not in SUPPORTED_FORMATS:
            raise RetainedPreviewUnavailable(
                f"The {subject} format is not supported for preview."
            )
        size = reader.size()
        if not size.isValid() or size.width() <= 0 or size.height() <= 0:
            raise RetainedPreviewUnavailable(
                f"The {subject} dimensions could not be read."
            )
        if size.width() * size.height() > MAX_PREVIEW_PIXELS:
            raise RetainedPreviewUnavailable(
                f"The {subject} is too large to preview safely."
            )
        if max(size.width(), size.height()) > max_edge:
            reader.setScaledSize(
                size.scaled(QSize(max_edge, max_edge), Qt.KeepAspectRatio)
            )
        image = reader.read()
        if image.isNull():
            reason = reader.errorString() or "it could not be decoded"
            raise RetainedPreviewUnavailable(
                f"The {subject} is unavailable: {reason}."
            )
        if max(image.width(), image.height()) > max_edge:
            image = image.scaled(
                max_edge, max_edge, Qt.KeepAspectRatio, Qt.SmoothTransformation,
            )
        return image
    finally:
        buffer.close()


def decode_retained_thumbnail(
    data,
    *,
    max_edge: int = MAX_THUMBNAIL_EDGE,
) -> QImage:
    """Decode verified retained bytes into a bounded thumbnail. Read-only."""
    return _decode_bounded(data, subject="retained image", max_edge=max_edge)


def decode_current_thumbnail(
    data,
    *,
    max_edge: int = MAX_THUMBNAIL_EDGE,
) -> QImage:
    """Decode the admitted current image into a bounded thumbnail. Read-only."""
    return _decode_bounded(data, subject="current image", max_edge=max_edge)


def comparison_verdict_text(
    *,
    identical_to_retained: bool,
    retained_image: QImage | None = None,
    current_image: QImage | None = None,
) -> str:
    """One shared caption for every read-only retained-versus-current comparison."""
    verdict = (
        "Same bytes: the current file matches this retained version."
        if identical_to_retained else
        "Different bytes: the current file differs from this retained version."
    )
    if (
        retained_image is not None and current_image is not None
        and not retained_image.isNull() and not current_image.isNull()
    ):
        verdict += (
            " The two previews look identical at thumbnail size."
            if retained_image == current_image else
            " The two previews look different."
        )
    return verdict
