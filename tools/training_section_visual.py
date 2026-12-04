"""Synthetic 1080p evidence for the Training navigation and retained review."""

from __future__ import annotations

import argparse
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    from tools.test_evidence import build_test_evidence, claim_output_directory

    output = claim_output_directory(args.output)
    os.environ.update(
        QT_QPA_PLATFORM="offscreen",
        TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"),
    )

    import qt_visual_test as visual
    from PIL import Image
    from PySide6.QtCore import QObject, Signal
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication, QDialog, QLabel

    from core import (
        ImageRecord, LibraryImageIdentity, TagDatabase,
        TrainingCandidateSelectionService, TrainingGoal, TrainingPlanDraftStore,
    )
    from core.background_jobs import BackgroundJobManager
    from core.training_run_index import TrainingRunIndex
    from core.concept_groups import ConceptGroupStore
    from core.export_profile import export_profile_by_id
    from core.training_workspace import TrainingWorkspace
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from qt_app.training_candidate_plan_dialog import (
        TrainingCandidatePlanDialog, TrainingConfigurationDialog,
    )
    from qt_app.training_page import TrainingPage
    from qt_app.training_experiments_dialog import TrainingExperimentsDialog
    from qt_app.training_package_dialog import TrainingPackageResultDialog
    from version import VERSION

    visual.OUTPUT = output
    app = QApplication.instance() or QApplication([])
    for font in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + font) < 0:
            raise RuntimeError("Segoe UI is required for supported captures")
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)
    app.setFont(QFont("Segoe UI", 10))

    image = output / "synthetic-library" / "hero.png"
    image.parent.mkdir()
    Image.new("RGB", (1024, 1024), "black").save(image)
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["hero"]
    record.modified = True
    record.save_sidecar(force=True)

    concepts = ConceptGroupStore(output / "collections.json")
    hero = concepts.create(
        "Hero portraits", "A focused character concept collection.",
        expected_revision=concepts.snapshot()[1],
    )
    concepts.add_members(hero["id"], [{
        "library_id": "synthetic-library", "relative_path": "hero.png",
        "image_sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
    }], expected_revision=concepts.snapshot()[1])
    concepts.create("Landscape studies", "Environment references.",
                    expected_revision=concepts.snapshot()[1])

    plan = TrainingCandidateSelectionService(TagDatabase(output / "tags.json")).plan(
        (image,), TrainingGoal(
            "Teach the hero", kind="character", target_model_family="SDXL",
            target_model_version="1.0",
        ), export_profile_by_id("collectigen.sdxl.tags-only"),
        identities={image: LibraryImageIdentity("synthetic-library", "hero.png")},
        source_label="Synthetic Dataset collection",
    )
    plan = replace(plan, configuration=replace(
        plan.configuration, learning_rate=0.000000001, epochs=18,
        override_reason="Retain this exact synthetic review setting.",
    ))
    TrainingPlanDraftStore(output / "drafts.json").save_plan(plan, "Hero draft")
    catalog = TrainingWorkspace(
        concept_store_path=concepts.path, draft_store_path=output / "drafts.json",
    )

    class Controller(QObject):
        workspaceChanged = Signal()

        def __init__(self):
            super().__init__()
            self.reviews = ()

        def open_reviews(self):
            return self.reviews

        def show_review(self, dialog):
            if dialog in self.reviews:
                dialog.show()
                return True
            return False

        def history(self):
            pass

    controller = Controller()
    jobs = BackgroundJobManager()
    page = TrainingPage(jobs, catalog, controller)
    views = []

    def wait_for_load() -> None:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            app.processEvents()
            if page._task is None and page._loaded:
                return
            time.sleep(0.01)
        raise RuntimeError("Synthetic Training page did not settle")

    def capture(name: str) -> None:
        view = visual.capture(app, page, name, 1500, 900)
        if view["actual_size"][1] > 900:
            view["issues"].append(
                "The Training page expanded beyond the 900px shell-content target."
            )
        views.append(view)

    try:
        page.show()
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            page.refresh()
            wait_for_load()
            page.items.setCurrentItem(page.items.topLevelItem(0))
            capture(f"collections_populated_{theme}")
            page.items.setCurrentItem(page.items.topLevelItem(1))
            if page.open_button.text() != "Add Images in Dataset…":
                raise RuntimeError("Empty collection did not offer the Dataset image route")
            capture(f"collections_add_images_{theme}")
            page.items.setCurrentItem(page.items.topLevelItem(0))
            page.stages.setCurrentIndex(1)
            capture(f"run_stage_{theme}")
            experiments = TrainingExperimentsDialog(
                TrainingRunIndex(output / "empty-runs.json"), jobs,
                output / "experiment-drafts.json",
            )
            experiments.show()
            deadline = time.monotonic() + 8
            while not (experiments._task is None and experiments.empty_state.isVisible()
                    and experiments.prepare_button.isVisible()) and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(.01)
            if not experiments.empty_state.isVisible() or not experiments.prepare_button.isVisible():
                raise RuntimeError("Empty Experiments review did not expose Prepare Training")
            views.append(visual.capture(app, experiments, f"experiments_empty_{theme}", 1020, 800))
            experiments.close()
            page.stages.setCurrentIndex(2)
            capture(f"evaluate_stage_{theme}")
            page.stages.setCurrentIndex(0)

            page.kind.setCurrentIndex(1)
            wait_for_load()
            page.items.setCurrentItem(page.items.topLevelItem(0))
            capture(f"drafts_{theme}")

            page.search.setText("no matching training work")
            page.refresh()
            wait_for_load()
            capture(f"search_no_matches_{theme}")

            page.search.clear()
            page.kind.setCurrentIndex(0)
            wait_for_load()
            page.items.setCurrentItem(page.items.topLevelItem(0))

        # An absent canonical store is an empty collection, not an error.
        empty = TrainingWorkspace(
            concept_store_path=output / "empty-collections.json",
            draft_store_path=output / "drafts.json",
        )
        page.catalog = empty
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            page.refresh()
            wait_for_load()
            capture(f"collections_empty_{theme}")

        (output / "broken-collections.json").write_text("{broken", encoding="utf-8")
        page.catalog = TrainingWorkspace(
            concept_store_path=output / "broken-collections.json",
            draft_store_path=output / "drafts.json",
        )
        page.refresh()
        wait_for_load()
        capture("collections_error_light")

        page.catalog = catalog
        page.refresh()
        wait_for_load()
        review = QDialog(page)
        review.setWindowTitle("Training run: synthetic recovery review")
        review.status = QLabel("Stopped; recovery can be reviewed", review)
        controller.reviews = (review,)
        controller.workspaceChanged.emit()
        capture("run_review_list_light")

        # Reuse the real synthetic interrupted-publication fixture so the
        # recovery dialog displays current service text, not a copied message.
        sys.path.insert(0, str(ROOT / "tests"))
        from pytest import MonkeyPatch
        from test_training_package_reopen import _interrupted_package
        recovery_root = output / "recovery-fixture"
        recovery_root.mkdir()
        with MonkeyPatch.context() as patch:
            service, _, interrupted = _interrupted_package(recovery_root, patch)
        recovery = service.preview_recovery(interrupted.recovery_receipt)
        if recovery.status != "recovery_required":
            raise RuntimeError("Synthetic interrupted package did not reach recovery review")
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            page.set_planning(True, "Verifying the selected training package…")
            capture(f"package_verification_{theme}")
            page._training_cancellable = False
            page.set_planning(True, "Finishing the reviewed package recovery safely…")
            capture(f"package_recovery_busy_{theme}")
            result = TrainingPackageResultDialog(recovery)
            result.show()
            views.append(visual.capture(app, result, f"package_recovery_review_{theme}", 1000, 850))
            result.close()
            page._training_cancellable = True
            page.set_planning(False, "Choose an existing package, recovery receipt, collection or draft.")

        # Capture the actual candidate review embedded in the navigation page.
        canonical = TrainingCandidatePlanDialog(
            plan, draft_store=TrainingPlanDraftStore(output / "drafts.json"), jobs=jobs,
        )
        for theme in ("dark","light"):
            apply_theme(app,theme)
            canonical.show()
            canonical.tabs.setCurrentIndex(3)
            canonical.training_setup_scroll.verticalScrollBar().setValue(
                canonical.training_setup_scroll.verticalScrollBar().maximum()
            )
            views.append(visual.capture(app,canonical,f"modal_review_setup_end_{theme}",1080,900))
            canonical.hide()
        if not page.retain_review(canonical, lambda _result: None):
            raise RuntimeError("Canonical training review was not retained")
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            canonical.tabs.setCurrentIndex(0)
            capture(f"retained_review_candidates_{theme}")
            canonical.tabs.setCurrentIndex(3)
            setup_scroll=canonical.training_setup_scroll
            setup_scroll.verticalScrollBar().setValue(0)
            capture(f"retained_review_setup_{theme}")
            if setup_scroll.horizontalScrollBar().maximum() > 0:
                raise RuntimeError("Retained review needs horizontal page scrolling")
            setup_scroll.verticalScrollBar().setValue(
                setup_scroll.verticalScrollBar().maximum()
            )
            app.processEvents()
            if not all(button.isVisibleTo(page) for button in (
                canonical.package_button, canonical.save_draft_button,
                canonical.close_button, canonical.configure_button,
                canonical.summary, canonical.tabs.tabBar(),
            )):
                raise RuntimeError("Retained review bottom actions are not reachable")
            capture(f"retained_review_bottom_{theme}")
        settings = TrainingConfigurationDialog(plan)
        settings.tabs.setCurrentIndex(1)
        settings.show()
        views.append(visual.capture(app, settings, "exact_saved_settings_light", 900, 900))
        settings.close()
    finally:
        page.close()
        jobs.shutdown()
        app.processEvents()

    report = dict(
        build_test_evidence(ROOT, VERSION, Path(__file__)),
        scope="training-section-synthetic-1080p",
        source_provenance={
            "catalog": "Canonical synthetic stores under the isolated output directory",
            "review": "TrainingCandidateSelectionService from one generated synthetic image",
            "run_review": "Synthetic controller review list; no run was started",
        },
        views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review",
    )
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"], "views": len(views),
        "issues": {view["name"]: view["issues"] for view in views if view["issues"]},
    }))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
