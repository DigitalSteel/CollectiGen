import base64
import json
from hashlib import sha256
from pathlib import Path
import zipfile

import pytest

from core import manager_version_history as history
from suite_core.discovery.component_staging import (
    INVENTORY, active_token, create_disposable_root, finish_or_recover, stage_and_activate,
)
from suite_core.installation import ComponentId

COMPONENT = ComponentId('collectigen.train')
KEY = json.loads((Path(__file__).parent.parent / 'suite_core/tests/fixtures/disposable_rsa_key.json').read_text())
N = int.from_bytes(base64.urlsafe_b64decode(KEY['modulus'] + '=' * (-len(KEY['modulus']) % 4)), 'big')
D = int.from_bytes(base64.b64decode(KEY['private_exponent']), 'big')
TRUST = json.dumps(dict(schema_version=1, keys=[dict(key_id='disposable-test-only', algorithm='rsa-pkcs1v15-sha256',
    status='active', modulus=KEY['modulus'], exponent=65537)])).encode()


def raw(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def profile(version, contents):
    return raw(dict(schema_version=1, component_id=COMPONENT.value, software_version=version,
        platform=dict(os='windows', architecture='x86_64'), runtime_kind='frozen-portable',
        files=[dict(path=name, size_bytes=len(data), sha256=sha256(data).hexdigest())
               for name, data in contents.items()]))


def sign(message):
    length = (N.bit_length() + 7) // 8
    info = bytes.fromhex('3031300d060960864801650304020105000420') + sha256(message).digest()
    encoded = b'\x00\x01' + b'\xff' * (length - len(info) - 3) + b'\x00' + info
    signed = pow(int.from_bytes(encoded, 'big'), D, N).to_bytes(length, 'big')
    return raw(dict(schema_version=1, key_id='disposable-test-only', algorithm='rsa-pkcs1v15-sha256',
        manifest_sha256=sha256(message).hexdigest(), signature=base64.b64encode(signed).decode()))


def package(folder, version):
    contents = {'bin/train.txt': b'INERT SYNTHETIC CODE; DO NOT EXECUTE'}
    inventory = profile(version, contents)
    archive = folder / ('fixture-' + version + '.zip')
    with zipfile.ZipFile(archive, 'w') as z:
        z.writestr(INVENTORY, inventory)
        for name, data in contents.items():
            z.writestr(name, data)
    manifest = raw(dict(schema_version=1, product='collectigen', component_id=COMPONENT.value,
        version=version, channel='beta', published_at='2026-10-06T00:00:00Z',
        supported_from='0.1.0-alpha.1', release_notes='Synthetic package only.',
        platform=dict(os='windows', architecture='x86_64'),
        artifacts=[dict(name=archive.name, kind='component-package',
            sha256=sha256(archive.read_bytes()).hexdigest(), size_bytes=archive.stat().st_size,
            portable_manifest_sha256=sha256(inventory).hexdigest())]))
    return archive, manifest, sign(manifest)


def setup_root(tmp_path):
    root = create_disposable_root(tmp_path / 'synthetic-install')
    old = root / 'Apps' / COMPONENT.value / '0.1.0-alpha.1'
    old.mkdir(parents=True)
    (old / 'old.txt').write_bytes(b'INERT OLD CODE')
    inventory = profile('0.1.0-alpha.1', {'old.txt': b'INERT OLD CODE'})
    (old / INVENTORY).write_bytes(inventory)
    reference = {'component_id': COMPONENT.value, 'version': '0.1.0-alpha.1',
                 'directory': old.relative_to(root).as_posix(),
                 'inventory_sha256': sha256(inventory).hexdigest()}
    base = root / 'State' / COMPONENT.value
    base.mkdir(parents=True)
    (base / 'active.json').write_bytes(raw(reference))
    return root, reference


def activate(root, reference, pkg, version):
    archive, manifest, signature = pkg
    return stage_and_activate(root, archive, component=COMPONENT, version=version,
        os_name='windows', architecture='x86_64', manifest_bytes=manifest,
        signature_bytes=signature, trust_bytes=TRUST, expected_active_token=active_token(reference),
        operator_approved=True, idle=True)


def marker_owner(root):
    return json.loads((root / '.synthetic-component-root.json').read_bytes())['owner']


def build_real_chain(tmp_path):
    root, reference = setup_root(tmp_path)
    data = tmp_path / 'data'
    data.mkdir()
    for version in ('0.2.0-alpha.1', '0.3.0-alpha.1'):
        target = activate(root, reference, package(tmp_path, version), version)
        finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST, health_verified=True)
        reference = target
    return root, data


