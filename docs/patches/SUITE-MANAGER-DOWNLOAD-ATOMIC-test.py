from hashlib import sha256
from pathlib import Path

import pytest

from core.application_update import ApplicationUpdateService, ReleaseAssetSource
from release_contract import ReleaseArtifact


def test_failed_promotion_preserves_previous_download_and_verified_partial(tmp_path, monkeypatch):
    payload = b"new signed package"
    artifact = ReleaseArtifact("app.zip", "portable-windows-x64",
                               sha256(payload).hexdigest(), len(payload), "0" * 64)
    source = ReleaseAssetSource(artifact.name, "https://example.invalid/app.zip", len(payload))
    complete = tmp_path / artifact.name
    part = tmp_path / "app.zip.part"
    complete.write_bytes(b"previous completed package")
    part.write_bytes(payload)

    def unexpected_request(*args, **kwargs):
        pytest.fail("Complete retained bytes must be verified locally")

    def failed_replace(path, target):
        assert path == part and target == complete
        raise PermissionError("destination busy")

    service = ApplicationUpdateService(tmp_path, "0.10.0", opener=unexpected_request)
    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", failed_replace)
        with pytest.raises(PermissionError, match="destination busy"):
            service.download_artifact(source, artifact, cache_directory=tmp_path)

    assert complete.read_bytes() == b"previous completed package"
    assert part.read_bytes() == payload
    assert service.download_artifact(source, artifact, cache_directory=tmp_path) == complete
    assert complete.read_bytes() == payload
    assert not part.exists()
