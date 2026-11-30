"""KM-07: review and save a Part Of link from the Character Source editor."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.category_registry import CategoryRegistry
from core.character_database import CharacterDatabase
from core.character_record_edit import CharacterRecordEditService
from core.character_source_relationships import part_of_relationship_id
from core.knowledge_relationships import PART_OF
from core.paths import DEFAULTS_DIR
from core.relationship_store import RelationshipStore
from core.tag_database import TagDatabase
from qt_app.character_record_editor import CharacterRecordEditorDialog


def _database(tmp_path) -> CharacterDatabase:
    return CharacterDatabase(tmp_path / "knowledge")


def _sources(database: CharacterDatabase) -> dict[str, str]:
    franchise = database.add_series("Example Franchise")
    second_franchise = database.add_series("Second Franchise")
    work = database.add_series("Example Work")
    world = database.add_series("Example World")
    other_work = database.add_series("Other Work")
    plain = database.add_series("Unclassified Source")
    service = CharacterRecordEditService(database)
    service.update_series_kind(franchise.id, "franchise")
    service.update_series_kind(second_franchise.id, "franchise")
    service.update_series_kind(work.id, "work")
    service.update_series_kind(world.id, "world")
    service.update_series_kind(other_work.id, "work")
    return {
        "franchise": franchise.id,
        "franchise2": second_franchise.id,
        "work": work.id,
        "world": world.id,
        "other_work": other_work.id,
        "plain": plain.id,
    }


def _open_relationships_tab(editor) -> None:
    bar = editor.tabs.tabBar()
    index = next(
        index for index in range(bar.count()) if bar.tabText(index) == "Relationships"
    )
    QTest.mouseClick(bar, Qt.LeftButton, pos=bar.tabRect(index).center())


def _editor(database, knowledge, categories, record_id):
    return CharacterRecordEditorDialog(
        CharacterRecordEditService(database, knowledge, categories),
        knowledge,
        categories,
        kind="series",
        record_id=record_id,
    )


def _fixture(tmp_path):
    app = QApplication.instance() or QApplication([])
    knowledge = TagDatabase(tmp_path / "tags.json")
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json"
    )
    database = _database(tmp_path)
    ids = _sources(database)
    return app, knowledge, categories, database, ids


def test_work_editor_confirms_and_reopens_one_saved_part_of_link(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    editor = _editor(database, knowledge, categories, ids["work"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        assert editor.part_of_box.isVisible()
        assert editor.part_of_status.text().startswith("No reviewed Part Of link")
        choices = {
            editor.part_of_choice.itemData(index)
            for index in range(editor.part_of_choice.count())
        }
        assert choices == {None, ids["franchise"], ids["franchise2"], ids["world"]}
        assert not editor.part_of_save.isEnabled()

        editor.part_of_choice.setCurrentIndex(
            editor.part_of_choice.findData(ids["franchise"])
        )
        app.processEvents()
        assert not editor.part_of_save.isEnabled()
        QTest.mouseClick(editor.part_of_save, Qt.LeftButton)
        app.processEvents()
        assert not database.relationship_path.exists()

        editor.part_of_confirm.setChecked(True)
        app.processEvents()
        assert editor.part_of_save.isEnabled()
        QTest.mouseClick(editor.part_of_save, Qt.LeftButton)
        app.processEvents()

        assert editor.saved
        assert "Example Franchise" in editor.part_of_status.text()
        assert "(franchise)" in editor.part_of_status.text()
        assert not editor.part_of_actions.isVisible()
        assert database.part_of_target_id(ids["work"]) == ids["franchise"]

        saved = RelationshipStore(database.relationship_path).relationships
        assert len(saved) == 1
        record = next(iter(saved.values()))
        assert record.id == part_of_relationship_id(ids["work"], ids["franchise"])
        assert record.kind == PART_OF
        assert record.directed is True
        assert record.reviewed is True
        assert record.disabled is False
        assert record.source == "character_record_edit"
        assert [
            (endpoint.kind, endpoint.id) for endpoint in record.endpoints
        ] == [
            ("character_source", ids["work"]),
            ("character_source", ids["franchise"]),
        ]
    finally:
        editor.close()

    reopened = _database(tmp_path)
    assert reopened.part_of_target_id(ids["work"]) == ids["franchise"]
    editor = _editor(reopened, knowledge, categories, ids["work"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        assert editor.part_of_box.isVisible()
        assert editor.part_of_status.text() == (
            'Saved Part Of link: "Example Work" is part of "Example Franchise" '
            "(franchise). The link stays personal and changes no image facts."
        )
        assert not editor.part_of_actions.isVisible()
        assert not editor.part_of_save.isEnabled()
    finally:
        editor.close()


def test_cancel_and_unconfirmed_or_ineligible_choices_write_nothing(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    editor = _editor(database, knowledge, categories, ids["work"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        # An eligible target without the explicit confirmation stays disabled.
        editor.part_of_choice.setCurrentIndex(
            editor.part_of_choice.findData(ids["world"])
        )
        app.processEvents()
        QTest.mouseClick(editor.part_of_save, Qt.LeftButton)
        editor._save_part_of()
        app.processEvents()
        assert not database.relationship_path.exists()
        # Confirming and then cancelling the editor still writes nothing.
        editor.part_of_confirm.setChecked(True)
        app.processEvents()
        assert editor.part_of_save.isEnabled()
    finally:
        editor.close()
    assert not database.relationship_path.exists()
    assert database.part_of_target_id(ids["work"]) == ""


def test_non_work_source_does_not_offer_part_of(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    for key in ("franchise", "plain"):
        editor = _editor(database, knowledge, categories, ids[key])
        editor.show()
        try:
            _open_relationships_tab(editor)
            app.processEvents()
            assert editor.part_of_box.isHidden()
        finally:
            editor.close()


def test_work_without_classified_target_explains_the_missing_prerequisite(tmp_path):
    app = QApplication.instance() or QApplication([])
    knowledge = TagDatabase(tmp_path / "tags.json")
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json"
    )
    database = _database(tmp_path)
    work = database.add_series("Lonely Work")
    CharacterRecordEditService(database).update_series_kind(work.id, "work")
    editor = _editor(database, knowledge, categories, work.id)
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        assert editor.part_of_box.isVisible()
        assert editor.part_of_choice.count() == 1
        assert editor.part_of_choice.itemData(0) is None
        assert "no classified franchise or world" in editor.part_of_status.text()
        assert not editor.part_of_save.isEnabled()
    finally:
        editor.close()


def test_unclassified_source_is_not_accepted_as_a_part_of_target(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    editor = _editor(database, knowledge, categories, ids["work"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        assert editor.part_of_choice.findData(ids["plain"]) == -1
        with pytest.raises(ValueError, match="franchise or world"):
            editor.service.save_reviewed_part_of(ids["work"], ids["plain"])
        assert not database.relationship_path.exists()
    finally:
        editor.close()
