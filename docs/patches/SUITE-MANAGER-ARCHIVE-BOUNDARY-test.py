from pathlib import Path
from unittest.mock import patch
import pytest

from suite_core.discovery import manager_runtime_detached_admission as detached
from suite_core.discovery.component_staging import MAX_ARCHIVE


def test_manager_archive_cap_refuses_before_hash_or_parse(tmp_path):
    package = tmp_path / "inert-full.nupkg"
    with package.open("xb") as stream:
        stream.truncate(MAX_ARCHIVE + 1)
    with patch.object(detached, "sha256_file", side_effect=AssertionError("opened oversized file")) as hashed:
        with pytest.raises(ValueError, match="archive_size"):
            detached.produce_detached_inventory(package, inventory_profile=detached.PROFILE,
                expected_version="0.5.1-alpha.1", expected_channel="beta")
        hashed.assert_not_called()
    with package.open("r+b") as stream:
        stream.truncate(MAX_ARCHIVE)
    with patch.object(detached, "sha256_file", side_effect=RuntimeError("within archive size bound")) as hashed:
        with pytest.raises(RuntimeError, match="within archive size bound"):
            detached.produce_detached_inventory(package, inventory_profile=detached.PROFILE,
                expected_version="0.5.1-alpha.1", expected_channel="beta")
        hashed.assert_called_once_with(package)
