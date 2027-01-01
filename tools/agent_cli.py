"""Headless CLI for the actionable CollectiGen agent command surface.

Every command prints one JSON object. Network access, publisher trust, install
authority and job workers are explicit configuration, never ambient defaults.

Example config (agent-config.json):
  {
    "code_root": "C:/cga-install/suite",
    "data_root": "C:/cga-install/data",
    "trust_file": "C:/Program Files/CollectiGen-Suite/_bootstrap/suite_core/manager/public_release_trust.json",
    "host_version": "0.10.2-alpha.5",
    "channel": "beta",
    "workers": {"organizer.tagging": "my_module:run_tagging"},
    "caption_root": "C:/cga-install/synthetic-caption"
  }
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic, sleep
from urllib.request import urlopen
from uuid import uuid4

# Source checkouts need the repository root on sys.path; an installed Suite
# ships core/suite_core under _bootstrap (and the Manager payload under Apps).
_SOURCE_ROOT = Path(__file__).resolve().parents[1]
for _candidate in (_SOURCE_ROOT, _SOURCE_ROOT / "_bootstrap",
                   _SOURCE_ROOT / "Apps/Manager/current/_internal"):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from core.background_jobs import BackgroundJobManager
from suite_core.discovery.component_staging import create_disposable_root
from suite_core.manager import agent_commands as commands


def _path(value):
    return Path(value).expanduser()


def _failure(command: str, exc: BaseException) -> dict:
    """One typed JSON refusal, even for failures outside command dispatch."""
    text = str(exc).strip() or type(exc).__name__
    return {"schema_version": 1, "command": command, "state": "hold",
            "reason": text[:256], "error_type": type(exc).__name__,
            "unexpected": True}


def build_context(config: dict, *, live: bool = True, job_manager=None):
    code_root = _path(config["code_root"])
    data_root = _path(config["data_root"])
    data_root.mkdir(parents=True, exist_ok=True)
    code_root.mkdir(parents=True, exist_ok=True)
    trust_file = config.get("trust_file")
    trust = Path(trust_file).read_bytes() if trust_file else None
    metadata_names = {}
    trust_by_component = {}
    trust_sha256_by_component = {}
    for component_id, binding in (config.get("components") or {}).items():
        manifest_name = binding.get("manifest_name")
        signature_name = binding.get("signature_name")
        if bool(manifest_name) != bool(signature_name):
            raise ValueError("components require both metadata asset names")
        if manifest_name:
            metadata_names[component_id] = (manifest_name, signature_name)
        component_trust_file = binding.get("trust_file")
        if component_trust_file:
            raw = Path(component_trust_file).read_bytes()
            trust_by_component[component_id] = raw
            trust_sha256_by_component[component_id] = sha256(raw).hexdigest()
    workers = {}
    for kind, target in (config.get("workers") or {}).items():
        module_name, _, attribute = target.partition(":")
        if not module_name or not attribute:
            raise ValueError("workers must use 'module:function' targets")
        workers[kind] = getattr(importlib.import_module(module_name), attribute)
    return commands.AgentContext(
        code_root=code_root, data_root=data_root,
        cache_root=_path(config["cache_root"]) if config.get("cache_root") else None,
        opener=urlopen if live else None,
        trust_bytes=trust, trust_sha256=sha256(trust).hexdigest() if trust else None,
        host_version=config.get("host_version", "0.10.2-alpha.5"),
        channel=config.get("channel", "beta"),
        os_name=config.get("os_name", "windows"),
        architecture=config.get("architecture", "x86_64"),
        job_manager=job_manager,
        job_workers=workers,
        metadata_names=metadata_names,
        trust_by_component=trust_by_component,
        trust_sha256_by_component=trust_sha256_by_component,
        caption_root=_path(config["caption_root"]) if config.get("caption_root") else None,
    )


def parse_assignments(values):
    args = {}
    for value in values:
        if "=" not in value:
            raise ValueError("arguments must be NAME=VALUE")
        name, _, raw = value.partition("=")
        if name in args:
            raise ValueError("duplicate argument: " + name)
        lowered = raw.strip().lower()
        if lowered in ("true", "false"):
            args[name] = lowered == "true"
        else:
            try:
                args[name] = json.loads(raw)
            except ValueError:
                args[name] = raw
    return args


def _tail(path, position):
    with path.open("r", encoding="utf-8") as stream:
        stream.seek(position)
        lines = stream.readlines()
        return lines, stream.tell()


def job_host(config_path: Path, host: Path):
    """Long-lived in-process job manager, driven by JSONL request/response files."""
    config = json.loads(config_path.read_text(encoding="utf-8"))
    manager = BackgroundJobManager()
    context = build_context(config, job_manager=manager)
    requests, responses = Path(str(host) + ".requests"), Path(str(host) + ".responses")
    requests.touch(exist_ok=True)
    responses.touch(exist_ok=True)
    position = 0
    try:
        while True:
            lines, position = _tail(requests, position)
            for line in lines:
                if not line.strip():
                    continue
                request = json.loads(line)
                if request.get("command") == "exit":
                    return
                response = commands.dispatch(context, request["command"], request.get("args"))
                response["request_id"] = request["request_id"]
                with responses.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(response) + "\n")
            sleep(0.05)
    finally:
        manager.shutdown(wait=True, timeout=5)


def ensure_job_host(config_path: Path, host: Path):
    if host.exists():
        return
    host.parent.mkdir(parents=True, exist_ok=True)
    Path(str(host) + ".requests").touch(exist_ok=True)
    Path(str(host) + ".responses").touch(exist_ok=True)
    log = Path(str(host) + ".log")
    flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    with log.open("ab") as output:
        subprocess.Popen(
            [sys.executable, "-B", str(Path(__file__).resolve()), "--config",
             str(config_path), "--offline", "job-host", "--job-host", str(host)],
            stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            creationflags=flags, close_fds=True,
        )
    deadline = monotonic() + 10
    while monotonic() < deadline:
        if host.exists():
            return
        sleep(0.1)
    raise RuntimeError("job host did not start; see " + str(log))


def ask_job_host(host: Path, command: str, args: dict, timeout: float = 30):
    request_id = uuid4().hex
    requests, responses = Path(str(host) + ".requests"), Path(str(host) + ".responses")
    with requests.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"request_id": request_id, "command": command,
                                 "args": args}) + "\n")
    deadline = monotonic() + timeout
    position = responses.stat().st_size
    while monotonic() < deadline:
        lines, position = _tail(responses, position)
        for line in lines:
            response = json.loads(line)
            if response.get("request_id") == request_id:
                return response
        sleep(0.05)
    return {"schema_version": 1, "command": command, "state": "timeout",
            "reason": "job_host_no_response"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--offline", action="store_true",
                        help="Do not contact the public release feed.")
    parser.add_argument("--job-host", type=Path,
                        help="Persistent JSONL job host file for job-* commands.")
    parser.add_argument("command", nargs="?")
    parser.add_argument("arguments", nargs="*")
    args = parser.parse_args(argv)
    command_name = args.command or "help"
    try:
        config_path = args.config.resolve()
        config = json.loads(config_path.read_text(encoding="utf-8"))

        if args.command == "job-host":
            if args.job_host is None:
                parser.error("job-host requires --job-host")
            marker = Path(args.job_host)
            marker.touch(exist_ok=True)
            job_host(config_path, marker)
            return 0

        if args.command is None:
            parsed = {"command": "help", "args": {}}
        else:
            parsed = {"command": args.command, "args": parse_assignments(args.arguments)}
        command_name = parsed["command"]

        if parsed["command"].startswith("job-"):
            if args.job_host is None:
                print(json.dumps({"schema_version": 1, "command": parsed["command"],
                                  "state": "hold", "reason": "job_host_required"}))
                return 1
            host = args.job_host.resolve()
            ensure_job_host(config_path, host)
            output = ask_job_host(host, parsed["command"], parsed["args"])
        else:
            context = build_context(config, live=not args.offline,
                                    job_manager=BackgroundJobManager())
            output = commands.dispatch(context, parsed["command"], parsed["args"])
        print(json.dumps(output, ensure_ascii=True))
        return 0 if output.get("state") in ("ok", "installed", "started",
                                            "stop_requested", "not_found") else 1
    except Exception as exc:
        print(json.dumps(_failure(command_name, exc), ensure_ascii=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
