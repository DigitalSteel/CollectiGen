"""Exercise the selected-package verifier without filesystem or launch authority."""
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import PureWindowsPath
from types import SimpleNamespace

import pytest

from suite_core.backend_contracts import CapabilityId
from suite_core.installation import (
    ComponentKind,
    InstalledComponent,
    InstallationId,
    InstallationRegistry,
    InterfaceBinding,
    LocalInventory,
)
from suite_core.manager.host_contracts import ARGV, COMPONENT, OWNER, DeploymentBinding, LaunchPlan
from suite_core.manager.selected_package_launch import ReviewedPackageLaunch, SelectedPackageVerifier


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _reviewed_selection():
    suite_root = PureWindowsPath(r"D:\Synthetic")
    root = suite_root / "Apps/encyclopedia"
    program = suite_root / "Runtimes/python.exe"
    archive = suite_root / "Evidence/package.zip"
    source = suite_root / "Evidence/source.json"
    manifest = "suite_core/encyclopedia/MODULE_MANIFEST.json"
    entrypoint = "suite_core/encyclopedia/__main__.py"
    item = InstalledComponent(
        InstallationId("selected-a"), COMPONENT, "0.1.0-alpha.5", ComponentKind.APP,
        frozenset({CapabilityId("tag-lookup")}), (InterfaceBinding("snapshot_interface_version", 2),),
        LocalInventory("Apps/encyclopedia", manifest, "a" * 64),
    )
    payload = ((manifest, "a" * 64), (entrypoint, "b" * 64))
    deployment = DeploymentBinding(
        COMPONENT, item.software_version, str(root), str(program), "c" * 64, "d" * 64, payload, ARGV,
    )
    plan = LaunchPlan(
        COMPONENT, OWNER, str(root), str(program), ARGV, deployment.archive_pin, "b" * 64, "e" * 64,
    )
    pins = tuple((str(root / path), digest) for path, digest in payload) + (
        (str(program), "f" * 64),
        (str(archive), deployment.archive_pin),
        (str(source), deployment.source_plan_pin),
    )
    return ReviewedPackageLaunch(
        item, str(suite_root), deployment, plan, str(archive), str(source), pins, (), NOW,
        "synthetic review A",
    )


@pytest.mark.parametrize("change", [False, True], ids=["same-selection", "changed-selection"])
def test_manager_returns_receipt_only_for_current_selection(change):
    selected = _reviewed_selection()
    other = replace(
        selected,
        installation=replace(selected.installation, installation_id=InstallationId("selected-b")),
        review_reference="synthetic review B",
    )
    receipt = SimpleNamespace(
        plan=selected.plan, observed_at=NOW, pins=selected.verification_pins,
        links=selected.verification_links,
    )

    class Registry:
        def read(self):
            return InstallationRegistry((selected.installation, other.installation))

    class Observer:
        def verify(self, timestamp):
            assert timestamp == NOW
            if change:
                # Change only the selection while the observation is in flight.
                verifier.selection = other
            return receipt

    verifier = SelectedPackageVerifier(
        enabled=True, selection=selected, registry_reader=Registry(), observer=Observer(),
    )

    if change:
        with pytest.raises(ValueError, match="^reviewed_selection_changed$"):
            verifier.verify(NOW)
    else:
        assert verifier.verify(NOW) is receipt
