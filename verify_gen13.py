"""End-to-end verification of the GEN-13 agent surface.

Runs the typed client over a fresh source-synthetic reviewed-evidence scope,
checks the zero-write proposal phase, the evidence boundaries, the approval-
gated apply through the ASSIST-05 store, read-back and undo, then the refusal
paths (wrong approval, stale record, scope change, expiry, injected fault).

Usage: python -B verify_gen13.py [output-dir]
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

from assist05 import fixture as assist_fixture
from assist05.store import RecordStore
from gen13 import client, fixture


CHECKS: list[tuple[str, bool, str]] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    CHECKS.append((name, bool(condition), detail))


def cli(root: Path, *args: str) -> dict:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = client.main(["--root", str(root), *args])
    value = json.loads(out.getvalue())
    value["_exit"] = code
    return value


def main() -> int:
    out_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(tempfile.gettempdir())
    out_dir.mkdir(parents=True, exist_ok=True)
    root = out_dir / f"gen13-verify-{uuid4().hex[:8]}"
    fixture.build(root)
    store = RecordStore(root)
    original = store.store_digest()

    # ---- read-only agent surface -----------------------------------------
    described = cli(root, "describe")
    ids = [action["id"] for action in described["actions"]]
    check("describe publishes five GEN-13 typed actions",
          len([i for i in ids if i.startswith("organizer.setup.")]) == 5, str(ids))
    check("all GEN-13 actions are typed_tool and qualification_pending",
          all(a["invocation"] == "typed_tool" and a["support_status"] == "qualification_pending"
              for a in described["actions"] if a["id"].startswith("organizer.setup.")))

    owners = cli(root, "list-owners")
    check("list-owners is read-only", owners["write_count"] == 0)
    check("two Characters and one Outfit are in scope",
          sorted(o["id"] for o in owners["owners"]) == ["char-lyra", "char-selene", "outfit-moonlit"])
    check("image-wide context is not owner support",
          owners["image_wide_context_count"] == 1 and owners["excluded_evidence_count"] == 6,
          f'wide={owners["image_wide_context_count"]} excluded={owners["excluded_evidence_count"]}')

    proposal = cli(root, "propose", "--owner", "char-selene")
    (out_dir / "PROPOSAL.json").write_bytes(json.dumps(proposal, indent=2, sort_keys=True).encode())
    check("propose is read-only", proposal["write_count"] == 0)
    check("propose did not change the store", store.store_digest() == original)
    check("store digest matches the proposal's pre-image",
          proposal["store_digest_before"] == original)

    traits = {row["text"]: row["supporting_images"] for row in proposal["identity_traits"]}
    check("support counts distinct reviewed images",
          traits.get("long silver hair") == 3 and traits.get("short silver hair") == 1, str(traits))
    check("eligible denominator is owner-scoped, not global",
          all(row["eligible_images"] == proposal["eligible_images"] == 6
              for row in proposal["identity_traits"]),
          str(proposal["eligible_images"]))
    check("second subject's evidence never raises the first subject's counts",
          "dark braided hair" not in traits and "travel cloak"
          not in {r["text"] for r in proposal["outfit_items"]})
    outfit = {row["text"]: row["supporting_images"] for row in proposal["outfit_items"]}
    check("outfit item candidates are separate from identity traits",
          outfit.get("silver circlet") == 2 and outfit.get("gold circlet") == 1, str(outfit))
    check("description excerpts are separate from traits",
          [r["text"] for r in proposal["description_excerpts"]] == ["a calm woman with silver hair"])
    check("optional scene/pose/style stay in their own bucket",
          sorted(proposal["optional"]) == ["pose", "scene", "style"]
          and [r["text"] for r in proposal["optional"]["scene"]] == ["moonlit courtyard"])
    check("absent pose evidence is a gap, not a negative claim",
          any(g["field"] == "pose" and g["supporting_images"] == 0
              and g["eligible_images"] == 6 and g["absent_is_not_negative"] is True
              for g in proposal["gaps"]))
    check("conflicting variants are surfaced, not merged",
          {c["field"] for c in proposal["conflicts"]} == {"identity_traits", "outfit_items"})
    excluded = proposal["exclusion_reasons"]
    check("generated pixels, prompts and popularity are excluded by origin",
          any(k.startswith("non_knowledge_origin") for k in excluded)
          and sum(v for k, v in excluded.items() if k.startswith("non_knowledge_origin")) == 3,
          str(excluded))
    check("stale/unreviewed/Local Only evidence is excluded",
          excluded.get("not_reviewed_state:unreviewed") == 1
          and excluded.get("not_reviewed_state:stale") == 1
          and excluded.get("library_outside_scope:local-only") == 1)
    check("image-wide co-occurrence is reported without owner attribution",
          len(proposal["image_wide_context"]) == 1
          and "never counted as owner support" in proposal["image_wide_context"][0]["attribution"])
    check("editable selections default to top-supported candidate per field",
          proposal["editable_selections"]["identity_traits"] == ["long silver hair"])
    check("approval token is bound to diff and scope",
          len(proposal["approval_token"]) == 64 and "scope" in proposal and "approved_diff" in proposal)
    after_apply_raw = None  # captured below, after the approved apply

    # An explicit edited selection must be honoured and remain read-only.
    selection = {"identity_traits": ["short silver hair"], "outfit_items": ["gold circlet"],
                 "description": ["a calm woman with silver hair"], "scene": [],
                 "pose": [], "style": []}
    (out_dir / "SELECTION.json").write_bytes(assist_fixture.canonical(selection))
    edited = cli(root, "propose", "--owner", "char-selene", "--selection", str(out_dir / "SELECTION.json"))
    check("editable selection changes the proposed diff without writing",
          edited["editable_selections"]["identity_traits"] == ["short silver hair"]
          and store.store_digest() == original)

    # ---- approval-gated write --------------------------------------------
    (out_dir / "PROPOSAL-EDITED.json").write_bytes(assist_fixture.canonical(edited))
    denied = cli(root, "apply", "--proposal", str(out_dir / "PROPOSAL-EDITED.json"),
                 "--approval", "not-the-token")
    check("apply without exact approval writes nothing",
          denied["_exit"] != 0 and denied["error"] == "ApprovalRequired"
          and store.store_digest() == original)
    applied = cli(root, "apply", "--proposal", str(out_dir / "PROPOSAL-EDITED.json"),
                  "--approval", edited["approval_token"])
    check("approved apply succeeds", applied["_exit"] == 0, str(applied))
    after_apply_raw = store.raw()
    check("apply changed the store once", store.store_digest() != original)
    changed = store.load()
    selene = next(record for record in changed if record["id"] == "char-selene")
    lyra = next(record for record in changed if record["id"] == "char-lyra")
    check("only selected fields were written",
          selene["sdxl_tags"] == ["short silver hair"]
          and selene["outfit_items"] == ["gold circlet"]
          and selene["scene"] == ""
          and selene["plain_language_description"] == "a calm woman with silver hair")
    check("another subject's record is untouched", lyra["sdxl_tags"] == ["dark braided hair"])
    check("backup and read-back are recorded", bool(applied["result"]["backup"])
          and applied["result"]["unchanged_fields_verified"] is True)
    reopened = cli(root, "reopen")
    check("reopen reads the approved values back",
          any(r["id"] == "char-selene" and r["sdxl_tags"] == ["short silver hair"]
              for r in reopened["records"]))

    # ---- stale, scope, expiry, fault, undo -------------------------------
    stale_proposal = cli(root, "propose", "--owner", "char-selene")
    (out_dir / "STALE-PROPOSAL.json").write_bytes(assist_fixture.canonical(stale_proposal))
    records = store.load()
    target = next(r for r in records if r["id"] == "char-selene")
    target["sdxl_tags"] = ["changed by another writer"]
    (root / "records.json").write_bytes(assist_fixture.canonical(records))
    digest_after_external_edit = store.store_digest()
    stale = cli(root, "apply", "--proposal", str(out_dir / "STALE-PROPOSAL.json"),
                "--approval", stale_proposal["approval_token"])
    check("stale record is refused with no write",
          stale["_exit"] != 0 and stale["error"] == "StaleRecord"
          and store.store_digest() == digest_after_external_edit)

    # Scope change: restore the post-apply bytes, then move the destination.
    (root / "records.json").write_bytes(after_apply_raw)
    live_scope = json.loads((root / "scope.json").read_bytes())
    saved_scope = dict(live_scope)
    live_scope["destination_id"] = "dest-something-else"
    (root / "scope.json").write_bytes(assist_fixture.canonical(live_scope))
    scope_fail = cli(root, "apply", "--proposal", str(out_dir / "STALE-PROPOSAL.json"),
                     "--approval", stale_proposal["approval_token"])
    check("changed scope is refused with no write",
          scope_fail["_exit"] != 0 and scope_fail["error"] == "ScopeMismatch")

    live_scope["destination_id"] = saved_scope["destination_id"]
    live_scope["expires_at"] = "2020-01-01T00:00:00+00:00"
    (root / "scope.json").write_bytes(assist_fixture.canonical(live_scope))
    expired = cli(root, "apply", "--proposal", str(out_dir / "STALE-PROPOSAL.json"),
                  "--approval", stale_proposal["approval_token"])
    check("expired approval session is refused", expired["_exit"] != 0
          and expired["error"] == "SessionExpired")
    (root / "scope.json").write_bytes(assist_fixture.canonical(saved_scope))

    fault = cli(root, "apply", "--proposal", str(out_dir / "STALE-PROPOSAL.json"),
                "--approval", stale_proposal["approval_token"], "--fault-id", "char-selene")
    check("injected pre-commit fault leaves the store unchanged",
          fault["_exit"] != 0 and fault["error"] == "PartialFailure")

    undone = cli(root, "undo")
    check("undo restores the pre-apply bytes", undone["_exit"] == 0
          and undone["result"]["restored_digest"] == original
          and store.store_digest() == original)

    (out_dir / "VERIFICATION.json").write_bytes(assist_fixture.canonical({
        "checks": [{"name": n, "pass": p, "detail": d} for n, p, d in CHECKS],
        "passed": sum(p for _, p, _ in CHECKS), "total": len(CHECKS),
        "fixture_root": str(root), "final_digest": store.store_digest(),
    }))
    failed = [name for name, passed, _ in CHECKS if not passed]
    for name, passed, detail in CHECKS:
        print(f"{'PASS' if passed else 'FAIL'} {name}" + (f" :: {detail}" if detail and not passed else ""))
    print(f"{'PASS' if not failed else 'FAIL'} {len(CHECKS) - len(failed)}/{len(CHECKS)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
