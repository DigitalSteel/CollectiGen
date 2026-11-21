def _completion_labels(combo,query):
    combo.completer().setCompletionPrefix(query)
    model=combo.completer().completionModel()
    return [str(model.index(row,0).data()) for row in range(model.rowCount())]


def test_bounded_searchable_selector_filters_aliases_and_preserves_stable_choices(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_app.components import BoundedSearchableComboBox

    app=QApplication.instance() or QApplication([])
    combo=BoundedSearchableComboBox(max_visible=12)
    combo.addItem("Blue eyes","blue-1",search_terms=("azure gaze",))
    combo.addItem("Blue eyes","blue-2",search_terms=("sapphire look",))
    combo.setCurrentIndex(1)

    assert _completion_labels(combo,"AZURE")==["Blue eyes"]
    assert combo.completer().filterMode()==Qt.MatchContains
    assert combo.maxVisibleItems()==12
    second=_completion_labels(combo,"sapphire")
    assert second==["Blue eyes"]
    completion=combo.completer().completionModel().index(0,0)
    combo.completer().activated[type(completion)].emit(completion)
    assert combo.currentData()=="blue-2"
    combo.setEditText("Blue eyes"); combo.lineEdit().editingFinished.emit()
    assert combo.currentData()=="blue-2"
    combo.setEditText("not a real choice"); combo.lineEdit().editingFinished.emit()
    assert combo.currentData()=="blue-2"

    combo.clear(); combo.addItem("Green eyes","green")
    combo.setEditText("not a real choice"); combo.lineEdit().editingFinished.emit()
    assert combo.currentData()=="green"

    custom=BoundedSearchableComboBox(allow_custom=True)
    custom.addItem("striped","striped")
    custom.setEditText("{color} striped"); custom.lineEdit().editingFinished.emit()
    assert custom.currentText()=="{color} striped"

    keyboard=BoundedSearchableComboBox()
    keyboard.addItem("Animal ears","animal-ears",search_terms=("kemonomimi",))
    keyboard.show(); keyboard.setFocus(); keyboard.setEditText("kemonomimi")
    keyboard.completer().setCompletionPrefix("kemonomimi"); keyboard.completer().complete()
    app.processEvents(); QTest.keyClick(keyboard,Qt.Key_Down); QTest.keyClick(keyboard,Qt.Key_Return)
    assert keyboard.currentData()=="animal-ears"
    keyboard.setEditText("not valid"); QTest.keyClick(keyboard,Qt.Key_Escape)
    assert keyboard.currentText()=="Animal ears"
    app.processEvents()


def test_vocabulary_high_cardinality_choices_use_shared_search(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QStyleOptionViewItem
    from core import NewVocabularyItem
    from qt_app.components import BoundedSearchableComboBox
    from qt_app.vocabulary_dialog import NewVocabularyDialog

    app=QApplication.instance() or QApplication([])
    dialog=NewVocabularyDialog(
        [NewVocabularyItem("happy face",3)],
        category_choices=(("expression","Appearance > Facial Expression"),),
        knowledge_choices=(("animal_ears","Animal ears",("kemonomimi","beast ears")),),
    )
    try:
        assert isinstance(dialog.category,BoundedSearchableComboBox)
        assert _completion_labels(dialog.category,"pression")==["Appearance > Facial Expression"]

        category_editor=dialog.category_delegate.createEditor(
            dialog.table,QStyleOptionViewItem(),dialog.table.model().index(0,4),
        )
        alias_editor=dialog.alias_delegate.createEditor(
            dialog.table,QStyleOptionViewItem(),dialog.table.model().index(0,5),
        )
        assert isinstance(category_editor,BoundedSearchableComboBox)
        assert isinstance(alias_editor,BoundedSearchableComboBox)
        assert category_editor.accessibleName()=="Category for this SDXL Tag"
        assert alias_editor.accessibleName()=="Existing SDXL Tag for this name"
        assert _completion_labels(alias_editor,"KEMONOMIMI")==["Animal ears"]
        alias_editor.setCurrentIndex(0)
        alias_editor.setEditText("unknown tag"); alias_editor.lineEdit().editingFinished.emit()
        assert alias_editor.currentData()=="animal_ears"
    finally:
        dialog.close(); app.processEvents()


def test_automation_selectors_search_aliases_and_validate_custom_templates(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.automation_page import RuleEditorDialog
    from qt_app.components import BoundedSearchableComboBox

    app=QApplication.instance() or QApplication([])
    dialog=RuleEditorDialog(
        known_tags=(("striped",("banded",),"tag-striped"),("white","pale","tag-white")),
        template_variables={"color":["white","blue"]},
    )
    try:
        assert isinstance(dialog.source_choice,BoundedSearchableComboBox)
        assert isinstance(dialog.target,BoundedSearchableComboBox)
        assert _completion_labels(dialog.source_choice,"BANDED")==["striped"]
        assert _completion_labels(dialog.target,"pale")==["white"]
        dialog.source_choice.setCurrentIndex(dialog.source_choice.findText("striped"))
        assert dialog.source_choice.currentData()=="tag-striped"
        dialog.target.setEditText("{color} striped")
        dialog.target.lineEdit().editingFinished.emit()
        assert dialog._choice(dialog.target)=="{color} striped"
        dialog.target.setEditText("{unknown} striped")
        assert dialog._choice(dialog.target)==""
    finally:
        dialog.close(); app.processEvents()


def test_character_reference_filters_search_aliases_and_keep_short_enum_exact(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QComboBox
    from core import CharacterDatabase
    from qt_app.character_reference_dialog import CharacterReferenceDialog
    from qt_app.components import BoundedSearchableComboBox

    app=QApplication.instance() or QApplication([])
    characters=CharacterDatabase(tmp_path/"characters")
    source=characters.add_series("Example Work",aliases=["Sample Source"])
    hero=characters.add_character(
        "Example Hero",series_id=source.id,aliases=["Red Comet"],
    )
    characters.add_outfit(
        "Travel clothes",character_ids=[hero.id],aliases=["Road gear"],
        sdxl_tags=["traveler outfit"],
    )
    dialog=CharacterReferenceDialog(tmp_path,characters)
    try:
        for combo in (dialog.character,dialog.series,dialog.outfit,dialog.style_source):
            assert isinstance(combo,BoundedSearchableComboBox)
            assert combo.maxVisibleItems()==12
            assert combo.accessibleName()
        assert _completion_labels(dialog.character,"red comet")==[characters.character_label(hero.id)]
        assert _completion_labels(dialog.character,"sample source")==[characters.character_label(hero.id)]
        assert _completion_labels(dialog.series,"sample source")==["Example Work"]
        assert _completion_labels(dialog.outfit,"traveler outfit")==["Travel clothes"]
        assert _completion_labels(dialog.style_source,"sample source")==["Example Work"]
        assert type(dialog.style) is QComboBox
    finally:
        dialog.close(); app.processEvents()
