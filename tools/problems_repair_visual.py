"""Isolated synthetic Problems repair and clicked-image Animate menu review."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace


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
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter, QPixmap
    from PySide6.QtWidgets import QApplication
    from qt_app.problems_dialog import ProblemsDialog
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from version import VERSION

    visual.OUTPUT = output
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)
    for font in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + font) < 0:
            raise RuntimeError("Segoe UI is required for supported Problems captures")
    font = QFont("Segoe UI", 10)
    app.setFont(font)

    def glyph_digest(character: str) -> str:
        canvas = QImage(64, 64, QImage.Format_ARGB32)
        canvas.fill(QColor("white"))
        painter = QPainter(canvas)
        painter.setPen(QColor("black"))
        painter.setFont(QFont("Segoe UI", 34))
        painter.drawText(canvas.rect(), Qt.AlignCenter, character)
        painter.end()
        return hashlib.sha256(bytes(canvas.bits())).hexdigest()

    if "Segoe UI" not in QFontDatabase.families() or glyph_digest("A") == glyph_digest("□"):
        raise RuntimeError("Segoe UI ordinary Latin glyphs did not render distinctly")

    fixture = output / "Problems"
    fixture.mkdir()
    image = fixture / "synthetic-repair-source.png"
    pixels = QPixmap(640, 480)
    pixels.fill(QColor("#537286"))
    if not pixels.save(str(image)):
        raise RuntimeError("Could not create the synthetic Problems image")
    original_bytes = image.read_bytes()
    history = SimpleNamespace(
        operation_id="synthetic-problems-move",
        reason="Moved here for human review",
        files=[{"from": str(output / "former" / image.name), "to": str(image)}],
    )
    settings = SimpleNamespace(
        problems_directory=str(fixture), working_directory=str(output / "working"),
        gallery_page_size=24, gallery_card_width=168, gallery_hidden_ratings=(),
        gallery_content_level="explicit", gallery_blur_unknown=True,
        organization_profile="default",
    )
    state = SimpleNamespace(
        settings=settings,
        moves=SimpleNamespace(record_for_path=lambda path: history if Path(path) == image else None),
        knowledge=object(),
    )
    dialog = ProblemsDialog(state)
    dialog.show()
    deadline = time.monotonic() + 10
    while (dialog._scan_task is not None or str(image) not in dialog.gallery.cards) and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    if str(image) not in dialog.gallery.cards:
        raise RuntimeError("The synthetic Problems image did not enter the gallery")
    dialog.select_path(str(image))
    views = []
    menu_views = []
    for theme in ("light", "dark"):
        apply_theme(app, theme, False)
        for width, height in ((1180, 760), (1500, 900)):
            view = visual.capture(app, dialog, f"problems_repair_{width}x{height}_{theme}", width, height)
            if not dialog.repair_button.isVisible() or not dialog.repair_button.isEnabled():
                view["issues"].append("The Repair in Generate action is not visible and ready.")
            if not dialog.restore_button.isVisible() or not dialog.restore_button.isEnabled():
                view["issues"].append("The exact Location History action is not visible and ready.")
            views.append(view)

        card = dialog.gallery.cards[str(image)]
        menu, _actions = card._build_context_menu()
        menu.adjustSize()
        menu.show()
        app.processEvents()
        entries = [(action.text(), action.isEnabled()) for action in menu.actions()]
        for label in ("Remix This Image…", "Animate This Image…"):
            if (label, True) not in entries:
                raise RuntimeError(f"The exact clicked-image menu action is missing or disabled: {label}")
        menu_path = output / f"problems_image_menu_{theme}.png"
        if not menu.grab().save(str(menu_path)):
            raise RuntimeError("Could not capture the Problems image menu")
        menu_views.append({
            "name": f"problems_image_menu_{theme}", "file": str(menu_path),
            "size": [menu.width(), menu.height()], "actions": entries,
            "issues": ["Menu exceeds 900px supported content height."] if menu.height() > 900 else [],
        })
        menu.close()

    dialog.close()
    app.processEvents()
    if image.read_bytes() != original_bytes:
        raise RuntimeError("Visual inspection changed the synthetic Problems source")
    report = dict(
        build_test_evidence(ROOT, VERSION, Path(__file__)),
        source_fixture="synthetic Qt pixmap and synthetic move history inside claimed output",
        font={"family": "Segoe UI", "point_size": 10, "ordinary_A_distinct": True},
        views=views, menu_views=menu_views,
        status="passed" if not any(item["issues"] for item in (*views, *menu_views)) else "needs_layout_review",
    )
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"], "views": len(views), "menus": len(menu_views),
        "issues": {item["name"]: item["issues"] for item in (*views, *menu_views) if item["issues"]},
        "output": str(output),
    }))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
