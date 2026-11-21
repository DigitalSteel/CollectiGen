from __future__ import annotations

import pytest

from core import CategoryRegistry, CharacterDatabase, CharacterRecordEditService, TagDatabase
from core.confirmed_tag_identity import ConfirmedTagIdentityService
from core.paths import DEFAULTS_DIR


def _setup(tmp_path):
    tags = TagDatabase(tmp_path / "tags.json")
    tags.save()
    database = CharacterDatabase(tmp_path / "knowledge")
    database.load()
    categories = CategoryRegistry(DEFAULTS_DIR / "categories.json", tmp_path / "categories.json")
    service = CharacterRecordEditService(database, tags, categories)
    return tags, database, categories, service, ConfirmedTagIdentityService(tags)


def test_create_source_and_character_share_fresh_verified_service(tmp_path):
    tags, database, categories, _, identity = _setup(tmp_path)
    hero = tags.add_known_tag("Synthetic Hero", category="character_identity")
    tags.save()
    service = CharacterRecordEditService(database, tags, categories)
    source_id = service.create_source_from_name("Synthetic World", identity)
    result = service.create_character(
        hero.id, name=hero.display, series_id=None, identity_type="canonical",
        source_tag_id=source_id,
    )
    reloaded = CharacterDatabase(database.data_dir)
    source = reloaded.find_series("Synthetic World")
    assert tags.tags[source_id].category == "copyright_series"
    assert reloaded.entity_tag_id("series", source.id) == source_id
    assert reloaded.character_source_id("character", result.record_id) == source.id
    before = {path: path.read_bytes() for path in service._paths() if path.exists()}
    assert service.create_source_from_name("Synthetic World", identity) == source_id
    assert before == {path: path.read_bytes() for path in before}


def test_source_record_failure_preserves_tag_and_can_retry(monkeypatch, tmp_path):
    tags, database, _, service, identity = _setup(tmp_path)
    original = service.create_series
    monkeypatch.setattr(service, "create_series", lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("synthetic write failure")))
    with pytest.raises(ValueError, match="Tag.*is saved, but its source record was not created"):
        service.create_source_from_name("Retry World", identity)
    tag = TagDatabase(tags.path).find("Retry World")
    assert tag is not None
    assert database.find_series("Retry World") is None
    monkeypatch.setattr(service, "create_series", original)
    assert service.create_source_from_name("Retry World", identity) == tag.id
    assert database.entity_tag_id("series", database.find_series("Retry World").id) == tag.id


@pytest.mark.parametrize("stale_kind", ["tags", "characters"])
def test_source_creation_refuses_stale_authority(tmp_path, stale_kind):
    tags, database, _, service, identity = _setup(tmp_path)
    target = tags.path if stale_kind == "tags" else database.series_path
    target.write_bytes(target.read_bytes() + b"\n")
    with pytest.raises(RuntimeError, match="changed"):
        service.create_source_from_name("Held World", identity)
    assert tags.find("Held World") is None
    assert database.find_series("Held World") is None


def test_source_creation_does_not_duplicate_wrong_role_or_unlinked_source(tmp_path):
    tags, database, categories, _, identity = _setup(tmp_path)
    tags.add_known_tag("Ordinary Name", category="uncategorized")
    tags.save()
    database.add_series("Existing World", aliases=["Source Alias"])
    service = CharacterRecordEditService(database, tags, categories)
    with pytest.raises(ValueError, match="outside Character Source"):
        service.create_source_from_name("Ordinary Name", identity)
    with pytest.raises(ValueError, match="Review Source Tag Links"):
        service.create_source_from_name("Source Alias", identity)
    assert tags.find("Source Alias") is None
    assert len(database.series) == 1


def test_intervening_write_after_tag_creation_reports_saved_tag(monkeypatch, tmp_path):
    tags, database, _, service, identity = _setup(tmp_path)
    original = identity.commit
    def changed_after_commit(*args, **kwargs):
        result = original(*args, **kwargs)
        tags.path.write_bytes(tags.path.read_bytes() + b"\n")
        return result
    monkeypatch.setattr(identity, "commit", changed_after_commit)
    with pytest.raises(RuntimeError, match="Tag.*was saved.*source record.*was not created"):
        service.create_source_from_name("Concurrent World", identity)
    assert TagDatabase(tags.path).find("Concurrent World") is not None
    assert database.find_series("Concurrent World") is None


