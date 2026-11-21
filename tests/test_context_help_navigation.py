from PySide6.QtCore import Qt
from PySide6.QtTest import QTest


def test_help_topics_follow_rendered_headings_and_keep_content(qt_test_scope):
    from qt_app.components import ContextHelpDialog
    text="# Overview\n\nFirst paragraph.\n\n## **Recovery**\n\nSecond paragraph.\n\n```\n## Not a topic\n```"
    dialog=qt_test_scope.show(ContextHelpDialog("Synthetic",text))
    before=dialog.guide.toPlainText()
    assert [dialog.topics.itemText(i) for i in range(dialog.topics.count())]==["Overview","Recovery"]
    dialog.topics.setFocus()
    QTest.keyClick(dialog.topics,Qt.Key_End)
    assert dialog.guide.textCursor().block().text()=="Recovery"
    assert dialog.guide.toPlainText()==before


def test_help_literal_search_wraps_and_recovers_without_rewriting(qt_test_scope):
    from qt_app.components import ContextHelpDialog
    dialog=qt_test_scope.show(ContextHelpDialog("Synthetic","## Guide\n\nScope scope SCOPE. Literal [x]."))
    before=dialog.guide.toPlainText()
    dialog.find_text.setFocus()
    QTest.keyClicks(dialog.find_text,"scope")
    assert dialog.find_status.text()=="Match 1 of 3"
    QTest.keyClick(dialog.find_text,Qt.Key_Return)
    assert dialog.isVisible() and dialog.find_status.text()=="Match 2 of 3"
    QTest.mouseClick(dialog.find_previous,Qt.LeftButton)
    QTest.mouseClick(dialog.find_previous,Qt.LeftButton)
    assert dialog.find_status.text()=="Match 3 of 3"
    QTest.mouseClick(dialog.find_next,Qt.LeftButton)
    assert dialog.find_status.text()=="Match 1 of 3"
    dialog.find_text.selectAll(); QTest.keyClicks(dialog.find_text,"[x]")
    assert dialog.guide.textCursor().selectedText()=="[x]"
    dialog.find_text.selectAll(); QTest.keyClicks(dialog.find_text,"no-match")
    assert dialog.find_status.text()=="No matches in this guide."
    assert not dialog.find_next.isEnabled() and not dialog.find_previous.isEnabled()
    dialog.find_text.clear()
    assert dialog.find_status.isHidden()
    assert dialog.guide.toPlainText()==before


def test_short_help_does_not_offer_redundant_topic_picker(qt_test_scope):
    from qt_app.components import ContextHelpDialog
    dialog=qt_test_scope.show(ContextHelpDialog("Synthetic","One paragraph."))
    assert dialog.topics.isHidden()
    assert dialog.find_text.isVisible()
    assert not dialog.find_next.isEnabled()
