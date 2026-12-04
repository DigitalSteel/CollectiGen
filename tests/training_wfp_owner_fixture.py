"""Opt-in generated persistent-owner crash fixture; never starts a payload."""
import os
from pathlib import Path
import runpy
import sys


def main():
    if os.environ.get('COLLECTIGEN_TEST_WFP_NATIVE') != '1':
        raise RuntimeError('Explicit native WFP qualification opt-in required')
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    runpy.run_path(str(root/'conftest.py'))
    from core import training_appcontainer as ac
    from core import training_wfp as wfp
    from core.training_process import TrainingProcessService, _bytes, _sha, _write_new
    workspace = ac.AppContainerWorkspace(Path(sys.argv[1]), 'orphan')
    plan = TrainingProcessService().prepare(workspace.directory/'runs', 'never-started',
        (sys.executable, '-I', '-S', '-c', 'pass'), inputs=(), preview_fingerprint='d'*64)
    profile = ac.AppContainerProfile(workspace, plan)
    backend = wfp.WindowsBackend()
    owner = wfp.Owner(profile, backend)
    installed = owner.install()
    _write_new(workspace.directory/'controller-ready.json', _bytes({
        'intent_sha256': owner.plan.digest, 'created_sha256': _sha(_bytes(profile.created)),
        'installed': installed, 'payload_started': False}))
    # Deliberately bypass Python finalizers; persistent blocks must survive.
    os._exit(23)


if __name__ == '__main__':
    main()
