from types import SimpleNamespace

from core import (
    ReviewTaskDatabase,ReviewedKnowledgeDecision,
    rerank_related_knowledge_questions,
)


class _SuggestionEngine:
    def __init__(self, suggestions):
        self.suggestions=suggestions
        self.requested=[]

    @staticmethod
    def dependency_keys(name, _suggestion):
        return (f"token:{name.split()[-1]}",)

    def suggest(self, name):
        self.requested.append(name)
        return SimpleNamespace(**self.suggestions[name])


def _suggestion(category, confidence):
    return {
        "tag":"","category":category,"concept_id":None,"properties":{},
        "confidence":confidence,"reason":f"Reviewed {category} evidence",
        "pattern_id":"","similar_tags":[],"parent_id":None,"generic_tag":"",
    }


def test_related_rerank_recomputes_only_matching_pending_dependency_keys(tmp_path):
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    related=reviews.add_task(
        task_type="new_tag",title="Related",source_key="related",
        details={"tag":"blue widget","seen_count":4,"suggestion":{}},
    )
    unrelated=reviews.add_task(
        task_type="new_tag",title="Unrelated",source_key="unrelated",
        details={"tag":"blue lantern","seen_count":20,"suggestion":{}},
    )
    engine=_SuggestionEngine({
        "blue widget":_suggestion("objects",.91),
        "blue lantern":_suggestion("objects",.99),
    })

    result=rerank_related_knowledge_questions(
        reviews,engine,(ReviewedKnowledgeDecision(
            "reviewed",("paper widget",),_suggestion("objects",.95),
        ),),
    )

    assert result.task_ids==(related.id,)
    assert engine.requested==["blue widget"]
    assert related.details["related_rerank"]["family_key"]=="token:widget"
    assert related.details["related_rerank"]["rank"]==1
    assert "related_rerank" not in unrelated.details


def test_related_pattern_group_becomes_review_only_when_meanings_diverge(tmp_path):
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    group=reviews.add_task(
        task_type="pattern_group",title="Related group",source_key="group",
        details={
            "tags":["blue widget","round widget"],
            "suggestion":_suggestion("objects",.98),
        },
    )
    engine=_SuggestionEngine({
        "blue widget":_suggestion("objects",.91),
        "round widget":_suggestion("appearance",.87),
    })

    result=rerank_related_knowledge_questions(
        reviews,engine,(ReviewedKnowledgeDecision(
            "reviewed",("paper widget",),_suggestion("objects",.95),
        ),),
    )

    assert result.task_ids==(group.id,)
    assert group.status=="pending"
    assert group.details["suggestion"]["category"]=="uncategorized"
    assert group.details["suggestion"]["confidence"]==0
    assert "review them individually" in group.details["suggestion"]["reason"].lower()


def test_related_family_rank_is_deterministic_by_confidence_count_name_and_id(tmp_path):
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    lower=reviews.add_task(
        task_type="new_tag",title="Lower",source_key="lower",
        details={"tag":"blue widget","seen_count":100,"suggestion":{}},
    )
    higher=reviews.add_task(
        task_type="new_tag",title="Higher",source_key="higher",
        details={"tag":"red widget","seen_count":1,"suggestion":{}},
    )
    engine=_SuggestionEngine({
        "blue widget":_suggestion("objects",.80),
        "red widget":_suggestion("objects",.90),
    })

    result=rerank_related_knowledge_questions(
        reviews,engine,(ReviewedKnowledgeDecision(
            "reviewed",("paper widget",),_suggestion("objects",.95),
        ),),
    )

    assert result.task_ids==(higher.id,lower.id)
    assert higher.details["related_rerank"]["rank"]==1
    assert lower.details["related_rerank"]["rank"]==2


def test_related_rerank_scans_large_queue_but_recomputes_only_matching_family(tmp_path):
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    for index in range(10_000):
        reviews.add_task(
            task_type="new_tag",title=f"Unrelated {index}",
            source_key=f"unrelated:{index}",
            details={"tag":f"item family{index}","suggestion":{}},
        )
    related=reviews.add_task(
        task_type="new_tag",title="Related",source_key="related",
        details={"tag":"blue widget","suggestion":{}},
    )
    engine=_SuggestionEngine({
        "blue widget":_suggestion("objects",.91),
    })

    result=rerank_related_knowledge_questions(
        reviews,engine,(ReviewedKnowledgeDecision(
            "reviewed",("paper widget",),_suggestion("objects",.95),
        ),),
    )

    assert result.task_ids==(related.id,)
    assert engine.requested==["blue widget"]
