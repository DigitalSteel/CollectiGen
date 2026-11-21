"""Synthetic terminal update to independent Manager Training proof admission."""
from dataclasses import replace
import json
from hashlib import sha256
from pathlib import Path

from types import SimpleNamespace

import pytest

from core.manager_launch_owner import NativeChannelProof, WindowsControlChannel
from core.manager_successor_admission import (
    OrdinarySuccessorBinding, admit_successor_selection, commit_ordinary_successor,
    ordinary_successor_contract,
)
from core.manager_update_host import CompiledManagerUpdateProfile
from suite_core.manager.bootstrap_entry import (
    EntryHold, NormalEntrySession, NormalOwnerRoute, _wire_bytes, decode_control_frame, digest_argv,
)
from tests.test_manager_successor_admission import selected, flow, service


def test_terminal_offer_is_independently_admitted(selected, monkeypatch):
    fixture, request, argv = selected
    initial = dict(manager_version=request.current_version, manager_sha256='a'*64, protocol=1,
                   minimum_bootstrap='0.1.0', maximum_bootstrap_exclusive='1.0.0',
                   manager_relative='Apps/Manager/current/CollectiGenManager.exe')
    raw = json.dumps(initial).encode()
    (fixture.root/'MANAGER_PACKAGE.json').write_bytes(raw)
    pin = sha256(raw).hexdigest()
    selection = admit_successor_selection(
        fixture.owner, fixture.recovery, request, release_side='target', argv=argv)
    fixture.recovery.starting(dict(actor='inert native boundary double'))
    fixture.recovery.healthy()
    commit_ordinary_successor(selection, initial_contract_sha256=pin)
    contract = ordinary_successor_contract(
        fixture.root, initial, initial_contract_sha256=pin,
        expected_trust_sha256=request.trust_sha256, settings_path=fixture.settings)
    successor = OrdinarySuccessorBinding(
        fixture.root, initial, pin, request.trust_sha256, fixture.settings, contract)

    def deny(*args, **kwargs):
        pytest.fail('Unexpected transport or native authority')

    profile = CompiledManagerUpdateProfile(
        trust_bytes=fixture.value.acquisition.trust, trust_sha256=request.trust_sha256,
        channel=request.channel, transport_id='synthetic', opener=deny,
        initial_prior=None, updater_sha256='a'*64, native_review=deny)
    admitted = selection.admitted
    entry = dict(pid=12, creation_filetime=1001, executable_sha256=selection.executable_sha256)
    launcher = dict(pid=13, creation_filetime=1000, executable_sha256='b'*64)
    owner = fixture.owner
    monkeypatch.setitem(owner.record, 'deployment', dict(
        root=str(admitted.layout.code_root), data=str(admitted.layout.data_root),
        entry_binding=dict(mode='portable', settings_path=str(admitted.settings_path),
                           argv_sha256=digest_argv(admitted.restart_arguments),
                           manager_sha256=selection.executable_sha256)))
    monkeypatch.setattr(owner, 'registration_snapshot',
                        lambda: dict(generation=1, roles=['manager'], roles_sha256='d'*64))
    root_profile = replace(profile, enable_training_baseline=True)
    root_launcher = SimpleNamespace(owner=owner, active_manager_version=successor.version,
                                    current_successor_selection=successor, review_update_for_close=deny)
    host = root_profile.root_host(owner=owner, admitted=admitted, launcher=root_launcher)
    root_channel = object.__new__(WindowsControlChannel)
    root_channel.transport = owner.native_transport
    root_channel.epoch = 'b'*32
    root_channel.local_witness = lambda: launcher
    root_channel.peer_witness = lambda: entry
    root_channel.qualify_binding = lambda document, *args, **kwargs: NativeChannelProof(
        sha256(_wire_bytes(document)).hexdigest(), root_channel.epoch, 1000, 1001)
    sent = []
    root_channel.write_frame = lambda raw, *, timeout: sent.append(raw)
    NormalOwnerRoute(owner, root_channel, admitted, manager_sha256=selection.executable_sha256,
                     helper_pins={}, manager_update_host=host)
    frame, = sent
    decoded = decode_control_frame(frame)
    offer = decoded['payload']
    document = offer['binding']
    binding_pin = decoded['binding_sha256']
    assert offer['training_baseline'] == host.training_baseline

    def accept(payload):
        channel = object.__new__(WindowsControlChannel)
        channel.local_witness = lambda: entry
        channel.peer_witness = lambda: launcher
        channel.qualify_binding = lambda *args, **kwargs: NativeChannelProof(
            binding_pin, document['channel_epoch'], 1001, 1000)
        raw = _wire_bytes(dict(protocol=1, sequence=1, kind='offer',
                               binding_sha256=binding_pin, payload=payload))
        channel.read_frame = lambda *, timeout: (frame if payload is offer
                                                else len(raw).to_bytes(4, 'little') + raw)
        return NormalEntrySession.accept(
            channel, admitted, expected_launcher_sha256=launcher['executable_sha256'])

    session = accept(offer)
    assert session.wire.incoming == 1
    assert session.training_baseline == offer['training_baseline']
    with pytest.raises(EntryHold, match='training_baseline_release_identity'):
        accept({key: value for key, value in offer.items() if key != 'update_profile'})

    plan, proof = profile.training_proof_for_retained_baseline(
        session=session, admitted=selection.admitted)
    assert plan.artifact_sha256 == selection.artifact_sha256
    assert proof == fixture.prepared.proof

    signature = fixture.root / Path(session.training_baseline['files']['signature']['path'])
    signature.write_bytes(b'changed after the offer')
    with pytest.raises(ValueError, match='training_proof_metadata_changed'):
        profile.training_proof_for_retained_baseline(session=session, admitted=selection.admitted)
    assert fixture.settings.read_bytes() == fixture.before
