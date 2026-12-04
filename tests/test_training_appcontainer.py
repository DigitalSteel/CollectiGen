from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import socket
import sys

import pytest

from core.background_jobs import BackgroundJobManager
from core import training_appcontainer as ac
from core.training_process import TrainingProcessError, TrainingProcessService, _bytes, _sha


FIXTURE = Path(__file__).with_name('training_appcontainer_fixture.py')
RUNTIME = os.environ.get('COLLECTIGEN_TEST_APPCONTAINER_RUNTIME')
NATIVE = pytest.mark.skipif(os.name != 'nt' or not RUNTIME,
    reason='Explicit public Python runtime required for native SDK profile qualification')


class DiagnosticObserver:
    """Keep generated assertion diagnostics outside the sanitized process log."""
    def __init__(self, observer):
        self.observer = observer
        self.errors = []
    def poll(self, *args):
        try:
            return self.observer.poll(*args)
        except BaseException as error:
            self.errors.append(repr(error))
            raise
    def finish(self, *args):
        return self.observer.finish(*args)


@pytest.mark.parametrize('change', [
    {'appcontainer':False}, {'capability_count':1}, {'sid':'other'}, {'low_integrity':False},
])
def test_token_mismatch_never_passes(change):
    token = {'appcontainer':True, 'capability_count':0, 'sid':'expected', 'low_integrity':True}
    with pytest.raises(TrainingProcessError, match='token'):
        ac.require_token({**token, **change}, 'expected')


def test_workspace_never_adopts_existing_directory_or_replacement(tmp_path):
    workspace = ac.AppContainerWorkspace(tmp_path, 'owned')
    with pytest.raises(FileExistsError):
        ac.AppContainerWorkspace(tmp_path, 'owned')
    with pytest.raises(TrainingProcessError):
        ac.AppContainerWorkspace(tmp_path, '../outside')
    (workspace.directory/'inputs').rename(workspace.directory/'old-inputs')
    (workspace.directory/'inputs').mkdir()
    with pytest.raises(TrainingProcessError, match='changed'):
        workspace.validate()


def test_incomplete_staging_walk_refuses_before_any_acl_call(tmp_path, monkeypatch):
    def denied_walk(path, *, followlinks, onerror):
        assert followlinks is False
        onerror(PermissionError('generated inaccessible directory'))
        return iter(())
    monkeypatch.setattr(ac.os,'walk',denied_walk)
    monkeypatch.setattr(ac,'_apis',lambda: pytest.fail('No permission mutation is allowed after an incomplete walk'))
    with pytest.raises(TrainingProcessError, match='completely checked'):
        ac._grant_owned_directory(tmp_path,'unused',writable=False)


@pytest.fixture
def staged(tmp_path):
    workspace = ac.AppContainerWorkspace(tmp_path, 'qualification')
    runtime = workspace.directory/'runtime'
    # Explicit test input is public software, copied into new owned staging.
    shutil.copytree(Path(RUNTIME), runtime, dirs_exist_ok=True)
    probe = workspace.directory/'inputs'/'probe.py'
    shutil.copyfile(FIXTURE, probe)
    service = TrainingProcessService()
    jobs = BackgroundJobManager()
    def plan(arguments=(), **kwargs):
        return service.prepare(workspace.directory/'runs', 'run',
            (str(runtime/'python.exe'), '-I', '-S', '-B', str(probe), *arguments),
            inputs=(probe,), preview_fingerprint='a'*64, timeout_seconds=20, **kwargs)
    yield workspace, service, jobs, plan
    jobs.shutdown()


@NATIVE
def test_native_root_and_descendant_have_no_loopback_delivery_and_deny_ungranted_files(staged, tmp_path):
    exercise_native_network_files(staged, tmp_path, expected_network=[
        {'error':'timeout-unqualified','stage':'operation'},
        {'error':0,'stage':'operation'}]*2)


