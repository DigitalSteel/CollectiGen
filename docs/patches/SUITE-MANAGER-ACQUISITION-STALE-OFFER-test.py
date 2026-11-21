"""Replay with the staged Manager and stock synthetic acquisition fixtures."""

import pytest

from test_component_acquisition import FakeFeed, offers, service, no_executors


def test_failed_refresh_requires_a_fresh_review(tmp_path):
    feed = FakeFeed()
    base, package = feed.add()
    acquisition = service(tmp_path, feed)
    reviewed, = offers(acquisition)

    # The package and metadata still respond by URL after its listing changes.
    signature = base + "collectigen-release.json.sig"
    feed.rows[0]["assets"] = [
        asset for asset in feed.rows[0]["assets"] if asset["browser_download_url"] != signature
    ]
    with pytest.raises(ValueError, match="signed_asset_pair_required"):
        offers(acquisition)
    request_count = len(feed.calls)
    with pytest.raises(ValueError, match="current_signed_offer_required"):
        acquisition.acquire(reviewed)
    assert len(feed.calls) == request_count

    feed.rows[0]["assets"].append(dict(
        name="collectigen-release.json.sig",
        size=len(feed.resources[signature]),
        browser_download_url=signature,
    ))
    refreshed, = offers(acquisition)
    assert refreshed is not reviewed
    result = acquisition.acquire(refreshed)
    assert result.artifact.read_bytes() == feed.resources[base + package]
