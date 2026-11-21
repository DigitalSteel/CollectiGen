"""Regression for a signed offer superseded during final listing read-back."""
import pytest

from test_component_acquisition import FakeFeed, offers, service


def test_final_readback_refuses_offer_superseded_by_fresh_discovery(tmp_path, monkeypatch):
    feed = FakeFeed()
    base, _ = feed.add("collectigen.media-organizer")
    acquisition = service(tmp_path, feed)
    offer, = offers(acquisition)
    newer_reviews = []

    def opener(request, timeout):
        if request.full_url == base + "collectigen-release.json.sig" and not newer_reviews:
            monkeypatch.setattr(acquisition.transport, "opener", feed)
            newer_reviews.extend(offers(acquisition))
        return feed(request, timeout)

    monkeypatch.setattr(acquisition.transport, "opener", opener)
    with pytest.raises(ValueError, match="changed_inflight_offer"):
        acquisition.revalidate_offer(offer, refresh_listing=True)
    fresh, = newer_reviews
    assert fresh is not offer and fresh.release == offer.release
    acquisition.revalidate_offer(fresh, refresh_listing=True)
    assert list(acquisition.root.iterdir()) == [acquisition._marker]


@pytest.mark.parametrize("cached", [False, True])
def test_superseded_offer_cannot_finish_archive_verification(tmp_path, monkeypatch, cached):
    from core import component_acquisition

    feed = FakeFeed()
    feed.add("collectigen.media-organizer")
    acquisition = service(tmp_path, feed)
    offer, = offers(acquisition)
    cached_path = acquisition.acquire(offer).artifact if cached else None
    verify = component_acquisition.verify_component_artifact
    replacements = []

    def verify_then_refresh(path, release):
        verify(path, release)
        replacements.extend(offers(acquisition))

    with monkeypatch.context() as patch:
        patch.setattr(component_acquisition, "verify_component_artifact", verify_then_refresh)
        with pytest.raises(ValueError, match="changed_inflight_offer"):
            acquisition.acquire(offer)

    fresh, = replacements
    assert fresh is not offer and fresh.release == offer.release
    if cached:
        assert cached_path.is_file()
        assert acquisition.acquire(fresh).artifact == cached_path
    else:
        assert not acquisition._acquired
        assert list(acquisition.root.iterdir()) == [acquisition._marker]
        assert acquisition.acquire(fresh).artifact.is_file()
