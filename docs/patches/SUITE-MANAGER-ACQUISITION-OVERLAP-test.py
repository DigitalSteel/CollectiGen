import pytest

from test_component_acquisition import FakeFeed, PAYLOAD, offers, service


def test_overlapping_acquisition_refuses_before_contacting_feed(tmp_path):
    feed = FakeFeed()
    feed.add()
    acquisition = service(tmp_path, feed, max_cache_bytes=len(PAYLOAD))
    offer, = offers(acquisition)
    callbacks = []

    def progress(*_args):
        before = len(feed.calls)
        with pytest.raises(ValueError, match="already in progress"):
            acquisition.acquire(offer)
        assert len(feed.calls) == before
        callbacks.append(True)

    completed = acquisition.acquire(offer, progress=progress)
    assert callbacks
    assert completed.artifact.read_bytes() == PAYLOAD
    assert acquisition.acquire(offer).artifact == completed.artifact
