"""Synthetic per-surface cache isolation and atomic legacy upgrade contracts."""
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
import sqlite3

import pytest

from core.dataset_index import DatasetIndex


def _index(tmp_path):
    image = tmp_path / "synthetic.png"
    image.write_bytes(b"synthetic")
    image.with_suffix(".tags.json").write_text("{}", encoding="utf-8")
    index = DatasetIndex(tmp_path, tmp_path / "cache")
    index.put(image, ["synthetic"])
    return index, image


def _legacy(index):
    with closing(index.connect()) as db, db:
        db.execute("ALTER TABLE image_workflow_states RENAME TO scoped_states")
        db.execute("""CREATE TABLE image_workflow_states (
            path TEXT PRIMARY KEY,
            image_size INTEGER NOT NULL, image_mtime INTEGER NOT NULL,
            caption_size INTEGER NOT NULL, caption_mtime INTEGER NOT NULL,
            sidecar_size INTEGER NOT NULL, sidecar_mtime INTEGER NOT NULL,
            context_fingerprint TEXT NOT NULL, state_json TEXT NOT NULL)""")
        db.execute("""INSERT INTO image_workflow_states
            SELECT path,image_size,image_mtime,caption_size,caption_mtime,
                   sidecar_size,sidecar_mtime,context_fingerprint,state_json
            FROM scoped_states WHERE cache_scope='dataset'""")
        db.execute("DROP TABLE scoped_states")


def test_surface_results_survive_alternating_updates_and_restart(tmp_path):
    index, image = _index(tmp_path)
    for revision in range(4):
        for scope in ("dataset", "ingest"):
            index.record_workflow_states(
                {image: {"scope": scope, "revision": revision}},
                context_fingerprint=f"{scope}-{revision}", cache_scope=scope,
            )
        index = DatasetIndex(tmp_path, tmp_path / "cache")
        for scope in ("dataset", "ingest"):
            context = f"{scope}-{revision}"
            expected = {image: {"scope": scope, "revision": revision}}
            assert index.cached_workflow_states(context_fingerprint=context, cache_scope=scope) == expected
            assert index.validated_workflow_states([image], context_fingerprint=context, cache_scope=scope) == expected
            assert index.workflow_cache_summary == {
                "missing": 0, "context_changed": 0, "file_changed": 0, "restored": 1,
            }
        with closing(index.connect()) as db:
            assert db.execute("SELECT COUNT(*) FROM image_workflow_states").fetchone()[0] == 2
    index.invalidate_workflow_image(image)
    for scope in ("dataset", "ingest"):
        assert not index.validated_workflow_states([image], context_fingerprint=f"{scope}-3", cache_scope=scope)


def test_each_surface_rejects_stale_source_and_context(tmp_path):
    index, image = _index(tmp_path)
    before = index.fingerprint(image)
    for scope in ("dataset", "ingest"):
        index.record_workflow_states({image: {"scope": scope}}, context_fingerprint=scope, cache_scope=scope)
    image.write_bytes(b"changed synthetic bytes")
    for scope in ("dataset", "ingest"):
        assert not index.validated_workflow_states([image], context_fingerprint=scope, cache_scope=scope)
        assert index.record_workflow_states(
            {image: {}}, context_fingerprint=scope, cache_scope=scope,
            expected_fingerprints={image: before},
        ) == set()
        assert not index.cached_workflow_states(context_fingerprint="changed context", cache_scope=scope)


def test_legacy_upgrade_preserves_existing_results_and_other_index_data(tmp_path):
    index, image = _index(tmp_path)
    payload = {"version": 2, "automatic_preparation_complete": True, "unknown": {"keep": 1}}
    index.record_workflow_states({image: payload}, context_fingerprint="old-context")
    token = index.evidence_snapshot_token()
    _legacy(index)
    with ThreadPoolExecutor(max_workers=2) as pool:
        upgraded = list(pool.map(lambda _: DatasetIndex(tmp_path, tmp_path / "cache"), range(2)))
    for index in upgraded:
        assert index.evidence_snapshot_token() == token
        assert index.records_by_path()[image].tags == ["synthetic"]
        for scope in ("dataset", "ingest"):
            assert index.validated_workflow_states([image], context_fingerprint="old-context", cache_scope=scope) == {image: payload}
            assert not index.validated_workflow_states([image], context_fingerprint="other", cache_scope=scope)
    with closing(index.connect()) as db:
        assert not db.execute("SELECT name FROM sqlite_master WHERE name='legacy_image_workflow_states'").fetchone()


def test_failed_legacy_upgrade_rolls_back_and_can_retry(tmp_path, monkeypatch):
    index, image = _index(tmp_path)
    index.record_workflow_states({image: {"keep": True}}, context_fingerprint="old-context")
    _legacy(index)
    original = DatasetIndex.connect

    class FailingConnection(sqlite3.Connection):
        def execute(self, sql, parameters=()):
            if "FROM legacy_image_workflow_states" in sql:
                raise sqlite3.OperationalError("synthetic migration interruption")
            return super().execute(sql, parameters)

    monkeypatch.setattr(DatasetIndex, "connect", lambda self: sqlite3.connect(self.path, factory=FailingConnection))
    with pytest.raises(sqlite3.OperationalError, match="synthetic migration interruption"):
        DatasetIndex(tmp_path, tmp_path / "cache")
    with closing(sqlite3.connect(index.path)) as db:
        assert "cache_scope" not in {row[1] for row in db.execute("PRAGMA table_info(image_workflow_states)")}
        assert db.execute("SELECT COUNT(*) FROM image_workflow_states").fetchone()[0] == 1
    monkeypatch.setattr(DatasetIndex, "connect", original)
    restarted = DatasetIndex(tmp_path, tmp_path / "cache")
    assert restarted.cached_workflow_states(context_fingerprint="old-context") == {image: {"keep": True}}


def test_ten_thousand_legacy_rows_upgrade_and_restore_both_scopes(tmp_path, monkeypatch):
    from time import perf_counter
    index = DatasetIndex(tmp_path, tmp_path / "cache")
    rows = [(str(tmp_path / f"synthetic-{number}.png"), 1, 1, -1, -1, 1, 1)
            for number in range(10_000)]
    with closing(index.connect()) as db, db:
        db.executemany("""INSERT INTO images(
            path,image_size,image_mtime,caption_size,caption_mtime,sidecar_size,sidecar_mtime,
            tags_json,tag_sources_json,plain_language_json,error)
            VALUES(?,?,?,?,?,?,?,'[]','{}','[]','')""", rows)
        db.executemany("""INSERT INTO image_workflow_states(
            path,image_size,image_mtime,caption_size,caption_mtime,sidecar_size,sidecar_mtime,
            context_fingerprint,state_json) VALUES(?,?,?,?,?,?,?,'old','{}')""", rows)
    _legacy(index)
    monkeypatch.setattr(DatasetIndex, "fingerprint", staticmethod(
        lambda path: (_ for _ in ()).throw(AssertionError("unexpected image probe"))))
    started = perf_counter()
    index = DatasetIndex(tmp_path, tmp_path / "cache")
    for scope in ("dataset", "ingest"):
        assert len(index.cached_workflow_states(context_fingerprint="old", cache_scope=scope)) == 10_000
    elapsed = perf_counter() - started
    assert elapsed < 2.0
    print(f"10,000-row upgrade and both-scope restore: {elapsed:.3f}s")
