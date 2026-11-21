from __future__ import annotations

from pathlib import Path

import pytest

from core import (
    AIEvidence,
    ImageRecord,
    OperationJournal,
    PreferredCaptionPreparationService,
    PreferredCaptionPreparationStaleError,
)
from core.ai_interrogation import hash_image


PREFERRED = {
    "model_id": "preferred/captioner",
    "model_revision": "preferred-revision",
    "kind": "plain_language",
    "prompt": "Describe the image.",
    "settings": {"max_new_tokens": 256},
}


def _image(tmp_path: Path, name: str = "image.png") -> Path:
    path = tmp_path / name
    path.write_bytes(b"synthetic-image")
    return path


def _evidence(
    image: Path,
    text: str,
    *,
    evidence_id: str,
    model_id: str,
    revision: str,
    decision: str = "",
    prompt: str = "Describe the image.",
    settings=None,
) -> AIEvidence:
    return AIEvidence(
        id=evidence_id,
        model_id=model_id,
        model_revision=revision,
        kind="plain_language",
        prompt=prompt,
        settings=dict(settings or {"max_new_tokens": 256}),
        image_hash=hash_image(image),
        plain_language=text,
        decisions={"plain_language": decision} if decision else {},
        raw_output={"preserved": text},
    )


def _record(image: Path, *, confirmed=(), evidence=()) -> ImageRecord:
    record = ImageRecord(image)
    record.annotation.plain_language = list(confirmed)
    record.annotation.ai_evidence = list(evidence)
    record.modified = True
    record.save_sidecar(force=True)
    return record


def _service(tmp_path: Path, *, ignored=()) -> PreferredCaptionPreparationService:
    return PreferredCaptionPreparationService(
        OperationJournal(tmp_path / "journal.jsonl"),
        lambda _record: dict(PREFERRED),
        ignored_plain_language=ignored,
    )


def test_preview_partitions_empty_upgrade_current_and_edited(tmp_path):
    empty = _image(tmp_path, "empty.png")
    preferred_empty = _evidence(
        empty,
        "A detailed preferred description.",
        evidence_id="preferred-empty",
        model_id=PREFERRED["model_id"],
        revision=PREFERRED["model_revision"],
    )
    _record(empty, evidence=(preferred_empty,))

    upgrade = _image(tmp_path, "upgrade.png")
    prior = _evidence(
        upgrade,
        "A simple prior description.",
        evidence_id="prior",
        model_id="prior/captioner",
        revision="prior-revision",
        decision="accepted",
    )
    preferred_upgrade = _evidence(
        upgrade,
        "A detailed preferred description. It has two sentences.",
        evidence_id="preferred-upgrade",
        model_id=PREFERRED["model_id"],
        revision=PREFERRED["model_revision"],
    )
    _record(
        upgrade,
        confirmed=("A simple prior description.",),
        evidence=(prior, preferred_upgrade),
    )

    current = _image(tmp_path, "current.png")
    preferred_current = _evidence(
        current,
        "Already preferred.",
        evidence_id="preferred-current",
        model_id=PREFERRED["model_id"],
        revision=PREFERRED["model_revision"],
        decision="accepted",
    )
    _record(
        current,
        confirmed=("Already preferred.",),
        evidence=(preferred_current,),
    )

    edited = _image(tmp_path, "edited.png")
    prior_edited = _evidence(
        edited,
        "Original prior description.",
        evidence_id="prior-edited",
        model_id="prior/captioner",
        revision="prior-revision",
        decision="accepted",
    )
    preferred_edited = _evidence(
        edited,
        "A newer preferred description.",
        evidence_id="preferred-edited",
        model_id=PREFERRED["model_id"],
        revision=PREFERRED["model_revision"],
    )
    _record(
        edited,
        confirmed=("Original prior description, edited by the user.",),
        evidence=(prior_edited, preferred_edited),
    )

    preview = _service(tmp_path).preview((empty, upgrade, current, edited))

    assert [item.status for item in preview.items] == [
        "fill_empty",
        "upgrade_prior",
        "already_preferred",
        "needs_review",
    ]
    assert preview.fill_empty == 1
    assert preview.upgrade_prior == 1
    assert preview.already_preferred == 1
    assert preview.needs_review == 1
    assert preview.actionable == 2


