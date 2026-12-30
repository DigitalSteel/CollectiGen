"""Typed Manager tag-caption actions over a synthetic install.

Source-synthetic evidence only: the status/prepare surface reads and writes a
task-owned synthetic caption root, never Program Files, model weights, user
libraries or the public release feed. The explicit license confirmation gate
mirrors `suite_core/manager/caption_components_ui.py:90-96`.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.ai_interrogation import (  # noqa: E402
    JOYCAPTION_MODEL, MODEL_ACQUISITIONS, WD_EVA02_MODEL,
)
from suite_core.manager import agent_commands as commands  # noqa: E402
from suite_core.manager.assistant_discovery import (  # noqa: E402
    ACTION_ID, describe_action, public_actions, read_manager_guide,
)
from tools.assistant_guides import load_catalog, render_guides  # noqa: E402

STATUS_ID = "manager.tag-caption.status"
PREPARE_ID = "manager.tag-caption.prepare"
STATE_NAME = commands.TAG_CAPTION_STATE_NAME


def _command(*arguments: str, config: Path) -> tuple[int, dict]:
    completed = subprocess.run(
        [sys.executable, "-B", str(ROOT / "tools/agent_cli.py"),
         "--config", str(config), "--offline", *arguments],
        cwd=str(ROOT), capture_output=True, text=True, check=False,
    )
    payload = json.loads(completed.stdout)
    return completed.returncode, payload


def _config(tmp_path: Path, caption_root: Path | None = None) -> Path:
    payload = {
        "code_root": str(tmp_path / "code"),
        "data_root": str(tmp_path / "data"),
        "host_version": "0.10.3-alpha.1",
        "channel": "beta",
    }
    if caption_root is not None:
        payload["caption_root"] = str(caption_root)
    path = tmp_path / "agent-config.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _synthetic_install(root: Path, *, gpu: bool = True) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    state = root / STATE_NAME
    state.write_text(json.dumps({
        "schema_version": 1,
        "synthetic_only": True,
        "model_id": JOYCAPTION_MODEL,
        "ready": False,
        "components": [{"name": "NVIDIA GPU", "installed": gpu}],
    }), encoding="utf-8")
    return state


def _tree_digest(root: Path) -> dict[str, str]:
    if not root.exists():
        return {}
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(root.rglob("*")) if path.is_file()}


def test_catalog_and_manager_guide_publish_both_typed_actions():
    catalog = load_catalog()
    manager = catalog["components"]["collectigen.suite-manager"]["actions"]
    actions = {action["id"]: action for action in manager}
    for action_id in (STATUS_ID, PREPARE_ID):
        assert action_id in actions
        action = actions[action_id]
        assert action["invocation"] == "typed_tool"
        assert action["support_status"] == "qualification_pending"
        assert ACTION_ID.fullmatch(action_id)
        assert action["example"]["request"].strip()
        assert action["confirmation"].strip()
    assert len(manager) == 3  # manager.component.setup + status + prepare
    assert sum(len(entry["actions"]) for entry in catalog["components"].values()) == 46
    specs = {spec["name"]: spec for spec in commands.COMMAND_SPECS}
    assert specs[STATUS_ID]["mutates"] is False
    assert specs[PREPARE_ID]["mutates"] is True

    manifest = json.loads((ROOT / "suite_core/manager/MODULE_MANIFEST.json").read_bytes())
    guides = render_guides(manifest, catalog)
    guide = json.loads(guides["help/assistant/actions.json"])
    readme = guides["help/assistant/README.md"]
    assert guide["component_id"] == "collectigen.suite-manager"
    assert guide["software_version"] == manifest["software_version"]
    assert [a["id"] for a in guide["actions"]] == [
        "manager.component.setup", STATUS_ID, PREPARE_ID,
    ]
    projected = {a["id"]: a for a in public_actions(guide["actions"])}
    for action_id in (STATUS_ID, PREPARE_ID):
        assert projected[action_id]["invocation"] == "typed_tool"
        assert projected[action_id]["support_status"] == "qualification_pending"
        assert f'<a id="{action_id}"></a>' in readme
        assert f"README.md#{action_id}" in [a["local_help"] for a in guide["actions"]
                                            if a["id"] == action_id]
    report = {"manager": "settings_available", "components": {
        "collectigen.suite-manager": {"version": guide["software_version"],
                                      "resource_readiness": "unknown",
                                      "actions": list(projected.values())}}}
    described = describe_action(report, STATUS_ID)
    assert described["state"] == "described"
    assert described["action"]["invocation"] == "typed_tool"


def test_manager_guide_readback_from_installed_root(tmp_path):
    manifest = json.loads((ROOT / "suite_core/manager/MODULE_MANIFEST.json").read_bytes())
    guides = render_guides(manifest, load_catalog())
    installed = tmp_path / "installed"
    for relative, content in guides.items():
        target = installed / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    manifest_target = installed / "suite_core/manager/MODULE_MANIFEST.json"
    manifest_target.parent.mkdir(parents=True)
    manifest_target.write_text(json.dumps(manifest), encoding="utf-8")
    readback = read_manager_guide(installed)
    assert readback is not None
    version, actions = readback
    assert version == manifest["software_version"]
    assert {action["id"] for action in actions} >= {STATUS_ID, PREPARE_ID}


def test_status_reports_typed_synthetic_readiness_without_writes(tmp_path):
    root = tmp_path / "caption"
    state = _synthetic_install(root)
    before = _tree_digest(root)
    code, result = _command(STATUS_ID, config=_config(tmp_path, root))
    assert code == 0
    assert result["command"] == STATUS_ID
    assert result["action_id"] == STATUS_ID
    assert result["state"] == "ok"
    assert result["synthetic_only"] is True
    assert result["support_status"] == "qualification_pending"
    assert result["ready"] is False
    assert result["hardware_ready"] is True
    assert {row["name"]: row["installed"] for row in result["components"]} == {
        "NVIDIA GPU": True, "caption runtime": False, "model weights": False,
    }
    assert result["model_id"] == JOYCAPTION_MODEL
    assert result["license"]["license_name"] == MODEL_ACQUISITIONS[JOYCAPTION_MODEL].license_name
    assert result["license"]["terms_notice"] == MODEL_ACQUISITIONS[JOYCAPTION_MODEL].terms_notice
    assert len(result["review_token"]) == 64
    assert len(result["confirmation_digest"]) == 64
    assert result["write_count"] == 0
    assert state.read_bytes() == json.dumps(json.loads(state.read_text())).encode()
    assert _tree_digest(root) == before


def test_preview_and_license_confirmation_gate(tmp_path):
    root = tmp_path / "caption"
    _synthetic_install(root)
    config = _config(tmp_path, root)
    before = _tree_digest(root)

    code, preview = _command(PREPARE_ID, "preview=true", config=config)
    assert code == 0
    assert preview["mode"] == "preview"
    assert preview["write_count"] == 0
    assert preview["confirmation_field"] == "license_confirmation"
    assert preview["confirmation_digest"] == _command(STATUS_ID, config=config)[1]["confirmation_digest"]
    assert preview["license"]["nvidia_terms_notice"] == commands.CAPTION_NVIDIA_NOTICE
    assert _tree_digest(root) == before

    code, missing = _command(PREPARE_ID, config=config)
    assert code == 1
    assert missing["state"] == "hold"
    assert missing["reason"] == "license_confirmation_required"
    assert _tree_digest(root) == before

    code, wrong = _command(PREPARE_ID, "license_confirmation=deadbeef", config=config)
    assert code == 1
    assert wrong["state"] == "hold"
    assert wrong["reason"] == "license_confirmation_mismatch"
    assert _tree_digest(root) == before

    code, acquired = _command(
        PREPARE_ID, f"license_confirmation={preview['confirmation_digest']}", config=config)
    assert code == 0
    assert acquired["mode"] == "acquire"
    assert acquired["confirmation_verified"] is True
    assert acquired["write_count"] == 1
    assert acquired["artifacts"] == [str(root / STATE_NAME)]
    assert (root / STATE_NAME).is_file()

    code, status = _command(STATUS_ID, config=config)
    assert code == 0
    assert status["ready"] is True
    assert all(row["installed"] for row in status["components"])
    assert status["model_id"] == JOYCAPTION_MODEL
    assert status["write_count"] == 0


def test_confirmation_is_pinned_to_review_state_and_gpu_gate(tmp_path):
    root = tmp_path / "caption"
    _synthetic_install(root)
    config = _config(tmp_path, root)
    digest = _command(STATUS_ID, config=config)[1]["confirmation_digest"]

    # Changing the reviewed synthetic state invalidates the prior confirmation.
    (root / STATE_NAME).write_text(json.dumps({
        "schema_version": 1, "synthetic_only": True, "model_id": JOYCAPTION_MODEL,
        "ready": False, "review_note": "changed",
        "components": [{"name": "NVIDIA GPU", "installed": True}],
    }), encoding="utf-8")
    code, stale = _command(PREPARE_ID, f"license_confirmation={digest}", config=config)
    assert code == 1
    assert stale["state"] == "hold"
    assert stale["reason"] == "license_confirmation_mismatch"
    assert set(_tree_digest(root)) == {STATE_NAME}

    # A fresh review on a root without NVIDIA GPU still refuses acquisition.
    no_gpu = tmp_path / "no-gpu"
    _synthetic_install(no_gpu, gpu=False)
    state = no_gpu / STATE_NAME
    before = state.read_bytes()
    fresh = _command(STATUS_ID, config=_config(tmp_path, no_gpu))[1]
    assert fresh["hardware_ready"] is False
    code, held = _command(PREPARE_ID, f"license_confirmation={fresh['confirmation_digest']}",
                          config=_config(tmp_path, no_gpu))
    assert code == 1
    assert held["state"] == "hold"
    assert held["reason"] == "nvidia_gpu_required"
    assert state.read_bytes() == before


def test_wd_model_terms_and_root_scope_guards(tmp_path):
    root = tmp_path / "caption"
    _synthetic_install(root)
    config = _config(tmp_path, root)
    code, status = _command(STATUS_ID, "model_id=" + WD_EVA02_MODEL, config=config)
    assert code == 0
    assert status["model_id"] == WD_EVA02_MODEL
    assert status["license"]["license_name"] == MODEL_ACQUISITIONS[WD_EVA02_MODEL].license_name

    code, unknown = _command(STATUS_ID, "model_id=not/a/model", config=config)
    assert code == 1 and unknown["reason"] == "unknown_caption_model"
    code, missing = _command(STATUS_ID, config=_config(tmp_path))
    assert code == 1 and missing["reason"] == "caption_root_required"
    code, outside = _command(STATUS_ID, "caption_root=C:/Program Files/CollectiGen-Suite",
                             config=config)
    assert code == 1 and outside["reason"] == "caption_root_out_of_scope"


def test_assistant_mcp_exposes_both_typed_action_tools(tmp_path):
    mcp_fastmcp = pytest.importorskip("mcp.server.fastmcp")
    from tools import assistant_mcp

    root = tmp_path / "caption"
    _synthetic_install(root)
    config = _config(tmp_path, root)
    console = tmp_path / "CollectiGenAssist.exe"
    console.write_bytes(b"synthetic console placeholder")
    settings = tmp_path / "settings.json"
    settings.write_text("{}", encoding="utf-8")
    server = assistant_mcp.create_server(console, settings, ROOT, action_config=config)
    tools = {tool.name: tool for tool in server._tool_manager.list_tools()}
    assert "collectigen_tag_caption_status" in tools
    assert "collectigen_tag_caption_prepare" in tools
    assert tools["collectigen_tag_caption_status"].annotations.readOnlyHint is True
    assert tools["collectigen_tag_caption_prepare"].annotations.readOnlyHint is False

    import anyio

    async def invoke():
        status_content, status_structured = await server.call_tool(
            "collectigen_tag_caption_status", {})
        status = status_structured if isinstance(status_structured, dict) else json.loads(status_content[0].text)
        preview_content, preview_structured = await server.call_tool(
            "collectigen_tag_caption_prepare", {"preview": True})
        preview = preview_structured if isinstance(preview_structured, dict) else json.loads(preview_content[0].text)
        return status, preview

    status, preview = anyio.run(invoke)
    assert status["command"] == STATUS_ID
    assert status["model_id"] == JOYCAPTION_MODEL
    assert status["write_count"] == 0
    assert preview["command"] == PREPARE_ID
    assert preview["mode"] == "preview"
    assert preview["confirmation_digest"] == status["confirmation_digest"]
    assert _tree_digest(root) == {STATE_NAME: hashlib.sha256((root / STATE_NAME).read_bytes()).hexdigest()}

    async def refuse():
        content, structured = await server.call_tool(
            "collectigen_tag_caption_prepare", {"preview": False})
        return structured if isinstance(structured, dict) else json.loads(content[0].text)

    refusal = anyio.run(refuse)
    assert refusal["state"] == "hold"
    assert refusal["reason"] == "license_confirmation_required"
