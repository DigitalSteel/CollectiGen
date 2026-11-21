from types import SimpleNamespace

from core import DownstreamUpdateStore,classify_system_knowledge_change


def _preview(
    *statuses,target_ids=("tag_blue",),source_names=("old blue",),
    image_count=120,cancelled=False,
):
    items=[]
    for value in statuses:
        status,warnings=(value if isinstance(value,tuple) else (value,()))
        items.append(SimpleNamespace(status=status,warnings=warnings))
    return SimpleNamespace(
        items=items,target_ids=target_ids,source_names=source_names,
        image_count=image_count,candidate_count=len(items)+2,
        cancelled=cancelled,
    )


def test_typed_classification_separates_blocks_refreshes_and_optional_jobs(
    tmp_path,
):
    impact=SimpleNamespace(
        affected_tag_ids=("tag-blue",),
        changed_categories=("appearance",),affected_images=3,
        captions_may_be_stale=True,metadata_may_be_stale=True,
        organization_affected=True,
    )
    classification=classify_system_knowledge_change(
        "tag_membership",label="Saved SDXL Tag category change",
        source_names=("old blue",),matching_images=True,
        cached_matching_image_count=2,impact=impact,
    )

    assert classification.classification_kinds==(
        "automatic_refresh","matching_images","derived_outputs",
    )
    assert classification.pending_targets==(
        "matching_images","captions","metadata","organization",
    )
    summary=classification.completion_summary()
    assert "Current: confirmed Image Knowledge, source images" in summary
    assert "Refreshes automatically" in summary
    assert "Update Matching Images" in summary
    assert "Update Captions" in summary
    assert "Update Metadata" in summary
    assert "Review Organization" in summary

    store=DownstreamUpdateStore(tmp_path/"downstream_updates.json")
    assert store.record_classification(classification)==classification
    assert store.load().stable_ids==("tag-blue",)
    assert store.load().source_names==("old blue",)
    projection=store.load_projection()
    assert projection.affected_tag_ids==("tag-blue",)
    assert projection.changed_category_ids==("appearance",)
    assert projection.cached_affected_image_count==3
    assert projection.pending_targets==("captions","metadata","organization")


def test_blocking_classification_is_path_free_and_starts_no_job(tmp_path):
    path=tmp_path/"downstream_updates.json"
    classification=classify_system_knowledge_change(
        "tag_removal",affected_tag_ids=("tag-blue",),
        blocking_issues=(
            "The stable identity is still used by confirmed image facts",
            "The requested name has more than one live owner",
        ),automatic_refreshes=(),
    )

    assert classification.classification_kinds==("blocking",)
    assert not classification.pending_targets
    assert "Blocked for review" in classification.completion_summary()
    assert "No optional image or file update is pending" in (
        classification.completion_summary()
    )
    store=DownstreamUpdateStore(path)
    store.record_classification(classification)
    assert not path.exists()


def test_identity_cleanup_notice_persists_only_scope_and_aggregate_counts(tmp_path):
    path=tmp_path/"downstream_updates.json"
    store=DownstreamUpdateStore(path)

    pending=store.record_identity_change(
        stable_ids=("tag_blue",),source_names=("old blue",),
        label='Update "old blue" to "blue"',cached_possible_count=4,
    )

    assert pending.active and pending.audit_state=="needs_audit"
    assert pending.cached_possible_count==4
    assert DownstreamUpdateStore(path).load()==pending
    payload=path.read_text(encoding="utf-8")
    assert "image.png" not in payload and "old blue" in payload
    assert pending.handoff_scope()["origin"]=="dashboard"


def test_completed_identity_audit_updates_reduces_and_verifies_notice(tmp_path):
    store=DownstreamUpdateStore(tmp_path/"downstream_updates.json")
    store.record_identity_change(
        stable_ids=("tag_blue",),source_names=("old blue",),
        label="Rename old blue",cached_possible_count=5,
    )

    audited=store.record_identity_audit(_preview(
        "will_change",("will_change",("also unresolved",)),
        "unresolved","read_only",
    ))

    assert audited.active and audited.audit_state=="audited"
    assert audited.library_image_count==120
    assert audited.candidate_count==6
    assert audited.remaining_count==4
    assert audited.safe_count==2
    assert audited.held_count==2
    assert audited.overlapping_warning_count==1

    applied=store.record_identity_apply(
        2,stable_ids=("tag_blue",),source_names=("old blue",),
    )
    assert applied.active and applied.audit_state=="verification_needed"
    assert applied.remaining_count==2 and applied.safe_count==0

    cleared=store.record_identity_audit(_preview())
    assert not cleared.active
    assert not store.load().active


