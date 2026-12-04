"""Synthetic guided owner-evidence to canonical Generation Setup UI."""
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest

from core.annotation import CharacterAnnotation, ImageAnnotation
from core.generation_recipes import load_recipe
from core.generation_character_suggestions import qualified_look_relationship_ids
from core.image_record import _path_fingerprint
from core.knowledge_relationships import (
    SCOPED_CONSTRAINT, KnowledgeRelationship, KnowledgeRelationshipRegistry,
    RelationshipEndpoint,
)
from core.relationship_evaluator import RelationshipEvaluator
from qt_app.generation_character_setup_dialog import CharacterOutfitSetupDialog


class _Jobs:
    def __init__(self):
        self.calls = 0

    def submit_observed(self, _name, call, listener, **_kwargs):
        self.calls += 1
        job = SimpleNamespace(id=f"job-{self.calls}", state="queued", result=None,
                              error="", cancel_requested=False, update=lambda *_args: None)
        try:
            job.result = call(job)
            job.state = "complete"
        except Exception as exc:
            job.error = str(exc)
            job.state = "failed"
        listener(job)
        return job, ""


class _Index:
    def __init__(self, path):
        self.paths = tuple(path) if isinstance(path, (tuple, list)) else (path,)
        self.token = ("synthetic", 1)

    def evidence_snapshot_token(self):
        return self.token

    def all_records(self):
        return tuple(SimpleNamespace(path=str(path), sidecar_exists=True)
                     for path in self.paths)

    def connect(self):
        return SimpleNamespace(close=lambda: None)

    def get_if_fresh(self, _path, _db):
        return True


class _Dataset:
    scope_library_ids = ("library-a",)

    def __init__(self, path):
        self.index = _Index(path)

    def scoped_profile_managers(self):
        return ((SimpleNamespace(stable_id="library-a", name="Portraits"), object()),)

    def library_availability(self, _library_id):
        return "current"

    def identity_for_path(self, path):
        return SimpleNamespace(library_id="library-a", key="library-a:" + Path(path).name)

    def storage_availability(self, _path):
        return SimpleNamespace(readable=True)


def _source(tmp_path):
    path = tmp_path / "portrait.png"
    path.write_bytes(b"synthetic pixels")
    annotation = ImageAnnotation(
        image=path.name,
        characters=[CharacterAnnotation(slot=1, character_id="selene",
                                        tags={"appearance": ["silver hair", "blue eyes"]})],
        sdxl_tags=["Selene"],
        plain_language=["A portrait in a garden"],
        file_identity={"sha256": "a" * 64},
    )
    sidecar = path.with_suffix(".tags.json")
    sidecar.write_text(json.dumps(annotation.to_dict()), encoding="utf-8")
    return path, sidecar


def _dialog(qt_test_scope, tmp_path, path):
    return qt_test_scope.show(CharacterOutfitSetupDialog(
        _Jobs(), tmp_path / "saved", dataset=_Dataset(path),
        owner_kind="character", owner_id="selene", owner_name="Selene",
        representative_names=("Selene",), parent=None,
    ), size=(980, 820))


def _show_task(dialog, title):
    index = next(index for index in range(dialog.task_tabs.count())
                 if dialog.task_tabs.tabText(index) == title)
    assert dialog.task_tabs.isTabVisible(index)
    tab = dialog.task_tabs.tabBar()
    QTest.mouseClick(tab, Qt.LeftButton, pos=tab.tabRect(index).center())
    assert dialog.task_tabs.currentIndex() == index
    return dialog.task_tabs.widget(index)


def _saved_owner_dialog(qt_test_scope, tmp_path, owner_kind, *, dataset=None,
                        with_details=True):
    from core.character_database import CharacterDatabase

    profile = tmp_path / "profile"
    characters = CharacterDatabase(profile)
    if owner_kind == "character":
        owner = characters.add_character(
            "Selene", sdxl_tags=["silver hair", "blue eyes"] if with_details else None,
            plain_language=["A traveler beside a lake"] if with_details else None,
        )
    else:
        owner = characters.add_outfit(
            "Travel Coat", sdxl_tags=["blue travel coat", "red scarf"] if with_details else None,
            plain_language=["Embroidered sleeves in winter"] if with_details else None,
        )
    dialog = qt_test_scope.show(CharacterOutfitSetupDialog(
        _Jobs(), tmp_path / "saved", dataset=dataset,
        owner_kind=owner_kind, owner_id=owner.id, owner_name=owner.name,
        authority_paths=(characters.characters_path, characters.outfits_path,
                         characters.relationship_path, profile / "tags.json"),
    ), size=(980, 820))
    return dialog, characters, owner


@pytest.mark.parametrize("owner_kind,expected_kind,expected_text", (
    ("character", "character", "silver hair"),
    ("outfit", "outfit", "blue travel coat"),
))
def test_saved_owner_details_work_without_image_library(
    qt_test_scope, tmp_path, owner_kind, expected_kind, expected_text,
):
    dialog, characters, owner = _saved_owner_dialog(qt_test_scope, tmp_path, owner_kind)
    source_path = (characters.characters_path if owner_kind == "character"
                   else characters.outfits_path)
    original = source_path.read_bytes()
    assert dialog.saved_group.isVisible()
    assert not dialog.task_tabs.isTabVisible(1)
    assert dialog.library_tree.topLevelItemCount() == 0
    assert not dialog.part_fields[expected_kind].isVisible()
    rows = [dialog.saved_tree.topLevelItem(index)
            for index in range(dialog.saved_tree.topLevelItemCount())]
    assert len(rows) == 3
    assert all(row.checkState(0) == Qt.Unchecked for row in rows)
    first = next(row for row in rows if row.text(1) == expected_text)
    first.setCheckState(0, Qt.Checked)
    assert dialog.use_saved_button.isEnabled()
    QTest.mouseClick(dialog.use_saved_button, Qt.LeftButton)
    assert dialog.part_fields[expected_kind].text() == expected_text
    assert dialog.task_tabs.currentWidget() is dialog.edit_scroll
    dialog.part_fields[expected_kind].setText(expected_text + ", authored detail")
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": expected_kind, "text": expected_text + ", authored detail"},
    ]
    assert source_path.read_bytes() == original


def test_empty_owner_without_library_keeps_manual_setup_available(qt_test_scope, tmp_path):
    dialog, _characters, _owner = _saved_owner_dialog(
        qt_test_scope, tmp_path, "character", with_details=False,
    )
    assert dialog.task_tabs.isTabVisible(0)
    assert dialog.saved_tree.topLevelItemCount() == 0
    assert not dialog.task_tabs.isTabVisible(1)
    assert dialog.task_tabs.currentWidget() is dialog.edit_scroll
    dialog.part_fields["character"].setText("my authored character detail")
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "character", "text": "my authored character detail"},
    ]


def test_changed_saved_owner_holds_save_until_explicit_refresh(qt_test_scope, tmp_path):
    from core.character_database import CharacterDatabase

    dialog, characters, owner = _saved_owner_dialog(qt_test_scope, tmp_path, "character")
    first = dialog.saved_tree.topLevelItem(0)
    first.setCheckState(0, Qt.Checked)
    QTest.mouseClick(dialog.use_saved_button, Qt.LeftButton)
    field = dialog.part_fields["character"]
    field.setText("silver hair, my blue ribbon")
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    current = CharacterDatabase(characters.data_dir)
    current.characters[owner.id].plain_language.append("A newly reviewed description")
    current.save()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is None
    assert dialog.refresh_saved_button.isVisible()
    assert "Refresh Saved Details" in dialog.status.text()
    assert field.text() == "silver hair, my blue ribbon"
    QTest.mouseClick(dialog.refresh_saved_button, Qt.LeftButton)
    assert field.text() == "silver hair, my blue ribbon"
    assert dialog.saved_tree.topLevelItemCount() == 4
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None


