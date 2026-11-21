from __future__ import annotations

import json
from types import SimpleNamespace

from core import dependencies
from core.dependencies import DependencyService


def test_wd_runtime_import_check_uses_exact_python_and_optional_site(monkeypatch,tmp_path):
    site=tmp_path/"optional-components"/"python"
    monkeypatch.setattr(dependencies,"_optional_component_site",lambda:site)
    calls=[]

    def run(args,**kwargs):
        calls.append((args,kwargs))
        return SimpleNamespace(
            returncode=0,stderr="",stdout=json.dumps({
                "version":"1.26.0","providers":["CPUExecutionProvider"],
                "origin":str(site/"onnxruntime"/"__init__.py"),
            }),
        )

    monkeypatch.setattr(dependencies.subprocess,"run",run)
    result=DependencyService.check_wd_runtime_import()

    assert result.loaded
    assert result.providers==("CPUExecutionProvider",)
    args,kwargs=calls[0]
    assert args[:4]==[dependencies.sys.executable,"-I","-B","-c"]
    assert args[-1]==str(site)
    assert kwargs["timeout"]==20
    assert kwargs["env"]["PYTHONDONTWRITEBYTECODE"]=="1"


def test_wd_runtime_import_check_does_not_claim_installed_dll_can_load(monkeypatch,tmp_path):
    monkeypatch.setattr(dependencies,"_optional_component_site",lambda:tmp_path/"python")
    monkeypatch.setattr(
        dependencies.subprocess,"run",
        lambda *_args,**_kwargs:SimpleNamespace(
            returncode=1,stdout="",stderr=(
                "ImportError: DLL load failed while importing "
                "onnxruntime_pybind11_state: The specified module could not be found."
            ),
        ),
    )
    result=DependencyService.check_wd_runtime_import()

    assert not result.loaded
    assert "native DLL" in result.summary
    assert "Repair" in result.summary and "restart" in result.summary


def test_wd_runtime_import_check_rejects_other_python_environment(monkeypatch,tmp_path):
    site=tmp_path/"python"
    monkeypatch.setattr(dependencies,"_optional_component_site",lambda:site)
    monkeypatch.setattr(
        dependencies.subprocess,"run",
        lambda *_args,**_kwargs:SimpleNamespace(
            returncode=0,stderr="",stdout=json.dumps({
                "version":"1.26.0","providers":["CPUExecutionProvider"],
                "origin":str(tmp_path/"other"/"onnxruntime"/"__init__.py"),
            }),
        ),
    )
    result=DependencyService.check_wd_runtime_import()

    assert not result.loaded
    assert "outside the reviewed optional components" in result.summary
