"""KM-07: confirm a directed Sequel To link in the Character Source editor."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.category_registry import CategoryRegistry
from core.character_database import CharacterDatabase
from core.character_record_edit import CharacterRecordEditService
from core.character_source_relationships import (
    part_of_relationship_id,
    sequel_to_relationship_id,
)
from core.knowledge_relationships import PART_OF, SEQUEL_TO
from core.paths import DEFAULTS_DIR
from core.relationship_store import RelationshipStore
from core.tag_database import TagDatabase
from qt_app.character_record_editor import CharacterRecordEditorDialog


def _database(tmp_path) -> CharacterDatabase:
    return CharacterDatabase(tmp_path / "knowledge")


def _sources(database: CharacterDatabase) -> dict[str, str]:
    franchise = database.add_series("Example Franchise")
    work = database.add_series("Example Work")
    earlier_work = database.add_series("Earlier Work")
    world = database.add_series("Example World")
    plain = database.add_series("Unclassified Source")
    service = CharacterRecordEditService(database)
    service.update_series_kind(franchise.id, "franchise")
    service.update_series_kind(work.id, "work")
    service.update_series_kind(earlier_work.id, "work")
    service.update_series_kind(world.id, "world")
    return {
        "franchise": franchise.id,
        "work": work.id,
        "earlier_work": earlier_work.id,
        "world": world.id,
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


def test_work_editor_confirms_saves_and_reopens_one_directed_sequel_link(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    editor = _editor(database, knowledge, categories, ids["work"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        assert editor.sequel_to_box.isVisible()
        assert editor.sequel_to_status.text().startswith(
            "No reviewed Sequel To link"
        )
        choices = {
            editor.sequel_to_choice.itemData(index)
            for index in range(editor.sequel_to_choice.count())
        }
        # Only other works, never the work itself or a franchise/world/plain source.
        assert choices == {None, ids["earlier_work"]}
        assert not editor.sequel_to_save.isEnabled()
        assert "this work is the sequel" in editor.sequel_to_direction.text()

        editor.sequel_to_choice.setCurrentIndex(
            editor.sequel_to_choice.findData(ids["earlier_work"])
        )
        app.processEvents()
        direction = editor.sequel_to_direction.text()
        assert '"Example Work" (sequel) comes after "Earlier Work" (earlier work).' in direction
        assert not editor.sequel_to_save.isEnabled()
        QTest.mouseClick(editor.sequel_to_save, Qt.LeftButton)
        app.processEvents()
        assert not database.relationship_path.exists()

        editor.sequel_to_confirm.setChecked(True)
        app.processEvents()
        assert editor.sequel_to_save.isEnabled()
        QTest.mouseClick(editor.sequel_to_save, Qt.LeftButton)
        app.processEvents()

        assert editor.saved
        assert "Saved Sequel To link" in editor.sequel_to_status.text()
        assert '"Example Work" follows "Earlier Work"' in editor.sequel_to_status.text()
        assert not editor.sequel_to_actions.isVisible()
        assert not editor.sequel_to_save.isEnabled()
        assert database.sequel_to_target_id(ids["work"]) == ids["earlier_work"]
        assert database.sequel_to_target_id(ids["earlier_work"]) == ""

        saved = RelationshipStore(database.relationship_path).relationships
        assert len(saved) == 1
        record = next(iter(saved.values()))
        assert record.id == sequel_to_relationship_id(
            ids["work"], ids["earlier_work"]
        )
        assert record.kind == SEQUEL_TO
        assert record.directed is True
        assert record.reviewed is True
        assert record.disabled is False
        assert record.source == "character_record_edit"
        assert record.label == "Sequel To"
        assert [
            (endpoint.kind, endpoint.id) for endpoint in record.endpoints
        ] == [
            ("character_source", ids["work"]),
            ("character_source", ids["earlier_work"]),
        ]
    finally:
        editor.close()

    reopened = _database(tmp_path)
    assert reopened.sequel_to_target_id(ids["work"]) == ids["earlier_work"]
    editor = _editor(reopened, knowledge, categories, ids["work"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        assert editor.sequel_to_box.isVisible()
        assert editor.sequel_to_status.text() == (
            'Saved Sequel To link: "Example Work" follows "Earlier Work" '
            "(earlier work). The link stays personal and changes no image facts."
        )
        assert not editor.sequel_to_actions.isVisible()
        assert not editor.sequel_to_save.isEnabled()
    finally:
        editor.close()


def test_cancel_and_unconfirmed_choice_write_nothing(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    editor = _editor(database, knowledge, categories, ids["work"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        editor.sequel_to_choice.setCurrentIndex(
            editor.sequel_to_choice.findData(ids["earlier_work"])
        )
        app.processEvents()
        QTest.mouseClick(editor.sequel_to_save, Qt.LeftButton)
        editor._save_sequel_to()
        app.processEvents()
        assert not database.relationship_path.exists()

        editor.sequel_to_confirm.setChecked(True)
        app.processEvents()
        assert editor.sequel_to_save.isEnabled()
        QTest.mouseClick(editor.sequel_to_cancel, Qt.LeftButton)
        app.processEvents()
        assert not database.relationship_path.exists()
        assert editor.sequel_to_choice.currentIndex() == 0
        assert not editor.sequel_to_confirm.isChecked()
        assert not editor.sequel_to_save.isEnabled()
        assert "Sequel To cancelled." in editor.sequel_to_status.text()
        assert "this work is the sequel" in editor.sequel_to_direction.text()
    finally:
        editor.close()
    assert not database.relationship_path.exists()
    assert database.sequel_to_target_id(ids["work"]) == ""


def test_part_of_stays_saved_when_a_sequel_to_link_is_added(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    editor = _editor(database, knowledge, categories, ids["work"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        editor.part_of_choice.setCurrentIndex(
            editor.part_of_choice.findData(ids["franchise"])
        )
        editor.part_of_confirm.setChecked(True)
        app.processEvents()
        QTest.mouseClick(editor.part_of_save, Qt.LeftButton)
        app.processEvents()
        assert database.part_of_target_id(ids["work"]) == ids["franchise"]
        saved_part_of_status = editor.part_of_status.text()
        assert not editor.part_of_actions.isVisible()

        editor.sequel_to_choice.setCurrentIndex(
            editor.sequel_to_choice.findData(ids["earlier_work"])
        )
        editor.sequel_to_confirm.setChecked(True)
        app.processEvents()
        QTest.mouseClick(editor.sequel_to_save, Qt.LeftButton)
        app.processEvents()

        assert database.part_of_target_id(ids["work"]) == ids["franchise"]
        assert database.sequel_to_target_id(ids["work"]) == ids["earlier_work"]
        assert editor.part_of_status.text() == saved_part_of_status
        assert not editor.part_of_actions.isVisible()
        assert "Saved Sequel To link" in editor.sequel_to_status.text()
        saved = RelationshipStore(database.relationship_path).relationships
        assert {record.kind for record in saved.values()} == {PART_OF, SEQUEL_TO}
        assert len(saved) == 2
        assert part_of_relationship_id(ids["work"], ids["franchise"]) in saved
        assert (
            sequel_to_relationship_id(ids["work"], ids["earlier_work"]) in saved
        )
    finally:
        editor.close()

    reopened = _database(tmp_path)
    editor = _editor(reopened, knowledge, categories, ids["work"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        assert 'is part of "Example Franchise" (franchise)' in editor.part_of_status.text()
        assert '"Example Work" follows "Earlier Work"' in editor.sequel_to_status.text()
        assert not editor.part_of_actions.isVisible()
        assert not editor.sequel_to_actions.isVisible()
        assert reopened.part_of_target_id(ids["work"]) == ids["franchise"]
        assert reopened.sequel_to_target_id(ids["work"]) == ids["earlier_work"]
    finally:
        editor.close()


def test_non_work_source_does_not_offer_sequel_to(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    for key in ("franchise", "world", "plain"):
        editor = _editor(database, knowledge, categories, ids[key])
        editor.show()
        try:
            _open_relationships_tab(editor)
            app.processEvents()
            assert editor.sequel_to_box.isHidden()
        finally:
            editor.close()


def test_work_without_another_work_explains_the_missing_prerequisite(tmp_path):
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
        assert editor.sequel_to_box.isVisible()
        assert editor.sequel_to_choice.count() == 1
        assert editor.sequel_to_choice.itemData(0) is None
        assert "no other classified work" in editor.sequel_to_status.text()
        assert not editor.sequel_to_save.isEnabled()
    finally:
        editor.close()


def test_cycle_candidate_is_previewed_and_refused_without_writing(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    service = CharacterRecordEditService(database, knowledge, categories)
    service.save_reviewed_sequel_to(ids["work"], ids["earlier_work"])
    before = RelationshipStore(database.relationship_path).relationships
    assert len(before) == 1

    editor = _editor(database, knowledge, categories, ids["earlier_work"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        editor.sequel_to_choice.setCurrentIndex(
            editor.sequel_to_choice.findData(ids["work"])
        )
        app.processEvents()
        assert "would make a loop" in editor.sequel_to_direction.text()
        assert not editor.sequel_to_save.isEnabled()
        editor.sequel_to_confirm.setChecked(True)
        app.processEvents()
        assert not editor.sequel_to_save.isEnabled()
        editor._save_sequel_to()
        app.processEvents()
        after = RelationshipStore(database.relationship_path).relationships
        assert set(after) == set(before)
        assert database.sequel_to_target_id(ids["earlier_work"]) == ""
    finally:
        editor.close()
