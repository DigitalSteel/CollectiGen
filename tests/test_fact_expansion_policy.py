from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

from core import (
    AppSettings,
    DeterministicFactExpansionPolicy,
    EventBus,
    RelatedTagSuggestion,
    TagDatabase,
)
from core.consumer_policies import ConsumerPolicyDecision,ConsumerPolicyTraceStep


def _suggestion(
    *,
    kinds=("base",),
    blocked="",
    owner_kind="image",
):
    decisions=tuple(
        ConsumerPolicyDecision(
            consumer="image_identification",
            mode="opt_in_fact_expansion",
            record_id=f"policy:{kind}",
            selector_type="relationship_kind",
            selector_id=kind,
            layer="default",
            explanation="Reviewed test policy.",
            trace=(ConsumerPolicyTraceStep(
                "relationship-kind default","relationship_kind",kind,
                "selected","Reviewed test policy.",f"policy:{kind}",
                "opt_in_fact_expansion",
            ),),
        )
        for kind in kinds
    )
    return RelatedTagSuggestion(
        tag_id="tag:base",
        display="shirt",
        supporting_tag_id="tag:blue-shirt",
        supporting_display="blue shirt",
        path_ids=("tag:blue-shirt","tag:base"),
        path_displays=("blue shirt","shirt"),
        relation_kinds=tuple(kinds),
        blocked_reason=blocked,
        owner_kind=owner_kind,
        policy_decisions=decisions,
    )


def test_fact_expansion_policy_is_opt_in_bounded_and_relationship_specific():
    suggestion=_suggestion()
    assert not DeterministicFactExpansionPolicy().evaluate(suggestion).allowed

    direct=DeterministicFactExpansionPolicy(
        enabled=True,
        relationship_kinds=("base",),
        max_depth=1,
    )
    assert direct.display_name == "Reviewed relationship expansion v3"
    assert direct.evaluate(suggestion).allowed
    assert not direct.evaluate(_suggestion(kinds=("implies",))).allowed
    assert not direct.evaluate(_suggestion(kinds=("category_base",))).allowed
    assert not DeterministicFactExpansionPolicy(
        enabled=True,
        relationship_kinds=("attribute",),
    ).evaluate(_suggestion(kinds=("attribute",))).allowed
    assert not direct.evaluate(_suggestion(kinds=("base","base"))).allowed
    assert not direct.evaluate(
        _suggestion(blocked="Confirmed absent on this image")
    ).allowed
    assert not direct.evaluate(_suggestion(owner_kind="unknown")).allowed

    transitive=DeterministicFactExpansionPolicy(
        enabled=True,
        relationship_kinds=("base",),
        max_depth=99,
    )
    assert transitive.max_depth==3
    assert transitive.evaluate(_suggestion(kinds=("base","base"))).allowed


def test_fact_expansion_settings_round_trip_and_ignore_unknown_relationships(tmp_path):
    path=tmp_path/"settings.json"
    settings=AppSettings(
        fact_expansion_enabled=True,
        fact_expansion_relationships=[
            "implies", "attribute", "category_base", "not-a-relationship", "base",
        ],
        fact_expansion_max_depth=2,
    )
    settings.save(path)
    restored=AppSettings.load(path)
    assert restored.fact_expansion_enabled
    assert restored.fact_expansion_relationships==["base","implies"]
    assert restored.fact_expansion_max_depth==2


def test_automation_fact_expansion_controls_save_the_shared_policy(
    monkeypatch,tmp_path
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.automation_page as automation_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(automation_module,"USER_DATA_DIR",tmp_path/"user")
    settings=AppSettings()
    settings.save=Mock()
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("example",category="image")
    knowledge.save()
    state=SimpleNamespace(
        knowledge=knowledge,
        dataset=SimpleNamespace(images=[]),
        events=EventBus(),
        settings=settings,
    )
    page=automation_module.AutomationPage(state)
    page.show(); app.processEvents()
    try:
        assert page.tabs.indexOf(page.fact_expansion_tab)>=0
        assert not page.fact_expansion_enabled.isChecked()
        assert "Off by default" in page.fact_expansion_status.text()
        assert ("attribute",) not in page.fact_expansion_relationship_checks

        settings.save.reset_mock()
        page.fact_expansion_enabled.setChecked(True)
        app.processEvents()
        assert settings.fact_expansion_enabled
        assert settings.save.called
        assert "Exact additions are always previewed" in page.fact_expansion_status.text()

        page.fact_expansion_depth.setValue(2)
        app.processEvents()
        assert settings.fact_expansion_max_depth==2
    finally:
        page.close(); app.processEvents()
