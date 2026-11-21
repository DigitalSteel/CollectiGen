from __future__ import annotations

import pytest

from core.default_relationship_compiler import reconcile_compiled_relationships
from core.knowledge_relationships import (
    ENTAILMENT,
    SPECIFICITY,
    KnowledgeRelationship,
    RelationshipEndpoint,
)


def _relationship(identifier: str, kind: str, source: str, *targets: str):
    return KnowledgeRelationship(
        id=identifier,
        kind=kind,
        endpoints=(
            RelationshipEndpoint("tag", source, source),
            *(RelationshipEndpoint("tag", target, target) for target in targets),
        ),
        directed=True,
        scope="any",
        label=identifier,
        reviewed=True,
        source="test",
        layer="default",
    )


def test_reviewed_component_explicitly_replaces_compatible_projection():
    legacy = _relationship("same", ENTAILMENT, "compound", "broad")
    reviewed = _relationship("same", ENTAILMENT, "compound", "exact")

    result = reconcile_compiled_relationships(
        {"legacy": (legacy,), "reviewed": (reviewed,)},
        authoritative_component="reviewed",
    )

    assert result.relationships == (reviewed,)
    assert len(result.overrides) == 1
    assert result.overrides[0].replaced_component == "legacy"


@pytest.mark.parametrize(
    "components",
    [
        {
            "first": (_relationship("same", ENTAILMENT, "one", "broad"),),
            "second": (_relationship("same", ENTAILMENT, "one", "other"),),
            "reviewed": (),
        },
        {
            "legacy": (_relationship("same", ENTAILMENT, "one", "broad"),),
            "reviewed": (_relationship("same", ENTAILMENT, "two", "exact"),),
        },
        {
            "legacy": (_relationship("same", ENTAILMENT, "one", "broad"),),
            "reviewed": (_relationship("same", SPECIFICITY, "one", "exact"),),
        },
    ],
)
def test_unexplained_compiler_collisions_fail_closed(components):
    with pytest.raises(ValueError, match="collision"):
        reconcile_compiled_relationships(
            components,
            authoritative_component="reviewed",
        )


def test_duplicate_inside_one_component_fails_closed():
    duplicate = _relationship("same", ENTAILMENT, "one", "broad")
    with pytest.raises(ValueError, match="emits duplicate ID"):
        reconcile_compiled_relationships(
            {"legacy": (duplicate, duplicate), "reviewed": ()},
            authoritative_component="reviewed",
        )
