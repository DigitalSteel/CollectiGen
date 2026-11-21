from __future__ import annotations

import os
import stat
from types import SimpleNamespace
import pytest
from core import training_windows_file_identity as identity
from core.training_source_io import _identity


def test_current_identity_keeps_all_fields(tmp_path):
    path = tmp_path / 'generated.bin'
    path.write_bytes(b'generated file identity')
    assert identity.path_identity(path) == _identity(path.stat(follow_symlinks=False))
    with path.open('rb') as handle:
        assert identity.descriptor_identity(handle.fileno()) == identity.path_identity(path)


@pytest.mark.skipif(os.name != 'nt', reason='Windows native file identity')
@pytest.mark.parametrize('directory', [False, True])
def test_native_full_identity_matches_current_python(tmp_path, monkeypatch, directory):
    path = tmp_path / 'generated'
    if directory: path.mkdir()
    else: path.write_bytes(b'generated identity')
    monkeypatch.setattr(identity, 'NEEDS_NATIVE_IDENTITY', True)
    assert identity.path_identity(path) == _identity(path.stat(follow_symlinks=False))
    if not directory:
        with path.open('rb') as handle:
            assert identity.descriptor_identity(handle.fileno()) == identity.path_identity(path)


@pytest.mark.parametrize('field', ['st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_file_attributes'])
def test_ordinary_identity_never_truncates_or_ignores_fields(field):
    values = dict(st_dev=2**60 + 3, st_ino=2**100 + 7, st_size=42,
                  st_mtime_ns=51, st_file_attributes=32)
    before = _identity(SimpleNamespace(**values))
    values[field] += 1
    assert before != _identity(SimpleNamespace(**values))
    assert before[:2] == (2**60 + 3, 2**100 + 7)


def test_unavailable_path_stays_unavailable(tmp_path):
    with pytest.raises(FileNotFoundError): identity.path_identity(tmp_path / 'missing')


def test_replaced_file_changes_identity(tmp_path):
    path = tmp_path / 'generated.bin'
    path.write_bytes(b'original')
    before = identity.path_identity(path)
    retained = tmp_path / 'retained.bin'
    path.rename(retained)
    path.write_bytes(b'original')
    assert identity.path_identity(path) != before


@pytest.mark.skipif(os.name != 'nt', reason='Windows handle failure')
@pytest.mark.parametrize('query_failed',[False, True])
def test_native_handle_close_failure_is_not_reported_as_verified(tmp_path,monkeypatch,query_failed):
    path=tmp_path/'generated.bin';path.write_bytes(b'generated')
    ctypes,Info,_,_,_=identity._api()
    state=path.stat(follow_symlinks=False)
    calls=[]
    def query(handle,kind,buffer,size):
        calls.append('query')
        if query_failed:
            ctypes.set_last_error(123);return 0
        info=ctypes.cast(buffer,ctypes.POINTER(Info)).contents
        info.volume=state.st_dev
        info.file[:]=state.st_ino.to_bytes(16,'little')
        return 1
    def close(handle):
        calls.append('close');ctypes.set_last_error(456);return 0
    monkeypatch.setattr(identity,'NEEDS_NATIVE_IDENTITY',True)
    monkeypatch.setattr(identity,'_api',lambda:(ctypes,Info,lambda *a:77,query,close))
    with pytest.raises(OSError) as error:identity.path_identity(path)
    assert error.value.winerror==(123 if query_failed else 456)
    assert calls==['query','close']


def test_checked_observation_reuses_all_modern_fields_without_another_path_walk(monkeypatch):
    observed = SimpleNamespace(st_dev=2**60+3, st_ino=2**100+7, st_size=42,
        st_mtime_ns=51, st_file_attributes=32, st_mode=stat.S_IFREG)
    monkeypatch.setattr(identity, 'NEEDS_NATIVE_IDENTITY', False)
    monkeypatch.setattr(identity, '_assert_unredirected', lambda *_: pytest.fail('duplicate caller path walk'))
    assert identity.checked_path_identity('already-checked-generated-path', observed) == _identity(observed)


@pytest.mark.skipif(os.name != 'nt', reason='Windows native identity')
def test_checked_observation_still_verifies_full_native_identity(tmp_path, monkeypatch):
    path = tmp_path/'checked-native.bin'
    path.write_bytes(b'generated native identity')
    observed = path.stat(follow_symlinks=False)
    monkeypatch.setattr(identity, 'NEEDS_NATIVE_IDENTITY', True)
    assert identity.checked_path_identity(path, observed) == _identity(observed)
    path.write_bytes(b'changed size')
    with pytest.raises(RuntimeError, match='identity_changed'):
        identity.checked_path_identity(path, observed)


