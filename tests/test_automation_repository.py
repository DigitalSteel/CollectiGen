from __future__ import annotations

import json

from core.tag_database import TagDatabase


def _write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload) + "\n", encoding="utf-8")


def _constraint(*, second_tag: str, layer: str):
    return {
        "id": "test.subject.count",
        "version": 1,
        "kind": "scoped_constraint",
        "endpoints": [
            {"kind": "tag", "id": "solo", "label": "solo"},
            {"kind": "tag", "id": second_tag, "label": second_tag},
        ],
        "directed": False,
        "scope": "image",
        "reviewed": True,
        "source": "synthetic test",
        "layer": layer,
        "disabled": False,
    }


def test_active_automation_engine_reloads_after_relationship_override(
    tmp_path, monkeypatch
):
    import core.automation_repository as repository_module
    import core.paths as paths_module
    import core.relationship_evaluator as evaluator_module

    defaults = tmp_path / "defaults"
    user_data = tmp_path / "user"
    relationships = user_data / "relationships.json"
    _write_json(defaults / "automation_rules.json", {})
    _write_json(
        defaults / "conflicts.json",
        {
            "rules": [
                {
                    "id": "stable_rule_id",
                    "tags": ["solo", "2girls"],
                    "scope": "image",
                    "relationship_id": "test.subject.count",
                }
            ]
        },
    )
    _write_json(
        defaults / "relationships.json",
        {"schema_version": 1, "relationships": [_constraint(second_tag="2girls", layer="default")]},
    )
    monkeypatch.setattr(paths_module, "DEFAULTS_DIR", defaults)
    monkeypatch.setattr(paths_module, "USER_DATA_DIR", user_data)
    monkeypatch.setattr(paths_module, "RELATIONSHIPS_PATH", relationships)
    monkeypatch.setattr(repository_module, "_ACTIVE_ENGINE_CACHE", None)
    monkeypatch.setattr(evaluator_module, "_ACTIVE_EVALUATOR_CACHE", None)

    first = repository_module.active_automation_engine()
    rule = first.conflicts.rules[0]
    assert first.conflicts.effective_tags(rule) == ["solo", "2girls"]

    _write_json(
        relationships,
        {"schema_version": 1, "relationships": [_constraint(second_tag="group", layer="user")]},
    )
    second = repository_module.active_automation_engine()
    rule = second.conflicts.rules[0]

    assert second is not first
    assert second.conflicts.effective_tags(rule) == ["solo", "group"]


def test_active_automation_engine_uses_exact_inline_hierarchy_invalidation(
    tmp_path,monkeypatch,
):
    import core.automation_repository as repository_module
    import core.paths as paths_module
    import core.relationship_evaluator as evaluator_module

    defaults=tmp_path/"defaults"; user=tmp_path/"user"
    _write_json(defaults/"automation_rules.json",{})
    _write_json(defaults/"conflicts.json",{"rules":[]})
    _write_json(defaults/"relationships.json",{"schema_version":1,"relationships":[]})
    monkeypatch.setattr(paths_module,"DEFAULTS_DIR",defaults)
    monkeypatch.setattr(paths_module,"USER_DATA_DIR",user)
    monkeypatch.setattr(paths_module,"RELATIONSHIPS_PATH",user/"relationships.json")
    monkeypatch.setattr(repository_module,"_ACTIVE_ENGINE_CACHE",None)
    monkeypatch.setattr(evaluator_module,"_ACTIVE_EVALUATOR_CACHE",None)

    tags=TagDatabase(user/"tags.json")
    broader=tags.add_known_tag("synthetic broader",category="objects")
    specific=tags.add_known_tag("synthetic specific",category="objects")
    specific.parent_id=broader.id
    tags._rebuild_lookup(); tags.save()

    first=repository_module.active_automation_engine(tags)
    tags.add_known_tag("unrelated saved tag",category="objects"); tags.save()
    assert repository_module.active_automation_engine(tags) is first

    specific.parent_id=None; tags._rebuild_lookup(); tags.save()
    assert repository_module.active_automation_engine(tags) is not first
