from __future__ import annotations

import os
from pathlib import Path
import stat
from types import SimpleNamespace

import pytest

from core.training_source_io import read_stable_training_source


def test_ancestry_walk_uses_one_nonfollowing_snapshot_per_component(tmp_path,monkeypatch):
    from core.training_source_io import _assert_unredirected
    path=tmp_path/"not-created"/"output.bin"
    original=Path.stat; calls=[]
    def traced(current,*,follow_symlinks=True):
        calls.append((current,follow_symlinks))
        return original(current,follow_symlinks=follow_symlinks)
    monkeypatch.setattr(Path,"stat",traced)
    def extra_probe(*_args,**_kwargs):
        raise AssertionError("Do not repeat existence or link probes after the non-following snapshot.")
    monkeypatch.setattr(os.path,"lexists",extra_probe)
    monkeypatch.setattr(Path,"is_symlink",extra_probe)
    _assert_unredirected(path)
    assert calls==[(ancestor,False) for ancestor in (path,*path.parents)]


@pytest.mark.parametrize("mode,attributes",[(stat.S_IFLNK|0o777,0),(stat.S_IFDIR|0o755,0x400)])
def test_source_guard_rejects_symlink_or_windows_reparse_snapshot_before_open(tmp_path,monkeypatch,mode,attributes):
    source=tmp_path/"source.bin"; source.write_bytes(b"protected")
    original=Path.stat
    def changed(current,*,follow_symlinks=True):
        if current==tmp_path:
            assert not follow_symlinks
            return SimpleNamespace(st_mode=mode,st_file_attributes=attributes)
        return original(current,follow_symlinks=follow_symlinks)
    monkeypatch.setattr(Path,"stat",changed)
    opened=[]
    monkeypatch.setattr(os,"open",lambda *_args:opened.append(True))
    with pytest.raises(RuntimeError,match="redirected source path"):
        read_stable_training_source(source)
    assert not opened


def test_source_guard_does_not_treat_failed_ancestor_inspection_as_missing(tmp_path,monkeypatch):
    from core.training_source_io import _assert_unredirected
    original=Path.stat
    def denied(current,*,follow_symlinks=True):
        if current==tmp_path: raise PermissionError("synthetic denied parent")
        return original(current,follow_symlinks=follow_symlinks)
    monkeypatch.setattr(Path,"stat",denied)
    with pytest.raises(PermissionError,match="denied parent"):
        _assert_unredirected(tmp_path/"new-output.bin")


def test_source_reader_rechecks_redirected_parent_after_read(tmp_path,monkeypatch):
    source=tmp_path/"source.bin"; source.write_bytes(b"stable bytes")
    original_stat=Path.stat; original_read=os.read; swapped=False
    def changed(current,*,follow_symlinks=True):
        if current==tmp_path and swapped:
            return SimpleNamespace(st_mode=stat.S_IFDIR|0o755,st_file_attributes=0x400)
        return original_stat(current,follow_symlinks=follow_symlinks)
    def read(descriptor,size):
        nonlocal swapped
        value=original_read(descriptor,size)
        swapped=True
        return value
    monkeypatch.setattr(Path,"stat",changed); monkeypatch.setattr(os,"read",read)
    with pytest.raises(RuntimeError,match="redirected source path"):
        read_stable_training_source(source)


def test_training_source_reader_returns_stable_exact_bytes(tmp_path):
    source=tmp_path/"source.bin"
    source.write_bytes(b"stable training source")

    payload,state=read_stable_training_source(source)

    assert payload==b"stable training source"
    assert state["size"]==len(payload)
    assert len(state["sha256"])==64


def test_training_source_reader_rejects_redirect_before_read(tmp_path):
    target=tmp_path/"target.bin"; target.write_bytes(b"must not be followed")
    redirect=tmp_path/"redirect.bin"
    try:
        os.symlink(target,redirect)
    except (OSError,NotImplementedError) as exc:
        pytest.skip(f"File symlinks are unavailable for this test account: {exc}")

    with pytest.raises(RuntimeError,match="redirected source path"):
        read_stable_training_source(redirect)


def test_training_source_reader_rejects_redirected_parent(tmp_path):
    target=tmp_path/"target"; target.mkdir()
    (target/"source.bin").write_bytes(b"must not be followed")
    redirect=tmp_path/"redirect"
    try:
        os.symlink(target,redirect,target_is_directory=True)
    except (OSError,NotImplementedError) as exc:
        pytest.skip(f"Directory symlinks are unavailable for this test account: {exc}")

    with pytest.raises(RuntimeError,match="redirected source path"):
        read_stable_training_source(redirect/"source.bin")