def test_preview_holds_rejected_stale_and_ambiguous_prior_results(tmp_path):
    rejected = _image(tmp_path, "rejected.png")
    rejected_evidence = _evidence(
        rejected,
        "Do not restore this.",
        evidence_id="preferred-rejected",
        model_id=PREFERRED["model_id"],
        revision=PREFERRED["model_revision"],
        decision="rejected",
    )
    _record(rejected, evidence=(rejected_evidence,))

    stale = _image(tmp_path, "stale.png")
    stale_evidence = _evidence(
        stale,
        "Old settings.",
        evidence_id="preferred-stale",
        model_id=PREFERRED["model_id"],
        revision=PREFERRED["model_revision"],
        settings={"max_new_tokens": 64},
    )
    _record(stale, evidence=(stale_evidence,))

    ambiguous = _image(tmp_path, "ambiguous.png")
    prior_one = _evidence(
        ambiguous,
        "Same prior output.",
        evidence_id="prior-one",
        model_id="prior/one",
        revision="one",
        decision="accepted",
    )
    prior_two = _evidence(
        ambiguous,
        "Same prior output.",
        evidence_id="prior-two",
        model_id="prior/two",
        revision="two",
        decision="accepted",
    )
    preferred = _evidence(
        ambiguous,
        "Preferred output.",
        evidence_id="preferred",
        model_id=PREFERRED["model_id"],
        revision=PREFERRED["model_revision"],
    )
    _record(
        ambiguous,
        confirmed=("Same prior output.",),
        evidence=(prior_one, prior_two, preferred),
    )

    preview = _service(tmp_path).preview((rejected, stale, ambiguous))

    assert [item.status for item in preview.items] == [
        "needs_review",
        "needs_review",
        "needs_review",
    ]
    assert "previously rejected" in preview.items[0].detail
    assert "Run the currently selected captioner" in preview.items[1].detail
    assert "exactly one prior" in preview.items[2].detail


def test_apply_preserves_raw_evidence_marks_provisional_and_undoes(tmp_path):
    image = _image(tmp_path)
    prior = _evidence(
        image,
        "Simple Florence description.",
        evidence_id="florence",
        model_id="florence/captioner",
        revision="florence-revision",
        decision="accepted",
    )
    preferred = _evidence(
        image,
        "Detailed JoyCaption description. A second sentence follows.",
        evidence_id="joy",
        model_id=PREFERRED["model_id"],
        revision=PREFERRED["model_revision"],
    )
    before = _record(
        image,
        confirmed=("Simple Florence description.",),
        evidence=(prior, preferred),
    ).annotation.to_dict()
    service = _service(tmp_path)
    preview = service.preview((image,))

    result = service.apply(preview)

    assert result.changed == 1
    saved = ImageRecord(image)
    assert saved.annotation.plain_language == [
        "Detailed JoyCaption description.",
        "A second sentence follows.",
    ]
    assert saved.annotation.ai_evidence[0].raw_output == {
        "preserved": "Simple Florence description."
    }
    assert saved.annotation.ai_evidence[1].raw_output == {
        "preserved": "Detailed JoyCaption description. A second sentence follows."
    }
    assert saved.annotation.ai_evidence[1].decisions["plain_language"] == "accepted"
    preparation = saved.annotation.source["preferred_caption_preparation"]
    assert preparation["state"] == "provisionally_prepared"
    assert preparation["mode"] == "upgrade_prior"
    assert preparation["prior_evidence_id"] == "florence"
    assert not image.with_suffix(".txt").exists()

    undone = service.undo(result.operation_id)

    assert undone.changed == 1
    assert ImageRecord(image).annotation.to_dict() == before


