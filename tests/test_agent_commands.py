"""Headless end-to-end checks for the actionable agent command surface.

Fixtures reuse the repository's disposable signing key and the stock
transport/staging helpers. Nothing here installs into Program Files, signs
with a production key, or starts a native process.
"""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from time import monotonic, sleep
from urllib.parse import quote
import zipfile

import pytest

from core.background_jobs import BackgroundJobManager
from suite_core.discovery.component_staging import (
    INVENTORY, active, active_token, create_disposable_root,
)
from suite_core.installation import ComponentId
from suite_core.manager import agent_commands as commands
from suite_core.tests.test_component_staging import TRUST, sign

ID = "collectigen.media-organizer"
VERSION = "0.7.0-alpha.18"
API = "https://api.github.com/repos/DigitalSteel/CollectiGen/releases?per_page=20&page="


def inventory_for(version, contents):
    return json.dumps({
        "schema_version": 1, "component_id": ID, "software_version": version,
        "platform": {"os": "windows", "architecture": "x86_64"},
        "runtime_kind": "frozen-portable",
        "files": [{"path": name, "size_bytes": len(data), "sha256": sha256(data).hexdigest()}
                  for name, data in contents.items()],
    }, sort_keys=True, separators=(",", ":")).encode()


class Response(BytesIO):
    status = 200

    def getcode(self):
        return self.status


class Feed:
    def __init__(self):
        self.resources = {}
        self.rows = []
        self.calls = []

    def add(self, *, tamper_signature=False, metadata_names=None, version=None):
        version = version or VERSION
        manifest_name, signature_name = metadata_names or (
            "collectigen-release.json", "collectigen-release.json.sig")
        contents = {"bin/organizer.txt": b"INERT SYNTHETIC ORGANIZER; NOT EXECUTABLE"}
        inventory = inventory_for(version, contents)
        archive = BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr(INVENTORY, inventory)
            for name, data in contents.items():
                z.writestr(name, data)
        payload = archive.getvalue()
        tag = ID + "/v" + version
        base = "https://github.com/DigitalSteel/CollectiGen/releases/download/" + quote(tag, safe="") + "/"
        name = "media-organizer-" + version + ".zip"
        message = {
            "schema_version": 1, "product": "collectigen", "component_id": ID,
            "version": version, "channel": "beta", "published_at": "2026-12-07T00:00:00Z",
            "supported_from": "0.7.0-alpha.1", "release_notes": "SIGNED: agent command fixture.",
            "platform": {"os": "windows", "architecture": "x86_64"},
            "artifacts": [{"name": name, "kind": "component-package", "size_bytes": len(payload),
                           "sha256": sha256(payload).hexdigest(),
                           "portable_manifest_sha256": sha256(inventory).hexdigest()}],
        }
        m = json.dumps(message, sort_keys=True, separators=(",", ":")).encode()
        s = sign(m)
        if tamper_signature:
            s = json.loads(s.decode())
            s["signature"] = "A" * len(s["signature"])
            s = json.dumps(s, sort_keys=True, separators=(",", ":")).encode()
        self.resources[base + manifest_name] = m
        self.resources[base + signature_name] = s
        self.resources[base + name] = payload
        self.rows.append({
            "tag_name": tag, "prerelease": True, "draft": False, "name": "UNTRUSTED",
            "body": "UNTRUSTED",
            "assets": [{"name": n, "size": len(self.resources[base + n]),
                        "browser_download_url": base + n}
                       for n in (manifest_name, signature_name, name)],
        })
        return self

    def __call__(self, request, timeout):
        url = request.full_url
        self.calls.append(url)
        if url.startswith(API):
            page = int(url[len(API):])
            data = json.dumps(self.rows[(page - 1) * 20:page * 20],
                              sort_keys=True, separators=(",", ":")).encode()
        else:
            data = self.resources[url]
        return Response(data)


@pytest.fixture
def suite(tmp_path):
    root = create_disposable_root(tmp_path / "suite")
    data = tmp_path / "data"
    data.mkdir()
    return root, data


def context(suite, feed=None, *, workers=None, manager=None):
    root, data = suite
    return commands.AgentContext(
        code_root=root, data_root=data, opener=feed,
        trust_bytes=TRUST, trust_sha256=sha256(TRUST).hexdigest(),
        host_version="0.10.2-alpha.5", channel="beta",
        job_manager=manager if manager is not None else BackgroundJobManager(),
        job_workers=workers or {},
    )


