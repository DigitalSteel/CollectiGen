"""Inspect an explicitly selected trainer; optionally probe its parser in a Job.

Only explicitly selected generated experiments construct datasets/models; no training-ready claim.
The optional probe imports native training libraries in the selected environment.
"""
from __future__ import annotations

import argparse
import importlib
import json
from pathlib import Path
import sys
import time
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
# Like the component controller, standalone qualification loads only its
# stdlib service closure, never the eager application/state initializer.
package = ModuleType('_collectigen_runtime_cli')
package.__path__ = [str(ROOT / 'core')]
sys.modules[package.__name__] = package
BackgroundJobManager = importlib.import_module(package.__name__ + '.background_jobs').BackgroundJobManager
process = importlib.import_module(package.__name__ + '.training_process')
TrainingProcessError, _bytes, _write_new = process.TrainingProcessError, process._bytes, process._write_new
PROFILES = importlib.import_module(package.__name__ + '.training_runtime_qualification').PROFILES
ContainedRuntimeQualificationService = importlib.import_module(package.__name__ + '.training_preflight').ContainedRuntimeQualificationService
FileInventoryError = importlib.import_module(package.__name__ + '.training_file_inventory').FileInventoryError


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Explicit sd-scripts public source directory")
    parser.add_argument("--environment", type=Path, required=True, help="Explicit Windows virtual environment directory")
    parser.add_argument("--profile", choices=sorted(PROFILES), default="sd-scripts-requirements")
    parser.add_argument("--report", type=Path, required=True, help="New aggregate JSON report, never overwritten")
    parser.add_argument("--probe-parser", action="store_true", help="Import the selected parser with synthetic settings; no model loading")
    parser.add_argument('--synthetic-tokenizers', action='store_true',
                        help='Also measure generated local SDXL tokenizers/captions; requires --probe-parser and --python-base')
    parser.add_argument('--synthetic-model-layout', action='store_true',
                        help='Exercise storage-free SDXL meta tensors; requires parser/base Python, excludes tokenizer experiments')
    parser.add_argument('--synthetic-tensor-loading', action='store_true',
                        help='Decode tiny generated local tensor files on CPU; requires parser/base Python, excludes other experiments')
    parser.add_argument('--synthetic-model-loading', action='store_true',
                        help='Load a full generated SDXL checkpoint and VAE on CPU; needs 10 GiB disk/20 GiB free RAM, excludes other experiments')
    parser.add_argument('--native-model-loading', action='store_true',
                        help='Use ordinary local processing without forced offline overrides; requires --synthetic-model-loading')
    parser.add_argument('--synthetic-training-loop', action='store_true',
                        help='Run the generated SDXL BF16 trainer loop with accumulation and weights-only checkpoints; requires parser/base Python and no other experiment')
    parser.add_argument('--synthetic-unet-step', action='store_true',
                        help='Run two generated UNet-only LoRA GPU steps per FP16/BF16 precision; needs 8 GiB free VRAM, parser/base Python, and no other experiment')
    parser.add_argument('--synthetic-image-effects', action='store_true',
                        help='Measure generated RGB image/caption dataset effects; requires parser/base Python, excludes other experiments')
    parser.add_argument('--synthetic-dataset-package', action='store_true',
                        help='Qualify dataset JSON/blueprint mapping and verified generated-package batches; requires parser/base Python, excludes other experiments')
    parser.add_argument("--work-root", type=Path, help="Existing local control directory for contained preflight/probe workspaces; inspection defaults to the report parent")
    parser.add_argument("--python-base", type=Path, help="Explicit base Python software root; inventories it and the selected environment before the probe")
    options = parser.parse_args(argv)
    if options.probe_parser and options.work_root is None:
        parser.error("--probe-parser requires --work-root")
    if options.python_base and not options.probe_parser:
        parser.error("--python-base requires --probe-parser")
    if options.synthetic_tokenizers and (not options.probe_parser or not options.python_base):
        parser.error('--synthetic-tokenizers requires --probe-parser and --python-base')
    if options.synthetic_model_layout and (not options.probe_parser or not options.python_base or options.synthetic_tokenizers):
        parser.error('--synthetic-model-layout requires --probe-parser and --python-base, without --synthetic-tokenizers')
    if options.synthetic_tensor_loading and (not options.probe_parser or not options.python_base or options.synthetic_tokenizers or options.synthetic_model_layout):
        parser.error('--synthetic-tensor-loading requires --probe-parser and --python-base, without another experiment')
    if options.native_model_loading and not options.synthetic_model_loading:
        parser.error('--native-model-loading requires --synthetic-model-loading')
    if options.synthetic_model_loading and (not options.probe_parser or not options.python_base or options.synthetic_tokenizers or options.synthetic_model_layout or options.synthetic_tensor_loading):
        parser.error('--synthetic-model-loading requires --probe-parser and --python-base, without another experiment')
    if options.synthetic_image_effects and (not options.probe_parser or not options.python_base or options.synthetic_tokenizers or options.synthetic_model_layout or options.synthetic_tensor_loading or options.synthetic_model_loading):
        parser.error('--synthetic-image-effects requires --probe-parser and --python-base, without another experiment')
    if options.synthetic_dataset_package and (not options.probe_parser or options.synthetic_image_effects or not options.python_base or options.synthetic_tokenizers or options.synthetic_model_layout or options.synthetic_tensor_loading or options.synthetic_model_loading):
        parser.error('--synthetic-dataset-package requires --probe-parser and --python-base, without another experiment')
    if options.synthetic_unet_step and (not options.probe_parser or not options.python_base or any((options.synthetic_training_loop, options.synthetic_tokenizers, options.synthetic_model_layout, options.synthetic_tensor_loading, options.synthetic_model_loading, options.native_model_loading, options.synthetic_image_effects, options.synthetic_dataset_package))):
        parser.error('--synthetic-unet-step requires --probe-parser and --python-base, without another experiment')
    if options.synthetic_training_loop and (not options.probe_parser or not options.python_base or any((options.synthetic_unet_step, options.synthetic_tokenizers, options.synthetic_model_layout, options.synthetic_tensor_loading, options.synthetic_model_loading, options.native_model_loading, options.synthetic_image_effects, options.synthetic_dataset_package))):
        parser.error('--synthetic-training-loop requires --probe-parser and --python-base, without another experiment')
    if options.report.exists() or not options.report.parent.is_dir():
        parser.error("--report requires an existing parent and an unused file name")
    service = ContainedRuntimeQualificationService()
    jobs = BackgroundJobManager()
    try:
        last_progress = 0.0
        def progress(done, total, message):
            nonlocal last_progress
            if time.monotonic() - last_progress >= 1:
                detail = f"{done // (1024 * 1024):,}/{total // (1024 * 1024):,} MiB" if total else f"{done:,} entries"
                print(f"{message}: {detail}", file=sys.stderr, flush=True)
                last_progress = time.monotonic()
        report, _ = service.qualify(options.source, options.environment,
            options.work_root or options.report.parent, jobs, profile=options.profile,
            probe_parser=options.probe_parser, python_base=options.python_base, progress=progress,
            synthetic_tokenizers=options.synthetic_tokenizers, synthetic_model_layout=options.synthetic_model_layout,
            synthetic_tensor_loading=options.synthetic_tensor_loading, synthetic_model_loading=options.synthetic_model_loading,
            native_model_loading=options.native_model_loading, synthetic_unet_step=options.synthetic_unet_step, synthetic_training_loop=options.synthetic_training_loop,
            synthetic_image_effects=options.synthetic_image_effects, synthetic_dataset_package=options.synthetic_dataset_package)
        _write_new(options.report.absolute(), _bytes(report))
    except (TrainingProcessError, FileInventoryError) as exc:
        # These services author fixed, path-free readiness explanations.
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, ValueError, InterruptedError):
        print("Runtime qualification could not finish. Retain its owned workspace for recovery.", file=sys.stderr)
        return 2
    finally:
        jobs.shutdown()
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if report.get("status") == "parser_checked" or (not options.probe_parser and report["probe_ready"]) else 2


if __name__ == "__main__":
    raise SystemExit(main())
