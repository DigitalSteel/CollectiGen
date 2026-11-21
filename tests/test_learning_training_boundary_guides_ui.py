"""Changed Training source limits through stock Help/Library; no Training execution."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QVBoxLayout

from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_setup_export_review_ui import read
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.mark.parametrize('context',['training-validation','training-anima','training-retained-review'])
@pytest.mark.parametrize('theme',['light','dark'])
def test_changed_source_limit_is_visible_in_exact_offline_guide(qt_test_scope,library,context,theme,guided_source_font):
    from qt_app.components import ContextHelpButton
    from qt_app.help_content import section_help
    from qt_app.theme import apply_theme
    d=QDialog();layout=QVBoxLayout(d)
    d.help_button=ContextHelpButton('Training source guidance',section_help(context),d,
        learning_context=context,focus_scope=d)
    layout.addWidget(d.help_button);apply_theme(qt_test_scope.app,theme);qt_test_scope.show(d,size=(500,180))
    guide,lib=read(d,library)
    assert lib._context==context and lib._current.topic.topic_id=='learning:'+context
    browser=lib._reader.guide
    browser.verticalScrollBar().setValue(browser.verticalScrollBar().maximum())
    wait_for(lambda:browser.verticalScrollBar().value()==browser.verticalScrollBar().maximum())
    text=browser.toPlainText()
    assert 'Source scope' in text and 'source snapshot dated 2026-11-01' in text
    assert 'native execution and installed-package behavior remain unqualified' in text
    capture(lib._reader,theme+'-'+context,'source_boundary')
    lib._reader.close();lib.close();guide.close();d.close()
