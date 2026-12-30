"""Append the ASSIST-07/09 typed actions to the schema-1 assistant catalog.

Preserves the catalog's existing newline style and leaves every prior action
byte-identical in content and position.
"""
from __future__ import annotations

import json
from pathlib import Path

CATALOG = Path("tools/assistant_actions.json")


def main() -> None:
    raw = CATALOG.read_bytes()
    newline = "\r\n" if b"\r\n" in raw else "\n"
    data = json.loads(raw.decode("utf-8"))
    actions = data["components"]["collectigen.media-organizer"]["actions"]
    known = {action["id"] for action in actions}
    for guide in (Path("assist07/guide_actions.json"), Path("assist09/guide_actions.json")):
        payload = json.loads(guide.read_bytes().decode("utf-8"))
        for action in payload["actions"]:
            if action["id"] in known:
                continue
            actions.append(action)
            known.add(action["id"])
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if newline == "\r\n":
        text = text.replace("\n", "\r\n")
    CATALOG.write_bytes(text.encode("utf-8"))
    print(f"organizer actions: {len(actions)}; newline: {newline!r}")


if __name__ == "__main__":
    main()
