"""Opt-in local AI qualification; never consumes user images or model code.

The repository interpreter drives the documented launcher runtime because the
managed AI wheels target its pinned CPython ABI. No packages are installed.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    if not args.worker:
        runtime = ROOT / "data" / "runtime" / "python" / "python.exe"
        if not runtime.is_file():
            raise SystemExit("The launcher runtime is unavailable; use the documented Setup repair.")
        run = subprocess.run([str(runtime), str(Path(__file__).absolute()), "--worker",
                              "--model", str(args.model.absolute()), "--output", str(args.output.absolute())],
                             cwd=ROOT, timeout=300, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return run.returncode
    from tools.test_evidence import build_test_evidence, claim_output_directory
    output = claim_output_directory(args.output)
    os.environ["TAG_MANAGER_UI_TEST"] = "1"
    os.environ["TAG_MANAGER_UI_TEST_USER_DATA_DIR"] = str(output / "profile")
    os.environ["TAG_MANAGER_UI_TEST_CACHE_DIR"] = str(output / "cache")
    from core import dependencies  # activates only the application's managed packages
    from core.background_jobs import BackgroundJobManager
    from core.image_derivatives import DerivativeStore, preview_resize
    from core.resolution_ai import inspect_ai_model
    from PIL import Image, ImageDraw, PngImagePlugin
    from version import VERSION
    spec = inspect_ai_model(args.model)
    jobs = BackgroundJobManager()
    results = []
    def worker(job):
        jobs.prepare_ai_exclusive_work()
        for index, size in enumerate(((64, 48), (145, 81))):
            image = Image.new("RGBA", size, (45, 70, 95, 200))
            draw = ImageDraw.Draw(image)
            draw.rectangle((5, 5, size[0] - 5, size[1] - 5), outline=(220, 150, 35, 255), width=2)
            draw.line((0, 0, size[0] - 1, size[1] - 1), fill=(255, 255, 255, 180), width=1)
            source = output / f"synthetic-{index}.png"
            png = PngImagePlugin.PngInfo()
            png.add_itxt("parameters", "Synthetic C10 qualification only; exact raw evidence")
            image.save(source, pnginfo=png)
            before = source.read_bytes()
            target = tuple(v * 2 for v in size)
            plan = preview_resize(source, target, {"qualification": "synthetic"}, model_spec=spec)
            start = time.monotonic()
            store = DerivativeStore(output / "versions")
            result = store.execute(plan, cancelled=lambda: not job.checkpoint())
            elapsed = time.monotonic() - start
            assert result["state"] == "verified" and source.read_bytes() == before
            recovered = store.recover(plan["fingerprint"])
            assert recovered["state"] == "verified"
            assert store.execute(plan)["reused"]
            assert store.undo(plan["fingerprint"])["state"] == "undone"
            assert store.restore(plan["fingerprint"])["state"] == "verified"
            with Image.open(result["output"]) as check:
                assert check.size == target and check.mode == "RGBA"
                assert check.info["parameters"] == "Synthetic C10 qualification only; exact raw evidence"
            results.append({"source_size": size, "output_size": target, "seconds": elapsed,
                            "output": result["output"], "recovery_reuse_undo_restore": "passed"})
            job.update(index + 1, 2, "Synthetic AI resize qualification")
        return results
    job = jobs.submit("C10 synthetic AI qualification", worker, resource="gpu", key="qualify-resolution-ai")
    try:
        deadline = time.monotonic() + 240
        while job.state in {"queued", "running", "paused"} and time.monotonic() < deadline:
            time.sleep(.05)
        if job.state != "complete":
            jobs.cancel(job.id)
            raise RuntimeError(job.error or "Synthetic AI qualification timed out")
    finally:
        jobs.shutdown()
    report = {**build_test_evidence(ROOT, VERSION, Path(__file__)), "model": spec,
              "status": "passed", "results": results,
              "scope": "Two synthetic RGBA sources; no user images or prompts; no output-quality claim."}
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "passed", "model_sha256": spec.get("sha256"), "results": results}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
