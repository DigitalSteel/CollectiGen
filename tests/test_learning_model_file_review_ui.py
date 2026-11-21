"""Selected-file review over explicit metadata; no model or registry actors."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QMessageBox

from qt_app.model_workspace_dialog import SelectedModelFilesDialog
from test_learning_focused_help_ui import library, capture, wait_for
from test_learning_model_selector_guards_ui import Reading

MODES = ['register', 'add_import', 'update_import']


@contextmanager
def actor(scope, tmp, mode='register', theme='dark', count=205):
    from qt_app.theme import apply_theme
    apply_theme(scope.app, theme, False)
    root = tmp / 'synthetic-uncreated-model-folder'
    selected = tuple(SimpleNamespace(path=root / f'reviewed-{i:05}.safetensors',
        resource_id='sha256:' + f'{i % 2:064x}') for i in range(count))
    declarations = tuple(SimpleNamespace(path=x.path, role='lora', family='SDXL') for x in selected)
    d = SelectedModelFilesDialog(root, selected, declarations,
        collect_for_import=mode != 'register', update_import_choice=mode == 'update_import',
        checked_matching=min(count, 150), checked_on_page=min(count, 100), held_count=2)
    accepted = []
    d.accepted.connect(lambda: accepted.append((d._selected, d._declarations)))
    scope.show(d, size=(1050, 690)); scope.settle(2)
    try:
        yield SimpleNamespace(d=d, selected=selected, declarations=declarations, accepted=accepted)
        assert not root.exists()
    finally:
        for child in d.findChildren(Reading):
            child.refuse = False
            child.close()
        d.close(); scope.settle(2)


@pytest.mark.parametrize('mode', MODES)
def test_review_scope_keeps_counts_paths_declarations_and_mode_authority(qt_test_scope, tmp_path, mode):
    with actor(qt_test_scope, tmp_path, mode) as o:
        d = o.d
        assert d._selected is o.selected and d._declarations is o.declarations
        assert '205 checked files' in d.summary.text() and '2 distinct model identities' in d.summary.text()
        assert '55 are outside' in d.summary.text() and '100 checked are on the current page' in d.summary.text()
        assert '2 held files are excluded' in d.summary.text()
        expected = {'register': 'Register 205 Reviewed Files', 'add_import': 'Add 205 Files to Import Plan',
                    'update_import': 'Update Choice with 205 Reviewed Files'}[mode]
        assert d.confirm_button.text() == expected and d.help_button.learning_context == 'model-file-review'
        d.files.setCurrentItem(d.files.topLevelItem(0))
        assert str(o.selected[0].path) in d.details.text() and o.selected[0].resource_id in d.details.text()
        assert d.files.topLevelItemCount() == 100
        QTest.mouseClick(d.next, Qt.LeftButton)
        assert d._page == 1 and d.files.topLevelItemCount() == 100 and '101–200' in d.count.text()
        QTest.mouseClick(d.next, Qt.LeftButton)
        assert d._page == 2 and d.files.topLevelItemCount() == 5 and not d.next.isEnabled()
        QTest.mouseClick(d.confirm_button, Qt.LeftButton)
        assert o.accepted == [(o.selected, o.declarations)] and d.result() == QDialog.Accepted


@pytest.mark.parametrize('mode', MODES)
@pytest.mark.parametrize('route', ['confirm', 'back', 'done_accept', 'done_reject', 'close', 'next', 'previous'])
def test_reading_refusal_precedes_review_decision_or_page_and_requires_explicit_retry(qt_test_scope, tmp_path, mode, route):
    with actor(qt_test_scope, tmp_path, mode) as o:
        d = o.d
        if route == 'previous':
            QTest.mouseClick(d.next, Qt.LeftButton)
        page = d._page
        reading = Reading(d); reading.show()
        def invoke():
            if route == 'confirm': QTest.mouseClick(d.confirm_button, Qt.LeftButton)
            elif route == 'back': QTest.mouseClick(d.cancel_button, Qt.LeftButton)
            elif route == 'done_accept': d.done(QDialog.Accepted)
            elif route == 'done_reject': d.done(QDialog.Rejected)
            elif route == 'close': d.close()
            else: QTest.mouseClick(d.next if route == 'next' else d.previous, Qt.LeftButton)
        invoke(); qt_test_scope.settle(2)
        assert d.isVisible() and not o.accepted and d._page == page and reading.isVisible()
        assert d._selected is o.selected and d._declarations is o.declarations
        reading.refuse = False; reading.close(); qt_test_scope.settle(2)
        assert d.isVisible() and not o.accepted and d._page == page
        invoke(); qt_test_scope.settle(2)
        if route in {'confirm', 'done_accept'}:
            assert o.accepted == [(o.selected, o.declarations)] and d.result() == QDialog.Accepted
        elif route in {'next', 'previous'}:
            assert d.isVisible() and d._page == page + (1 if route == 'next' else -1) and not o.accepted
        else:
            assert not d.isVisible() and not o.accepted and d.result() == QDialog.Rejected


@pytest.mark.parametrize('mode', MODES)
def test_empty_review_has_no_confirmable_scope(qt_test_scope, tmp_path, mode):
    with actor(qt_test_scope, tmp_path, mode, count=0) as o:
        assert o.d.files.topLevelItemCount() == 0 and o.d.count.text() == 'No checked files'
        assert not o.d.confirm_button.isEnabled()
        assert 'Back to File Review' in o.d.details.text()
        QTest.mouseClick(o.d.confirm_button, Qt.LeftButton)
        assert not o.accepted and o.d.isVisible()


def test_twenty_thousand_metadata_rows_remain_paged_without_file_or_registry_access(qt_test_scope, tmp_path):
    with actor(qt_test_scope, tmp_path, count=20_000) as o:
        assert o.d.files.topLevelItemCount() == 100 and '20,000 checked files' in o.d.summary.text()
        QTest.mouseClick(o.d.next, Qt.LeftButton)
        assert o.d.files.topLevelItemCount() == 100 and '101–200' in o.d.count.text()
        o.d.files.setCurrentItem(o.d.files.topLevelItem(0))
        assert str(o.selected[100].path) in o.d.details.text()


def open_library(d, fixture):
    QTest.mouseClick(d.help_button, Qt.LeftButton)
    guide = d.help_button._help_dialog
    button = next(b for box in guide.findChildren(QDialogButtonBox) for b in box.buttons()
                  if b.text() == 'Learning Library…')
    QTest.mouseClick(button, Qt.LeftButton)
    wait_for(lambda: bool(fixture[1]) and fixture[1][-1].isVisible())
    lib = fixture[1][-1]
    wait_for(lambda: lib._task is None and lib._reader is not None)
    return guide, lib


@pytest.mark.parametrize('theme', ['dark', 'light'])
@pytest.mark.parametrize('mode', MODES)
def test_visible_help_f1_library_find_return_and_review_decision(qt_test_scope, tmp_path, library, mode, theme):
    with actor(qt_test_scope, tmp_path, mode, theme) as o:
        d = o.d; group = theme + '-' + mode
        d.files.setCurrentItem(d.files.topLevelItem(0)); capture(d, group, '01_review')
        d.activateWindow(); d.confirm_button.setFocus(); wait_for(d.confirm_button.hasFocus)
        QTest.keyClick(d.confirm_button, Qt.Key_F1)
        wait_for(lambda: d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
        help_dialog = d.help_button._help_dialog
        assert help_dialog.windowTitle() == 'Review Selected Model Files Help'
        capture(help_dialog, group, '02_help'); help_dialog.close()
        help_dialog, lib = open_library(d, library)
        assert lib._context == 'model-file-review' and lib._current.topic.topic_id == 'learning:model-file-review'
        reader = lib._reader; capture(reader, group, '03_article')
        QTest.keyClick(reader.guide, Qt.Key_F, Qt.ControlModifier)
        QTest.keyClicks(reader.find_text, 'Held files'); QTest.keyClick(reader.find_text, Qt.Key_Return)
        assert reader.guide.textCursor().hasSelection()
        capture(reader, group, '04_find'); reader.close()
        capture(lib, group, '05_library')
        QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close), Qt.LeftButton)
        wait_for(lambda: not lib.isVisible()); help_dialog.close()
        assert d.isVisible() and not o.accepted and d._page == 0
        QTest.mouseClick(d.next, Qt.LeftButton); d.files.setCurrentItem(d.files.topLevelItem(0))
        capture(d, group, '06_review_next_page')
        QTest.mouseClick(d.confirm_button, Qt.LeftButton)
        assert o.accepted == [(o.selected, o.declarations)] and d.result() == QDialog.Accepted


@pytest.mark.parametrize('mode', MODES)
def test_real_library_note_veto_retains_review_until_note_saved_and_explicit_retry(qt_test_scope, tmp_path, monkeypatch, library, mode):
    with actor(qt_test_scope, tmp_path, mode) as o:
        guide, lib = open_library(o.d, library); lib._reader.close()
        QTest.mouseClick(lib.notes_button, Qt.LeftButton)
        QTest.keyClicks(lib.note, 'Synthetic independent file-review note')
        monkeypatch.setattr(QMessageBox, 'warning', lambda *args: QMessageBox.Cancel)
        QTest.mouseClick(o.d.confirm_button, Qt.LeftButton)
        assert lib.isVisible() and lib._note_dirty() and o.d.isVisible() and not o.accepted
        QTest.mouseClick(lib.save_note_button, Qt.LeftButton)
        wait_for(lambda: lib._task is None and not lib._note_dirty())
        assert not o.accepted
        QTest.mouseClick(o.d.confirm_button, Qt.LeftButton)
        assert o.accepted == [(o.selected, o.declarations)] and o.d.result() == QDialog.Accepted


def test_exact_guide_context_and_prior_topic_identity_preservation():
    import json
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    from tests.test_learning_bundled_topics import _assert_source_boundary, _defines_source_symbol
    topics = json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    topic = next(x for x in topics['topics'] if x['topic_id'] == 'learning:model-file-review')
    assert LEARNING_CONTEXT_TOPICS['model-file-review'] == topic['topic_id']
    _assert_source_boundary(topic)
    for reference in topic['source'].split('; '):
        path, symbol = reference.split('::'); assert _defines_source_symbol(Path(path).read_text(encoding='utf-8-sig'), symbol)
    for phrase in ['distinct model identities', 'Held files', 'Update Choice', 'never confirms', 'parent rechecks']:
        assert phrase in topic['body'] and phrase in SECTION_HELP['model-file-review']


@pytest.mark.parametrize('theme', ['dark', 'light'])
def test_empty_review_and_full_article_remain_readable_then_back(qt_test_scope, tmp_path, library, theme):
    with actor(qt_test_scope, tmp_path, theme=theme, count=0) as o:
        group = theme + '-empty'
        assert o.d.count.text() == 'No checked files' and not o.d.confirm_button.isEnabled()
        capture(o.d, group, '01_empty_review')
        guide, lib = open_library(o.d, library)
        reader = lib._reader; bar = reader.guide.verticalScrollBar(); page = 0
        while bar.value() < bar.maximum():
            bar.setValue(min(bar.maximum(), bar.value() + max(1, bar.pageStep() - 24)))
            QTest.qWait(15)
            capture(reader, group, f'02_article_scroll_{page:02d}')
            page += 1
        assert page > 0
        reader.close(); QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close), Qt.LeftButton)
        wait_for(lambda: not lib.isVisible()); guide.close()
        assert o.d.isVisible() and not o.accepted
        QTest.mouseClick(o.d.cancel_button, Qt.LeftButton)
        assert o.d.result() == QDialog.Rejected and not o.accepted


@pytest.mark.parametrize('mode', MODES)
@pytest.mark.parametrize('route', ['confirm', 'next'])
def test_search_owner_refusal_precedes_decision_and_page_retry(qt_test_scope, tmp_path, mode, route):
    with actor(qt_test_scope, tmp_path, mode) as o:
        search = Reading(o.d)
        search.setProperty('collectigenLearningLibraryOwner', False)
        search.setProperty('collectigenLearningSearchOwner', True)
        search.show()
        button = o.d.confirm_button if route == 'confirm' else o.d.next
        QTest.mouseClick(button, Qt.LeftButton)
        assert search.isVisible() and o.d.isVisible() and not o.accepted and o.d._page == 0
        search.refuse = False; search.close(); qt_test_scope.settle(2)
        assert not o.accepted and o.d._page == 0
        QTest.mouseClick(button, Qt.LeftButton)
        if route == 'confirm': assert o.accepted == [(o.selected, o.declarations)]
        else: assert o.d._page == 1 and not o.accepted
