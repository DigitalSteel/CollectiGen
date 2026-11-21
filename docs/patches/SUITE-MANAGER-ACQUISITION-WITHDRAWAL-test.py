import pytest
from core.component_acquisition import ExactOfferHold
from test_component_acquisition import API, FakeFeed, no_executors, offers, service


@pytest.mark.parametrize("cached", (False, True))
def test_withdrawn_release_refused_before_transfer_or_cached_reuse(tmp_path, cached):
    feed = FakeFeed()
    base, name = feed.add()
    acquisition = service(tmp_path, feed)
    offer, = offers(acquisition)
    artifact = acquisition.acquire(offer).artifact if cached else None
    feed.rows.clear()
    feed.calls.clear()
    with pytest.raises(ExactOfferHold, match="reviewed release changed"):
        acquisition.acquire(offer)
    assert [url for url, _, _ in feed.calls] == [API + "1"]
    if artifact is not None:
        assert artifact.read_bytes() == feed.resources[base + name]
