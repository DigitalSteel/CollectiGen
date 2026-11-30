"""Public source inventory: every allowlisted row matches the tree bytes.

Focused, synthetic-only wrapper around the existing ``selected_public_source``
fixture. That fixture copies exactly the members named by ``public-source.json``
and asserts each member's size and sha256 against its pin, so this test runs the
same allowlist check without executing the application or any server.

It is deliberately narrow so a clean Windows runner can run it as the required
status check for the established Organizer source branch.
"""

from __future__ import annotations

import json
from pathlib import Path

from test_lmstudio_service_review_join import selected_public_source


def test_public_source_inventory_matches_allowlist(selected_public_source):
    manifest = json.loads(
        (Path(__file__).resolve().parents[1] / "public-source.json").read_bytes()
    )
    expected = set(manifest["files"])
    assert expected, "public-source.json lists no members"

    # The fixture has already verified every pinned row's size and sha256 and
    # copied exactly the allowlisted members (plus the manifest itself).
    copied = {
        path.relative_to(selected_public_source).as_posix()
        for path in selected_public_source.rglob("*")
        if path.is_file()
    }
    assert copied == expected | {"public-source.json"}
