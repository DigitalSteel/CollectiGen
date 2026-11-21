from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from .allowed_dimension_policy import (
    DEFAULT_ALLOWED_DIMENSION_COMPILER,
    build_default_allowed_dimension_relationships,
    load_reviewed_default_allowed_dimension_relationships,
)
from .category_registry import CategoryRegistry
from .category_base_relationships import (
    load_reviewed_default_category_base_relationships,
)
from .character_projection_storage import (
    compile_default_character_projection_relationships,
    reviewed_default_character_projection_relationships,
)
from .default_relationship_compiler import reconcile_compiled_relationships
from .default_sync import resolve_effective_tag_defaults
from .knowledge_engine import FoundationKnowledge
from .knowledge_relationships import ALLOWED_DIMENSION, KnowledgeRelationship
from .modifier_composition import (
    DEFAULT_MODIFIER_COMPOSITION_COMPILER,
    build_default_modifier_composition_relationships,
    load_reviewed_default_modifier_composition_relationships,
)
from .relationship_store import RelationshipStore, validate_relationships
from .scoped_constraint_projection import (
    LEGACY_INLINE_CONSTRAINT_COMPILER,
    validate_shipped_conflict_rule_member_projections,
    validate_shipped_scoped_constraint_projections,
)
from .reviewed_tag_semantics import (
    REVIEWED_TAG_IDENTITY_MERGE_COMPILER,
    REVIEWED_TAG_SEMANTICS_COMPILER,
    build_reviewed_tag_identity_merge_aliases,
    build_reviewed_tag_semantic_relationships,
    load_reviewed_tag_semantic_audits,
    reviewed_tag_identity_merge_plan,
    reviewed_tag_retirement_plan,
)
from .tag_alias_relationships import (
    DEFAULT_ALIAS_COMPILER,
    build_default_tag_alias_relationships,
    load_tag_alias_source,
    tag_alias_source_updates_from_payloads,
)
from .tag_database import TagDatabase
from .tag_semantic_relationships import (
    load_reviewed_default_tag_semantic_relationships,
    publish_tag_semantic_authority,
)


@dataclass(frozen=True)
class CompiledDefaultTagRelationships:
    payload: dict[str, Any]
    compiled_count: int
    emitted_count: int
    retained_count: int
    override_count: int
    alias_count: int
    specificity_count: int
    entailment_count: int
    allowed_dimension_count: int
    modifier_value_count: int
    scoped_constraint_count: int
    category_base_count: int
    identity_merge_alias_count: int
    entity_tag_count: int
    character_source_count: int
    associated_character_count: int
    version_of_count: int


def _reviewed_allowed_dimension_retirements(
    tags: TagDatabase,
    audits: tuple[dict[str, Any], ...],
    relationships: dict[str, KnowledgeRelationship],
    semantic_relationships: tuple[KnowledgeRelationship, ...],
    *,
    sanitized_public_defaults: bool = False,
) -> tuple[frozenset[str], dict[str, KnowledgeRelationship]]:
    """Disable exact superseded shipped policies before default reconciliation."""

    semantic_by_id = {
        relationship.id: relationship for relationship in semantic_relationships
    }
    retirement_ids: set[str] = set()
    replacements: dict[str, KnowledgeRelationship] = {}
    for audit in audits:
        cohort_id = str(audit.get("cohort_id") or "")
        reviewed_at = str(audit.get("reviewed_at") or "")
        for item in audit.get("allowed_dimension_retirements", ()):
            relationship_id = str(item["relationship_id"])
            retirement_ids.add(relationship_id)
            current = relationships.get(relationship_id)
            if current is None:
                raise ValueError(
                    f"Reviewed Allowed Details retirement {relationship_id!r} "
                    "has no shipped relationship."
                )
            replacement = semantic_by_id.get(relationship_id)
            if replacement is not None:
                if current == replacement:
                    continue
                if sanitized_public_defaults:
                    current_payload = current.to_dict()
                    replacement_payload = replacement.to_dict()
                    for payload in (current_payload, replacement_payload):
                        details = dict(payload.get("details") or {})
                        details.pop("reviewed_at", None)
                        payload["details"] = details
                    if current_payload == replacement_payload:
                        continue
            tag = tags.find(str(item["tag"]))
            source = current.source_endpoint
            targets = current.target_endpoints
            family = str(item["family"])
            expected_scope = str(item.get("expected_value_scope") or "")
            details = dict(current.details)
            if (
                current.kind != ALLOWED_DIMENSION
                or not current.directed
                or not current.reviewed
                or current.layer != "default"
                or source is None
                or source.kind != "tag"
                or tag is None
                or source.id != tag.id
                or len(targets) < 1
                or targets[0].kind != "modifier_dimension"
                or targets[0].id != family
                or (
                    expected_scope
                    and str(details.get("value_scope") or "") != expected_scope
                )
            ):
                raise ValueError(
                    f"Reviewed Allowed Details retirement {relationship_id!r} "
                    "does not match its expected shipped policy."
                )
            details.update(
                {
                    "retirement_cohort_id": cohort_id,
                    "retired_at": reviewed_at,
                    "retirement_reason": str(item["reason"]),
                    "operation": "reviewed_policy_retirement",
                }
            )
            replacements[relationship_id] = replace(
                current,
                disabled=True,
                details=tuple((str(key), str(value)) for key, value in details.items()),
            )
    return frozenset(retirement_ids), replacements


