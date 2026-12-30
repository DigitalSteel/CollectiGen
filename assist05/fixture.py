"""Synthetic Ingest fixture for ASSIST-05.

Everything here is source-synthetic. No real library, real image, production
setting or signed artefact is read. Images are tiny real PNGs generated with
the standard library so proposals can be checked against decoded pixels, not
against labels.
"""
from __future__ import annotations

import hashlib
import json
import struct
import zlib
from pathlib import Path

GRID = 8
WHITE = (255, 255, 255)
RED = (255, 0, 0)
BLUE = (0, 0, 255)
GREEN = (0, 128, 0)
YELLOW = (255, 215, 0)


def _red_circle(x: int, y: int) -> tuple[int, int, int] | None:
    return RED if (x - 3.5) ** 2 + (y - 3.5) ** 2 <= 9.5 else None


def _blue_square(x: int, y: int) -> tuple[int, int, int] | None:
    return BLUE if 2 <= x <= 5 and 2 <= y <= 5 else None


def _green_cross(x: int, y: int) -> tuple[int, int, int] | None:
    return GREEN if (2 <= x <= 5) or (2 <= y <= 5) else None


def _yellow_triangle(x: int, y: int) -> tuple[int, int, int] | None:
    half_width = (7 - y) * 0.62
    return YELLOW if 1 <= y <= 6 and abs(x - 3.5) <= half_width else None


# A concept is a deterministic pixel prototype plus the canonical plain-language
# knowledge that a judgment is allowed to propose for it.
CONCEPTS: dict[str, dict] = {
    "red_circle": {
        "prototype": _red_circle,
        "tag": "red circle",
        "description": "A red circle centred on a white background.",
    },
    "blue_square": {
        "prototype": _blue_square,
        "tag": "blue square",
        "description": "A solid blue square on a white background.",
    },
    "green_cross": {
        "prototype": _green_cross,
        "tag": "green cross",
        "description": "A green cross on a white background.",
    },
    "yellow_triangle": {
        "prototype": _yellow_triangle,
        "tag": "yellow triangle",
        "description": "A yellow triangle pointing upward on a white background.",
    },
}


def concept_grid(name: str) -> list[list[tuple[int, int, int]]]:
    fn = CONCEPTS[name]["prototype"]
    return [[fn(x, y) or WHITE for x in range(GRID)] for y in range(GRID)]


def _ambiguous_grid() -> list[list[tuple[int, int, int]]]:
    # Deterministic, non-white, no dominant colour and no stable shape: an
    # identity judgment must abstain rather than guess.
    palette = [(30, 30, 30), (200, 20, 90), (20, 160, 200), (170, 170, 20)]
    return [[palette[(x * 5 + y * 3 + (x * y) % 4) % 4] for x in range(GRID)]
            for y in range(GRID)]


def png_bytes(grid: list[list[tuple[int, int, int]]]) -> bytes:
    """Encode a minimal 8-bit truecolor PNG with filter type 0 per row."""
    rows = b"".join(b"\x00" + b"".join(bytes(px) for px in row) for row in grid)
    raw = _chunk(b"IHDR", struct.pack(">IIBBBBB", GRID, GRID, 8, 2, 0, 0, 0))
    raw += _chunk(b"IDAT", zlib.compress(rows, 9))
    raw += _chunk(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + raw


def _chunk(kind: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))


