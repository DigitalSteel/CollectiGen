import pytest
from suite_core.discovery import component_staging as staging
from suite_core.tests.test_transaction_order import healthy_current
from suite_core.tests.test_component_staging import COMPONENT, TRUST, activate, data_hash, package, read_active

def test_changed_published_payload_never_becomes_active(tmp_path):
    root, original, current, journal, previous_bytes, saved_data = healthy_current(tmp_path)
    release = package(tmp_path, version='0.1.0-alpha.3')
    target = root/'Apps'/COMPONENT.value/'0.1.0-alpha.3'/'bin/manager.txt'
    def mutate(phase):
        if phase == 'version_published':
            target.write_bytes(b'X' * target.stat().st_size)
    with pytest.raises(staging.StagingHold):
        activate(root, current, release, version='0.1.0-alpha.3', failpoint=mutate)
    assert read_active(root)==current
    failed_bytes=target.read_bytes()
    assert failed_bytes and set(failed_bytes)=={ord('X')}
    assert staging.finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST)==current
    assert journal.read_bytes()==previous_bytes
    assert staging.finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST, rollback_approved=True)==original
    assert target.read_bytes()==failed_bytes
    assert data_hash(root)==saved_data
