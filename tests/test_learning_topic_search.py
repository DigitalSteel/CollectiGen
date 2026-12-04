"""Synthetic instructional corpus; no installed topics, notes or profiles."""
from dataclasses import replace
from datetime import date
import socket
import time

import pytest

from core.learning_topic_search import LearningTopic, LearningTopicIndex


def topic(topic_id="metadata", revision="1", **kwargs):
    values = dict(topic_id=topic_id, revision=revision, title="Metadata recovery",
                  body="Keep original image evidence. Review and recover metadata.",
                  kind="concept", source="synthetic:test", license="synthetic-test-only",
                  author="Synthetic author", reviewer="Synthetic reviewer",
                  as_of=date(2026, 1, 1), synonyms=("sidecar",), tags=("Images",),
                  applicability=(("Synthetic tool", "1.0"),))
    values.update(kwargs)
    return LearningTopic(**values)


def test_offline_search_returns_exact_topic_evidence_and_synonyms(monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *a, **k: pytest.fail("No network allowed"))
    source = topic()
    index = LearningTopicIndex([source])
    try:
        hit, = index.search("sidecar")
        assert hit.topic == source and hit.topic is not source
        assert hit.topic.source == "synthetic:test" and hit.topic.reviewer == "Synthetic reviewer"
        assert hit.topic.license == "synthetic-test-only"
        assert hit.topic.applicability == (("Synthetic tool", "1.0"),)
        assert "evidence" in hit.excerpt
    finally:
        index.close()


def test_deterministic_ties_do_not_depend_on_topic_input_order():
    rows = [topic("z"), topic("a"), topic("m")]
    first, second = LearningTopicIndex(rows), LearningTopicIndex(reversed(rows))
    try:
        assert [x.topic.topic_id for x in first.search("metadata")] == ["a", "m", "z"]
        assert first.search("metadata") == second.search("metadata")
    finally:
        first.close(); second.close()


def test_kind_and_tag_filter_before_limit_with_unicode():
    index = LearningTopicIndex([topic("a", kind="concept"),
        topic("z", kind="walkthrough", title="Metadata Unicode ß", synonyms=("雪",))])
    try:
        assert index.search("metadata", kind="walkthrough", tag="images", limit=1)[0].topic.topic_id == "z"
        assert index.search("雪")[0].topic.topic_id == "z"
        assert index.search("metadata", tag="unrelated") == ()
    finally:
        index.close()


def test_versions_and_age_are_visible_without_merging_or_runtime_qualification():
    old, new = topic(revision="1"), topic(revision="2", as_of=date(2026, 10, 1),
        body="Different metadata instructions for another runtime.", applicability=(("Synthetic tool", "2.0"),))
    index = LearningTopicIndex([old, new])
    try:
        hits = {x.topic.revision:x for x in index.search("metadata", dated_before=date(2026, 9, 1))}
        assert hits["1"].topic.body == old.body and hits["2"].topic.body == new.body
        assert "multiple-topic-revisions" in hits["1"].qualifications
        assert "multiple-topic-revisions" in hits["2"].qualifications
        assert "dated-before-requested-cutoff" in hits["1"].qualifications
        assert "dated-before-requested-cutoff" not in hits["2"].qualifications
    finally:
        index.close()


def test_query_operators_are_literal_and_do_not_execute_sql_or_fts_commands():
    index = LearningTopicIndex([topic()])
    try:
        assert index.search('metadata OR nonexistent') == ()
        assert index.search('"; DROP TABLE topic_fts; --') == ()
        assert index.search('()*:^') == ()
        assert index.search('metadata')
    finally:
        index.close()


@pytest.mark.parametrize("bad", [topic(source=""), topic(license=""), topic(reviewer=""),
    topic(synonyms=["mutable"]), topic(tags=("a","A")), topic(applicability=(("tool",),))])
def test_invalid_rebuild_retains_prior_search_and_does_not_mutate_input(bad):
    original = topic()
    index = LearningTopicIndex([original])
    try:
        before = index.search("metadata")
        with pytest.raises((ValueError, TypeError)):
            index.rebuild([topic("new"), bad])
        assert index.search("metadata") == before
        assert original == topic()
    finally:
        index.close()


def test_duplicate_identity_and_cancelled_rebuild_preserve_original():
    index = LearningTopicIndex([topic()])
    try:
        before = index.search("metadata")
        with pytest.raises(ValueError, match="Duplicate"):
            index.rebuild([topic("new"),topic("new")])
        calls=[]
        def active():
            calls.append(1)
            return len(calls)<3
        with pytest.raises(InterruptedError):
            index.rebuild([topic("new"),topic("other")], should_continue=active)
        assert index.search("metadata") == before
        with pytest.raises(InterruptedError):
            index.search("metadata", should_continue=lambda:False)
        assert index.search("metadata") == before
    finally:
        index.close()


def test_damaged_disposable_index_rebuilds_from_supplied_topics():
    index = LearningTopicIndex([topic()])
    try:
        index._db.execute("DROP TABLE topic_fts")
        index.rebuild([topic()])
        assert index.search("metadata")[0].topic == topic()
    finally:
        index.close()
    with pytest.raises(RuntimeError, match="closed"):
        index.search("metadata")


def test_count_and_all_content_byte_limits_preserve_the_prior_index(monkeypatch):
    from core import learning_topic_search as search
    index = LearningTopicIndex([topic()])
    try:
        before = index.search("metadata")
        monkeypatch.setattr(search, "MAX_TOPICS", 2)
        with pytest.raises(ValueError, match="count"):
            index.rebuild([topic("a"), topic("b"), topic("c")])
        assert index.search("metadata") == before
        monkeypatch.setattr(search, "MAX_CONTENT_BYTES", 1000)
        with pytest.raises(ValueError, match="byte"):
            index.rebuild([topic(source="s" * 1500)])
        assert index.search("metadata") == before
    finally:
        index.close()


@pytest.mark.parametrize("kwargs", [{"limit":True}, {"limit":101}, {"kind":"unknown"},
    {"tag":""}, {"dated_before":"2026-01-01"}])
def test_search_constraints(kwargs):
    index=LearningTopicIndex([topic()])
    try:
        with pytest.raises(ValueError):index.search("metadata", **kwargs)
    finally:index.close()


def test_ten_thousand_topics_remain_deterministic_and_bounded(record_property):
    start=time.monotonic()
    index=LearningTopicIndex(topic(f"topic-{n:05d}", body=f"Metadata recovery example {n}.") for n in range(10_000))
    build=time.monotonic()-start
    try:
        start=time.monotonic();hits=index.search("metadata",limit=10);elapsed=time.monotonic()-start
        assert len(hits)==10 and len({x.topic.topic_id for x in hits})==10
        assert hits==index.search("metadata",limit=10)
        assert index.search("9999")[0].topic.topic_id=="topic-09999"
        record_property("topic_count",10000)
        record_property("build_seconds",round(build,6))
        record_property("common_term_search_seconds",round(elapsed,6))
    finally:index.close()
