"""Explicit generated-only LPAC/WFP controls; creates scoped persistent host rules.

Only selected public Python software and generated fixtures are read. This tool
never grants production/offline readiness. Requires separate user authorization;
the acknowledgement flag records that authorization, it does not supply it.
"""
from __future__ import annotations
from contextlib import ExitStack
import argparse
import importlib
import json
import os
from pathlib import Path
import shutil
import socket
import sys
from types import ModuleType

root = Path(__file__).resolve().parents[1]
# Do not import the eager application/user initializer.
package = ModuleType('_collectigen_wfp_cli')
package.__path__ = [str(root/'core')]
sys.modules[package.__name__] = package

def module(name):
    return importlib.import_module(package.__name__+'.'+name)

ac, wfp, policy, events = [module(name) for name in (
    'training_appcontainer', 'training_wfp', 'training_wfp_policy', 'training_wfp_events')]
SoftwareInventoryService = module('training_file_inventory').SoftwareInventoryService
process_module = module('training_process')
TrainingProcessService, TrainingProcessError = process_module.TrainingProcessService, process_module.TrainingProcessError
_bytes, _sha, _read = process_module._bytes, process_module._sha, process_module._read
BackgroundJobManager = module('background_jobs').BackgroundJobManager


def qualify(source, parent, *, mode='controls'):
    if not __debug__:
        raise TrainingProcessError('Generated qualification requires runtime assertions to remain enabled.')
    source = Path(source).absolute()
    if mode not in ('controls', 'cancel', 'deadline', 'observer-failure', 'controller-crash'):
        raise TrainingProcessError('Choose one explicit generated control mode.')
    sources = [Path(__file__), root/'tests/training_wfp_fixture.py',
        *(Path(module(name).__file__) for name in ('training_wfp', 'training_wfp_policy', 'training_wfp_events',
            'training_registry_policy', 'training_offline_policy', 'training_appcontainer',
            'training_process', 'training_process_windows', 'training_file_inventory', 'training_source_io', 'background_jobs'))]
    source_before = {path.relative_to(root).as_posix(): _sha(_read(path)) for path in sources}
    parent = Path(parent).absolute()
    ac._assert_unredirected(parent.parent)
    if parent.is_relative_to(source) or source.is_relative_to(parent):
        raise TrainingProcessError('Keep generated work separate from selected public software.')
    parent.mkdir(exist_ok=False)
    workspace = ac.AppContainerWorkspace(parent, 'generated')
    inventory = SoftwareInventoryService()
    original = inventory.capture(source)
    inventory.save(original, parent/'original-inventory.json')
    stage = workspace.directory/'runtime'
    shutil.copytree(source, stage, dirs_exist_ok=True)
    child_python = stage/'python-child.exe'
    shutil.copyfile(stage/'python.exe', child_python)
    copied = inventory.capture(stage)
    expected = {name: digest for name, _, digest in original.files}
    expected['python-child.exe'] = expected['python.exe']
    assert {name: digest for name, _, digest in copied.files} == expected
    inventory.save(copied, parent/'staged-inventory.json')
    fixture = workspace.directory/'inputs/probe.py'
    shutil.copyfile(root/'tests/training_wfp_fixture.py', fixture)
    source_file = workspace.directory/'inputs/component.txt'
    source_file.write_bytes(b'generated input')
    outside = parent/'ungranted.txt'
    outside.write_bytes(b'generated ungranted')
    destinations = {'v4': {}, 'v6': {}}
    listeners = []
    report = {'schema_version': 1, 'policy': wfp.POLICY, 'execution_ready': False,
        'offline_execution_verified': False, 'full_loading_verified': False, 'mode': mode,
        'tcp_accept_verified': False, 'finite_controls_checked': False, 'fault_checked': False,
        'source_sha256': source_before, 'source_unchanged_verified': False,
        'source_inventory': original.summary(), 'staged_inventory': copied.summary(),
        'positive_controls': [], 'attributions': {}, 'errors': []}
    for family, tag, address in ((socket.AF_INET, 'v4', '127.0.0.1'), (socket.AF_INET6, 'v6', '::1')):
        for kind, protocol in ((socket.SOCK_STREAM, 6), (socket.SOCK_DGRAM, 17)):
            listener = socket.socket(family, kind)
            listener.bind((address, 0))
            listener.settimeout(.25)
            if kind == socket.SOCK_STREAM:
                listener.listen(8)
            port = listener.getsockname()[1]
            destinations[tag][str(protocol)] = port
            with socket.socket(family, kind) as positive:
                if kind == socket.SOCK_STREAM:
                    positive.connect((address, port))
                    connection, _ = listener.accept()
                    connection.close()
                else:
                    positive.sendto(b'positive-wfp', (address, port))
                    assert listener.recv(64) == b'positive-wfp'
            report['positive_controls'].append({'family': tag, 'protocol': protocol, 'observed': True})
            listeners.append((tag, protocol, listener))
    config = workspace.directory/'inputs/config.json'
    config.write_bytes(_bytes({'destinations': destinations, 'child_python': str(child_python),
                              'input': str(source_file), 'outside': str(outside)}))
    service = TrainingProcessService()
    jobs = BackgroundJobManager()
    plan = service.prepare(workspace.directory/'runs', 'controls',
        (str(stage/'python.exe'), '-I', '-S', '-B', str(fixture), str(config), 'root'),
        inputs=(fixture, config, source_file, child_python),
        inventories=((stage, parent/'staged-inventory.json'),), preview_fingerprint=_sha(_bytes({'mode': mode, 'policy': wfp.POLICY})),
        timeout_seconds=8 if mode == 'deadline' else 80)
    profile = ac.AppContainerProfile(workspace, plan)
    backend = owner = None
    owners = []

    class Observer:
        finished = False
        sent = set()
        fault_armed = False
        def poll(self, plan, process, control):
            if self.finished or self.fault_armed:
                return
            work = plan.destination/'work'
            for role in ('root', 'child'):
                for family, tag, address in ((socket.AF_INET, 'v4', '127.0.0.1'), (socket.AF_INET6, 'v6', '::1')):
                    key = role+'-'+tag
                    receiver = work/(key+'-receive.json')
                    if key not in self.sent and receiver.exists():
                        port = json.loads(_read(receiver))['port']
                        assert type(port) is int and 1 <= port <= 65535
                        with socket.socket(family, socket.SOCK_DGRAM) as sender:
                            sender.sendto(b'generated-inbound', (address, port))
                        (work/(key+'-sent')).write_bytes(b'generated acknowledgement')
                        self.sent.add(key)
            if not all((work/(role+'.json')).exists() for role in ('root', 'child')):
                return
            observations = process.observe_tokens()
            roles = {role: json.loads(_read(work/(role+'.json'))) for role in ('root', 'child')}
            assert {row['pid'] for row in roles.values()} <= process.process_ids()
            assert 2 <= len(observations) <= 8
            report['roles'] = roles
            report['member_tokens'] = observations
            report['root_tokens'] = process.token_checks
            for role, row in roles.items():
                assert all(item['imported'] for item in row['imports'])
                assert row['files'] == {'input_read': True, 'input_write_denied': True, 'ungranted_read_denied': True}
                assert not any(item.get('received') for item in row['attempts'])
            try:
                owner.cleanup()
            except TrainingProcessError:
                report['active_cleanup_refused'] = True
            else:
                raise AssertionError('Live owner allowed WFP cleanup')
            if mode != 'controls':
                self.fault_armed = True
                report['fault_armed'] = True
                if mode == 'controller-crash':
                    process_module._write_new(parent/'controller-ready.json', _bytes({
                        'intent_sha256': owner.plan.digest, 'installed': report['installed'],
                        'payload_started': True, 'roles': roles, 'member_tokens': observations,
                        'root_tokens': process.token_checks, 'boundaries': process.boundaries,
                        'source_sha256': source_before,
                        'source_unchanged_verified': source_before == {
                            path.relative_to(root).as_posix(): _sha(_read(path)) for path in sources},
                        'active_cleanup_refused': report['active_cleanup_refused']}))
                    os._exit(23)  # Deliberate loss of the owner, never orderly cleanup.
                if mode == 'observer-failure':
                    raise TrainingProcessError('Deliberate generated WFP observer failure')
                return
            executable = {'root': stage/'python.exe', 'child': child_python}
            for role, row in roles.items():
                report['attributions'][role] = []
                for attempt in row['attempts']:
                    if control():
                        raise InterruptedError('Generated WFP observation cancelled')
                    assert 0 <= attempt['elapsed_ns'] <= 20_000_000_000
                    if not attempt['port']:
                        result = {'status': 'held', 'reason': 'operation_did_not_reach_layer'}
                    else:
                        try:
                            result = events.inspect(owner, executable[role], protocol=attempt['protocol'],
                                port=attempt['port'], direction=attempt['direction'], start=attempt['start'], end=attempt['end'])
                        except TrainingProcessError as error:
                            result = {'status': 'held', 'reason': str(error)}
                    report['attributions'][role].append({'attempt': attempt, 'result': result})
            self.finished = True
            (work/'continue').write_bytes(b'generated acknowledgement')
        def finish(self, plan):
            assert self.finished
            return _sha(b'generated WFP root and child controls')


    class DiagnosticObserver(Observer):
        def poll(self, *args):
            try:
                return super().poll(*args)
            except BaseException as error:
                report['errors'].append({'kind': type(error).__name__, 'message': str(error)})
                raise

    try:
        backend = wfp.WindowsBackend()
        owner = wfp.Owner(profile, backend)
        report['installed'] = owner.install()
        profile.grant_staging(stage)
        profile.grant_staging(workspace.directory/'inputs')
        def create(name):
            process = policy.WindowsWfpJob(name, profile, owner)
            owners.append(process)
            return process
        service.backend = create
        observer = DiagnosticObserver()
        result = service.execute(plan, plan.fingerprint, jobs, running_observer=observer,
            should_cancel=lambda: mode == 'cancel' and observer.fault_armed)
        report['process'] = {'status': result.status, 'exit_code': result.exit_code,
            'tree_stopped': result.tree_stopped, 'message': result.message}
        report['boundaries'] = owners[0].boundaries if owners else []
        report['listener_results'] = []
        for family, protocol, listener in listeners:
            observed = False
            try:
                if protocol == 6:
                    connection, _ = listener.accept()
                    connection.close()
                else:
                    listener.recv(64)
                observed = True
            except TimeoutError:
                pass
            report['listener_results'].append({'family': family, 'protocol': protocol, 'candidate_delivery': observed})
        report['policy_after_process'] = owner.verify()
        report['original_verification'] = inventory.verify(source, parent/'original-inventory.json')
        report['staged_verification'] = inventory.verify(stage, parent/'staged-inventory.json')
        if mode == 'controls':
            expected_layers = dict(wfp.LAYERS)
            report['finite_controls_checked'] = (result.status == 'exited_unverified' and result.exit_code == 0
                and result.tree_stopped and set(report['attributions']) == {'root', 'child'}
                and set(report.get('roles', {})) == {'root', 'child'}
                and all(len(rows) == 8 and all(row['result'].get('attributed_count', 0) >= 1
                    and all(event.get('attributed') and event['layer'] == expected_layers[row['attempt']['layer']]
                        for event in row['result'].get('events', [])) for row in rows)
                    for rows in report['attributions'].values())
                and not any(row['candidate_delivery'] for row in report['listener_results']))
        else:
            report['fault_checked'] = (observer.fault_armed and result.tree_stopped
                and result.status == ('cancelled' if mode == 'cancel' else 'failed')
                and ('deadline' in result.message if mode == 'deadline' else True))
        assert source_file.read_bytes() == b'generated input' and outside.read_bytes() == b'generated ungranted'
    finally:
        try:
            if backend is not None and backend.transaction_uncertain:
                backend.close()
                backend = wfp.WindowsBackend()
                backend.bind(owner.plan)
                owner.backend = backend
            if owner is not None:
                report['cleanup'] = owner.cleanup()
            report['profile_cleanup'] = profile.cleanup()
        finally:
            # Reporting failures must not skip handle/lease cleanup. ExitStack
            # runs every callback and retains the exception chain on double faults.
            with ExitStack() as closing:
                closing.callback(jobs.shutdown)
                closing.callback(profile.close)
                if backend is not None:
                    closing.callback(backend.close)
                for _, _, listener in listeners:
                    closing.callback(listener.close)
                report['source_unchanged_verified'] = source_before == {
                    path.relative_to(root).as_posix(): _sha(_read(path)) for path in sources}
                for key in ('finite_controls_checked', 'fault_checked'):
                    report[key] = report[key] and report['source_unchanged_verified']
                (parent/'report.json').write_bytes(_bytes(report))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--python-base', type=Path, required=True, help='Explicitly authorized public Python software directory')
    parser.add_argument('--work-root', type=Path, required=True, help='Fresh generated directory; its parent must exist')
    parser.add_argument('--mode', choices=('controls', 'cancel', 'deadline', 'observer-failure', 'controller-crash'), default='controls')
    parser.add_argument('--acknowledge-authorized-wfp', action='store_true', help='Acknowledge separately authorized generated capability and exact host-rule writes')
    args = parser.parse_args(argv)
    if not args.acknowledge_authorized_wfp:
        parser.error('Separate authorization for the generated WFP experiment must be acknowledged.')
    try:
        report = qualify(args.python_base, args.work_root, mode=args.mode)
    except (OSError, RuntimeError, ValueError):
        print('Generated WFP qualification held. Retain its exact workspace for recovery.', file=sys.stderr)
        return 2
    checked = report['source_unchanged_verified'] and (
        report['finite_controls_checked'] if args.mode == 'controls' else report['fault_checked'])
    print(json.dumps({'mode': args.mode, 'checked': checked, 'process': report.get('process'),
        'cleanup': report.get('cleanup'), 'profile_cleanup': report.get('profile_cleanup')}))
    return 0 if checked else 2


if __name__ == '__main__':
    raise SystemExit(main())
