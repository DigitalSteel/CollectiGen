"""Synthetic Tag Database extraction cancellation and retry."""
import pytest

from core.tag_default_package import prepare_tag_default_package
from tests.test_tag_default_package import acquired_fixture, no_external


def test_cancel_inside_tag_archive_member_preserves_signed_download(tmp_path):
    member = "TagDatabase/README.md"
    content = b"x" * (3 * 65536)
    acquired, trust, component, _, _ = acquired_fixture(
        tmp_path, mutate=lambda members: members.update({member: content}),
    )
    artifact = acquired.acquired.artifact
    original = artifact.read_bytes()
    destination = tmp_path / "cancelled"
    partial = destination / "Apps" / member

    def cancel():
        return partial.is_file() and partial.stat().st_size == 65536

    options = dict(trust_bytes=trust, component=component, acquisition_cache_root=artifact.parent.parent)
    with pytest.raises(InterruptedError, match="retain partial cache"):
        prepare_tag_default_package(acquired, destination, cancel, **options)
    assert partial.read_bytes() == content[:65536]
    assert artifact.read_bytes() == original
    retry = prepare_tag_default_package(acquired, tmp_path / "retry", **options)
    assert not retry.production_install_authorized
    assert partial.read_bytes() == content[:65536]
