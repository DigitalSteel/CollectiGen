"""An installed component must stay verified after its AI runtime is set up.

Regression: setup_wd used to stage the optional wd-cpu runtime under
``Apps/<id>/<version>/data/.optional-components-install-*/python``. Because a
signed inventory can never list ``data/``, payload inventory closure flagged
thousands of runtime files and the Manager stopped offering the app as
installed. The declared runtime directories are now excluded from closure;
the immutable signed tree stays fully closed.
"""
from __future__ import annotations

import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

from core import AppSettings, DependencyService
from suite_core.discovery.component_payload_policy import ORGANIZER_INTERPRETER_PAYLOAD_POLICY
from suite_core.discovery.component_staging import (
    INVENTORY, MUTABLE_PAYLOAD_DIRS, StagingHold, active, verify_directory,
)
from suite_core.installation import ComponentId


COMPONENT = ComponentId("collectigen.media-organizer")
VERSION = "0.7.0-alpha.18"
POLICY = ORGANIZER_INTERPRETER_PAYLOAD_POLICY


def _inventory(version, contents):
    return json.dumps(dict(
        schema_version=1, component_id=COMPONENT.value, software_version=version,
        platform=dict(os="windows", architecture="x86_64"),
        runtime_kind="interpreter-portable",
        files=[dict(path=name, size_bytes=len(data), sha256=sha256(data).hexdigest())
               for name, data in contents.items()],
    ), sort_keys=True, separators=(",", ":")).encode()


def _installed_component(root: Path):
    contents = {
        "qt_main.py": b"# synthetic inert Media Organizer entry\n",
        "core/paths.py": b"# synthetic inert paths module\n",
    }
    raw = _inventory(VERSION, contents)
    directory = root / "Apps" / COMPONENT.value / VERSION
    directory.mkdir(parents=True)
    (directory / INVENTORY).write_bytes(raw)
    for name, data in contents.items():
        target = directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    reference = dict(
        component_id=COMPONENT.value, version=VERSION,
        directory=f"Apps/{COMPONENT.value}/{VERSION}",
        inventory_sha256=sha256(raw).hexdigest(),
    )
    base = root / "State" / COMPONENT.value
    base.mkdir(parents=True)
    (base / "active.json").write_bytes(json.dumps(reference, sort_keys=True, separators=(",", ":")).encode())
    return directory, base, reference


def _write_fake_distribution(site: Path, name: str, version: str) -> None:
    module = name.casefold().replace("-", "_")
    package = site / module
    package.mkdir(parents=True, exist_ok=True)
    (package / "__init__.py").write_text(f'__version__ = "{version}"\n', encoding="utf-8")
    info = site / f"{module}-{version}.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(
        f"Metadata-Version: 2.4\nName: {name}\nVersion: {version}\n"
        "License-Expression: MIT\n", encoding="utf-8")
    (info / "LICENSE").write_text("Synthetic MIT fixture.\n", encoding="utf-8")
    rows = []
    for relative in (f"{module}/__init__.py", f"{info.name}/METADATA", f"{info.name}/LICENSE"):
        content = (site / relative).read_bytes()
        digest = base64.urlsafe_b64encode(sha256(content).digest()).rstrip(b"=").decode("ascii")
        rows.append(f"{relative},sha256={digest},{len(content)}")
    rows.append(f"{info.name}/RECORD,,")
    (info / "RECORD").write_text("\n".join(rows) + "\n", encoding="utf-8")


def _write_profile_contract(path: Path) -> dict:
    profile = {
        "support": "supported", "display_name": "Synthetic reviewed wd-cpu profile",
        "hardware": {"requires_nvidia_gpu": False},
        "roots": ["fixture-package==1.0"],
        "packages": [{"name": "fixture-package", "version": "1.0", "sha256": "a" * 64,
                      "source_index": "https://pypi.org/simple"}],
    }
    path.write_text(json.dumps({
        "schema_version": 1, "roadmap_id": "REL-03",
        "target": {"python": sys.version.split()[0]},
        "profiles": {"wd-cpu": profile},
    }), encoding="utf-8")
    return profile


