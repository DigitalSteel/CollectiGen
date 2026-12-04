from dataclasses import replace
from pathlib import Path

from core.export_profile import ExportProfile
from core.training_candidate_selection import TrainingCandidate, TrainingCandidatePlan, TrainingGoal
from core.training_configuration import TrainingConfiguration, package_caption
from core.training_caption_review import (
    DECISION_PAGE_SIZE, TEXT_PAGE_SIZE, decision_page, decision_text, review_caption, text_page,
)


def _plan():
    candidate = TrainingCandidate(
        Path("synthetic.png"), "library:synthetic", {}, None, "include", "training", "Explicit selection",
        caption="青い帽子, café, blue striped shirt\nA person waves.",
        knowledge_fingerprint="confirmed-source",
        projection_decisions=(
            {"source_value": "shirt", "source": "Character 1", "owner_scope": "character:1",
             "action": "omitted", "output": "blue striped shirt", "reason": "Named most-specific projection",
             "relationship_path": ["blue striped shirt", "shirt"]},
            {"source_value": "shirt", "source": "Character 2", "owner_scope": "character:2",
             "action": "emitted", "output": "shirt", "reason": "Separate owner"},
        ),
    )
    return TrainingCandidatePlan(
        TrainingGoal("This character across varied outfits", kind="character"), "Synthetic", "scope",
        ExportProfile(), (candidate,), configuration=TrainingConfiguration(
            caption_prefix_policy="trigger_and_class", trigger_term="test_subject", class_term="person",
        ),
    )


def test_caption_review_uses_exact_package_renderer_without_changing_plan():
    plan = _plan()
    before = plan.to_manifest_dict()
    candidate = plan.candidates[0]
    review = review_caption(plan, candidate)
    assert review.caption == package_caption(candidate.caption, plan.configuration)
    assert review.caption.startswith("test_subject, person, 青い帽子, café")
    assert "unavailable" in review.token_status
    assert "225" in review.token_status
    assert "not findings" in review.context
    assert "character:1" in decision_text(candidate.projection_decisions[0])
    assert "blue striped shirt → shirt" in decision_text(candidate.projection_decisions[0])
    assert "character:2" in decision_text(candidate.projection_decisions[1])
    assert plan.to_manifest_dict() == before


def test_goal_profile_and_unknown_target_context_do_not_infer_quality():
    plan = _plan()
    original = review_caption(plan, plan.candidates[0])
    other = replace(plan, goal=replace(plan.goal, kind="style", text="Watercolor style"),
                    profile=replace(plan.profile, name="Research profile", target_model_family="Anima",
                                    target_model_version="unverified", token_budget=512),
                    configuration=None)
    changed = review_caption(other, other.candidates[0])
    assert original.question != changed.question
    assert "Anima" in changed.context and "unverified" in changed.context
    assert "512" in changed.token_status and "unavailable" in changed.token_status
    assert changed.caption == plan.candidates[0].caption
    assert "trained-model evaluation" in changed.context


def test_unicode_text_paging_reconstructs_exact_long_values():
    value = ("青い帽子 café 👩🏽‍🎨 e\u0301\n" * 4_000) + "final"
    count = text_page(value).pages
    parts = [text_page(value, page) for page in range(count)]
    assert "".join(part.text for part in parts) == value
    assert max(len(part.text) for part in parts) <= TEXT_PAGE_SIZE
    assert text_page(value, -1).page == 0
    assert text_page(value, 10**9).page == count - 1
    assert text_page("").text == ""


def test_twenty_thousand_decisions_are_sliced_without_inventory_iteration():
    plan = _plan()
    class SliceOnly:
        def __len__(self): return 20_000
        def __iter__(self): raise AssertionError("Must not scan the fact inventory")
        def __getitem__(self, key):
            assert isinstance(key, slice)
            assert key.stop - key.start <= DECISION_PAGE_SIZE
            return tuple({"source_value": str(index)} for index in range(key.start, min(key.stop, len(self))))
    candidate = replace(plan.candidates[0], projection_decisions=SliceOnly())
    rows, page, pages, total = decision_page(candidate, 399)
    assert (len(rows), page, pages, total) == (50, 399, 400, 20_000)
    assert rows[-1]["source_value"] == "19999"


def test_missing_trace_remains_unknown_and_unrecognized_treatments_remain_exact():
    candidate = replace(_plan().candidates[0], projection_decisions=())
    assert decision_page(candidate) == ((), 0, 1, 0)
    value = decision_text({"action": "future-treatment", "source_value": "not inferred"})
    assert "future-treatment" in value and "(not recorded)" in value
    assert "leaves every recorded fact unchanged" in value


def test_caption_hashes_distinguish_verified_mismatch_and_package_prefix():
    import hashlib
    plan = _plan()
    candidate = plan.candidates[0]
    digest = hashlib.sha256(candidate.caption.encode("utf-8")).hexdigest()
    verified = review_caption(plan, replace(candidate, caption_sha256=digest))
    assert "matches the displayed canonical text" in verified.context
    assert f"Current canonical caption SHA-256: {digest}" in verified.context
    package_hash = hashlib.sha256(verified.caption.encode("utf-8")).hexdigest()
    assert package_hash != digest
    assert f"Displayed package-caption SHA-256: {package_hash}" in verified.context
    assert "MISMATCH" in review_caption(plan, replace(candidate, caption_sha256="0" * 64)).context
    assert "Scope fingerprint: scope" in verified.context
    assert "only processed candidates" in review_caption(replace(plan, cancelled=True), candidate).context
