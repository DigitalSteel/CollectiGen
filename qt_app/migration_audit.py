from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


NATIVE = "native"
PARTIAL = "partial"
FALLBACK = "fallback"
PLANNED = "planned"
RETIRED = "retired"


# User-facing legacy entry points must remain accounted for until their Qt
# replacement is native or the workflow is explicitly retired. Helper modules,
# migrations, and visual-test harnesses are intentionally not listed here.
LEGACY_UI_ENTRY_POINTS: tuple[str, ...] = (
    "main","ingest_workspace","cleanup_workspace","review_queue",
    "knowledge_encyclopedia","knowledge_editor","build_merge_rule",
    "knowledge_health","character_reference","storage_settings",
    "dependency_manager","ai_settings","general_settings","knowledge_pack_tool",
    "guided_wizard","import_sidecars","automation_workspace","review_merges",
    "scan_image_questions","scan_review_tasks",
)


@dataclass(frozen=True)
class MigrationFeature:
    area: str
    name: str
    status: str
    qt_module: str = ""
    legacy_module: str = ""
    note: str = ""


# This is the migration contract. Add a row when a user-visible workflow is
# introduced; update its status only when the replacement is actually usable.
FEATURES: tuple[MigrationFeature, ...] = (
    MigrationFeature("Application", "Dashboard and library restore", NATIVE, "qt_app.pages"),
    MigrationFeature("Application", "Background library refresh and cache", NATIVE, "qt_app.workers"),
    MigrationFeature("Application", "Themes and window-state restore", NATIVE, "qt_app.theme"),
    MigrationFeature("Application", "Qt launcher and dependency recovery", NATIVE, "qt_main", "main", "The primary Windows launcher prefers the bundled runtime, bootstraps or repairs core Qt/image dependencies when needed, and starts the complete unified Qt application."),
    MigrationFeature("Ingest", "Browse incoming images", NATIVE, "qt_app.ingest_page", "ingest_workspace"),
    MigrationFeature("Ingest", "Inspect TXT, JSON, and Metadata", NATIVE, "qt_app.ingest_page", "ingest_workspace"),
    MigrationFeature("Ingest", "Confirm found SDXL Tags and Plain Language Descriptions", NATIVE, "qt_app.ingest_page", "ingest_workspace"),
    MigrationFeature("Ingest", "Universal image-data and tag-rooted Character editing", NATIVE, "qt_app.ingest_page", "ingest_workspace"),
    MigrationFeature("Ingest", "AI SDXL Tag and Plain Language Description analysis", NATIVE, "qt_app.ingest_page", "ingest_workspace"),
    MigrationFeature("Ingest", "Rule-routed move to library", NATIVE, "qt_app.ingest_page", "ingest_workspace"),
    MigrationFeature("Ingest", "Batch prepare, analyze, review, and organize", NATIVE, "qt_app.ingest_page", "ingest_workspace"),
    MigrationFeature("Ingest", "Route incoming images to Problems", NATIVE, "qt_app.ingest_page", "ingest_workspace"),
    MigrationFeature("Dataset", "Gallery, filters, paging, and inspector", NATIVE, "qt_app.dataset_page", "cleanup_workspace"),
    MigrationFeature("Dataset", "Edit SDXL Tags and Plain Language Descriptions", NATIVE, "qt_app.dataset_page", "cleanup_workspace"),
    MigrationFeature("Dataset", "Verify an existing SDXL Tag in batches", NATIVE, "qt_app.dataset_page", "cleanup_workspace"),
    MigrationFeature("Dataset", "Find and add a missing SDXL Tag in batches", NATIVE, "qt_app.dataset_page", "cleanup_workspace"),
    MigrationFeature("Review", "Review known SDXL Tag conflicts", NATIVE, "qt_app.conflict_review_dialog", "cleanup_workspace", "Dataset and inspector entry points hand exact scope to Review Center; stale-guarded exception, defer, reopen, and multi-image undo decisions use the canonical conflict-review service, while factual correction opens the universal editor."),
    MigrationFeature("Dataset", "Remember and manage image-specific SDXL Tag exceptions", NATIVE, "qt_app.dataset_page", "cleanup_workspace", "Qt can selectively forget rejected SDXL Tags, valid conflicts, and hidden missing SDXL Tag search results."),
    MigrationFeature("Dataset", "Compare/import Metadata sources", NATIVE, "qt_app.image_data_editor", "cleanup_workspace"),
    MigrationFeature("Dataset", "AI analysis of existing images", NATIVE, "qt_app.dataset_page", "cleanup_workspace", "Single-image and selected multi-image analysis use dependency recovery, background progress, and the universal review queue."),
    MigrationFeature("Dataset", "Folder audit and reorganization", NATIVE, "qt_app.dataset_page", "cleanup_workspace", "Qt provides background folder audits, issue-colored shared cards, per-image details, reorganization, and move undo."),
    MigrationFeature("Dataset", "Move to Problems and restore/reorganize", NATIVE, "qt_app.problems_dialog", "cleanup_workspace"),
    MigrationFeature("Dataset", "Indexed Image Knowledge review filters", NATIVE, "qt_app.dataset_page", "cleanup_workspace", "Qt reuses cached card and inspector state for Image Knowledge complete, Needs fact review, Image Knowledge incomplete, and Images with Problems filters; the retired full-library attention rescan is not exposed or retained."),
    MigrationFeature("Dataset", "Training caption and issue preview", NATIVE, "qt_app.dataset_page", "cleanup_workspace", "The Dataset inspector shows the exact generated training text and detailed readiness, folder, and conflict issues."),
    MigrationFeature("Dataset", "Pending image questions", NATIVE, "qt_app.review_page", "cleanup_workspace", "Review Center maintains applicable questions automatically from saved authority, offers an explicit Recheck Questions recovery action, preserves resolved decisions, and handles visual-style classification."),
    MigrationFeature("Review", "Knowledge review queue", NATIVE, "qt_app.review_page", "review_queue"),
    MigrationFeature("Review", "Related SDXL Tags family confirmation", NATIVE, "qt_app.review_page", "review_queue"),
    MigrationFeature("Review", "High-confidence bulk confirmation", NATIVE, "qt_app.review_page", "review_queue"),
    MigrationFeature("Review", "Completed history and reopen", NATIVE, "qt_app.review_page", "review_queue"),
    MigrationFeature("Review", "Example-image references", NATIVE, "qt_app.review_page", "review_queue", "Review Center uses the shared asynchronous reference gallery for visible examples."),
    MigrationFeature("Review", "Automatic and explicit question refresh", NATIVE, "qt_app.review_page", "scan_image_questions", "Saved Image Knowledge and reviewed-rule changes refresh applicable questions automatically; Recheck Questions repeats that saved-authority path without rereading TXT or Metadata."),
    MigrationFeature("Legacy", "Merge-rule cleanup question scan", RETIRED, legacy_module="scan_review_tasks", note="Training-projection rules no longer create Image Knowledge cleanup questions. Rules & Automation owns current rule review and export applies the chosen projection."),
    MigrationFeature("Review", "Resolve historical merge-rule cleanup", NATIVE, "qt_app.review_page", "review_merges", "Review Center keeps already-saved legacy suggestions reviewable without creating new cleanup questions; current projection rules remain in Rules & Automation."),
    MigrationFeature("Knowledge", "Knowledge encyclopedia", NATIVE, "qt_app.knowledge_page", "knowledge_encyclopedia"),
    MigrationFeature("Knowledge", "SDXL Tags and categories editor", NATIVE, "qt_app.knowledge_page", "knowledge_editor"),
    MigrationFeature("Automation", "Operational merge and ignore rule editor", NATIVE, "qt_app.automation_page", "build_merge_rule", "Rules & Automation is the sole operational editor; Tag Details retains semantic relationships and Automation retains diagnostic-conflict inspection."),
    MigrationFeature("Knowledge", "System Knowledge maintenance", NATIVE, "qt_app.system_knowledge_maintenance_widget", "knowledge_health", "Tag Encyclopedia owns non-mutating maintenance scans, previewed backed-up safe fixes, editable review views, and exact return context; legacy Automation routes redirect without starting work."),
    MigrationFeature("Knowledge", "Characters, series, outfits, and references", NATIVE, "qt_app.character_reference_dialog", "character_reference", "Qt edits reusable identity collections and searches library references by character, series, outfit, style relationship, style source, SDXL Tags, Plain Language Descriptions, folders, and filenames."),
    MigrationFeature("Setup", "Theme selection", NATIVE, "qt_app.pages"),
    MigrationFeature("Setup", "Folder organization profile", NATIVE, "qt_app.pages"),
    MigrationFeature("Setup", "Storage locations", NATIVE, "qt_app.pages", "storage_settings"),
    MigrationFeature("Setup", "Resumable first-run guided setup", NATIVE, "qt_app.onboarding_dialog", note="Qt configures the existing Setup services through a restart-safe checklist; it does not restore the retired dataset-scanning or bulk-move wizard."),
    MigrationFeature("Setup", "Dependencies and model installation", NATIVE, "qt_app.dependency_dialog", "dependency_manager", "Qt inventories core and optional components, repairs missing packages and ExifTool after confirmation, downloads optional AI models on request, imports or exports verified offline model packs, stages model replacement with restart recovery, and reopens focused setup when a requested task is missing a capability."),
    MigrationFeature("Setup", "AI model settings", NATIVE, "qt_app.pages", "ai_settings", "Qt provides SDXL Tag thresholds, explicit local caption-model selection, model storage, and adapter-specific Plain Language generation controls."),
    MigrationFeature("Setup", "General preferences and tooltips", NATIVE, "qt_app.pages", "general_settings", "Qt provides startup, gallery, subfolder, recovery, theme, accessibility, and immediately applied tooltip preferences."),
    MigrationFeature("Setup", "Knowledge-pack import/export", NATIVE, "qt_app.pages", "knowledge_pack_tool"),
    MigrationFeature("Setup", "Logs and explicit Metadata refresh", NATIVE, "qt_app.pages", "main"),
    MigrationFeature("Legacy", "Standalone TXT sidecar importer", RETIRED, legacy_module="import_sidecars", note="Superseded by Ingest source inspection."),
    MigrationFeature("Legacy", "Guided dataset wizard", RETIRED, legacy_module="guided_wizard", note="Its dataset-scanning and bulk-move behavior remains retired. Native first-run guidance configures existing Setup services only."),
    MigrationFeature("Legacy", "Bulk move from Ingest directly to Working", RETIRED, legacy_module="storage_settings", note="Superseded by reviewed organization and batch move in Qt Ingest."),
    MigrationFeature("Automation", "Reusable caption rules and bounded effect preview", NATIVE, "qt_app.training_caption_projection_widget", "automation_workspace", "Rules & Automation edits preserved and current reusable rules. Dataset owns the explicit frozen-scope diagnostic and hands that scope to one aggregate, recoverable separate-folder profile export; obsolete per-rule selection and apply controls are not retained."),
)


