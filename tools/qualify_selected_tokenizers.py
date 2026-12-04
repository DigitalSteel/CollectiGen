"""Qualify selected local SDXL tokenizers using generated captions only.

Requires explicit authority for registry/component reads and selected software
imports. Never loads model weights, user captions, images or training data.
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
package = ModuleType('_collectigen_selected_tokenizer_cli')
package.__path__ = [str(ROOT / 'core')]
sys.modules[package.__name__] = package
binding = importlib.import_module(package.__name__ + '.training_tokenizer_binding')
components = importlib.import_module(package.__name__ + '.training_local_components')
process = importlib.import_module(package.__name__ + '.training_process')
BackgroundJobManager = importlib.import_module(package.__name__ + '.background_jobs').BackgroundJobManager


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('registry', 'base-file', 'tokenizer-1', 'tokenizer-2',
                   'source', 'environment', 'python-base', 'work-root', 'report'):
        parser.add_argument('--' + option, type=Path, required=True)
    for option in ('registry-revision', 'base-id', 'expected-binding'):
        parser.add_argument('--' + option, required=True)
    parser.add_argument('--vae-id')
    parser.add_argument('--vae-file', type=Path)
    parser.add_argument('--profile', choices=sorted(components.runtime.PROFILES), default='kohya-uv-45088f04')
    options = parser.parse_args(argv)
    if bool(options.vae_id) != bool(options.vae_file):
        parser.error('Select both --vae-id and --vae-file, or neither.')
    def path(value):
        return str(Path(os.path.abspath(value)))
    selection = components.LocalComponentSelection(path(options.registry), options.registry_revision,
        components.RegisteredModelSelection(options.base_id, path(options.base_file)),
        path(options.tokenizer_1), path(options.tokenizer_2),
        components.RegisteredModelSelection(options.vae_id, path(options.vae_file)) if options.vae_id else None)
    jobs = BackgroundJobManager()
    try:
        selection.validate()
        report_path = components._path(path(options.report))
        # This check is lexical before any report-file stat. No report can be
        # written inside any selected data or software location.
        roots = (*selection.roots(), *(Path(path(item)) for item in (options.source, options.environment, options.python_base)))
        if any(report_path.is_relative_to(root) for root in roots):
            raise ValueError('Report overlaps selected input locations.')
        if report_path.exists() or not report_path.parent.is_dir():
            raise ValueError('Select an unused report in an existing directory.')
        report, _ = binding.ContainedTokenizerBindingService().qualify_selection(
            selection, options.expected_binding, options.source, options.environment,
            options.python_base, options.work_root, jobs, profile=options.profile)
        process._write_new(report_path, process._bytes(report))
    except (OSError, ValueError, RuntimeError, InterruptedError):
        print('Tokenizer qualification did not complete. Retain the owned workspace for recovery.', file=sys.stderr)
        return 2
    finally:
        jobs.shutdown()
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if report['status'] == 'tokenizer_inputs_checked' else 2


if __name__ == '__main__':
    raise SystemExit(main())
