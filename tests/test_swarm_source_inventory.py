"""Synthetic source metadata only; no installed Swarm checkout is read."""
from pathlib import Path

import pytest

from core.swarm_source_inventory import (
    capture_source_inventory, compare_source_inventory, format_source_inventory,
    read_git_revision,
)


REV_A = "a" * 40
REV_B = "b" * 40


def checkout(root: Path, revision: str = REV_A) -> Path:
    (root / ".git" / "refs" / "heads").mkdir(parents=True)
    (root / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="ascii")
    (root / ".git" / "refs" / "heads" / "main").write_text(revision + "\n", encoding="ascii")
    return root


def test_safe_revision_reads_own_loose_detached_and_bounded_packed_refs(tmp_path):
    root = checkout(tmp_path / "root")
    assert read_git_revision(root) == REV_A
    (root / ".git" / "HEAD").write_text(REV_B.upper() + "\n", encoding="ascii")
    assert read_git_revision(root) == REV_B
    (root / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="ascii")
    (root / ".git" / "refs" / "heads" / "main").unlink()
    (root / ".git" / "packed-refs").write_text(f"# pack-refs\n{REV_B} refs/heads/main\n", encoding="ascii")
    assert read_git_revision(root) == REV_B
    (root / ".git" / "packed-refs").write_text(f"{REV_A} refs/heads/main\n{REV_B} refs/heads/main\n", encoding="ascii")
    assert read_git_revision(root) == ""
    (root / ".git" / "packed-refs").write_text(f"{REV_B} refs/heads/main\nmalformed refs/heads/other\n", encoding="ascii")
    assert read_git_revision(root) == ""
    (root / ".git" / "packed-refs").write_bytes(b"x" * 1_048_577)
    assert read_git_revision(root) == ""


@pytest.mark.parametrize("head", [
    "ref: ../../outside", "ref: /absolute", "ref: refs/heads/../../secret",
    "ref: refs\\heads\\main", "ref: refs/heads/main\nref: refs/heads/other",
    "ref: refs/heads/main\x00", "ref: refs/heads/.lock", "not-a-revision",
])
def test_safe_revision_rejects_malformed_head_without_following_it(tmp_path, head):
    root = checkout(tmp_path / "root")
    (tmp_path / "outside").write_text("SYNTHETIC OUTSIDE CONTENT", encoding="ascii")
    (root / ".git" / "HEAD").write_text(head, encoding="ascii")
    assert read_git_revision(root) == ""


def test_safe_revision_supports_packed_nested_refs_without_loose_directories(tmp_path):
    root = checkout(tmp_path / "root")
    (root / ".git" / "HEAD").write_text("ref: refs/heads/nested/branch\n", encoding="ascii")
    revision = "c" * 64
    (root / ".git" / "packed-refs").write_text(f"{revision} refs/heads/nested/branch\n", encoding="ascii")
    assert not (root / ".git" / "refs" / "heads" / "nested").exists()
    assert read_git_revision(root) == revision


@pytest.mark.parametrize("relative,data", [
    ("HEAD", b"a" * 513), ("HEAD", b"\xff"),
    ("refs/heads/main", b"a" * 257), ("refs/heads/main", b"\xff"),
])
def test_oversized_or_non_ascii_revision_metadata_is_unavailable(tmp_path, relative, data):
    root = checkout(tmp_path / "root")
    (root / ".git" / relative).write_bytes(data)
    assert read_git_revision(root) == ""


@pytest.mark.parametrize("change", [
    {"schema_version": True}, {"status": []}, {"status": {}},
    {"extensions": [{"name": "Alpha", "status": [], "revision": REV_A}]},
    {"extensions": [{"name": "Alpha", "status": {}, "revision": REV_A}]},
    {"status": "unavailable", "extensions": [{"name": "Alpha", "status": "available", "revision": REV_A}]},
])
def test_malformed_baseline_types_are_unavailable_without_throwing(change):
    baseline = dict(schema_version=1, status="complete", root_revision=REV_A, extensions=[])
    invalid = dict(baseline, **change)
    assert "unavailable" in format_source_inventory(invalid)
    assert "unavailable" in compare_source_inventory(invalid, baseline)
    assert "unavailable" in compare_source_inventory(baseline, invalid)


