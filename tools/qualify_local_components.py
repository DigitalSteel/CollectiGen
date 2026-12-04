"""Check explicitly selected SDXL input bytes; never load models or tokenizers.

Reads the selected private registry, exact base/optional VAE, and four named
files per tokenizer in a contained helper. Requires authority for those reads.
No discovery, download, cache access, training or execution-readiness claim.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
from pathlib import Path
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
# The standalone controller also avoids the application's eager initializer.
package = ModuleType('_collectigen_component_cli')
package.__path__ = [str(ROOT / 'core')]
sys.modules[package.__name__] = package
components = importlib.import_module(package.__name__ + '.training_local_components')
process = importlib.import_module(package.__name__ + '.training_process')
BackgroundJobManager = importlib.import_module(package.__name__ + '.background_jobs').BackgroundJobManager
ContainedLocalComponentService = components.ContainedLocalComponentService
LocalComponentSelection, RegisteredModelSelection = components.LocalComponentSelection, components.RegisteredModelSelection
_path, TrainingProcessError = components._path, process.TrainingProcessError
_bytes, _write_new = process._bytes, process._write_new


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry', type=Path, required=True)
    parser.add_argument('--registry-revision', required=True, help='Reviewed registry snapshot digest')
    parser.add_argument('--base-id', required=True, help='Registered sha256: identity')
    parser.add_argument('--base-file', type=Path, required=True, help='Exact registered local location')
    parser.add_argument('--vae-id', help='Optional registered sha256: identity; omission selects no VAE override')
    parser.add_argument('--vae-file', type=Path)
    parser.add_argument('--tokenizer-1', type=Path, required=True)
    parser.add_argument('--tokenizer-2', type=Path, required=True)
    parser.add_argument('--expected-binding', default='', help='Prior aggregate binding SHA-256 for exact recheck')
    parser.add_argument('--model-layout', action='store_true', help='Also check the full pinned SDXL base/standalone VAE tensor layout; requires --expected-binding')
    parser.add_argument('--component-profile', action='store_true', help='Check model layout and complete tokenizer BPE/embedding capacity together; requires --expected-binding, never enables training')
    parser.add_argument('--work-root', type=Path, required=True, help='Existing control directory outside selected input locations')
    parser.add_argument('--report', type=Path, required=True, help='New aggregate report outside selected input locations')
    options = parser.parse_args(argv)
    if bool(options.vae_id) != bool(options.vae_file):
        parser.error('Select both --vae-id and --vae-file, or neither.')
    if (options.model_layout or options.component_profile) and not options.expected_binding:
        parser.error('--model-layout and --component-profile require --expected-binding')
    if options.model_layout and options.component_profile:
        parser.error('Choose --component-profile or --model-layout, not both.')
    def absolute(path):
        return os.path.abspath(path)
    selection = LocalComponentSelection(absolute(options.registry), options.registry_revision,
        RegisteredModelSelection(options.base_id, absolute(options.base_file)),
        absolute(options.tokenizer_1), absolute(options.tokenizer_2),
        RegisteredModelSelection(options.vae_id, absolute(options.vae_file)) if options.vae_id else None)
    service, jobs = ContainedLocalComponentService(), BackgroundJobManager()
    try:
        selection.validate()
        report_path = _path(absolute(options.report))
        # Validate scope before even checking whether an output path is unused.
        if any(report_path.is_relative_to(path) for path in selection.roots()):
            raise ValueError('Keep reports outside selected input locations.')
        if report_path.exists() or not report_path.parent.is_dir():
            raise ValueError('Choose a new report with an existing parent.')
        if options.component_profile:
            profile = importlib.import_module(package.__name__ + '.training_component_profile')
            service = profile.ContainedComponentProfileService()
            report = service.check_profile(selection, options.work_root, jobs, expected_binding=options.expected_binding)
        elif options.model_layout:
            layout = importlib.import_module(package.__name__ + '.training_model_layout')
            service = layout.ContainedModelLayoutService()
            report = service.check_layout(selection, options.work_root, jobs, expected_binding=options.expected_binding)
        else:
            report = service.check(selection, options.work_root, jobs, expected_binding=options.expected_binding)
        _write_new(report_path, _bytes(report))
    except (TrainingProcessError, OSError, ValueError, InterruptedError):
        print('Local component checks could not finish. Retain the owned workspace for recovery.', file=sys.stderr)
        return 2
    finally:
        jobs.shutdown()
    print(json.dumps(report, sort_keys=True))
    return 0 if report['status'] in {'inputs_checked', 'layout_checked', 'component_profile_checked'} else 2


if __name__ == '__main__':
    raise SystemExit(main())
