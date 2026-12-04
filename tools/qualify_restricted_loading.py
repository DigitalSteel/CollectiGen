"""Qualify generated SDXL loading in a fresh Windows AppContainer.

Copies explicitly authorized public software and creates/deletes an owned
per-user Windows profile. Generated components only; no learned resources,
image libraries, downloads, training or application launch authority.
"""
from __future__ import annotations
import argparse
import importlib
from pathlib import Path
import sys
import time
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
# Standalone diagnostics must not import the eager application/user initializer.
package = ModuleType('_collectigen_restricted_cli')
package.__path__ = [str(ROOT/'core')]
sys.modules[package.__name__] = package
loading = importlib.import_module(package.__name__+'.training_restricted_loading')
BackgroundJobManager = importlib.import_module(package.__name__+'.background_jobs').BackgroundJobManager


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name,help_text in (
        ('source','Explicit authorized sd-scripts public source directory'),
        ('environment','Explicit authorized trainer environment directory'),
        ('python-base','Explicit authorized base Python software directory'),
        ('work-root','Existing local control directory; creates exclusive staging and run directories'),
        ('report','New report filename with an existing parent; never overwritten')):
        parser.add_argument('--'+name,type=Path,required=True,help=help_text)
    parser.add_argument('--profile',choices=sorted(loading.runtime.PROFILES),default='kohya-uv-45088f04')
    parser.add_argument('--least-privileged',action='store_true',help='Require LPAC and fresh loopback-exemption checks; never fall back to ordinary AppContainer')
    parser.add_argument('--registry-read',action='store_true',help='With --least-privileged, require the exact registryRead generated-loading candidate; grants no training or offline readiness')
    parser.add_argument('--wfp-candidate',action='store_true',help='With --least-privileged, use the separately authorized generated WFP candidate and exact scoped host rules')
    parser.add_argument('--acknowledge-authorized-wfp',action='store_true',help='Acknowledge separate capability and scoped host-rule write authorization')
    args = parser.parse_args(argv)
    if args.registry_read and not args.least_privileged:
        parser.error('--registry-read requires --least-privileged')
    if args.wfp_candidate and (not args.least_privileged or args.registry_read or not args.acknowledge_authorized_wfp):
        parser.error('--wfp-candidate requires --least-privileged, separate WFP authorization acknowledgement, and no --registry-read')
    if args.acknowledge_authorized_wfp and not args.wfp_candidate:
        parser.error('WFP acknowledgement requires the explicit WFP candidate')
    if args.report.exists() or not args.report.parent.is_dir():
        parser.error('--report needs an existing parent and an unused filename')
    service = loading.ContainedRestrictedLoadingService()
    jobs = BackgroundJobManager(); last = [0.0]
    def progress(done,total,message):
        if time.monotonic()-last[0] >= 2:
            detail = f'{done//1024**2:,}/{total//1024**2:,} MiB' if total else f'{done:,} entries'
            print(f'{message}: {detail}',file=sys.stderr,flush=True)
            last[0] = time.monotonic()
    try:
        report,_ = service.qualify(args.source,args.environment,args.python_base,args.work_root,
            jobs,profile=args.profile,progress=progress,least_privileged=args.least_privileged,registry_read=args.registry_read,wfp_candidate=args.wfp_candidate)
        if report.get('status') != 'generated_restricted_loading_checked' or report.get('generated_model_loading_in_appcontainer_verified') is not True:
            raise ValueError('Restricted evidence is incomplete.')
        schema,profile = ((4,loading.contract.WFP_PROFILE) if args.wfp_candidate else
            (3,loading.contract.REGISTRY_PROFILE) if args.registry_read else (2,loading.contract.LPAC_PROFILE))
        if args.least_privileged and (type(report.get('schema_version')) is not int or report.get('schema_version') != schema or report.get('profile') != profile):
            raise ValueError('Least-privileged evidence is incomplete.')
        loading._write_new(args.report.absolute(),loading._bytes(report))
    except (RuntimeError,OSError,ValueError,InterruptedError):
        print('Restricted qualification did not finish. Retain the owned workspace for recovery.',file=sys.stderr)
        return 2
    finally:
        jobs.shutdown()
    print('Generated restricted loading verified; offline and training readiness remain held.')
    return 0


if __name__ == '__main__': raise SystemExit(main())
