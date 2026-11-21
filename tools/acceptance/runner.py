"""Finite, process-bound Windows accessibility journeys; never sends desktop input.

The native application's existing supervisor remains the lifecycle owner. Driver
timeouts kill only the helper, never the application. No action is retried.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import time


class HarnessHold(RuntimeError):
    pass


OPERATIONS = {"snapshot", "wait", "invoke", "set_value", "close", "capture", "assert_json", "assert_preserved"}


def require(condition, reason):
    if not condition:
        raise HarnessHold(reason)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def guarded(root, relative):
    require(isinstance(relative, str) and relative and "\\" not in relative, "relative_path_required")
    p = Path(relative)
    require(not p.is_absolute() and not p.drive and ":" not in relative and ".." not in p.parts, "unsafe_relative_path")
    target = root / p
    for item in [root, *target.parents, target]:
        require(not item.is_symlink() and not item.is_junction(), "redirected_fixture_path")
    require(target.resolve().is_relative_to(root.resolve()), "fixture_escape")
    return target


def binding_checked(binding, *, check_live=True):
    require(set(binding) in ({"root", "pid", "executable", "created_filetime", "sentinel_sha256"},
        {"root", "pid", "executable", "created_filetime", "sentinel_sha256", "supervisor"}), "binding_fields")
    root = Path(binding["root"])
    require(root.is_absolute() and root.is_dir(), "absolute_fixture_root_required")
    sentinel = guarded(root, "Data/qualification-sentinel.json")
    require(sentinel.is_file() and digest(sentinel) == binding["sentinel_sha256"], "fixture_sentinel_changed")
    require(json.loads(sentinel.read_bytes()).get("synthetic") is True, "synthetic_fixture_required")
    executable = Path(binding["executable"])
    require(executable.is_absolute() and executable.is_file(), "executable_required")
    require(executable.resolve().is_relative_to(root.resolve()), "executable_outside_fixture")
    guarded(root, executable.relative_to(root).as_posix())
    require(type(binding["pid"]) is int and binding["pid"] > 0, "pid_required")
    require(type(binding["created_filetime"]) is int and binding["created_filetime"] > 0, "birth_identity_required")
    if "supervisor" in binding and check_live:
        authority = binding['supervisor']
        require(set(authority) == {'status_path','scope_name','scope_token','root_identity'}, 'supervisor_fields')
        status = Path(authority['status_path'])
        require(status.is_absolute() and status.stat().st_size <= 1_000_000, 'supervisor_status_bound')
        scopes = json.loads(status.read_bytes()).get('scopes', [])
        selected = [s for s in scopes if s.get('name') == authority['scope_name']]
        require(len(selected) == 1, 'original_scope_required')
        scope = selected[0]; live = scope['latest']
        require(not scope['retired'] and Path(scope['root']) == root, 'scope_retired_or_changed')
        require(live.get('scope') == authority['scope_token'] and live.get('root_identity') == authority['root_identity'], 'original_scope_binding_changed')
        require(live.get('verified') is True and live.get('original_handles_retained') is True and
            not live.get('error') and not live.get('application_observation_hold'), 'original_scope_held')
        age = (datetime.now(timezone.utc)-datetime.fromisoformat(live['utc'])).total_seconds()
        require(0 <= age <= 10, 'supervisor_observation_stale')
        require(binding['pid'] in live.get('job_members',[]), 'process_outside_original_job')
        witness = live.get('member_witnesses',{}).get(str(binding['pid']))
        if binding['pid'] == live['root_identity']['pid']:
            witness = {'program':live['root_identity']['program'],'creation_filetime':live['root_identity']['created_100ns']}
        require(witness == {'program':binding['executable'],'creation_filetime':binding['created_filetime']}, 'original_process_witness_changed')
    return root


def validate_plan(plan):
    require(isinstance(plan, dict) and set(plan) == {"schema_version", "binding", "steps", "preserve"}, "plan_fields")
    require(plan["schema_version"] == 1, "plan_version")
    root = binding_checked(plan["binding"])
    steps = plan["steps"]
    require(isinstance(steps, list) and 0 < len(steps) <= 100, "finite_steps_required")
    require(isinstance(plan["preserve"], list) and len(plan["preserve"]) <= 5000, "preservation_bound")
    for path in plan["preserve"]:
        require(guarded(root, path).is_file(), "preserved_file_missing")
    seen = set()
    for step in steps:
        require(isinstance(step, dict) and isinstance(step.get("id"), str), "step_id_required")
        require(step["id"] and step["id"] not in seen, "unique_step_id_required")
        seen.add(step["id"])
        op = step.get("operation")
        require(op in OPERATIONS, "unsupported_operation")
        allowed = {"id", "operation"}
        if op == "capture":
            allowed |= {"window"}
            require(isinstance(step.get("window"), str) and 0 < len(step["window"]) <= 512, "exact_capture_window_required")
        if op in {"wait", "invoke", "set_value", "close"}:
            allowed |= {"selector"}
            sel = step.get("selector")
            require(isinstance(sel, dict) and set(sel) <= {"name", "role", "window"}, "selector_fields")
            require(isinstance(sel.get("name"), str) and sel["name"] and len(sel["name"]) <= 512, "exact_name_required")
            require(type(sel.get("role")) is int and 1 <= sel["role"] <= 64, "role_required")
            require("window" not in sel or isinstance(sel["window"], str), "window_selector_required")
        if op == "wait":
            allowed |= {"timeout", "value"}
            require(type(step.get("timeout", 30)) in (int, float) and 0 < step.get("timeout", 30) <= 60, "wait_bound")
        if op == "set_value":
            allowed |= {"value"}
            require(isinstance(step.get("value"), str) and len(step["value"]) <= 2048, "value_bound")
        if op == "assert_json":
            allowed |= {"path", "expected"}
            guarded(root, step.get("path"))
            require(isinstance(step.get("expected"), dict), "expected_object_required")
        require(set(step) <= allowed, "unknown_step_field")
    # Every dispatched change must be followed by an observable assertion.
    for index, step in enumerate(steps):
        if step["operation"] in {"invoke", "set_value", "close"}:
            require(index + 1 < len(steps) and steps[index+1]["operation"] in {"wait", "assert_json", "assert_preserved"}, "post_action_assertion_required")
    return root


class WindowsDriver:
    def __init__(self, binding, timeout=12):
        self.binding = binding
        self.timeout = timeout
        self.script = Path(__file__).with_name("windows_accessibility.ps1").read_text(encoding="utf-8")

    def __call__(self, operation, **fields):
        require(os.name == "nt", "windows_required")
        binding_checked(self.binding)
        request = {k:self.binding[k] for k in ("pid", "executable", "created_filetime")}
        request['fixture_root'] = self.binding['root']
        request.update(operation=operation, **fields)
        shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        # Command is fixed reviewed code; values travel as JSON on stdin, never shell text.
        try:
            script = Path(__file__).with_name("window_capture.ps1").read_text(encoding="utf-8") if operation == "capture" else self.script
            result = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command", script],
                input=json.dumps(request), text=True, encoding="utf-8", capture_output=True, timeout=self.timeout)
        except subprocess.TimeoutExpired as error:
            raise HarnessHold("accessibility_helper_timeout_action_outcome_unknown" if operation != "snapshot" else "accessibility_observation_timeout") from error
        require(len(result.stdout) <= (12_000_000 if operation == "capture" else 2_000_000) and len(result.stderr) <= 64_000, "driver_output_bound")
        try:
            response = json.loads(result.stdout.lstrip("\ufeff"))
        except ValueError as error:
            raise HarnessHold("invalid_driver_response") from error
        require(result.returncode == 0 and response.get("ok") is True, "driver_held:" + str(response.get("error", "unknown")))
        return response["result"]


def subset(actual, expected):
    return isinstance(actual, dict) and all(k in actual and (subset(actual[k], v) if isinstance(v, dict) else actual[k] == v) for k,v in expected.items())


def run(plan, output, driver=None, *, monotonic=time.monotonic, sleep=time.sleep):
    root = validate_plan(plan)
    output = Path(output)
    require(output.is_absolute(), "absolute_output_required")
    # New, separate evidence only; never resume/replay an existing run implicitly.
    require(not output.exists(), "fresh_evidence_directory_required")
    require(all(not p.is_symlink() and not p.is_junction() for p in [output,*output.parents]), 'redirected_evidence_path')
    require(not output.resolve().is_relative_to(root.resolve()), "evidence_must_be_outside_fixture")
    output.mkdir(parents=True, exist_ok=False)
    baseline = {p:digest(guarded(root,p)) for p in plan["preserve"]}
    driver = driver or WindowsDriver(plan["binding"])
    started = monotonic()
    receipt = {"schema_version":1,"status":"running","plan_sha256":hashlib.sha256(json.dumps(plan,sort_keys=True).encode()).hexdigest(),
        "binding":plan["binding"],"steps":[],"baseline":baseline,"evidence_level":"external_accessibility_and_saved_state",
        "visual_layout_qualified":False,"native_retirement_qualified":False,"automatic_action_retries":0}
    receipt['harness_pins'] = {p.name:digest(p) for p in [Path(__file__),Path(__file__).with_name('windows_accessibility.ps1'),Path(__file__).with_name('window_capture.ps1')]}

    def record():
        temp = output / "receipt.next"
        with temp.open("w", encoding="utf-8") as stream:
            json.dump(receipt, stream, indent=2); stream.flush(); os.fsync(stream.fileno())
        temp.replace(output / "receipt.json")

    record()
    try:
        for step in plan["steps"]:
            # File postconditions must remain readable after ordinary app retirement.
            # Every UI driver call independently rechecks the live original scope.
            binding_checked(plan["binding"], check_live=False)
            require(monotonic()-started < 900, "journey_deadline")
            row = {"id":step["id"],"operation":step["operation"],"status":"attempt_recorded"}
            receipt["steps"].append(row); record()
            op = step["operation"]
            if op == "snapshot":
                row["observation"] = driver("snapshot")
            elif op == "capture":
                result = driver("capture", window=step["window"])
                binding_checked(plan["binding"])
                require(isinstance(result, list) and len(result) == 1 and isinstance(result[0], dict), "capture_response_required")
                capture = result[0]
                require(capture.get("method") == "PrintWindow_target_surface_no_desktop_fallback", "capture_method_refused")
                require(capture.get("window") == step["window"], "capture_window_mismatch")
                width, height = capture.get("width"), capture.get("height")
                require(type(width) is int and type(height) is int and 0 < width <= 4096 and 0 < height <= 2304, "capture_dimensions_bound")
                require(capture.get("pixel_space") == "window_dpi_context" and type(capture.get("dpi")) is int and 48 <= capture["dpi"] <= 768, "capture_pixel_space_required")
                require(all(type(capture.get(k)) is int for k in ("x", "y", "hwnd")), "capture_geometry_required")
                encoded = capture.get("png_base64")
                require(isinstance(encoded, str) and len(encoded) <= 10_666_668, "capture_encoded_bound")
                try:
                    data = base64.b64decode(encoded, validate=True)
                    from PIL import Image
                    with Image.open(io.BytesIO(data)) as picture:
                        require(picture.format == "PNG" and picture.size == (width, height), "capture_png_dimensions_mismatch")
                        picture.verify()
                except (ValueError, OSError) as error:
                    raise HarnessHold("invalid_capture_png") from error
                name = f"capture-{len(receipt['steps']):03d}.png"
                with (output / name).open("xb") as stream:
                    stream.write(data)
                row["capture"] = {k:v for k,v in capture.items() if k != "png_base64"}
                row["capture"].update(path=name, sha256=digest(output / name), visual_qualified=False)
            elif op == "wait":
                end = monotonic() + step.get("timeout",30)
                while True:
                    observed = driver("snapshot")
                    row['observation'] = observed
                    matches = [x for x in observed if all(x.get(k)==v for k,v in step["selector"].items())]
                    require(len(matches) <= 1, "ambiguous_wait_selector")
                    if matches and ("value" not in step or matches[0].get("value") == step["value"]):
                        row["observation"] = observed; break
                    require(monotonic() < end, "state_wait_timeout")
                    sleep(min(.25, max(0,end-monotonic())))
            elif op in {"invoke","set_value","close"}:
                row["dispatch"] = driver(op, **step["selector"], **({"value":step["value"]} if op=="set_value" else {}))
            elif op == "assert_json":
                path = guarded(root, step["path"])
                require(path.stat().st_size <= 2_000_000, "saved_json_bound")
                require(subset(json.loads(path.read_bytes()), step["expected"]), "saved_state_mismatch")
                row["sha256"] = digest(path)
            elif op == "assert_preserved":
                require(all(digest(guarded(root,p))==sha for p,sha in baseline.items()), "protected_bytes_changed")
            row["status"] = "passed"; record()
        require(all(digest(guarded(root,p))==sha for p,sha in baseline.items()), "protected_bytes_changed")
        receipt["status"] = "passed"
    except Exception as error:
        receipt["status"] = "held"
        receipt["error"] = str(error)
        if receipt["steps"]:
            receipt["steps"][-1]["status"] = "held_no_retry"
        # Even on failure, preserve an independent byte-check result without recovery writes.
        try:
            receipt["protected_bytes_unchanged"] = all(digest(guarded(root,p))==sha for p,sha in baseline.items())
        except Exception:
            receipt["protected_bytes_unchanged"] = None
    receipt["elapsed_seconds"] = round(monotonic()-started,3)
    record()
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(args.plan.stat().st_size <= 128_000, "plan_size_bound")
    result = run(json.loads(args.plan.read_bytes()), args.output.absolute())
    print(json.dumps({"status":result["status"],"receipt":str(args.output.absolute()/"receipt.json"),"error":result.get("error")}))
    return 0 if result["status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