def test_revision_rejects_redirected_ref_parent_before_open(tmp_path, monkeypatch):
    import os
    from types import SimpleNamespace
    root = checkout(tmp_path / "root")
    redirected = root / ".git" / "refs"
    real_lstat, real_open = Path.lstat, os.open
    def lstat(path, *args, **kwargs):
        result = real_lstat(path, *args, **kwargs)
        if path == redirected:
            return SimpleNamespace(st_mode=result.st_mode, st_file_attributes=0x400)
        return result
    opened = []
    def guarded_open(path, *args, **kwargs):
        opened.append(Path(path))
        assert Path(path) == root / ".git" / "HEAD"
        return real_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, "lstat", lstat)
    monkeypatch.setattr(os, "open", guarded_open)
    assert read_git_revision(root) == ""
    assert opened == [root / ".git" / "HEAD"]


def test_safe_revision_rejects_redirected_and_hardlinked_metadata(tmp_path):
    root = checkout(tmp_path / "root")
    head = root / ".git" / "HEAD"
    other = tmp_path / "other"
    other.write_text(REV_B, encoding="ascii")
    head.unlink()
    try:
        head.symlink_to(other)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks unavailable")
    assert read_git_revision(root) == ""
    head.unlink()
    import os
    os.link(other, head)
    assert read_git_revision(root) == ""
    head.unlink()
    head.write_text(REV_A, encoding="ascii")
    assert read_git_revision(root) == REV_A
    redirected_root = tmp_path / "redirected-root"
    redirected_root.mkdir()
    (redirected_root / ".git").symlink_to(root / ".git", target_is_directory=True)
    assert read_git_revision(redirected_root) == ""


def test_inventory_and_comparison_are_bounded_and_never_infer_absence_from_partial(tmp_path):
    root = checkout(tmp_path / "root")
    extensions = root / "src" / "Extensions"
    checkout(extensions / "Alpha")
    before = capture_source_inventory(root)
    assert before["status"] == "complete"
    assert before["extensions"] == [{"name": "Alpha", "revision": REV_A, "status": "available"}]
    (extensions / "Alpha" / ".git" / "refs" / "heads" / "main").write_text(REV_B, encoding="ascii")
    checkout(extensions / "Beta", REV_B)
    after = capture_source_inventory(root)
    comparison = compare_source_inventory(before, after)
    assert "Alpha: revision changed" in comparison and "Beta: added" in comparison
    assert f"Alpha: revision changed ({REV_A} -> {REV_B})" in comparison
    assert "activation and local changes unverified" in comparison
    for index in range(101):
        (extensions / f"Extra{index:03}").mkdir()
    partial = capture_source_inventory(root)
    assert partial["status"] == "partial" and len(partial["extensions"]) == 100
    comparison = compare_source_inventory(before, partial)
    assert "comparison: unavailable" in comparison and ": removed" not in comparison
    assert "Alpha: unchanged" not in comparison


def test_unavailable_and_untrusted_baseline_never_become_folder_paths(tmp_path):
    root = checkout(tmp_path / "root")
    assert capture_source_inventory(root)["status"] == "unavailable"
    assert "unavailable" in format_source_inventory({"schema_version": 1, "status": "complete", "root_revision": "", "extensions": [
        {"name": "../outside", "revision": REV_A, "status": "available"},
    ]})
    assert "unavailable" in format_source_inventory({"schema_version": 1, "status": "complete", "root_revision": "", "extensions": [
        {"name": "C:/outside", "revision": REV_A, "status": "available"},
    ]})
    assert "baseline: unavailable" in compare_source_inventory({}, capture_source_inventory(root))
    extensions = root / "src" / "Extensions"
    extensions.mkdir(parents=True)
    for index in range(1001):
        (extensions / f"file{index:04}").write_bytes(b"")
    assert capture_source_inventory(root)["status"] == "partial"