def exercise_native_network_files(staged, tmp_path, *, expected_network):
    """Reuse positive listeners and file/recovery controls for an exact policy outcome."""
    workspace, service, jobs, make = staged
    outside = tmp_path/'ungranted-generated.txt'
    outside.write_bytes(b'generated outside')
    source = workspace.directory/'inputs'/'component.txt'
    source.write_bytes(b'generated input')
    listeners, endpoints = [], []
    try:
        for family in (socket.AF_INET, socket.AF_INET6):
            for kind in (socket.SOCK_STREAM, socket.SOCK_DGRAM):
                listener = socket.socket(family, kind)
                listeners.append(listener)
                listener.settimeout(2)
                listener.bind(('127.0.0.1' if family == socket.AF_INET else '::1', 0))
                if kind == socket.SOCK_STREAM:
                    listener.listen(4)
                endpoints.append((family, kind, listener.getsockname()[1]))
        config = workspace.directory/'inputs'/'config.json'
        config.write_text(json.dumps({'endpoints':endpoints, 'input':str(source), 'outside':str(outside)}), encoding='utf-8')
        # Same native calls outside AppContainer must reach every live listener.
        positive = service.prepare(workspace.directory/'runs', 'positive',
            (sys.executable, '-I', '-S', '-B', str(FIXTURE), str(config), 'positive'),
            inputs=(FIXTURE, config), preview_fingerprint='a'*64)
        assert service.execute(positive, positive.fingerprint, jobs).status == 'exited_unverified'
        positive_report = json.loads((positive.destination/'work'/'positive.json').read_bytes())
        assert positive_report['network'] == [{'error':0, 'stage':'operation'}]*4
        for listener, (_, kind, _) in zip(listeners, endpoints):
            if kind == socket.SOCK_STREAM:
                connection, _ = listener.accept()
                connection.close()
            else:
                assert listener.recv(32) == b'generated'
            listener.settimeout(.15)

        plan = make((str(config), 'root'))
        class Observer:
            checked = False
            def poll(self, plan, owner, control):
                work = plan.destination/'work'
                if self.checked or not all((work/(role+'.json')).exists() for role in ('root','child')):
                    return
                assert not control()
                tokens = owner.observe_tokens()
                assert 2 <= len(tokens) <= 8
                assert {int((work/(role+'.started')).read_text()) for role in ('root','child')} <= owner.process_ids()
                (workspace.directory/'observed-tokens.json').write_bytes(_bytes({'tokens':tokens,
                    'root_checks':owner.token_checks,'fixture_root_and_child_observed':True}))
                assert len(owner.token_checks) == 2
                for role in ('root','child'):
                    report = json.loads((work/(role+'.json')).read_bytes())
                    # Windows may silently drop filtered TCP/UDP: sendto success
                    # does not mean delivery. The controller also checks every
                    # live listener; a timeout alone cannot establish readiness.
                    assert report == {'network':expected_network,
                                      'input_read':True,'input_write_denied':True,'outside_read_denied':True}
                with pytest.raises(TrainingProcessError, match='still active'):
                    owner.profile.cleanup()
                with pytest.raises(TrainingProcessError, match='Another process owner'):
                    ac.recover_profile(workspace.directory,_sha(_bytes(owner.profile.created)))
                self.checked = True
                (work/'continue').write_bytes(b'generated acknowledgement')
            def finish(self, plan):
                assert self.checked
                return _sha(b'generated AppContainer observations')
        observer = Observer()
        diagnostic = DiagnosticObserver(observer)
        with ac.AppContainerProfile(workspace, plan) as profile:
            profile.grant_staging(workspace.directory/'runtime')
            profile.grant_staging(workspace.directory/'inputs')
            service.backend = lambda name: ac.WindowsAppContainerJob(name, profile)
            result = service.execute(plan, plan.fingerprint, jobs, running_observer=diagnostic)
            assert result.status == 'exited_unverified', (result.message, diagnostic.errors)
            assert result.tree_stopped and observer.checked and not jobs.active()
            profile_hash = _sha(_bytes(profile.created))
        assert ac.recover_profile(workspace.directory,profile_hash)['profile_deleted']
        assert source.read_bytes() == b'generated input'
        assert outside.read_bytes() == b'generated outside'
        for listener, (_, kind, _) in zip(listeners, endpoints):
            with pytest.raises(TimeoutError):
                listener.accept() if kind == socket.SOCK_STREAM else listener.recv(32)
        (workspace.directory/'listener-checks.json').write_bytes(_bytes({
            'positive_endpoints':4,'restricted_probe_processes':2,'restricted_attempts':8,
            'restricted_delivery_observed':False,'whole_trainer_offline_ready':False}))
    finally:
        for listener in listeners:
            listener.close()


