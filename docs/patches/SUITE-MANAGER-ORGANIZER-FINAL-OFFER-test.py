"""Exact-stage Organizer transaction over an inert archive and transport."""
import json

import pytest

from core.component_acquisition import ExactComponentOffer, ExactOfferHold
from tests.test_encyclopedia_installation import Response, no_external_actions
from tests.test_organizer_installation import fixture


def test_superseded_final_review_does_not_publish_organizer(fixture, monkeypatch):
    flow = fixture
    listing = flow.rows[0]
    listing["id"] = 51
    for index, asset in enumerate(listing["assets"]):
        asset["id"] = 61 + index
    initial, = flow.service.discover(channel="beta")
    acquisition = flow.acquisition
    acquisition._expected_offer = ExactComponentOffer.from_reviewed_offer(initial, repository_id=123)
    signature_url = initial.signature_url
    repository_url = "https://api.github.com/repos/DigitalSteel/CollectiGen"
    refresh = False
    replacements = []

    def replay(request, timeout):
        nonlocal refresh
        if request.full_url == repository_url:
            return Response(json.dumps(dict(id=123, full_name="DigitalSteel/CollectiGen")).encode())
        if refresh and request.full_url == signature_url:
            refresh = False
            replacements.extend(acquisition.discover(
                channel="beta", installed_versions={}, component_id=flow.service.component))
        return flow.opener(request, timeout)

    monkeypatch.setattr(acquisition.transport, "opener", replay)
    review = flow.reviewed()
    settings = flow.settings.read_bytes()
    sentinel = flow.sentinel.read_bytes()

    def after_download(phase):
        nonlocal refresh
        if phase == "Verifying the downloaded reader":
            refresh = True

    with pytest.raises(ValueError, match="changed_inflight_offer"):
        flow.service.install(review, confirmed=True, phase_progress=after_download)
    replacement, = replacements
    assert replacement is not review.offer and replacement.release == review.offer.release
    assert any(url.endswith(".zip") for url, *_ in flow.calls)
    assert not (flow.root / "Apps").exists()
    assert flow.settings.read_bytes() == settings
    assert flow.sentinel.read_bytes() == sentinel
    with pytest.raises(ValueError, match="explicit_current_installation_confirmation_required"):
        flow.service.install(review, confirmed=True)

    result = flow.service.install(flow.service.review(replacement), confirmed=True)
    assert result.connection_saved and result.installed.phase == "activated"
    assert flow.sentinel.read_bytes() == sentinel
    assert not flow.service.launch_available


def test_withdrawn_exact_organizer_offer_holds_before_activation(fixture, monkeypatch):
    flow = fixture
    listing, = flow.rows
    listing["id"] = 51
    for index, asset in enumerate(listing["assets"]):
        asset["id"] = 61 + index
    initial, = flow.service.discover(channel="beta")
    flow.acquisition._expected_offer = ExactComponentOffer.from_reviewed_offer(initial, repository_id=123)

    def replay(request, timeout):
        if request.full_url == "https://api.github.com/repos/DigitalSteel/CollectiGen":
            return Response(json.dumps(dict(id=123, full_name="DigitalSteel/CollectiGen")).encode())
        return flow.opener(request, timeout)

    monkeypatch.setattr(flow.acquisition.transport, "opener", replay)
    review = flow.reviewed()
    settings = flow.settings.read_bytes()
    sentinel = flow.sentinel.read_bytes()

    def withdraw_after_download(phase):
        if phase == "Verifying the downloaded reader":
            flow.rows.clear()

    with pytest.raises(ExactOfferHold, match="Installation is held"):
        flow.service.install(review, confirmed=True, phase_progress=withdraw_after_download)
    payload_url = initial.artifact_source.url
    assert sum(url == payload_url for url, *_ in flow.calls) == 1
    assert not (flow.root / "Apps").exists()
    assert flow.settings.read_bytes() == settings
    assert flow.sentinel.read_bytes() == sentinel
    with pytest.raises(ValueError, match="explicit_current_installation_confirmation_required"):
        flow.service.install(review, confirmed=True)

    flow.rows.append(listing)
    result = flow.service.install(flow.reviewed(), confirmed=True)
    assert result.connection_saved and result.installed.phase == "activated"
    assert sum(url == payload_url for url, *_ in flow.calls) == 1
    assert flow.sentinel.read_bytes() == sentinel
