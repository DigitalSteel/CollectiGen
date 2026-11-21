def test_vocabulary_dialog_sorts_numeric_and_text_without_losing_row_identity(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from core import NewVocabularyItem
    from qt_app.vocabulary_dialog import NewVocabularyDialog

    app=QApplication.instance() or QApplication([])
    items=[
        NewVocabularyItem("zebra tag",9,sources=("TXT",)),
        NewVocabularyItem("Alpha tag",100,sources=("Metadata",)),
        NewVocabularyItem("middle tag",20,sources=("AI",)),
    ]
    dialog=NewVocabularyDialog(items)
    try:
        assert dialog.table.sortColumn()==2
        assert [
            dialog.table.topLevelItem(index).text(2)
            for index in range(dialog.table.topLevelItemCount())
        ]==["100","20","9"]

        middle=next(
            dialog.table.topLevelItem(index)
            for index in range(dialog.table.topLevelItemCount())
            if dialog.table.topLevelItem(index).text(1)=="middle tag"
        )
        middle.setSelected(True)
        middle.setData(0,Qt.UserRole+1,dialog.ADD)
        middle.setText(0,dialog.LABELS[dialog.ADD])
        dialog.table.sortItems(1,Qt.AscendingOrder)
        app.processEvents()

        assert [
            dialog.table.topLevelItem(index).text(1)
            for index in range(dialog.table.topLevelItemCount())
        ]==["Alpha tag","middle tag","zebra tag"]
        assert middle.isSelected()
        assert [item.tag for item in dialog.decisions()[dialog.ADD]]==[
            "middle tag"
        ]
    finally:
        dialog.close(); app.processEvents()


def test_bulk_decisions_default_to_selection_and_require_explicit_visible_scope(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import NewVocabularyItem
    from qt_app.vocabulary_dialog import NewVocabularyDialog

    app=QApplication.instance() or QApplication([])
    dialog=NewVocabularyDialog([
        NewVocabularyItem("alpha tag",3),
        NewVocabularyItem("beta tag",2),
        NewVocabularyItem("gamma tag",1),
    ])
    try:
        rows={
            dialog.table.topLevelItem(index).text(1):dialog.table.topLevelItem(index)
            for index in range(dialog.table.topLevelItemCount())
        }
        dialog.table.clearSelection()
        rows["beta tag"].setSelected(True)
        rows["gamma tag"].setSelected(True)
        app.processEvents()

        assert dialog.decision_scope.currentData()==dialog.SELECTED_SCOPE
        assert dialog.decision_scope.currentText()=="Selected Tags (2)"
        assert "2 selected Tags" in dialog.apply_decision.accessibleName()
        dialog.all_decision.setCurrentIndex(dialog.all_decision.findData(dialog.ADD))
        dialog.apply_decision.click(); app.processEvents()

        assert {item.tag for item in dialog.decisions()[dialog.ADD]}=={
            "beta tag","gamma tag",
        }
        assert [item.tag for item in dialog.decisions()[dialog.LATER]]==["alpha tag"]

        dialog.search.setText("alpha"); app.processEvents()
        assert dialog.decision_scope.itemText(
            dialog.decision_scope.findData(dialog.VISIBLE_SCOPE)
        )=="All Visible Tags (1)"
        dialog.decision_scope.setCurrentIndex(
            dialog.decision_scope.findData(dialog.VISIBLE_SCOPE)
        )
        dialog.all_decision.setCurrentIndex(dialog.all_decision.findData(dialog.IGNORE))
        dialog.apply_decision.click(); app.processEvents()

        assert [item.tag for item in dialog.decisions()[dialog.IGNORE]]==["alpha tag"]
        assert {item.tag for item in dialog.decisions()[dialog.ADD]}=={
            "beta tag","gamma tag",
        }

        dialog.decision_scope.setCurrentIndex(
            dialog.decision_scope.findData(dialog.SELECTED_SCOPE)
        )
        dialog.table.clearSelection(); app.processEvents()
        assert not dialog.apply_decision.isEnabled()
        dialog.decision_scope.setCurrentIndex(
            dialog.decision_scope.findData(dialog.VISIBLE_SCOPE)
        )
        assert dialog.apply_decision.isEnabled()
    finally:
        dialog.close(); app.processEvents()


def test_new_category_handoff_preserves_review_state_and_assigns_saved_stable_id(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication,QStyleOptionViewItem
    from core import NewVocabularyItem
    from qt_app.vocabulary_dialog import NewVocabularyDialog

    app=QApplication.instance() or QApplication([])
    requests=[]
    def create_category(initial_name,parent):
        requests.append((initial_name,parent))
        return "lighting_effects","Effects → Lighting effects"

    dialog=NewVocabularyDialog(
        [
            NewVocabularyItem("alpha glow",3,suggested_category="effects"),
            NewVocabularyItem("beta glow",2,suggested_category="effects"),
            NewVocabularyItem("gamma glow",1,suggested_category="effects"),
        ],
        category_choices=(("effects","Effects"),),
        category_creator=create_category,
    )
    dialog.show(); app.processEvents()
    try:
        rows={
            dialog.table.topLevelItem(index).text(1):dialog.table.topLevelItem(index)
            for index in range(dialog.table.topLevelItemCount())
        }
        dialog._set_rows_decision([rows["beta glow"]],dialog.IGNORE)
        dialog.search.setText("alpha"); dialog.table.clearSelection()
        rows["alpha glow"].setSelected(True); app.processEvents()
        dialog._remember_category_query("Lighting effects")
        dialog.new_category_button.click(); app.processEvents()

        assert requests==[("Lighting effects",dialog)]
        assert dialog.search.text()=="alpha"
        assert dialog.table.selectedItems()==[rows["alpha glow"]]
        assert dialog.category.currentData()=="lighting_effects"
        assert rows["alpha glow"].data(0,Qt.UserRole+2)=="lighting_effects"
        assert [item.tag for item in dialog.decisions()[dialog.ADD]]==["alpha glow"]
        assert [item.tag for item in dialog.decisions()[dialog.IGNORE]]==["beta glow"]
        assert [item.tag for item in dialog.decisions()[dialog.LATER]]==["gamma glow"]
        assert "Save Decisions still controls" in dialog.category_status.text()

        editor=dialog.category_delegate.createEditor(
            dialog.table,QStyleOptionViewItem(),dialog.table.model().index(0,4),
        )
        assert editor.findData("lighting_effects")>=0

        before=dialog.decisions()
        dialog.category_creator=lambda *_args:None
        dialog._remember_category_query("Cancelled category")
        dialog.new_category_button.click(); app.processEvents()
        assert dialog.decisions()==before
        assert dialog.search.text()=="alpha"
    finally:
        dialog.close(); app.processEvents()
