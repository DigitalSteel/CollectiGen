from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.tag_database import TagDatabase
from core.tag_record_save import (
    TagDetailsSaveRequest,
    TagRecordSaveRequest,
    TagSaveAuthorities,
    TagSaveImpactRequest,
    prepare_tag_save_impact,
    save_tag_details,
    source_stamp,
)


def _image(path: str, tags=(), sources=None, *, sidecar_exists=True):
    return SimpleNamespace(
        path=path,
        tags=list(tags),
        tag_sources=dict(sources or {}),
        sidecar_exists=sidecar_exists,
    )


class _SyntheticIndex:
    def __init__(self, records=(), *, token=("synthetic", 9, 1)):
        self.records=tuple(records)
        self.token=token
        self.queries=[]

    def evidence_snapshot_token(self):
        return self.token

    def all_records(self):
        return list(self.records)

    def query_evidence_groups(
        self, groups, match_all, *, should_continue=None, progress=None,
    ):
        canonical=tuple(tuple(group) for group in groups)
        self.queries.append((canonical, match_all))
        return (), {}


def _detached_tags(tmp_path: Path) -> TagDatabase:
    path=tmp_path / "detached-tags.json"
    path.write_text(json.dumps({
        "schema_version": TagDatabase.SCHEMA_VERSION,
        "tags": [{
            "id": "edited",
            "display": "New Preferred Name",
            "category": "test",
            "aliases": ["Detached Other Name"],
        }],
        "merge_rules": [],
    }) + "\n", encoding="utf-8")
    return TagDatabase(path)


def test_impact_uses_detached_effective_names_and_immutable_source_names(tmp_path):
    tags=_detached_tags(tmp_path)
    index=_SyntheticIndex((
        _image(
            "detached-alias.png",
            ("Detached Other Name",),
            {"Detached Other Name": ["Confirmed Image Knowledge"]},
        ),
        _image("previous-name.png", ("Previous Preferred Name",)),
        _image("unrelated.png", ("something else",)),
    ))

    impact=prepare_tag_save_impact(
        tags,
        "edited",
        TagSaveImpactRequest(index, ("Previous Preferred Name",)),
    )

    assert impact.snapshot_token == ("synthetic", 9, 1)
    assert impact.audit.used_paths == ("detached-alias.png",)
    assert impact.audit.uncertain_paths == ("previous-name.png",)
    assert impact.affected_paths == (
        "detached-alias.png",
        "previous-name.png",
    )


def test_impact_becomes_unavailable_when_snapshot_changes_during_read(tmp_path):
    tags=_detached_tags(tmp_path)

    class ChangingIndex(_SyntheticIndex):
        def all_records(self):
            records=super().all_records()
            self.token=("synthetic", 9, 2)
            return records

    impact=prepare_tag_save_impact(
        tags,
        "edited",
        TagSaveImpactRequest(ChangingIndex((_image("match.png", ("New Preferred Name",)),))),
    )

    assert impact.snapshot_token is None
    assert impact.affected_paths is None
    assert impact.audit is None
    assert impact.identity_refresh_paths == ()


@pytest.mark.parametrize(
    "index",
    [
        _SyntheticIndex(token=("synthetic", 9, -1)),
        _SyntheticIndex(token=(
            "federated",
            (
                ("library-a", "a.sqlite3", 9, 2),
                ("library-b", "b.sqlite3", 9, -1),
            ),
        )),
    ],
)
def test_impact_rejects_invalid_snapshot_generations(tmp_path, index):
    impact=prepare_tag_save_impact(
        _detached_tags(tmp_path), "edited", TagSaveImpactRequest(index),
    )

    assert impact.snapshot_token is None
    assert impact.affected_paths is None


def test_impact_exceptions_degrade_to_unavailable(tmp_path):
    class FailingIndex(_SyntheticIndex):
        def all_records(self):
            raise RuntimeError("synthetic disposable index failure")

    impact=prepare_tag_save_impact(
        _detached_tags(tmp_path),
        "edited",
        TagSaveImpactRequest(FailingIndex()),
    )

    assert impact.snapshot_token is None
    assert impact.affected_paths is None
    assert impact.audit is None


def test_impact_accepts_stable_federated_snapshot_token(tmp_path):
    token=(
        "federated",
        (
            ("library-a", "a.sqlite3", 9, 2),
            ("library-b", "b.sqlite3", 9, 4),
        ),
    )
    index=_SyntheticIndex((_image("match.png", ("New Preferred Name",)),), token=token)

    impact=prepare_tag_save_impact(
        _detached_tags(tmp_path), "edited", TagSaveImpactRequest(index),
    )

    assert impact.snapshot_token == token
    assert impact.affected_paths == ("match.png",)


