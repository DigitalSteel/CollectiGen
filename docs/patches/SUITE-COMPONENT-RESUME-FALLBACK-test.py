import hashlib
import io

import pytest

from core.application_update import ApplicationUpdateService, ReleaseAssetSource, UpdateServiceError
from release_contract import ReleaseArtifact


@pytest.mark.parametrize("status,cancel", [(200, False), (200, True), (204, False)])
def test_full_response_fallback_uses_one_request_and_preserves_partial_on_hold(tmp_path, status, cancel):
    payload = b"signed package"
    artifact = ReleaseArtifact("app.zip", "portable-windows-x64",
                               hashlib.sha256(payload).hexdigest(), len(payload), "0" * 64)
    source = ReleaseAssetSource(artifact.name, "https://example.invalid/app.zip", len(payload))
    part = tmp_path / "app.zip.part"
    part.write_bytes(payload[:3])
    requests = []

    class Response(io.BytesIO):
        def getcode(self):
            return status

    response = Response(payload)

    def opener(request, *, timeout):
        requests.append(request.get_header("Range"))
        return response

    service = ApplicationUpdateService(tmp_path, "0.10.0", opener=opener)
    kwargs = dict(cache_directory=tmp_path, should_cancel=lambda: cancel and bool(requests))
    if cancel:
        with pytest.raises(InterruptedError, match="cancelled safely"):
            service.download_artifact(source, artifact, **kwargs)
    elif status != 200:
        with pytest.raises(UpdateServiceError, match="unexpected download response status"):
            service.download_artifact(source, artifact, **kwargs)
    else:
        result = service.download_artifact(source, artifact, **kwargs)
        assert result.read_bytes() == payload
        assert not part.exists()

    assert requests == ["bytes=3-"]
    assert response.closed
    if cancel or status != 200:
        assert part.read_bytes() == payload[:3]
        assert not (tmp_path / artifact.name).exists()
