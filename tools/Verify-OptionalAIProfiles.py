from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime,timezone
from pathlib import Path

import core.dependencies as dependencies
from core.dependencies import DependencyService
from core.settings import AppSettings


PROFILE_IDS=("joycaption","wd-cpu","wd-cuda")


def _run_environment_check(site: Path, *, require_cuda: bool) -> dict:
    script="""
import importlib.metadata as metadata
import json
import sys
sys.path.insert(0,sys.argv[1])
import onnxruntime
import torch
import transformers
import accelerate
import bitsandbytes
import huggingface_hub
import numpy
payload={
    "versions":{
        name:metadata.version(name) for name in (
            "numpy","onnxruntime-gpu","torch","transformers","accelerate",
            "bitsandbytes","huggingface-hub",
        )
    },
    "onnxruntime_providers":onnxruntime.get_available_providers(),
    "torch_cuda_available":bool(torch.cuda.is_available()),
    "torch_cuda_version":str(torch.version.cuda or ""),
}
print(json.dumps(payload,sort_keys=True))
"""
    environment=os.environ.copy()
    try:
        result=subprocess.run(
            [sys.executable,"-c",script,str(site)],check=True,
            capture_output=True,text=True,env=environment,
        )
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            "Optional-profile import check failed:\n"
            +(exc.stdout+exc.stderr).strip()
        ) from exc
    payload=json.loads(result.stdout.strip().splitlines()[-1])
    if require_cuda:
        if "CUDAExecutionProvider" not in payload["onnxruntime_providers"]:
            raise RuntimeError("The verified environment did not expose ONNX Runtime CUDA.")
        if not payload["torch_cuda_available"]:
            raise RuntimeError("The verified environment did not expose PyTorch CUDA.")
    pip_check=(
        "import sys; sys.path.insert(0,sys.argv[1]); "
        "from pip._internal.cli.main import main; raise SystemExit(main(['check']))"
    )
    check=subprocess.run(
        [sys.executable,"-c",pip_check,str(site)],capture_output=True,
        text=True,env=environment,
    )
    if check.returncode:
        raise RuntimeError("pip check failed:\n"+(check.stdout+check.stderr).strip())
    payload["pip_check"]="passed"
    return payload


def main() -> int:
    parser=argparse.ArgumentParser(
        description="Reconstruct and import-check every reviewed optional-AI profile without activating it."
    )
    parser.add_argument("--output-root",type=Path,required=True)
    parser.add_argument("--allow-download",action="store_true")
    parser.add_argument("--require-cuda",action="store_true")
    parser.add_argument("--resume-existing",action="store_true")
    args=parser.parse_args()
    output=args.output_root.resolve(strict=False)
    verified=output/"verified-environment"
    if args.resume_existing:
        if not verified.is_dir() or not (verified/"installed-components.json").is_file():
            parser.error("the existing evidence directory has no complete verified environment")
    else:
        if output.exists() or output.is_symlink():
            parser.error("output root already exists; choose a fresh evidence directory")
        output.mkdir(parents=True)
        dependencies.OPTIONAL_COMPONENT_ROOT=output/"optional-components"
        dependencies.OPTIONAL_COMPONENT_INVENTORY=(
            dependencies.OPTIONAL_COMPONENT_ROOT/"installed-components.json"
        )
        dependencies.LEGACY_OPTIONAL_COMPONENT_INVENTORY=output/"legacy-components.json"
        service=DependencyService(AppSettings(wd_execution_provider="cuda"))
        stage=service._stage_optional_profiles(
            PROFILE_IDS,allow_download=bool(args.allow_download),
            progress=lambda _current,_total,message:print(message,flush=True),
        )
        stage.rename(verified)
    environment=_run_environment_check(
        verified/"python",require_cuda=bool(args.require_cuda),
    )
    contract=dependencies.OPTIONAL_AI_PROFILES.read_bytes()
    inventory=json.loads(
        (verified/"installed-components.json").read_text(encoding="utf-8")
    )
    report={
        "schema_version":1,
        "verified_at":datetime.now(timezone.utc).isoformat(),
        "python_version":sys.version.split()[0],
        "profile_ids":list(PROFILE_IDS),
        "profile_contract_sha256":hashlib.sha256(contract).hexdigest(),
        "installed_distribution_count":len(inventory["installed_distributions"]),
        "environment":environment,
    }
    (output/"verification-report.json").write_text(
        json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8",
    )
    print(json.dumps(report,indent=2,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