def counts(features: Iterable[MigrationFeature] = FEATURES) -> dict[str, int]:
    result = {status: 0 for status in (NATIVE, PARTIAL, FALLBACK, PLANNED, RETIRED)}
    for feature in features:
        result[feature.status] = result.get(feature.status, 0) + 1
    return result


def completion_percent(features: Iterable[MigrationFeature] = FEATURES) -> int:
    active = [feature for feature in features if feature.status != RETIRED]
    if not active:
        return 100
    score = sum(1.0 if item.status == NATIVE else 0.5 if item.status == PARTIAL else 0.0 for item in active)
    return round(score / len(active) * 100)


def is_complete(features: Iterable[MigrationFeature] = FEATURES) -> bool:
    """Return whether every non-retired workflow is fully native."""
    return all(feature.status in {NATIVE, RETIRED} for feature in features)


def _module_exists(root: Path, module: str) -> bool:
    path = root.joinpath(*module.split("."))
    return path.with_suffix(".py").is_file() or (path / "__init__.py").is_file()


def validate(app_root: str | Path) -> list[str]:
    """Return migration-contract problems without importing GUI modules."""
    root = Path(app_root)
    problems: list[str] = []
    valid_statuses = {NATIVE, PARTIAL, FALLBACK, PLANNED, RETIRED}
    seen: set[tuple[str, str]] = set()
    referenced_legacy = {feature.legacy_module for feature in FEATURES if feature.legacy_module}
    for module in LEGACY_UI_ENTRY_POINTS:
        if module not in referenced_legacy:
            problems.append(f"Legacy UI entry point has no migration disposition: {module}")
    for feature in FEATURES:
        key = (feature.area.casefold(), feature.name.casefold())
        if key in seen:
            problems.append(f"Duplicate migration entry: {feature.area} / {feature.name}")
        seen.add(key)
        if feature.status not in valid_statuses:
            problems.append(f"Unknown migration status for {feature.name}: {feature.status}")
        if feature.status in {NATIVE, PARTIAL} and not feature.qt_module:
            problems.append(f"Qt module not recorded for {feature.name}")
        if feature.status in {PARTIAL, FALLBACK, PLANNED} and not feature.note:
            problems.append(f"Incomplete migration entry has no next-step note: {feature.name}")
        if feature.qt_module and not _module_exists(root, feature.qt_module):
            problems.append(f"Missing Qt module for {feature.name}: {feature.qt_module}")
        if feature.legacy_module and feature.status in {PARTIAL,FALLBACK,PLANNED}:
            module_path = root / (feature.legacy_module.replace(".", "/") + ".py")
            package_path = root / feature.legacy_module.replace(".", "/") / "__init__.py"
            if not module_path.exists() and not package_path.exists():
                problems.append(f"Missing fallback module for {feature.name}: {feature.legacy_module}")
    return problems


def report_text() -> str:
    summary = counts()
    lines = [
        f"Qt migration: {completion_percent()}% native/partial coverage",
        f"Complete: {'yes' if is_complete() else 'no'}",
        f"Native {summary[NATIVE]} | Partial {summary[PARTIAL]} | "
        f"Fallback {summary[FALLBACK]} | Planned {summary[PLANNED]} | Retired {summary[RETIRED]}",
    ]
    for area in dict.fromkeys(feature.area for feature in FEATURES):
        lines.append(f"\n{area}")
        for feature in (item for item in FEATURES if item.area == area):
            lines.append(f"  [{feature.status.upper():8}] {feature.name}")
    return "\n".join(lines)