def test_real_verified_journal_chain_is_read_only(tmp_path):
    root, data = build_real_chain(tmp_path)
    transitions = history.read_journal_transitions(root, data, COMPONENT, TRUST,
                                                  owner=marker_owner(root))
    assert [(t.from_version, t.to_version, t.phase) for t in transitions] == [
        ('0.2.0-alpha.1', '0.3.0-alpha.1', 'healthy'),
        ('0.1.0-alpha.1', '0.2.0-alpha.1', 'healthy'),
    ]
    built = history.build_history(COMPONENT.value, '0.3.0-alpha.1', transitions)
    assert built.installed == '0.3.0-alpha.1'
    assert len(built.entries) == 2
    assert all(entry.source == 'Verified local journal' for entry in built.entries)
    assert all(not entry.available for entry in built.entries)
    assert all(entry.reason == history.REASON_MISSING_PAIR for entry in built.entries)


def test_pending_update_is_explained_not_shown_as_history(tmp_path):
    root, data = build_real_chain(tmp_path)
    base = root / 'State' / COMPONENT.value
    (base / 'pending-transaction.json').write_bytes(b'{}')
    with pytest.raises(history.HistoryUnavailable) as caught:
        history.read_journal_transitions(root, data, COMPONENT, TRUST, owner=marker_owner(root))
    assert 'update is in progress' in caught.value.reason


def test_missing_journal_is_empty_not_an_error(tmp_path):
    root = create_disposable_root(tmp_path / 'empty-install')
    data = tmp_path / 'data'
    data.mkdir()
    assert history.read_journal_transitions(root, data, COMPONENT, TRUST) == ()


def test_build_history_explains_unavailable_reverse_and_saved_data():
    transitions = (
        history.JournalTransition('0.2.0-alpha.1', '0.3.0-alpha.1', 'healthy'),
        history.JournalTransition('0.1.0-alpha.1', '0.2.0-alpha.1', 'healthy'),
    )
    built = history.build_history('collectigen.train', '0.3.0-alpha.1', transitions,
        locator=('0.4.0-alpha.1',))
    assert [entry.to_version for entry in built.entries] == [
        '0.3.0-alpha.1', '0.2.0-alpha.1', '0.4.0-alpha.1']
    assert built.entries[2].source == 'Admitted release locator'
    assert built.entries[2].reason == history.REASON_LOCATOR_ONLY
    assert all(not entry.available for entry in built.entries)


def test_admitted_reverse_pair_is_the_only_way_to_show_available():
    transitions = (history.JournalTransition('0.2.0-alpha.1', '0.3.0-alpha.1', 'healthy'),)
    admitted = history.build_history('collectigen.train', '0.3.0-alpha.1', transitions,
        reverse_pairs=(history.ReversePair('0.3.0-alpha.1', '0.2.0-alpha.1',
                                           saved_data='code-only',
                                           note='Exact signed pair admitted.'),))
    assert admitted.entries[0].available
    assert admitted.entries[0].reason == 'Exact signed pair admitted.'

    snapshot = history.build_history('collectigen.train', '0.3.0-alpha.1', transitions,
        reverse_pairs=(history.ReversePair('0.3.0-alpha.1', '0.2.0-alpha.1',
                                           saved_data='snapshot',
                                           note='Saved snapshot required.'),))
    assert not snapshot.entries[0].available
    assert snapshot.entries[0].reason == history.REASON_SNAPSHOT_ONLY

    incompatible = history.build_history('collectigen.train', '0.3.0-alpha.1', transitions,
        reverse_pairs=(history.ReversePair('0.3.0-alpha.1', '0.2.0-alpha.1',
                                           saved_data='incompatible'),))
    assert not incompatible.entries[0].available
    assert incompatible.entries[0].reason == history.REASON_SAVED_DATA


