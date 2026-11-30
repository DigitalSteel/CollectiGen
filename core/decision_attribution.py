"""Opt-in display name for one explicitly shared decision write.

A user may choose a short display name that is attached to the decisions this
computer writes into a shared record, so another reader can see who made them.
The alias is supplied by the user, stored only in this computer's local
settings, and never derived from the operating system: no account name,
hostname, machine path, private note or email address is ever read or written
here. An unset alias is the default and means the decision stays anonymous.

Nothing in this module reads or writes a file on its own. The shared record
keeps the alias only for the write that carried it; removing the alias makes
every future decision anonymous again and never rewrites older records.
"""

from __future__ import annotations

from typing import Any

DECISION_ATTRIBUTION_KEY = "decision_attribution"
DECISION_ATTRIBUTION_SCHEMA_VERSION = 1
MAX_DISPLAY_ALIAS_LENGTH = 64

# Local settings key. Settings live in the per-computer profile, never in a
# shared library folder, so the alias itself is not shared until a decision
# that carries it is written.
DISPLAY_ALIAS_SETTING_KEY = "shared_decision_display_name"


class DisplayAliasError(ValueError):
    """The supplied display alias cannot be used for attributed decisions."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def normalize_display_alias(value: object) -> str:
    """Return a clean alias, or "" for an empty one.

    Raises :class:`DisplayAliasError` for text that must never reach a shared
    record: control characters (newlines, tabs, NUL) and over-long values.
    """
    if value is None:
        return ""
    if not isinstance(value, str):
        raise DisplayAliasError(
            "not_text", "A decision display name must be text."
        )
    raw = value.strip()
    if not raw:
        return ""
    if any(ord(char) < 32 or ord(char) == 127 for char in raw):
        raise DisplayAliasError(
            "control_characters",
            "A decision display name cannot contain tabs, line breaks or control characters.",
        )
    cleaned = " ".join(raw.split())
    if not cleaned:
        return ""
    if len(cleaned) > MAX_DISPLAY_ALIAS_LENGTH:
        raise DisplayAliasError(
            "too_long",
            f"A decision display name is limited to {MAX_DISPLAY_ALIAS_LENGTH} characters.",
        )
    return cleaned


def display_alias_of(settings: object) -> str:
    """Read the local alias from an AppSettings-like object without failing."""
    if settings is None:
        return ""
    try:
        return normalize_display_alias(
            getattr(settings, DISPLAY_ALIAS_SETTING_KEY, "")
        )
    except DisplayAliasError:
        return ""


def decision_attribution_payload(alias: object) -> dict[str, Any]:
    """Build the shared attribution fragment, or ``{}`` when anonymous."""
    cleaned = normalize_display_alias(alias)
    if not cleaned:
        return {}
    return {
        "schema_version": DECISION_ATTRIBUTION_SCHEMA_VERSION,
        "display_name": cleaned,
    }


def read_decision_attribution(value: object) -> dict[str, Any]:
    """Read an attribution fragment defensively.

    Malformed or unknown content is dropped rather than raised: a record must
    always open, and an unusable fragment is treated as anonymous.
    """
    if not isinstance(value, dict):
        return {}
    display_name = value.get("display_name")
    if not isinstance(display_name, str):
        return {}
    try:
        cleaned = normalize_display_alias(display_name)
    except DisplayAliasError:
        return {}
    if not cleaned:
        return {}
    # Keep any extra sub-fields a newer writer added so an attributed record
    # survives a read/write cycle by an older build unchanged.
    payload: dict[str, Any] = {
        str(key): item for key, item in value.items() if str(key) != "display_name"
    }
    payload["display_name"] = cleaned
    return payload