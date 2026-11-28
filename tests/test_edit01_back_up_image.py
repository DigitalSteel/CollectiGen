"""Focused EDIT-01 Back Up Image coverage: one explicit selection, preview, verify,
and read-only inspection of a retained backup after a restart."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from core.external_write_policy import ExternalWritePolicy
from core.external_write_transaction import file_fingerprint
from core.image_backup import (
    RECEIPT_NAME,
    ImageBackupRefusal,
    execute_image_backup,
    find_source_backups,
    inspect_backup,
    preview_image_backup,
    verify_backup,
)
from core.library_profiles import LibraryProfileRegistry


class _Settings:
    external_write_backup_mode = "always"

    def __init__(self, root):
        self.external_write_backup_directory = str(root)

    def library_registry(self):
        return LibraryProfileRegistry(())


def _app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _image(path: Path, color=(30, 90, 160)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (24, 18), color).save(path)
    return path


def _family(tmp_path) -> Path:
    image = _image(tmp_path / "shots" / "hero.png")
    image.with_suffix(".tags.json").write_text(
        json.dumps({"tags": ["hero", "blue"]}), encoding="utf-8",
    )
    image.with_suffix(".txt").write_text("hero, blue\n", encoding="utf-8")
    # Owned by a different image; must never enter this family.
    (tmp_path / "shots" / "other.png").write_bytes(b"not this image")
    (tmp_path / "shots" / "hero.md").write_text("not owned", encoding="utf-8")
    return image


def _policy(root) -> ExternalWritePolicy:
    return ExternalWritePolicy("always", str(root))


def test_preview_lists_source_owned_companions_and_destination(tmp_path):
    image = _family(tmp_path)
    root = tmp_path / "protected backups"
    plan = preview_image_backup(image, _policy(root), LibraryProfileRegistry(()))

    assert plan.source == image.absolute()
    assert [member.name for member in plan.members] == [
        "hero.png", "hero.tags.json", "hero.txt",
    ]
    assert plan.destination.parent == root.absolute().resolve()
    assert plan.destination.name.startswith("hero-")
    assert not plan.destination.exists()
    assert plan.fingerprint == preview_image_backup(
        image, _policy(root), LibraryProfileRegistry(()),
    ).fingerprint


def test_execute_retains_verified_family_and_never_changes_originals(tmp_path):
    image = _family(tmp_path)
    root = tmp_path / "protected backups"
    plan = preview_image_backup(image, _policy(root), LibraryProfileRegistry(()))
    before = {
        path.name: file_fingerprint(path)
        for path in (image, image.with_suffix(".tags.json"), image.with_suffix(".txt"))
    }

    result = execute_image_backup(plan, confirmation=plan.fingerprint)

    assert result.member_count == 3
    assert result.destination == plan.destination
    after = {
        path.name: file_fingerprint(path)
        for path in (image, image.with_suffix(".tags.json"), image.with_suffix(".txt"))
    }
    assert after == before
    assert {path.name for path in plan.destination.iterdir()} == {
        "hero.png", "hero.tags.json", "hero.txt", RECEIPT_NAME,
    }
    receipt = json.loads((plan.destination / RECEIPT_NAME).read_text(encoding="utf-8"))
    assert receipt["kind"] == "protected-image-backup"
    assert receipt["originals_modified"] is False
    assert receipt["lineage"]["relation"] == "exact-backup"
    assert verify_backup(plan.destination, expected_fingerprint=plan.fingerprint) == receipt
    assert list(root.glob(".backup-*")) == []


def test_collision_is_refused_without_overwriting(tmp_path):
    image = _family(tmp_path)
    root = tmp_path / "protected backups"
    plan = preview_image_backup(image, _policy(root), LibraryProfileRegistry(()))

    plan.destination.mkdir(parents=True)
    sentinel = plan.destination / "keep.txt"
    sentinel.write_text("already here", encoding="utf-8")

    with pytest.raises(ImageBackupRefusal, match="already exists"):
        execute_image_backup(plan, confirmation=plan.fingerprint)
    assert sentinel.read_text(encoding="utf-8") == "already here"
    assert not (plan.destination / RECEIPT_NAME).exists()

    with pytest.raises(ImageBackupRefusal, match="already exists"):
        preview_image_backup(image, _policy(root), LibraryProfileRegistry(()))


def test_stale_source_is_refused_after_preview(tmp_path):
    image = _family(tmp_path)
    root = tmp_path / "protected backups"
    plan = preview_image_backup(image, _policy(root), LibraryProfileRegistry(()))
    image.with_suffix(".txt").write_text("hero, blue, changed\n", encoding="utf-8")

    with pytest.raises(ImageBackupRefusal, match="changed after preview"):
        execute_image_backup(plan, confirmation=plan.fingerprint)
    assert not plan.destination.exists()
    assert list(root.glob(".backup-*")) == []


def test_network_or_missing_backup_root_is_refused(tmp_path):
    image = _family(tmp_path)
    remote = ExternalWritePolicy("always", r"\\server\share\protected backups")
    with pytest.raises(ImageBackupRefusal, match="machine-local"):
        preview_image_backup(image, remote, LibraryProfileRegistry(()))

    with pytest.raises(ImageBackupRefusal, match="Choose the protected image backups folder"):
        preview_image_backup(image, ExternalWritePolicy("always", ""), LibraryProfileRegistry(()))


def test_dialog_cancel_writes_nothing(tmp_path):
    app = _app()
    image = _family(tmp_path)
    root = tmp_path / "protected backups"
    plan = preview_image_backup(image, _policy(root), LibraryProfileRegistry(()))
    from qt_app.image_backup_dialog import ImageBackupDialog

    dialog = ImageBackupDialog(plan)
    dialog.show()
    app.processEvents()
    dialog.reject()
    app.processEvents()
    assert dialog.confirmed_fingerprint == ""
    assert not plan.destination.exists()
    dialog.close()


def test_single_image_menu_journey_and_one_selection_refusal(tmp_path, monkeypatch):
    app = _app()
    image = _family(tmp_path)
    root = tmp_path / "protected backups"
    settings = _Settings(root)

    import qt_app.gallery as gallery
    from PySide6.QtCore import QPoint

    class FakeAction:
        def __init__(self, text):
            self._text = text
            self._enabled = True

        def text(self):
            return self._text

        def setEnabled(self, value):
            self._enabled = bool(value)

        def isEnabled(self):
            return self._enabled

        def setToolTip(self, value):
            self._tooltip = value

        def setProperty(self, name, value):
            pass

    class FakeMenu:
        chosen_prefix = ""

        def __init__(self, parent=None):
            self._actions = []

        def addAction(self, text):
            action = FakeAction(text)
            self._actions.append(action)
            return action

        def addMenu(self, text):
            child = FakeMenu()
            self._actions.append(child)
            return child

        def addSeparator(self):
            return None

        def setEnabled(self, value):
            pass

        def actions(self):
            return self._actions

        def exec(self, position=None):
            for action in self._actions:
                if isinstance(action, FakeAction) and action.text().startswith(self.chosen_prefix):
                    return action
            return None

    monkeypatch.setattr(gallery, "QMenu", FakeMenu)

    card = gallery.ImageCard(image)
    card.storage_readable = True
    card.storage_writable = True
    card.selection_enabled = True
    card.set_file_actions(
        (("back_up_image", "Back Up This Image…", "Back Up This Image…"),),
        read_only_actions=("back_up_image",),
        single_only_actions=("back_up_image",),
    )

    card._marked_selected = True
    card.gallery_selection_count = 2
    menu, actions = card._build_context_menu()
    single_only = next(
        action for action in menu.actions()
        if getattr(action, "_text", "") == "Back Up This Image… (one image only)"
    )
    assert not single_only.isEnabled()
    assert actions["file_actions"][single_only] == ("back_up_image", "selected")

    card.gallery_selection_count = 1
    menu, actions = card._build_context_menu()
    chosen = next(
        action for action in menu.actions()
        if getattr(action, "_text", "") == "Back Up This Image…"
    )
    assert chosen.isEnabled()
    assert actions["file_actions"][chosen] == ("back_up_image", "this")

    captured = []
    card.file_action_requested.connect(
        lambda path, action_id, scope: captured.append((path, action_id, scope))
    )
    FakeMenu.chosen_prefix = "Back Up This Image…"
    card._show_context_menu(QPoint(0, 0))
    assert captured == [(str(image), "back_up_image", "this")]

    # The same menu signal reaches the one-image entry point; cancel writes nothing.
    from PySide6.QtWidgets import QDialog
    import qt_app.image_backup_dialog as dialog_module

    monkeypatch.setattr(
        dialog_module.ImageBackupDialog, "exec", lambda self: QDialog.Rejected,
    )
    assert dialog_module.back_up_one_image(
        None, settings, [captured[0][0]],
    ) is None
    assert not root.exists()

    messages = []
    monkeypatch.setattr(
        dialog_module.QMessageBox, "information",
        staticmethod(lambda parent, title, text: messages.append(text)),
    )
    assert dialog_module.back_up_one_image(None, settings, [str(image), str(image)]) is None
    assert "exactly one image" in messages[-1]
    assert not root.exists()


def test_collision_safe_refusal_through_entry_point(tmp_path, monkeypatch):
    image = _family(tmp_path)
    root = tmp_path / "protected backups"
    settings = _Settings(root)
    plan = preview_image_backup(image, _policy(root), LibraryProfileRegistry(()))
    plan.destination.mkdir(parents=True)
    sentinel = plan.destination / "keep.txt"
    sentinel.write_text("already here", encoding="utf-8")

    import qt_app.image_backup_dialog as dialog_module

    warnings = []
    monkeypatch.setattr(
        dialog_module.QMessageBox, "warning",
        staticmethod(lambda parent, title, text: warnings.append(text)),
    )
    assert dialog_module.open_image_backup(None, settings, image) is None
    assert "already exists" in warnings[-1]
    assert sentinel.read_text(encoding="utf-8") == "already here"
    assert not (plan.destination / RECEIPT_NAME).exists()


def _backed_up(tmp_path):
    image = _family(tmp_path)
    root = tmp_path / "protected backups"
    plan = preview_image_backup(image, _policy(root), LibraryProfileRegistry(()))
    result = execute_image_backup(plan, confirmation=plan.fingerprint)
    return image, root, plan, result


def _snapshot(folder: Path) -> dict:
    return {
        path.name: file_fingerprint(path)
        for path in sorted(folder.iterdir())
    }


def test_retained_backup_is_inspectable_after_restart_without_writes(tmp_path):
    image, root, plan, result = _backed_up(tmp_path)
    before = _snapshot(result.destination)

    # A restart only keeps the saved settings and the folder on disk.
    restarted = _Settings(root)
    found = find_source_backups(image, ExternalWritePolicy.from_settings(restarted),
                                restarted.library_registry())

    assert len(found) == 1
    inspection = found[0]
    assert inspection.destination == result.destination
    assert inspection.source == image.absolute()
    assert inspection.integrity == "verified"
    assert inspection.verified is True
    assert inspection.source_state == "unchanged"
    assert inspection.source_matches_retained is True
    assert inspection.issues == ()
    assert [member.name for member in inspection.members] == [
        "hero.png", "hero.tags.json", "hero.txt",
    ]
    assert all(member.state == "identical" for member in inspection.members)
    assert all(
        member.current_sha256 == member.sha256 for member in inspection.members
    )
    assert inspection.total_bytes == result.total_bytes
    # The same view is reachable from an explicit folder inside the root.
    assert inspect_backup(result.destination, root=root).integrity == "verified"
    assert _snapshot(result.destination) == before


def test_inspection_distinguishes_current_bytes_from_retained_bytes(tmp_path):
    image, root, plan, result = _backed_up(tmp_path)
    image.with_suffix(".txt").write_text("hero, blue, edited\n", encoding="utf-8")

    inspection = find_source_backups(
        image, _policy(root), LibraryProfileRegistry(()),
    )[0]

    assert inspection.integrity == "verified"  # retained bytes are untouched
    assert inspection.source_state == "changed"
    assert inspection.source_matches_retained is False
    by_name = {member.name: member for member in inspection.members}
    assert by_name["hero.txt"].state == "identical"
    assert by_name["hero.txt"].current_sha256 != by_name["hero.txt"].sha256
    assert by_name["hero.png"].current_sha256 == by_name["hero.png"].sha256


def test_missing_or_changed_retained_members_fail_closed(tmp_path):
    image, root, plan, result = _backed_up(tmp_path)
    retained_text = result.destination / "hero.txt"
    retained_text.write_text("tampered retained bytes\n", encoding="utf-8")

    changed = inspect_backup(result.destination, root=root)
    assert changed.integrity == "changed"
    assert changed.verified is False
    assert any("no longer matches" in issue for issue in changed.issues)
    assert {m.name: m.state for m in changed.members}["hero.txt"] == "changed"

    retained_text.unlink()
    missing = inspect_backup(result.destination, root=root)
    assert missing.integrity == "incomplete"
    assert any("missing from the retained backup" in issue for issue in missing.issues)


def test_tampered_or_foreign_receipt_is_refused(tmp_path):
    image, root, plan, result = _backed_up(tmp_path)
    receipt_path = result.destination / RECEIPT_NAME
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))

    bad_hash = json.loads(json.dumps(receipt))
    bad_hash["family"][0]["sha256"] = "0" * 64
    receipt_path.write_text(json.dumps(bad_hash), encoding="utf-8")
    tampered = inspect_backup(result.destination, root=root)
    assert tampered.integrity == "changed"
    assert tampered.verified is False
    assert any("no longer matches" in issue for issue in tampered.issues)

    escaped = json.loads(json.dumps(receipt))
    escaped["family"].append({"name": "..\\outside.png", "size": 1, "sha256": "1" * 64})
    receipt_path.write_text(json.dumps(escaped), encoding="utf-8")
    with pytest.raises(ImageBackupRefusal, match="unsafe family member"):
        inspect_backup(result.destination, root=root)

    wrong_kind = json.loads(json.dumps(receipt))
    wrong_kind["kind"] = "metadata-backup"
    receipt_path.write_text(json.dumps(wrong_kind), encoding="utf-8")
    with pytest.raises(ImageBackupRefusal, match="does not describe"):
        inspect_backup(result.destination, root=root)
    # A receipt that no longer describes a protected backup is never claimed as
    # this image's backup, and its folder is silently left alone by the listing.
    assert find_source_backups(image, _policy(root), LibraryProfileRegistry(())) == ()


def test_same_named_folder_without_receipt_is_never_claimed(tmp_path):
    image, root, plan, result = _backed_up(tmp_path)
    # A lookalike folder with plausible retained filenames but no receipt, and
    # one unrelated protected backup of a different image.
    lookalike = root / f"{image.stem}-000000000000"
    lookalike.mkdir()
    (lookalike / "hero.png").write_bytes(b"not a CollectiGen backup")
    other_image = _image(tmp_path / "other" / "villain.png", (200, 40, 40))
    other_plan = preview_image_backup(
        other_image, _policy(root), LibraryProfileRegistry(()),
    )
    execute_image_backup(other_plan, confirmation=other_plan.fingerprint)

    found = find_source_backups(image, _policy(root), LibraryProfileRegistry(()))

    assert [item.destination for item in found] == [result.destination]


def test_folders_outside_the_saved_root_and_missing_folders_are_refused(tmp_path):
    image, root, plan, result = _backed_up(tmp_path)
    outside = tmp_path / "elsewhere" / result.destination.name
    outside.parent.mkdir()
    outside.mkdir()
    (outside / RECEIPT_NAME).write_text(
        (result.destination / RECEIPT_NAME).read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    with pytest.raises(ImageBackupRefusal, match="not directly inside"):
        inspect_backup(outside, root=root)
    with pytest.raises(ImageBackupRefusal, match="missing"):
        inspect_backup(root / "gone-000000000000", root=root)
    with pytest.raises(ImageBackupRefusal, match="missing or was not chosen"):
        inspect_backup(result.destination, root=tmp_path / "not the root")


def test_redirected_retained_folder_is_refused(tmp_path):
    image, root, plan, result = _backed_up(tmp_path)
    target = tmp_path / "linked-target"
    target.mkdir()
    link = root / "redirected-backup"
    try:
        link.symlink_to(target, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("directory links are not permitted in this environment")

    with pytest.raises(ImageBackupRefusal, match="link or reparse|redirected"):
        inspect_backup(link, root=root)


def test_inspection_dialog_shows_family_and_current_bytes(tmp_path):
    app = _app()
    image, root, plan, result = _backed_up(tmp_path)
    image.with_suffix(".txt").write_text("hero, blue, edited\n", encoding="utf-8")
    inspections = find_source_backups(image, _policy(root), LibraryProfileRegistry(()))
    from qt_app.image_backup_dialog import ImageBackupInspectionDialog

    dialog = ImageBackupInspectionDialog(inspections)
    dialog.show()
    app.processEvents()
    try:
        assert dialog.family.rowCount() == 3
        assert result.destination.name in dialog.folder_label.text()
        assert image.name in dialog.source_label.text()
        assert "Verified" in dialog.status_label.text()
        assert "differs from the retained bytes" in dialog.source_status_label.text()
        rows = {
            dialog.family.item(row, 0).text(): dialog.family.item(row, 4).text()
            for row in range(dialog.family.rowCount())
        }
        assert rows["hero.txt"] == "Different bytes"
        assert rows["hero.png"] == "Same bytes"
        assert dialog.current_inspection.destination.samefile(result.destination)
    finally:
        dialog.close()


def test_menu_action_reopens_the_backup_and_refuses_a_selection_set(
    tmp_path, monkeypatch,
):
    app = _app()
    image, root, plan, result = _backed_up(tmp_path)
    settings = _Settings(root)
    import qt_app.image_backup_dialog as dialog_module
    from PySide6.QtWidgets import QDialog

    captured = {}

    def fake_exec(self):
        captured["destination"] = self.current_inspection.destination
        return QDialog.Accepted

    monkeypatch.setattr(dialog_module.ImageBackupInspectionDialog, "exec", fake_exec)
    reopened = dialog_module.open_image_backup_inspection(None, settings, image)
    assert reopened is not None
    assert captured["destination"] == result.destination
    assert reopened.integrity == "verified"

    messages = []
    monkeypatch.setattr(
        dialog_module.QMessageBox, "information",
        staticmethod(lambda parent, title, text: messages.append(text)),
    )
    assert dialog_module.inspect_one_image_backup(
        None, settings, [str(image), str(image)],
    ) is None
    assert "exactly one image" in messages[-1]


def test_menu_action_without_a_backup_reports_nothing_read(tmp_path, monkeypatch):
    image = _family(tmp_path)
    root = tmp_path / "protected backups"
    settings = _Settings(root)
    import qt_app.image_backup_dialog as dialog_module

    messages = []
    monkeypatch.setattr(
        dialog_module.QMessageBox, "information",
        staticmethod(lambda parent, title, text: messages.append(text)),
    )
    assert dialog_module.inspect_one_image_backup(None, settings, [str(image)]) is None
    assert "No protected backup of this exact image" in messages[-1]
    assert not root.exists()
