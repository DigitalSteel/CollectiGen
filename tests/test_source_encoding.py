from __future__ import annotations

from pathlib import Path
import hashlib
import re


ROOT = Path(__file__).resolve().parents[1]
SCAN_ROOTS = (
    ROOT / "core",
    ROOT / "qt_app",
    ROOT / "tools",
    ROOT / "docs",
    ROOT / "tests",
)
ROOT_FILES = tuple(
    path
    for path in ROOT.iterdir()
    if path.is_file() and path.suffix.casefold() in {
        ".py",
        ".md",
        ".json",
        ".toml",
        ".yaml",
        ".yml",
        ".ps1",
        ".bat",
    }
)
SCANNED_SUFFIXES = {
    ".py",
    ".md",
    ".json",
    ".toml",
    ".yaml",
    ".yml",
    ".ps1",
    ".bat",
}
MOJIBAKE_MARKERS = tuple(
    "".join(chr(codepoint) for codepoint in codepoints)
    for codepoints in (
        (0x00E2, 0x20AC, 0x00A6),
        (0x00E2, 0x20AC, 0x00A2),
        (0x00E2, 0x2020, 0x2019),
        (0x00E2, 0x20AC, 0x201D),
        (0x00E2, 0x20AC, 0x2122),
    )
)
MOJIBAKE_PATTERNS = tuple(
    re.compile(chr(codepoint) + r"[\u0080-\u00bf]")
    for codepoint in (0x00C3, 0x00C2)
)
REPLACEMENT_CHARACTER = chr(0xFFFD)
ALLOWLIST: dict[str, frozenset[str]] = {}
# Byte-level tokenizer keys deliberately encode UTF-8 bytes as visible characters.
# Preserve these exact upstream assets; changed bytes must fail, not gain a broad
# text-scan exemption. Pins match training_distribution_assets.json, revision
# 462165984030d82259a11f4367a4eed129e94a7b of the official SDXL base repository.
PINNED_BYTE_VOCABULARIES = {
    f"tools/trainer-tokenizers/sdxl/{role}/vocab.json":
        "e089ad92ba36837a0d31433e555c8f45fe601ab5c221d4f607ded32d9f7a4349"
    for role in ("tokenizer", "tokenizer_2")
}


def _source_files():
    yield from ROOT_FILES
    for root in SCAN_ROOTS:
        for path in root.rglob("*"):
            if path.is_file() and path.suffix.casefold() in SCANNED_SUFFIXES:
                yield path


def test_repository_sources_do_not_contain_known_mojibake():
    assert all(
        relative.startswith("tests/") for relative in ALLOWLIST
    ), "Only deliberate malformed-input test fixtures may be allowlisted."
    failures = []
    for path in _source_files():
        relative = path.relative_to(ROOT).as_posix()
        if relative in PINNED_BYTE_VOCABULARIES:
            assert hashlib.sha256(path.read_bytes()).hexdigest() == PINNED_BYTE_VOCABULARIES[relative], (
                f"Pinned byte vocabulary changed: {relative}"
            )
            continue
        text = path.read_text(encoding="utf-8-sig")
        allowed = ALLOWLIST.get(relative, frozenset())
        for marker in (*MOJIBAKE_MARKERS, REPLACEMENT_CHARACTER):
            if marker in text and marker not in allowed:
                line = text[: text.index(marker)].count("\n") + 1
                failures.append(f"{relative}:{line}")
        for pattern in MOJIBAKE_PATTERNS:
            match = pattern.search(text)
            if match is not None and match.group(0) not in allowed:
                line = text[: match.start()].count("\n") + 1
                failures.append(f"{relative}:{line}")
    assert not failures, "Known mojibake found in: " + ", ".join(failures)
