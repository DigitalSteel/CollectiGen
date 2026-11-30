"""Shared-library identity: one folder, two computers, different mount paths.

Synthetic only. The "second computer" is a copy of the same shared folder at a
different absolute path, which is what a second mount of one shared folder
looks like to CollectiGen. No real share, account or remote access is used.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from core import (
    AppSettings,LibraryProfile,LibraryProfileRegistry,LibraryRole,
    WORKSPACE_IDENTITY_FILENAME,WorkspaceIdentityError,adopt_workspace_identity,
    inspect_workspace_identity,require_workspace_identity,
)
from core import shared_identity


def _identity_file(root: Path) -> Path:
    return root / WORKSPACE_IDENTITY_FILENAME


def _shared_profile(name: str, root: Path) -> LibraryProfile:
    """Opt a profile into shared recognition exactly as Setup does on save."""
    profile = LibraryProfile.create(name, root, LibraryRole.NETWORK_SHARED)
    identity = adopt_workspace_identity(root)
    return profile.with_workspace_identity(identity)


def test_identity_file_contains_only_portable_identity(tmp_path):
    root = tmp_path / "shared" / "Library"
    root.mkdir(parents=True)

    _shared_profile("Studio Share", root)

    document = json.loads(_identity_file(root).read_text(encoding="utf-8"))
    assert set(document) == {"kind", "schema_version", "workspace_id"}
    assert document["kind"] == "collectigen-shared-workspace"
    assert document["schema_version"] == 1
    assert document["workspace_id"].startswith("workspace-")
    text = _identity_file(root).read_text(encoding="utf-8")
    forbidden = (str(tmp_path), tmp_path.name, "Administrator", "username", "notes", ".db", "cache")
    assert not any(value.casefold() in text.casefold() for value in forbidden)


def test_inspection_and_browsing_never_write(tmp_path):
    root = tmp_path / "uninitialized"
    root.mkdir()
    before = sorted(path.name for path in root.iterdir())

    inspection = inspect_workspace_identity(root)
    assert inspection.absent and not inspection.valid
    require_error = pytest.raises(WorkspaceIdentityError)
    with require_error as caught:
        require_workspace_identity(root)
    assert caught.value.code == "absent"

    assert sorted(path.name for path in root.iterdir()) == before
    assert not _identity_file(root).exists()


def test_create_adopts_existing_identity_without_overwriting(tmp_path):
    root = tmp_path / "shared"
    root.mkdir()
    original = shared_identity.create_workspace_identity(root).workspace_id
    payload = _identity_file(root).read_bytes()

    adopted = adopt_workspace_identity(root)

    assert adopted.workspace_id == original
    assert _identity_file(root).read_bytes() == payload
    assert shared_identity.create_workspace_identity(root).workspace_id == original
    assert _identity_file(root).read_bytes() == payload


def test_second_profile_recognizes_one_shared_library_at_a_different_mount_path(tmp_path):
    computer_one = tmp_path / "computer-one" / "mnt" / "share" / "Library"
    computer_one.mkdir(parents=True)
    (computer_one / "2024").mkdir()
    (computer_one / "2024" / "synthetic.png").write_bytes(b"synthetic image")

    first = _shared_profile("Studio Share", computer_one)
    identity_document = json.loads(_identity_file(computer_one).read_text(encoding="utf-8"))
    assert first.stable_id == identity_document["workspace_id"]
    assert first.workspace_id == identity_document["workspace_id"]

    # The same shared folder seen at a different mount path on a second computer.
    computer_two = tmp_path / "computer-two" / "remote" / "studio" / "Library"
    shutil.copytree(computer_one, computer_two)
    second_before = {str(path.relative_to(computer_two)) for path in computer_two.rglob("*")}
    payload_before = _identity_file(computer_two).read_bytes()

    second = _shared_profile("Network Studio", computer_two)

    assert second.stable_id == first.stable_id
    assert second.workspace_id == first.workspace_id
    assert second.role == LibraryRole.NETWORK_SHARED.value
    # Recognition reads the existing identity; it never rewrites the shared file.
    assert _identity_file(computer_two).read_bytes() == payload_before
    assert {str(path.relative_to(computer_two)) for path in computer_two.rglob("*")} == second_before

    # The federated catalog key is the shared identity plus a relative path, so
    # the same image resolves identically on both computers.
    key_one = (first.stable_id, "2024/synthetic.png")
    key_two = (second.stable_id, "2024/synthetic.png")
    assert key_one == key_two

    registry_one = LibraryProfileRegistry((first,))
    registry_two = LibraryProfileRegistry((second,))
    assert registry_one.get(first.stable_id) is not None
    assert registry_two.get(first.stable_id).stable_id == registry_one.get(first.stable_id).stable_id
    assert not registry_two.validate(second, replacing_id=second.stable_id)


@pytest.mark.parametrize(
    "payload,expected_code",
    [
        (b"not json at all", "malformed"),
        (b"[]", "malformed"),
        (
            json.dumps({
                "kind": "collectigen-shared-workspace", "schema_version": 1,
                "workspace_id": "workspace-" + "a" * 32, "machine_path": "C:/Users/example",
            }).encode(),
            "malformed",
        ),
        (
            json.dumps({
                "kind": "collectigen-shared-workspace", "schema_version": 1,
                "workspace_id": "not-a-workspace-id",
            }).encode(),
            "malformed",
        ),
        (
            json.dumps({
                "kind": "something-else", "schema_version": 1,
                "workspace_id": "workspace-" + "b" * 32,
            }).encode(),
            "malformed",
        ),
        (
            json.dumps({
                "kind": "collectigen-shared-workspace", "schema_version": 2,
                "workspace_id": "workspace-" + "c" * 32,
            }).encode(),
            "unsupported",
        ),
    ],
)
def test_malformed_or_unsupported_identity_fails_closed_without_changes(
    tmp_path, payload, expected_code,
):
    root = tmp_path / "shared"
    root.mkdir()
    _identity_file(root).write_bytes(payload)

    inspection = inspect_workspace_identity(root)
    assert inspection.fail_closed

    with pytest.raises(WorkspaceIdentityError) as caught:
        adopt_workspace_identity(root)
    assert caught.value.code == expected_code
    assert _identity_file(root).read_bytes() == payload


def test_unavailable_and_read_only_uninitialized_folder_fail_closed(tmp_path):
    missing = tmp_path / "disconnected"
    with pytest.raises(WorkspaceIdentityError) as caught:
        adopt_workspace_identity(missing)
    assert caught.value.code == "unavailable"
    assert not missing.exists()

    root = tmp_path / "read-only-share"
    root.mkdir()
    original_open = shared_identity.os.open

    def denied(path, flags, *args, **kwargs):
        if Path(path) == _identity_file(root):
            raise PermissionError(13, "read-only file system")
        return original_open(path, flags, *args, **kwargs)

    shared_identity.os.open = denied
    try:
        with pytest.raises(WorkspaceIdentityError) as caught:
            adopt_workspace_identity(root)
    finally:
        shared_identity.os.open = original_open
    assert caught.value.code == "read_only"
    assert not _identity_file(root).exists()
    assert "read-only" in str(caught.value)


def test_local_only_profile_keeps_path_identity_and_writes_nothing(tmp_path):
    root = tmp_path / "personal"
    root.mkdir()

    profile = LibraryProfile.create("Personal", root, LibraryRole.LOCAL_ONLY)

    assert not profile.uses_workspace_identity
    assert profile.stable_id.startswith("library-")
    assert list(root.iterdir()) == []


def test_turning_recognition_off_restores_path_identity_and_keeps_shared_file(tmp_path):
    root = tmp_path / "shared"
    root.mkdir()
    shared_profile = _shared_profile("Studio Share", root)
    payload = _identity_file(root).read_bytes()

    local_record = shared_profile.without_workspace_identity()

    assert not local_record.uses_workspace_identity
    assert local_record.stable_id != shared_profile.stable_id
    assert local_record.stable_id.startswith("library-")
    assert _identity_file(root).read_bytes() == payload


def test_registry_upsert_carries_identity_change_and_preserves_others(tmp_path):
    first_root = tmp_path / "first"
    second_root = tmp_path / "second"
    first_root.mkdir()
    second_root.mkdir()
    first = LibraryProfile.create("First", first_root, LibraryRole.LOCAL_ONLY)
    second = LibraryProfile.create("Second", second_root, LibraryRole.LOCAL_ONLY)
    registry = LibraryProfileRegistry((first, second))

    shared = _shared_profile("First", first_root)
    registry.upsert(shared, previous_id=first.stable_id)

    assert registry.get(first.stable_id) is None
    assert registry.get(shared.stable_id).workspace_id == shared.workspace_id
    assert registry.get(second.stable_id) == second


def test_settings_remap_default_and_scope_when_identity_changes(tmp_path):
    first_root = tmp_path / "first"
    other_root = tmp_path / "other"
    first_root.mkdir()
    other_root.mkdir()
    settings = AppSettings()
    first = LibraryProfile.create("First", first_root, LibraryRole.NETWORK_SHARED)
    other = LibraryProfile.create("Other", other_root, LibraryRole.LOCAL_ONLY)
    settings.set_library_registry(
        LibraryProfileRegistry((first, other)), active_library_id=first.stable_id,
    )
    settings.library_scope_ids = [first.stable_id, other.stable_id]
    settings.save(tmp_path / "settings.json")

    shared = _shared_profile("First", first_root)
    registry = settings.library_registry()
    registry.upsert(shared, previous_id=first.stable_id)
    settings.set_library_registry(
        registry, replacing_id=first.stable_id, replacement_id=shared.stable_id,
    )

    assert settings.active_library_id == shared.stable_id
    assert settings.library_scope_ids == [shared.stable_id, other.stable_id]
    assert settings.working_directory == str(first_root)


def test_library_record_keeps_path_local_and_identity_portable(tmp_path):
    root = tmp_path / "shared"
    root.mkdir()
    profile = _shared_profile("Studio Share", root)

    serialized = json.dumps(profile.to_dict())
    assert profile.workspace_id in serialized
    # The library record is machine-local and keeps the local folder path, but
    # the identity that crosses computers is only the bare workspace ID.
    assert LibraryProfile.from_dict(profile.to_dict()).workspace_id == profile.workspace_id
    identity_text = _identity_file(root).read_text(encoding="utf-8")
    assert str(tmp_path) not in identity_text
    assert "Administrator" not in identity_text


def test_saved_record_with_invalid_shared_identity_is_rejected(tmp_path):
    root = tmp_path / "shared"
    root.mkdir()
    profile = LibraryProfile.create(
        "Studio Share", root, LibraryRole.NETWORK_SHARED,
    ).with_changes(
        stable_id="workspace-not-hex",
        extra={"workspace_id": "workspace-not-hex"},
    )
    issues = LibraryProfileRegistry((profile,)).validate(
        profile, replacing_id=profile.stable_id,
    )
    assert any(issue.code == "invalid_workspace_id" for issue in issues)

    mismatch = LibraryProfile.create(
        "Studio Share", root, LibraryRole.NETWORK_SHARED,
    ).with_changes(
        stable_id="library-" + "0" * 20,
        extra={"workspace_id": "workspace-" + "a" * 32},
    )
    issues = LibraryProfileRegistry((mismatch,)).validate(
        mismatch, replacing_id=mismatch.stable_id,
    )
    assert any(issue.code == "workspace_id_conflict" for issue in issues)


@pytest.fixture
def qt_app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _dialog(registry, profile=None):
    from qt_app.library_profile_dialog import LibraryProfileDialog
    return LibraryProfileDialog(registry, profile=profile)


def _choose_role(dialog, role):
    dialog.role.setCurrentIndex(dialog.role.findData(role.value))


def test_setup_dialog_opts_a_shared_library_into_a_stable_identity(qt_app, tmp_path):
    root = tmp_path / "computer-one" / "Studio Share"
    root.mkdir(parents=True)
    registry = LibraryProfileRegistry(())

    dialog = _dialog(registry)
    assert not dialog.recognize_shared.isChecked()
    assert not dialog.recognize_shared.isEnabled()
    dialog.name.setText("Studio Share")
    dialog.root.setText(str(root))
    _choose_role(dialog, LibraryRole.NETWORK_SHARED)
    qt_app.processEvents()
    assert dialog.recognize_shared.isEnabled()
    assert "No shared identity" in dialog.shared_identity_status.text()

    dialog.recognize_shared.setChecked(True)
    qt_app.processEvents()
    assert "create" in dialog.shared_identity_status.text()
    dialog.accept()

    assert dialog.profile is not None
    identity_document = json.loads(_identity_file(root).read_text(encoding="utf-8"))
    assert dialog.profile.workspace_id == identity_document["workspace_id"]
    assert dialog.profile.stable_id == identity_document["workspace_id"]
    assert set(identity_document) == {"kind", "schema_version", "workspace_id"}
    registry.add(dialog.profile)
    assert registry.get(dialog.profile.stable_id) is not None


def test_setup_dialog_on_a_second_computer_recognizes_the_same_library(qt_app, tmp_path):
    one = tmp_path / "computer-one" / "share" / "Library"
    one.mkdir(parents=True)
    first_dialog = _dialog(LibraryProfileRegistry(()))
    first_dialog.name.setText("Studio Share")
    first_dialog.root.setText(str(one))
    _choose_role(first_dialog, LibraryRole.NETWORK_SHARED)
    first_dialog.recognize_shared.setChecked(True)
    qt_app.processEvents()
    first_dialog.accept()
    first = first_dialog.profile
    payload = _identity_file(one).read_bytes()

    two = tmp_path / "computer-two" / "remote" / "Library"
    shutil.copytree(one, two)
    second_dialog = _dialog(LibraryProfileRegistry(()))
    second_dialog.name.setText("Network Studio")
    second_dialog.root.setText(str(two))
    _choose_role(second_dialog, LibraryRole.NETWORK_SHARED)
    second_dialog.recognize_shared.setChecked(True)
    qt_app.processEvents()
    assert "already holds a CollectiGen shared identity" in second_dialog.shared_identity_status.text()
    second_dialog.accept()

    assert second_dialog.profile is not None
    assert second_dialog.profile.stable_id == first.stable_id
    assert second_dialog.profile.workspace_id == first.workspace_id
    assert _identity_file(two).read_bytes() == payload


def test_setup_dialog_fails_closed_on_malformed_identity_and_keeps_draft(qt_app, tmp_path):
    from qt_app.status_notifications import _footer_for_window
    root = tmp_path / "share"
    root.mkdir()
    malformed = b'{"kind":"collectigen-shared-workspace","path":"C:/Users/example"}'
    _identity_file(root).write_bytes(malformed)
    registry = LibraryProfileRegistry(())

    dialog = _dialog(registry)
    dialog.name.setText("Studio Share")
    dialog.root.setText(str(root))
    _choose_role(dialog, LibraryRole.NETWORK_SHARED)
    dialog.recognize_shared.setChecked(True)
    qt_app.processEvents()
    assert "blocked" in dialog.shared_identity_status.text()
    dialog.accept()

    assert dialog.isVisible() or dialog.profile is None
    assert dialog.profile is None
    assert registry.profiles == ()
    assert _identity_file(root).read_bytes() == malformed
    footer = _footer_for_window(dialog)
    assert "not a valid CollectiGen workspace identity" in footer.details.toPlainText()


def test_setup_dialog_local_only_never_offers_shared_recognition(qt_app, tmp_path):
    root = tmp_path / "personal"
    root.mkdir()
    dialog = _dialog(LibraryProfileRegistry(()))
    dialog.name.setText("Personal")
    dialog.root.setText(str(root))
    qt_app.processEvents()

    assert dialog.role.currentData() == LibraryRole.LOCAL_ONLY.value
    assert not dialog.recognize_shared.isEnabled()
    assert "Local Only" in dialog.shared_identity_status.text()
    dialog.accept()

    assert dialog.profile is not None
    assert not dialog.profile.uses_workspace_identity
    assert not _identity_file(root).exists()

