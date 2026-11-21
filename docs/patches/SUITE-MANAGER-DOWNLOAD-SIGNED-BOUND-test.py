"""Synthetic tests for the stock component artifact transfer."""

import hashlib
import io

import pytest

from core.application_update import ApplicationUpdateService, ReleaseAssetSource, UpdateServiceError
from release_contract import ReleaseArtifact


@pytest.mark.parametrize("prefix", [b"", b"ab", b"abcd"])
def test_oversized_transfer_never_writes_past_signed_size(tmp_path, prefix):
    payload = b"abcd"
    artifact = ReleaseArtifact("test.zip", "portable", hashlib.sha256(payload).hexdigest(),
                               len(payload), "")
    source = ReleaseAssetSource(artifact.name, "https://example.invalid/test.zip", len(payload))
    partial = tmp_path / "test.zip.part"
    if prefix:
        partial.write_bytes(prefix)
    requests = []

    class Response(io.BytesIO):
        def getcode(self):
            return 206 if prefix else 200

    def opener(request, *, timeout):
        requests.append(request.get_header("Range"))
        extra = b"!" if len(requests) == 1 else b""
        return Response(payload[len(prefix):] + extra)

    service = ApplicationUpdateService(tmp_path, "0.5.1-alpha.1", opener=opener)
    if prefix != payload:
        with pytest.raises(UpdateServiceError, match="exceeds its signed size"):
            service.download_artifact(source, artifact, cache_directory=tmp_path)
        assert partial.read_bytes() == prefix
        assert not (tmp_path / artifact.name).exists()
    result = service.download_artifact(source, artifact, cache_directory=tmp_path)
    assert result.read_bytes() == payload
    assert not partial.exists()
    assert requests == ([] if prefix == payload else [f"bytes={len(prefix)}-" if prefix else None] * 2)


@pytest.mark.parametrize("body,cancel", [(b"abcd", False), (b"abc!", False), (b"abcd", True)])
def test_range_ignored_uses_full_response_and_verifies_hash(tmp_path, body, cancel):
    payload = b"abcd"
    artifact = ReleaseArtifact("test.zip", "portable", hashlib.sha256(payload).hexdigest(),
                               len(payload), "")
    source = ReleaseAssetSource(artifact.name, "https://example.invalid/test.zip", len(payload))
    partial = tmp_path / "test.zip.part"
    partial.write_bytes(b"ab")
    requests = []

    class Response(io.BytesIO):
        def getcode(self):
            return 200

    response = Response(body)
    cancelled = False

    def opener(request, *, timeout):
        nonlocal cancelled
        requests.append(request.get_header("Range"))
        assert len(requests) == 1
        cancelled = cancel
        return response

    service = ApplicationUpdateService(tmp_path, "0.5.1-alpha.1", opener=opener)
    if cancel:
        with pytest.raises(InterruptedError):
            service.download_artifact(source, artifact, cache_directory=tmp_path,
                                      should_cancel=lambda: cancelled)
        assert partial.read_bytes() == b"ab"
        assert not (tmp_path / artifact.name).exists()
    elif body == payload:
        result = service.download_artifact(source, artifact, cache_directory=tmp_path)
        assert result.read_bytes() == payload
    else:
        with pytest.raises(UpdateServiceError, match="verification failed"):
            service.download_artifact(source, artifact, cache_directory=tmp_path)
        assert not (tmp_path / artifact.name).exists()
        assert (tmp_path / "test.zip.part.rejected").read_bytes() == body
    if not cancel:
        assert not partial.exists()
    assert requests == ["bytes=2-"] and response.closed