def _read_payload(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain one JSON object.")
    return value


def _is_compiled(relationship: Any) -> bool:
    if relationship.source == "CollectiGen reviewed subject-count knowledge":
        return True
    marker = dict(relationship.details).get("default_compiler", "")
    prefixes = tuple(
        compiler.rsplit("_v", 1)[0] + "_"
        for compiler in (
            DEFAULT_ALIAS_COMPILER,
            DEFAULT_ALLOWED_DIMENSION_COMPILER,
            DEFAULT_MODIFIER_COMPOSITION_COMPILER,
            LEGACY_INLINE_CONSTRAINT_COMPILER,
            REVIEWED_TAG_IDENTITY_MERGE_COMPILER,
            REVIEWED_TAG_SEMANTICS_COMPILER,
        )
    )
    return str(marker).startswith(prefixes)


def compile_default_tag_relationships(
    defaults_dir: str | Path,
    audit_dir: str | Path,
    identity_resolution_path: str | Path,
    *,
    foundation_payload: dict[str, Any] | None = None,
    community_payload: dict[str, Any] | None = None,
    promoted_payload: dict[str, Any] | None = None,
    series_payload: dict[str, Any] | None = None,
    characters_payload: dict[str, Any] | None = None,
    outfits_payload: dict[str, Any] | None = None,
) -> CompiledDefaultTagRelationships:
    """Compile all shipped Tag relationship authority against one lifecycle view."""
    defaults = Path(defaults_dir)
    explicit_tag_payloads=any(
        payload is not None
        for payload in (foundation_payload,community_payload,promoted_payload)
    )
    promoted = (
        json.loads(json.dumps(promoted_payload))
        if promoted_payload is not None
        else _read_payload(defaults / "promoted_tags.json")
    )
    layer_payloads = [
        (
            json.loads(json.dumps(foundation_payload))
            if foundation_payload is not None
            else _read_payload(defaults / "foundation_tags.json")
        ),
        (
            json.loads(json.dumps(community_payload))
            if community_payload is not None
            else _read_payload(defaults / "community_tags.json")
        ),
        promoted,
    ]
    layers = tuple(
        tuple(item for item in payload.get("tags", ()) if isinstance(item, dict))
        for payload in layer_payloads
    )
    raw_source = resolve_effective_tag_defaults(layers)
    alias_source=load_tag_alias_source(defaults/"tag_aliases.json")
    if explicit_tag_payloads:
        for tag_id,values in tag_alias_source_updates_from_payloads(
            layer_payloads,
        ).items():
            tag_id=raw_source.id_remap.get(tag_id,tag_id)
            if values:
                alias_source[tag_id]=values
            else:
                alias_source.pop(tag_id,None)
    approved_redirects, _aliases = reviewed_tag_identity_merge_plan(
        raw_source.tags, identity_resolution_path,
    )
    semantic_audits = load_reviewed_tag_semantic_audits(audit_dir)
    retirement_plan = reviewed_tag_retirement_plan(
        raw_source.tags,
        semantic_audits,
    )
    compilation_lifecycle_ids = set(approved_redirects) | set(retirement_plan)
    compilation_removed = {
        str(value)
        for value in promoted.get("removed_tag_ids", ())
        if str(value).strip() and str(value) not in compilation_lifecycle_ids
    }
    compilation_redirects = {
        str(source): str(target)
        for source, target in dict(promoted.get("merged_tag_ids") or {}).items()
        if str(source) in compilation_removed
    }
    source = resolve_effective_tag_defaults(
        layers,
        removed_tag_ids=compilation_removed,
        merged_tag_ids=compilation_redirects,
    )
    if source.findings:
        raise ValueError(
            "Default Tag compilation source has unresolved identity findings: "
            + " ".join(source.findings[:3])
        )
    effective = resolve_effective_tag_defaults(
        layers,
        removed_tag_ids=promoted.get("removed_tag_ids", ()),
        merged_tag_ids=dict(promoted.get("merged_tag_ids") or {}),
    )
    if effective.findings:
        raise ValueError(
            "Default Tag layers have unresolved identity findings: "
            + " ".join(effective.findings[:3])
        )

    relationship_path = defaults / "relationships.json"
    store = RelationshipStore(relationship_path)
    with TemporaryDirectory(prefix="collectigen-default-relationships-") as folder:
        scratch = Path(folder)
        tag_path = scratch / "tags.json"
        tag_path.write_text(
            json.dumps(
                {
                    "schema_version": TagDatabase.SCHEMA_VERSION,
                    "tags": list(effective.tags),
                    "merge_rules": [],
                    "removed_tag_ids": sorted(effective.removed_tag_ids),
                    "merged_tag_ids": effective.merged_tag_ids,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        tags = TagDatabase(tag_path)
        categories = CategoryRegistry(
            defaults / "categories.json", scratch / "categories.json"
        )
        reviewed_category_bases = load_reviewed_default_category_base_relationships(
            categories, tags, store.relationships.values(),
        )
        reviewed_tag_semantics = load_reviewed_default_tag_semantic_relationships(
            tags, store.relationships.values(),
        )
        categories.configure_category_base_authority(reviewed_category_bases)
        foundation = FoundationKnowledge(
            defaults / "modifiers.json", defaults / "concepts.json"
        )
        identity_merge_aliases = build_reviewed_tag_identity_merge_aliases(
            tags, source.tags, identity_resolution_path,
        )
        character_projection_compilation = (
            compile_default_character_projection_relationships(
                (
                    json.loads(json.dumps(series_payload))
                    if series_payload is not None
                    else _read_payload(defaults / "series.json")
                ),
                (
                    json.loads(json.dumps(characters_payload))
                    if characters_payload is not None
                    else _read_payload(defaults / "characters.json")
                ),
                (
                    json.loads(json.dumps(outfits_payload))
                    if outfits_payload is not None
                    else _read_payload(defaults / "outfits.json")
                ),
                tag_labels={
                    record.id: record.display for record in tags.tags.values()
                },
                existing_relationships=store.relationships.values(),
            )
        )
        reviewed_semantic_relationships = build_reviewed_tag_semantic_relationships(
            tags, audit_dir, source_tags=source.tags,
        )
        (
            allowed_dimension_retirement_ids,
            retired_allowed_dimensions,
        ) = _reviewed_allowed_dimension_retirements(
            tags,
            semantic_audits,
            store.relationships,
            reviewed_semantic_relationships,
            sanitized_public_defaults=(
                defaults / "public-defaults.json"
            ).is_file(),
        )
        semantic_authority = dict(store.relationships)
        semantic_authority.update(
            (relationship.id, relationship)
            for relationship in reviewed_tag_semantics
        )
        semantic_authority.update(
            (relationship.id, relationship)
            for relationship in reviewed_semantic_relationships
        )
        validate_shipped_scoped_constraint_projections(
            tags, semantic_authority.values(),
        )
        publish_tag_semantic_authority(tags, semantic_authority.values())
        reviewed_allowed_dimensions = (
            load_reviewed_default_allowed_dimension_relationships(
                tags,
                (
                    retired_allowed_dimensions.get(
                        relationship.id, relationship
                    )
                    for relationship in store.relationships.values()
                ),
            )
        )
        reviewed_modifier_values = (
            load_reviewed_default_modifier_composition_relationships(
                tags, categories, foundation, store.relationships.values(),
            )
        )
        retained_reusable_ids = {
            relationship.id
            for relationship in (
                *reviewed_allowed_dimensions,
                *reviewed_modifier_values,
            )
        }
        components = {
            "aliases": build_default_tag_alias_relationships(
                tags,
                {
                    tag_id:values for tag_id,values in alias_source.items()
                    if tag_id in tags.tags
                },
            ),
            "identity_merge_aliases": identity_merge_aliases,
            "allowed_dimensions": tuple(
                relationship
                for relationship in build_default_allowed_dimension_relationships(tags)
                if relationship.id not in retained_reusable_ids
            ),
            "modifier_values": tuple(
                relationship
                for relationship in build_default_modifier_composition_relationships(
                    tags, categories, foundation,
                )
                if relationship.id not in retained_reusable_ids
            ),
            "character_projections": (
                character_projection_compilation.relationships
            ),
            "reviewed_semantics": reviewed_semantic_relationships,
        }
        emitted_count = sum(len(records) for records in components.values())
        reconciliation = reconcile_compiled_relationships(
            components, authoritative_component="reviewed_semantics",
        )
        expected = reconciliation.relationships

    retained = {
        relationship.id: relationship
        for relationship in store.relationships.values()
        if not _is_compiled(relationship)
        and relationship.id
        not in character_projection_compilation.managed_existing_ids
    }
    retained.update(retired_allowed_dimensions)
    retained.update(
        (relationship.id, relationship)
        for relationship in (
            *reviewed_category_bases,
            *reviewed_tag_semantics,
            *reviewed_allowed_dimensions,
            *reviewed_modifier_values,
            *(
                relationship
                for relationship in reviewed_default_character_projection_relationships(
                    store.relationships.values()
                )
                if relationship.id
                not in character_projection_compilation.managed_existing_ids
            ),
        )
    )
    retirement_endpoint_ids = set(retirement_plan) | {
        str(source)
        for source, target in dict(promoted.get("merged_tag_ids") or {}).items()
        if str(target) in retirement_plan
    }
    retained_retired = sorted(
        relationship.id
        for relationship in retained.values()
        if any(
            endpoint.kind == "tag" and endpoint.id in retirement_endpoint_ids
            for endpoint in relationship.endpoints
        )
    )
    if retained_retired:
        raise ValueError(
            "Independently managed default relationships still reference retired Tags: "
            + ", ".join(retained_retired[:10])
        )
    expected_ids = {relationship.id for relationship in expected}
    for relationship_id in allowed_dimension_retirement_ids:
        if relationship_id in expected_ids:
            retained.pop(relationship_id, None)
    collisions = sorted(
        relationship.id for relationship in expected if relationship.id in retained
    )
    if collisions:
        raise ValueError(
            "Canonical default relationship IDs collide with independently managed "
            "records: " + ", ".join(collisions[:10])
        )
    desired = dict(retained)
    desired.update((relationship.id, relationship) for relationship in expected)
    issues = validate_relationships(desired.values())
    if issues:
        raise ValueError(" ".join(issue.message for issue in issues[:3]))
    validate_shipped_conflict_rule_member_projections(
        _read_payload(defaults / "conflicts.json"),
        tags,
        desired.values(),
        require_retired=True,
    )
    store.replace(desired.values())
    return CompiledDefaultTagRelationships(
        payload=store.payload(),
        compiled_count=len(expected),
        emitted_count=emitted_count,
        retained_count=len(retained),
        override_count=len(reconciliation.overrides),
        alias_count=sum(item.kind == "identity_alias" for item in expected),
        specificity_count=sum(item.kind == "specificity" for item in desired.values()),
        entailment_count=sum(item.kind == "entailment" for item in desired.values()),
        allowed_dimension_count=sum(
            item.kind == "allowed_dimension" for item in desired.values()
        ),
        modifier_value_count=sum(
            item.kind == "modifier_value" for item in desired.values()
        ),
        scoped_constraint_count=sum(
            item.kind == "scoped_constraint" for item in desired.values()
        ),
        category_base_count=sum(item.kind == "category_base" for item in desired.values()),
        identity_merge_alias_count=len(identity_merge_aliases),
        entity_tag_count=sum(
            item.kind == "entity_tag" for item in desired.values()
        ),
        character_source_count=sum(
            item.kind == "character_source" for item in desired.values()
        ),
        associated_character_count=sum(
            item.kind == "associated_character" for item in desired.values()
        ),
        version_of_count=sum(
            item.kind == "version_of" for item in desired.values()
        ),
    )