def test_unreadable_owner_refresh_blocks_review_until_restored(qt_test_scope, tmp_path):
    dialog, characters, _owner = _saved_owner_dialog(qt_test_scope, tmp_path, "character")
    path = characters.characters_path
    original = path.read_bytes()
    path.write_text("{ damaged synthetic owner", encoding="utf-8")
    dialog.refresh_saved_details()
    assert not dialog._saved_owner_ready
    assert dialog.refresh_saved_button.isVisible()
    dialog.part_fields["character"].setText("authored blue ribbon")
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert not dialog.save_button.isEnabled()
    assert "Refresh Saved Details" in dialog.status.text()
    path.write_bytes(original)
    QTest.mouseClick(dialog.refresh_saved_button, Qt.LeftButton)
    assert dialog._saved_owner_ready
    assert dialog.part_fields["character"].text() == "authored blue ribbon"
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()


@pytest.mark.parametrize("theme", ("dark", "light"))
def test_saved_and_image_details_remain_distinct_and_changed_image_holds_save(
    qt_test_scope, tmp_path, theme,
):
    capture_root = os.environ.get("COLLECTIGEN_SAVED_OWNER_MIXED_CAPTURE_DIR")
    captures = []
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, theme, False)
        output = claim_output_directory(Path(capture_root) / theme)
        visual.OUTPUT = output

    def capture(dialog, name):
        if capture_root:
            captures.append(visual.capture(qt_test_scope.app, dialog, name, 980, 820))

    path, sidecar = _source(tmp_path)
    dialog, _characters, _owner = _saved_owner_dialog(
        qt_test_scope, tmp_path, "character", dataset=_Dataset(path),
    )
    assert dialog.saved_group.isVisible()
    assert dialog.task_tabs.isTabVisible(1)
    assert not dialog.image_panel.isVisible()
    capture(dialog, "01_saved_details_first")
    saved = next(dialog.saved_tree.topLevelItem(index)
                 for index in range(dialog.saved_tree.topLevelItemCount())
                 if dialog.saved_tree.topLevelItem(index).text(1) == "blue eyes")
    saved.setCheckState(0, Qt.Checked)
    QTest.mouseClick(dialog.use_saved_button, Qt.LeftButton)
    assert dialog.part_fields["character"].text() == "blue eyes"
    _show_task(dialog, "Image Suggestions")
    assert dialog.find_button.isVisible()
    capture(dialog, "02_optional_image_scope")
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    image_detail = _choose(dialog, "silver hair")
    assert image_detail.text(2) == "1/1"
    assert saved.text(2) == "Saved tag"
    dialog.image_scroll.ensureWidgetVisible(dialog.use_details_button)
    qt_test_scope.app.processEvents()
    assert dialog.use_details_button.isEnabled()
    assert dialog.use_details_button.isVisible()
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    assert dialog.part_fields["character"].text() == "blue eyes, silver hair"
    capture(dialog, "03_combined_authored_text")
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    sidecar.write_bytes(sidecar.read_bytes() + b" ")
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is None
    assert "refresh suggestions" in dialog.status.text()
    assert dialog.part_fields["character"].text() == "blue eyes, silver hair"
    capture(dialog, "04_changed_image_hold")
    if capture_root:
        assert all(not report["issues"] for report in captures)
        from tools.test_evidence import build_test_evidence
        from version import VERSION
        (output / "report.json").write_text(json.dumps({
            "route": "Character saved details > optional image suggestions > changed-source hold",
            "theme": theme, "captures": captures,
            "provenance": build_test_evidence(Path(__file__).resolve().parents[1], VERSION, Path(__file__)),
        }, indent=2), encoding="utf-8")
        if theme == "light":
            apply_theme(qt_test_scope.app, "dark", False)


def test_copied_image_text_needs_fresh_review_after_scope_change(qt_test_scope, tmp_path):
    path, _sidecar = _source(tmp_path)
    dialog = _dialog(qt_test_scope, tmp_path, path)
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    _choose(dialog, "silver hair")
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    field = dialog.part_fields["character"]
    assert field.text() == "silver hair"
    library = dialog.library_tree.topLevelItem(0)
    library.setCheckState(0, Qt.Unchecked)
    assert dialog._source_capture is None
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert not dialog.save_button.isEnabled()
    assert "fresh Find Suggested Details" in dialog.status.text()
    assert field.text() == "silver hair"
    library.setCheckState(0, Qt.Checked)
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()


def test_optional_image_scan_does_not_bind_record_only_save(qt_test_scope, tmp_path):
    path, sidecar = _source(tmp_path)
    dialog, _characters, _owner = _saved_owner_dialog(
        qt_test_scope, tmp_path, "character", dataset=_Dataset(path),
    )
    saved = next(dialog.saved_tree.topLevelItem(index)
                 for index in range(dialog.saved_tree.topLevelItemCount())
                 if dialog.saved_tree.topLevelItem(index).text(1) == "blue eyes")
    saved.setCheckState(0, Qt.Checked)
    QTest.mouseClick(dialog.use_saved_button, Qt.LeftButton)
    _show_task(dialog, "Image Suggestions")
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    assert dialog._source_capture is not None and not dialog._image_details_used
    sidecar.write_bytes(sidecar.read_bytes() + b" ")
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "character", "text": "blue eyes"},
    ]


def _choose(dialog, text):
    item = next(dialog.suggestion_tree.topLevelItem(index)
                for index in range(dialog.suggestion_tree.topLevelItemCount())
                if dialog.suggestion_tree.topLevelItem(index).text(1) == text)
    dialog.suggestion_tree.setCurrentItem(item)
    item.setCheckState(0, Qt.Checked)
    return item


def test_guided_starter_selects_coobserved_appearance_without_changing_sources(
    qt_test_scope, tmp_path,
):
    first, first_sidecar = _source(tmp_path)
    second = tmp_path / "second.png"
    second.write_bytes(b"other synthetic pixels")
    second_payload = json.loads(first_sidecar.read_text(encoding="utf-8"))
    second_payload["image"] = second.name
    second_payload["file_identity"]["sha256"] = "b" * 64
    second_sidecar = second.with_suffix(".tags.json")
    second_sidecar.write_text(json.dumps(second_payload), encoding="utf-8")
    originals = first_sidecar.read_bytes(), second_sidecar.read_bytes()
    dialog = _dialog(qt_test_scope, tmp_path, (first, second))
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    assert dialog.starter_panel.isVisible()
    assert dialog.individual_toggle.isVisible()
    assert not dialog.individual_panel.isVisible()
    assert "2/2 eligible images" in dialog.starter_summary.text()
    assert [dialog.starter_tree.topLevelItem(index).text(1)
            for index in range(dialog.starter_tree.topLevelItemCount())] == [
                "blue eyes", "silver hair",
            ]
    dialog.starter_tree.topLevelItem(0).setCheckState(0, Qt.Unchecked)
    dialog.starter_tree.topLevelItem(1).setCheckState(0, Qt.Unchecked)
    assert not dialog.use_starter_button.isEnabled()
    dialog.starter_tree.topLevelItem(1).setCheckState(0, Qt.Checked)
    dialog.image_scroll.ensureWidgetVisible(dialog.use_starter_button)
    qt_test_scope.app.processEvents()
    QTest.mouseClick(dialog.use_starter_button, Qt.LeftButton)
    assert dialog.part_fields["character"].text() == "silver hair"
    assert dialog.task_tabs.currentWidget() is dialog.edit_scroll
    assert (first_sidecar.read_bytes(), second_sidecar.read_bytes()) == originals
    _show_task(dialog, "Image Suggestions")
    QTest.mouseClick(dialog.individual_toggle, Qt.LeftButton)
    assert dialog.suggestion_tree.isVisible()
    assert dialog.part_fields["character"].text() == "silver hair"
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    first_sidecar.write_bytes(originals[0] + b" ")
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is None
    assert "refresh suggestions" in dialog.status.text()
    assert dialog.part_fields["character"].text() == "silver hair"


