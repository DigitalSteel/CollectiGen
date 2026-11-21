"""Linear, metadata-only listing of anchored continuation checkpoints."""
from __future__ import annotations

from collections import Counter
import hashlib
import math
from pathlib import Path

import pytest

from core import training_checkpoint as checkpoint
from core import training_continuation_execution as execution
from core.training_process import _bytes
from test_training_checkpoint import BINDING
from test_training_continuation_hooks import fixture_contract


def _anchored_journal(tmp_path, *, count, maximum=None):
    maximum = count if maximum is None else maximum
    contract = fixture_contract(tmp_path, batches=4, maximum=maximum)
    destination = tmp_path / "run"
    destination.mkdir()
    journal = execution.CheckpointJournal(
        destination,
        BINDING,
        contract,
        create=True,
    )
    previous = execution.digest(journal.header)
    per_epoch = math.ceil(
        contract["epoch_batches"]
        / contract["settings"]["gradient_accumulation_steps"]
    )
    rows = []
    entries = []
    last_step = 0
    for sequence in range(count):
        step = sequence + 1
        row = {
            "sequence": sequence,
            "previous": previous,
            "name": f"training-step{step:08d}-state",
            "step": step,
            "epoch": math.ceil(step / per_epoch),
            "proof": {
                "checkpoint_receipt_sha256": execution.digest(
                    ["checkpoint", step]
                ),
                "continuation_receipt_sha256": execution.digest(
                    ["continuation", step]
                ),
            },
            "state": {
                role: execution.digest([role, step])
                for role in execution.STATE_ROLES
            },
        }
        raw = _bytes(row)
        journal._row(raw, sequence, previous, last_step)
        (journal.folder / f"{sequence:04d}.json").write_bytes(raw)
        previous = hashlib.sha256(raw).hexdigest()
        rows.append(row)
        entries.append(
            {
                "sequence": sequence,
                "name": row["name"],
                "step": row["step"],
                "epoch": row["epoch"],
                "tip": previous,
            }
        )
        last_step = step
    anchor = {
        "schema_version": 1,
        "profile": execution.PROFILE,
        "binding": BINDING,
        "contract_sha256": execution.digest(contract),
        "process_tip": "f" * 64,
        "process_state": "interrupted",
        "entries": entries,
        "tail_held": False,
        "resume_ready": False,
    }
    anchor_path = destination / "checkpoint-anchor.json"
    anchor_raw = _bytes(anchor)
    anchor_path.write_bytes(anchor_raw)
    return {
        "destination": destination,
        "contract": contract,
        "journal": journal,
        "rows": rows,
        "anchor": anchor,
        "anchor_path": anchor_path,
        "anchor_sha256": hashlib.sha256(anchor_raw).hexdigest(),
    }


def _under(path, root):
    try:
        Path(path).absolute().relative_to(Path(root).absolute())
    except ValueError:
        return False
    return True