def _picker(tmp_path, app, *, bare=False, unlinked=False):
    from qt_app.character_record_editor import CharacterSourcePickerDialog
    tags, database, categories, _, _ = _setup(tmp_path)
    if bare:
        tags.add_known_tag("Synthetic World", category="copyright_series")
        tags.save()
    if unlinked:
        database.add_series("Synthetic World")
    service = CharacterRecordEditService(database, tags, categories)
    dialog = CharacterSourcePickerDialog(
        tags, categories, service=service,
        category_ids=categories.category_ids_for_role("character_source"),
    )
    dialog.show()
    dialog.search.setText("Synthetic World")
    app.processEvents()
    return dialog, tags, database


@pytest.fixture
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("bare", [False, True])
def test_source_picker_creates_missing_source_and_returns_stable_tag(tmp_path, app, bare):
    from PySide6.QtWidgets import QDialog
    dialog, tags, database = _picker(tmp_path, app, bare=bare)
    try:
        if bare:
            assert dialog.choose_button.text() == "Use Selected Source"
            dialog._accept_search()
            assert database.find_series("Synthetic World") is None
            dialog.choose_button.click()
        else:
            assert dialog.model.rowCount() == 0
            assert dialog.create_exact_button.isVisible()
            dialog._accept_search()
            assert tags.find("Synthetic World") is None
            dialog.create_exact_button.click()
        assert dialog.result() == QDialog.Accepted, dialog.exact_status.text()
        source = database.find_series("Synthetic World")
        assert source is not None
        assert database.entity_tag_id("series", source.id) == dialog.selected_tag_id()
    finally:
        dialog.close()


def test_source_picker_empty_state_exposes_creation_entry_point(tmp_path, app):
    from qt_app.character_record_editor import CharacterSourcePickerDialog
    tags, database, categories, _, _ = _setup(tmp_path)
    existing = tags.add_known_tag("Existing World", category="copyright_series")
    tags.save()
    source = database.add_series("Existing World")
    source.knowledge_tag = {"tag_id": existing.id, "status": "reviewed"}
    database.save()
    dialog = CharacterSourcePickerDialog(
        tags, categories,
        service=CharacterRecordEditService(database, tags, categories),
        category_ids=categories.category_ids_for_role("character_source"),
    )
    dialog.show(); app.processEvents()
    try:
        assert dialog.search.text() == ""
        assert dialog.create_exact_button.text() == "Create New Source…"
        assert dialog.create_exact_button.isVisible()
        assert dialog.create_exact_button.isEnabled()
        dialog.create_exact_button.click(); app.processEvents()
        assert dialog.focusWidget() is dialog.search
        assert "Enter the new Character Source name above" in dialog.exact_status.text()
        assert tags.find("New World") is None
        dialog.search.setText("New World"); app.processEvents()
        assert dialog.create_exact_button.text() == "Create New Source"
        assert dialog.create_exact_button.isVisible()
        assert dialog.create_exact_button.isEnabled()
        assert not dialog.selection_notice.isVisible()
        assert dialog.selection_notice.text() == ""
    finally:
        dialog.close()


@pytest.mark.parametrize("action", ["selected", "new", "cancel"])
def test_partial_source_search_keeps_selected_and_typed_choices_distinct(tmp_path, app, action):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog
    dialog, tags, database = _picker(tmp_path, app, bare=True)
    try:
        dialog.search.setText("Synthetic")
        app.processEvents()
        assert dialog.model.rowCount() == 1
        assert "Synthetic World" in dialog.selection_notice.text()
        assert '“Synthetic”' in dialog.exact_status.text()
        assert dialog.create_exact_button.isVisible()
        # Searching, Enter and double-click activation must not save the draft
        # or silently create a missing source record for the selected result.
        dialog.search.setFocus()
        QTest.keyClick(dialog.search, Qt.Key_Return)
        app.processEvents()
        dialog._activate_selection()
        assert database.find_series("Synthetic World") is None
        assert tags.find("Synthetic") is None
        if action == "selected":
            dialog.choose_button.click()
            assert dialog.result() == QDialog.Accepted
            assert database.find_series("Synthetic World") is not None
            assert tags.find("Synthetic") is None
            assert dialog.selected_tag_id() == tags.find("Synthetic World").id
        elif action == "new":
            dialog.create_exact_button.click()
            assert dialog.result() == QDialog.Accepted
            assert database.find_series("Synthetic World") is None
            assert database.find_series("Synthetic") is not None
            assert dialog.selected_tag_id() == tags.find("Synthetic").id
        else:
            dialog.reject()
            assert database.find_series("Synthetic World") is None
            assert tags.find("Synthetic") is None
    finally:
        dialog.close()


