from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QIcon, QPalette


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _has_ink(icon, mode=QIcon.Normal):
    image = icon.pixmap(QSize(24, 24), mode).toImage()
    return any(image.pixelColor(x, y).alpha() > 0 for x in range(24) for y in range(24))


def test_command_icons_render_in_normal_and_disabled_modes(monkeypatch):
    _app(monkeypatch)
    from qt_app.command_icons import COMMAND_ICON_NAMES, command_icon

    for name in COMMAND_ICON_NAMES:
        icon = command_icon(name)
        assert not icon.isNull()
        assert _has_ink(icon)
        assert _has_ink(icon, QIcon.Disabled)


def test_command_icons_follow_disabled_palette_and_unknown_labels_fallback(monkeypatch):
    from qt_app.command_icons import command_icon, icon_for_label

    app = _app(monkeypatch)
    original = QPalette(app.palette())
    palette = QPalette(original)
    disabled = QColor("#8855aa")
    palette.setColor(QPalette.Disabled, QPalette.Text, disabled)
    app.setPalette(palette)
    try:
        image = command_icon("save").pixmap(QSize(24, 24), QIcon.Disabled).toImage()
        assert any(
            image.pixelColor(x, y) == disabled
            for x in range(24) for y in range(24)
            if image.pixelColor(x, y).alpha() > 0
        )
        assert _has_ink(command_icon("unknown"))
        assert _has_ink(icon_for_label("Unexpected command"))
        assert _has_ink(icon_for_label("Save Changes"))
    finally:
        app.setPalette(original)


def _same_rendered_icon(left: QIcon, right: QIcon) -> bool:
    left_image = left.pixmap(QSize(24, 24), QIcon.Normal).toImage()
    right_image = right.pixmap(QSize(24, 24), QIcon.Normal).toImage()
    return all(
        left_image.pixelColor(x, y) == right_image.pixelColor(x, y)
        for x in range(24)
        for y in range(24)
    )


def test_label_icons_use_explicit_command_glyphs_before_generic_terms(monkeypatch):
    _app(monkeypatch)
    from qt_app.command_icons import command_icon, icon_for_label

    expected = {
        "Find Duplicate Images…": "search",
        "Audit Folder Organization…": "review",
        "Open Problems Folder…": "organize",
        "Concept Groups…": "library",
        "Knowledge Library": "library",
        "Libraries": "library",
        "Show Summary": "view",
        "Resolution Policy…": "settings",
        "Recheck Now": "refresh",
        "About CollectiGen": "help",
        "What's New": "history",
        "New Category…": "add",
        "More Commands": "more",
        "Unexpected command": "more",
    }

    for label, expected_name in expected.items():
        assert _same_rendered_icon(
            icon_for_label(label), command_icon(expected_name)
        ), label