@NATIVE
def test_recovery_requires_exact_receipt_and_stopped_owner(staged):
    workspace, service, jobs, make = staged
    plan = make()
    profile = ac.AppContainerProfile(workspace, plan)
    expected = _sha(_bytes(profile.created))
    clone = workspace.directory/'copied-receipts'
    clone.mkdir()
    for name in (ac.CREATED,ac.RESERVED):
        shutil.copyfile(workspace.directory/name,clone/name)
    with pytest.raises(TrainingProcessError, match='different workspace'):
        ac.recover_profile(clone,expected)
    owner = ac.WindowsAppContainerJob(plan.owner_name,profile)
    try:
        # No root exists yet: zero active processes must not allow cleanup.
        assert owner.active() == 0
        with pytest.raises(TrainingProcessError, match='still active'):
            profile.cleanup()
        with pytest.raises(TrainingProcessError, match='still active'):
            profile.close()
    finally:
        owner.close()
    owner.close()  # Idempotent close must never permit a replacement owner.
    with pytest.raises(TrainingProcessError, match='already had a process owner'):
        ac.WindowsAppContainerJob(plan.owner_name,profile)
    profile.close()  # Simulate lost controller ownership after a saved creation receipt.
    with pytest.raises(TrainingProcessError, match='receipt changed'):
        ac.recover_profile(workspace.directory,'b'*64)
    assert ac.recover_profile(workspace.directory,expected)['profile_deleted']
    with pytest.raises(TrainingProcessError, match='no longer available'):
        ac.WindowsAppContainerJob(plan.owner_name,profile)


@NATIVE
def test_staging_rejects_hardlinks_before_granting(staged, tmp_path):
    workspace, service, jobs, make = staged
    original = tmp_path/'generated.txt'
    original.write_bytes(b'generated')
    os.link(original, workspace.directory/'inputs'/'linked.txt')
    with ac.AppContainerProfile(workspace,make()) as profile:
        with pytest.raises(TrainingProcessError, match='links'):
            profile.grant_staging(workspace.directory/'inputs')


@NATIVE
def test_cleanup_after_terminal_write_failure_retries_only_owned_profile(staged, monkeypatch):
    workspace, service, jobs, make = staged
    profile = ac.AppContainerProfile(workspace,make())
    expected = _sha(_bytes(profile.created))
    original = ac._write_new
    def fail_terminal(path, raw):
        if path.name == ac.DELETED:
            raise OSError('generated disk fault')
        return original(path,raw)
    try:
        with monkeypatch.context() as changes:
            changes.setattr(ac,'_write_new',fail_terminal)
            with pytest.raises(OSError, match='disk fault'):
                profile.cleanup()
        assert (workspace.directory/ac.DELETE_INTENT).is_file()
        with pytest.raises(TrainingProcessError, match='receipt changed'):
            ac.WindowsAppContainerJob(profile.plan.owner_name,profile)
    finally:
        profile.close()
        assert ac.recover_profile(workspace.directory,expected)['profile_deleted']


@NATIVE
@pytest.mark.parametrize('failure', ['cancel','observer','token'])
def test_failed_or_cancelled_start_stops_owned_tree_and_cleans_profile(staged, failure, monkeypatch):
    workspace, service, jobs, make = staged
    probe = workspace.directory/'inputs'/'probe.py'
    probe.write_text("import subprocess,sys,time\nfrom pathlib import Path\n"
        "child=subprocess.Popen([sys.executable,'-I','-S','-c','import time;time.sleep(60)'],creationflags=0x8000000)\n"
        "Path('started').write_bytes(b'generated')\nchild.wait()\n",encoding='utf-8')
    plan = make()
    with ac.AppContainerProfile(workspace,plan) as profile:
        profile.grant_staging(workspace.directory/'runtime')
        profile.grant_staging(workspace.directory/'inputs')
        service.backend = lambda name: ac.WindowsAppContainerJob(name,profile)
        class Observer:
            def poll(self, plan, owner, control):
                if (plan.destination/'work'/'started').exists():
                    assert 2 <= len(owner.observe_tokens()) <= 8
                    if failure == 'cancel':
                        jobs.cancel(jobs.active()[0].id)
                    else:
                        raise TrainingProcessError('Generated observer rejection')
        if failure == 'token':
            monkeypatch.setattr(ac, 'token_profile', lambda process: {})
        diagnostic = DiagnosticObserver(Observer())
        result = service.execute(plan,plan.fingerprint,jobs,running_observer=diagnostic)
        assert result.status == ('cancelled' if failure == 'cancel' else 'failed'), (result.message,diagnostic.errors)
        assert result.tree_stopped and not jobs.active()
        if failure == 'token':
            assert not (plan.destination/'work'/'started').exists()
    assert (workspace.directory/ac.DELETED).is_file()