def test_guided_character_suggestion_saves_selected_text_without_source_write(qt_test_scope, tmp_path):
    path, sidecar = _source(tmp_path)
    original = sidecar.read_bytes()
    dialog = _dialog(qt_test_scope, tmp_path, path)
    assert dialog.heading.text() == "Make a reusable setup from Character: Selene"
    assert dialog.heading.textFormat() == Qt.PlainText
    assert dialog.library_tree.topLevelItem(0).checkState(0) == Qt.Checked
    assert dialog.name.isVisible()
    assert dialog.task_tabs.isTabVisible(2)
    assert not dialog.part_fields["character"].isVisible()
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    assert dialog.suggestion_tree.isVisible()
    assert "1 eligible image reviewed" in dialog.suggestion_status.text()
    assert dialog.coverage_toggle.isVisible() and not dialog.coverage_details.isVisible()
    QTest.mouseClick(dialog.coverage_toggle, Qt.LeftButton)
    assert "1 with direct owner assignments" in dialog.coverage_details.text()
    QTest.mouseClick(dialog.coverage_toggle, Qt.LeftButton)
    assert not dialog.coverage_details.isVisible()
    owner = _choose(dialog, "silver hair")
    assert owner.text(2) == "1/1"
    assert owner.text(3) == "Assigned to this Character"
    assert owner.text(4) == "Character traits"
    assert not dialog.destination_choice.isEnabled()
    assert not dialog.destination_choice.isVisible()
    QTest.mouseClick(dialog.evidence_toggle, Qt.LeftButton)
    assert dialog.evidence.isVisible()
    assert "Per-image assignment" in dialog.evidence.toPlainText()
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    assert dialog.task_tabs.currentWidget() is dialog.edit_scroll
    assert dialog.part_fields["character"].isVisible()
    assert dialog.part_fields["character"].text() == "silver hair"
    QTest.mouseClick(dialog.advanced_toggle, Qt.LeftButton)
    assert dialog.choose_checkpoint.isVisible() and dialog.part_fields["outfit"].isVisible()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "character", "text": "silver hair"},
    ]
    assert str(path) not in dialog.saved_path.read_text(encoding="utf-8")
    assert sidecar.read_bytes() == original


def test_organizer_owner_setup_exports_only_from_eligible_current_scope(qt_test_scope, tmp_path, monkeypatch):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox
    from suite_core.media_organizer.entry import make_window_type

    path, sidecar = _source(tmp_path)
    original = sidecar.read_bytes()
    dataset = _Dataset(path)
    eligible = SimpleNamespace(stable_id="library-a", name="Portraits", root=str(tmp_path), role="network_shared")
    restricted = SimpleNamespace(stable_id="private", name="Restricted", root="unused", role="local_only")
    dataset.scoped_profile_managers = lambda: ((eligible, None), (restricted, None))
    storage = tmp_path / "saved"
    dialog = qt_test_scope.show(CharacterOutfitSetupDialog(
        _Jobs(), storage, dataset=dataset, owner_kind="character", owner_id="selene",
        owner_name="Selene", representative_names=("Selene",), transfer_only=True,
    ), size=(980, 820))
    assert dialog.library_tree.topLevelItemCount() == 1
    item = dialog.library_tree.topLevelItem(0)
    assert item.checkState(0) == Qt.Unchecked
    item.setCheckState(0, Qt.Checked)
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    _choose(dialog, "silver hair")
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None
    saved = dialog.saved_path.read_bytes()

    host = qt_test_scope.show(QMainWindow())
    organizer = make_window_type(QMainWindow, current_application=lambda: qt_test_scope.app)
    output = tmp_path / "transfer.json"
    def confirm_export():
        review = qt_test_scope.app.activeModalWidget()
        assert review.windowTitle() == "Review Setup Export for Manager"
        assert review.format.count() == 1 and not review.include_prompts.isChecked()
        review.include_prompts.setChecked(True)
        QTest.mouseClick(review.export_button, Qt.LeftButton)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_args, **_kwargs: (str(output), ""))
    QTimer.singleShot(0, confirm_export)
    organizer.export_character_outfit_setup_for_manager(host, dialog, storage)
    assert load_recipe(output)["prompt_parts"] == [{"kind": "character", "text": "silver hair"}]
    assert str(path) not in output.read_text(encoding="utf-8")

    eligible.role = "local_only"
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _parent, _title, text: warnings.append(text))
    organizer.export_character_outfit_setup_for_manager(host, dialog, storage)
    assert warnings and "library scope" in warnings[-1]
    assert dialog.saved_path.read_bytes() == saved and sidecar.read_bytes() == original


def test_selected_detail_is_not_lost_inside_authored_substring(qt_test_scope, tmp_path):
    path, sidecar = _source(tmp_path)
    original = sidecar.read_bytes()
    dialog = _dialog(qt_test_scope, tmp_path, path)
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    _choose(dialog, "silver hair")
    field = dialog.part_fields["character"]
    field.setText("silver hairband")
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    assert field.text() == "silver hairband, silver hair"
    assert "were copied" in dialog.status.text()
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    assert field.text() == "silver hairband, silver hair"
    assert "already in" in dialog.status.text()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "character", "text": "silver hairband, silver hair"},
    ]
    assert sidecar.read_bytes() == original


def test_selected_detail_matches_complete_authored_entry_not_case_or_spacing(qt_test_scope, tmp_path):
    path, _sidecar = _source(tmp_path)
    dialog = _dialog(qt_test_scope, tmp_path, path)
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    _choose(dialog, "silver hair")
    field = dialog.part_fields["character"]
    field.setText("SILVER   HAIR, blue eyes")
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    assert field.text() == "SILVER   HAIR, blue eyes"
    assert "already in" in dialog.status.text()


