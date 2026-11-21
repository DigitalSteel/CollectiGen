import pytest

from core.component_acquisition import ExactComponentOffer
from test_component_acquisition import FakeFeed, offers, raw, service


def test_exact_offer_uses_pinned_metadata_names(tmp_path):
    feed = FakeFeed()
    base, _ = feed.add()
    feed.rows[0]["id"] = 51
    for index, asset in enumerate(feed.rows[0]["assets"]):
        asset["id"] = 61 + index
        old_name = asset["name"]
        if old_name.startswith("collectigen-release.json"):
            new_name = old_name.replace("collectigen-release.json", "release-manifest.json")
            feed.resources[base + new_name] = feed.resources.pop(base + old_name)
            asset.update(name=new_name, browser_download_url=base + new_name)
    reviewed, = offers(service(
        tmp_path, feed, manifest_name="release-manifest.json", signature_name="release-manifest.json.sig",
    ))
    expected = ExactComponentOffer.from_reviewed_offer(reviewed, repository_id=123)
    feed.resources["https://api.github.com/repos/DigitalSteel/CollectiGen"] = raw(
        {"id": 123, "full_name": "DigitalSteel/CollectiGen"},
    )
    feed.calls.clear()
    with pytest.raises(ValueError, match="exact_offer_metadata_names_required"):
        service(tmp_path, feed, expected_offer=expected, manifest_name="other.json")
    assert not feed.calls
    acquisition = service(tmp_path, feed, expected_offer=expected)
    result, = offers(acquisition)
    acquisition.revalidate_offer(result)
    assert result.release == reviewed.release
    assert not any("collectigen-release.json" in url for url, *_ in feed.calls)
