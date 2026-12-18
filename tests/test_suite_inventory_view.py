"""Inventory projection contracts using synthetic observations only."""
from datetime import datetime, timedelta, timezone

from suite_core.backend_contracts import (
    ApplicationId,
    BackendId,
    ConnectionId,
    HostId,
    ResourceGroup,
    ResourceGroupId,
    ResourceTelemetry,
    StableId,
)
from suite_core.inventory_view import DetectionState, HardwareObservation, compose_inventory
from suite_core.registry.status_view import ConfiguredConnection, ResourceSnapshot, SnapshotStore


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
OWNER = ApplicationId("synthetic-owner")
HOST = HostId("synthetic-host")
TTL = timedelta(seconds=30)


def test_empty_inventory_is_unknown_not_zero():
    report = compose_inventory(OWNER, now=NOW).to_mapping()

    assert report["hosts"] == []
    assert report["hardware_observations"] == []
    assert report["free_capacity_known"] is False


def test_hardware_observation_expires_without_losing_its_history():
    hardware = HardwareObservation(
        OWNER, HOST, StableId("sample"), StableId("source"), NOW, TTL,
        DetectionState.OBSERVED, "gpu", "Synthetic GPU", 8 * 1024**3,
    )
    at_expiry = compose_inventory(OWNER, hardware=(hardware,), now=NOW + TTL).to_mapping()
    fresh, = at_expiry["hardware_observations"]
    assert fresh["detected_current"] is True
    assert fresh["current_total_memory_bytes"] == hardware.total_memory_bytes

    after_expiry = compose_inventory(
        OWNER, hardware=(hardware,), now=NOW + TTL + timedelta(seconds=1)
    ).to_mapping()
    stale, = after_expiry["hardware_observations"]
    assert stale["detected_current"] is None
    assert stale["current_total_memory_bytes"] is None
    assert stale["retained_total_memory_bytes"] == hardware.total_memory_bytes


def test_two_connections_to_one_verified_device_do_not_double_count_it():
    group = ResourceGroup(ResourceGroupId("shared"), HOST, StableId("physical-device"), True)
    connections = tuple(
        ConfiguredConnection(OWNER, BackendId(name), ConnectionId(name), HOST, (group,))
        for name in ("channel-a", "channel-b")
    )
    store = SnapshotStore(connections)
    telemetry = ResourceTelemetry(
        group.id, NOW, TTL, free_vram_bytes=123, total_vram_bytes=456,
        active_jobs=1, queued_jobs=0,
    )
    store.observe_resource(ResourceSnapshot(telemetry, StableId("sample")), NOW)

    report = compose_inventory(OWNER, store.rows(OWNER, NOW), now=NOW).to_mapping()
    host, = report["hosts"]
    assert len(host["connections"]) == 2
    assert all(row["resource_group_refs"] == [group.id.value] for row in host["connections"])
    device, = host["resources"]
    assert device["group_id"] == group.id.value
    assert device["busy"] is True
    assert report["free_capacity_known"] is False
