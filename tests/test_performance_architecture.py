from __future__ import annotations

import re
from pathlib import Path


ROOT=Path(__file__).resolve().parents[1]
QT_POOL_START=re.compile(
    r"\.pool\.start\(|QThreadPool\.globalInstance\(\)\.start|"
    r"globalInstance\(\)\)\.start",
)

# Exact audited Qt delivery-adapter baseline. New call sites must use the shared
# coordinator or receive an explicit, reviewed bounded-adapter entry here.
APPROVED_QT_ADAPTER_START_COUNTS={
    "ai_run_dialog.py":1,
    "automation_page.py":13,
    "category_workspace.py":3,
    "character_reference_dialog.py":1,
    "conflict_review_dialog.py":1,
    "dataset_page.py":19,
    "dependency_dialog.py":2,
    # Pair thumbnails and reviewed-distinct previews use generation guards,
    # selected/paged scopes and the existing bounded Qt pools.
    "duplicate_finder_dialog.py":4,
    "external_evidence_import_dialog.py":1,
    "gallery.py":2,
    "guided_review_dialog.py":1,
    "image_identity_correction_widget.py":4,
    "image_tag_batch_dialog.py":3,
    "image_tag_removal_dialog.py":3,
    # BUG-208: one cancellable Ingest editor-context/preview request uses the
    # existing bounded Qt pool, matching Dataset's foreground editor adapter.
    "ingest_page.py":7,
    # BUG-208: the new workspace refresh uses the shared coordinator in the
    # app; one bounded Qt fallback supports hosts without an AppState manager.
    # Two additional sequential adapters perform the admitted verified Tag
    # save and its failure-only authority reload. One pending save per page,
    # immutable requests, close guards and the existing pool bound apply.
    # Identity impact delivery and automatic record setup add two guarded
    # adapters; they retain snapshot/close guards and the shared pool bound.
    "knowledge_page.py":9,
    "onboarding_dialog.py":1,
    "pages.py":8,
    "preferred_caption_preparation_dialog.py":3,
    "problems_dialog.py":1,
    "recycle_bin_dialog.py":1,
    # The tenth bounded adapter is the non-cancellable, close-guarded image
    # decision write added for BUG-187; the shared coordinator still owns the
    # longer reusable/indexed Review work.
    # Related-name preflight and the consolidated verified Apply adapter add
    # one net call site, sharing the page's single active-operation guard.
    "review_page.py":11,
    "system_knowledge_maintenance_widget.py":2,
    "training_caption_projection_widget.py":1,
}


def test_page_level_worker_adapter_baseline_cannot_grow_silently():
    actual={}
    for path in (ROOT/"qt_app").glob("*.py"):
        count=len(QT_POOL_START.findall(path.read_text(encoding="utf-8")))
        if count:
            actual[path.name]=count

    assert actual==APPROVED_QT_ADAPTER_START_COUNTS


def test_raw_threads_and_executors_stay_in_explicit_core_infrastructure():
    patterns=("threading.Thread(","ThreadPoolExecutor(","ProcessPoolExecutor(")
    actual=set()
    for directory in (ROOT/"core",ROOT/"qt_app"):
        for path in directory.glob("*.py"):
            source=path.read_text(encoding="utf-8")
            if any(pattern in source for pattern in patterns):
                actual.add(path.relative_to(ROOT).as_posix())

    assert actual=={
        "core/ai_evaluation.py",
        # Detached resident resources are released off the UI thread; per-key
        # release events block reuse until the bounded resource cleanup ends.
        "core/ai_runtime_residency.py",
        "core/background_jobs.py",
        "core/duplicate_finder.py",
        "core/metadata_sync.py",
        # Contained read-only hashing: four workers, eight pending tasks.
        "core/training_file_inventory.py",
        # One bounded opaque-output reader per admitted owned process.
        "core/training_process.py",
    }


def test_top_level_navigation_handler_has_no_direct_io_or_decode_calls():
    source=(ROOT/"qt_app"/"main_window.py").read_text(encoding="utf-8")
    start=source.index("    def change_page(")
    end=source.index("\n    def ",start+8)
    handler=source[start:end]

    for forbidden in (
        ".exists(",".is_file(",".read_",".write_","open(","sqlite",
        "subprocess","QImage(","Image.open(",
    ):
        assert forbidden not in handler
