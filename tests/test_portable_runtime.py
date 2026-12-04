from __future__ import annotations

import io
import base64
import csv
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from importlib import metadata as importlib_metadata

import pytest

import runtime_contract
from core import (
    AppSettings,DependencyService,JOYCAPTION_MODEL,MODEL_ACQUISITIONS,
    JoyCaptionBackend,WDEva02Backend,WD_EVA02_MODEL,installed_model_revision,
)
from version import VERSION


ROOT=Path(__file__).resolve().parents[1]


def test_core_runtime_rejects_python_310_even_when_imports_load():
    # PyAV 18 requires 3.11: an existing/importable module alone must not let
    # the source launcher claim this interpreter satisfies the core contract.
    with patch.object(runtime_contract, "sys", SimpleNamespace(version_info=(3, 10, 14))), \
            patch.object(runtime_contract.importlib, "import_module", return_value=SimpleNamespace(__version__="synthetic")):
        issues = runtime_contract.core_import_issues()
    assert len(issues) == 1 and "3.11 minimum" in issues[0]


def _write_fake_distribution(site: Path,name: str,version: str) -> None:
    module=name.casefold().replace("-","_")
    package=site/module; package.mkdir(parents=True,exist_ok=True)
    (package/"__init__.py").write_text(f'__version__ = "{version}"\n',encoding="utf-8")
    info=site/f"{module}-{version}.dist-info"; info.mkdir()
    (info/"METADATA").write_text(
        f"Metadata-Version: 2.4\nName: {name}\nVersion: {version}\n"
        "License-Expression: MIT\n",
        encoding="utf-8",
    )
    (info/"LICENSE").write_text("Synthetic MIT fixture.\n",encoding="utf-8")
    rows=[]
    for relative in (
        f"{module}/__init__.py",
        f"{info.name}/METADATA",
        f"{info.name}/LICENSE",
    ):
        content=(site/relative).read_bytes()
        digest=base64.urlsafe_b64encode(hashlib.sha256(content).digest()).rstrip(b"=").decode("ascii")
        rows.append(f"{relative},sha256={digest},{len(content)}")
    rows.append(f"{info.name}/RECORD,,")
    (info/"RECORD").write_text("\n".join(rows)+"\n",encoding="utf-8")


def _add_fake_recorded_file(site: Path,name: str,version: str,relative: str) -> None:
    target=site/relative; target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text("fixture",encoding="utf-8")
    module=name.casefold().replace("-","_")
    record=site/f"{module}-{version}.dist-info"/"RECORD"
    rows=list(csv.reader(record.read_text(encoding="utf-8").splitlines()))
    content=target.read_bytes()
    digest=base64.urlsafe_b64encode(hashlib.sha256(content).digest()).rstrip(b"=").decode("ascii")
    rows.insert(-1,[relative,f"sha256={digest}",str(len(content))])
    with record.open("w",encoding="utf-8",newline="") as stream:
        csv.writer(stream,lineterminator="\n").writerows(rows)


def _write_profile_contract(path: Path,profile_id: str="wd-cpu") -> dict:
    profile={
        "support":"supported","display_name":"Synthetic reviewed profile",
        "hardware":{"requires_nvidia_gpu":profile_id!="wd-cpu"},
        "roots":["fixture-package==1.0"],
        "packages":[{
            "name":"fixture-package","version":"1.0","sha256":"a"*64,
            "source_index":"https://pypi.org/simple",
        }],
    }
    path.write_text(json.dumps({
        "schema_version":1,"roadmap_id":"REL-03",
        "target":{"python":sys.version.split()[0]},
        "profiles":{profile_id:profile},
    }),encoding="utf-8")
    return profile


def _write_synthetic_component_environment(
    root: Path, contract: Path, profile_id: str,
) -> None:
    site=root/"python"
    _write_fake_distribution(site,"fixture-package","1.0")
    profile=_write_profile_contract(contract,profile_id)
    DependencyService._write_installed_component_inventory(
        (profile_id,),{profile_id:profile},component_site=site,target_root=root,
    )


def test_optional_ai_runtime_mismatch_distinguishes_source_and_portable_recovery(
    tmp_path,
):
    contract=tmp_path/"profiles.json"
    contract.write_text(json.dumps({
        "schema_version":1,"roadmap_id":"REL-03",
        "target":{"python":"3.13.15"},"profiles":{},
    }),encoding="utf-8")
    root=tmp_path/"application"; root.mkdir()
    patches=(
        patch("core.dependencies.OPTIONAL_AI_PROFILES",contract),
        patch("core.dependencies.APP_ROOT",root),
        patch("core.dependencies.sys.version","3.14.5 synthetic"),
    )
    with patches[0],patches[1],patches[2]:
        source_issue=DependencyService.optional_profile_runtime_issue()
        with pytest.raises(RuntimeError,match="source checkout"):
            DependencyService._optional_profile_contract()

    assert "source checkout" in source_issue
    assert "verified portable CollectiGen build" in source_issue
    assert "will not install the reviewed AI packages" in source_issue

    (root/"portable-package.json").write_text(json.dumps({
        "schema_version":2,"artifact":"collectigen-portable-windows-x64",
    }),encoding="utf-8")
    with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), patch(
        "core.dependencies.APP_ROOT",root,
    ), patch("core.dependencies.sys.version","3.14.5 synthetic"):
        portable_issue=DependencyService.optional_profile_runtime_issue()

    assert "portable runtime" in portable_issue
    assert "Start_CollectiGen.bat" in portable_issue
    assert "verified runtime repair" in portable_issue


def _public_component_audit_module():
    spec=importlib.util.spec_from_file_location(
        "tag_manager_public_component_audit",ROOT/"tools"/"Audit-PublicComponents.py",
    )
    assert spec is not None and spec.loader is not None
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def _runtime_manifest(root: Path,critical: Path) -> Path:
    import PIL,PySide6,av

    manifest=root/"python"/"collectigen-runtime.json"
    manifest.parent.mkdir(parents=True,exist_ok=True)
    manifest.write_text(json.dumps({
        "schema_version":1,
        "profile":"collectigen-core",
        "application_version":VERSION,
        "python_version":runtime_contract.platform.python_version(),
        "architecture":"amd64",
        "exiftool_version":"13.59",
        "core_packages":{"PySide6":PySide6.__version__,"Pillow":PIL.__version__,"PyAV":av.__version__},
        "critical_files":{"python/critical.bin":runtime_contract.sha256_file(critical)},
    }),encoding="utf-8")
    return manifest


def _write_synthetic_pip_wheel(path: Path,version: str="26.2",*,unsafe: bool=False) -> None:
    info=f"pip-{version}.dist-info"
    with zipfile.ZipFile(path,"w") as wheel:
        wheel.writestr("pip/__init__.py",f'__version__ = "{version}"\n')
        wheel.writestr(f"{info}/METADATA",f"Name: pip\nVersion: {version}\n")
        wheel.writestr(f"{info}/WHEEL","Root-Is-Purelib: true\nTag: py3-none-any\n")
        wheel.writestr(f"{info}/RECORD","")
        if unsafe:
            wheel.writestr("../escaped.txt","unsafe")