def test_recurring_clothing_group_is_explicit_editable_and_saved_without_source_change(qt_test_scope, tmp_path):
    first, first_sidecar = _source(tmp_path)
    first_data = json.loads(first_sidecar.read_text(encoding="utf-8"))
    first_data["characters"][0]["tags"]["clothing"] = ["blue coat", "silver trim"]
    first_sidecar.write_text(json.dumps(first_data), encoding="utf-8")
    second = tmp_path / "second.png"
    second.write_bytes(b"synthetic pixels two")
    second_data = json.loads(json.dumps(first_data))
    second_data["image"] = second.name
    second_data["file_identity"] = {"sha256": "b" * 64}
    second.with_suffix(".tags.json").write_text(json.dumps(second_data), encoding="utf-8")
    original = first_sidecar.read_bytes()
    dialog = _dialog(qt_test_scope, tmp_path, (first, second))
    assert not dialog.clothing_group_panel.isVisible()
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    assert dialog.clothing_group_panel.isVisible()
    assert dialog.clothing_group_choice.count() == 2
    assert not dialog.use_clothing_group_button.isEnabled()
    dialog.clothing_group_choice.setCurrentIndex(1)
    assert dialog.use_clothing_group_button.isEnabled()
    assert "2/2 images" in dialog.clothing_group_choice.currentText()
    dialog.part_fields["outfit"].setText("my existing scarf")
    QTest.mouseClick(dialog.use_clothing_group_button, Qt.LeftButton)
    assert dialog.task_tabs.currentWidget() is dialog.edit_scroll
    assert dialog.part_fields["outfit"].text() == "my existing scarf, blue coat, silver trim"
    QTest.mouseClick(dialog.use_clothing_group_button, Qt.LeftButton)
    assert dialog.part_fields["outfit"].text() == "my existing scarf, blue coat, silver trim"
    QTest.mouseClick(dialog.focus_toggle, Qt.LeftButton)
    focus_index = next(index for index in range(dialog.focus_choice.count())
                       if "blue coat" in dialog.focus_choice.itemText(index))
    dialog.focus_choice.setCurrentIndex(focus_index)
    assert dialog.clothing_group_choice.currentIndex() == 0
    assert not dialog.use_clothing_group_button.isEnabled()
    assert dialog.part_fields["outfit"].text() == "my existing scarf, blue coat, silver trim"
    dialog.focus_choice.setCurrentIndex(0)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "outfit", "text": "my existing scarf, blue coat, silver trim"},
    ]
    assert first_sidecar.read_bytes() == original


def test_shared_clothing_details_are_labeled_and_reviewed_before_save(qt_test_scope, tmp_path):
    first, first_sidecar = _source(tmp_path)
    first_data = json.loads(first_sidecar.read_text(encoding="utf-8"))
    first_data["characters"][0]["tags"]["clothing"] = ["blue coat", "silver trim"]
    first_sidecar.write_text(json.dumps(first_data), encoding="utf-8")
    second = tmp_path / "second.png"
    second.write_bytes(b"synthetic pixels two")
    second_data = json.loads(json.dumps(first_data))
    second_data["image"] = second.name
    second_data["file_identity"] = {"sha256": "b" * 64}
    second_data["characters"][0]["tags"]["clothing"].append("boots")
    second.with_suffix(".tags.json").write_text(json.dumps(second_data), encoding="utf-8")
    original = first_sidecar.read_bytes()
    dialog = _dialog(qt_test_scope, tmp_path, (first, second))
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    assert dialog.clothing_group_choice.count() == 2
    assert "Shared details:" in dialog.clothing_group_choice.itemText(1)
    assert "2/2 images" in dialog.clothing_group_choice.itemText(1)
    dialog.clothing_group_choice.setCurrentIndex(1)
    QTest.mouseClick(dialog.use_clothing_group_button, Qt.LeftButton)
    assert dialog.part_fields["outfit"].text() == "blue coat, silver trim"
    assert "boots" not in dialog.part_fields["outfit"].text()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "outfit", "text": "blue coat, silver trim"},
    ]
    assert first_sidecar.read_bytes() == original


def test_long_recurring_clothing_group_keeps_dialog_within_980_width(qt_test_scope, tmp_path):
    first, first_sidecar = _source(tmp_path)
    data = json.loads(first_sidecar.read_text(encoding="utf-8"))
    data["characters"][0]["tags"]["clothing"] = [
        f"clothing detail {index} with a deliberately long exact description" for index in range(12)
    ]
    first_sidecar.write_text(json.dumps(data), encoding="utf-8")
    second = tmp_path / "second.png"
    second.write_bytes(b"synthetic pixels two")
    other = json.loads(json.dumps(data))
    other["image"] = second.name
    other["file_identity"] = {"sha256": "b" * 64}
    second.with_suffix(".tags.json").write_text(json.dumps(other), encoding="utf-8")
    dialog = _dialog(qt_test_scope, tmp_path, (first, second))
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    assert dialog.clothing_group_panel.isVisible()
    assert dialog.clothing_group_choice.count() == 2
    scroll = dialog.image_scroll
    qt_test_scope.app.processEvents()
    assert scroll.horizontalScrollBar().maximum() == 0
    assert "clothing detail 11" in dialog.clothing_group_choice.itemData(1, Qt.ToolTipRole)


def test_optional_exact_source_preview_preserves_authored_setup_and_refuses_changed_image(
    qt_test_scope, tmp_path,
):
    from qt_app.gallery import ProtectedImageView, content_safety_policy

    path, sidecar = _source(tmp_path)
    pixels = QImage(96, 72, QImage.Format_RGB32)
    pixels.fill(QColor("#547baa"))
    assert pixels.save(str(path))
    original_sidecar = sidecar.read_bytes()
    dialog = _dialog(qt_test_scope, tmp_path, path)
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    _choose(dialog, "silver hair")
    dialog.image_scroll.ensureWidgetVisible(dialog.use_details_button)
    qt_test_scope.app.processEvents()
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    dialog.part_fields["character"].setText("silver hair, blue ribbon")
    _show_task(dialog, "Image Suggestions")
    QTest.mouseClick(dialog.evidence_toggle, Qt.LeftButton)

    assert dialog.source_review_row.isVisible()
    assert dialog.source_choice.currentText() == "library-a — portrait.png"
    dialog.image_scroll.ensureWidgetVisible(dialog.view_source_button)
    qt_test_scope.app.processEvents()
    QTest.mouseClick(dialog.view_source_button, Qt.LeftButton)
    qt_test_scope.app.processEvents()
    preview = dialog._source_preview_dialog
    assert preview is not None and preview.isVisible()
    assert isinstance(preview.protected_preview, ProtectedImageView)
    assert preview.protected_preview.policy is content_safety_policy()
    assert preview.protected_preview.path == path
    assert "assigned to the selected Character" in preview.layout().itemAt(1).widget().text()
    QTest.mouseClick(preview.close_button, Qt.LeftButton)
    qt_test_scope.app.processEvents()
    assert dialog._source_preview_dialog is None
    assert dialog.part_fields["character"].text() == "silver hair, blue ribbon"

    image_wide = next(dialog.suggestion_tree.topLevelItem(index)
                      for index in range(dialog.suggestion_tree.topLevelItemCount())
                      if dialog.suggestion_tree.topLevelItem(index).text(1) ==
                      "A portrait in a garden")
    dialog.suggestion_tree.setCurrentItem(image_wide)
    QTest.mouseClick(dialog.view_source_button, Qt.LeftButton)
    qt_test_scope.app.processEvents()
    preview = dialog._source_preview_dialog
    assert preview is not None and preview.isVisible()
    assert "not confirmed for this Character or Outfit" in preview.layout().itemAt(1).widget().text()
    QTest.mouseClick(preview.close_button, Qt.LeftButton)
    qt_test_scope.app.processEvents()

    sidecar.write_text(sidecar.read_text(encoding="utf-8") + " ", encoding="utf-8")
    QTest.mouseClick(dialog.view_source_button, Qt.LeftButton)
    assert dialog._source_preview_dialog is None
    assert "Find Suggested Details again" in dialog.source_error.text()
    assert dialog.source_error.isVisible()
    viewport = dialog.image_scroll.viewport()
    source_error_top = dialog.source_error.mapTo(viewport, QPoint(0, 0)).y()
    assert 0 <= source_error_top < viewport.height()
    assert dialog.part_fields["character"].text() == "silver hair, blue ribbon"


