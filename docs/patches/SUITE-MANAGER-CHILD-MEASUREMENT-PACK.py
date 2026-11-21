"""Read back a held Manager child and print the stock pack arguments.

This helper never invokes the packer. Run it from the repository with
the project interpreter and a previously authorized isolated child build.
"""
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools import build_manager_distribution as stock


def pack_command(build, vpk, *, stage_sha256, receipt_sha256, vpk_sha256):
    build = stock.unredirected(build)
    vpk = stock.unredirected(vpk)
    stock.pinned(vpk, vpk_sha256)
    receipt = stock.decode(stock.pinned(build / "CHILD_MEASUREMENT_INPUT.json", receipt_sha256))
    stock.require(
        receipt.get("schema") == 1
        and receipt.get("status") == "BUILD_ONLY_UNCONFIGURED_CHILD_MEASUREMENT"
        and all(receipt.get(field) is False for field in ("apps_launched", "signed", "native_qualified")),
        "unconfigured_child_measurement_receipt_required",
    )
    stock.require(not (build / "COMPILED_CHILD_CHECKPOINT.json").exists()
                  and not (build / "dist/CollectiGen").exists(),
                  "isolated_manager_child_output_required")
    sealed = stock.decode(stock.pinned(build / "SEALED_INPUTS.json", receipt["sealed_inputs_sha256"]))
    stock.require(sealed.get("stage_sha256") == stage_sha256 and "compiled_profile_sha256" not in sealed,
                  "unconfigured_measurement_source_changed")
    stock.pinned(build / "stage/STAGE.json", receipt["child_stage_sha256"])
    stock.pinned(build / "CollectiGenManager_ANALYSIS_CLOSURE.json", receipt["child_analysis_sha256"])
    child = build / "dist/CollectiGenManager"
    stock.require(stock.tree_inventory(child) == receipt["child_tree"], "measurement_child_tree_changed")
    exe = stock.pinned(child / "CollectiGenManager.exe", receipt["child_executable_sha256"])
    stock.require(len(exe) == receipt["child_executable_bytes"], "measurement_child_executable_changed")
    version = receipt["software_version"]
    stock.require(type(version) is str and re.fullmatch(r"0\.\d+\.\d+(?:-[A-Za-z0-9.]+)?", version),
                  "measurement_version_required")
    output = build / "velopack-measurement"
    stock.require(not output.exists() and not output.is_symlink(), "fresh_measurement_output_required")
    return [str(vpk), "pack", "--packId", "collectigen.suite-manager", "--packVersion", version,
            "--packDir", str(child), "--mainExe", "CollectiGenManager.exe", "--runtime", "win-x64",
            "--channel", "beta-win-x64", "--outputDir", str(output), "--noInst", "--skipVeloAppCheck"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", required=True, type=Path)
    parser.add_argument("--vpk", required=True, type=Path)
    for flag in ("stage-sha256", "receipt-sha256", "vpk-sha256"):
        parser.add_argument("--" + flag, required=True)
    print(json.dumps(pack_command(**vars(parser.parse_args())), indent=2))
