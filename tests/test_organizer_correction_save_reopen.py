"""SUITE-07B component coverage, not an application/visible-entry probe.

Reuse the receiver's existing fake host/admission and canonical correction I/O.
Only two synthetic image files and their sidecars are touched. Fresh service,
Knowledge and journal instances prove storage reload, not a process restart.
"""
import subprocess
from types import SimpleNamespace

import pytest

from core import ImageIdentityCorrectionService, ImageRecord, OperationJournal, TagDatabase
from core.organizer_encyclopedia_handoffs import (
    AdmittedCatalog, AdmittedTag, CanonicalRenameRequest, HandoffHold,
)
from suite_core.media_organizer.contracts import ExistingContext
from suite_core.media_organizer.facade import MediaOrganizer
from suite_core.media_organizer.encyclopedia_handoff_entry import OrganizerEncyclopediaHandoffReceiver
from suite_core.tests.test_organizer_encyclopedia_handoffs import Host


@pytest.fixture
def handoff(tmp_path, monkeypatch):
    def no_process(*args, **kwargs):
        pytest.fail("Component coverage must not launch an application or probe")
    monkeypatch.setattr(subprocess, "Popen", no_process)
    knowledge = TagDatabase(tmp_path / "tags.json")
    tag = knowledge.add_known_tag("bright blue eyes", category="appearance_body")
    tag.aliases = ["azure eyes"]
    knowledge._rebuild_lookup()
    knowledge.save()
    images = []
    for name, values, identities in (
        ("matching.png", ["azure eyes"], {"azure eyes": tag.id}),
        ("unrelated.png", ["unrelated fact"], {}),
    ):
        image = tmp_path / name
        image.write_bytes(b"synthetic image bytes")
        image.with_suffix(".txt").write_bytes(b"unchanged external caption")
        record = ImageRecord(image)
        record.annotation.sdxl_tags = values
        record.annotation.tag_identities = identities
        record.annotation.source = {"raw_metadata": {"prompt": "azure eyes, exact evidence"}}
        record.annotation.extra_fields["future_field"] = {"keep": [7, "unknown"]}
        record.modified = True
        record.save_sidecar(force=True)
        images.append(image)
    host = Host()
    host.state.knowledge = knowledge
    host.organizer = MediaOrganizer(ExistingContext(host.settings, host.state), host)
    host.catalog = AdmittedCatalog(knowledge, "catalog-a", "r2",
                                  (AdmittedTag(tag.id, tag.display, tuple(tag.aliases)),))
    host.receiver = OrganizerEncyclopediaHandoffReceiver(host, read_admitted_catalog=host.reader)
    request = CanonicalRenameRequest("saved-correction-1", "catalog-a", "r1", "r2",
                                    tag.id, "azure eyes", tag.display)
    protected = [knowledge.path, *images, *(p.with_suffix(".txt") for p in images),
                 images[1].with_suffix(".tags.json")]
    return SimpleNamespace(root=tmp_path, knowledge=knowledge, tag=tag, host=host,
                           request=request, images=tuple(images),
                           protected={p: p.read_bytes() for p in protected})


def service(fixture, knowledge=None):
    return ImageIdentityCorrectionService(
        knowledge or fixture.knowledge,
        OperationJournal(fixture.root / "operations.jsonl"),
        fixture.root / "correction-checkpoint.json",
    )


def accepted_preview(fixture):
    matching = fixture.images[0].with_suffix(".tags.json")
    before = matching.read_bytes()
    assert fixture.host.receiver.receive(fixture.request)
    assert fixture.host.ready() == [True]
    function, scope = fixture.host.calls[-1]
    assert function == "dataset.image_facts.update_matching"
    assert scope["stable_ids"] == (fixture.tag.id,)
    assert scope["source_names"] == ("azure eyes",)
    assert matching.read_bytes() == before
    assert not (fixture.root / "operations.jsonl").exists()
    correction = service(fixture)
    preview = correction.preview(fixture.images, target_ids=scope["stable_ids"],
                                 source_names=scope["source_names"])
    assert preview.will_change == 1
    return correction, preview


def assert_protected(fixture):
    assert all(p.read_bytes() == data for p, data in fixture.protected.items())