def test_source_preview_refuses_a_source_changed_during_pixel_decode(
    qt_test_scope, tmp_path, monkeypatch,
):
    import qt_app.generation_character_setup_dialog as setup_module

    path, sidecar = _source(tmp_path)
    dialog = _dialog(qt_test_scope, tmp_path, path)
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    _choose(dialog, "silver hair")
    dialog.image_scroll.ensureWidgetVisible(dialog.use_details_button)
    qt_test_scope.app.processEvents()
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    dialog.part_fields["character"].setText("silver hair, authored scarf")
    QTest.mouseClick(dialog.evidence_toggle, Qt.LeftButton)
    dialog.image_scroll.ensureWidgetVisible(dialog.view_source_button)
    qt_test_scope.app.processEvents()
    original_preview = setup_module.SuggestionSourcePreviewDialog

    class ChangedDuringDecode(original_preview):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            sidecar.write_bytes(sidecar.read_bytes() + b" ")

    monkeypatch.setattr(setup_module, "SuggestionSourcePreviewDialog", ChangedDuringDecode)
    QTest.mouseClick(dialog.view_source_button, Qt.LeftButton)
    assert dialog._source_preview_dialog is None
    assert "Find Suggested Details again" in dialog.source_error.text()
    assert dialog.part_fields["character"].text() == "silver hair, authored scarf"


def test_incomplete_suggestion_coverage_warns_without_crowding_default(qt_test_scope,tmp_path):
    from core.generation_character_suggestions import SetupSuggestionReport

    path,_sidecar=_source(tmp_path)
    dialog=_dialog(qt_test_scope,tmp_path,path)
    dialog._render_report(SetupSuggestionReport(
        "character","selene",1,0,1,2,3,0,(),0,
    ))
    assert "1 eligible image reviewed" in dialog.suggestion_status.text()
    assert "Some evidence needs care" in dialog.suggestion_status.text()
    assert dialog.coverage_toggle.isVisible() and not dialog.coverage_details.isVisible()
    QTest.mouseClick(dialog.coverage_toggle,Qt.LeftButton)
    assert "1 ownership-ambiguous" in dialog.coverage_details.text()
    assert "2 stale, 3 unavailable" in dialog.coverage_details.text()
    assert not dialog.suggestion_tree.isVisible()


def test_manual_prompt_parts_have_named_task_and_keep_draft_when_switching(qt_test_scope, tmp_path):
    path, _sidecar = _source(tmp_path)
    dialog = _dialog(qt_test_scope, tmp_path, path)
    assert not dialog.part_fields["outfit"].isVisible()
    _show_task(dialog, "Edit Setup")
    assert dialog.part_fields["outfit"].isVisible()
    dialog.part_fields["outfit"].setText("travel coat")
    _show_task(dialog, "Image Suggestions")
    assert not dialog.part_fields["outfit"].isVisible()
    assert dialog.part_fields["outfit"].text() == "travel coat"


def test_recurring_details_lead_without_losing_selected_one_image_details(qt_test_scope, tmp_path):
    first, first_sidecar = _source(tmp_path)
    second = tmp_path / "second.png"
    second.write_bytes(b"synthetic second image")
    second_data = json.loads(first_sidecar.read_text(encoding="utf-8"))
    second_data["image"] = second.name
    second_data["file_identity"] = {"sha256": "b" * 64}
    second_data["characters"][0]["tags"]["appearance"] = ["silver hair", "green eyes"]
    second.with_suffix(".tags.json").write_text(json.dumps(second_data), encoding="utf-8")
    dialog = _dialog(qt_test_scope, tmp_path, (first, second))
    capture_dir = os.environ.get("COLLECTIGEN_CHARACTER_RECURRING_CAPTURE_DIR")
    captures = []
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import build_test_evidence, claim_output_directory
        from version import VERSION
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, "dark", False)
        output = claim_output_directory(Path(capture_dir))
        visual.OUTPUT = output

        def capture(name):
            result = visual.capture(qt_test_scope.app, dialog, name, 980, 820)
            captures.append(result)
            assert not result["issues"], result["issues"]
    else:
        capture = lambda _name: None
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    assert dialog.individual_toggle.isVisible()
    QTest.mouseClick(dialog.individual_toggle, Qt.LeftButton)
    rows = {dialog.suggestion_tree.topLevelItem(index).text(1):
            dialog.suggestion_tree.topLevelItem(index)
            for index in range(dialog.suggestion_tree.topLevelItemCount())}
    assert rows["silver hair"].text(2) == "2/2"
    assert not rows["silver hair"].isHidden()
    assert rows["blue eyes"].isHidden() and rows["green eyes"].isHidden()
    assert dialog.show_one_image_details.isVisible()
    assert not dialog.show_one_image_details.isChecked()
    capture("01_recurring_first")
    QTest.mouseClick(dialog.show_one_image_details, Qt.LeftButton)
    assert not rows["blue eyes"].isHidden()
    capture("02_all_details")
    rows["blue eyes"].setCheckState(0, Qt.Checked)
    QTest.mouseClick(dialog.show_one_image_details, Qt.LeftButton)
    assert not rows["blue eyes"].isHidden()  # A checked expert choice stays visible.
    assert rows["green eyes"].isHidden()
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    assert dialog.part_fields["character"].text() == "blue eyes"
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "character", "text": "blue eyes"},
    ]
    if capture_dir:
        (output / "report.json").write_text(json.dumps({
            "route": "Character suggestion recurring-first and optional one-image details",
            "theme": "dark", "captures": captures,
            "provenance": build_test_evidence(Path(__file__).resolve().parents[1],
                                               VERSION, Path(__file__)),
        }, indent=2), encoding="utf-8")


def test_one_image_details_remain_available_when_nothing_recurs(qt_test_scope, tmp_path):
    first, first_sidecar = _source(tmp_path)
    second = tmp_path / "second.png"
    second.write_bytes(b"synthetic second image")
    second_data = json.loads(first_sidecar.read_text(encoding="utf-8"))
    second_data["image"] = second.name
    second_data["file_identity"] = {"sha256": "b" * 64}
    second_data["characters"][0]["tags"]["appearance"] = ["red hair", "green eyes"]
    second_data["plain_language"] = ["A portrait by a lake"]
    second.with_suffix(".tags.json").write_text(json.dumps(second_data), encoding="utf-8")
    dialog = _dialog(qt_test_scope, tmp_path, (first, second))
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    assert not dialog.show_one_image_details.isVisible()
    assert all(not dialog.suggestion_tree.topLevelItem(index).isHidden()
               for index in range(dialog.suggestion_tree.topLevelItemCount()))


