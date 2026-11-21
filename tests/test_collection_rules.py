from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core.collection_rules import (
    RulePreview,normalize_collection_rules,preview_collection_rules,
    rule_preview_is_current,
)


def _record(*,tags=(),sources=None,descriptions=(),sidecar=True,error=""):
    return SimpleNamespace(
        tags=list(tags),tag_sources=sources or {},plain_language=list(descriptions),
        sidecar_exists=sidecar,error=error,
    )


def _dataset(tmp_path,rows,*,library="library.a",state="current"):
    paths=tuple(rows)
    index=SimpleNamespace(
        _records_revision=0,
        records_by_path=Mock(return_value=dict(rows)),
        evidence_snapshot_token=lambda:("synthetic-index",9,0),
    )
    identities={path:SimpleNamespace(library_id=library,relative_path=path.name) for path in paths}
    return SimpleNamespace(
        images=paths,index=index,
        profile=lambda value:SimpleNamespace(stable_id=value) if value==library else None,
        library_availability=lambda value:state if value==library else "not_loaded",
        availability_for_path=lambda _path:state,
        storage_availability=lambda _path:SimpleNamespace(readable=state=="current"),
        identity_for_path=lambda path:identities.get(Path(path)),
    ),index


def _rules(**changes):
    value={
        "schema_version":1,"library_ids":["library.a"],"match_mode":"all",
        "include_tags":["blue"],"exclude_tags":[],
        "include_words":[],"exclude_words":[],
    }
    value.update(changes)
    return value


def test_normalization_requires_scoped_positive_bounded_rules():
    assert normalize_collection_rules(_rules(
        library_ids=["library.b","library.a","library.a"],
        include_tags=[" Blue "],include_words=["Blue Bicycle"],
    ))=={
        "schema_version":1,"library_ids":["library.a","library.b"],
        "match_mode":"all","include_tags":["blue"],"exclude_tags":[],
        "include_words":["blue bicycle"],"exclude_words":[],
    }
    with pytest.raises(ValueError,match="at least one named library"):
        normalize_collection_rules(_rules(library_ids=[]))
    with pytest.raises(ValueError,match="at least one include"):
        normalize_collection_rules(_rules(include_tags=[],include_words=[]))


def test_preview_uses_only_confirmed_tags_and_typed_whole_description_terms(tmp_path):
    confirmed=tmp_path/"confirmed.png"; ai=tmp_path/"ai.png"; substring=tmp_path/"substring.png"
    dataset,_index=_dataset(tmp_path,{
        confirmed:_record(tags=["Blue"],sources={"Blue":["Confirmed Image Knowledge"]},descriptions=["A blue bicycle."],),
        ai:_record(tags=["blue"],sources={"blue":["AI evidence"]},descriptions=["A blue bicycle."],),
        substring:_record(tags=["blue"],sources={"blue":["Confirmed Image Knowledge"]},descriptions=["A bluebicycle toy."],),
    })
    preview=preview_collection_rules(_rules(include_tags=["blue"],include_words=["blue bicycle"]),dataset)
    assert preview.paths==(confirmed,)
    assert not preview.unavailable


def test_preview_uses_true_whole_word_and_phrase_boundaries(tmp_path):
    cat=tmp_path/"cat.png"; catalog=tmp_path/"catalog.png"; bobcat=tmp_path/"bobcat.png"
    phrase=tmp_path/"phrase.png"; embedded_phrase=tmp_path/"embedded.png"
    dataset,_index=_dataset(tmp_path,{
        cat:_record(descriptions=["A cat beside a blue bicycle."],),
        catalog:_record(descriptions=["A catalog cover."],),
        bobcat:_record(descriptions=["A bobcat portrait."],),
        phrase:_record(descriptions=["A blue bicycle in a studio."],),
        embedded_phrase:_record(descriptions=["A bluebicycle illustration."],),
    })
    cat_preview=preview_collection_rules(_rules(include_tags=[],include_words=["cat"]),dataset)
    assert cat_preview.paths==(cat,)
    phrase_preview=preview_collection_rules(
        _rules(include_tags=[],include_words=["blue bicycle"]),dataset,
    )
    assert phrase_preview.paths==(cat,phrase)


def test_preview_all_any_and_exclusions_use_confirmed_tags_and_descriptions(tmp_path):
    first=tmp_path/"first.png"; second=tmp_path/"second.png"; excluded=tmp_path/"excluded.png"
    dataset,_index=_dataset(tmp_path,{
        first:_record(tags=["blue"],sources={"blue":["Confirmed Image Knowledge"]}),
        second:_record(descriptions=["Blue bicycle product photograph."]),
        excluded:_record(tags=["blue","draft"],sources={"blue":["Confirmed Image Knowledge"],"draft":["Confirmed Image Knowledge"]}),
    })
    any_preview=preview_collection_rules(_rules(match_mode="any",include_tags=["blue"],include_words=["bicycle"]),dataset)
    assert any_preview.paths==(first,second,excluded)
    excluded_preview=preview_collection_rules(_rules(match_mode="any",include_tags=["blue"],include_words=["bicycle"],exclude_tags=["draft"]),dataset)
    assert excluded_preview.paths==(first,second)
    all_preview=preview_collection_rules(_rules(match_mode="all",include_tags=["blue"],include_words=["bicycle"]),dataset)
    assert all_preview.paths==()


