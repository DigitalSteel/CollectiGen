"""Synthetic native settings merge, stale guards and exact native recovery."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError
import json
from pathlib import Path

import pytest

from core.settings import AppSettings
from core.tag_preference_publication import TagPreferenceIntent, TagPreferenceFailure, publish_tag_preferences


def saved(tmp_path):
    path = tmp_path/'settings.json'; settings = AppSettings(); settings.save(path)
    return path, settings


def intent():
    return TagPreferenceIntent((), (), ('white footwear',), ('white boots',))


def test_native_field_patch_preserves_concurrent_unknown_managed_and_history(tmp_path):
    path, settings = saved(tmp_path)
    request = intent()
    row = json.loads(path.read_bytes())
    row.update(future={'keep':[1,2]}, ui_theme='light', window_geometry='concurrent')
    row['suite_managed_settings'] = dict(schema=1, binding='a'*64, suite_id='synthetic',
        revision=1, suite_fingerprint='b'*64, detached=False, receipts={},
        groups={'appearance.theme':{'mode':'inherited','value_fingerprint':'synthetic'}})
    path.write_text(json.dumps(row), encoding='utf-8'); before = path.read_bytes()
    with ThreadPoolExecutor(max_workers=1) as pool:
        assert pool.submit(publish_tag_preferences, request, path=path).result() == request
    after = json.loads(path.read_bytes())
    assert after == {**row, 'favorite_sdxl_tags':['white footwear'], 'recent_sdxl_tags':['white boots']}
    assert any(p.read_bytes()==before for p in (tmp_path/'settings-history').glob('*.json'))
    assert settings.recent_sdxl_tags == []  # Shared/UI object was never passed to worker.
    snapshots = set((tmp_path/'settings-history').glob('*.json'))
    publish_tag_preferences(request, path=path)
    assert set((tmp_path/'settings-history').glob('*.json')) == snapshots
    with pytest.raises(FrozenInstanceError): request.recent = ()


def test_same_field_concurrent_change_refuses_without_writing(tmp_path):
    path, _ = saved(tmp_path); row = json.loads(path.read_bytes())
    row['recent_sdxl_tags'] = ['another decision']; path.write_text(json.dumps(row), encoding='utf-8')
    before = path.read_bytes()
    with pytest.raises(TagPreferenceFailure, match='changed elsewhere') as error:
        publish_tag_preferences(intent(), path=path)
    assert not error.value.retryable and path.read_bytes()==before


def test_original_native_readback_failure_restores_then_explicit_retry(tmp_path, monkeypatch):
    path, _ = saved(tmp_path); before = path.read_bytes(); original = Path.read_text
    with monkeypatch.context() as m:
        m.setattr(Path, 'read_text', lambda p,*a,**k: '{}' if p==path else original(p,*a,**k))
        with pytest.raises(TagPreferenceFailure) as error:
            publish_tag_preferences(intent(), path=path)
        assert error.value.retryable and path.read_bytes()==before
    publish_tag_preferences(intent(), path=path)
    assert AppSettings.load(path).recent_sdxl_tags == ['white boots']


def test_changed_target_after_failed_write_is_not_retryable(tmp_path, monkeypatch):
    path, _ = saved(tmp_path)
    def changed(self, target, **kwargs):
        target.write_text('{"future":"changed target"}', encoding='utf-8')
        raise OSError('synthetic changed target')
    monkeypatch.setattr(AppSettings, '_save_locked', changed)
    with pytest.raises(TagPreferenceFailure) as error:
        publish_tag_preferences(intent(), path=path)
    assert not error.value.retryable
    assert json.loads(path.read_bytes()) == {'future':'changed target'}


def test_missing_profile_is_held_without_materializing_settings(tmp_path):
    path = tmp_path/'missing.json'
    with pytest.raises(TagPreferenceFailure, match='Save the application settings'):
        publish_tag_preferences(intent(), path=path)
    assert not path.exists()


@pytest.mark.parametrize('bad', [[], ('repeated','repeated'), ('',), (' spaced ',), tuple('x'+str(i) for i in range(31))])
def test_intent_rejects_mutable_noncanonical_or_oversized_preferences(bad):
    with pytest.raises(ValueError): TagPreferenceIntent((), (), (), bad)