def test_runtime_manifest_detects_damage_but_accepts_application_version_drift():
    with TemporaryDirectory() as folder:
        root=Path(folder); critical=root/"python"/"critical.bin"
        critical.parent.mkdir(parents=True); critical.write_bytes(b"ready")
        manifest=_runtime_manifest(root,critical)
        assert runtime_contract.validate_runtime(manifest,application_version=VERSION,runtime_root=root).ready

        critical.write_bytes(b"damaged")
        result=runtime_contract.validate_runtime(manifest,application_version=VERSION,runtime_root=root)
        assert not result.ready and any("damaged" in issue for issue in result.issues)

        critical.write_bytes(b"ready")
        result=runtime_contract.validate_runtime(manifest,application_version="999.0.0",runtime_root=root)
        assert result.ready


def test_reviewed_pip_wheel_install_replaces_only_pip_distribution(tmp_path):
    purelib=tmp_path/"site-packages"; purelib.mkdir()
    previous=purelib/"pip-25.3.dist-info"; previous.mkdir()
    (previous/"METADATA").write_text("old",encoding="utf-8")
    unrelated=purelib/"unrelated"; unrelated.mkdir()
    wheel=tmp_path/"pip.whl"; _write_synthetic_pip_wheel(wheel)

    installed=runtime_contract.install_pip_wheel(
        wheel,expected_version="26.2",expected_sha256=runtime_contract.sha256_file(wheel),
        purelib_path=purelib,
    )

    assert installed==purelib/"pip-26.2.dist-info"
    assert (purelib/"pip"/"__init__.py").is_file()
    assert not previous.exists()
    assert unrelated.is_dir()
    shutil.copytree(purelib,tmp_path/"package-copy")
    assert (tmp_path/"package-copy"/"pip"/"__init__.py").is_file()


def test_reviewed_pip_wheel_install_rejects_unsafe_archive_paths(tmp_path):
    wheel=tmp_path/"pip.whl"; _write_synthetic_pip_wheel(wheel,unsafe=True)
    with pytest.raises(ValueError,match="unsafe path"):
        runtime_contract.install_pip_wheel(
            wheel,expected_version="26.2",expected_sha256=runtime_contract.sha256_file(wheel),
            purelib_path=tmp_path/"site-packages",
        )
    assert not (tmp_path/"escaped.txt").exists()


def test_reviewed_pip_wheel_install_rejects_hash_drift_before_extraction(tmp_path):
    wheel=tmp_path/"pip.whl"; _write_synthetic_pip_wheel(wheel)
    with pytest.raises(ValueError,match="reviewed SHA-256"):
        runtime_contract.install_pip_wheel(
            wheel,expected_version="26.2",expected_sha256="0"*64,
            purelib_path=tmp_path/"site-packages",
        )
    assert not (tmp_path/"site-packages").exists()


def test_reviewed_pip_wheel_install_restores_prior_files_after_partial_copy(tmp_path):
    purelib=tmp_path/"site-packages"; purelib.mkdir()
    old_package=purelib/"pip"; old_package.mkdir()
    (old_package/"old.py").write_text("old",encoding="utf-8")
    old_info=purelib/"pip-25.3.dist-info"; old_info.mkdir()
    (old_info/"METADATA").write_text("old metadata",encoding="utf-8")
    wheel=tmp_path/"pip.whl"; _write_synthetic_pip_wheel(wheel)
    real_copytree=shutil.copytree

    def interrupted_copy(source,target):
        if Path(source).name.endswith(".dist-info"):
            Path(target).mkdir()
            raise OSError("synthetic interrupted copy")
        return real_copytree(source,target)

    with patch("runtime_contract.shutil.copytree",side_effect=interrupted_copy), \
         pytest.raises(OSError,match="interrupted copy"):
        runtime_contract.install_pip_wheel(
            wheel,expected_version="26.2",expected_sha256=runtime_contract.sha256_file(wheel),
            purelib_path=purelib,
        )
    assert (purelib/"pip"/"old.py").read_text(encoding="utf-8")=="old"
    assert (purelib/"pip-25.3.dist-info"/"METADATA").is_file()
    assert not (purelib/"pip-26.2.dist-info").exists()


def test_runtime_manifest_rejects_checked_in_dependency_contract_drift():
    with TemporaryDirectory() as folder:
        root=Path(folder); critical=root/"python"/"critical.bin"
        critical.parent.mkdir(parents=True); critical.write_bytes(b"ready")
        manifest=_runtime_manifest(root,critical)
        payload=json.loads(manifest.read_text(encoding="utf-8"))
        expected={
            "python_version":payload["python_version"],
            "architecture":"amd64",
            "exiftool_version":"13.59",
            "core_packages":dict(payload["core_packages"]),
        }
        assert runtime_contract.validate_runtime(
            manifest,application_version="999.0.0",runtime_root=root,
            expected_contract=expected,
        ).ready
        expected["core_packages"]["Pillow"]="999.0.0"
        result=runtime_contract.validate_runtime(
            manifest,application_version=VERSION,runtime_root=root,
            expected_contract=expected,
        )
        assert not result.ready
        assert any("checked-in dependency contract" in issue for issue in result.issues)


def test_schema_two_runtime_fingerprints_checked_in_dependency_sources(tmp_path):
    critical=tmp_path/"python"/"critical.bin"; critical.parent.mkdir(parents=True)
    critical.write_bytes(b"ready")
    manifest=_runtime_manifest(tmp_path,critical)
    payload=json.loads(manifest.read_text(encoding="utf-8"))
    payload.update({
        "schema_version":2,
        "runtime_pins_sha256":"a"*64,
        "runtime_lock_sha256":"b"*64,
    })
    manifest.write_text(json.dumps(payload),encoding="utf-8")
    expected={
        "python_version":payload["python_version"],
        "architecture":"amd64",
        "exiftool_version":"13.59",
        "core_packages":payload["core_packages"],
        "runtime_pins_sha256":"a"*64,
        "runtime_lock_sha256":"b"*64,
    }
    assert runtime_contract.validate_runtime(
        manifest,application_version=VERSION,runtime_root=tmp_path,
        expected_contract=expected,
    ).ready
    expected["runtime_lock_sha256"]="c"*64
    result=runtime_contract.validate_runtime(
        manifest,application_version=VERSION,runtime_root=tmp_path,
        expected_contract=expected,
    )
    assert not result.ready and any("core-lock fingerprint" in issue for issue in result.issues)


def test_runtime_validation_reports_broken_core_import():
    with TemporaryDirectory() as folder:
        root=Path(folder); critical=root/"python"/"critical.bin"
        critical.parent.mkdir(parents=True); critical.write_bytes(b"ready")
        manifest=_runtime_manifest(root,critical)
        with patch("runtime_contract.core_import_issues",return_value=["PySide6 could not load: DLL failure"]):
            result=runtime_contract.validate_runtime(manifest,application_version=VERSION,runtime_root=root)
        assert not result.ready and result.issues[0].startswith("PySide6 could not load")


def test_pip_recovery_rejects_a_changed_wheel_before_execution():
    import qt_main

    def unavailable_pip(*_args,**_kwargs):
        raise subprocess.CalledProcessError(1,["python","-m","pip"])

    def changed_download(_url,destination):
        Path(destination).write_bytes(b"changed wheel")

    with patch("qt_main.subprocess.run",side_effect=unavailable_pip) as run, \
         patch("qt_main.urllib.request.urlretrieve",side_effect=changed_download), \
         patch("qt_main._native_error",return_value=True):
        assert not qt_main._ensure_pip()
    assert run.call_count==1


