"""Synthetic exact identity-correction history and interrupted-save evidence."""
from pathlib import Path
import argparse
import json
import os
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from tools.test_evidence import claim_output_directory, build_test_evidence
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QFont, QFontDatabase
    from core import AppSettings, DatasetManager, EventBus, ImageRecord, TagDatabase
    from core.history_configuration import HistoryConfigurationService, stage_binding, source_signature
    from core.history_workflow import HistoryCaptureOperation
    from qt_app.theme import apply_theme
    import qt_app.image_identity_correction_widget as module
    import qt_visual_test as visual
    from version import VERSION
    visual.OUTPUT = output
    app = QApplication.instance() or QApplication([])
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name) < 0:
            raise RuntimeError("Segoe UI unavailable")
    app.setFont(QFont("Segoe UI", 10)); app.setStyle("Fusion")
    source = output / "Synthetic images"; source.mkdir()
    settings = AppSettings(ingest_directory=str(source))
    settings_path = output / "settings.json"; settings.save(settings_path)
    private = output / "Private history"
    binding = stage_binding(settings, {}, "ingest", private, private / "history", private_local=True)
    settings.update_history_storage(binding, expected={}, expected_sources=source_signature(settings), path=settings_path)
    configuration = HistoryConfigurationService(settings, settings_path=settings_path)
    knowledge = TagDatabase(output / "tags.json")
    canonical = knowledge.add_known_tag("bright blue eyes", category="appearance_body")
    canonical.aliases = ["azure eyes"]
    knowledge.merged_tag_ids["retired_eyes"] = canonical.id
    knowledge.removed_tag_ids.add("retired_eyes")
    knowledge._rebuild_lookup(); knowledge.save()
    views = []
    for name in ("complete", "interrupted", "older_unavailable"):
        image = source / (name + ".png"); image.write_bytes(b"Synthetic identity without pixels")
        record = ImageRecord(image)
        record.annotation.sdxl_tags = ["azure eyes"]
        record.annotation.tag_identities = {"azure eyes":"retired_eyes"}
        record.save_sidecar(force=True)
        dataset = DatasetManager(knowledge=knowledge)
        dataset.inventory(source); dataset.analyze()
        state = SimpleNamespace(settings=settings,history_configuration=configuration,knowledge=knowledge,
            dataset=dataset,events=EventBus(),begin_long_operation=lambda *a:(True,""),
            update_long_operation=lambda *a,**kw:None,finish_long_operation=lambda *a:None,
            request_long_operation_cancel=lambda *a:True)
        class ImmediatePool:
            def start(self, task): task.run()
        with patch.object(module,"USER_DATA_DIR",output/"profile"), patch.object(module.QThreadPool,"globalInstance",return_value=ImmediatePool()):
            page = module.ImageIdentityCorrectionWidget(state)
        try:
            page.resize(1740,900); page.show()
            page.open_scope({"origin":"dataset","stable_ids":(canonical.id,)})
            if name == "older_unavailable":
                page.downstream_updates.record_identity_recovery(True)
                page._render_matching_preview()
            else:
                operation = HistoryCaptureOperation(configuration,[image],operation_kind="image_identity_correction")
                context = operation.context_for(image)
                page._history_apply_paths = (image,)
                service = page._matching_service()
                preview = service.preview([image])
                if name == "interrupted":
                    with patch.object(context.store,"commit",side_effect=OSError("Synthetic history completion failure")):
                        result = service.apply(preview,history_operation=operation)
                    assert result.history_interrupted
                else:
                    result = service.apply(preview,history_operation=operation)
                    assert result.changed == 1
                page._matching_apply_ready(result)
                visual.settle(app)
            for theme in ("light", "dark"):
                apply_theme(app,theme)
                views.append(visual.capture(app,page,f"identity_history_{name}_{theme}",1740,900))
        finally:
            page.request_background_shutdown();page.close();app.processEvents()
    report = dict(build_test_evidence(ROOT,VERSION,Path(__file__)),views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":report["status"],"views":len(views)}))
    return 0 if report["status"]=="passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
