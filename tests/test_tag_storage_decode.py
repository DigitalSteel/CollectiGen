from __future__ import annotations

import copy
import json
import random
import weakref
from dataclasses import asdict

import pytest

from core.tag_database import TagDatabase, TagRecord
from core.tag_storage_decode import decode_tag_storage


def _oracle(text):
    data = json.loads(text)
    data = data if isinstance(data, dict) else {}
    tags = {}
    for item in data.get("tags", []):
        if isinstance(item, dict):
            record = TagRecord.from_dict(item)
            tags[record.id] = record
    return data, tags


@pytest.mark.parametrize("seed", range(8))
def test_streamed_records_match_full_json_oracle_with_nested_unknowns(tmp_path, seed):
    randomizer = random.Random(seed)
    values = [None, True, False, 0, -1, 1.25, "雪 \n \" [ ] { }", [1, {"tags": [{"id": "nested", "display": "not a root record"}]}]]
    tags = [{
        "id": f"tag-{index % 31}", "display": f"Name {index} 雪",
        "category": "image", "aliases": [f"alias {index}"],
        "future": {f"key {i}": copy.deepcopy(randomizer.choice(values)) for i in range(5)},
        "provenance": [{"nested": copy.deepcopy(values), "source": "synthetic"}],
        "relations": {"future": copy.deepcopy(values), "conflicts": ["other"]},
    } for index in range(80)]
    payload = {"schema_version": TagDatabase.SCHEMA_VERSION, "before": values, "tags": tags, "after": {"tags": tags[:2]}}
    text = json.dumps(payload, ensure_ascii=bool(seed % 2), indent=2 if seed % 3 else None)
    expected, records = _oracle(text)
    decoded, streamed = decode_tag_storage(text, TagRecord.from_dict)
    assert {k: v for k, v in decoded.items() if k != "tags"} == {k: v for k, v in expected.items() if k != "tags"}
    assert {key: value.to_dict() for key, value in streamed.items()} == {key: value.to_dict() for key, value in records.items()}
    path = tmp_path / "tags.json"
    raw = text.encode("utf-8"); path.write_bytes(raw)
    loaded = TagDatabase(path)
    assert loaded._loaded_bytes == raw == path.read_bytes()
    assert {key: value.to_dict() for key, value in loaded.tags.items()} == {key: value.to_dict() for key, value in records.items()}
    loaded.save_verified()
    roundtrip = TagDatabase(path)
    assert {key: value.to_dict() for key, value in roundtrip.tags.items()} == {key: value.to_dict() for key, value in loaded.tags.items()}
    assert roundtrip._payload_extras == loaded._payload_extras


@pytest.mark.parametrize("text", [
    '{}', '[]', 'null', '42', '{"tags": []}',
    '{"tags": "legacy scalar"}', '{"tags": {"legacy": true}}',
    '{"tags": [null, 1, [], "ignored", {"id":"kept"}]}',
    '{"tags":[{"id":"old"}], "tags":[{"id":"new"}]}',
    '{"tags":[{"seen_count":"invalid superseded record"}], "tags":[]}',
    '{"tags":[{"seen_count":"invalid superseded record"}], "tags":"legacy"}',
    '{"nested":{"tags":[{"seen_count":"not a Tag"}]}, "tags":[]}',
])
def test_legacy_and_duplicate_root_keys_match_existing_decoder(tmp_path, text):
    expected, records = _oracle(text)
    path = tmp_path / 'tags.json'; path.write_text(text, encoding='utf-8')
    loaded = TagDatabase(path)
    assert {key: value.to_dict() for key, value in loaded.tags.items()} == {key: value.to_dict() for key, value in records.items()}
    assert loaded._payload_extras == {key: value for key, value in expected.items() if key not in {'tags', 'schema_version', 'merge_rules', 'removed_tag_ids', 'removed_tag_archives', 'merged_tag_ids'}}


@pytest.mark.parametrize("text", [
    '', '{', '{"tags" []}', '{tags:[]}', '{"tags":[}', '{"tags":[{},]}',
    '{"tags":[],}', '{"tags":[]} trailing', '{"tags":[{"id":"x"}]',
    '{"tags":[] "next":1}', '{"tags":[{"id":"bad\\x"}]}',
    '{"tags":[{"seen_count":"invalid"}],"tail":}',
])
def test_malformed_document_rejects_without_changing_loaded_authority(tmp_path, text):
    with pytest.raises(json.JSONDecodeError): json.loads(text)
    path = tmp_path / 'tags.json'
    path.write_text('{"tags":[{"id":"original"}]}', encoding='utf-8')
    loaded = TagDatabase(path); original = loaded.tags['original']; receipt = loaded._loaded_bytes
    path.write_text(text, encoding='utf-8')
    with pytest.raises(json.JSONDecodeError): loaded.load()
    assert loaded.tags['original'] is original
    assert loaded._loaded_bytes == receipt
    assert path.read_text(encoding='utf-8') == text


def test_compact_records_preserve_nested_copy_and_serialization_contract():
    record = TagRecord.from_dict({"id":"copy", "ordering":{"future":{"a":[1]}}, "content_sensitivity":{"future":{"b":[2]}}, "future":{"c":[3]}})
    reference = weakref.ref(record)
    clone = copy.deepcopy(record)
    assert asdict(clone) == asdict(record)
    assert clone.to_dict() == record.to_dict()
    clone.extras['future']['c'].append(4)
    clone.ordering.extras['future']['a'].append(5)
    clone.content_sensitivity.extras['future']['b'].append(6)
    assert reference() is record
    assert record.extras['future']['c'] == [3]
    assert record.ordering.extras['future']['a'] == [1]
    assert record.content_sensitivity.extras['future']['b'] == [2]


def test_duplicate_tag_array_releases_superseded_records_before_replacement():
    references=[]
    def build(payload):
        if payload['id']=='replacement':
            assert references and all(reference() is None for reference in references)
        record=TagRecord(id=payload['id'],display=payload['id'])
        if payload['id']!='replacement':references.append(weakref.ref(record))
        return record
    _, records=decode_tag_storage('{"tags":[{"id":"first"},{"id":"last"}],"tags":[{"id":"replacement"}]}',build)
    assert tuple(records)==('replacement',)


def test_failed_record_conversion_releases_already_converted_neighbors():
    references=[]
    def build(payload):
        if payload['id']=='bad':raise ValueError('synthetic invalid record')
        record=TagRecord(id=payload['id'],display=payload['id'])
        references.append(weakref.ref(record)); return record
    with pytest.raises(ValueError,match='synthetic invalid record'):
        decode_tag_storage('{"tags":[{"id":"first"},{"id":"bad"},{"id":"ignored"}]}',build)
    assert references and all(reference() is None for reference in references)