def test_thousand_entry_listing_is_linear_and_metadata_only(tmp_path, monkeypatch):
    fixture = _anchored_journal(tmp_path, count=execution.MAX_SAVES)
    work = fixture["destination"] / "work"
    payload = work / fixture["rows"][0]["name"] / "optimizer.bin"
    payload.parent.mkdir(parents=True)
    payload.write_bytes(b"opaque optimizer payload")
    reads = []
    payload_opens = []
    original_read = execution._read
    original_open = Path.open

    def tracked_read(path, *args, **kwargs):
        path = Path(path).absolute()
        reads.append(path)
        if _under(path, work):
            pytest.fail(f"listing opened checkpoint payload: {path.name}")
        return original_read(path, *args, **kwargs)

    def guarded_open(path, *args, **kwargs):
        if _under(path, work):
            payload_opens.append(Path(path).absolute())
            pytest.fail(f"listing opened checkpoint payload: {Path(path).name}")
        return original_open(path, *args, **kwargs)

    with monkeypatch.context() as listing_guard:
        listing_guard.setattr(execution, "_read", tracked_read)
        listing_guard.setattr(Path, "open", guarded_open)
        choices = execution.anchored_choices(
            fixture["destination"],
            BINDING,
            fixture["contract"],
            fixture["anchor_sha256"],
        )

    # The completed final checkpoint is not resumable; all preceding rows are.
    assert choices == tuple(fixture["rows"][:-1])
    assert choices[500] == execution.anchored_checkpoint(
        fixture["destination"],
        BINDING,
        fixture["contract"],
        fixture["anchor_sha256"],
        500,
    )
    generated_reads = [path for path in reads if _under(path, fixture["destination"])]
    entry_reads = [
        path
        for path in generated_reads
        if path.parent == fixture["journal"].folder and path.name != "header.json"
    ]
    entry_counts = Counter(entry_reads)
    assert len(entry_reads) == 2 * execution.MAX_SAVES
    assert len(entry_counts) == execution.MAX_SAVES
    assert set(entry_counts.values()) == {2}
    assert generated_reads.count(fixture["anchor_path"]) == 2
    assert generated_reads.count(fixture["journal"].folder / "header.json") == 2
    assert len(generated_reads) == 2 * execution.MAX_SAVES + 4
    assert payload_opens == []


def test_bad_middle_journal_row_retains_only_the_valid_prefix(tmp_path, monkeypatch):
    fixture = _anchored_journal(tmp_path, count=8, maximum=9)
    bad = fixture["journal"].folder / "0004.json"
    bad.write_bytes(b"{}")
    reads = []
    original_read = execution._read

    def tracked_read(path, *args, **kwargs):
        path = Path(path).absolute()
        if path.parent == fixture["journal"].folder and path.name != "header.json":
            reads.append(path.name)
        return original_read(path, *args, **kwargs)

    monkeypatch.setattr(execution, "_read", tracked_read)
    choices = execution.anchored_choices(
        fixture["destination"],
        BINDING,
        fixture["contract"],
        fixture["anchor_sha256"],
    )

    assert choices == tuple(fixture["rows"][:4])
    assert reads.count("0004.json") == 1
    assert "0005.json" not in reads
    assert all(reads.count(f"{index:04d}.json") == 2 for index in range(4))


@pytest.mark.parametrize("changed", ("anchor", "header"))
def test_stale_anchor_or_header_rejects_the_listing(tmp_path, changed):
    fixture = _anchored_journal(tmp_path, count=3, maximum=4)
    if changed == "anchor":
        stale = {**fixture["anchor"], "process_tip": "e" * 64}
        fixture["anchor_path"].write_bytes(_bytes(stale))
    else:
        stale = {**fixture["journal"].header, "contract_sha256": "e" * 64}
        (fixture["journal"].folder / "header.json").write_bytes(_bytes(stale))

    with pytest.raises(checkpoint.CheckpointError):
        execution.anchored_choices(
            fixture["destination"],
            BINDING,
            fixture["contract"],
            fixture["anchor_sha256"],
        )


def test_cancellation_stops_the_prefix_scan(tmp_path, monkeypatch):
    fixture = _anchored_journal(tmp_path, count=50, maximum=51)
    reads = []
    checks = 0
    original_read = execution._read

    def tracked_read(path, *args, **kwargs):
        path = Path(path).absolute()
        if path.parent == fixture["journal"].folder and path.name != "header.json":
            reads.append(path.name)
        return original_read(path, *args, **kwargs)

    def should_cancel():
        nonlocal checks
        checks += 1
        return checks == 8

    monkeypatch.setattr(execution, "_read", tracked_read)
    with pytest.raises(InterruptedError, match="cancelled"):
        execution.anchored_choices(
            fixture["destination"],
            BINDING,
            fixture["contract"],
            fixture["anchor_sha256"],
            should_cancel=should_cancel,
        )

    assert 0 < len(reads) < 50
    assert len(reads) == len(set(reads))
