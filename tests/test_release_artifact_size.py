"""Signed-size enforcement across the artifact stat-to-read boundary."""
import hashlib
import io
import os
from pathlib import Path

import pytest

from release_contract import ReleaseArtifact, ReleaseContractError, sha256_file, verify_artifact


@pytest.mark.parametrize("replacement", [b"original" + b"x" * 64, b"short"])
def test_signed_size_bounds_artifact_hash_after_initial_stat(tmp_path, monkeypatch, replacement):
    original = b"original"
    path = tmp_path / "artifact.zip"
    path.write_bytes(original)
    artifact = ReleaseArtifact(path.name, "portable", hashlib.sha256(original).hexdigest(),
                               len(original), "")
    observed = []
    open_path = Path.open

    class Replacement(io.BytesIO):
        def read(self, size=-1):
            block = super().read(size)
            observed.append(len(block))
            return block

    def open_replaced(source, mode, *args, **kwargs):
        if source == path and mode == "rb":
            return Replacement(replacement)
        return open_path(source, mode, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", open_replaced)
        with pytest.raises(ReleaseContractError, match="size does not match"):
            verify_artifact(path, artifact)

    assert sum(observed) == min(len(replacement), len(original) + 1)
    assert path.read_bytes() == original
    verify_artifact(path, artifact)
    assert sha256_file(path) == artifact.sha256
    with pytest.raises(InterruptedError):
        verify_artifact(path, artifact, should_cancel=lambda: True)


def test_verification_refuses_same_size_edit_to_already_hashed_bytes(tmp_path):
    original = b"a" * (1024 * 1024) + b"b"
    path = tmp_path / "artifact.zip"
    path.write_bytes(original)
    artifact = ReleaseArtifact(path.name, "portable", hashlib.sha256(original).hexdigest(),
                               len(original), "")
    original_stat = path.stat()
    checks = 0

    def edit_after_first_block():
        nonlocal checks
        checks += 1
        if checks == 2:
            with path.open("r+b") as stream:
                stream.write(b"x")
            os.utime(path, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns + 2_000_000_000))
        return False

    with pytest.raises(ReleaseContractError, match="changed during verification"):
        verify_artifact(path, artifact, should_cancel=edit_after_first_block)
    assert path.read_bytes() == b"x" + original[1:]
    path.write_bytes(original)
    verify_artifact(path, artifact)