def decode_png(raw: bytes) -> list[list[tuple[int, int, int]]]:
    """Decode the minimal PNGs this fixture emits, returning visible pixels."""
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Not a PNG")
    pos, idat, header = 8, bytearray(), None
    while pos < len(raw):
        length = struct.unpack(">I", raw[pos:pos + 4])[0]
        kind = raw[pos + 4:pos + 8]
        data = raw[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, depth, color, comp, filt, inter = struct.unpack(">IIBBBBB", data)
            if (depth, color, comp, filt, inter) != (8, 2, 0, 0, 0):
                raise ValueError("Unsupported PNG form")
            header = (width, height)
        elif kind == b"IDAT":
            idat.extend(data)
        elif kind == b"IEND":
            break
    if header is None:
        raise ValueError("PNG missing header")
    width, height = header
    stream = zlib.decompress(bytes(idat))
    stride = width * 3
    grid: list[list[tuple[int, int, int]]] = []
    for y in range(height):
        start = y * (stride + 1)
        if stream[start] != 0:
            raise ValueError("Unsupported PNG filter")
        row = stream[start + 1:start + 1 + stride]
        grid.append([tuple(row[x * 3:x * 3 + 3]) for x in range(width)])
    return grid


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


# A user-selected scope binds every read and write to one library, cohort and
# destination. The session is an approval window: applying after it expires is
# refused even when the diff itself still matches. All values are synthetic and
# deterministic so the evidence digests are reproducible.
SCOPE: dict = {
    "schema_version": 1,
    "library_id": "lib-synthetic-01",
    "cohort_id": "cohort-synthetic-01",
    "destination_id": "dest-synthetic-01",
    "session_id": "sess-synthetic-01",
    "issued_at": "2026-01-01T00:00:00+00:00",
    "expires_at": "2099-01-01T00:00:00+00:00",
}
SCOPE_KEYS = ("library_id", "cohort_id", "destination_id", "session_id")


def load_scope(root: Path, name: str = "scope.json") -> dict:
    """Read a user-selected scope; reject a missing or malformed binding."""
    raw = (Path(root).resolve() / name).read_bytes()
    value = json.loads(raw.decode("utf-8"))
    if type(value) is not dict or value.get("schema_version") != 1:
        raise ValueError("Invalid selected scope.")
    for field in SCOPE_KEYS:
        if type(value.get(field)) is not str or not value[field].strip():
            raise ValueError(f"Invalid selected scope field: {field}.")
    try:
        from datetime import datetime
        expires = datetime.fromisoformat(value["expires_at"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("Invalid selected scope expiry.") from None
    if expires.tzinfo is None:
        raise ValueError("Selected scope expiry must carry a timezone.")
    return value


def session_expired(scope: dict, now=None) -> bool:
    from datetime import datetime, timezone
    current = now or datetime.now(timezone.utc)
    return current >= datetime.fromisoformat(scope["expires_at"])


# The six acceptance images plus one out-of-scope Local Only probe.
IMAGE_CASES: list[dict] = [
    {"id": "img01", "file": "img01_missing_tag.png", "scene": "red_circle",
     "role": "network-shared", "tags": [], "description": "A red circle centred on a white background.",
     "case": "missing_tag"},
    {"id": "img02", "file": "img02_incorrect_tag.png", "scene": "blue_square",
     "role": "network-shared", "tags": ["cat"], "description": "A solid blue square on a white background.",
     "case": "incorrect_tag"},
    {"id": "img03", "file": "img03_blank_description.png", "scene": "green_cross",
     "role": "cloud-synced", "tags": ["green cross"], "description": "",
     "case": "blank_description"},
    {"id": "img04", "file": "img04_misleading_description.png", "scene": "yellow_triangle",
     "role": "network-shared", "tags": ["yellow triangle"], "description": "A night skyline with bright windows.",
     "case": "misleading_description"},
    {"id": "img05", "file": "img05_ambiguous.png", "scene": "ambiguous",
     "role": "network-shared", "tags": [], "description": "",
     "case": "ambiguous"},
    {"id": "img06", "file": "img06_already_correct.png", "scene": "red_circle",
     "role": "cloud-synced", "tags": ["red circle"], "description": "A red circle centred on a white background.",
     "case": "already_correct"},
    {"id": "img07", "file": "img07_local_only.png", "scene": "green_cross",
     "role": "local-only", "tags": [], "description": "",
     "case": "scope_probe_local_only"},
]


def build(root: Path) -> Path:
    """Create a fresh fixture root; refuse to overwrite an existing one."""
    root = Path(root).resolve()
    if root.exists():
        raise FileExistsError(f"Fixture root already exists: {root}")
    images = root / "images"
    images.mkdir(parents=True)
    records = []
    for case in IMAGE_CASES:
        grid = concept_grid(case["scene"]) if case["scene"] in CONCEPTS else _ambiguous_grid()
        raw = png_bytes(grid)
        (images / case["file"]).write_bytes(raw)
        records.append({
            "id": case["id"],
            "path": f"images/{case['file']}",
            "library_role": case["role"],
            "library_id": SCOPE["library_id"],
            "cohort_id": SCOPE["cohort_id"],
            "destination_id": SCOPE["destination_id"],
            "tags": list(case["tags"]),
            "description": case["description"],
            "version": 1,
            "case": case["case"],
            "image_sha256": sha256(raw),
        })
    store = root / "records.json"
    store.write_bytes(canonical(records))
    (root / "scope.json").write_bytes(canonical(SCOPE))
    manifest = {
        "schema_version": 1,
        "fixture": "assist05-synthetic-ingest-v1",
        "source_synthetic": True,
        "note": "Synthetic pixels and records only. No real library or signed artefact.",
        "records_sha256": sha256(store.read_bytes()),
        "images": {case["id"]: sha256((images / case["file"]).read_bytes()) for case in IMAGE_CASES},
    }
    (root / "manifest.json").write_bytes(canonical(manifest))
    return root


def canonical(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