def test_recurring_description_excerpt_is_reviewable_image_wide_prompt_text(qt_test_scope, tmp_path):
    first, first_sidecar = _source(tmp_path)
    first_data = json.loads(first_sidecar.read_text(encoding="utf-8"))
    first_data["plain_language"] = ["Selene has silver hair in the garden"]
    first_data["characters"][0]["tags"]["appearance"] = ["blue eyes"]
    first_sidecar.write_text(json.dumps(first_data), encoding="utf-8")
    second = tmp_path / "second.png"
    second.write_bytes(b"synthetic pixels two")
    second_data = dict(first_data)
    second_data["image"] = second.name
    second_data["plain_language"] = ["A portrait with silver hair at night"]
    second_data["file_identity"] = {"sha256": "b" * 64}
    second_sidecar = second.with_suffix(".tags.json")
    second_sidecar.write_text(json.dumps(second_data), encoding="utf-8")
    original = (first_sidecar.read_bytes(), second_sidecar.read_bytes())
    dialog = _dialog(qt_test_scope, tmp_path, (first, second))
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    item = next(dialog.suggestion_tree.topLevelItem(index)
                for index in range(dialog.suggestion_tree.topLevelItemCount())
                if dialog.suggestion_tree.topLevelItem(index).text(1) == "silver hair" and
                dialog.suggestion_tree.topLevelItem(index).text(3) ==
                "Recurring description excerpt")
    assert item.text(2) == "2/2"
    QTest.mouseClick(dialog.evidence_toggle, Qt.LeftButton)
    dialog.suggestion_tree.setCurrentItem(item)
    evidence = dialog.evidence.toPlainText()
    assert "owner not established" in evidence
    assert "Selene has silver hair in the garden" in evidence
    assert "A portrait with silver hair at night" in evidence
    assert item.text(4) == "Other prompt text"
    assert dialog.destination_choice.isEnabled()
    capture_dir = os.environ.get("COLLECTIGEN_CHARACTER_EXCERPT_CAPTURE_DIR")
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, "dark", False)
        output = claim_output_directory(Path(capture_dir))
        visual.OUTPUT = output
        geometry = visual.capture(qt_test_scope.app, dialog,
                                  "recurring_description_evidence", 980, 820)
        assert not geometry["issues"], geometry["issues"]
        (output / "report.json").write_text(
            json.dumps({"route": "Character setup description excerpt review",
                        "capture": geometry}, indent=2), encoding="utf-8",
        )
    item.setCheckState(0, Qt.Checked)
    dialog.destination_choice.setFocus()
    QTest.keyClick(dialog.destination_choice, Qt.Key_Home)
    assert item.text(4) == "Character traits"
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    assert dialog.part_fields["character"].text() == "silver hair"
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "character", "text": "silver hair"},
    ]
    assert (first_sidecar.read_bytes(), second_sidecar.read_bytes()) == original


def test_confirmed_image_wide_tag_can_be_chosen_as_character_prompt_text(qt_test_scope, tmp_path):
    path, sidecar = _source(tmp_path)
    data = json.loads(sidecar.read_text(encoding="utf-8"))
    data["characters"] = []
    data["plain_language"] = []
    data["global"] = {"appearance": ["silver hair"]}
    sidecar.write_text(json.dumps(data), encoding="utf-8")
    original = sidecar.read_bytes()
    dialog = _dialog(qt_test_scope, tmp_path, path)
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    item = _choose(dialog, "silver hair")
    assert item.text(2) == "1/1"
    assert item.text(3) == "Image-wide co-occurrence"
    assert item.text(4) == "Other prompt text"
    dialog.destination_choice.setFocus()
    QTest.keyClick(dialog.destination_choice, Qt.Key_Home)
    assert item.text(4) == "Character traits"
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    assert dialog.part_fields["character"].text() == "silver hair"
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "character", "text": "silver hair"},
    ]
    assert sidecar.read_bytes() == original


@pytest.mark.parametrize("destination", ("other", "character", "outfit"))
def test_recurring_flat_tags_offer_unchecked_neutral_setup_ideas(qt_test_scope, tmp_path, destination):
    first, first_sidecar = _source(tmp_path)
    first_data = json.loads(first_sidecar.read_text(encoding="utf-8"))
    first_data["characters"] = []
    first_data["sdxl_tags"] = ["Selene", "silver hair", "blue eyes"]
    first_data["plain_language"] = ["Silver hair beside a river"]
    first_sidecar.write_text(json.dumps(first_data), encoding="utf-8")
    second = tmp_path / "second.png"
    second.write_bytes(b"synthetic pixels two")
    second_data = dict(first_data, image=second.name,
                       plain_language=["A portrait with silver hair"],
                       file_identity={"sha256": "b" * 64})
    second_sidecar = second.with_suffix(".tags.json")
    second_sidecar.write_text(json.dumps(second_data), encoding="utf-8")
    before = first_sidecar.read_bytes(), second_sidecar.read_bytes()
    dialog = _dialog(qt_test_scope, tmp_path, (first, second))
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    assert not dialog.starter_panel.isVisible()
    assert dialog.context_panel.isVisible()
    assert "may describe another person" in dialog.context_summary.text()
    assert not dialog.suggestion_tree.isVisible()
    assert dialog.individual_toggle.isVisible()
    ideas = [dialog.context_tree.topLevelItem(index)
             for index in range(dialog.context_tree.topLevelItemCount())]
    assert {item.text(1) for item in ideas} >= {"silver hair", "blue eyes"}
    assert all(item.checkState(0) == Qt.Unchecked for item in ideas)
    assert not dialog.use_context_button.isEnabled()
    assert dialog.context_destination_choice.currentData() == "other"
    for item in ideas:
        if item.text(1) in {"silver hair", "blue eyes"}:
            item.setCheckState(0, Qt.Checked)
    assert dialog.use_context_button.isEnabled()
    dialog.context_destination_choice.setCurrentIndex(
        dialog.context_destination_choice.findData(destination))
    QTest.mouseClick(dialog.use_context_button, Qt.LeftButton)
    assert set(dialog.part_fields[destination].text().split(", ")) == {"silver hair", "blue eyes"}
    assert all(not field.text() for kind, field in dialog.part_fields.items()
               if kind != destination)
    _show_task(dialog, "Image Suggestions")
    QTest.mouseClick(dialog.individual_toggle, Qt.LeftButton)
    assert dialog.suggestion_tree.isVisible()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert {part["kind"] for part in load_recipe(dialog.saved_path)["prompt_parts"]} == {destination}
    assert (first_sidecar.read_bytes(), second_sidecar.read_bytes()) == before


def test_recurring_image_idea_reviews_its_own_sources_and_holds_changed_copy(qt_test_scope, tmp_path):
    first, sidecar = _source(tmp_path)
    data = json.loads(sidecar.read_text(encoding="utf-8"))
    data["characters"] = []
    data["sdxl_tags"] = ["Selene", "silver hair"]
    data["plain_language"] = ["Silver hair beside a moonlit river"]
    sidecar.write_text(json.dumps(data), encoding="utf-8")
    second = tmp_path / "second.png"
    second.write_bytes(b"synthetic pixels two")
    second_sidecar = second.with_suffix(".tags.json")
    second_sidecar.write_text(json.dumps(dict(
        data, image=second.name, file_identity={"sha256": "b" * 64},
    )), encoding="utf-8")
    dialog = _dialog(qt_test_scope, tmp_path, (first, second))
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    idea = next(dialog.context_tree.topLevelItem(index)
                for index in range(dialog.context_tree.topLevelItemCount())
                if dialog.context_tree.topLevelItem(index).text(1) == "silver hair")
    assert not dialog.context_review_button.isEnabled()
    dialog.context_tree.setCurrentItem(idea)
    assert dialog.context_review_button.isEnabled()
    QTest.mouseClick(dialog.context_review_button, Qt.LeftButton)
    assert dialog.context_evidence_panel.isVisible()
    assert "not establish" in dialog.context_evidence.toPlainText()
    assert dialog.context_source_choice.count() == 2
    assert not dialog.individual_panel.isVisible()
    assert idea.checkState(0) == Qt.Unchecked
    description = next(dialog.context_tree.topLevelItem(index)
                       for index in range(dialog.context_tree.topLevelItemCount())
                       if dialog.context_tree.topLevelItem(index).text(3) == "Description")
    dialog.context_tree.setCurrentItem(description)
    assert "Original descriptions" in dialog.context_evidence.toPlainText()
    assert "moonlit river" in dialog.context_evidence.toPlainText()
    dialog.context_tree.setCurrentItem(idea)
    assert "Original descriptions" not in dialog.context_evidence.toPlainText()
    dialog.image_scroll.ensureWidgetVisible(dialog.context_view_source_button)
    QTest.mouseClick(dialog.context_view_source_button, Qt.LeftButton)
    qt_test_scope.app.processEvents()
    preview = dialog._source_preview_dialog
    assert preview is not None and preview.isVisible()
    assert "not confirmed" in preview.layout().itemAt(1).widget().text()
    QTest.mouseClick(preview.close_button, Qt.LeftButton)
    qt_test_scope.app.processEvents()
    assert dialog._source_preview_dialog is None
    sidecar.write_bytes(sidecar.read_bytes() + b" ")
    QTest.mouseClick(dialog.context_view_source_button, Qt.LeftButton)
    assert dialog._source_preview_dialog is None
    assert "Find Suggested Details" in dialog.context_source_error.text()
    assert idea.checkState(0) == Qt.Unchecked
    assert all(not field.text() for field in dialog.part_fields.values())


