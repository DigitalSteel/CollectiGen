from __future__ import annotations


def _qt_app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_batch_dialog_shows_partition_related_defaults_and_conflict_context(
    monkeypatch, tmp_path
):
    app = _qt_app(monkeypatch)
    from PySide6.QtCore import Qt

    from core import (
        ImageTagBatchImage,
        ImageTagBatchPreview,
        ImageTagBatchRelated,
        ImageTagConflict,
        RelatedTagSuggestion,
    )
    import qt_app.image_tag_batch_dialog as dialog_module

    monkeypatch.setattr(dialog_module.QTimer, "singleShot", lambda *_args: None)
    clean = tmp_path / "clean.png"
    present = tmp_path / "present.png"
    conflict_path = tmp_path / "conflict.png"
    missing = tmp_path / "missing.png"
    failed = tmp_path / "failed.png"
    conflict = ImageTagConflict(
        "rating",
        "Content rating conflict",
        "General and explicit cannot both describe one image.",
        ("general", "explicit"),
    )
    related_conflict = ImageTagConflict(
        "body",
        "Body-state conflict",
        "Body and no body cannot both describe one image.",
        ("body", "no body"),
    )
    mixed_suggestion = RelatedTagSuggestion(
        tag_id="tag_body",
        display="body",
        supporting_tag_id="tag_explicit",
        supporting_display="explicit",
        path_ids=("tag_explicit", "tag_body"),
        path_displays=("explicit", "body"),
        relation_kinds=("base",),
    )
    preview = ImageTagBatchPreview(
        "tag_explicit",
        "explicit",
        images=[
            ImageTagBatchImage(
                clean,
                "a",
                "will_add",
                related_suggestions={"mixed": mixed_suggestion},
                related_conflicts={"mixed": (related_conflict,)},
            ),
            ImageTagBatchImage(present, "b", "already_present"),
            ImageTagBatchImage(conflict_path, "c", "conflict", (conflict,)),
            ImageTagBatchImage(missing, "d", "unavailable"),
            ImageTagBatchImage(failed, "e", "failed", error="Unreadable sidecar"),
        ],
        related=[
            ImageTagBatchRelated(
                "safe",
                "tag_body",
                "body",
                "Base SDXL Tag",
                "explicit \u2192 body",
                "Image-wide",
                "Reviewed System Knowledge",
                eligible_images=2,
            ),
            ImageTagBatchRelated(
                "mixed",
                "tag_body",
                "body",
                "Base SDXL Tag",
                "explicit \u2192 body",
                "Image-wide",
                "Reviewed System Knowledge",
                eligible_images=1,
                blocked_images=1,
                conflict_images=1,
            ),
            ImageTagBatchRelated(
                "blocked",
                "tag_general",
                "general",
                "Also Means",
                "explicit \u2192 general",
                "Image-wide",
                "Reviewed System Knowledge",
                blocked_images=2,
                conflict_images=2,
            ),
        ],
    )
    dialog = dialog_module.ImageTagBatchDialog(
        object(),
        [clean, present, conflict_path, missing, failed],
        "tag_explicit",
    )
    dialog.show()
    app.processEvents()
    try:
        dialog._preview_ready(preview)
        app.processEvents()

        assert "Will add: 1" in dialog.summary.text()
        assert "Already present: 1" in dialog.summary.text()
        assert "Conflicts: 1" in dialog.summary.text()
        assert "Unavailable/stale: 1" in dialog.summary.text()
        assert "Failed: 1" in dialog.summary.text()
        assert dialog.apply_button.isEnabled()
        assert dialog.review_button.isEnabled()
        assert dialog.related.topLevelItem(0).checkState(0) == Qt.Unchecked
        assert dialog.related.topLevelItem(1).checkState(0) == Qt.Unchecked
        assert not dialog.related.topLevelItem(1).isDisabled()
        assert dialog.related.topLevelItem(2).checkState(0) == Qt.Unchecked
        assert dialog.related.topLevelItem(2).isDisabled()
        assert dialog.selected_related_keys() == ()

        dialog.related.topLevelItem(0).setCheckState(0, Qt.Checked)
        dialog.related.topLevelItem(1).setCheckState(0, Qt.Checked)
        app.processEvents()

        assert dialog.selected_related_keys() == ("safe", "mixed")
        context = dialog.conflict_review_context()
        assert context[str(clean)]["proposals"] == (
            {
                "tag_id": "tag_body",
                "display": "body",
                "conflicts": (related_conflict,),
                "owner_id": "",
                "owner_group": "",
                "suggestion": mixed_suggestion,
            },
        )
        assert context[str(conflict_path)] == {
            "proposals": (
                {
                    "tag_id": "tag_explicit",
                    "display": "explicit",
                    "conflicts": (conflict,),
                    "owner_id": "",
                    "owner_group": "",
                    "suggestion": None,
                },
            ),
            "primary_tag_id": "tag_explicit",
            "primary_display": "explicit",
            "conflicts": (conflict,),
        }
    finally:
        dialog.close()
        app.processEvents()