def test_pip_recovery_installs_only_the_verified_wheel():
    import qt_main

    calls=[]

    def run(command,**kwargs):
        calls.append((command,kwargs))
        if len(calls)==1:
            raise subprocess.CalledProcessError(1,command)
        return SimpleNamespace(stdout="26.2.1\n")

    def reviewed_download(_url,destination):
        Path(destination).write_bytes(b"reviewed wheel fixture")

    digest=SimpleNamespace(hexdigest=lambda: "71138adf1f4ca900cdb7d289c21b7494329f2332b6d85f0e1c42108c0384ed3e")
    with patch("qt_main.subprocess.run",side_effect=run), \
         patch("qt_main.urllib.request.urlretrieve",side_effect=reviewed_download), \
         patch("qt_main.hashlib.sha256",return_value=digest), \
         patch("qt_main.install_pip_wheel") as install:
        assert qt_main._ensure_pip()
    install.assert_called_once()
    assert install.call_args.args[0].endswith("pip-wheel.whl")
    assert install.call_args.kwargs=={
        "expected_version":"26.2.1",
        "expected_sha256":"71138adf1f4ca900cdb7d289c21b7494329f2332b6d85f0e1c42108c0384ed3e",
    }
    assert calls[1][0][2]=="import pip; print(pip.__version__)"


def test_optional_models_never_download_without_explicit_request():
    with TemporaryDirectory() as folder:
        service=DependencyService(AppSettings(ai_models_directory=str(Path(folder)/"models")))
        with patch.object(service,"install_packages"), \
             patch("core.dependencies.WDEva02Backend.download") as wd_download:
            with pytest.raises(RuntimeError):
                service.setup_wd([],model_ids=[WD_EVA02_MODEL])
            wd_download.assert_not_called()
        with patch.object(service,"install_packages"), \
             patch("core.dependencies.JoyCaptionBackend.download") as joy_download:
            with pytest.raises(RuntimeError):
                service.setup_joycaption([])
            joy_download.assert_not_called()


def test_model_downloads_pin_reviewed_revisions_and_record_local_provenance():
    calls=[]

    def snapshot_download(**kwargs):
        calls.append(kwargs)
        target=Path(kwargs["local_dir"]); target.mkdir(parents=True,exist_ok=True)
        return str(target)

    with TemporaryDirectory() as folder, patch.dict(
        sys.modules,{"huggingface_hub":SimpleNamespace(snapshot_download=snapshot_download)},
    ):
        root=Path(folder); wd=root/"wd"; joy=root/"joy"
        WDEva02Backend.download(wd,WD_EVA02_MODEL)
        JoyCaptionBackend.download(joy)

        assert calls[0]["revision"]==MODEL_ACQUISITIONS[WD_EVA02_MODEL].revision
        assert calls[0]["allow_patterns"]==("model.onnx","selected_tags.csv","config.json")
        assert calls[1]["revision"]==MODEL_ACQUISITIONS[JOYCAPTION_MODEL].revision
        assert installed_model_revision(wd,WD_EVA02_MODEL)==calls[0]["revision"]
        assert installed_model_revision(joy,JOYCAPTION_MODEL)==calls[1]["revision"]
        manifest=json.loads((joy/"tag-manager-model.json").read_text(encoding="utf-8"))
        assert manifest["license"]=="Llama 3.1 Community License"
        assert installed_model_revision(root/"legacy",JOYCAPTION_MODEL)==""


def test_component_inventory_exposes_separate_model_and_gpu_terms():
    with TemporaryDirectory() as folder:
        service=DependencyService(AppSettings(ai_models_directory=str(Path(folder)/"models")))
        components={value.name:value for value in service.components()}
    assert components["JoyCaption model"].license_name=="Llama 3.1 Community License"
    assert "confirmation" in components["JoyCaption model"].network_notice
    assert components["NVIDIA CUDA libraries"].license_name=="NVIDIA proprietary software terms"


def test_confirmed_core_package_repair_does_not_write_optional_profile_inventory():
    with patch("core.dependencies.subprocess.run"), patch.object(
        DependencyService,"_write_installed_component_inventory",
    ) as inventory:
        result=DependencyService.install_packages(["huggingface-hub>=0.25"])
    assert result=="Installed: huggingface-hub>=0.25"
    inventory.assert_not_called()


def test_durable_optional_inventory_records_exact_profile_and_license_files(tmp_path):
    site=tmp_path/"stage"/"python"; _write_fake_distribution(site,"fixture-package","1.0")
    profile={
        "display_name":"Fixture profile","roots":["fixture-package==1.0"],
        "packages":[{"name":"fixture-package","version":"1.0","sha256":"a"*64}],
    }
    DependencyService._write_installed_component_inventory(
        ("fixture",),{"fixture":profile},component_site=site,target_root=tmp_path/"stage",
    )
    payload=json.loads((tmp_path/"stage"/"installed-components.json").read_text(encoding="utf-8"))
    assert payload["storage_layout"]=="durable-optional-python-v1"
    assert payload["profile_ids"]==["fixture"]
    assert payload["profiles"][0]["sha256"]==DependencyService._profile_sha256(profile)
    installed=payload["installed_distributions"][0]
    assert installed["name"]=="fixture-package" and installed["version"]=="1.0"
    assert installed["license_expression"]=="MIT"
    assert installed["license_files"][0]["path"].endswith(".dist-info/LICENSE")


def test_staged_record_normalization_preserves_csv_escaped_package_paths(tmp_path):
    site=tmp_path/"python"; _write_fake_distribution(site,"fixture-package","1.0")
    _add_fake_recorded_file(
        site,"fixture-package","1.0","fixture_package/data,part.txt",
    )
    distribution=next(importlib_metadata.distributions(path=[str(site)]))
    assert DependencyService._distribution_record_valid(distribution)
    DependencyService._normalize_staged_distribution_record(distribution,site)
    normalized=next(importlib_metadata.distributions(path=[str(site)]))
    assert DependencyService._distribution_record_valid(normalized)
    assert any(str(value)=="fixture_package/data,part.txt" for value in normalized.files or ())


def test_setuptools_shape_preserves_nested_vendored_record(tmp_path):
    site=tmp_path/"python"; _write_fake_distribution(site,"setuptools","83.0.0")
    nested="setuptools/_vendor/zipp-3.23.0.dist-info/RECORD"
    _add_fake_recorded_file(site,"setuptools","83.0.0",nested)
    nested_before=(site/nested).read_bytes()
    distribution=next(importlib_metadata.distributions(path=[str(site)]))
    assert DependencyService._distribution_record_valid(distribution)
    DependencyService._normalize_staged_distribution_record(distribution,site)
    normalized=next(importlib_metadata.distributions(path=[str(site)]))
    assert DependencyService._distribution_record_valid(normalized)
    assert (site/nested).read_bytes()==nested_before