def test_changed_source_holds_save_and_refresh_preserves_authored_text(qt_test_scope, tmp_path):
    path, sidecar = _source(tmp_path)
    dialog = _dialog(qt_test_scope, tmp_path, path)
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    _choose(dialog, "silver hair")
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    dialog.part_fields["character"].setText("silver hair, side braid")
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()
    updated = json.loads(sidecar.read_text(encoding="utf-8"))
    updated["plain_language"].append("Newly reviewed description")
    sidecar.write_text(json.dumps(updated), encoding="utf-8")
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.isVisible() and dialog.saved_path is None
    assert not dialog.save_button.isEnabled()
    assert "refresh suggestions" in dialog.status.text()
    assert not dialog.preview.isVisible()
    assert dialog.part_fields["character"].text() == "silver hair, side braid"
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    assert dialog.part_fields["character"].text() == "silver hair, side braid"
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.preview.isVisible()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None
    assert load_recipe(dialog.saved_path)["prompt_parts"][0]["text"] == "silver hair, side braid"


def test_guided_outfit_suggestion_uses_only_that_outfits_assigned_clothing(qt_test_scope, tmp_path):
    path = tmp_path / "outfit.png"
    path.write_bytes(b"synthetic outfit image")
    annotation = ImageAnnotation(
        image=path.name,
        characters=[CharacterAnnotation(
            slot=1, character_id="selene", outfit_ids=["travel-coat"],
            tags={"appearance": ["silver hair"], "clothing": ["blue travel coat"]},
        )],
        plain_language=["Blue travel coat with embroidered sleeves by a window"],
        file_identity={"sha256": "b" * 64},
    )
    sidecar = path.with_suffix(".tags.json")
    sidecar.write_text(json.dumps(annotation.to_dict()), encoding="utf-8")
    second = tmp_path / "outfit-two.png"
    second.write_bytes(b"synthetic outfit image two")
    second_annotation = ImageAnnotation(
        image=second.name,
        characters=[CharacterAnnotation(
            slot=1, character_id="mira", outfit_ids=["travel-coat"],
            tags={"clothing": ["blue travel coat"]},
        )],
        plain_language=["A jacket with embroidered sleeves under a tree"],
        file_identity={"sha256": "c" * 64},
    )
    second_sidecar = second.with_suffix(".tags.json")
    second_sidecar.write_text(json.dumps(second_annotation.to_dict()), encoding="utf-8")
    original = (sidecar.read_bytes(), second_sidecar.read_bytes())
    dialog = qt_test_scope.show(CharacterOutfitSetupDialog(
        _Jobs(), tmp_path / "saved", dataset=_Dataset((path, second)), owner_kind="outfit",
        owner_id="travel-coat", owner_name="Travel Coat",
    ), size=(980, 820))
    assert dialog.heading.text() == "Make a reusable setup from Outfit: Travel Coat"
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    clothing = _choose(dialog, "blue travel coat")
    assert clothing.text(3) == "Assigned to this Outfit"
    excerpt = _choose(dialog, "embroidered sleeves")
    assert excerpt.text(2) == "2/2"
    assert excerpt.text(3) == "Recurring description excerpt"
    assert excerpt.text(4) == "Other prompt text"
    assert all(dialog.suggestion_tree.topLevelItem(index).text(1) != "silver hair"
               for index in range(dialog.suggestion_tree.topLevelItemCount()))
    dialog.destination_choice.setFocus()
    QTest.keyClick(dialog.destination_choice, Qt.Key_Home)
    QTest.keyClick(dialog.destination_choice, Qt.Key_Down)
    assert excerpt.text(4) == "Outfit details"
    dialog.suggestion_tree.setCurrentItem(clothing)
    assert not dialog.destination_choice.isEnabled()
    dialog.suggestion_tree.setCurrentItem(excerpt)
    assert dialog.destination_choice.isEnabled()
    assert dialog.destination_choice.currentData() == "outfit"
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    assert dialog.part_fields["outfit"].text() == "blue travel coat, embroidered sleeves"
    assert not dialog.part_fields["other"].text()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "outfit", "text": "blue travel coat, embroidered sleeves"},
    ]
    assert (sidecar.read_bytes(), second_sidecar.read_bytes()) == original


def test_changed_owner_knowledge_refreshes_in_place_without_losing_authored_text(qt_test_scope, tmp_path):
    from core.character_database import CharacterDatabase
    from core.tag_database import TagDatabase

    path, sidecar = _source(tmp_path)
    owners = CharacterDatabase(tmp_path / "records")
    owner = owners.add_character("Selene")
    annotation = json.loads(sidecar.read_text(encoding="utf-8"))
    annotation["characters"][0]["character_id"] = owner.id
    sidecar.write_text(json.dumps(annotation), encoding="utf-8")
    tags = TagDatabase(tmp_path / "records" / "tags.json")
    dialog = qt_test_scope.show(CharacterOutfitSetupDialog(
        _Jobs(), tmp_path / "saved", dataset=_Dataset(path), owner_kind="character",
        owner_id=owner.id, owner_name=owner.name,
        authority_paths=(owners.characters_path, owners.outfits_path,
                         owners.relationship_path, tags.path),
    ), size=(980, 820))
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    _choose(dialog, "silver hair")
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    dialog.part_fields["character"].setText("silver hair, side braid")
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    tags.add_known_tag("Unrelated reviewed evidence", category="appearance")
    tags.save()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is None and "refresh suggestions" in dialog.status.text()
    assert dialog.part_fields["character"].text() == "silver hair, side braid"
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    assert dialog.part_fields["character"].text() == "silver hair, side braid"
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert load_recipe(dialog.saved_path)["prompt_parts"][0]["text"] == "silver hair, side braid"


def test_scope_change_ignores_late_search_result_and_keeps_authored_text(qt_test_scope, tmp_path):
    path, _sidecar = _source(tmp_path)
    dialog = _dialog(qt_test_scope, tmp_path, path)
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    capture = dialog._source_capture
    dialog.part_fields["character"].setText("authored blue eyes")
    dialog.library_tree.topLevelItem(0).setCheckState(0, Qt.Unchecked)
    task = object()
    dialog._review_task = task
    dialog._found(task, (None, capture, ("Selene", "", (), (), {}), (), None))
    assert dialog._source_capture is None
    assert not dialog.suggestion_tree.isVisible()
    assert "scope changed" in dialog.suggestion_status.text().lower()
    assert dialog.part_fields["character"].text() == "authored blue eyes"


