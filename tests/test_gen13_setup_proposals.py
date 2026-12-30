"""Focused acceptance tests for the GEN-13 agent-facing setup surface."""
from __future__ import annotations

import contextlib
import io
import json

import pytest

from assist05 import fixture as assist_fixture
from assist05.store import RecordStore
from gen13 import client, fixture, proposals
from suite_core.manager.assistant_discovery import ACTION_ID
from tools.assistant_guides import load_catalog, render_guides


@pytest.fixture
def root(tmp_path):
    return fixture.build(tmp_path / "scope")


def cli(root, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = client.main(["--root", str(root), *args])
    return json.loads(out.getvalue()) | {"_exit": code}


def test_catalog_publishes_five_typed_actions():
    actions = client._actions()
    mine = [a for a in actions["actions"] if a["id"].startswith("organizer.setup.")]
    assert [a["id"] for a in mine] == [
        "organizer.setup.list_owners", "organizer.setup.propose",
        "organizer.setup.apply_approved", "organizer.setup.reopen", "organizer.setup.undo",
    ]
    assert all(a["invocation"] == "typed_tool" for a in mine)
    assert all(a["support_status"] == "qualification_pending" for a in mine)

    manifest = json.loads((client.HERE.parent / "suite_core" / "media_organizer"
                           / "MODULE_MANIFEST.json").read_bytes())
    guides = render_guides(manifest, load_catalog())
    rendered = json.loads(guides["help/assistant/actions.json"])
    readme = guides["help/assistant/README.md"]
    rendered_ids = [a["id"] for a in rendered["actions"]]
    for action in mine:
        assert action["id"] in rendered_ids
        assert ACTION_ID.fullmatch(action["id"])
        assert f'<a id="{action["id"]}"></a>' in readme
        assert f"README.md#{action['id']}" in [a["local_help"] for a in rendered["actions"]
                                                if a["id"] == action["id"]]


def test_propose_reads_back_candidates_with_zero_writes(root):
    store = RecordStore(root)
    before = store.store_digest()
    proposal = cli(root, "propose", "--owner", "char-selene")
    assert proposal["_exit"] == 0 and proposal["write_count"] == 0
    assert store.store_digest() == before
    assert proposal["owner"] == {"id": "char-selene", "record_kind": "character", "name": "Selene"}
    assert {row["text"]: row["supporting_images"] for row in proposal["identity_traits"]} == {
        "long silver hair": 3, "short silver hair": 1,
    }
    assert {row["text"]: row["supporting_images"] for row in proposal["outfit_items"]} == {
        "silver circlet": 2, "gold circlet": 1,
    }
    assert [row["text"] for row in proposal["description_excerpts"]] == [
        "a calm woman with silver hair"
    ]
    assert [row["text"] for row in proposal["optional"]["scene"]] == ["moonlit courtyard"]
    assert all(row["eligible_images"] == 6 for row in proposal["identity_traits"])


def test_multi_subject_and_conflicting_variants(root):
    selene = cli(root, "propose", "--owner", "char-selene")
    lyra = cli(root, "propose", "--owner", "char-lyra")
    selene_traits = {row["text"] for row in selene["identity_traits"]}
    lyra_traits = {row["text"] for row in lyra["identity_traits"]}
    assert selene_traits == {"long silver hair", "short silver hair"}
    assert lyra_traits == {"dark braided hair"}
    assert {c["field"] for c in selene["conflicts"]} == {"identity_traits", "outfit_items"}
    assert lyra["eligible_images"] == 2
    assert any(g["field"] == "pose" and g["supporting_images"] == 0
               and g["absent_is_not_negative"] is True for g in selene["gaps"])


def test_non_knowledge_and_image_wide_evidence_are_not_owner_support(root):
    result = cli(root, "propose", "--owner", "char-selene")
    reasons = result["exclusion_reasons"]
    assert sum(v for k, v in reasons.items() if k.startswith("non_knowledge_origin:")) == 3
    assert reasons["not_reviewed_state:unreviewed"] == 1
    assert reasons["not_reviewed_state:stale"] == 1
    assert reasons["library_outside_scope:local-only"] == 1
    assert len(result["image_wide_context"]) == 1
    assert result["image_wide_context"][0]["attribution"] == (
        "image-wide only; never counted as owner support")


def test_outfit_owner_uses_its_own_evidence(root):
    result = cli(root, "propose", "--owner", "outfit-moonlit")
    assert result["owner"]["record_kind"] == "outfit"
    assert {row["text"]: row["supporting_images"] for row in result["outfit_items"]} == {
        "moon embroidery": 2, "sun embroidery": 1,
    }
    assert result["eligible_images"] == 3


def test_apply_requires_exact_approval_and_writes_only_selected_fields(root, tmp_path):
    store = RecordStore(root)
    before = store.store_digest()
    selection = {"identity_traits": ["short silver hair"], "outfit_items": ["gold circlet"],
                 "description": ["a calm woman with silver hair"], "scene": [], "pose": [], "style": []}
    selection_file = tmp_path / "selection.json"
    selection_file.write_bytes(assist_fixture.canonical(selection))
    proposal = cli(root, "propose", "--owner", "char-selene", "--selection", str(selection_file))
    proposal_file = tmp_path / "proposal.json"
    proposal_file.write_bytes(assist_fixture.canonical(proposal))

    denied = cli(root, "apply", "--proposal", str(proposal_file), "--approval", "wrong")
    assert denied["_exit"] != 0 and denied["error"] == "ApprovalRequired"
    assert store.store_digest() == before

    applied = cli(root, "apply", "--proposal", str(proposal_file),
                  "--approval", proposal["approval_token"])
    assert applied["_exit"] == 0
    assert store.store_digest() != before
    records = {r["id"]: r for r in store.load()}
    assert records["char-selene"]["sdxl_tags"] == ["short silver hair"]
    assert records["char-selene"]["outfit_items"] == ["gold circlet"]
    assert records["char-selene"]["scene"] == ""
    assert records["char-lyra"]["sdxl_tags"] == ["dark braided hair"]
    reopened = cli(root, "reopen")
    assert any(r["id"] == "char-selene" and r["sdxl_tags"] == ["short silver hair"]
               for r in reopened["records"])
    undone = cli(root, "undo")
    assert undone["result"]["restored_digest"] == before
    assert store.store_digest() == before


@pytest.mark.parametrize("mutation,expected", [
    ("stale", "StaleRecord"),
    ("scope", "ScopeMismatch"),
    ("expired", "SessionExpired"),
])
def test_refusals_leave_store_unchanged(root, tmp_path, mutation, expected):
    store = RecordStore(root)
    proposal = cli(root, "propose", "--owner", "char-selene")
    proposal_file = tmp_path / "proposal.json"
    proposal_file.write_bytes(assist_fixture.canonical(proposal))
    if mutation == "stale":
        records = store.load()
        next(r for r in records if r["id"] == "char-selene")["sdxl_tags"] = ["external"]
        (root / "records.json").write_bytes(assist_fixture.canonical(records))
    else:
        scope = assist_fixture.load_scope(root)
        if mutation == "scope":
            scope["destination_id"] = "other"
        else:
            scope["expires_at"] = "2020-01-01T00:00:00+00:00"
        (root / "scope.json").write_bytes(assist_fixture.canonical(scope))
    before = store.store_digest()
    denied = cli(root, "apply", "--proposal", str(proposal_file),
                 "--approval", proposal["approval_token"])
    assert denied["_exit"] != 0 and denied["error"] == expected
    assert store.store_digest() == before


def test_injected_fault_is_all_or_nothing(root, tmp_path):
    store = RecordStore(root)
    before = store.store_digest()
    proposal = cli(root, "propose", "--owner", "char-selene")
    proposal_file = tmp_path / "proposal.json"
    proposal_file.write_bytes(assist_fixture.canonical(proposal))
    fault = cli(root, "apply", "--proposal", str(proposal_file),
                "--approval", proposal["approval_token"], "--fault-id", "char-selene")
    assert fault["_exit"] != 0 and fault["error"] == "PartialFailure"
    assert store.store_digest() == before
