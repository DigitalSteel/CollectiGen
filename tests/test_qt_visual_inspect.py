"""Visual header checks use the owning view's model and retain clipping checks."""

from __future__ import annotations

import pytest

from PySide6.QtCore import Qt
from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import QHeaderView, QTableWidget, QTreeView, QTreeWidget, QWidget, QWidgetItem

from qt_visual_test import inspect


def test_tree_header_uses_public_item_when_model_wrappers_are_wrong(qt_test_scope):
    tree = QTreeWidget()
    tree.setHeaderLabels(("Report area", "Proposed records", "Meaning"))
    header = tree.header()
    header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
    header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
    header.setSectionResizeMode(2, QHeaderView.Stretch)
    qt_test_scope.show(tree, size=(700, 300))
    qt_test_scope.settle()

    header.model = lambda: QWidgetItem(tree)
    tree.model = lambda: QWidgetItem(tree)
    assert not [issue for issue in inspect(tree) if "Clipped table header" in issue]

    header.setSectionResizeMode(1, QHeaderView.Interactive)
    header.setMinimumSectionSize(1)
    header.resizeSection(1, 1)
    qt_test_scope.settle()
    assert any('"Proposed records"' in issue for issue in inspect(tree)
               if "Clipped table header" in issue)


def test_vertical_table_header_still_checks_its_own_labels(qt_test_scope):
    table = QTableWidget(2, 1)
    table.setHorizontalHeaderLabels(("Column",))
    table.setVerticalHeaderLabels(("Long row label", "Second row"))
    qt_test_scope.show(table, size=(700, 300))
    qt_test_scope.settle()
    vertical = table.verticalHeader()
    vertical.model = lambda: QWidgetItem(table)
    table.model = lambda: QWidgetItem(table)
    vertical.setFixedWidth(200)
    qt_test_scope.settle()
    assert not [issue for issue in inspect(table) if '"Long row label"' in issue]
    vertical.setMinimumSectionSize(1)
    vertical.setSectionResizeMode(0, QHeaderView.Interactive)
    vertical.resizeSection(0, 1)
    qt_test_scope.settle()
    assert any('"Long row label"' in issue for issue in inspect(table)
               if "Clipped table header" in issue)


def test_table_default_numeric_header_is_still_measured(qt_test_scope):
    table = QTableWidget(1, 1)
    qt_test_scope.show(table, size=(300, 180))
    qt_test_scope.settle()
    header = table.horizontalHeader()
    header.setStretchLastSection(False)
    header.setMinimumSectionSize(1)
    header.setSectionResizeMode(0, QHeaderView.Interactive)
    header.resizeSection(0, 1)
    qt_test_scope.settle()
    assert any('"1"' in issue for issue in inspect(table)
               if "Clipped table header" in issue)


def test_generic_tree_view_uses_its_public_model_and_checks_clipping(qt_test_scope):
    tree = QTreeView()
    model = QStandardItemModel(0, 2, tree)
    model.setHorizontalHeaderLabels(("Proposed records", "Meaning"))
    tree.setModel(model)
    qt_test_scope.show(tree, size=(700, 300))
    qt_test_scope.settle()
    header = tree.header()
    header.setStretchLastSection(False)
    header.setMinimumSectionSize(1)
    header.setSectionResizeMode(0, QHeaderView.Interactive)
    header.resizeSection(0, 1)
    qt_test_scope.settle()
    assert any('"Proposed records"' in issue for issue in inspect(tree)
               if "Clipped table header" in issue)


def test_invalid_owning_model_fails_with_header_identity(qt_test_scope):
    tree = QTreeView()
    model = QStandardItemModel(0, 1, tree)
    model.setHorizontalHeaderLabels(("Report area",))
    tree.setModel(model)
    qt_test_scope.show(tree, size=(700, 300))
    qt_test_scope.settle()
    tree.model = lambda: QWidgetItem(tree)

    with pytest.raises(RuntimeError, match="QTreeView owner has invalid model QWidgetItem"):
        inspect(tree)


def test_visible_header_without_item_view_fails_closed(qt_test_scope):
    container = QWidget()
    header = QHeaderView(Qt.Horizontal, container)
    header.setGeometry(0, 0, 500, 40)
    qt_test_scope.show(container, size=(500, 100))
    qt_test_scope.settle()

    with pytest.raises(RuntimeError, match="no owning item view"):
        inspect(container)