def test_notice_ignores_partial_or_cancelled_audit_and_unscoped_audit_can_publish(tmp_path):
    store=DownstreamUpdateStore(tmp_path/"downstream_updates.json")
    pending=store.record_identity_change(
        stable_ids=("tag_blue","tag_red"),
        source_names=("old blue","old red"),label="Two renames",
    )

    assert store.record_identity_audit(_preview(
        "will_change",target_ids=("tag_blue",),source_names=("old blue",),
    ))==pending
    assert store.record_identity_audit(_preview(
        "will_change",target_ids=(),source_names=(),cancelled=True,
    ))==pending

    store.clear()
    published=store.record_identity_audit(_preview(
        "unresolved",target_ids=(),source_names=(),
    ))
    assert published.active and published.remaining_count==1
    assert published.stable_ids==() and published.source_names==()


def test_invalid_cached_notice_is_safely_treated_as_rebuildable(tmp_path):
    path=tmp_path/"downstream_updates.json"
    path.write_text("not json",encoding="utf-8")
    assert not DownstreamUpdateStore(path).load().active


def test_completed_cleanup_retains_path_free_recovery_after_restart(tmp_path):
    path=tmp_path/"downstream_updates.json"
    store=DownstreamUpdateStore(path)
    store.record_identity_change(stable_ids=("tag_blue",),source_names=("old blue",))
    store.record_identity_recovery(True)
    store.record_identity_audit(_preview())
    restored=DownstreamUpdateStore(path)
    notice=restored.load()
    assert not notice.active and notice.recovery_available
    assert notice.stable_ids==("tag_blue",)
    assert "image_path" not in path.read_text(encoding="utf-8")
    # Restoring after cleanup has cleared must make the saved scope reviewable.
    restored.require_identity_recheck()
    restored.record_identity_recovery(False)
    assert restored.load().active
    assert not restored.load().recovery_available
    assert restored.load().audit_state=="verification_needed"


def test_projection_updates_coexist_with_identity_and_complete_by_revision(tmp_path):
    path=tmp_path/"downstream_updates.json"
    store=DownstreamUpdateStore(path)
    projection=store.record_projection_change(
        affected_tag_ids=("tag_blue","tag_red"),
        changed_category_ids=("appearance",),
        label="Saved caption-order change",cached_affected_image_count=4,
    )
    token=projection.updated_at
    store.record_identity_change(
        stable_ids=("tag_blue",),source_names=("old blue",),
        label="Rename old blue",cached_possible_count=1,
    )

    assert store.load().active
    assert store.load_projection()==projection
    payload=path.read_text(encoding="utf-8")
    assert '"schema_version": 2' in payload
    assert "image.png" not in payload

    captions_done=store.complete_projection_target(
        "captions",expected_updated_at=token,
    )
    assert not captions_done.captions_pending
    assert captions_done.metadata_pending and captions_done.active

    stale=store.complete_projection_target(
        "metadata",expected_updated_at=token,
    )
    assert stale==captions_done
    completed=store.complete_projection_target(
        "metadata",expected_updated_at=captions_done.updated_at,
    )
    assert not completed.active
    assert store.load().active


def test_new_projection_scope_invalidates_cached_union_count(tmp_path):
    store=DownstreamUpdateStore(tmp_path/"downstream_updates.json")
    store.record_projection_change(
        affected_tag_ids=("tag_blue",),cached_affected_image_count=3,
    )
    merged=store.record_projection_change(
        affected_tag_ids=("tag_red",),cached_affected_image_count=5,
        captions=False,metadata=True,
    )

    assert merged.affected_tag_ids==("tag_blue","tag_red")
    assert merged.cached_affected_image_count is None
    assert merged.pending_targets==("captions","metadata")


def test_new_pending_update_does_not_inherit_completed_recovery_scope(tmp_path):
    store=DownstreamUpdateStore(tmp_path/"downstream_updates.json")
    store.record_identity_change(stable_ids=("old",),source_names=("old name",))
    store.record_identity_recovery(True)
    store.clear()
    notice=store.record_identity_change(stable_ids=("new",),source_names=("new name",))
    assert notice.active and notice.recovery_available
    assert notice.stable_ids==("new",)
    assert notice.source_names==("new name",)
