from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from .knowledge_relationships import KnowledgeRelationship


@dataclass(frozen=True)
class CompiledRelationshipOverride:
    relationship_id: str
    replaced_component: str
    authoritative_component: str


@dataclass(frozen=True)
class ReconciledCompiledRelationships:
    relationships: tuple[KnowledgeRelationship, ...]
    overrides: tuple[CompiledRelationshipOverride, ...]


def reconcile_compiled_relationships(
    components: Mapping[str, Iterable[KnowledgeRelationship]],
    *,
    authoritative_component: str,
) -> ReconciledCompiledRelationships:
    """Reconcile compiler output without silently shadowing duplicate IDs.

    A reviewed compiler may deliberately replace an older compatibility
    projection for the same relationship source and kind. Every other
    duplicate is unexplained drift and therefore blocks the build.
    """

    if authoritative_component not in components:
        raise ValueError(
            f"Missing authoritative relationship component {authoritative_component!r}."
        )
    component_names = tuple(components)
    if component_names[-1] != authoritative_component:
        raise ValueError("The authoritative relationship component must be compiled last.")

    reconciled: dict[str, KnowledgeRelationship] = {}
    owners: dict[str, str] = {}
    overrides: list[CompiledRelationshipOverride] = []
    for component_name, records in components.items():
        component_ids: set[str] = set()
        for relationship in records:
            if relationship.id in component_ids:
                raise ValueError(
                    f"Relationship component {component_name!r} emits duplicate ID "
                    f"{relationship.id!r}."
                )
            component_ids.add(relationship.id)
            previous = reconciled.get(relationship.id)
            if previous is None:
                reconciled[relationship.id] = relationship
                owners[relationship.id] = component_name
                continue
            previous_owner = owners[relationship.id]
            previous_source = previous.source_endpoint
            replacement_source = relationship.source_endpoint
            compatible_source = (
                previous_source is not None
                and replacement_source is not None
                and previous_source.kind == replacement_source.kind
                and previous_source.id == replacement_source.id
            )
            if (
                component_name != authoritative_component
                or previous_owner == authoritative_component
                or previous.kind != relationship.kind
                or not compatible_source
            ):
                raise ValueError(
                    "Unexplained compiled relationship ID collision "
                    f"{relationship.id!r} between {previous_owner!r} and "
                    f"{component_name!r}."
                )
            reconciled[relationship.id] = relationship
            owners[relationship.id] = component_name
            overrides.append(
                CompiledRelationshipOverride(
                    relationship_id=relationship.id,
                    replaced_component=previous_owner,
                    authoritative_component=component_name,
                )
            )

    return ReconciledCompiledRelationships(
        relationships=tuple(reconciled[key] for key in sorted(reconciled)),
        overrides=tuple(overrides),
    )
