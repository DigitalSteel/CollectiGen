"""Keyboard reading after Find; synthetic source readers, no live libraries."""
import pytest
from PySide6.QtCore import Qt,QUrl
from PySide6.QtGui import QTextDocument
from PySide6.QtTest import QTest
from core.learning_library import bundled_cohort
from qt_app.components import ContextHelpDialog
from qt_app.learning_library_dialog import LearningTopicReader,SafeTopicBrowser


@pytest.mark.parametrize('kind',['help','library'])
def test_keyboard_reading_after_late_find_is_read_only(qt_test_scope,kind):
    article=next(a for a in bundled_cohort().articles if a.topic.topic_id=='learning:gallery-duplicate-options')
    dialog=qt_test_scope.show(ContextHelpDialog('Synthetic',article.topic.body) if kind=='help' else LearningTopicReader(article,()))
    browser=dialog.guide;before=browser.toPlainText()
    # Force a scrolling viewport independently of the offscreen system font.
    browser.setMaximumHeight(120);QTest.qWait(30)
    dialog.find_text.setFocus();QTest.keyClicks(dialog.find_text,'A refused action')
    QTest.keyClick(dialog.find_text,Qt.Key_Return);QTest.qWait(30)
    assert browser.verticalScrollBar().value()>0
    dialog.find_text.clear();browser.setFocus();QTest.qWait(20)
    QTest.keyClick(browser,Qt.Key_Home,Qt.ControlModifier)
    assert browser.textCursor().position()==0
    assert 0<=browser.cursorRect().top()<browser.viewport().height()
    QTest.keyClick(browser,Qt.Key_Right,Qt.ShiftModifier)
    assert browser.textCursor().hasSelection()
    assert browser.textCursor().selectionStart()==0
    QTest.keyClicks(browser,'cannot edit');QTest.keyClick(browser,Qt.Key_Delete)
    assert browser.toPlainText()==before and browser.isReadOnly()
    assert not browser.textInteractionFlags() & Qt.TextEditable
    QTest.keyClick(browser,Qt.Key_End,Qt.ControlModifier)
    assert browser.textCursor().atEnd()
    end=browser.verticalScrollBar().value();QTest.keyClick(browser,Qt.Key_PageUp)
    assert browser.verticalScrollBar().value()<end
    QTest.keyClick(browser,Qt.Key_PageDown)
    assert browser.toPlainText()==before
    dialog.topics.setFocus();QTest.keyClick(dialog.topics,Qt.Key_End);QTest.keyClick(dialog.topics,Qt.Key_Home)
    assert browser.textCursor().block().blockFormat().headingLevel()>0
    assert not browser.openExternalLinks()
    dialog.close()


def test_keyboard_flag_preserves_safe_resource_and_link_guards(qt_test_scope):
    browser=SafeTopicBrowser()
    try:
        assert browser.textInteractionFlags() & Qt.TextSelectableByKeyboard
        assert browser.isReadOnly() and not browser.openLinks() and not browser.openExternalLinks()
        assert browser.loadResource(QTextDocument.ImageResource,QUrl('https://invalid.example/no-fetch')).isEmpty()
        assert browser.loadResource(QTextDocument.ImageResource,QUrl('file:///synthetic-no-read')).isEmpty()
    finally:
        browser.deleteLater()
