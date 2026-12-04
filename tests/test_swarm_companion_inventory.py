from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json

import pytest

from core.swarm_companion_inventory import (
    API_PIN, COMPANION_VERSION, MAX_BYTES, PATH_PROVENANCE, ROUTE, SCHEMA, UNAVAILABLE,
    review_companion_inventory, validate_inventory,
)

SERVER = "eb87b951-6cd0-49fc-ae52-a4bf9b0883a1"
MODULE = "669532c6-f579-465b-8d0d-4ce84a2177a0"
NONCE = "c" * 32
NOW = datetime(2026, 9, 17, 12, tzinfo=timezone.utc)


def inventory():
    return {
        "schema": SCHEMA, "companion_version": COMPANION_VERSION, "api_pin": API_PIN,
        "nonce": NONCE, "server_id": SERVER, "captured_at": NOW.isoformat(),
        "process": {"pid": 123, "started_at": (NOW - timedelta(hours=1)).isoformat()},
        "paths": {key: {"value": f"D:/synthetic/{key}", "provenance": PATH_PROVENANCE}
                  for key in ("data", "settings", "backends")},
        "extensions": [{"name": "Synthetic", "reported_version": None, "module_id": MODULE}],
        "backends": [{"id": 1, "type": "synthetic", "status": "RUNNING", "enabled": True,
                      "module_id": MODULE, "native_version": None}],
        "source_identity": None,
    }


class Transport:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def post(self, route, body, **limits):
        self.calls.append((route, body, limits))
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def review(payload):
    return review_companion_inventory(Transport(payload), {"session_id": "s", "server_id": SERVER},
                                      now=NOW, nonce=NONCE)


def test_fresh_inventory_is_bounded_display_only_and_does_not_mutate_payload():
    payload = inventory()
    before = deepcopy(payload)
    transport = Transport(payload)
    lines = review_companion_inventory(transport, {"session_id": "s", "server_id": SERVER},
                                       now=NOW, nonce=NONCE)
    assert "PID 123" in "\n".join(lines)
    assert "native backend versions: unavailable" in lines[-1]
    assert "not a backup target" in lines[3]
    assert payload == before
    assert transport.calls == [(ROUTE, {"session_id": "s", "nonce": NONCE},
                                {"timeout": 2, "max_bytes": MAX_BYTES})]


@pytest.mark.parametrize("path,value", [
    (("schema",), "future"), (("companion_version",), "9"), (("api_pin",), "other"),
    (("nonce",), "d" * 32), (("server_id",), MODULE), (("source_identity",), "unproven"),
    (("captured_at",), "2026-09-17T12:00:00"),
    (("captured_at",), (NOW - timedelta(seconds=31)).isoformat()),
    (("captured_at",), (NOW + timedelta(seconds=6)).isoformat()),
    (("captured_at",), "2026-09-17T13:00:00+01:00"),
    (("process", "pid"), True), (("process", "pid"), 0), (("process", "pid"), 2**31),
    (("process", "started_at"), (NOW + timedelta(seconds=1)).isoformat()),
    (("paths", "data", "value"), "relative/path"),
    (("paths", "data", "value"), "D:/" + "x" * 2048),
    (("paths", "data", "value"), "D:/bad\nInjected report"),
    (("paths", "data", "provenance"), "configured-value"),
    (("extensions", 0, "name"), "x" * 257),
    (("extensions", 0, "module_id"), "not-a-module"),
    (("extensions", 0, "reported_version"), {"secret": "x"}),
    (("backends", 0, "id"), True), (("backends", 0, "enabled"), "yes"),
    (("backends", 0, "native_version"), "inferred"),
    (("backends", 0, "status"), "good\u202eevil"),
])
def test_rejects_entire_inventory_without_partial_identity_or_errors(path, value):
    payload = inventory()
    target = payload
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    assert review(payload) == [UNAVAILABLE]


@pytest.mark.parametrize("location", [(), ("process",), ("paths",), ("paths", "data"),
                                      ("extensions", 0), ("backends", 0)])
def test_unknown_fields_are_rejected_not_silently_projected(location):
    payload = inventory()
    target = payload
    for key in location:
        target = target[key]
    target["prompt"] = "private-unexpected-payload"
    assert review(payload) == [UNAVAILABLE]


@pytest.mark.parametrize("kind", ["extensions", "backends"])
def test_rejects_duplicate_and_excessive_rows(kind):
    payload = inventory()
    payload[kind] *= 2
    assert review(payload) == [UNAVAILABLE]
    payload[kind] *= 33
    assert review(payload) == [UNAVAILABLE]


def test_rejects_total_bytes_even_with_valid_individual_string_and_item_limits():
    payload = inventory()
    payload["extensions"] = [{"name": f"{i}" + "x" * 250, "reported_version": "v" * 256,
                               "module_id": MODULE} for i in range(64)]
    payload["backends"] = [{**payload["backends"][0], "id": i, "type": "t" * 256,
                             "status": "s" * 256} for i in range(64)]
    assert len(json.dumps(payload).encode()) > MAX_BYTES
    assert review(payload) == [UNAVAILABLE]


@pytest.mark.parametrize("response", [None, [], {}, TimeoutError("sensitive error"),
                                      PermissionError("denied"), {"error": "not installed"}])
def test_absent_denied_malformed_and_slow_optional_companion_keep_stock_fallback(response):
    assert review(response) == [UNAVAILABLE]


def test_unknown_paths_and_versions_stay_unknown_and_empty_inventory_is_valid():
    payload = inventory()
    payload["paths"]["settings"]["value"] = None
    payload["extensions"] = []
    payload["backends"] = []
    assert validate_inventory(payload, server_id=SERVER, nonce=NONCE, now=NOW) is payload
    assert "Effective runtime settings path: unavailable" in "\n".join(review(payload))


def test_generated_challenge_is_fresh_for_each_request():
    transport = Transport({})
    session = {"session_id": "s", "server_id": SERVER}
    review_companion_inventory(transport, session)
    review_companion_inventory(transport, session)
    assert transport.calls[0][1]["nonce"] != transport.calls[1][1]["nonce"]