def test_optional_profile_install_uses_complete_hash_lock_and_reviewed_index():
    with TemporaryDirectory() as folder:
        root=Path(folder); contract=root/"profiles.json"
        contract.write_text(json.dumps({
            "schema_version":1,"roadmap_id":"REL-03",
            "target":{"python":sys.version.split()[0]},
            "profiles":{"joycaption":{
                "support":"supported","display_name":"Reviewed JoyCaption",
                "hardware":{"requires_nvidia_gpu":True},
                "roots":["torch==2.7.0+cu128"],
                "packages":[{
                    "name":"torch","version":"2.7.0+cu128","sha256":"a"*64,
                    "source_index":"https://download.pytorch.org/whl/cu128",
                }],
            }},
        }),encoding="utf-8")
        captured={}; progress=[]

        def install(command,**_kwargs):
            captured["command"]=command
            lock=Path(command[command.index("--requirement")+1])
            captured["lock"]=lock.read_text(encoding="utf-8")
            target=Path(command[command.index("--target")+1])
            _write_fake_distribution(target,"torch","2.7.0+cu128")

        with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), \
             patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",root/"optional-components"), \
             patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",root/"legacy.json"), \
             patch("core.dependencies.shutil.which",return_value="nvidia-smi.exe"), \
             patch("core.dependencies.subprocess.run",side_effect=install):
            result=DependencyService(AppSettings()).install_profile(
                "joy",progress=lambda current,total,message:
                progress.append((current,total,message)),
            )
        inventory=json.loads((root/"optional-components"/"installed-components.json").read_text(encoding="utf-8"))
    assert result=="Installed reviewed profile: Reviewed JoyCaption"
    assert "--require-hashes" in captured["command"]
    assert "--only-binary=:all:" in captured["command"]
    assert "--no-deps" in captured["command"] and "--target" in captured["command"]
    assert "https://download.pytorch.org/whl/cu128" in captured["command"]
    assert captured["lock"]=="torch==2.7.0+cu128 --hash=sha256:"+("a"*64)+"\n"
    assert inventory["profile_ids"]==["joycaption"]
    assert inventory["installed_distributions"][0]["name"]=="torch"
    assert all(current==1 and total==0 for current,total,_message in progress)
    assert [message for _current,_total,message in progress]==[
        "Checking retained local AI packages…",
        "Acquiring 1 missing reviewed AI package…",
        "Recording the combined AI package inventory…",
        "Verifying the combined AI environment before activation…",
        "Activating the verified combined AI environment…",
    ]


def test_real_profile_shape_stages_wd_and_joycaption_union_with_escaped_paths(tmp_path):
    payload=json.loads((ROOT/"tools"/"optional-ai-profiles.json").read_text(encoding="utf-8"))
    joy_profile=payload["profiles"]["joycaption"]
    bitsandbytes=next(
        value for value in joy_profile["packages"]
        if value["name"]=="bitsandbytes"
    )
    assert "bitsandbytes==0.48.1" in joy_profile["roots"]
    assert bitsandbytes=={
        "filename":"bitsandbytes-0.48.1-py3-none-win_amd64.whl",
        "name":"bitsandbytes",
        "sha256":"d7d3f9b00b132bb25f09320ee07ccbfae8c1e0ea11cae48fbf7e1eff9943c7b4",
        "source_index":"https://pypi.org/simple",
        "version":"0.48.1",
    }
    payload["target"]["python"]=sys.version.split()[0]
    contract=tmp_path/"profiles.json"; contract.write_text(json.dumps(payload),encoding="utf-8")
    optional_root=tmp_path/"data"/"optional-components"
    installs=[]

    def install(command,**_kwargs):
        installs.append(command)
        target=Path(command[command.index("--target")+1])
        lock=Path(command[command.index("--requirement")+1])
        for line in lock.read_text(encoding="utf-8").splitlines():
            requirement=line.split(maxsplit=1)[0]
            name,version=requirement.split("==",1)
            _write_fake_distribution(target,name,version)
            if name.casefold()=="sympy":
                _add_fake_recorded_file(
                    target,name,version,"sympy/fixtures/value,with-comma.txt",
                )

    with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), \
         patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",optional_root), \
         patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy.json"), \
         patch("core.dependencies.shutil.which",return_value="nvidia-smi.exe"), \
         patch("core.dependencies.subprocess.run",side_effect=install):
        service=DependencyService(AppSettings(wd_execution_provider="auto"))
        service.install_profile("wd")
        service.install_profile("joy")
    assert len(installs)==2
    inventory=json.loads((optional_root/"installed-components.json").read_text(encoding="utf-8"))
    assert inventory["profile_ids"]==["joycaption","wd-cuda"]
    expected={
        DependencyService._normalize_distribution(value["name"])
        for profile_id in inventory["profile_ids"]
        for value in payload["profiles"][profile_id]["packages"]
    }
    assert len(inventory["installed_distributions"])==len(expected)
    with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), \
         patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",optional_root), \
         patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy.json"), \
         patch("core.dependencies.shutil.which",return_value="nvidia-smi.exe"), \
         patch("core.dependencies.subprocess.run") as no_download:
        DependencyService(AppSettings()).install_profile("joy")
    no_download.assert_not_called()


def test_durable_optional_profile_survives_core_runtime_replacement_without_download(tmp_path):
    contract=tmp_path/"profiles.json"; _write_profile_contract(contract)
    optional_root=tmp_path/"application"/"data"/"optional-components"
    runtime=tmp_path/"application"/"data"/"runtime"; runtime.mkdir(parents=True)
    (runtime/"core.txt").write_text("old runtime",encoding="utf-8")
    calls=[]

    def install(command,**_kwargs):
        calls.append(command)
        target=Path(command[command.index("--target")+1])
        _write_fake_distribution(target,"fixture-package","1.0")

    patches=(
        patch("core.dependencies.OPTIONAL_AI_PROFILES",contract),
        patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",optional_root),
        patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy.json"),
        patch("core.dependencies.shutil.which",return_value=None),
    )
    with patches[0],patches[1],patches[2],patches[3], \
         patch("core.dependencies.subprocess.run",side_effect=install):
        DependencyService(AppSettings(wd_execution_provider="cpu")).install_profile("wd")
    assert len(calls)==1
    inventory_before=(optional_root/"installed-components.json").read_bytes()
    package_before=(optional_root/"python"/"fixture_package"/"__init__.py").read_bytes()

    shutil.rmtree(runtime); runtime.mkdir()
    (runtime/"core.txt").write_text("replacement runtime",encoding="utf-8")
    with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), \
         patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",optional_root), \
         patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy.json"), \
         patch("core.dependencies.shutil.which",return_value=None), \
         patch("core.dependencies.subprocess.run") as no_download:
        DependencyService(AppSettings(wd_execution_provider="cpu")).install_profile("wd")
    no_download.assert_not_called()
    assert (optional_root/"installed-components.json").read_bytes()==inventory_before
    assert (optional_root/"python"/"fixture_package"/"__init__.py").read_bytes()==package_before
    assert (runtime/"core.txt").read_text(encoding="utf-8")=="replacement runtime"


def test_legacy_reviewed_profile_migrates_from_local_files_without_download(tmp_path):
    contract=tmp_path/"profiles.json"; profile=_write_profile_contract(contract)
    runtime_root=tmp_path/"runtime"/"python"
    legacy_site=runtime_root/"Lib"/"site-packages"
    _write_fake_distribution(legacy_site,"fixture-package","1.0")
    legacy_inventory=runtime_root/"tag-manager-installed-components.json"
    legacy_inventory.write_text(json.dumps({
        "schema_version":2,
        "profile_id":"wd-cpu",
        "profile_sha256":DependencyService._profile_sha256(profile),
    }),encoding="utf-8")
    optional_root=tmp_path/"data"/"optional-components"
    original_path=list(sys.path)
    with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), \
         patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",optional_root), \
         patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",legacy_inventory), \
         patch("core.dependencies.shutil.which",return_value=None), \
         patch("core.dependencies.sys.executable",runtime_root/"python.exe"), \
         patch.object(sys,"path",[str(legacy_site),*original_path]), \
         patch("core.dependencies.subprocess.run") as no_download:
        DependencyService(AppSettings(wd_execution_provider="cpu")).install_profile("wd")
    no_download.assert_not_called()
    assert (optional_root/"python"/"fixture_package"/"__init__.py").is_file()
    payload=json.loads((optional_root/"installed-components.json").read_text(encoding="utf-8"))
    assert payload["profile_ids"]==["wd-cpu"]


