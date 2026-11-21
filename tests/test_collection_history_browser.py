"""Configured Collection history, exact Windows membership and resumed indexing."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.collection_history_browser import CollectionHistoryBrowser, pinned_collection_members
from core.concept_groups import ConceptGroupError, ConceptGroupStore
from core.federated_dataset import LibraryImageIdentity
from core.structured_history_configuration import StructuredHistoryConfigurationService, authority_signature, stage_binding
from core.structured_history_workflow import collection_history_factory
from test_structured_history_configuration import rig as enrollment, save_enrollment


def fixture_collection(tmp_path):
    settings, path, zone, value = enrollment(tmp_path)
    save_enrollment(settings, path, value)
    configuration = StructuredHistoryConfigurationService(settings, settings_path=path)
    store = ConceptGroupStore(path.parent / "concept_groups.json", history_factory=collection_history_factory(configuration))
    image = tmp_path / "library" / "one.png"
    image.parent.mkdir()
    image.write_bytes(b"synthetic collection image")
    identity = LibraryImageIdentity("synthetic", "one.png")
    dataset = SimpleNamespace(path_for_identity=lambda selected: image if selected == identity else None,
        identity_for_path=lambda selected: identity if Path(selected) == image else None)
    row = dict(library_id=identity.library_id, relative_path=identity.relative_path,
        image_sha256=hashlib.sha256(image.read_bytes()).hexdigest())
    group = store.create("Original", "Original description", expected_revision=store.snapshot()[1])
    browser = CollectionHistoryBrowser(configuration, store, group["id"], dataset, scope_current=lambda: True)
    original = browser.page().versions[0]
    return SimpleNamespace(settings=settings, path=path, zone=zone, configuration=configuration,
        store=store, image=image, row=row, dataset=dataset, group=group, browser=browser, original=original)


def test_configured_real_factory_selected_restore_and_restart(tmp_path):
    rig = fixture_collection(tmp_path)
    rig.store.edit(rig.group["id"], "Later", "Later description", expected_revision=rig.store.snapshot()[1])
    rig.browser.page()
    preview = rig.browser.preview(rig.original, fields=("description",))
    assert not preview.plan.can_apply
    preview = rig.browser.preview(rig.original, fields=("description",), overwrite=True)
    result = rig.browser.apply(preview)
    assert result[0].status == "complete" and json.loads(result[0].group_json)["name"] == "Later"
    with pytest.raises(ConceptGroupError, match="no longer current"):
        rig.browser.apply(preview)
    reopened = ConceptGroupStore(rig.store.path, history_factory=collection_history_factory(rig.configuration))
    current = reopened.snapshot()[0]["groups"][rig.group["id"]]
    assert current["description"] == "Original description" and current["name"] == "Later"
    newest = rig.browser.page().versions[0]
    assert newest.restored_from == rig.original.version_id


def test_current_only_member_is_selectable_as_historical_absence(tmp_path):
    rig = fixture_collection(tmp_path)
    rig.store.add_members(rig.group["id"], (rig.row,), expected_revision=rig.store.snapshot()[1])
    rig.browser.page()
    page = rig.browser.member_page(rig.original)
    assert page.total == 1 and json.loads(page.rows[0].historical_json)["status"] == "absent"
    preview = rig.browser.preview(rig.original, member_keys=(page.rows[0].key,), overwrite=True)
    rig.browser.apply(preview)
    assert not rig.store.snapshot()[0]["groups"][rig.group["id"]]["members"]
    assert rig.image.read_bytes() == b"synthetic collection image"


def test_membership_guard_pins_bytes_and_ancestors_and_releases_on_error(tmp_path):
    rig = fixture_collection(tmp_path)
    with pytest.raises(RuntimeError, match="deliberate"):
        with pinned_collection_members((rig.row,), rig.dataset, scope_current=lambda: True):
            with pytest.raises(OSError):
                rig.image.write_bytes(b"replacement")
            with pytest.raises(OSError):
                rig.image.parent.rename(rig.image.parent.with_name("moved"))
            raise RuntimeError("deliberate")
    rig.image.write_bytes(b"replacement")
    with pytest.raises(ConceptGroupError, match="bytes changed"):
        with pinned_collection_members((rig.row,), rig.dataset, scope_current=lambda: True):
            pytest.fail("changed bytes must not admit")


def test_member_proof_duplicate_hash_and_changed_scope_hold(tmp_path):
    rig = fixture_collection(tmp_path)
    with pytest.raises(ConceptGroupError, match="different image bytes"):
        with pinned_collection_members((rig.row, {**rig.row, "image_sha256": "f" * 64}), rig.dataset, scope_current=lambda: True):
            pytest.fail("conflicting proof")
    with pytest.raises(ConceptGroupError, match="scope changed"):
        with pinned_collection_members((rig.row,), rig.dataset, scope_current=lambda: False):
            pytest.fail("changed scope")


def test_retained_history_reads_while_disabled_but_never_writes(tmp_path):
    rig = fixture_collection(tmp_path)
    before = deepcopy(rig.settings.structured_history_storage)
    disabled = stage_binding(rig.settings, before, rig.path, rig.zone, rig.zone / "global",
        domains=("collections",), private_local=True, enabled=False)
    rig.settings.update_structured_history_storage(disabled, expected=before,
        expected_authority=authority_signature(rig.settings, rig.path), path=rig.path)
    assert rig.configuration.resolve("collections").status == "disabled"
    assert rig.configuration.read_descriptor("collections").scope().writable_domains == ()
    assert rig.browser.page().versions
    raw = rig.store.path.read_bytes()
    comparison = rig.browser.preview(rig.original, fields=("name",), overwrite=True)
    assert not comparison.plan.can_apply
    assert "read-only" in " ".join(comparison.plan.held_reasons)
    assert json.loads(comparison.plan.rows[0].proposed_json) == "Original"
    with pytest.raises(ConceptGroupError, match="read-only"):
        rig.browser.apply(comparison)
    assert rig.store.path.read_bytes() == raw


def test_configured_factory_never_falls_back_on_changed_authority(tmp_path):
    rig = fixture_collection(tmp_path)
    rig.configuration.authorities["collections"]["collections"] = str(tmp_path / "other.json")
    raw = rig.store.path.read_bytes()
    with pytest.raises(ConceptGroupError, match="authority locations changed"):
        rig.store.edit(rig.group["id"], "Unsafe", "", expected_revision=rig.store.snapshot()[1])
    assert rig.store.path.read_bytes() == raw


def test_cached_store_preserves_bounded_replay_progress_and_rechecks_disk(tmp_path):
    rig = fixture_collection(tmp_path)
    for index in range(132):
        rig.store.edit(rig.group["id"], f"Name {index}", "", expected_revision=rig.store.snapshot()[1])
    fresh = StructuredHistoryConfigurationService(rig.settings, settings_path=rig.path)
    browser = CollectionHistoryBrowser(fresh, rig.store, rig.group["id"], rig.dataset, scope_current=lambda: True)
    assert not browser.update_index()
    assert browser.update_index()
    assert len(browser.page().versions) == 50
    descriptor = fresh.resolve("collections")
    cached = fresh.store(descriptor)
    assert fresh.store(descriptor) is cached
    payload = json.loads(rig.path.read_bytes())
    payload["structured_history_storage"] = {}
    rig.path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="unavailable or changed"):
        cached.pending()
