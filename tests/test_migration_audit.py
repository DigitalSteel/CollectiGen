from pathlib import Path

from qt_app import migration_audit


ROOT=Path(__file__).resolve().parents[1]


def test_review_scan_entries_record_automatic_refresh_and_cleanup_retirement():
    by_legacy={
        feature.legacy_module:feature
        for feature in migration_audit.FEATURES
        if feature.legacy_module
    }

    questions=by_legacy["scan_image_questions"]
    assert questions.status==migration_audit.NATIVE
    assert "Recheck Questions" in questions.note
    assert "automatically" in questions.note

    cleanup=by_legacy["scan_review_tasks"]
    assert cleanup.status==migration_audit.RETIRED
    assert "no longer create Image Knowledge cleanup questions" in cleanup.note
    assert migration_audit.validate(ROOT)==[]