def test_optional_profile_stage_failure_preserves_verified_previous_environment(tmp_path):
    contract=tmp_path/"profiles.json"; _write_profile_contract(contract)
    optional_root=tmp_path/"data"/"optional-components"

    def install(command,**_kwargs):
        _write_fake_distribution(
            Path(command[command.index("--target")+1]),"fixture-package","1.0",
        )

    common=(
        patch("core.dependencies.OPTIONAL_AI_PROFILES",contract),
        patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",optional_root),
        patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy.json"),
        patch("core.dependencies.shutil.which",return_value=None),
    )
    with common[0],common[1],common[2],common[3], \
         patch("core.dependencies.subprocess.run",side_effect=install):
        service=DependencyService(AppSettings(wd_execution_provider="cpu"))
        service.install_profile("wd")
    before=(optional_root/"installed-components.json").read_bytes()
    with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), \
         patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",optional_root), \
         patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy.json"), \
         patch("core.dependencies.shutil.which",return_value=None), \
         patch.object(
             DependencyService,"_write_installed_component_inventory",
             side_effect=OSError("simulated inventory write failure"),
         ), pytest.raises(OSError,match="simulated"):
        DependencyService(AppSettings(wd_execution_provider="cpu")).install_profile("wd")
    assert (optional_root/"installed-components.json").read_bytes()==before
    assert not list(optional_root.parent.glob(".optional-components-install-*"))


def test_optional_profile_restart_restores_interrupted_atomic_swap(tmp_path):
    contract=tmp_path/"profiles.json"; _write_profile_contract(contract)
    optional_root=tmp_path/"data"/"optional-components"

    def install(command,**_kwargs):
        _write_fake_distribution(
            Path(command[command.index("--target")+1]),"fixture-package","1.0",
        )

    with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), \
         patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",optional_root), \
         patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy.json"), \
         patch("core.dependencies.shutil.which",return_value=None), \
         patch("core.dependencies.subprocess.run",side_effect=install):
        DependencyService(AppSettings(wd_execution_provider="cpu")).install_profile("wd")
    backup=optional_root.with_name("optional-components.previous")
    optional_root.rename(backup)
    stray=optional_root.parent/".optional-components-install-interrupted"; stray.mkdir()
    with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), \
         patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",optional_root), \
         patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy.json"):
        recovered=DependencyService(AppSettings(wd_execution_provider="cpu"))
    assert recovered.recovered_optional_components
    assert (optional_root/"python"/"fixture_package"/"__init__.py").is_file()
    assert not backup.exists() and not stray.exists()


def test_completed_optional_swap_cleanup_does_not_repeat_integrity_verification(tmp_path):
    optional_root=tmp_path/"data"/"optional-components"
    backup=optional_root.with_name("optional-components.previous")
    optional_root.mkdir(parents=True); backup.mkdir()
    (optional_root/"new.txt").write_text("verified replacement",encoding="utf-8")
    (backup/"old.dll").write_text("in use",encoding="utf-8")
    original_path=list(sys.path)

    with patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",optional_root), \
         patch.object(sys,"path",original_path), \
         patch.object(
             DependencyService,"_optional_environment_valid",
             side_effect=AssertionError("completed swap cleanup must not re-hash"),
         ), patch(
             "core.dependencies.shutil.rmtree",
             side_effect=PermissionError("simulated loaded DLL"),
         ):
        recovered=DependencyService._recover_interrupted_optional_install()
    assert not recovered and backup.exists() and (optional_root/"new.txt").is_file()

    with patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",optional_root), \
         patch.object(sys,"path",original_path), \
         patch.object(
             DependencyService,"_optional_environment_valid",
             side_effect=AssertionError("completed swap cleanup must not re-hash"),
         ):
        recovered=DependencyService._recover_interrupted_optional_install()
    assert not recovered and not backup.exists() and (optional_root/"new.txt").is_file()


def test_optional_swap_reports_deferred_cleanup_for_loaded_prior_files(tmp_path):
    optional_root=tmp_path/"data"/"optional-components"
    stage=tmp_path/"data"/".optional-components-install-fixture"
    optional_root.mkdir(parents=True); stage.mkdir()
    (optional_root/"old.dll").write_text("old",encoding="utf-8")
    (stage/"new.txt").write_text("new",encoding="utf-8")
    real_rmtree=shutil.rmtree

    def locked_cleanup(path,*args,**kwargs):
        if Path(path)==optional_root.with_name("optional-components.previous"):
            raise PermissionError("simulated loaded DLL")
        return real_rmtree(path,*args,**kwargs)

    with patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",optional_root), \
         patch("core.dependencies._activate_optional_component_site"), \
         patch("core.dependencies.shutil.rmtree",side_effect=locked_cleanup):
        cleanup_pending=DependencyService._commit_optional_stage(stage)
    assert cleanup_pending
    assert (optional_root/"new.txt").read_text(encoding="utf-8")=="new"
    assert (optional_root.with_name("optional-components.previous")/"old.dll").is_file()


def test_optional_profile_removal_rebuilds_retained_profile_offline(tmp_path):
    optional_root=tmp_path/"data"/"optional-components"; site=optional_root/"python"
    _write_fake_distribution(site,"wd-only","1.0")
    _write_fake_distribution(site,"joy-only","1.0")
    profiles={
        "wd-cpu":{
            "support":"supported","display_name":"WD","hardware":{"requires_nvidia_gpu":False},
            "roots":["wd-only==1.0"],
            "packages":[{"name":"wd-only","version":"1.0","sha256":"a"*64}],
        },
        "joycaption":{
            "support":"supported","display_name":"Joy","hardware":{"requires_nvidia_gpu":True},
            "roots":["joy-only==1.0"],
            "packages":[{"name":"joy-only","version":"1.0","sha256":"b"*64}],
        },
    }
    contract=tmp_path/"profiles.json"
    contract.write_text(json.dumps({
        "schema_version":1,"roadmap_id":"REL-03",
        "target":{"python":sys.version.split()[0]},"profiles":profiles,
    }),encoding="utf-8")
    DependencyService._write_installed_component_inventory(
        ("joycaption","wd-cpu"),profiles,component_site=site,target_root=optional_root,
    )
    with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), \
         patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",optional_root), \
         patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy.json"), \
         patch("core.dependencies.subprocess.run") as network:
        service=DependencyService(AppSettings(wd_execution_provider="cpu"))
        plan=service.runtime_removal_plan("joy")
        assert plan.distributions==("joy-only",)
        assert service._remove_persistent_profile("joy")
    network.assert_not_called()
    payload=json.loads((optional_root/"installed-components.json").read_text(encoding="utf-8"))
    assert payload["profile_ids"]==["wd-cpu"]
    assert (optional_root/"python"/"wd_only"/"__init__.py").is_file()
    assert not (optional_root/"python"/"joy_only").exists()