def test_look_focus_uses_visible_choice_and_preserves_authored_text(qt_test_scope, tmp_path,
                                                                   monkeypatch):
    from qt_app import generation_character_setup_dialog as setup_module
    original_load = setup_module.load_suggestion_sources
    loads = []

    def observed_load(*args, **kwargs):
        loads.append(1)
        return original_load(*args, **kwargs)

    monkeypatch.setattr(setup_module, "load_suggestion_sources", observed_load)
    first, first_sidecar = _source(tmp_path)
    second = tmp_path / "second.png"
    second.write_bytes(b"synthetic pixels two")
    second_data = json.loads(first_sidecar.read_text(encoding="utf-8"))
    second_data["image"] = second.name
    second_data["file_identity"] = {"sha256": "b" * 64}
    second_data["characters"][0]["tags"]["appearance"] = ["red hair", "green eyes"]
    second.with_suffix(".tags.json").write_text(json.dumps(second_data), encoding="utf-8")
    dialog = _dialog(qt_test_scope, tmp_path, (first, second))
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    assert dialog.focus_toggle.isVisible()
    assert not dialog.focus_choice.isVisible()
    dialog.part_fields["character"].setText("my custom scar")
    QTest.mouseClick(dialog.focus_toggle, Qt.LeftButton)
    focus_index = next(index for index in range(dialog.focus_choice.count())
                       if "red hair" in dialog.focus_choice.itemText(index))
    dialog.focus_choice.setCurrentIndex(focus_index)
    assert "1 matching distinct images" in dialog.focus_summary.text()
    assert "red hair" in [dialog.suggestion_tree.topLevelItem(index).text(1)
                          for index in range(dialog.suggestion_tree.topLevelItemCount())]
    assert "silver hair" not in [dialog.suggestion_tree.topLevelItem(index).text(1)
                                 for index in range(dialog.suggestion_tree.topLevelItemCount())]
    assert dialog.part_fields["character"].text() == "my custom scar"
    capture_dir = os.environ.get("COLLECTIGEN_CHARACTER_LOOK_CAPTURE_DIR")
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, "dark", False)
        output = claim_output_directory(Path(capture_dir))
        visual.OUTPUT = output
        geometry = visual.capture(qt_test_scope.app, dialog,
                                  "focused_character_look", 980, 820)
        assert not geometry["issues"], geometry["issues"]
        (output / "report.json").write_text(
            json.dumps({"route": "Character setup optional observed look focus",
                        "capture": geometry}, indent=2), encoding="utf-8",
        )
    dialog.focus_choice.setCurrentIndex(0)
    assert "2 eligible images reviewed" in dialog.suggestion_status.text()
    assert dialog.part_fields["character"].text() == "my custom scar"
    assert len(loads) == 1
    dialog.focus_choice.setCurrentIndex(focus_index)
    _choose(dialog, "red hair")
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    assert dialog.part_fields["character"].text() == "my custom scar, red hair"
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "character", "text": "my custom scar, red hair"},
    ]


def test_reviewed_alternatives_are_optional_and_rule_change_holds_authored_save(
        qt_test_scope, tmp_path, monkeypatch):
    from qt_app import generation_character_setup_dialog as module
    first, first_sidecar = _source(tmp_path)
    first_data = json.loads(first_sidecar.read_text(encoding="utf-8"))
    first_data["characters"][0]["tags"]["appearance"] = ["short hair"]
    first_sidecar.write_text(json.dumps(first_data), encoding="utf-8")
    second = tmp_path / "second.png"
    second.write_bytes(b"other synthetic pixels")
    second_data = dict(first_data, image=second.name, file_identity={"sha256": "b" * 64})
    second_data["characters"] = [dict(first_data["characters"][0],
                                      tags={"appearance": ["long hair"]})]
    second.with_suffix(".tags.json").write_text(json.dumps(second_data), encoding="utf-8")
    relationship = KnowledgeRelationship(
        "hair.length", SCOPED_CONSTRAINT,
        (RelationshipEndpoint("tag", "short", "short hair"),
         RelationshipEndpoint("tag", "long", "long hair")),
        directed=False, scope="same_character", label="Hair length",
    )
    evaluator = RelationshipEvaluator(KnowledgeRelationshipRegistry((relationship,)))
    rules = tmp_path / "reviewed-rules.json"
    rules.write_text('{"reviewed": true}', encoding="utf-8")
    monkeypatch.setattr(module.CharacterOutfitSetupDialog, "_load_alternative_context",
                        lambda _self, **_kwargs: (evaluator, ("hair.length",),
                                                  ((rules, _path_fingerprint(rules)),)))
    dialog = _dialog(qt_test_scope, tmp_path, (first, second))
    QTest.mouseClick(dialog.find_button, Qt.LeftButton)
    assert dialog.alternative_summary.isVisible()
    assert "short hair or long hair" in dialog.alternative_summary.text()
    assert dialog.focus_choice.currentIndex() == 0
    assert dialog.focus_toggle.isVisible() and not dialog.focus_choice.isVisible()
    dialog.part_fields["character"].setText("my custom scar")
    QTest.mouseClick(dialog.focus_toggle, Qt.LeftButton)
    branch_index = next(index for index in range(dialog.focus_choice.count())
                        if "Hair length: long hair" in dialog.focus_choice.itemText(index))
    dialog.focus_choice.setCurrentIndex(branch_index)
    assert "1 matching distinct images" in dialog.focus_summary.text()
    assert dialog.part_fields["character"].text() == "my custom scar"
    capture_dir = os.environ.get("COLLECTIGEN_CHARACTER_ALTERNATIVES_CAPTURE_DIR")
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, "dark", False)
        output = claim_output_directory(Path(capture_dir))
        visual.OUTPUT = output
        geometry = visual.capture(qt_test_scope.app, dialog,
                                  "reviewed_character_alternative", 980, 820)
        assert not geometry["issues"], geometry["issues"]
        (output / "report.json").write_text(
            json.dumps({"route": "Character setup reviewed look alternatives",
                        "capture": geometry}, indent=2), encoding="utf-8",
        )
    _choose(dialog, "long hair")
    QTest.mouseClick(dialog.use_details_button, Qt.LeftButton)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()
    rules.write_text('{"reviewed": false}', encoding="utf-8")
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is None
    assert dialog.isVisible()
    assert "refresh suggestions" in dialog.status.text()
    assert dialog.part_fields["character"].text() == "my custom scar, long hair"


def test_look_rule_qualification_skips_conditional_policy_for_same_relationship(tmp_path):
    relationship = KnowledgeRelationship(
        "hair.length", SCOPED_CONSTRAINT,
        (RelationshipEndpoint("tag", "short", "short hair"),
         RelationshipEndpoint("tag", "long", "long hair")),
        directed=False, scope="same_character", label="Hair length",
    )
    registry = KnowledgeRelationshipRegistry((relationship,))
    rule = {"id": "hair", "scope": "same_character",
            "relation": "mutually_exclusive", "relationship_id": "hair.length"}
    path = tmp_path / "conflicts.json"
    path.write_text(json.dumps({"rules": [rule]}), encoding="utf-8")
    assert qualified_look_relationship_ids(registry, path) == ("hair.length",)
    path.write_text(json.dumps({"rules": [rule, dict(rule, id="exception",
                                                   allow_when={"all": []})]}), encoding="utf-8")
    assert qualified_look_relationship_ids(registry, path) == ()
