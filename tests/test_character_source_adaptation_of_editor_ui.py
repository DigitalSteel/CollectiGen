"""KM-07: confirm a directed Adaptation Of link in the Character Source editor."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.category_registry import CategoryRegistry
from core.character_database import CharacterDatabase
from core.character_record_edit import CharacterRecordEditService
from core.character_source_relationships import (
    adaptation_of_relationship_id,
    part_of_relationship_id,
    sequel_to_relationship_id,
)
from core.knowledge_relationships import ADAPTATION_OF, PART_OF, SEQUEL_TO
from core.paths import DEFAULTS_DIR
from core.relationship_store import RelationshipStore
from core.tag_database import TagDatabase
from qt_app.character_record_editor import CharacterRecordEditorDialog


def _database(tmp_path) -> CharacterDatabase:
    return CharacterDatabase(tmp_path / "knowledge")


def _sources(database: CharacterDatabase) -> dict[str, str]:
    franchise = database.add_series("Example Franchise")
    adaptation = database.add_series("Film Adaptation")
    source_work = database.add_series("Original Novel")
    other_work = database.add_series("Other Work")
    world = database.add_series("Example World")
    plain = database.add_series("Unclassified Source")
    service = CharacterRecordEditService(database)
    service.update_series_kind(franchise.id, "franchise")
    service.update_series_kind(adaptation.id, "work")
    service.update_series_kind(source_work.id, "work")
    service.update_series_kind(other_work.id, "work")
    service.update_series_kind(world.id, "world")
    return {
        "franchise": franchise.id,
        "adaptation": adaptation.id,
        "source_work": source_work.id,
        "other_work": other_work.id,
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


def test_work_editor_confirms_saves_and_reopens_one_directed_adaptation(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    editor = _editor(database, knowledge, categories, ids["adaptation"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        assert editor.adaptation_of_box.isVisible()
        assert editor.adaptation_of_status.text().startswith(
            "No reviewed Adaptation Of link"
        )
        choices = {
            editor.adaptation_of_choice.itemData(index)
            for index in range(editor.adaptation_of_choice.count())
        }
        # Every other work is offered; the record itself and non-work sources are not.
        assert choices == {
            None,
            ids["source_work"],
            ids["other_work"],
        }
        assert not editor.adaptation_of_save.isEnabled()
        assert "this work is the adaptation" in editor.adaptation_of_direction.text()

        editor.adaptation_of_choice.setCurrentIndex(
            editor.adaptation_of_choice.findData(ids["source_work"])
        )
        app.processEvents()
        direction = editor.adaptation_of_direction.text()
        assert (
            '"Film Adaptation" (adaptation) adapts "Original Novel" (source work).'
            in direction
        )
        assert not editor.adaptation_of_save.isEnabled()
        QTest.mouseClick(editor.adaptation_of_save, Qt.LeftButton)
        app.processEvents()
        assert not database.relationship_path.exists()

        editor.adaptation_of_confirm.setChecked(True)
        app.processEvents()
        assert editor.adaptation_of_save.isEnabled()
        QTest.mouseClick(editor.adaptation_of_save, Qt.LeftButton)
        app.processEvents()

        assert editor.saved
        assert "Saved Adaptation Of link" in editor.adaptation_of_status.text()
        assert '"Film Adaptation" is an adaptation of "Original Novel"' in (
            editor.adaptation_of_status.text()
        )
        assert not editor.adaptation_of_actions.isVisible()
        assert not editor.adaptation_of_save.isEnabled()
        assert (
            database.adaptation_of_target_id(ids["adaptation"])
            == ids["source_work"]
        )
        assert database.adaptation_of_target_id(ids["source_work"]) == ""

        saved = RelationshipStore(database.relationship_path).relationships
        assert len(saved) == 1
        record = next(iter(saved.values()))
        assert record.id == adaptation_of_relationship_id(
            ids["adaptation"], ids["source_work"]
        )
        assert record.kind == ADAPTATION_OF
        assert record.directed is True
        assert record.reviewed is True
        assert record.disabled is False
        assert record.source == "character_record_edit"
        assert record.label == "Adaptation Of"
        assert [
            (endpoint.kind, endpoint.id) for endpoint in record.endpoints
        ] == [
            ("character_source", ids["adaptation"]),
            ("character_source", ids["source_work"]),
        ]
    finally:
        editor.close()

    reopened = _database(tmp_path)
    assert reopened.adaptation_of_target_id(ids["adaptation"]) == ids["source_work"]
    editor = _editor(reopened, knowledge, categories, ids["adaptation"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        assert editor.adaptation_of_box.isVisible()
        assert editor.adaptation_of_status.text() == (
            'Saved Adaptation Of link: "Film Adaptation" is an adaptation of '
            '"Original Novel" (source work). The link stays personal and changes '
            "no image facts."
        )
        assert not editor.adaptation_of_actions.isVisible()
        assert not editor.adaptation_of_save.isEnabled()
    finally:
        editor.close()


def test_cancel_and_unconfirmed_choice_write_nothing(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    editor = _editor(database, knowledge, categories, ids["adaptation"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        editor.adaptation_of_choice.setCurrentIndex(
            editor.adaptation_of_choice.findData(ids["source_work"])
        )
        app.processEvents()
        QTest.mouseClick(editor.adaptation_of_save, Qt.LeftButton)
        editor._save_adaptation_of()
        app.processEvents()
        assert not database.relationship_path.exists()

        editor.adaptation_of_confirm.setChecked(True)
        app.processEvents()
        assert editor.adaptation_of_save.isEnabled()
        QTest.mouseClick(editor.adaptation_of_cancel, Qt.LeftButton)
        app.processEvents()
        assert not database.relationship_path.exists()
        assert editor.adaptation_of_choice.currentIndex() == 0
        assert not editor.adaptation_of_confirm.isChecked()
        assert not editor.adaptation_of_save.isEnabled()
        assert "Adaptation Of cancelled." in editor.adaptation_of_status.text()
        assert "this work is the adaptation" in editor.adaptation_of_direction.text()
    finally:
        editor.close()
    assert not database.relationship_path.exists()
    assert database.adaptation_of_target_id(ids["adaptation"]) == ""


def test_part_of_and_sequel_to_stay_saved_when_adaptation_is_added(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    editor = _editor(database, knowledge, categories, ids["adaptation"])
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
        assert database.part_of_target_id(ids["adaptation"]) == ids["franchise"]
        saved_part_of_status = editor.part_of_status.text()
        assert not editor.part_of_actions.isVisible()

        editor.sequel_to_choice.setCurrentIndex(
            editor.sequel_to_choice.findData(ids["other_work"])
        )
        editor.sequel_to_confirm.setChecked(True)
        app.processEvents()
        QTest.mouseClick(editor.sequel_to_save, Qt.LeftButton)
        app.processEvents()
        assert database.sequel_to_target_id(ids["adaptation"]) == ids["other_work"]
        saved_sequel_status = editor.sequel_to_status.text()

        editor.adaptation_of_choice.setCurrentIndex(
            editor.adaptation_of_choice.findData(ids["source_work"])
        )
        editor.adaptation_of_confirm.setChecked(True)
        app.processEvents()
        QTest.mouseClick(editor.adaptation_of_save, Qt.LeftButton)
        app.processEvents()

        assert database.part_of_target_id(ids["adaptation"]) == ids["franchise"]
        assert database.sequel_to_target_id(ids["adaptation"]) == ids["other_work"]
        assert database.adaptation_of_target_id(ids["adaptation"]) == ids["source_work"]
        assert editor.part_of_status.text() == saved_part_of_status
        assert editor.sequel_to_status.text() == saved_sequel_status
        assert not editor.part_of_actions.isVisible()
        assert not editor.sequel_to_actions.isVisible()
        assert "Saved Adaptation Of link" in editor.adaptation_of_status.text()
        saved = RelationshipStore(database.relationship_path).relationships
        assert {record.kind for record in saved.values()} == {
            PART_OF,
            SEQUEL_TO,
            ADAPTATION_OF,
        }
        assert len(saved) == 3
        assert part_of_relationship_id(ids["adaptation"], ids["franchise"]) in saved
        assert (
            sequel_to_relationship_id(ids["adaptation"], ids["other_work"]) in saved
        )
        assert (
            adaptation_of_relationship_id(ids["adaptation"], ids["source_work"])
            in saved
        )
    finally:
        editor.close()

    reopened = _database(tmp_path)
    editor = _editor(reopened, knowledge, categories, ids["adaptation"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        assert 'is part of "Example Franchise" (franchise)' in (
            editor.part_of_status.text()
        )
        assert '"Film Adaptation" follows "Other Work"' in (
            editor.sequel_to_status.text()
        )
        assert '"Film Adaptation" is an adaptation of "Original Novel"' in (
            editor.adaptation_of_status.text()
        )
        assert not editor.part_of_actions.isVisible()
        assert not editor.sequel_to_actions.isVisible()
        assert not editor.adaptation_of_actions.isVisible()
        assert reopened.part_of_target_id(ids["adaptation"]) == ids["franchise"]
        assert reopened.sequel_to_target_id(ids["adaptation"]) == ids["other_work"]
        assert reopened.adaptation_of_target_id(ids["adaptation"]) == ids["source_work"]
    finally:
        editor.close()


def test_non_work_source_does_not_offer_adaptation_of(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    for key in ("franchise", "world", "plain"):
        editor = _editor(database, knowledge, categories, ids[key])
        editor.show()
        try:
            _open_relationships_tab(editor)
            app.processEvents()
            assert editor.adaptation_of_box.isHidden()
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
        assert editor.adaptation_of_box.isVisible()
        assert editor.adaptation_of_choice.count() == 1
        assert editor.adaptation_of_choice.itemData(0) is None
        assert "no other classified work" in editor.adaptation_of_status.text()
        assert not editor.adaptation_of_save.isEnabled()
    finally:
        editor.close()


def test_cycle_candidate_is_previewed_and_refused_without_writing(tmp_path):
    app, knowledge, categories, database, ids = _fixture(tmp_path)
    service = CharacterRecordEditService(database, knowledge, categories)
    service.save_reviewed_adaptation_of(ids["adaptation"], ids["source_work"])
    before = RelationshipStore(database.relationship_path).relationships
    assert len(before) == 1

    editor = _editor(database, knowledge, categories, ids["source_work"])
    editor.show()
    try:
        _open_relationships_tab(editor)
        app.processEvents()
        editor.adaptation_of_choice.setCurrentIndex(
            editor.adaptation_of_choice.findData(ids["adaptation"])
        )
        app.processEvents()
        assert "would make a loop" in editor.adaptation_of_direction.text()
        assert not editor.adaptation_of_save.isEnabled()
        editor.adaptation_of_confirm.setChecked(True)
        app.processEvents()
        assert not editor.adaptation_of_save.isEnabled()
        editor._save_adaptation_of()
        app.processEvents()
        after = RelationshipStore(database.relationship_path).relationships
        assert set(after) == set(before)
        assert database.adaptation_of_target_id(ids["source_work"]) == ""
    finally:
        editor.close()