def test_apply_stale_guard_and_cancellation_leave_unprocessed_items(tmp_path):
    first = _image(tmp_path, "first.png")
    second = _image(tmp_path, "second.png")
    for image, evidence_id in ((first, "first"), (second, "second")):
        _record(
            image,
            evidence=(
                _evidence(
                    image,
                    "Preferred.",
                    evidence_id=evidence_id,
                    model_id=PREFERRED["model_id"],
                    revision=PREFERRED["model_revision"],
                ),
            ),
        )
    service = _service(tmp_path)
    preview = service.preview((first, second))
    first_record = ImageRecord(first)
    first_record.annotation.source["external_change"] = True
    first_record.modified = True
    first_record.save_sidecar(force=True)

    calls = 0

    def cancel_after_stale():
        nonlocal calls
        calls += 1
        return calls > 1

    result = service.apply(preview, should_cancel=cancel_after_stale)

    assert result.stale == 1
    assert result.not_processed == 1
    assert result.cancelled
    assert ImageRecord(second).annotation.plain_language == []


def test_undo_refuses_divergent_post_batch_image_knowledge(tmp_path):
    image = _image(tmp_path)
    _record(
        image,
        evidence=(
            _evidence(
                image,
                "Preferred.",
                evidence_id="preferred",
                model_id=PREFERRED["model_id"],
                revision=PREFERRED["model_revision"],
            ),
        ),
    )
    service = _service(tmp_path)
    result = service.apply(service.preview((image,)))
    record = ImageRecord(image)
    record.annotation.plain_language.append("A user edit.")
    record.modified = True
    record.save_sidecar(force=True)

    with pytest.raises(PreferredCaptionPreparationStaleError):
        service.undo(result.operation_id)


def test_failed_write_restores_exact_prior_image_knowledge(
    monkeypatch, tmp_path
):
    import core.preferred_caption_preparation as module

    image = _image(tmp_path)
    before = _record(
        image,
        evidence=(
            _evidence(
                image,
                "Preferred.",
                evidence_id="preferred",
                model_id=PREFERRED["model_id"],
                revision=PREFERRED["model_revision"],
            ),
        ),
    ).annotation.to_dict()
    service = _service(tmp_path)
    preview = service.preview((image,))
    original = module.ImageRecord.save_sidecar
    calls = 0

    def fail_first_write(record, *args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise OSError("read-only test location")
        return original(record, *args, **kwargs)

    monkeypatch.setattr(module.ImageRecord, "save_sidecar", fail_first_write)

    result = service.apply(preview)

    assert result.failed == 1
    assert "read-only test location" in result.items[0].error
    assert ImageRecord(image).annotation.to_dict() == before


def test_interrupted_operation_recovery_keeps_recorded_write_undoable(tmp_path):
    image = _image(tmp_path)
    record = _record(
        image,
        evidence=(
            _evidence(
                image,
                "Preferred.",
                evidence_id="preferred",
                model_id=PREFERRED["model_id"],
                revision=PREFERRED["model_revision"],
            ),
        ),
    )
    service = _service(tmp_path)
    before = record.annotation.to_dict()
    after = record.annotation.to_dict()
    after["plain_language"] = ["Preferred."]
    operation_id = service.journal.begin(
        service.OPERATION_KIND, expected=1, reason="synthetic interruption"
    )
    service.journal.append_change(
        operation_id,
        item=str(image),
        before=before,
        after=after,
        metadata={"sidecar_existed": True},
    )
    record.annotation.plain_language = ["Preferred."]
    record.modified = True
    record.save_sidecar(force=True)

    assert service.recover_interrupted() == [operation_id]
    assert service.journal.latest(kind=service.OPERATION_KIND).status == "cancelled"
    assert service.undo(operation_id).changed == 1
    assert ImageRecord(image).annotation.to_dict() == before