def test_preview_all_requires_every_tag_and_every_description_term(tmp_path):
    complete=tmp_path/"complete.png"; one_tag=tmp_path/"one-tag.png"; one_word=tmp_path/"one-word.png"
    dataset,_index=_dataset(tmp_path,{
        complete:_record(
            tags=["blue","cat"],
            sources={"blue":["Confirmed Image Knowledge"],"cat":["Confirmed Image Knowledge"]},
            descriptions=["A bicycle in a studio portrait."],
        ),
        one_tag:_record(
            tags=["blue"],sources={"blue":["Confirmed Image Knowledge"]},
            descriptions=["A bicycle in a studio portrait."],
        ),
        one_word:_record(
            tags=["blue","cat"],
            sources={"blue":["Confirmed Image Knowledge"],"cat":["Confirmed Image Knowledge"]},
            descriptions=["A bicycle outside."],
        ),
    })
    rules=_rules(
        include_tags=["blue","cat"],include_words=["bicycle","studio"],
    )
    assert preview_collection_rules(rules,dataset).paths==(complete,)
    any_rules=_rules(
        match_mode="any",include_tags=["cat","gold"],include_words=["studio","forest"],
    )
    assert preview_collection_rules(any_rules,dataset).paths==(complete,one_tag,one_word)


def test_preview_reports_missing_unavailable_and_incomplete_rows(tmp_path):
    usable=tmp_path/"usable.png"; missing_sidecar=tmp_path/"missing.png"; failed=tmp_path/"failed.png"
    dataset,_index=_dataset(tmp_path,{
        usable:_record(tags=["blue"],sources={"blue":["Confirmed Image Knowledge"]}),
        missing_sidecar:_record(sidecar=False),
        failed:_record(error="cache read failed"),
    })
    preview=preview_collection_rules(_rules(library_ids=["library.a","library.missing"]),dataset)
    assert preview.paths==(usable,)
    assert preview.unavailable_count==3
    assert {item.identity for item in preview.unavailable}>={
        "library:library.missing",str(missing_sidecar),str(failed),
    }
    offline,_index=_dataset(tmp_path,{usable:_record()},state="offline")
    unavailable=preview_collection_rules(_rules(),offline)
    assert unavailable.paths==() and unavailable.unavailable_count>=2


def test_preview_rejects_current_library_outside_active_dataset_scope(tmp_path):
    path=tmp_path/"scoped.png"
    dataset,_index=_dataset(tmp_path,{
        path:_record(tags=["blue"],sources={"blue":["Confirmed Image Knowledge"]}),
    })
    dataset.profile=lambda value:SimpleNamespace(stable_id=value) if value in {"library.a","library.b"} else None
    dataset.library_availability=lambda value:"current" if value in {"library.a","library.b"} else "not_loaded"
    dataset.scope_library_ids=("library.a",)
    preview=preview_collection_rules(_rules(library_ids=["library.b"]),dataset)
    assert preview.paths==()
    assert {(item.identity,item.reason) for item in preview.unavailable}=={
        ("library:library.b","Required library is outside the active Dataset scope."),
    }


def test_preview_fails_closed_without_a_loaded_library_authority():
    absent=preview_collection_rules(_rules(),None)
    assert absent.paths==()
    assert absent.unavailable[0].identity=="library:library.a"
    assert absent.unavailable[0].reason=="Required library is not_loaded."
    unloaded=SimpleNamespace(
        images=(),profile=lambda _library_id:None,
        library_availability=lambda _library_id:"current",
    )
    saved_rules=normalize_collection_rules(_rules())
    preview=preview_collection_rules(saved_rules,unloaded)
    assert preview.paths==()
    assert preview.unavailable[0].identity=="library:library.a"
    assert preview.unavailable[0].reason=="Required library is missing."


def test_preview_fails_closed_when_a_cached_row_has_no_library_identity(tmp_path):
    path=tmp_path/"unknown.png"
    dataset,_index=_dataset(tmp_path,{
        path:_record(tags=["blue"],sources={"blue":["Confirmed Image Knowledge"]}),
    })
    dataset.identity_for_path=lambda _path:None
    preview=preview_collection_rules(_rules(),dataset)
    assert preview.paths==()
    assert preview.unavailable_count==1
    assert preview.unavailable[0].identity==str(path)


def test_preview_scope_source_change_cancellation_and_large_cache_reuse(tmp_path):
    paths=tuple(tmp_path/f"{number:05}.png" for number in range(10_000))
    rows={
        path:_record(tags=["blue"],sources={"blue":["Confirmed Image Knowledge"]})
        for path in paths
    }
    dataset,index=_dataset(tmp_path,rows)
    first=preview_collection_rules(_rules(),dataset)
    second=preview_collection_rules(_rules(),dataset)
    assert len(first.paths)==10_000 and second.paths==first.paths
    assert index.records_by_path.call_count==1
    assert rule_preview_is_current(first,dataset)
    index._records_revision+=1
    assert not rule_preview_is_current(first,dataset)
    with pytest.raises(InterruptedError,match="cancelled"):
        preview_collection_rules(_rules(),dataset,should_cancel=lambda:True)


def test_preview_rejects_more_than_bounded_inventory(tmp_path):
    paths=tuple(tmp_path/f"{number:05}.png" for number in range(50_001))
    dataset,_index=_dataset(tmp_path,{})
    dataset.images=paths
    with pytest.raises(ValueError,match="50,000"):
        preview_collection_rules(_rules(),dataset)
