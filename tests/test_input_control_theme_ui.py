import pytest

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QSpinBox, QVBoxLayout, QWidget

from qt_app.confidence import STATUS_COLORS
from qt_app.theme import apply_theme


def has_arrow_color(control, expected):
    image = control.grab().toImage()
    scale = image.devicePixelRatio()
    return any(
        image.pixelColor(x, y) == expected
        for x in range(image.width() - round(21 * scale), image.width() - round(4 * scale))
        for y in range(round(3 * scale), image.height() - round(3 * scale))
    )


@pytest.mark.parametrize('theme,enabled_color,disabled_color', [
    ('light', '#20242a', '#6b7280'),
    ('dark', '#ffffff', '#aeb6c2'),
])
def test_rounded_inputs_keep_visible_working_arrows(qt_test_scope, theme, enabled_color, disabled_color):
    app = qt_test_scope.app
    original_palette = app.palette()
    original_style = app.styleSheet()
    original_contrast = app.property('collectigenHighContrast')
    original_colors = dict(STATUS_COLORS)
    window = QWidget()
    layout = QVBoxLayout(window)
    menu = QComboBox()
    menu.addItems(['First choice', 'Second choice'])
    spin = QSpinBox()
    spin.setValue(7)
    fraction = QDoubleSpinBox()
    fraction.setSingleStep(0.25)
    fraction.setValue(1.0)
    for control in (menu, spin, fraction):
        layout.addWidget(control)
    try:
        apply_theme(app, theme)
        qt_test_scope.show(window, size=(300, 180))
        assert all(has_arrow_color(control, QColor(enabled_color)) for control in (menu, spin, fraction))

        QTest.mouseClick(menu, Qt.LeftButton, pos=QPoint(menu.width() - 12, menu.height() // 2))
        assert menu.view().isVisible()
        QTest.keyClick(menu.view(), Qt.Key_Escape)
        assert not menu.view().isVisible()

        QTest.mouseClick(spin, Qt.LeftButton, pos=QPoint(spin.width() - 10, spin.height() // 4))
        assert spin.value() == 8
        QTest.keyClick(spin, Qt.Key_Down)
        assert spin.value() == 7

        fraction.setEnabled(False)
        assert has_arrow_color(fraction, QColor(disabled_color))
        QTest.mouseClick(fraction, Qt.LeftButton,
                         pos=QPoint(fraction.width() - 10, fraction.height() // 4))
        assert fraction.value() == 1.0
    finally:
        window.close()
        app.setPalette(original_palette)
        app.setStyleSheet(original_style)
        app.setProperty('collectigenHighContrast', original_contrast)
        STATUS_COLORS.clear()
        STATUS_COLORS.update(original_colors)