@pytest.mark.parametrize("profile_id",("wd-cpu","wd-cuda","joycaption"))
def test_verified_optional_component_pack_round_trip_uses_no_network(tmp_path,profile_id):
    contract=tmp_path/"profiles.json"
    source_root=tmp_path/"source"/"optional-components"

    with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), \
         patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",source_root), \
         patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy.json"), \
         patch("core.dependencies.shutil.which",return_value="nvidia-smi.exe"):
        _write_synthetic_component_environment(source_root,contract,profile_id)
        source=DependencyService(AppSettings(wd_execution_provider="cpu"))
        pack=tmp_path/"optional-components.zip"
        message=source.export_component_pack(pack)
        info=source.inspect_component_pack(pack)
    assert "Exported verified" in message
    assert info.profile_ids==(profile_id,)
    assert info.display_names==("Synthetic reviewed profile",)
    assert info.python_version==sys.version.split()[0]
    assert info.runtime_platform.startswith("cpython-")
    assert info.file_count>=5 and info.size_bytes>0

    destination_root=tmp_path/"destination"/"optional-components"
    with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), \
         patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",destination_root), \
         patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy.json"), \
         patch("core.dependencies.shutil.which",return_value="nvidia-smi.exe"), \
         patch("core.dependencies.urllib.request.urlopen",side_effect=AssertionError("network used")), \
         patch("core.dependencies.subprocess.run",side_effect=AssertionError("network used")):
        destination=DependencyService(AppSettings(wd_execution_provider="cpu"))
        result=destination.import_component_pack(pack)
        assert destination.component_pack_available()
    assert "offline use" in result
    assert (destination_root/"python"/"fixture_package"/"__init__.py").is_file()
    assert not list(destination_root.parent.glob(".optional-components-install-*"))


@pytest.mark.parametrize("profile_id",("wd-cpu","wd-cuda","joycaption"))
def test_damaged_or_unlisted_component_pack_preserves_existing_environment(tmp_path,profile_id):
    contract=tmp_path/"profiles.json"
    source_root=tmp_path/"source"/"optional-components"
    with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), \
         patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",source_root), \
         patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy.json"):
        _write_synthetic_component_environment(source_root,contract,profile_id)
        pack=tmp_path/"components.zip"
        DependencyService(AppSettings(wd_execution_provider="cpu")).export_component_pack(pack)

    damaged=tmp_path/"damaged.zip"
    with zipfile.ZipFile(pack) as package,zipfile.ZipFile(damaged,"w",zipfile.ZIP_DEFLATED) as output:
        for info in package.infolist():
            value=package.read(info.filename)
            if info.filename.endswith("fixture_package/__init__.py"):
                value=b"x"*len(value)
            output.writestr(info.filename,value)
    unlisted=tmp_path/"unlisted.zip"
    with zipfile.ZipFile(pack) as package,zipfile.ZipFile(unlisted,"w",zipfile.ZIP_DEFLATED) as output:
        for info in package.infolist(): output.writestr(info.filename,package.read(info.filename))
        output.writestr("surprise.bin",b"unlisted")

    destination_root=tmp_path/"destination"/"optional-components"
    with patch("core.dependencies.OPTIONAL_AI_PROFILES",contract), \
         patch("core.dependencies.OPTIONAL_COMPONENT_ROOT",destination_root), \
         patch("core.dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY",tmp_path/"legacy.json"):
        _write_synthetic_component_environment(destination_root,contract,profile_id)
        marker=destination_root/"preserve.marker"; marker.write_text("existing",encoding="utf-8")
        service=DependencyService(AppSettings(wd_execution_provider="cpu"))
        with pytest.raises(RuntimeError,match="verification failed"):
            service.import_component_pack(damaged)
        with pytest.raises(RuntimeError,match="unlisted or missing"):
            service.inspect_component_pack(unlisted)
        with pytest.raises(RuntimeError,match="unsafe file path"):
            service._validated_pack_path(".",manifest_name="collectigen-components-pack.json")
    assert marker.read_text(encoding="utf-8")=="existing"
    assert not list(destination_root.parent.glob(".optional-components-install-*"))


def test_wd_profile_selection_respects_explicit_cpu_authority():
    service=DependencyService(AppSettings(wd_execution_provider="cpu"))
    with patch("core.dependencies.shutil.which",return_value="nvidia-smi.exe"), \
         patch.object(service,"_profile_installed_issues",return_value=[]), \
         patch.object(service,"_distribution_version",return_value=""), \
         patch.object(service,"_distribution_size",return_value=0), \
         patch.object(service,"_loadable",return_value=False), \
         patch.object(service,"exiftool_path",return_value=""):
        assert service.optional_profile_id("wd")=="wd-cpu"
        cuda=next(value for value in service.components() if value.name=="NVIDIA CUDA libraries")
    assert cuda.installed and cuda.version=="Not needed"
    assert "CPU profile" in cuda.detail


def test_joycaption_readiness_requires_nvidia_hardware_even_when_profile_is_installed():
    with TemporaryDirectory() as folder:
        settings=AppSettings(ai_models_directory=folder)
        service=DependencyService(settings)
        service.joy_model_dir.mkdir(parents=True)
        (service.joy_model_dir/"config.json").write_text("{}",encoding="utf-8")
        versions={
            "hugging-face-hub":"", "huggingface-hub":"0.30.2", "torch":"2.7.0+cu128",
            "transformers":"4.51.3", "accelerate":"1.6.0", "numpy":"2.2.5",
            "onnxruntime-gpu":"1.26.0",
        }

        with patch("core.dependencies.shutil.which",return_value=None), \
             patch.object(service,"_profile_installed_issues",return_value=[]), \
             patch.object(service,"_distribution_version",side_effect=lambda *names: next((versions.get(name,"") for name in names if versions.get(name,"")),"")), \
             patch.object(service,"_distribution_size",return_value=0), \
             patch.object(service,"_installed_distribution_size",return_value=0), \
             patch.object(service,"_loadable",return_value=True), \
             patch.object(service,"exiftool_path",return_value=""):
            components={value.name:value for value in service.components()}
            ready=service.capability_ready("joy")

    assert not components[DependencyService.JOY_HARDWARE_COMPONENT].installed
    assert not ready


def test_bf16_readiness_does_not_require_optional_nf4_component(tmp_path):
    settings=AppSettings(
        ai_models_directory=str(tmp_path/"models"),
        joycaption_quantization="bf16",
    )
    service=DependencyService(settings)
    service.joy_model_dir.mkdir(parents=True)
    (service.joy_model_dir/"config.json").write_text("{}",encoding="utf-8")
    versions={
        "huggingface-hub":"0.30.2",
        "torch":"2.7.0+cu128",
        "transformers":"4.51.3",
        "accelerate":"1.6.0",
        "numpy":"2.2.5",
        "onnxruntime-gpu":"1.26.0",
    }

    def profile_issues(profile):
        if profile.get("capability")=="joy":
            return ["bitsandbytes: expected 0.48.1, installed missing"]
        return []

    with patch("core.dependencies.shutil.which",return_value="nvidia-smi.exe"), \
         patch.object(service,"_profile_installed_issues",side_effect=profile_issues), \
         patch.object(
             service,"_distribution_version",
             side_effect=lambda *names:next(
                 (versions.get(name,"") for name in names if versions.get(name,"")),"",
             ),
         ), patch.object(service,"_distribution_size",return_value=0), \
         patch.object(service,"_installed_distribution_size",return_value=0), \
         patch.object(service,"_loadable",return_value=True), \
         patch.object(service,"exiftool_path",return_value=""):
        assert service.capability_ready("joy")
        bitsandbytes=service.component("BitsAndBytes")
        assert bitsandbytes is not None and not bitsandbytes.installed
        settings.joycaption_quantization="nf4"
        assert not service.capability_ready("joy")


