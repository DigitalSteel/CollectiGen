"""The Manager Krea report must keep package inspection bounded on read-back."""
import pytest

from core.krea_training_compatibility import KreaTrainingCompatibilityService
from core.training_package import TrainingPackageVerificationLimits
from test_krea_training_compatibility import adapter_package


def test_krea_readback_stops_before_model_resolution_when_package_exceeds_budget(tmp_path, monkeypatch):
    result, registry, _ = adapter_package(tmp_path)
    package = result.destination
    before = {path.relative_to(package): path.read_bytes() for path in package.rglob("*") if path.is_file()}

    def unexpected_resolution(*args, **kwargs):
        pytest.fail("A package outside the review budget must not reach model resolution")

    monkeypatch.setattr(registry, "resolve", unexpected_resolution)
    with pytest.raises(ValueError, match="exceeds the review limits"):
        KreaTrainingCompatibilityService().report(
            result.verification, registry, limits=TrainingPackageVerificationLimits(manifest_bytes=1))
    assert {path.relative_to(package): path.read_bytes() for path in package.rglob("*") if path.is_file()} == before
