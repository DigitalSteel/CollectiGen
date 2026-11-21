"""Synthetic detached companion workflow captures; never reads real proof/hosts."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def synthetic_service(root):
    from core.swarm_companion_installation import FILES, PackageError, QualificationEvidence, SwarmCompanionInstallation
    from core.swarm_configuration_backup import SwarmConfigurationBackup

    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    artifacts = root / "synthetic-artifacts"
    artifacts.mkdir()
    paths = {name: artifacts / name for name in FILES}
    for index, path in enumerate(paths.values()):
        path.write_bytes(b"synthetic companion artifact " + bytes([index]))
    record = root / "synthetic-enrollment.json"
    record.write_text(json.dumps({"schema_version": 1, "endpoint": "http://127.0.0.1:7801",
        "server_id": "synthetic-server", "adopted_at": "synthetic",
        "install_root": str(root / "synthetic-host")}), encoding="utf-8")
    manager = SimpleNamespace(record_path=record)
    archive = SwarmConfigurationBackup(manager)

    class SyntheticVerifier:
        def verify(self, files):
            hashes = tuple((f.role, f.sha256) for f in files)
            return QualificationEvidence(hashes, "a" * 64, "b" * 64,
                qualified_artifact_hashes=tuple(row for row in hashes if row[0] != FILES[2]),
                reviewed_support_hashes=(hashes[2],))

    service = SwarmCompanionInstallation(record, verifier=SyntheticVerifier(), receipt_lookup=archive.companion_receipt)
    service._archive = archive  # synthetic-only fixture; production uses fixed pinned factory

    class SyntheticCandidate:
        available = True

        def preview_qualified(self, destination, **kwargs):
            if not self.available:
                raise PackageError("The reviewed developer companion candidate is unavailable. Reopen an existing package or retry when the exact reviewed files are available.")
            return service.preview(paths, destination, **kwargs)

        def materialize(self, *args, **kwargs):
            return service.materialize(*args, **kwargs)

        def verify(self, *args, **kwargs):
            return service.verify(*args, **kwargs)

        def preview_recovery(self, *args, **kwargs):
            return service.preview_recovery(*args, **kwargs)

    return SyntheticCandidate(), manager, archive


def wait_idle(app, window):
    import time
    deadline = time.monotonic() + 15
    while window._task is not None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    app.processEvents()
    if window._task is not None:
        window.cancel_operation()
        raise RuntimeError("Synthetic companion operation did not finish within its bound.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    from tools.test_evidence import build_test_evidence, claim_output_directory
    output = claim_output_directory(args.output)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["TAG_MANAGER_UI_TEST"] = "1"
    os.environ["TAG_MANAGER_UI_TEST_USER_DATA_DIR"] = str(output / "profile")
    os.environ["TAG_MANAGER_UI_TEST_CACHE_DIR"] = str(output / "cache")
    import qt_visual_test as visual
    visual.OUTPUT = output
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core.swarm_companion_installation import FILES, SwarmCompanionInstallation
    from qt_app.swarm_companion_package_dialog import SwarmCompanionPackageDialog
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    from core.swarm_runtime import SwarmSnapshot
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from version import VERSION

    app = QApplication([])
    for font in (Path("C:/Windows/Fonts/segoeui.ttf"), Path("C:/Windows/Fonts/segoeuib.ttf")):
        if QFontDatabase.addApplicationFont(str(font)) < 0:
            raise RuntimeError(f"Could not register required Segoe UI font: {font}")
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(APP_STYLESHEET)
    views = []
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        service, manager, _archive = synthetic_service(output / theme)
        manager.snapshot = lambda: SwarmSnapshot("not_configured", "Not configured", "Synthetic disconnected connection.", False)
        entry = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=manager)
        entry.show()
        views.append(visual.capture(app, entry, f"companion_setup_entry_{theme}", 1420, 820))
        entry.close()
        window = SwarmCompanionPackageDialog(manager, configured=True, service=service)
        window.show()
        target = output / theme / "detached-package"
        window.destination.setText(str(target))
        service.available = False
        window.preview_button.click(); wait_idle(app, window)
        views.append(visual.capture(app, window, f"companion_unavailable_{theme}", 1120, 820))
        service.available = True
        window.preview_button.click(); wait_idle(app, window)
        assert window.create_button.isEnabled()
        views.append(visual.capture(app, window, f"companion_preview_{theme}", 1120, 820))
        window.create_button.click(); wait_idle(app, window)
        assert "created and verified" in window.status.text()
        views.append(visual.capture(app, window, f"companion_created_{theme}", 1120, 820))
        (target / FILES[0]).write_bytes(b"changed synthetic file")
        (target / "user-note.txt").write_bytes(b"synthetic unknown file")
        window.recovery_button.click(); wait_idle(app, window)
        views.append(visual.capture(app, window, f"companion_changed_unknown_{theme}", 1120, 820))
        window.service = SwarmCompanionInstallation()
        window.recovery_button.click(); wait_idle(app, window)
        views.append(visual.capture(app, window, f"companion_ownership_unavailable_{theme}", 1120, 820))
        window.close()
        app.processEvents()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="detached-companion-package",
                  views=views, status="passed" if not any(v["issues"] for v in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views),
                      "issues": {v["name"]: v["issues"] for v in views if v["issues"]}}, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