@pytest.mark.parametrize('native', [False, True])
@pytest.mark.parametrize('mode,attributes', [(stat.S_IFDIR, 0x400), (stat.S_IFLNK, 0)])
def test_post_walk_redirect_observation_is_rejected_without_another_walk(monkeypatch, native, mode, attributes):
    observed = SimpleNamespace(st_dev=7, st_ino=9, st_size=0, st_mtime_ns=51,
        st_file_attributes=attributes, st_mode=mode)
    monkeypatch.setattr(identity, 'NEEDS_NATIVE_IDENTITY', native)
    monkeypatch.setattr(identity, '_assert_unredirected', lambda *_: pytest.fail('duplicate caller path walk'))
    monkeypatch.setattr(identity, '_api', lambda: pytest.fail('redirect must be rejected before opening'))
    with pytest.raises(RuntimeError, match='identity_redirected'):
        identity.checked_path_identity('already-checked-generated-directory', observed)


@pytest.mark.skipif(os.name != 'nt', reason='Windows attribute guard')
@pytest.mark.parametrize('attributes', [0xffffffff, 0x400, 0x1000, 0x40000, 0x400000])
def test_fresh_attribute_guard_rejects_missing_redirect_and_cloud(tmp_path, monkeypatch, attributes):
    path=tmp_path/'generated.bin';path.write_bytes(b'generated')
    calls=[]
    def query(name):
        calls.append(name)
        return attributes if name==str(tmp_path) else 0x20
    monkeypatch.setattr(identity,'_file_attributes',lambda:query)
    with pytest.raises(RuntimeError,match='path_missing_or_redirected'):
        identity.assert_existing_unredirected(path)
    assert calls[-1]==str(tmp_path) and str(path) not in calls


@pytest.mark.skipif(os.name != 'nt', reason='Windows attribute guard')
def test_attribute_guard_never_caches_filesystem_trust_or_stats_ancestors(tmp_path, monkeypatch):
    from pathlib import Path
    path=tmp_path/'generated.bin';path.write_bytes(b'generated')
    values={};calls=[]
    def query(name):calls.append(name);return values.get(name,0x20)
    monkeypatch.setattr(identity,'_file_attributes',lambda:query)
    monkeypatch.setattr(Path,'stat',lambda *_args,**_kwargs:pytest.fail('ancestor stat'))
    monkeypatch.setattr(Path,'is_symlink',lambda *_:pytest.fail('ancestor symlink stat'))
    monkeypatch.setattr(os.path,'lexists',lambda *_:pytest.fail('ancestor existence stat'))
    identity.assert_existing_unredirected(path)
    assert calls==list((*identity._parent_names(str(path.parent)),str(path)))
    values[str(tmp_path)]=0x400
    with pytest.raises(RuntimeError,match='path_missing_or_redirected'):
        identity.assert_existing_unredirected(path)


@pytest.mark.skipif(os.name != 'nt', reason='Windows native identity')
def test_native_final_attribute_guard_rejects_ancestor_replacement_and_closes(tmp_path, monkeypatch):
    path=tmp_path/'generated.bin';path.write_bytes(b'generated')
    state=path.stat(follow_symlinks=False)
    ctypes,Info,_,_,_=identity._api();closed=[]
    def query(handle,kind,buffer,size):
        info=ctypes.cast(buffer,ctypes.POINTER(Info)).contents
        info.volume=state.st_dev;info.file[:]=state.st_ino.to_bytes(16,'little');return 1
    monkeypatch.setattr(identity,'NEEDS_NATIVE_IDENTITY',True)
    monkeypatch.setattr(identity,'_api',lambda:(ctypes,Info,lambda *a:77,query,lambda h:closed.append(h) or 1))
    monkeypatch.setattr(identity,'_file_attributes',lambda:lambda p:0x400 if p==str(tmp_path) else 0x20)
    monkeypatch.setattr(identity,'_assert_unredirected',lambda *_:pytest.fail('redundant stat walk'))
    with pytest.raises(RuntimeError,match='path_missing_or_redirected'):
        identity.checked_path_identity(path,state)
    assert closed==[77]