def test_gallery_add_tag_signal_uses_the_selected_scope(monkeypatch, tmp_path):
    _qt_app(monkeypatch)
    from pathlib import Path

    from qt_app.gallery import ImageCardGrid

    first = tmp_path / "first.png"
    second = tmp_path / "second.png"
    grid = ImageCardGrid()
    emitted = []
    grid.add_tag_requested.connect(emitted.append)
    grid._all_selected = {str(first), str(second)}

    grid._add_tag(str(first), "selected")
    grid._add_tag(str(first), "this")

    assert set(emitted[0]) == {Path(first), Path(second)}
    assert emitted[1] == [Path(first)]


def test_selected_image_tag_picker_can_create_an_exact_reusable_identity(
    monkeypatch, tmp_path
):
    app = _qt_app(monkeypatch)
    from PySide6.QtWidgets import QDialog

    from core import CategoryRegistry, ConfirmedTagIdentityService, TagDatabase
    from core.paths import DEFAULTS_DIR
    from qt_app.tag_relationship_editor import TagReferencePickerDialog

    knowledge = TagDatabase(tmp_path / "tags.json")
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json"
    )
    dialog = TagReferencePickerDialog(
        knowledge,
        categories,
        title="Add SDXL Tag to 1 Image(s)",
        allow_identity_creation=True,
        identity_source="selected_image_batch_confirmation",
        identity_service=ConfirmedTagIdentityService(knowledge),
    )
    dialog.show()
    app.processEvents()
    try:
        dialog.search.setText("amity blight")
        app.processEvents()

        assert dialog.model.total_count == 0
        assert not dialog.choose_button.isEnabled()
        assert dialog.create_exact_button.isVisible()
        assert dialog.create_exact_button.isEnabled()
        assert "saves System Knowledge independently" in dialog.identity_notice.text()
        assert "No reusable identity exactly matches" in dialog.exact_status.text()

        monkeypatch.setattr(
            dialog, "_confirm_identity_creation", lambda _value: True
        )
        dialog._resolve_exact_search()

        created = knowledge.find("amity blight")
        assert created is not None
        assert created.category == "uncategorized"
        assert (
            created.provenance[-1]["source"]
            == "selected_image_batch_confirmation"
        )
        assert knowledge.path.is_file()
        assert dialog.result() == QDialog.Accepted
        assert dialog.selected_tag_id() == created.id
    finally:
        dialog.close()
        app.processEvents()


def test_role_bounded_tag_picker_creates_in_role_and_blocks_wrong_role_duplicate(
    monkeypatch, tmp_path,
):
    app = _qt_app(monkeypatch)
    from PySide6.QtWidgets import QDialog

    from core import CategoryRegistry,ConfirmedTagIdentityService,TagDatabase
    from core.paths import DEFAULTS_DIR
    from qt_app.tag_relationship_editor import TagReferencePickerDialog

    knowledge = TagDatabase(tmp_path / "tags.json")
    knowledge.add_known_tag("Wrong Role Hero", category="action")
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json"
    )
    dialog = TagReferencePickerDialog(
        knowledge,
        categories,
        category_ids=("character_identity",),
        allow_identity_creation=True,
        identity_category_id="character_identity",
        identity_service=ConfirmedTagIdentityService(knowledge),
    )
    dialog.show()
    app.processEvents()
    try:
        dialog.search.setText("New Role Hero")
        app.processEvents()
        assert dialog.create_exact_button.isVisible()
        assert "Character Identity" in dialog.exact_status.text()

        monkeypatch.setattr(dialog, "_confirm_identity_creation", lambda _value: True)
        dialog._resolve_exact_search()

        created = knowledge.find("New Role Hero")
        assert created is not None and created.category == "character_identity"
        assert dialog.created_tag_ids() == (created.id,)
        assert dialog.result() == QDialog.Accepted
    finally:
        dialog.close()
        app.processEvents()

    blocked = TagReferencePickerDialog(
        knowledge,
        categories,
        category_ids=("character_identity",),
        allow_identity_creation=True,
        identity_category_id="character_identity",
        identity_service=ConfirmedTagIdentityService(knowledge),
    )
    blocked.show()
    app.processEvents()
    try:
        blocked.search.setText("Wrong Role Hero")
        app.processEvents()

        assert blocked.model.total_count == 0
        assert not blocked.create_exact_button.isVisible()
        assert "outside the required role-compatible Categories" in blocked.exact_status.text()
        assert len([tag for tag in knowledge.tags.values() if tag.display == "Wrong Role Hero"]) == 1
    finally:
        blocked.close()
        app.processEvents()


