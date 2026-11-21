from pathlib import Path

import pytest

from core.component_acquisition import ExactOfferHold
from tests.test_tag_default_acquisition import baseline, deny_external, prepared


def test_withdrawn_tag_offer_requires_fresh_review(tmp_path):
    api, feed = prepared(tmp_path)
    current = baseline()
    offer, = api.discover(baseline=current, channel="stable").offers
    row = feed.rows[0]
    original_assets = row["assets"][:]

    def withdraw(url):
        if url == offer.artifact_source.url:
            row["assets"] = [asset for asset in original_assets
                             if not asset["name"].endswith(".sig")]
        return False

    feed.failure = withdraw
    with pytest.raises(ExactOfferHold):
        api.acquire(offer, baseline=current, confirmed=True)
    assert not (api.acquisition.root / "data").exists()
    with pytest.raises(ValueError, match="Confirm the exact freshly discovered"):
        api.acquire(offer, baseline=current, confirmed=True)

    row["assets"] = original_assets
    feed.failure = None
    fresh, = api.discover(baseline=current, channel="stable").offers
    acquired = api.acquire(fresh, baseline=current, confirmed=True)
    assert Path(acquired.acquired.artifact).read_bytes() == feed.resources[fresh.artifact_source.url]