def test_optional_profile_readiness_rejects_missing_or_version_drifted_transitives():
    profile={"packages":[
        {"name":"root","version":"1.0"},
        {"name":"transitive","version":"2.0"},
        {"name":"missing","version":"3.0"},
    ]}

    def installed(name):
        if name=="missing": raise importlib_metadata.PackageNotFoundError(name)
        return {"root":"1.0","transitive":"2.1"}[name]

    with patch("core.dependencies.metadata.version",side_effect=installed):
        issues=DependencyService._profile_installed_issues(profile)
    assert issues==[
        "transitive: expected 2.0, installed 2.1",
        "missing: expected 3.0, installed missing",
    ]


def test_joycaption_routes_reviewed_generation_controls_to_model_generate():
    class Processor:
        @staticmethod
        def apply_chat_template(*_args,**_kwargs): return "formatted"

    class Pipeline:
        processor=Processor()

        def __init__(self): self.call={}

        def __call__(self,**kwargs):
            self.call=kwargs
            return [{"generated_text":"caption"}]

    with TemporaryDirectory() as folder:
        image=Path(folder)/"image.png"
        from PIL import Image
        Image.new("RGB",(8,8),"blue").save(image)
        backend=JoyCaptionBackend(Path(folder),max_new_tokens=24,min_new_tokens=8,num_beams=1)
        pipeline=Pipeline(); backend._pipeline=pipeline
        with patch.object(JoyCaptionBackend,"_text",return_value="caption"):
            result=backend.analyze(image)
    assert result.plain_language=="caption"
    assert pipeline.call["max_new_tokens"]==24
    assert pipeline.call["generate_kwargs"]["min_new_tokens"]==8
    assert pipeline.call["generate_kwargs"]["num_beams"]==1
    assert "min_new_tokens" not in {key for key in pipeline.call if key!="generate_kwargs"}


def test_joycaption_stops_generation_cooperatively_and_discards_partial_text():
    cancelled=[False]

    class Processor:
        @staticmethod
        def apply_chat_template(*_args,**_kwargs): return "formatted"

    class Pipeline:
        processor=Processor()

        def __call__(self,**kwargs):
            cancelled[0]=True
            stopping=kwargs["generate_kwargs"]["stopping_criteria"]
            assert bool(stopping(None,None))
            return [{"generated_text":"partial caption"}]

    class StoppingCriteria:
        pass

    class StoppingCriteriaList(list):
        def __call__(self,*args,**kwargs):
            return any(item(*args,**kwargs) for item in self)

    with TemporaryDirectory() as folder:
        image=Path(folder)/"image.png"
        from PIL import Image
        Image.new("RGB",(8,8),"blue").save(image)
        backend=JoyCaptionBackend(Path(folder),max_new_tokens=24)
        backend._pipeline=Pipeline()
        transformers=SimpleNamespace(
            StoppingCriteria=StoppingCriteria,StoppingCriteriaList=StoppingCriteriaList,
        )
        with patch.dict(sys.modules,{"transformers":transformers}), \
             pytest.raises(InterruptedError,match="cancelled safely"):
                backend.analyze_with_cancellation(image,lambda:cancelled[0])


def test_joycaption_keeps_runtime_cancellation_out_of_saved_evidence():
    class Processor:
        @staticmethod
        def apply_chat_template(*_args,**_kwargs): return "formatted"

    class Pipeline:
        processor=Processor()

        def __init__(self): self.call={}

        def __call__(self,**kwargs):
            self.call=kwargs
            return [{"generated_text":"caption"}]

    class StoppingCriteria:
        pass

    class StoppingCriteriaList(list):
        pass

    with TemporaryDirectory() as folder:
        image=Path(folder)/"image.png"
        from PIL import Image
        from core import ImageRecord
        from core.ai_interrogation import result_to_evidence
        Image.new("RGB",(8,8),"blue").save(image)
        backend=JoyCaptionBackend(
            Path(folder),max_new_tokens=24,min_new_tokens=8,num_beams=4,
        )
        pipeline=Pipeline(); backend._pipeline=pipeline
        transformers=SimpleNamespace(
            StoppingCriteria=StoppingCriteria,StoppingCriteriaList=StoppingCriteriaList,
        )
        with patch.dict(sys.modules,{"transformers":transformers}), \
             patch.object(JoyCaptionBackend,"_text",return_value="caption"):
            result=backend.analyze_with_cancellation(image,lambda:False)
        evidence=result_to_evidence(image,result)
        record=ImageRecord(image)
        record.annotation.ai_evidence=[evidence]
        record.modified=True
        record.save_sidecar(force=True)
        saved=json.loads(record.sidecar_path.read_text(encoding="utf-8"))

    assert "stopping_criteria" in pipeline.call["generate_kwargs"]
    assert result.settings["max_new_tokens"]==24
    assert result.settings["min_new_tokens"]==8
    assert result.settings["num_beams"]==4
    assert "stopping_criteria" not in result.settings
    json.dumps(evidence.to_dict())
    assert saved["ai_evidence"][0]["settings"]==result.settings


def test_exiftool_checksum_failure_preserves_existing_runtime():
    with TemporaryDirectory() as folder:
        runtime=Path(folder)/"exiftool"; runtime.mkdir(); marker=runtime/"existing.txt"; marker.write_text("keep",encoding="utf-8")
        service=DependencyService(AppSettings(ai_models_directory=str(Path(folder)/"models")))
        with patch("core.dependencies.PRIVATE_EXIFTOOL_DIR",runtime), \
             patch("core.dependencies.urllib.request.urlopen",return_value=io.BytesIO(b"not the official archive")):
            with pytest.raises(RuntimeError,match="verification failed"):
                service.download_exiftool()
        assert marker.read_text(encoding="utf-8")=="keep"


@pytest.mark.skipif(os.name!="nt",reason="The ExifTool compatibility path is Windows-specific.")
def test_unicode_bundled_exiftool_uses_temporary_ascii_junction(tmp_path):
    from core import dependencies

    source=tmp_path/"Unicode Ω"/"exiftool"
    source.mkdir(parents=True)
    executable=source/"exiftool.exe"
    executable.write_bytes(b"synthetic executable")
    ascii_temp=Path(tempfile.gettempdir())
    if not str(ascii_temp.resolve(strict=False)).isascii():
        pytest.skip("The Windows test profile has no ASCII user temp path.")
    service=DependencyService(AppSettings())
    try:
        with patch("core.dependencies.PRIVATE_EXIFTOOL_DIR",source):
            launch_path=Path(service.exiftool_path())
            assert str(launch_path).isascii()
            assert launch_path.samefile(executable)
            assert launch_path.parent.is_junction()
    finally:
        dependencies._cleanup_exiftool_junction()