def test_selected_image_tag_picker_reuses_an_exact_alias_without_creation(
    monkeypatch, tmp_path
):
    app = _qt_app(monkeypatch)
    from core import CategoryRegistry, ConfirmedTagIdentityService, TagDatabase
    from core.paths import DEFAULTS_DIR
    from qt_app.tag_relationship_editor import TagReferencePickerDialog

    knowledge = TagDatabase(tmp_path / "tags.json")
    record = knowledge.add_known_tag(
        "Amity Blight", category="character_identity"
    )
    record.aliases = ["Amity"]
    knowledge._rebuild_lookup()
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json"
    )
    dialog = TagReferencePickerDialog(
        knowledge,
        categories,
        allow_identity_creation=True,
        identity_service=ConfirmedTagIdentityService(knowledge),
    )
    dialog.show()
    app.processEvents()
    try:
        dialog.search.setText("Amity")
        app.processEvents()

        assert dialog.model.total_count == 1
        assert dialog.selected_tag_id() == record.id
        assert not dialog.create_exact_button.isVisible()
        assert dialog.choose_button.isEnabled()
        assert not knowledge.path.exists()
    finally:
        dialog.close()
        app.processEvents()


def test_selected_image_tag_picker_cancels_creation_or_restores_a_tombstone(
    monkeypatch, tmp_path
):
    app = _qt_app(monkeypatch)
    from core import CategoryRegistry, ConfirmedTagIdentityService, TagDatabase
    from core.paths import DEFAULTS_DIR
    from qt_app.tag_relationship_editor import TagReferencePickerDialog

    knowledge = TagDatabase(tmp_path / "tags.json")
    recovery_record = knowledge.add_known_tag(
        "removed exact tag", category="character_identity"
    )
    recovery_record.aliases = ["removed character"]
    knowledge.tags.pop(recovery_record.id)
    knowledge.removed_tag_ids.add(recovery_record.id)
    knowledge._rebuild_lookup()
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json"
    )
    dialog = TagReferencePickerDialog(
        knowledge,
        categories,
        allow_identity_creation=True,
        identity_service=ConfirmedTagIdentityService(knowledge),
        identity_recovery_resolver=lambda stable_id: (
            recovery_record if stable_id == recovery_record.id else None
        ),
    )
    dialog.show()
    app.processEvents()
    try:
        dialog.search.setText("cancelled exact tag")
        monkeypatch.setattr(
            dialog, "_confirm_identity_creation", lambda _value: False
        )
        dialog._resolve_exact_search()

        assert knowledge.find("cancelled exact tag") is None
        assert not knowledge.path.exists()

        dialog.search.setText("removed exact tag")
        app.processEvents()

        assert dialog.create_exact_button.text() == "Review Removed Tag…"
        assert "matches removed stable identity" in dialog.exact_status.text()
        monkeypatch.setattr(
            dialog, "_confirm_identity_restoration", lambda _entry: True
        )
        dialog._resolve_exact_search()

        restored = knowledge.find("removed exact tag")
        assert restored is not None
        assert restored.id == "removed_exact_tag"
        assert restored.category == "character_identity"
        assert restored.aliases == ["removed character"]
        assert restored.provenance[-1]["action"] == "restore_confirmed_tag_identity"
        assert recovery_record.id not in knowledge.removed_tag_ids
        assert knowledge.path.exists()
    finally:
        dialog.close()
        app.processEvents()


def test_ingest_and_dataset_batch_actions_enable_exact_identity_creation(
    monkeypatch, tmp_path
):
    _qt_app(monkeypatch)
    from types import SimpleNamespace
    from PySide6.QtWidgets import QDialog

    import qt_app.dataset_page as dataset_module
    import qt_app.ingest_page as ingest_module

    captures = []

    class Picker:
        def __init__(self, *_args, **kwargs):
            captures.append(kwargs)

        def exec(self):
            return QDialog.Accepted

        @staticmethod
        def selected_tag_id():
            return "tag_exact"

    class BatchDialog:
        review_requested = False

        def __init__(self, *_args, **_kwargs):
            pass

        @staticmethod
        def exec():
            return QDialog.Accepted

        @staticmethod
        def changed_paths():
            return ()

    shared = dict(
        state=SimpleNamespace(knowledge=object()),
        categories=object(),
        conflicts=object(),
        characters=object(),
        pool=object(),
        current_path=None,
    )
    monkeypatch.setattr(ingest_module, "TagReferencePickerDialog", Picker)
    monkeypatch.setattr(ingest_module, "ImageTagBatchDialog", BatchDialog)
    monkeypatch.setattr(ingest_module, "ImageTagBatchService", lambda *_args, **_kwargs: object())
    ingest_module.IngestPage.add_tag_to_images(
        SimpleNamespace(**shared), [tmp_path / "ingest.png"]
    )

    monkeypatch.setattr(dataset_module, "TagReferencePickerDialog", Picker)
    monkeypatch.setattr(dataset_module, "ImageTagBatchDialog", BatchDialog)
    monkeypatch.setattr(dataset_module, "ImageTagBatchService", lambda *_args, **_kwargs: object())
    monkeypatch.setattr(
        dataset_module.DatasetPage,
        "_storage_scope_ready",
        staticmethod(lambda *_args, **_kwargs: True),
    )
    dataset_module.DatasetPage.add_tag_to_images(
        SimpleNamespace(**shared), [tmp_path / "dataset.png"]
    )

    assert len(captures) == 2
    assert all(item["allow_identity_creation"] is True for item in captures)
    assert all(
        item["identity_source"] == "selected_image_batch_confirmation"
        for item in captures
    )


