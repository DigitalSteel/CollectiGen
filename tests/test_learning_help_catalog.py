from datetime import date
from hashlib import sha256
from threading import get_ident

import pytest

from core import learning_help_catalog as catalog


def test_exact_guide_content_and_unknown_provenance_remain_explicit():
    body = "## Recovery\n\nKeep Unicode ß and **literal** source text.\n"
    topic, = catalog.help_guide_topics([("guide:one", "Recovery", body, "synthetic source")])
    assert topic.body == body
    assert topic.revision == sha256(body.encode("utf-8")).hexdigest()
    assert topic.source == "synthetic source"
    assert topic.as_of == date.min
    assert topic.reviewer == topic.author == topic.license == "Not recorded per guide"
    assert not topic.applicability


def test_search_filters_before_limit_and_preserves_original_guide():
    topics = catalog.help_guide_topics([
        ("guide:one", "Recovery", "## Backup\n\nReview recovery before retry.", "one"),
        ("guide:two", "Save", "## Save\n\nKeep the recovery copy.", "two"),
    ])
    matches = catalog.search_help_guides(topics, "recovery", guide_id="guide:two")
    assert [m.topic.topic_id for m in matches] == ["guide:two"]
    assert matches[0].topic == topics[1]
    assert catalog.search_help_guides(topics, "nothing matches") == ()
    assert catalog.search_help_guides(topics, "") == ()


def test_worker_owns_entire_index_lifecycle_and_closes_after_search_failure(monkeypatch):
    original = catalog.LearningTopicIndex
    events = []
    class TrackedIndex(original):
        def rebuild(self, *args, **kwargs):
            events.append(("build", get_ident()))
            return super().rebuild(*args, **kwargs)
        def search(self, *args, **kwargs):
            events.append(("search", get_ident()))
            return super().search(*args, **kwargs)
        def close(self):
            events.append(("close", get_ident()))
            super().close()
    monkeypatch.setattr(catalog, "LearningTopicIndex", TrackedIndex)
    with pytest.raises(ValueError, match="512"):
        catalog.search_help_guides((), "x" * 513)
    assert events == [(name, get_ident()) for name in ("build", "search", "close")]
    with pytest.raises(InterruptedError):
        catalog.search_help_guides((), "query", should_continue=lambda: False)


@pytest.mark.parametrize("rows", [
    [("one", "Title", "", "source")],
    [("one", "Title", "Text", "source")] * 2,
    [(str(i), "Title", "Text", "source") for i in range(catalog.MAX_HELP_GUIDES + 1)],
])
def test_invalid_or_oversized_catalog_is_not_admitted(rows):
    with pytest.raises(ValueError):
        catalog.help_guide_topics(rows)


def test_help_content_byte_bound(monkeypatch):
    monkeypatch.setattr(catalog, "MAX_HELP_BYTES", 20)
    with pytest.raises(ValueError, match="bound"):
        catalog.help_guide_topics([("one", "Title", "Text" * 20, "source")])


def test_complete_shipped_help_catalog_is_admitted_and_new_guide_searchable():
    from qt_app.help_content import SECTION_HELP, WORKSPACE_HELP
    from qt_app.learning_help_search import bundled_help_topics
    topics = bundled_help_topics()
    assert len(topics) == len(SECTION_HELP) + len(WORKSPACE_HELP)
    assert len(topics) <= catalog.MAX_HELP_GUIDES
    original = next(t for t in topics if t.topic_id == 'SECTION_HELP:tag-details')
    assert original.body == SECTION_HELP['tag-details']
    matches = catalog.search_help_guides(topics,'reusable',guide_id=original.topic_id)
    assert matches and matches[0].topic == original
