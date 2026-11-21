from copy import deepcopy
import json
import pytest

from core.swarm_onboarding_receipts import OnboardingReceipts, digest, validate_marker


def step():
    return {"category": "appearance", "destination": "ui_theme", "before_digest": digest("system"),
        "marker": {"schema_version": 1, "operation_id": digest("operation"), "source_digest": digest("source"),
            "account_fingerprint": digest("account"), "category": "appearance", "destination": "ui_theme", "before": "system", "after": "dark"}}


def test_receipts_no_clobber_reopen_and_independent_outcomes(tmp_path):
    store = OnboardingReceipts(tmp_path / "receipts")
    identity = store.create([step()])
    before = store._path(identity).read_bytes()
    assert store.create([step()]) == identity and store._path(identity).read_bytes() == before
    store.complete(identity, step()["marker"]["operation_id"], "completed")
    assert OnboardingReceipts(store.directory).recent()[0] == (identity, {"schema_version": 1, "steps": [step()]})
    assert store._path(identity).read_bytes() == before
    with pytest.raises(ValueError): store.complete(identity, digest("unrelated"), "completed")


def test_receipts_reject_corruption_future_markers_and_unbounded_steps(tmp_path):
    store = OnboardingReceipts(tmp_path)
    for invalid in ([], [step()] * 66, [{**step(), "prompt": "never retain"}], [{**step(), "destination": "arbitrary"}]):
        with pytest.raises(ValueError): store.create(invalid)
    with pytest.raises(ValueError): validate_marker({**step()["marker"], "schema_version": 2})
    identity = store.create([step()]); path = store._path(identity)
    altered = json.loads(path.read_bytes()); altered["steps"][0]["marker"]["after"] = "light"
    path.write_text(json.dumps(altered), encoding="utf-8")
    with pytest.raises(ValueError): store.read(identity)
    with pytest.raises(ValueError): store.create([step()])