def test_portable_build_and_clean_package_contracts_are_present():
    builder=(ROOT/"tools"/"Build-PortableRuntime.ps1").read_text(encoding="utf-8")
    pins=json.loads((ROOT/"tools"/"runtime-pins.json").read_text(encoding="utf-8"))
    package=(ROOT/"tools"/"Build-PortablePackage.ps1").read_text(encoding="utf-8")
    clean=(ROOT/"tools"/"Test-PortablePackage.ps1").read_text(encoding="utf-8")
    launcher=(ROOT/"Start_CollectiGen.bat").read_text(encoding="utf-8")
    assert '-ApplicationRoot "%COLLECTIGEN_APP_ROOT%."' in launcher

    assert "Pins.python.sha256" in builder
    assert "Pins.exiftool.sha256" in builder
    assert pins["schema_version"]==2
    assert pins["pip_wheel"]["filename"]=="pip-26.2.1-py3-none-any.whl"
    assert "Pins.pip_wheel.sha256" in builder and "install_pip_wheel" in builder
    assert "get-pip.py" not in builder
    assert "requirements-runtime.lock" in builder and "--require-hashes" in builder
    assert "collectigen-core" in builder and "critical_files" in builder
    assert "schema_version = 2" in builder
    assert "runtime_pins_sha256" in builder and "runtime_lock_sha256" in builder
    assert builder.index("portable runtime validation failed") < builder.index("Move-Item -LiteralPath $StagePython")
    assert ".previous" in builder and "Move-Item -LiteralPath $PythonBackup -Destination $Destination" in builder
    assert "portable-package.json" in package and "runtime_manifest_sha256" in package
    assert "schema_version = 2" in package and "sha256 = (Get-FileHash" in package
    assert "release_contract.py" in package and "Apply-PendingUpdate.ps1" in package
    assert "Audit-PublicComponents.py" in package and "THIRD_PARTY_COMPONENTS.json" in clean
    assert "public-source-manifest.json" in package
    assert "Test-WindowsPrerequisites.ps1" in package and "Install-WindowsPrerequisite.ps1" in package
    prerequisite_installer=(ROOT/"tools"/"Install-WindowsPrerequisite.ps1").read_text(encoding="utf-8")
    assert "Get-AuthenticodeSignature" in prerequisite_installer
    assert "OriginalFilename" in prerequisite_installer and "VC_redist.x64.exe" in prerequisite_installer
    assert "Test-WindowsPrerequisites.ps1" in launcher and "WINDOWS_PREREQUISITES.md" in launcher
    assert "Verify-ReleaseDownload.ps1" in package and "Verify-ReleaseDownload.ps1" in clean
    assert "MicrosoftRuntimeCopies" in package and "redistributes Microsoft Visual C++ runtime DLL copies" in clean
    assert '"docs\\releases\\v$Version.md"' in package
    assert "Select-Object -First 12" in package
    assert "missing canonical notes for its application version" in clean
    assert all(value in clean for value in (
        "data\\models","data\\user","data\\optional-components","--validate-runtime",
    ))
    assert "Repair-PortableRuntime.ps1" in launcher and "--validate-runtime" in launcher
    portable_guard=launcher.index('if exist "%COLLECTIGEN_APP_ROOT%portable-package.json"')
    system_fallback=launcher.index("where pyw")
    assert portable_guard < system_fallback
    source_guard=launcher.index('if not exist "%COLLECTIGEN_APP_ROOT%portable-package.json"')
    project_python=launcher.index('if exist "%COLLECTIGEN_APP_ROOT%.venv\\Scripts\\python.exe"')
    bundled_selection=launcher.index('set "BUNDLED_PYTHON=')
    assert source_guard < project_python < bundled_selection < system_fallback
    assert 'start "" "%COLLECTIGEN_APP_ROOT%.venv\\Scripts\\pythonw.exe" "%COLLECTIGEN_APP_ROOT%qt_main.py"' in launcher
    setup=(ROOT/"tools"/"Setup-Development.ps1").read_text(encoding="utf-8")
    assert setup.index("sys.version_info >= (3, 11)") < setup.index("-m pip install")
    assert "will not install application dependencies into a system Python" in launcher
    assert "system Python for this source checkout" in launcher
    assert "Apply-PendingUpdate.ps1" in launcher and "COLLECTIGEN_TEMP_LAUNCHER" in launcher
    assert not (ROOT/"Start_Tag_Manager.bat").exists()


def test_public_component_audit_passes_structure_and_holds_unqualified_video_redistribution():
    command=[sys.executable,str(ROOT/"tools"/"Audit-PublicComponents.py"),"--root",str(ROOT)]
    structural=subprocess.run(command,capture_output=True,text=True,check=False)
    assert structural.returncode==0,structural.stdout+structural.stderr
    assert "Public component structure verified" in structural.stdout

    release=subprocess.run([*command,"--release"],capture_output=True,text=True,check=False)
    assert release.returncode==1,release.stdout+release.stderr
    assert "PyAV video runtime requires complete FFmpeg/codec attribution before redistribution" in release.stdout
    assert "no pending release decisions" not in release.stdout


def test_windows_prerequisite_check_fails_closed_and_accepts_complete_fixture():
    script=ROOT/"tools"/"Test-WindowsPrerequisites.ps1"
    required=(
        "concrt140.dll","msvcp140.dll","msvcp140_1.dll","msvcp140_2.dll",
        "msvcp140_codecvt_ids.dll","vcamp140.dll","vccorlib140.dll","vcomp140.dll",
        "vcruntime140.dll","vcruntime140_1.dll",
    )
    with TemporaryDirectory() as folder:
        root=Path(folder)
        missing=subprocess.run(
            ["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(script),"-SystemDirectory",str(root),"-MinimumVersion","0.0.0.0","-Quiet"],
            capture_output=True,text=True,check=False,
        )
        assert missing.returncode==1

        system_dll=Path(os.environ["SystemRoot"])/"System32"/"kernel32.dll"
        for name in required: shutil.copy2(system_dll,root/name)
        ready=subprocess.run(
            ["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(script),"-SystemDirectory",str(root),"-MinimumVersion","0.0.0.0","-Quiet"],
            capture_output=True,text=True,check=False,
        )
        assert ready.returncode==0,ready.stdout+ready.stderr
        outdated=subprocess.run(
            ["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(script),"-SystemDirectory",str(root),"-MinimumVersion","999.0.0.0","-Quiet"],
            capture_output=True,text=True,check=False,
        )
        assert outdated.returncode==1


def test_qt_attribution_appendix_matches_exact_wheel_and_source_evidence():
    appendix=json.loads((ROOT/"licenses"/"Qt-6.11.2-ThirdParty-Attributions.json").read_text(encoding="utf-8"))
    assert appendix["qt_version"]=="6.11.2"
    assert appendix["pyside6_essentials_wheel"]["sha256"]=="c8a29def77032773a30879f7f24415b5395ad08592d147c170824ef4c735dfc1"
    assert appendix["qt_source"]["sha256"]=="0bc81a7420e2d5c99ac241f5c37ca3fa3e666f91f178fbac4bb2b5de23b4757c"
    assert appendix["scope"]["method"]=="conservative_upstream_superset"
    assert appendix["scope"]["attribution_entry_count"]==len(appendix["attributions"])==203
    assert appendix["scope"]["unique_source_license_count"]==len(appendix["source_licenses"])==89


def test_public_component_inventory_hashes_qt_and_microsoft_runtime_binaries():
    audit=_public_component_audit_module()
    with TemporaryDirectory() as folder:
        root=Path(folder); python=root/"data"/"runtime"/"python"
        pyside=python/"Lib"/"site-packages"/"PySide6"; pyside.mkdir(parents=True)
        (pyside/"Qt6Core.dll").write_bytes(b"qt")
        (pyside/"vcruntime140.dll").write_bytes(b"microsoft-pyside")
        (pyside/"README.txt").write_text("not a binary",encoding="utf-8")
        (python/"msvcp140.dll").write_bytes(b"microsoft-python")

        qt,microsoft=audit._bundled_binary_inventory(root)

    assert [value["path"] for value in qt]==[
        "data/runtime/python/Lib/site-packages/PySide6/Qt6Core.dll",
    ]
    assert [value["path"] for value in microsoft]==[
        "data/runtime/python/Lib/site-packages/PySide6/vcruntime140.dll",
        "data/runtime/python/msvcp140.dll",
    ]
    assert qt[0]["size_bytes"]==2
    assert qt[0]["sha256"]=="1a1872551403cf30037995df127087bd06a7c81cd91885891c329e9d298f6c65"