def test_rename_impact_queries_the_new_detached_identity_names(tmp_path):
    tags=_detached_tags(tmp_path)

    class RenameIndex(_SyntheticIndex):
        def query_evidence_groups(
            self, groups, match_all, *, should_continue=None, progress=None,
        ):
            canonical=tuple(tuple(group) for group in groups)
            self.queries.append((canonical, match_all))
            return ("new-name-evidence.png",), {
                "new-name-evidence.png": canonical,
            }

    index=RenameIndex()
    impact=prepare_tag_save_impact(
        tags,
        "edited",
        TagSaveImpactRequest(index, ("Previous Preferred Name",), renamed=True),
    )

    assert index.queries == [(
        (("detached other name", "new preferred name", "previous preferred name"),),
        False,
    )]
    assert impact.identity_refresh_paths == ("new-name-evidence.png",)


def _write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload) + "\n", encoding="utf-8")


def _save_authorities(tmp_path: Path) -> TagSaveAuthorities:
    defaults=tmp_path / "defaults"
    user=tmp_path / "user"
    category_default=defaults / "categories.json"
    category_user=user / "categories.json"
    modifiers=defaults / "modifiers.json"
    concepts=defaults / "concepts.json"
    relationship_default=defaults / "relationships.json"
    relationship_user=user / "relationships.json"
    _write_json(category_default, {
        "schema_version": 6,
        "categories": [{"id": "test", "name": "Test"}],
    })
    _write_json(category_user, {"schema_version": 6, "categories": []})
    _write_json(modifiers, {"groups": {}})
    _write_json(concepts, {"concepts": []})
    _write_json(relationship_default, {"schema_version": 1, "relationships": []})
    _write_json(relationship_user, {"schema_version": 1, "relationships": []})
    sources=(category_default, category_user, modifiers, concepts)
    return TagSaveAuthorities(
        category_default,
        category_user,
        modifiers,
        concepts,
        relationship_default,
        relationship_user,
        relationship_default.read_bytes(),
        relationship_user.read_bytes(),
        tuple((path, source_stamp(path)) for path in sources),
    )


def test_source_less_record_save_skips_palette_but_still_commits(
    monkeypatch, tmp_path,
):
    import core.tag_palette_index as palette_module

    path=tmp_path / "tags.json"
    original_record={
        "id": "edited",
        "display": "Original Tag",
        "category": "test",
        "notes": "before",
    }
    _write_json(path, {
        "schema_version": TagDatabase.SCHEMA_VERSION,
        "tags": [original_record],
        "merge_rules": [],
    })
    original=path.read_bytes()
    updated={**original_record, "notes": "saved without a palette"}
    monkeypatch.setattr(
        palette_module,
        "prepare_tag_palette_index",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("source-less save must not prepare a palette")
        ),
    )
    request=TagDetailsSaveRequest(
        TagRecordSaveRequest(
            path,
            original,
            json.dumps(updated),
            False,
        ),
        _save_authorities(tmp_path),
        prepare_palette=False,
    )

    result=save_tag_details(request)

    assert result.palette_index is None
    assert result.database.tags["edited"].notes == "saved without a palette"
    assert TagDatabase(path).tags["edited"].notes == "saved without a palette"


def test_new_identity_impact_queries_only_cached_matching_names():
    from core.tag_record_save import prepare_identity_save_impact
    from unittest.mock import Mock
    index=_SyntheticIndex()
    index.all_records=Mock(side_effect=AssertionError('No whole catalog materialization'))
    index.query_evidence_groups=lambda *args,**kwargs:(('previously-unknown.png',),{})
    impact=prepare_identity_save_impact(TagSaveImpactRequest(index,('new character',)))
    assert impact.snapshot_token==index.token
    assert impact.affected_paths==('previously-unknown.png',)
    index.all_records.assert_not_called()


def test_new_identity_impact_rejects_concurrently_changed_index():
    from core.tag_record_save import prepare_identity_save_impact
    index=_SyntheticIndex()
    def query(*args,**kwargs):
        index.token=('synthetic',9,2)
        return ('image.png',),{}
    index.query_evidence_groups=query
    assert prepare_identity_save_impact(TagSaveImpactRequest(index,('new character',))).affected_paths is None
