"""Focused coverage for the completed-listing byte bound.

The per-page transport bound stays at 1 MiB. The assembled listing of up to
MAX_RELEASES rows may legitimately exceed that, so it has its own larger bound.
"""
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import quote

import pytest

from core.application_update import UpdateServiceError
from core.component_acquisition import ComponentAcquisition
from suite_core.discovery import github_component_releases as discovery
from suite_core.discovery.github_component_releases import (
    DiscoveryHold,
    MAX_BYTES,
    MAX_LISTING_BYTES,
    MAX_RELEASES,
    discover_component_ids,
    discover_releases,
)
from suite_core.installation import ComponentId

COMPONENT = "collectigen.media-organizer"
REPOSITORY = "DigitalSteel/CollectiGen"


def _row(component, version, *, padding, url_style="encoded", url=None):
    tag = f"{component}/v{version}"
    name = "collectigen-media-organizer-windows-x64.zip"
    if url is None:
        safe = "'" if url_style == "encoded" else "/"
        url = (
            f"https://github.com/{REPOSITORY}/releases/download/"
            f"{quote(tag, safe=safe)}/{quote(name, safe='')}"
        )
    return {
        "tag_name": tag,
        "draft": False,
        "prerelease": "-" in version,
        "body": "x" * padding,
        "assets": [{
            "name": name,
            "browser_download_url": url,
            "size": 1024,
        }],
    }


def _listing_bytes(rows):
    return json.dumps(rows, separators=(",", ":")).encode()


def _release_rows(count=69, padding=17000):
    # 15 organizer prereleases plus 54 manager releases: 69 rows total, with
    # alpha.15 still the newest organizer candidate.
    rows = [_row(COMPONENT, f"0.7.0-alpha.{index}", padding=padding)
            for index in range(1, 16)]
    rows += [_row("collectigen.manager", f"0.8.{index}", padding=padding)
             for index in range(0, count - 15)]
    return rows


def test_bounds_are_separate_and_per_page_bound_is_unchanged():
    assert MAX_BYTES == 1024 * 1024
    assert MAX_LISTING_BYTES == 4 * 1024 * 1024
    assert MAX_LISTING_BYTES > MAX_BYTES


def test_realistic_69_release_listing_over_one_mib_passes():
    rows = _release_rows()
    raw = _listing_bytes(rows)
    # Reproduces the reported shape: 69 rows, over 1 MiB assembled, under 4 MiB.
    assert len(rows) == 69
    assert len(raw) > MAX_BYTES
    assert len(raw) <= MAX_LISTING_BYTES

    identifiers = discover_component_ids(raw, complete=True)
    assert ComponentId(COMPONENT) in identifiers

    result = discover_releases(
        raw,
        component_id=ComponentId(COMPONENT),
        channel="beta",
        current_version=None,
        complete=True,
    )
    assert result.state == "verification_required"
    assert result.candidate is not None
    assert result.candidate.software_version == "0.7.0-alpha.15"
    assert result.candidate.assets


def test_oversized_assembled_listing_still_fails():
    raw = b"[" + b"x" * (MAX_LISTING_BYTES + 1) + b"]"
    with pytest.raises(DiscoveryHold, match="metadata_size"):
        discover_releases(
            raw,
            component_id=ComponentId(COMPONENT),
            channel="beta",
            current_version=None,
            complete=True,
        )


def test_listing_at_listing_bound_is_accepted():
    rows = _release_rows(count=2, padding=8)
    raw = _listing_bytes(rows)
    assert len(raw) <= MAX_LISTING_BYTES
    discover_releases(
        raw,
        component_id=ComponentId(COMPONENT),
        channel="beta",
        current_version=None,
        complete=True,
    )


def _single_row_result(url):
    raw = _listing_bytes([_row(COMPONENT, "0.7.0-alpha.15", padding=8, url=url)])
    return discover_releases(
        raw,
        component_id=ComponentId(COMPONENT),
        channel="beta",
        current_version=None,
        complete=True,
    )


def test_literal_slash_asset_url_is_accepted_and_stored_raw():
    # GitHub's real browser_download_url keeps the tag slash literal.
    tag = f"{COMPONENT}/v0.7.0-alpha.15"
    name = "collectigen-media-organizer-windows-x64.zip"
    literal = (
        f"https://github.com/{REPOSITORY}/releases/download/"
        f"{quote(tag, safe='/')}/{quote(name, safe='')}"
    )
    result = _single_row_result(literal)
    assert result.state == "verification_required"
    assert result.candidate.assets[0].url == literal


@pytest.mark.parametrize("url", [
    "https://github.com/Other/Repo/releases/download/collectigen.media-organizer/v0.7.0-alpha.15/a.zip",
    "https://github.com/DigitalSteel/CollectiGen/releases/download/collectigen.media-organizer/v0.7.0-alpha.15/a.zip?x=1",
    "https://github.com/DigitalSteel/CollectiGen/releases/download/collectigen.media-organizer/v0.7.0-alpha.15/extra/a.zip",
    "http://github.com/DigitalSteel/CollectiGen/releases/download/collectigen.media-organizer/v0.7.0-alpha.15/a.zip",
    "https://github.com/DigitalSteel/CollectiGen/releases/download/collectigen.media-organizer/v0.7.0-alpha.15/a%2Fb.zip",
])
def test_foreign_or_malformed_asset_urls_still_fail(url):
    with pytest.raises(DiscoveryHold, match="asset_origin_binding"):
        _single_row_result(url)


class _Response:
    def __init__(self, body):
        self._body = body

    def read(self, size=-1):
        return self._body if size < 0 else self._body[:size]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _oversized_page_opener(request, timeout=None):
    return _Response(b"[" + b"x" * (MAX_BYTES + 1) + b"]")


def test_single_oversized_page_is_still_rejected_by_transport(tmp_path):
    trust = b"{}"
    cache = tmp_path / "cache"
    cache.mkdir()
    acquisition = ComponentAcquisition(
        cache_root=cache,
        cache_owner="listing-bound-test",
        opener=_oversized_page_opener,
        host_version="0.8.2",
        trust_bytes=trust,
        trust_sha256=sha256(trust).hexdigest(),
    )
    with pytest.raises(UpdateServiceError, match="safety limit"):
        acquisition.discover(channel="beta", installed_versions={})