def test_dataset_focused_review_restores_removed_target_before_image_decisions(
    monkeypatch,tmp_path,
):
    app=_qt_app(monkeypatch)
    from types import SimpleNamespace
    from PySide6.QtWidgets import QWidget
    from core import TagDatabase
    import qt_app.dataset_page as dataset_module
    import qt_app.tag_identity_review as review_module

    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.removed_tag_ids.add("amity_blight"); knowledge._rebuild_lookup()
    page=QWidget(); page.state=SimpleNamespace(knowledge=knowledge)
    page._confirm_focused_identity_creation=lambda _value:True
    monkeypatch.setattr(
        review_module,"confirm_removed_identity_restoration",
        lambda *_args,**_kwargs:True,
    )
    try:
        target=dataset_module.DatasetPage._resolve_focused_review_target(
            page,"amity blight",
        )

        restored=knowledge.find("amity blight")
        assert target=="amity blight"
        assert restored is not None and restored.id=="amity_blight"
        assert restored.provenance[-1]["source"]==(
            "dataset_focused_review_confirmation"
        )

        knowledge.tags.pop("luz_noceda",None)
        knowledge.removed_tag_ids.add("luz_noceda"); knowledge._rebuild_lookup()
        monkeypatch.setattr(
            review_module,"confirm_removed_identity_restoration",
            lambda *_args,**_kwargs:False,
        )
        assert dataset_module.DatasetPage._resolve_focused_review_target(
            page,"luz noceda",
        ) is None
        assert knowledge.find("luz noceda") is None
        assert "luz_noceda" in knowledge.removed_tag_ids
    finally:
        page.close(); app.processEvents()


def test_batch_conflict_review_saves_image_knowledge_only(monkeypatch, tmp_path):
    app = _qt_app(monkeypatch)
    from PySide6.QtWidgets import QDialog

    from core import (
        CharacterDatabase,
        ImageRecord,
        ImageTagConflict,
        TagDatabase,
    )
    import qt_app.image_data_editor as editor_module

    class _MetadataMustNotRun:
        def __init__(self, *_args, **_kwargs):
            pass

        def is_available(self):
            raise AssertionError("Metadata reconciliation must not run")

    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", tmp_path / "categories.json")
    monkeypatch.setattr(editor_module, "MetadataSyncService", _MetadataMustNotRun)
    image = tmp_path / "sample.png"
    image.write_bytes(b"not a rendered preview")
    caption = image.with_suffix(".txt")
    caption.write_bytes(b"unchanged training projection")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["general"]
    record.modified = True
    record.save_sidecar(force=True)
    monkeypatch.setattr(
        record,
        "export_caption",
        lambda **_kwargs: (_ for _ in ()).throw(
            AssertionError("Caption export must not run")
        ),
    )
    knowledge = TagDatabase(tmp_path / "tags.json")
    knowledge.add_known_tag("general", category="rating")
    explicit = knowledge.add_known_tag("explicit", category="rating")
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    context = {
        "primary_tag_id": explicit.id,
        "primary_display": explicit.display,
        "conflicts": (
            ImageTagConflict(
                "rating",
                "Content rating conflict",
                "General and explicit conflict.",
                ("general", "explicit"),
            ),
        ),
    }
    editor = editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
        batch_conflict_context=context,
        image_knowledge_only=True,
    )
    editor.show()
    app.processEvents()
    try:
        assert editor.pending_tags_group.isAncestorOf(
            editor.batch_conflict_panel
        )
        assert editor.batch_conflict_panel.isVisibleTo(editor)
        editor._stage_batch_conflict_tag()
        assert editor._save_record()
        assert set(ImageRecord(image).annotation.sdxl_tags) == {
            "general",
            "explicit",
        }
        assert caption.read_bytes() == b"unchanged training projection"
    finally:
        editor.done(QDialog.Rejected)
        app.processEvents()
