import hashlib
import io
from email.message import Message

import pytest

from core.application_update import ApplicationUpdateService, ReleaseAssetSource, UpdateServiceError
from release_contract import ReleaseArtifact


@pytest.mark.parametrize("offset", [0, 3])
def test_component_transfer_never_writes_beyond_signed_size_and_retries(tmp_path, offset):
    payload = b"signed payload"
    artifact = ReleaseArtifact("application.zip", "portable-windows-x64",
                               hashlib.sha256(payload).hexdigest(), len(payload), "0" * 64)
    source = ReleaseAssetSource(artifact.name, "https://example.invalid/application.zip", len(payload))
    cache = tmp_path / "cache"
    cache.mkdir()
    part = cache / "application.zip.part"
    if offset:
        part.write_bytes(payload[:offset])

    class Response(io.BytesIO):
        status = 206 if offset else 200

        def __init__(self, data):
            super().__init__(data)
            self.headers = Message()
            if offset:
                self.headers["Content-Range"] = f"bytes {offset}-{len(payload) - 1}/{len(payload)}"

        def getcode(self):
            return self.status

        def read(self, size):
            requested.append(size)
            return super().read(size)

    requested = []
    service = ApplicationUpdateService(tmp_path, "0.10.0",
        opener=lambda *_args, **_kwargs: Response(payload[offset:] + b"overflow"))
    with pytest.raises(UpdateServiceError, match="exceeds its signed size"):
        service.download_artifact(source, artifact, cache_directory=cache)
    assert part.read_bytes() == payload[:offset]
    assert requested == [len(payload) - offset + 1]
    assert not (cache / artifact.name).exists()

    service.opener = lambda *_args, **_kwargs: Response(payload[offset:])
    result = service.download_artifact(source, artifact, cache_directory=cache)
    assert result.read_bytes() == payload
    assert not part.exists()
