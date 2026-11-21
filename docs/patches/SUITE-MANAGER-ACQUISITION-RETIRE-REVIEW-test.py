import pytest
from core.component_acquisition import ExactOfferHold
from test_component_acquisition import API, FakeFeed, no_executors, offers, service


def test_reappearing_release_requires_a_fresh_review(tmp_path):
    feed = FakeFeed()
    base, name = feed.add()
    acquisition = service(tmp_path, feed)
    old, = offers(acquisition)
    rows = list(feed.rows)
    feed.rows.clear()
    with pytest.raises(ExactOfferHold):
        acquisition.acquire(old)

    feed.rows[:] = rows
    feed.calls.clear()
    with pytest.raises(ValueError, match="current_signed_offer"):
        acquisition.acquire(old)
    assert feed.calls == []

    new, = offers(acquisition)
    assert new is not old
    result = acquisition.acquire(new)
    assert result.artifact.read_bytes() == feed.resources[base + name]
