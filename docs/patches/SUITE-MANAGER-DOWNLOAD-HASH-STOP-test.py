from hashlib import sha256
from itertools import count

import pytest

from core.application_update import ApplicationUpdateService, ReleaseAssetSource
from release_contract import ReleaseArtifact


def test_stop_during_final_hash_keeps_complete_partial_for_verified_retry(tmp_path):
    payload = b"x" * (1024 * 1024 + 1)
    artifact = ReleaseArtifact("app.zip", "portable-windows-x64",
                               sha256(payload).hexdigest(), len(payload), "0" * 64)
    source = ReleaseAssetSource(artifact.name, "https://example.invalid/app.zip", len(payload))
    part = tmp_path / "app.zip.part"
    part.write_bytes(payload)

    def unexpected_request(*args, **kwargs):
        pytest.fail("A complete partial must be verified locally")

    service = ApplicationUpdateService(tmp_path, "0.10.0", opener=unexpected_request)
    checks = count()
    with pytest.raises(InterruptedError, match="artifact verification was cancelled"):
        service.download_artifact(source, artifact, cache_directory=tmp_path,
                                  should_cancel=lambda: next(checks) >= 3)

    assert list(tmp_path.iterdir()) == [part]
    assert part.read_bytes() == payload
    complete = service.download_artifact(source, artifact, cache_directory=tmp_path)
    assert complete.read_bytes() == payload
    assert not part.exists()