class Verdict:
    def __init__(self, qualified):
        self.qualified = qualified
        self.visible = 'Saved-data compatibility text.'


def test_saved_work_pair_needs_a_qualified_verdict():
    transitions = (history.JournalTransition('0.2.0-alpha.1', '0.3.0-alpha.1', 'healthy'),)
    pair = history.ReversePair('0.3.0-alpha.1', '0.2.0-alpha.1', saved_data='saved-work')
    key = ('0.3.0-alpha.1', '0.2.0-alpha.1')

    held = history.build_history('collectigen.train', '0.3.0-alpha.1', transitions,
                                 reverse_pairs=(pair,), saved_work={key: Verdict(False)})
    assert not held.entries[0].available
    assert held.entries[0].reason == history.REASON_SAVED_DATA

    admitted = history.build_history('collectigen.train', '0.3.0-alpha.1', transitions,
                                     reverse_pairs=(pair,), saved_work={key: Verdict(True)})
    assert admitted.entries[0].available
    assert admitted.entries[0].saved_data == 'saved-work'


def test_unhealthy_prior_is_reported_as_unavailable():
    transitions = (history.JournalTransition('0.2.0-alpha.1', '0.3.0-alpha.1', 'activated'),)
    built = history.build_history('collectigen.train', '0.3.0-alpha.1', transitions)
    assert built.entries[0].reason == history.REASON_UNHEALTHY_PRIOR


def test_missing_prior_install_is_reported():
    transitions = (history.JournalTransition(None, '0.1.0-alpha.1', 'healthy'),)
    built = history.build_history('collectigen.generate', '0.1.0-alpha.1', transitions)
    assert built.entries[0].reason == history.REASON_MISSING_PRIOR


def test_dialog_renders_verified_history_and_unavailable_evidence(tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from suite_core.manager.manage_versions_ui import ManageVersionsDialog, VersionRow

    app = QApplication.instance() or QApplication([])
    transitions = (history.JournalTransition('0.2.0-alpha.1', '0.3.0-alpha.1', 'healthy'),)
    built = history.build_history('collectigen.train', '0.3.0-alpha.1', transitions,
        reverse_pairs=(history.ReversePair('0.3.0-alpha.1', '0.2.0-alpha.1',
                                           saved_data='code-only',
                                           note='Exact signed pair admitted.'),))
    unavailable = history.VersionHistory('0.1.0-alpha.1', (), history.REASON_NO_JOURNAL)
    calls = []

    def row_for(key):
        return VersionRow('0.3.0-alpha.1' if key == 'collectigen.train' else '0.1.0-alpha.1',
                          'beta', '0.3.0-alpha.1', 'Signed offer.', False, '')

    def history_for(key):
        calls.append(key)
        return built if key == 'collectigen.train' else unavailable

    class Store:
        def read(self, key):
            from types import SimpleNamespace
            return SimpleNamespace(readable=True, pin=None, update_hold='')

    dialog = ManageVersionsDialog(Store(), row_for, lambda key: None,
                                  lambda key: None, history_for=history_for)
    dialog.show()
    app.processEvents()
    try:
        dialog.component.setCurrentIndex(dialog.component.findData('collectigen.train'))
        app.processEvents()
        texts = [dialog.history.item(i).text() for i in range(dialog.history.count())]
        assert texts == ['0.2.0-alpha.1 → 0.3.0-alpha.1 · Verified local journal · Available: code-only']
        assert dialog.history.isVisible()
        assert 'Apps' not in texts[0] and 'State' not in texts[0]
        QTest.mouseClick(dialog.component, Qt.LeftButton)
        dialog.component.setCurrentIndex(dialog.component.findData('collectigen.generate'))
        app.processEvents()
        texts = [dialog.history.item(i).text() for i in range(dialog.history.count())]
        assert texts == [history.REASON_NO_JOURNAL]
        assert dialog.history.count() == 1
    finally:
        dialog.close()
