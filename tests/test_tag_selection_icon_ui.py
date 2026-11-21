"""Selection feedback stays readable without a font-provided check glyph."""
import os
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QWidget


@pytest.mark.parametrize('theme', ['light', 'dark'])
def test_native_selection_icon_survives_font_and_enabled_changes(qt_test_scope, tmp_path, theme):
    from PySide6.QtGui import QFont, QFontDatabase
    from qt_app.tag_editor import TagChip, reset_default_tag_appearance_service
    from qt_app.theme import apply_theme
    app=qt_test_scope.app
    if os.name=='nt':
        fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
        for name in ('segoeui.ttf','segoeuib.ttf'):
            assert QFontDatabase.addApplicationFont(str(fonts/name))>=0
    app.setFont(QFont('Segoe UI',10))
    apply_theme(app,theme,False)
    reset_default_tag_appearance_service(tmp_path/'appearance.json')
    owner=QWidget();layout=QHBoxLayout(owner)
    chip=TagChip('white footwear',category_label='Footwear',selectable=True)
    other=QLineEdit();layout.addWidget(chip);layout.addWidget(other)
    qt_test_scope.show(owner,size=(600,100))
    def capture(state):
        if not os.environ.get('TAG_SELECTION_CAPTURE_DIR'):return
        root=Path(os.environ['TAG_SELECTION_CAPTURE_DIR']).resolve()
        assert root.is_relative_to(Path(__file__).resolve().parents[1]/'.tmp')
        root.mkdir(parents=True,exist_ok=True)
        assert owner.grab().save(str(root/f'{theme}-{state}.png'))
    try:
        assert chip.selection_mark.pixmap().isNull()
        QTest.mouseClick(chip,Qt.LeftButton)
        # A standalone chip emits selection intent; the collection normally owns it.
        chip.set_selected(True);qt_test_scope.settle()
        size=chip.size()
        for state,action in (
                ('selected',lambda:None),
                ('different-font',lambda:chip.selection_mark.setFont(QFont('Courier New',10))),
                ('disabled',lambda:chip.setEnabled(False)),
                ('reenabled',lambda:chip.setEnabled(True)),
                ('focus-away',other.setFocus)):
            action();qt_test_scope.settle()
            mark=chip.selection_mark.pixmap()
            assert not mark.isNull() and chip.selection_mark.text()==''
            assert chip.selection_mark.width()==14 and chip.size()==size
            assert 'Selected.' in chip.accessibleName()
            capture(state)
        chip.set_selected(False);qt_test_scope.settle()
        assert chip.selection_mark.pixmap().isNull()
        assert 'Selected.' not in chip.accessibleName()
        capture('unselected')
    finally:
        reset_default_tag_appearance_service()
