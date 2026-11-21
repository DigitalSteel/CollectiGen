import hashlib
import io
from email.message import Message

import pytest

from core.application_update import ApplicationUpdateService, ReleaseAssetSource, UpdateServiceError
from release_contract import ReleaseArtifact


@pytest.mark.parametrize("headers", [
    [],
    ["bytes 0-5/6"],
    ["bytes 2-4/6"],
    ["bytes 2-5/7"],
    ["bytes 2-5/6", "bytes 2-5/6"],
])
def test_invalid_range_preserves_partial_and_allows_exact_retry(tmp_path, headers):
    payload = b"signed"
    artifact = ReleaseArtifact("app.zip", "portable-windows-x64",
                               hashlib.sha256(payload).hexdigest(), len(payload), "0" * 64)
    source = ReleaseAssetSource(artifact.name, "https://example.invalid/app.zip", len(payload))
    part = tmp_path / "app.zip.part"
    part.write_bytes(payload[:2])

    class Response(io.BytesIO):
        status = 206

        def getcode(self):
            return self.status

    def opener(request, *, timeout):
        assert request.get_header("Range") == "bytes=2-"
        response = Response(payload[2:])
        response.headers = Message()
        for header in headers:
            response.headers["Content-Range"] = header
        return response

    service = ApplicationUpdateService(tmp_path, "0.10.0", opener=opener)
    with pytest.raises(UpdateServiceError, match="does not match the requested signed byte range"):
        service.download_artifact(source, artifact, cache_directory=tmp_path)
    assert part.read_bytes() == payload[:2]
    assert not (tmp_path / artifact.name).exists()

    headers[:] = ["bytes 2-5/6"]
    result = service.download_artifact(source, artifact, cache_directory=tmp_path)
    assert result.read_bytes() == payload
    assert not part.exists()
