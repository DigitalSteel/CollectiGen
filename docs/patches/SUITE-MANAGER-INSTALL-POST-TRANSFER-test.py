"""Post-transfer exact-offer replay using the stock inert install fixture."""
import json

import pytest

from core.component_acquisition import ExactComponentOffer, ExactOfferHold
from tests.test_encyclopedia_installation import Response, fixture, no_external_actions


def test_exact_offer_removed_during_transfer_does_not_install(fixture, monkeypatch):
    flow = fixture
    listing = flow.rows[0]
    listing["id"] = 51
    for index, asset in enumerate(listing["assets"]):
        asset["id"] = 61 + index
    assets = list(listing["assets"])
    reviewed, = flow.service.discover(channel="beta")
    flow.acquisition._expected_offer = ExactComponentOffer.from_reviewed_offer(
        reviewed, repository_id=123)
    opener = flow.acquisition.transport.opener

    def repository_aware(request, timeout):
        if request.full_url == "https://api.github.com/repos/DigitalSteel/CollectiGen":
            return Response(json.dumps(dict(id=123, full_name="DigitalSteel/CollectiGen")).encode())
        return opener(request, timeout)

    monkeypatch.setattr(flow.acquisition.transport, "opener", repository_aware)
    review = flow.reviewed()
    before = flow.settings.read_bytes()

    def remove_signature(*_progress):
        listing["assets"] = [asset for asset in assets if not asset["name"].endswith(".sig")]

    with pytest.raises(ExactOfferHold):
        flow.service.install(review, confirmed=True, progress=remove_signature)
    assert any(url.endswith(".zip") for url, *_ in flow.calls)
    assert not (flow.root / "Apps").exists()
    assert flow.settings.read_bytes() == before
    with pytest.raises(ValueError, match="explicit_current_installation_confirmation_required"):
        flow.service.install(review, confirmed=True)

    listing["assets"] = assets
    result = flow.service.install(flow.reviewed(), confirmed=True)
    assert result.connection_saved
