import pytest
from suite_core.discovery import component_staging as staging
from suite_core.tests.test_transaction_order import healthy_current
from suite_core.tests.test_component_staging import COMPONENT, TRUST, activate, data_hash, package, read_active

def test_changed_staging_leaves_active_pointer_and_previous_recovery_intact(tmp_path):
    root, _, current, journal, previous_bytes, saved_data = healthy_current(tmp_path)
    release = package(tmp_path, version='0.1.0-alpha.3')
    target = root/'Apps'/COMPONENT.value/'0.1.0-alpha.3'
    changed = []
    def mutate(phase):
        if phase == 'before_version_publish':
            directory, = journal.parent.glob('staging-*')
            file = directory/'bin/manager.txt'
            file.write_bytes(b'X' * file.stat().st_size)
            changed.append(file)
    with pytest.raises(ValueError):
        activate(root, current, release, version='0.1.0-alpha.3', failpoint=mutate)
    assert len(changed)==1
    assert read_active(root)==current
    assert journal.read_bytes()==previous_bytes
    assert not target.exists()
    assert changed[0].is_file()
    assert staging.finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST)==current
    assert journal.read_bytes()==previous_bytes
    assert data_hash(root)==saved_data
