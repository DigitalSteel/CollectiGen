from pathlib import Path
from types import SimpleNamespace
import json

import pytest
from PIL import Image

from core.media_inventory import inspect_media, scan_media


def test_media_runtime_and_checks_are_in_exact_source_export():
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "tools/public-source-manifest.json").read_text(encoding="utf-8"))
    required = {"core/media_inventory.py", "qt_app/media_library_dialog.py",
                "tests/test_media_inventory.py", "tests/test_media_library_ui.py",
                "tools/mixed_media_visual.py"}
    assert required <= set(manifest["files"]), f"Missing media export files: {sorted(required - set(manifest['files']))}"


def test_mixed_content_and_extensions(tmp_path):
    still = tmp_path / "still.png"
    Image.new("RGB", (8, 8)).save(still)
    movie = tmp_path / "movie.mp4"
    movie.write_bytes(b"\x00\x00\x00\x18ftypisom" + b"\x00" * 20)
    renamed = tmp_path / "movie.jpg"
    renamed.write_bytes(movie.read_bytes())
    wrong = tmp_path / "wrong.webp"
    wrong.write_bytes(still.read_bytes())
    assert inspect_media(still, verify_pixels=True).image_ready
    assert inspect_media(movie).status == "Unregistered"
    assert inspect_media(renamed).kind == "Video"
    assert inspect_media(renamed).status == "Extension mismatch"
    assert not inspect_media(renamed).image_ready
    assert inspect_media(wrong).status == "Extension mismatch"
    assert not inspect_media(wrong, verify_pixels=True).image_ready


def test_animated_and_corrupt_stills_are_not_admitted(tmp_path):
    animation = tmp_path / "animated.png"
    Image.new("RGB", (8, 8), "red").save(animation, save_all=True,
        append_images=[Image.new("RGB", (8, 8), "blue")], duration=100, loop=0)
    assert inspect_media(animation, verify_pixels=True).kind == "Animation"
    assert not inspect_media(animation).image_ready
    broken = tmp_path / "broken.png"
    broken.write_bytes(animation.read_bytes()[:42])
    assert not inspect_media(broken, verify_pixels=True).image_ready


def test_nested_unknown_video_and_missing_family_visible_without_mutation(tmp_path):
    nested = tmp_path / "nested"
    nested.mkdir()
    video = nested / "video.mp4"
    video.write_bytes(b"invalid movie")
    orphan = nested / "missing.mp4.video.json"
    orphan.write_text("{}")
    hidden = tmp_path / ".dtrash"
    hidden.mkdir()
    (hidden / "ignored.mp4").write_bytes(b"ignored")
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    result = scan_media(tmp_path)
    assert result.complete
    assert {r.path for r in result.rows} == {video, orphan}
    assert {r.status for r in result.rows} == {"Unreadable", "Missing video"}
    assert before == {p: p.read_bytes() for p in before}


def test_inventory_limit_and_cancellation_are_explicit(tmp_path):
    for n in range(3):
        Image.new("RGB", (2, 2)).save(tmp_path / f"{n}.png")
    result = scan_media(tmp_path, limit=2)
    assert not result.complete and len(result.rows) == 2
    with pytest.raises(InterruptedError):
        scan_media(tmp_path, should_cancel=lambda: True)


def test_registered_video_routes_only_with_matching_length(tmp_path, monkeypatch):
    import core.media_inventory as module
    path = tmp_path / "clip.mp4"
    path.write_bytes(b"\x00\x00\x00\x18ftypisom" + b"\x00" * 20)
    path.with_name(path.name + ".video.json").write_text("{}")
    record = SimpleNamespace(supported=True, asset=SimpleNamespace(byte_length=path.stat().st_size))
    monkeypatch.setattr(module.VideoAssetRecord, "read", lambda _: record)
    assert inspect_media(path).video_ready
    record.asset.byte_length += 1
    assert inspect_media(path).status == "Changed file"
    assert not inspect_media(path).video_ready


def test_redirects_are_never_followed(tmp_path, monkeypatch):
    from core.verified_transfer import VerifiedTransferEngine
    path = tmp_path / "still.png"
    Image.new("RGB", (2, 2)).save(path)
    monkeypatch.setattr(VerifiedTransferEngine, "_redirected", staticmethod(lambda _: True))
    assert not inspect_media(path).image_ready
    with pytest.raises(ValueError):
        scan_media(tmp_path)


def test_avif_is_an_unsupported_image_not_a_video(tmp_path):
    path = tmp_path / "still.avif"
    path.write_bytes(b"\x00\x00\x00\x18ftypavif" + b"\x00" * 20)
    entry = inspect_media(path)
    assert entry.kind == "Image" and entry.status == "Unsupported image"
    assert not entry.image_ready and not entry.video_ready


def test_cloud_placeholder_is_not_opened(tmp_path, monkeypatch):
    from core.library_storage import LibraryStorageInspector
    path = tmp_path / "online.png"
    path.write_bytes(b"not local content")
    monkeypatch.setattr(LibraryStorageInspector, "requires_remote_content", lambda *a, **k: True)
    monkeypatch.setattr(Path, "open", lambda *a, **k: pytest.fail("Placeholder content opened"))
    assert inspect_media(path).status == "Unavailable"


def test_directory_only_tree_is_bounded(tmp_path):
    for n in range(11):
        (tmp_path / str(n)).mkdir()
    result = scan_media(tmp_path, limit=1)
    assert not result.complete and not result.rows
    assert "limit" in result.issues[0]


def test_bounded_image_limit_does_not_decode(tmp_path, monkeypatch):
    import core.media_inventory as module
    path = tmp_path / "large.png"
    Image.new("RGB", (4, 4)).save(path)
    monkeypatch.setattr(module, "MAX_IMAGE_PIXELS", 15)
    assert inspect_media(path, verify_pixels=True).status == "Inspection limit"
