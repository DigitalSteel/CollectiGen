"""Method/Qt callback integration, not normal KnowledgePage construction or writes."""
import os
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QPushButton, QVBoxLayout, QWidget


@pytest.mark.parametrize('scenario', ['stable', 'exec', 'settle', 'settle-refused',
                                     'changed', 'load', 'record-return'])
def test_relationship_caller_qt_return_keeps_original_source(qt_test_scope, monkeypatch, scenario):
    evidence = os.environ.get('RELATIONSHIP_CALLER_EVIDENCE')
    if not evidence or Path(__file__).resolve().parents[1] != Path(evidence).parent / 'component-tree':
        pytest.skip('Dedicated generated source runner required; no normal profile access')
    from qt_app import knowledge_page as module

    class Caller(module.KnowledgePage):
        def __init__(self):
            QWidget.__init__(self)

        def closeEvent(self, event):
            QWidget.closeEvent(self, event)  # No ordinary page lifecycle is claimed.

    page = Caller()
    page.state = object()
    page.tags = NS(tags={'generated': object()})
    page.categories = object()
    page.characters = NS(load=lambda: events.append('character-load'))
    page.editor_context = object()
    page.current_tag_id = 'generated'
    page._tag_save_pending = False
    page._flush_tag_save = lambda: None
    page._category_staging_active = lambda: False
    events, returns, settlements = [], [], []

    def replace_source():
        page.tags = NS(tags={'generated': object()})

    def settle():
        settlements.append(True)
        if len(settlements) == 2 and scenario in ('settle', 'settle-refused'):
            replace_source()
        return not (len(settlements) == 2 and scenario == 'settle-refused')

    def changed():
        events.append('changed')
        if scenario == 'changed':
            replace_source()

    def load(*_a, **_k):
        events.append('load')
        if scenario == 'load':
            replace_source()

    page._settle_tag_editor_action = settle
    page._reload_modifier_roles = lambda: events.append('reload')
    page._changed = changed
    page._load_tag_record_into_editor = load
    page._open_tag_details = lambda *_a, **_k: events.append('route')
    page._set_tag_save_status = lambda *_a, **_k: events.append('status')

    class ReturnedDialog(QDialog):
        def __init__(self, *_a, parent=None, **_k):
            super().__init__(parent)
            self.changed = scenario != 'record-return'
            self.review_tag_id = '' if scenario == 'record-return' else 'generated'
            self.review_character_links = False
            self.review_conflict_rule_id = ''
            self.review_character_kind = 'character' if scenario == 'record-return' else ''
            self.review_character_id = 'generated' if scenario == 'record-return' else ''

        def exec(self):
            def complete():
                if scenario == 'exec':
                    replace_source()
                returns.append('original-dialog')
                self.accept()
            QTimer.singleShot(0, complete)
            return super().exec()

    class ReturnedRecord(QDialog):
        saved = True

        def exec(self):
            def complete():
                replace_source()
                returns.append('record-dialog')
                self.accept()
            QTimer.singleShot(0, complete)
            return super().exec()

    monkeypatch.setattr(module, 'RelationshipWorkspaceDialog', ReturnedDialog)
    monkeypatch.setattr(module, 'CharacterRecordEditService', lambda *_a, **_k: None)
    monkeypatch.setattr(module, 'CharacterRecordEditorDialog', lambda *_a, **_k: ReturnedRecord(page))
    page._character_editor_factory = lambda *_a, **_k: ReturnedRecord(page)
    button = QPushButton('Generated caller integration', page)
    QVBoxLayout(page).addWidget(button)
    button.clicked.connect(page.show_relationship_workspace)
    qt_test_scope.show(page, size=(640, 360))
    QTest.mouseClick(button, Qt.LeftButton)
    expected = {'stable': ['reload', 'changed', 'load', 'route'],
                'exec': [], 'settle': [], 'settle-refused': [],
                'changed': ['reload', 'changed'], 'load': ['reload', 'changed', 'load'],
                'record-return': []}
    assert events == expected[scenario]
    assert returns == (['original-dialog', 'record-dialog'] if scenario == 'record-return'
                       else ['original-dialog'])
    assert page.close()