def test_received_scope_saves_exact_correction_and_reloads_fresh_authority(handoff):
    correction, preview = accepted_preview(handoff)
    before = ImageRecord(handoff.images[0]).annotation.to_dict()
    result = correction.apply(preview, selected_images=(handoff.images[0],))
    assert result.changed == 1 and result.stale == result.failed == 0

    # No retained service/Knowledge/ImageRecord object supplies saved completion.
    reopened_knowledge = TagDatabase(handoff.knowledge.path)
    reopened = service(handoff, reopened_knowledge)
    saved = ImageRecord(handoff.images[0]).annotation.to_dict()
    assert saved["sdxl_tags"] == [handoff.tag.display]
    assert saved["tag_identities"] == {handoff.tag.display: handoff.tag.id}
    assert saved["source"] == before["source"]
    assert saved["future_field"] == before["future_field"]
    assert reopened.latest_undoable().id == result.operation_id
    assert reopened_knowledge.tags[handoff.tag.id].display == handoff.tag.display
    assert reopened.recover_interrupted() is None
    assert_protected(handoff)

    saved_bytes = handoff.images[0].with_suffix(".tags.json").read_bytes()
    with pytest.raises(HandoffHold, match="duplicate_handoff_request"):
        handoff.host.receiver.receive(handoff.request)  # no automatic replay
    assert handoff.images[0].with_suffix(".tags.json").read_bytes() == saved_bytes


def test_declined_scoped_review_does_not_write_or_create_history(handoff):
    sidecar = handoff.images[0].with_suffix(".tags.json")
    before = sidecar.read_bytes()
    accepted_preview(handoff)  # Explicit review decline means no service.apply.
    assert sidecar.read_bytes() == before
    assert not (handoff.root / "operations.jsonl").exists()
    assert not (handoff.root / "correction-checkpoint.json").exists()
    assert_protected(handoff)


def test_queued_handoff_rechecks_catalog_before_opening_review(handoff):
    assert handoff.host.receiver.receive(handoff.request)
    handoff.host.catalog = AdmittedCatalog(handoff.knowledge, "catalog-a", "r3",
                                          handoff.host.catalog.tags)
    before = handoff.images[0].with_suffix(".tags.json").read_bytes()
    assert handoff.host.ready() == [False]
    assert handoff.host.calls == []
    assert handoff.host.receiver.last_hold_reason == "catalog_admission_held"
    assert handoff.images[0].with_suffix(".tags.json").read_bytes() == before
    assert not (handoff.root / "operations.jsonl").exists()
    assert_protected(handoff)


def test_scoped_save_refuses_later_image_correction(handoff):
    correction, preview = accepted_preview(handoff)
    newer = ImageRecord(handoff.images[0])
    newer.annotation.plain_language.append("Later reviewed correction")
    newer.modified = True
    newer.save_sidecar(force=True)
    sidecar = newer.sidecar_path
    before = sidecar.read_bytes()
    result = correction.apply(preview)
    assert result.changed == 0 and result.stale == 1
    assert sidecar.read_bytes() == before
    assert ImageRecord(handoff.images[0]).annotation.plain_language == ["Later reviewed correction"]
    assert_protected(handoff)


def test_scoped_cancel_before_save_preserves_both_images(handoff):
    correction, preview = accepted_preview(handoff)
    sidecar = handoff.images[0].with_suffix(".tags.json")
    before = sidecar.read_bytes()
    result = correction.apply(preview, should_cancel=lambda: True)
    assert result.cancelled and result.changed == 0 and result.not_processed == 1
    assert sidecar.read_bytes() == before
    assert_protected(handoff)


def test_interrupted_scoped_save_reconciles_on_fresh_service_and_restores(handoff, monkeypatch):
    correction, preview = accepted_preview(handoff)
    sidecar = handoff.images[0].with_suffix(".tags.json")
    before = sidecar.read_bytes()
    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt("synthetic post-write journal interruption")
    monkeypatch.setattr(correction.journal, "append_change", interrupted)
    with pytest.raises(KeyboardInterrupt):
        correction.apply(preview)
    assert (handoff.root / "correction-checkpoint.json").is_file()
    reopened = service(handoff, TagDatabase(handoff.knowledge.path))
    recovery = reopened.recover_interrupted()
    assert recovery is not None and recovery.applied == 1 and not recovery.conflicts
    saved = ImageRecord(handoff.images[0]).annotation
    assert saved.sdxl_tags == [handoff.tag.display]
    operation = reopened.latest_undoable()
    assert operation is not None
    restored = reopened.undo(operation.id)
    assert restored.changed == 1 and sidecar.read_bytes() == before
    assert_protected(handoff)
