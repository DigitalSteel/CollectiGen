from core import dataset_index as module
from contextlib import closing
import json
import pytest


def _bulk_rows(index,tmp_path,count):
    paths=[]
    with closing(index.connect()) as db,db:
        for number in range(count):
            path=tmp_path/f"synthetic_{number:05d}.png"
            paths.append(path)
            db.execute(
                "INSERT INTO images(path,image_size,image_mtime,caption_size,caption_mtime,sidecar_size,sidecar_mtime,tags_json,tag_sources_json,plain_language_json,error) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (str(path),-1,-1,-1,-1,-1,-1,
                 json.dumps([f"tag-{number}"]),
                 json.dumps({f"tag-{number}":["Confirmed Image Knowledge"]}),
                 json.dumps([f"description-{number}"]),""),
            )
    return paths


def _indexes(tmp_path):
    path=tmp_path/"synthetic.png"
    path.write_bytes(b"synthetic")
    first=module.DatasetIndex(tmp_path,tmp_path/"cache")
    second=module.DatasetIndex(tmp_path,tmp_path/"cache")
    first.put(path,["before"])
    return path,first,second


def test_cache_read_before_commit_cannot_hide_committed_rows(tmp_path):
    path,index,_other=_indexes(tmp_path)
    with closing(index.connect()) as writer,writer:
        index.put(path,["after"],db=writer)
        assert index.all_records()[0].tags==["before"]
    assert index.all_records()[0].tags==["after"]


def test_rolled_back_rows_never_enter_the_committed_cache(tmp_path):
    path,index,_other=_indexes(tmp_path)
    with closing(index.connect()) as writer:
        index.put(path,["rolled back"],db=writer)
        before=index.all_records()
        writer.rollback()
    assert index.all_records() is before
    assert before[0].tags==["before"]


def test_other_index_commits_invalidate_cached_put_and_remove(tmp_path):
    path,index,other=_indexes(tmp_path)
    assert index.all_records()[0].tags==["before"]
    revision=index._records_revision
    other.put(path,["after"])
    assert index._records_revision==revision
    assert index.all_records()[0].tags==["after"]
    other.remove_missing([])
    assert index.all_records()==[]


def test_foreign_commit_during_read_cannot_publish_old_snapshot(tmp_path,monkeypatch):
    path,index,other=_indexes(tmp_path)
    original=module._typed_cache_values
    changed=[]
    def commit_during_read(tags,sources):
        if not changed:
            changed.append(True)
            other.put(path,["after"])
        return original(tags,sources)
    monkeypatch.setattr(module,"_typed_cache_values",commit_during_read)
    assert index.all_records()[0].tags==["before"]
    assert index._records_cache is None
    assert index.all_records()[0].tags==["after"]


def test_failed_snapshot_token_never_reuses_or_publishes_cache(tmp_path,monkeypatch):
    path,index,other=_indexes(tmp_path)
    assert index.all_records()[0].tags==["before"]
    other.put(path,["after"])
    monkeypatch.setattr(index,"evidence_snapshot_token",lambda:(str(index.path),index.SCHEMA_VERSION,-1))
    assert index.all_records()[0].tags==["after"]
    assert index._records_cache is None


def test_index_read_cannot_restore_cache_after_concurrent_invalidation(tmp_path,monkeypatch):
    path=tmp_path/"synthetic.png"
    path.write_bytes(b"synthetic")
    index=module.DatasetIndex(tmp_path,tmp_path/"cache")
    index.put(path,["old"])
    original=module._typed_cache_values
    changed=[]
    def invalidate_during_read(tags,sources):
        if not changed:
            index._invalidate_records_cache()
            changed.append(True)
        return original(tags,sources)
    monkeypatch.setattr(module,"_typed_cache_values",invalidate_during_read)
    assert index.all_records()[0].tags==["old"]
    assert index._records_cache is None
    index.put(path,["new"])
    assert index.all_records()[0].tags==["new"]


@pytest.mark.parametrize("row_count",[1_000,10_000])
def test_records_for_paths_decodes_only_requested_rows(tmp_path,monkeypatch,row_count):
    index=module.DatasetIndex(tmp_path,tmp_path/"cache")
    paths=_bulk_rows(index,tmp_path,row_count)
    loads=module.json.loads
    decoded=[]
    def count_loads(value,*args,**kwargs):
        decoded.append(value)
        return loads(value,*args,**kwargs)
    monkeypatch.setattr(module.json,"loads",count_loads)

    records=index.records_for_paths((paths[0],paths[-1]))

    assert set(records)=={paths[0],paths[-1]}
    assert records[paths[0]].tags==["tag-0"]
    assert records[paths[-1]].tags==[f"tag-{row_count-1}"]
    assert len(decoded)==6
    assert index._records_cache is None


def test_iter_records_stops_without_decoding_full_index(tmp_path, monkeypatch):
    index = module.DatasetIndex(tmp_path, tmp_path / "cache")
    _bulk_rows(index, tmp_path, 10_000)
    loads = module.json.loads
    decoded = []

    def count_loads(value, *args, **kwargs):
        decoded.append(value)
        return loads(value, *args, **kwargs)

    monkeypatch.setattr(module.json, "loads", count_loads)
    cancelled = False
    rows = index.iter_records(should_cancel=lambda: cancelled, batch_size=32)
    assert next(rows).tags == ["tag-0"]
    cancelled = True
    with pytest.raises(InterruptedError, match="cancelled"):
        next(rows)
    assert len(decoded) <= 96  # Three JSON columns in one decoded batch.
    assert index._records_cache is None


def test_records_for_paths_omits_missing_deduplicates_and_chunks(tmp_path):
    index=module.DatasetIndex(tmp_path,tmp_path/"cache")
    paths=_bulk_rows(index,tmp_path,401)
    missing=tmp_path/"missing.png"

    records=index.records_for_paths((*paths,paths[0],missing))

    assert list(records) == paths
    assert missing not in records
    assert len(records)==401


def test_records_for_paths_observes_current_connection_mutation(tmp_path):
    path=tmp_path/"synthetic.png"
    path.write_bytes(b"synthetic")
    index=module.DatasetIndex(tmp_path,tmp_path/"cache")
    index.put(path,["before"])

    with closing(index.connect()) as writer,writer:
        index.put(path,["after"],db=writer)
        assert index.records_for_paths((path,),writer)[path].tags==["after"]
    assert index.records_for_paths((path,))[path].tags==["after"]
