"""Replay Manager discovery and stale-offer guards on one mixed signed feed."""
import json
from urllib.parse import quote

import pytest

from core.application_update import SIGNATURE_ASSET
from core.component_acquisition import ExactOfferHold
from suite_core.discovery.github_component_releases import REPOSITORY
from tests.test_manager_update_review_ui import Response, service


@pytest.mark.parametrize("change_at", ("refresh", "transfer"))
def test_mixed_feed_refresh_failure_requires_new_review(service, monkeypatch, change_at):
    manager, state = service
    acquisition = manager.acquisition
    opener = acquisition.transport.opener
    organizer_tag = "collectigen.media-organizer/v0.4.23-alpha.1"
    organizer_url = (
        f"https://github.com/{REPOSITORY}/releases/download/{quote(organizer_tag, safe='')}/"
        "Organizer.zip"
    )
    missing_signature = False

    def mixed_feed(request, **kwargs):
        response = opener(request, **kwargs)
        if "page=1" != request.full_url.split("&")[-1]:
            return response
        with response:
            rows = json.load(response)
        if missing_signature:
            rows[0]["assets"] = [
                row for row in rows[0]["assets"] if row["name"] != SIGNATURE_ASSET
            ]
        rows.append(dict(tag_name=organizer_tag, prerelease=True, draft=False,
                         assets=[dict(name="Organizer.zip", size=10,
                                      browser_download_url=organizer_url)]))
        return Response(json.dumps(rows).encode())

    monkeypatch.setattr(acquisition.transport, "opener", mixed_feed)
    first = manager.discover()
    if change_at == "transfer":
        def withdraw_signature(*_progress):
            nonlocal missing_signature
            missing_signature = True

        with pytest.raises(ExactOfferHold, match="reviewed release changed.*No update was staged"):
            manager.prepare(first, progress=withdraw_signature)
        assert manager._prepared is None
        with pytest.raises(ValueError, match="current_manager_offer_required"):
            manager.prepare(first)
        missing_signature = False
        refreshed = manager.discover()
        assert refreshed is not first
        assert manager.prepare(refreshed).offer is refreshed
        assert all("media-organizer" not in url for url in state["calls"])
        return

    prepared = manager.prepare(first)
    assert prepared.offer is first
    assert all("media-organizer" not in url for url in state["calls"])

    missing_signature = True
    with pytest.raises(ValueError, match="signed_asset_pair_required"):
        manager.discover()
    before = list(state["calls"])
    with pytest.raises(ValueError, match="current_signed_offer_required"):
        acquisition.acquire(first)
    assert state["calls"] == before

    missing_signature = False
    refreshed = manager.discover()
    assert refreshed is not first
    assert manager.prepare(refreshed).admission.artifact_sha256 == prepared.admission.artifact_sha256
