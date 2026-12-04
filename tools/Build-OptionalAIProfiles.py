from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from email.parser import BytesParser
from pathlib import Path


PROFILE_DEFINITIONS = {
    "wd-cpu": {
        "capability": "wd",
        "display_name": "SDXL Tags (portable CPU profile)",
        "roots": [
            "numpy==2.2.5",
            "onnxruntime-gpu==1.26.0",
            "huggingface-hub==0.34.4",
            "hf-xet==1.5.2",
        ],
        "separate_terms": [],
        "support": "supported",
        "compatibility_scope": "Windows x64, CPython 3.13.15; offline hash-locked wheel install, imports, pip check, and representative pinned WD ONNX CPU inference.",
        "verification": {"date":"2026-07-20","model_revision":"b25b82a03f7282e41aa2f257a52c7583b710bd1c","provider":"CPUExecutionProvider","synthetic_inference":"passed"},
    },
    "wd-cuda": {
        "capability": "wd",
        "display_name": "SDXL Tags (NVIDIA CUDA profile)",
        "roots": [
            "numpy==2.2.5",
            "onnxruntime-gpu[cuda,cudnn]==1.26.0",
            "huggingface-hub==0.34.4",
            "hf-xet==1.5.2",
        ],
        "separate_terms": ["NVIDIA CUDA and cuDNN proprietary software terms"],
        "support": "supported",
        "compatibility_scope": "Windows x64, CPython 3.13.15, NVIDIA RTX 5060 Ti/driver 610.62; offline hash-locked wheel install, imports, pip check, CUDA provider load, and representative pinned WD ONNX CUDA inference.",
        "verification": {"date":"2026-07-20","model_revision":"b25b82a03f7282e41aa2f257a52c7583b710bd1c","provider":"CUDAExecutionProvider","synthetic_inference":"passed"},
    },
    "joycaption": {
        "capability": "joy",
        "display_name": "Plain Language Descriptions (JoyCaption + Florence-2)",
        "roots": [
            "numpy==2.2.5",
            "torch==2.7.0+cu128",
            "transformers==4.56.2",
            "accelerate==1.6.0",
            "bitsandbytes==0.48.1",
            "huggingface-hub==0.34.4",
            "hf-xet==1.5.2",
        ],
        "separate_terms": ["NVIDIA CUDA runtime terms conveyed within the official PyTorch CUDA wheel"],
        "hardware": {"requires_nvidia_gpu": True, "tested_gpu":"NVIDIA GeForce RTX 5060 Ti", "tested_vram_mib":16311},
        "support": "supported",
        "compatibility_scope": "Windows x64, CPython 3.13.15, official PyTorch CUDA 12.8 wheel, NVIDIA RTX 5060 Ti/driver 610.62; native Florence-2 imports, pinned offline Florence-2 BF16 load/inference/parsing, pinned four-shard JoyCaption NF4 load/inference, and hash-locked wheel reconstruction.",
        "verification": {
            "date":"2026-07-30",
            "florence_model_revision":"0b03b6f15a4a211370fb204aee4e7dd48887ea37",
            "florence_native_offline_inference":"passed",
            "florence_output_parsing":"passed",
            "joycaption_transformers_4_56_2_inference":"passed",
            "model_revision":"ebf414ea497a020da0f82df3913e5b6cb8e9663a",
            "nf4_inference":"passed",
            "torch_cuda":"12.8",
            "synthetic_inference":"passed",
        },
    },
}


def _wheel_metadata(path: Path) -> tuple[str, str]:
    with zipfile.ZipFile(path) as archive:
        candidates=sorted(
            (name for name in archive.namelist() if name.endswith(".dist-info/METADATA")),
            key=lambda value:(value.count("/"),value.casefold()),
        )
        if not candidates:
            raise ValueError(f"{path.name} has no METADATA file")
        values=BytesParser().parsebytes(archive.read(candidates[0]))
    name=str(values.get("Name") or "").strip()
    version=str(values.get("Version") or "").strip()
    if not name or not version:
        raise ValueError(f"{path.name} has incomplete package metadata")
    return name,version


def _package(path: Path,profile_id: str) -> dict:
    name,version=_wheel_metadata(path)
    return {
        "name":name,
        "version":version,
        "filename":path.name,
        "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
        "source_index":"https://download.pytorch.org/whl/cu128" if profile_id=="joycaption" and name.casefold()=="torch" else "https://pypi.org/simple",
    }


def build(profile_directories: dict[str,Path]) -> dict:
    profiles={}
    for profile_id,definition in PROFILE_DEFINITIONS.items():
        directory=profile_directories.get(profile_id)
        if directory is None or not directory.is_dir():
            raise ValueError(f"missing wheel directory for {profile_id}")
        packages=[_package(path,profile_id) for path in sorted(directory.glob("*.whl"),key=lambda value:value.name.casefold())]
        if not packages:
            raise ValueError(f"{profile_id} contains no wheels")
        profiles[profile_id]={**definition,"packages":sorted(packages,key=lambda value:value["name"].casefold())}
    return {
        "compatibility_refresh":{
            "date":"2026-08-31",
            "installed_distribution_count":39,
            "method":"Fresh isolated reconstruction of all exact wheel-and-hash closures under the release portable runtime; import checks and pip check used no model files or user data.",
            "onnxruntime_providers":[
                "TensorrtExecutionProvider","CUDAExecutionProvider",
                "CPUExecutionProvider",
            ],
            "pip_check":"passed",
            "profile_ids":["joycaption","wd-cpu","wd-cuda"],
            "python":"3.13.15",
            "torch_cuda_available":True,
            "torch_cuda_version":"12.8",
        },
        "schema_version":1,
        "roadmap_id":"REL-03",
        "target":{"os":"Windows","architecture":"x64","python":"3.13.15"},
        "installer":{
            "sources":["https://pypi.org/simple","https://download.pytorch.org/whl/cu128"],
            "policy":"pip --require-hashes --only-binary=:all: with the complete selected profile closure",
            "optional_packages_bundled":False,
        },
        "profiles":profiles,
    }


def main() -> int:
    parser=argparse.ArgumentParser(description="Build the reviewed optional-AI wheel lock contract.")
    parser.add_argument("--profile",action="append",default=[],metavar="ID=DIR")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--requirements-directory",type=Path)
    args=parser.parse_args()
    directories={}
    for value in args.profile:
        profile_id,separator,directory=value.partition("=")
        if not separator or profile_id not in PROFILE_DEFINITIONS:
            parser.error(f"invalid profile mapping: {value}")
        directories[profile_id]=Path(directory).resolve()
    payload=build(directories)
    args.output.write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    if args.requirements_directory:
        args.requirements_directory.mkdir(parents=True,exist_ok=True)
        for profile_id,profile in payload["profiles"].items():
            lines=[
                f"{value['name']}=={value['version']} --hash=sha256:{value['sha256']}"
                for value in profile["packages"]
            ]
            (args.requirements_directory/f"{profile_id}.lock").write_text(
                "\n".join(lines)+"\n",encoding="utf-8",
            )
    return 0


if __name__=="__main__":
    raise SystemExit(main())