def test_help_reports_the_actionable_command_surface(suite):
    response = commands.dispatch(context(suite), "help")
    assert response["state"] == "ok"
    names = {row["name"]: row for row in response["commands"]}
    assert {"list-offers", "install", "job-start", "job-stop", "job-status",
            "installed", "updates"} <= set(names)
    assert names["install"]["mutates"] is True
    assert names["list-offers"]["mutates"] is False


def test_list_offers_is_headless_and_reports_a_signed_offer(suite):
    feed = Feed().add()
    response = commands.dispatch(context(suite, feed), "list-offers",
                                 {"component_id": ID, "channel": "beta"})
    assert response["state"] == "ok" and response["count"] == 1
    offer = response["offers"][0]
    assert offer["component_id"] == ID and offer["version"] == VERSION
    assert offer["operation"] == "install" and offer["channel"] == "beta"
    assert offer["verification"] == "required"
    assert "collectigen-release.json" in offer["asset_names"]
    assert offer["production_install_authorized"] is False


def test_install_stages_only_signed_offers_and_reports_installed_version(suite):
    feed = Feed().add()
    ctx = context(suite, feed)
    empty = commands.dispatch(ctx, "installed")
    assert empty["state"] == "ok" and empty["count"] == 0

    held = commands.dispatch(ctx, "install", {"component_id": ID, "version": VERSION})
    assert held["state"] == "hold" and held["reason"] == "explicit_approval_and_idle_required"

    installed = commands.dispatch(ctx, "install", {
        "component_id": ID, "version": VERSION, "approve": True, "idle": True})
    assert installed["state"] == "installed", installed
    assert installed["target"]["component_id"] == ID
    assert installed["target"]["version"] == VERSION

    root = ctx.code_root
    active_record = json.loads((root / "State" / ID / "active.json").read_text())
    assert active_record == installed["target"]
    directory = root / active_record["directory"]
    assert (directory / "bin" / "organizer.txt").read_bytes() == b"INERT SYNTHETIC ORGANIZER; NOT EXECUTABLE"

    verified = commands.dispatch(ctx, "installed")
    assert verified["state"] == "ok" and verified["count"] == 1
    assert verified["components"][0]["state"] == "verified"
    assert verified["components"][0]["version"] == VERSION

    updates = commands.dispatch(ctx, "updates", {"component_id": ID})
    assert updates["state"] == "ok"
    assert updates["components"][0]["current_version"] == VERSION
    assert updates["components"][0]["available"] is False


def test_bad_signature_never_stages_anything(suite):
    feed = Feed().add(tamper_signature=True)
    ctx = context(suite, feed)
    response = commands.dispatch(ctx, "install", {
        "component_id": ID, "version": VERSION, "approve": True, "idle": True})
    assert response["state"] == "hold"
    assert not (ctx.code_root / "Apps" / ID).exists()


def test_jobs_start_report_and_stop_without_a_gui(tmp_path):
    manager = BackgroundJobManager()

    def tagging(job):
        job.update(0, 3, "queued work")
        for index in range(1, 4):
            if job.cancel_requested:
                return "cancelled"
            job.update(index, 3, "tagging")
        return "tagged"

    def slow(job):
        while not job.cancel_requested:
            job.update(0, 1, "running")
        return "stopped"

    ctx = context((tmp_path / "suite", tmp_path / "data"),
                  workers={"organizer.tagging": tagging, "organizer.slow": slow},
                  manager=manager)
    started = commands.dispatch(ctx, "job-start", {"kind": "organizer.tagging"})
    assert started["state"] == "started"
    job_id = started["job"]["job_id"]
    deadline = monotonic() + 5
    while manager.get(job_id).state in {"queued", "running"} and monotonic() < deadline:
        sleep(0.01)
    assert manager.get(job_id).state == "complete"
    assert manager.get(job_id).current == 3

    status = commands.dispatch(ctx, "job-status", {"job_id": job_id})
    assert status["state"] == "ok" and status["jobs"][0]["state"] == "complete"

    slow_start = commands.dispatch(ctx, "job-start", {"kind": "organizer.slow"})
    slow_id = slow_start["job"]["job_id"]
    stopped = commands.dispatch(ctx, "job-stop", {"job_id": slow_id})
    assert stopped["state"] == "stop_requested"
    assert commands.dispatch(ctx, "job-status", {"job_id": slow_id})["jobs"][0]["state"] in {
        "running", "cancelled"}
    manager.shutdown(wait=True)

    missing = commands.dispatch(ctx, "job-start", {"kind": "organizer.unknown"})
    assert missing["state"] == "worker_unavailable"


