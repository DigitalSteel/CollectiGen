"""Synthetic signed Tag Database review supersession."""
import pytest

from tests.test_tag_default_acquisition import baseline, deny_external, prepared


def test_superseded_tag_review_cannot_release_download_to_content_review(tmp_path):
    api, feed = prepared(tmp_path)
    current = baseline()
    original, = api.discover(baseline=current, channel="stable").offers
    downloaded = False
    replacements = []

    def refresh_during_final_signature(url):
        nonlocal downloaded
        if url == original.artifact_source.url:
            downloaded = True
        elif downloaded and url == original.signature_url:
            feed.failure = None
            replacements.extend(api.discover(baseline=current, channel="stable").offers)
        return False

    feed.failure = refresh_during_final_signature
    with pytest.raises(ValueError, match="changed_inflight_offer"):
        api.acquire(original, baseline=current, confirmed=True)
    assert downloaded
    fresh, = replacements
    assert fresh is not original and fresh.release == original.release
    assert not (api.acquisition.root / "data").exists()
    with pytest.raises(ValueError, match="Confirm the exact freshly discovered"):
        api.acquire(original, baseline=current, confirmed=True)

    result = api.acquire(fresh, baseline=current, confirmed=True)
    assert result.acquired.offer is fresh
    assert result.acquired.artifact.read_bytes() == feed.resources[fresh.artifact_source.url]
    assert sum(url == fresh.artifact_source.url for url, *_ in feed.calls) == 1
    assert result.production_install_authorized is False


def test_withdrawn_tag_release_cannot_reach_content_review(tmp_path):
    api, feed = prepared(tmp_path)
    current = baseline()
    offer, = api.discover(baseline=current, channel="stable").offers
    row, = feed.rows

    def withdraw_after_payload(url):
        if url == offer.artifact_source.url:
            feed.rows.clear()
        return False

    feed.failure = withdraw_after_payload
    with pytest.raises(ValueError, match="reviewed release changed"):
        api.acquire(offer, baseline=current, confirmed=True)
    assert not (api.acquisition.root / "data").exists()
    assert sum(url == offer.artifact_source.url for url, *_ in feed.calls) == 1

    feed.failure = None
    feed.rows.append(row)
    fresh, = api.discover(baseline=current, channel="stable").offers
    result = api.acquire(fresh, baseline=current, confirmed=True)
    assert result.acquired.offer is fresh
    assert result.acquired.artifact.read_bytes() == feed.resources[offer.artifact_source.url]
    assert sum(url == offer.artifact_source.url for url, *_ in feed.calls) == 1
    assert result.production_install_authorized is False