def test_source_picker_cancel_and_existing_record_review_do_not_create(tmp_path, app):
    dialog, tags, database = _picker(tmp_path, app, bare=True, unlinked=True)
    before = tags.path.read_bytes()
    try:
        assert dialog.choose_button.text() == "Review Source Tag Links…"
        dialog.choose_button.click()
        assert dialog.review_requested
        assert not database.entity_tag_id("series", database.find_series("Synthetic World").id)
        assert tags.path.read_bytes() == before
    finally:
        dialog.close()
    other, tags, database = _picker(tmp_path / "cancel", app)
    other.reject()
    assert tags.find("Synthetic World") is None
    assert database.find_series("Synthetic World") is None


def test_stale_picker_stays_open_without_entering_bridge(tmp_path, app):
    dialog, tags, database = _picker(tmp_path, app, bare=True)
    try:
        tags.path.write_bytes(tags.path.read_bytes() + b"\n")
        dialog._accept_existing()
        assert not dialog.review_requested
        assert dialog.isVisible()
        assert "changed" in dialog.exact_status.text()
        assert database.find_series("Synthetic World") is None
    finally:
        dialog.close()


def test_existing_unlinked_source_name_offers_review_instead_of_duplicate(tmp_path, app):
    dialog, tags, database = _picker(tmp_path, app, unlinked=True)
    try:
        assert dialog.review_button.isVisible()
        assert not dialog.create_exact_button.isVisible()
        dialog.review_button.click()
        assert dialog.review_requested
        assert tags.find("Synthetic World") is None
        assert len(database.series) == 1
    finally:
        dialog.close()


def test_source_picker_restores_exact_removed_source_then_creates_record(tmp_path, app, monkeypatch):
    from qt_app.character_record_editor import CharacterSourcePickerDialog
    import qt_app.tag_identity_review as review_module
    tags, database, categories, _, _ = _setup(tmp_path)
    removed = tags.add_known_tag("Removed World", category="copyright_series")
    tags.tags.pop(removed.id)
    tags.removed_tag_ids.add(removed.id)
    tags._rebuild_lookup(); tags.save()
    monkeypatch.setattr(review_module, "confirm_removed_identity_restoration", lambda *_args, **_kwargs: True)
    dialog = CharacterSourcePickerDialog(
        tags, categories, service=CharacterRecordEditService(database, tags, categories),
        category_ids=categories.category_ids_for_role("character_source"),
        identity_recovery_resolver=lambda _stable_id: removed,
    )
    dialog.show(); dialog.search.setText("Removed World"); app.processEvents()
    try:
        assert dialog.create_exact_button.text() == "Review Removed Tag…"
        dialog._resolve_exact_search()
        source = database.find_series("Removed World")
        assert source is not None, dialog.exact_status.text()
        assert database.entity_tag_id("series", source.id) == removed.id
        assert dialog.selected_tag_id() == removed.id
    finally:
        dialog.close()


def test_character_creation_source_is_on_identity_and_cancel_preserves_source(tmp_path, app, monkeypatch):
    from PySide6.QtWidgets import QDialog
    from qt_app.character_record_editor import CharacterRecordEditorDialog, CharacterSourcePickerDialog
    tags, database, categories, _, _ = _setup(tmp_path)
    hero = tags.add_known_tag("Synthetic Hero", category="character_identity")
    tags.save()
    dialog = CharacterRecordEditorDialog(
        CharacterRecordEditService(database, tags, categories), tags, categories,
        kind="Characters", tag_id=hero.id, create=True,
    )
    dialog.show(); app.processEvents()
    def choose(picker):
        assert isinstance(picker, CharacterSourcePickerDialog)
        picker.search.setText("Synthetic World")
        picker._resolve_exact_search()
        return picker.result()
    monkeypatch.setattr(CharacterSourcePickerDialog, "exec", choose)
    try:
        assert dialog.tabs.currentWidget() == dialog.identity_page
        assert dialog.source_tags.isVisible()
        dialog.source_tags.add_button.click()
        assert dialog.source_tags.values() == (tags.find("Synthetic World").id,)
        assert dialog.name.text() == hero.display
        dialog.reject()
        assert dialog.result() == QDialog.Rejected
        assert database.find_character(hero.display) is None
        assert database.find_series("Synthetic World") is not None
    finally:
        dialog.close()