def test_component_specific_metadata_names_reach_signed_discovery(suite):
    names = ("release-manifest.json", "release-manifest.json.sig")
    feed = Feed().add(metadata_names=names)
    ctx = context(suite, feed)
    ctx.metadata_names[ID] = names
    response = commands.dispatch(ctx, "install", {
        "component_id": ID, "version": VERSION, "approve": True, "idle": True})
    assert response["state"] == "installed", response
    assert commands.dispatch(ctx, "installed")["components"][0]["state"] == "verified"


def test_list_offers_without_trust_or_transport_is_a_hold(suite):
    root, data = suite
    bare = commands.AgentContext(code_root=root, data_root=data)
    response = commands.dispatch(bare, "list-offers")
    assert response["state"] == "hold" and response["reason"] == "explicit_network_transport_required"


def test_updates_consumes_projected_locator_offers_for_verified_component(suite):
    """A projected locator offer must not be handed to _offer_json (.release)."""
    feed = Feed().add()
    ctx = context(suite, feed)
    installed = commands.dispatch(ctx, "install", {
        "component_id": ID, "version": VERSION, "approve": True, "idle": True})
    assert installed["state"] == "installed", installed

    newer = "0.7.0-alpha.19"
    feed.add(version=newer)
    response = commands.dispatch(ctx, "updates", {"component_id": ID})
    assert response["state"] == "ok", response
    assert response["count"] == 1
    row = response["components"][0]
    assert row["component_id"] == ID and row["state"] == "verified"
    assert row["current_version"] == VERSION and row["available"] is True
    assert row["offers"][0]["version"] == newer
    assert row["offers"][0]["operation"] == "update"
    assert row["offers"][0]["verification"] == "required"


def test_list_offers_holds_when_the_feed_release_is_already_installed(suite):
    """The empty case found against the live feed: alpha.18 is the head, already installed."""
    feed = Feed().add()
    ctx = context(suite, feed)
    installed = commands.dispatch(ctx, "install", {
        "component_id": ID, "version": VERSION, "approve": True, "idle": True})
    assert installed["state"] == "installed", installed

    response = commands.dispatch(ctx, "list-offers", {"component_id": ID})
    assert response["state"] == "hold", response
    assert response["offers"] == [] and response["count"] == 0
    assert response["reason"] == "no_newer_release"
    hold = response["holds"][0]
    assert hold["component_id"] == ID and hold["current_version"] == VERSION
    assert hold["feed_versions"] == [VERSION]


def test_list_offers_holds_when_no_release_matches_the_component(suite):
    feed = Feed().add()
    other = "collectigen.no-such-component"
    response = commands.dispatch(context(suite, feed), "list-offers",
                                 {"component_id": other})
    assert response["state"] == "hold", response
    assert response["reason"] == "component_not_in_release_feed"
    assert response["offers"] == [] and response["count"] == 0
    assert response["holds"][0]["component_id"] == other


def test_list_offers_ok_has_an_explicit_empty_hold_list(suite):
    feed = Feed().add()
    response = commands.dispatch(context(suite, feed), "list-offers",
                                 {"component_id": ID})
    assert response["state"] == "ok" and response["count"] == 1
    assert response["holds"] == []


def test_no_unexpected_exception_escapes_dispatch(monkeypatch, suite):
    def boom(*args, **kwargs):
        raise AttributeError("'dict' object has no attribute 'release'")

    monkeypatch.setattr(commands, "_locator_offers", boom)
    ctx = context(suite)
    for command in ("updates", "list-offers"):
        response = commands.dispatch(ctx, command)
        assert response["schema_version"] == 1
        assert response["state"] == "hold", response
        assert response["error_type"] == "AttributeError"
        assert response["unexpected"] is True


def test_cli_prints_typed_json_when_dispatch_fails(monkeypatch, suite, tmp_path, capsys):
    from tools import agent_cli

    config = tmp_path / "agent-config.json"
    config.write_text(json.dumps({"code_root": str(suite[0]),
                                  "data_root": str(suite[1])}), encoding="utf-8")

    def boom(*args, **kwargs):
        raise AttributeError("simulated projection failure")

    monkeypatch.setattr(agent_cli.commands, "dispatch", boom)
    exit_code = agent_cli.main(["--config", str(config), "updates"])
    printed = capsys.readouterr().out
    assert exit_code == 1 and "Traceback" not in printed
    response = json.loads(printed)
    assert response["schema_version"] == 1 and response["command"] == "updates"
    assert response["state"] == "hold" and response["unexpected"] is True