def _setup_runtime_inside_payload(root: Path, directory: Path):
    """Run the real optional-runtime installer with its root inside the payload."""
    optional_root = directory / "data" / "optional-components"
    contract = root / "profiles.json"
    _write_profile_contract(contract)
    installs = []

    def install(command, **_kwargs):
        target = Path(command[command.index("--target") + 1])
        _write_fake_distribution(target, "fixture-package", "1.0")
        installs.append(command)

    with patch("core.dependencies.OPTIONAL_AI_PROFILES", contract), \
         patch("core.dependencies.OPTIONAL_COMPONENT_ROOT", optional_root), \
         patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY", root / "legacy.json"), \
         patch("core.dependencies.shutil.which", return_value=None), \
         patch("core.dependencies.subprocess.run", side_effect=install), \
         patch("core.dependencies._activate_optional_component_site"):
        message = DependencyService(AppSettings()).install_profile("wd")
    assert installs and message == "Installed reviewed profile: Synthetic reviewed wd-cpu profile"
    return optional_root


def test_install_then_setup_runtime_then_verify_stays_installed(tmp_path):
    directory, base, reference = _installed_component(tmp_path)

    # Before: a clean, freshly installed component is verified.
    assert active(tmp_path, base, COMPONENT, payload_policy=POLICY) == reference

    # Install app, then set up the AI runtime. The runtime lands inside the
    # component's data/ area, exactly as the reported disposable install did.
    optional_root = _setup_runtime_inside_payload(tmp_path, directory)
    assert (optional_root / "python" / "fixture_package" / "__init__.py").is_file()
    assert (optional_root / "installed-components.json").is_file()

    # A leftover staging tree with bytecode, like the reported 4,861-file
    # payload, is runtime state too and must not invalidate the component.
    leftover = directory / "data" / (".optional-components-install-" + "0" * 32)
    bytecode = leftover / "python" / "onnxruntime" / "__pycache__"
    bytecode.mkdir(parents=True)
    (bytecode / "onnxruntime.cpython-313.pyc").write_bytes(b"\x00" * 16)

    # After: the Manager still sees an installed, openable component.
    assert active(tmp_path, base, COMPONENT, payload_policy=POLICY) == reference
    assert verify_directory(directory, reference["inventory_sha256"], COMPONENT,
                            VERSION, payload_policy=POLICY)["component_id"] == COMPONENT.value


def test_declared_runtime_dirs_excluded_but_signed_tree_stays_closed(tmp_path):
    directory, base, reference = _installed_component(tmp_path)
    assert "data" in MUTABLE_PAYLOAD_DIRS

    for mutable in sorted(MUTABLE_PAYLOAD_DIRS):
        target = directory / mutable / "runtime-managed.txt"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"runtime state, never signed")
    assert active(tmp_path, base, COMPONENT, payload_policy=POLICY) == reference

    # The exclusion is limited to declared runtime directories: an unlisted
    # file anywhere in the signed tree still fails closure.
    (directory / "surprise.bin").write_bytes(b"unlisted signed payload file")
    with pytest.raises(StagingHold, match="payload_inventory_closure"):
        active(tmp_path, base, COMPONENT, payload_policy=POLICY)


def test_generated_bytecode_cache_does_not_break_closure(tmp_path):
    # pip writes these under Runtime/ while installing an optional runtime;
    # they are generated, not signed payload content.
    directory, base, reference = _installed_component(tmp_path)
    cache = directory / "Runtime" / "python" / "Lib" / "site-packages" / "pip" / "__pycache__"
    cache.mkdir(parents=True)
    (cache / "pip.cpython-313.pyc").write_bytes(b"\x00" * 32)
    assert active(tmp_path, base, COMPONENT, payload_policy=POLICY) == reference

    # A stray .pyc outside a declared bytecode cache is still an unlisted file.
    (directory / "Runtime" / "python" / "Lib" / "site-packages" / "pip" / "stray.pyc").write_bytes(b"\x00" * 8)
    with pytest.raises(StagingHold, match="payload_inventory_closure"):
        active(tmp_path, base, COMPONENT, payload_policy=POLICY)


def test_inventory_may_not_declare_a_runtime_directory(tmp_path):
    contents = {"data/runtime.bin": b"never a signed payload member"}
    raw = _inventory(VERSION, contents)
    directory = tmp_path / "Apps" / COMPONENT.value / VERSION
    directory.mkdir(parents=True)
    (directory / INVENTORY).write_bytes(raw)
    (directory / "data").mkdir()
    (directory / "data" / "runtime.bin").write_bytes(contents["data/runtime.bin"])
    with pytest.raises(StagingHold, match="mutable_package_path"):
        verify_directory(directory, sha256(raw).hexdigest(), COMPONENT,
                         VERSION, payload_policy=POLICY)
