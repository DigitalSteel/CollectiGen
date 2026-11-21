from __future__ import annotations

import pytest


@pytest.fixture
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_wrapped_help_escapes_text_and_wraps_unbroken_paths(app):
    from PySide6.QtGui import QTextDocument
    from qt_app.tooltips import wrapped_tooltip
    text = 'Meaning: <unreviewed> & ordinary text\n' + 'x' * 200
    document = QTextDocument()
    document.setHtml(wrapped_tooltip(text))
    document.setTextWidth(420)
    assert document.toPlainText().replace('\u200b', '').strip() == text
    assert document.size().width() <= 440


def test_unhandled_layout_events_propagate_without_qobject_conversion(app):
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QResizeEvent
    from PySide6.QtWidgets import QWidget,QVBoxLayout,QLabel
    from qt_app.tooltips import _TooltipPolicy
    owner=QWidget();layout=QVBoxLayout(owner);label=QLabel("Layout target")
    layout.addWidget(label)
    item=layout.itemAt(0)
    event=QResizeEvent(QSize(300,100),QSize(200,100))
    policy=_TooltipPolicy()
    assert policy.eventFilter(item,event) is False
    assert policy.eventFilter(label,event) is False
    owner.close()


@pytest.mark.parametrize('position', [(30, 30), (700, 500)])
def test_long_help_uses_hover_position_and_preserves_original(app, monkeypatch, position):
    from PySide6.QtCore import QEvent, QPoint
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QLabel, QToolTip
    from qt_app.tooltips import _TooltipPolicy
    label = QLabel('Hover target')
    text = 'Complete Image Knowledge. Human review is not recorded. ' * 8
    label.setToolTip(text)
    label.setToolTipDuration(5000)
    calls = []
    monkeypatch.setattr(QToolTip, 'showText', lambda *args: calls.append(args))
    point = QPoint(*position)
    event = QHelpEvent(QEvent.ToolTip, QPoint(5, 5), point)
    assert _TooltipPolicy().eventFilter(label, event)
    assert calls[0][0] == point
    assert calls[0][2] is label
    assert calls[0][3] == label.rect()
    assert calls[0][4] == 5000
    assert label.toolTip() == text


def test_short_rich_and_disabled_help_keep_native_policy(app, monkeypatch):
    from PySide6.QtCore import QEvent, QPoint
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QLabel, QToolTip
    from qt_app.tooltips import _TooltipPolicy
    label = QLabel()
    policy = _TooltipPolicy()
    event = QHelpEvent(QEvent.ToolTip, QPoint(), QPoint())
    calls = []
    monkeypatch.setattr(QToolTip, 'showText', lambda *args: calls.append(args))
    for text in ('Save changes', '<p>Existing rich help</p>', ''):
        label.setToolTip(text)
        assert not policy.eventFilter(label, event)
    policy.enabled = False
    assert policy.eventFilter(label, event)
    assert not calls


@pytest.mark.parametrize("text", ["Meaning & Usage: " + "A visible synthetic feature. " * 12, "x" * 200])
def test_real_tooltip_is_compact_and_on_screen(app, text):
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QLabel, QToolTip
    from qt_app.tooltips import wrapped_tooltip
    target = QLabel('Synthetic tooltip target')
    target.resize(200, 50)
    target.show()
    try:
        screen = target.screen().availableGeometry()
        anchor = screen.bottomRight() - QPoint(30, 30)
        QToolTip.showText(anchor, wrapped_tooltip(text), target)
        app.processEvents()
        popup = next(widget for widget in app.topLevelWidgets() if widget.objectName() == 'qtooltip_label')
        assert popup.width() <= 440
        assert popup.height() < 350
        assert screen.contains(popup.geometry())
    finally:
        QToolTip.hideText()
        target.close()


@pytest.mark.parametrize('enabled', [True, False])
def test_main_window_applies_saved_tooltip_preference(app, monkeypatch, enabled):
    monkeypatch.setenv('TAG_MANAGER_UI_TEST', '1')
    from core import AppSettings
    from qt_app.main_window import TagManagerWindow
    import qt_app.tooltips as tooltips
    window = TagManagerWindow(settings=AppSettings(show_tooltips=enabled))
    try:
        assert tooltips._policy is not None
        assert tooltips._policy.enabled is enabled
    finally:
        window.close()
        tooltips.apply_tooltip_policy(app, True)


@pytest.mark.parametrize('reviewed', [False, True])
def test_gallery_cached_complete_status_is_image_specific(app, tmp_path, reviewed):
    from qt_app.gallery import ImageCard
    suffix = ('Human review is recorded.' if reviewed else
              'Human review is not recorded; destination policy warnings and privacy confirmations remain separate.')
    card = ImageCard(tmp_path / 'synthetic.png')
    try:
        card.set_visual_status('green', 'Image Knowledge completeness is 100/100; no blocking issue was found. ' + suffix)
        assert card.toolTip() == 'Image Knowledge complete.'
        card.set_active_selected(True)
        card.set_ai_scan_history('2026-09-01T12:00:00+00:00')
        assert card.toolTip() == 'Image Knowledge complete.'
        assert 'Human review' not in card.accessibleName()
        assert 'SDXL Tags:' in card.knowledge_badge.toolTip()
        card.set_safety_review('suspected', 'This image has a flagged finding.')
        assert 'This image has a flagged finding.' in card.toolTip()
    finally:
        card.close()


@pytest.mark.parametrize('detail, expected', [
    ('Image Knowledge completeness is 92/100. AI findings still need a review decision.', 'AI findings still need a review decision.'),
    ('Conflicting Tags: synthetic long hair / short hair.', 'Conflicting Tags: synthetic long hair / short hair.'),
    ('Image data could not be read: synthetic access error', 'Image data could not be read: synthetic access error'),
    ('A specific warning with score 70/100. Human review is recorded.', 'A specific warning with score 70/100. Human review is recorded.'),
])
def test_status_cleanup_preserves_specific_findings(detail, expected):
    from core.image_workflow_state import concise_image_status_detail
    assert concise_image_status_detail(detail) == expected
