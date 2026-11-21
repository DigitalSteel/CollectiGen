from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from core.preparation_policy_impact import PreparationPolicyImpactService
from core.preparation_workflow import PreparationOptions


class _PreferredPreview:
    def __init__(self, statuses: dict[Path, object]) -> None:
        self.statuses = statuses
        self.calls: list[tuple[Path, ...]] = []
        self.apply_called = False
        self.recover_called = False

    def preview(self, paths, *, should_cancel):
        paths = tuple(paths)
        self.calls.append(paths)
        item = self.statuses[paths[0]]
        return SimpleNamespace(items=(item,), cancelled=False)

    def apply(self, *_args, **_kwargs):
        self.apply_called = True
        raise AssertionError("Impact preview must never apply changes")

    def recover_interrupted(self):
        self.recover_called = True
        raise AssertionError("Impact preview must not recover or journal work")


def _item(status: str, detail: str = "detail"):
    return SimpleNamespace(status=status, detail=detail, error="")


def test_impact_freezes_deduplicated_scope_and_maps_current_description_partitions():
    paths = tuple(Path(name) for name in ("empty.png", "upgrade.png", "current.png", "review.png", "bad.png"))
    preferred = _PreferredPreview({
        paths[0]: _item("fill_empty"),
        paths[1]: _item("upgrade_prior"),
        paths[2]: _item("already_preferred"),
        paths[3]: _item("needs_review"),
        paths[4]: _item("failed", "captioner identity is unavailable"),
    })
    availability_calls = []
    impact = PreparationPolicyImpactService(
        preferred, availability=lambda path: availability_calls.append(path) or "",
    ).preview(
        (paths[0], paths[1], paths[0], paths[2], paths[3], paths[4]),
        PreparationOptions(
            suggest_sdxl_tags=True, suggest_plain_language=True,
            confirm_safe_tags=True, prepare_preferred_descriptions=True,
            minimum_tag_votes=2, count_external_evidence_vote=True,
        ),
    )

    assert impact.images == paths
    assert [item.status for item in impact.items] == [
        "eligible", "eligible", "unchanged", "review", "unavailable",
    ]
    assert impact.count("eligible") == 2
    assert availability_calls == list(paths)
    assert preferred.calls == [(path,) for path in paths]
    assert not preferred.apply_called and not preferred.recover_called
    assert any("future generated Tags remain unknown" in step for step in impact.steps)
    assert any("at least 2 independent vote(s)" in step for step in impact.steps)
    assert any("raw source/AI evidence are retained" in step for step in impact.steps)


def test_disabled_description_step_does_not_check_availability_or_read_preferred_data():
    paths = (Path("one.png"), Path("two.png"))
    preferred = _PreferredPreview({})
    availability_calls = []
    impact = PreparationPolicyImpactService(
        preferred,
        availability=lambda path: availability_calls.append(path) or (_ for _ in ()).throw(
            AssertionError("Availability must not run when Description assessment is disabled")
        ),
    ).preview(
        paths,
        PreparationOptions(
            read_external_evidence=False, suggest_sdxl_tags=False,
            suggest_plain_language=False, confirm_safe_tags=False,
            prepare_preferred_descriptions=False,
        ),
    )

    assert not impact.cancelled
    assert [item.status for item in impact.items] == ["not_assessed", "not_assessed"]
    assert not availability_calls and not preferred.calls
    assert impact.steps[0] == "No preparation steps are selected."


def test_unavailable_callback_holds_item_without_calling_preferred_preview():
    path = Path("offline.png")
    preferred = _PreferredPreview({})
    impact = PreparationPolicyImpactService(
        preferred, availability=lambda _path: "Image storage is unavailable.",
    ).preview((path,), PreparationOptions(prepare_preferred_descriptions=True))

    assert len(impact.items) == 1
    assert impact.items[0].status == "unavailable"
    assert impact.items[0].detail == "Image storage is unavailable."
    assert not preferred.calls


def test_cancellation_discards_partial_outcomes_instead_of_publishing_successes():
    paths = (Path("first.png"), Path("second.png"))
    state = {"cancel": False}

    class _CancellingPreferred(_PreferredPreview):
        def preview(self, paths, *, should_cancel):
            result = super().preview(paths, should_cancel=should_cancel)
            state["cancel"] = True
            return result

    preferred = _CancellingPreferred({paths[0]: _item("fill_empty")})
    impact = PreparationPolicyImpactService(preferred).preview(
        paths, PreparationOptions(prepare_preferred_descriptions=True),
        should_cancel=lambda: state["cancel"],
    )

    assert impact.cancelled
    assert impact.items == ()
    assert impact.images == paths
    assert preferred.calls == [(paths[0],)]


def test_description_assessment_refuses_a_source_that_changes_during_preview(tmp_path):
    path = tmp_path / "changing.png"
    path.write_bytes(b"before")

    class _DriftingPreferred(_PreferredPreview):
        def preview(self, paths, *, should_cancel):
            result = super().preview(paths, should_cancel=should_cancel)
            path.write_bytes(b"changed source bytes")
            return result

    preferred = _DriftingPreferred({path: _item("fill_empty")})
    impact = PreparationPolicyImpactService(preferred).preview(
        (path,), PreparationOptions(prepare_preferred_descriptions=True),
    )

    assert impact.items[0].status == "unavailable"
    assert "changed while its impact was being checked" in impact.items[0].detail
    assert impact.count("eligible") == 0


def test_twenty_thousand_not_assessed_items_stay_aggregate_only_and_do_not_read():
    paths = tuple(Path(f"image-{index:05d}.png") for index in range(20_000))
    preferred = _PreferredPreview({})
    progress=[]
    impact = PreparationPolicyImpactService(
        preferred, availability=lambda _path: (_ for _ in ()).throw(
            AssertionError("No Description read is allowed")
        ),
    ).preview(
        paths,
        PreparationOptions(
            read_external_evidence=True, suggest_sdxl_tags=True,
            suggest_plain_language=True, confirm_safe_tags=False,
            prepare_preferred_descriptions=False,
        ),
        progress=lambda current,total,name:progress.append((current,total)),
    )

    assert len(impact.images) == len(impact.items) == 20_000
    assert impact.count("not_assessed") == 20_000
    assert not preferred.calls
    assert max(len(item.detail) for item in impact.items) < 160
    assert "20,000 not_assessed" in impact.summary()
    assert len(progress)<=315
    assert progress[-1]==(20_000,20_000)


def test_steps_keep_tag_confirmation_conditional_and_explain_force_or_reuse():
    no_tags = PreparationPolicyImpactService().preview(
        (), PreparationOptions(
            suggest_sdxl_tags=False, suggest_plain_language=True,
            confirm_safe_tags=True, force_all_ai=True,
        ),
    )
    assert not any("Confirm only safe current AI Tags" in step for step in no_tags.steps)
    assert "Force all AI scans." in no_tags.steps

    reused = PreparationPolicyImpactService().preview(
        (), PreparationOptions(
            suggest_sdxl_tags=True, suggest_plain_language=False,
            confirm_safe_tags=True, minimum_tag_votes=3,
            count_external_evidence_vote=False, skip_ai_value=12, skip_ai_unit="hours",
        ),
    )
    assert any("at least 3 independent vote(s)" in step for step in reused.steps)
    assert any("TXT/Metadata alone cannot confirm" in step for step in reused.steps)
    assert "Reuse matching AI evidence up to 12 hours." in reused.steps
