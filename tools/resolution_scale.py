"""10,000-image synthetic incremental/no-op resolution qualification."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from tools.test_evidence import build_test_evidence, claim_output_directory
    output = claim_output_directory(args.output)
    from PIL import Image
    from core.resolution_policy import DimensionCache, ResolutionInspector, ResolutionPolicy, filter_records, ResolutionState
    from version import VERSION
    images = output / "synthetic-images"
    images.mkdir()
    original = images / "00000.png"
    Image.new("RGB", (12, 8), "#556677").save(original)
    paths = [original]
    synthetic_png = original.read_bytes()
    for index in range(1, 10_000):
        path = images / f"{index:05}.png"
        path.write_bytes(synthetic_png)
        paths.append(path)
    cache = DimensionCache(output / "resolution.sqlite3")
    inspector = ResolutionInspector(ResolutionPolicy(), cache)
    decoded = 0
    decode = inspector._decode
    def counted(path):
        nonlocal decoded
        decoded += 1
        return decode(path)
    inspector._decode = counted
    results = []
    try:
        for name in ("initial", "unchanged", "one_replaced"):
            if name == "one_replaced":
                temporary = images / "replacement.png"
                Image.new("RGB", (24, 16), "#778899").save(temporary)
                os.replace(temporary, paths[5000])
            before = decoded
            start = time.monotonic()
            records = inspector.inspect(paths)
            elapsed = time.monotonic() - start
            count = decoded - before
            assert len(records) == 10_000
            assert count == {"initial": 10_000, "unchanged": 0, "one_replaced": 1}[name]
            if name == "one_replaced":
                assert (records[5000].width, records[5000].height) == (24, 16)
            results.append({"phase": name, "images": len(records), "decoded": count, "seconds": elapsed})
            print(json.dumps(results[-1]), flush=True)
        before = decoded
        start = time.monotonic()
        filtered = filter_records(records, ResolutionPolicy(), [ResolutionState.BELOW_PREFERRED])
        assert len(filtered) == 10_000 and decoded == before
        results.append({"phase": "filter_only", "images": len(filtered), "decoded": 0, "seconds": time.monotonic() - start})
    finally:
        cache.close()
    report = {**build_test_evidence(ROOT, VERSION, Path(__file__)), "status": "passed", "results": results,
              "scope": "10,000 synthetic PNG files with actual decode/stat/SQLite work; tiny fixtures do not prove full-size image decode throughput."}
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Resolution scale qualification passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
