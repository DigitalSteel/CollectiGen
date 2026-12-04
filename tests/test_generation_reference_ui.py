"""Synthetic exact-source reference selection and stale-file guards."""
from hashlib import sha256
from io import BytesIO

from PIL import Image
import pytest

from qt_app import generation_dialog as module


def image(color):
    stream = BytesIO()
    Image.new("RGB", (64, 64), color).save(stream, format="PNG")
    return stream.getvalue()


class Jobs:
    def cancel(self, _job_id):
        pass


def test_select_reopen_stale_and_clear_additional_references(qt_test_scope, tmp_path, monkeypatch):
    first = image("red")
    second = image("blue")
    first_sha, second_sha = sha256(first).hexdigest(), sha256(second).hexdigest()
    identity = {"collection": [{"image_sha256": first_sha, "knowledge_sha256": None}],
                "protected": False}
    extra_path = tmp_path / "second.png"
    extra_path.write_bytes(second)
    dialog = module.GenerationDialog(Jobs(), storage_root=tmp_path,
        source_identity=identity, source_current_provider=lambda: identity,
        source_image_provider=lambda: {"bytes": first, "sha256": first_sha},
        source_image_bytes=first)
    dialog._run = lambda _name, work, done: done(work())
    dialog.configure_remix()
    dialog.image_task.setCurrentIndex(dialog.image_task.findData("reference_image"))
    monkeypatch.setattr(module.QFileDialog, "getOpenFileNames",
                        lambda *args: ([str(extra_path)], ""))
    dialog.choose_reference_images()
    assert [item.reference for item in dialog.plan.request.stages[0].inputs] == [
        "sha256:" + first_sha, "sha256:" + second_sha]
    assert len(dialog.plan.source_identity["collection"]) == 2
    assert dialog._reference_current() == dialog.plan.source_identity
    assert dialog._reference_image(second_sha)["bytes"] == second
    third_path = tmp_path / "third.png"; third_path.write_bytes(image("yellow"))
    third_sha = sha256(third_path.read_bytes()).hexdigest()
    monkeypatch.setattr(module.QFileDialog, "getOpenFileNames", lambda *args: ([str(third_path)], ""))
    dialog.choose_reference_images()
    assert [row["sha256"] for row in dialog._additional_references] == [second_sha, third_sha]
    assert dialog.reference_cards_layout.count() == 2
    monkeypatch.setattr(module.QFileDialog, "getOpenFileName", lambda *args: ("", ""))
    dialog.replace_reference_image(third_sha)
    assert [row["sha256"] for row in dialog._additional_references] == [second_sha, third_sha]
    fourth_path = tmp_path / "fourth.png"; fourth_path.write_bytes(image("purple"))
    fourth_sha = sha256(fourth_path.read_bytes()).hexdigest()
    monkeypatch.setattr(module.QFileDialog, "getOpenFileName", lambda *args: (str(fourth_path), ""))
    dialog.replace_reference_image(third_sha)
    assert [row["sha256"] for row in dialog._additional_references] == [second_sha, fourth_sha]
    dialog.remove_reference_image(fourth_sha)
    assert [row["sha256"] for row in dialog._additional_references] == [second_sha]
    assert dialog._reference_current() == dialog.plan.source_identity
    extra_path.write_bytes(image("green"))
    with pytest.raises(ValueError, match="changed"):
        dialog._reference_image(second_sha)
    dialog.clear_reference_images()
    assert len(dialog.plan.request.stages[0].inputs) == 1
    assert dialog.plan.source_identity == identity
    dialog.reject()
