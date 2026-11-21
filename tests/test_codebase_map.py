from __future__ import annotations

from pathlib import Path

import pytest

from tools.codebase_map import SKILL, safe_file, validate


def make_map(root: Path, text: str) -> None:
    folder = root / SKILL
    (folder / "references").mkdir(parents=True)
    (folder / "SKILL.md").write_text("[Example](references/example.md)\n", encoding="utf-8")
    (folder / "references" / "example.md").write_text(text, encoding="utf-8")


def test_definitions_are_checked_without_executing_source(tmp_path):
    make_map(tmp_path, "`core/example.py::Service.run` and `core/example.py::prepare`\n")
    (tmp_path / "core").mkdir()
    (tmp_path / "core/example.py").write_text(
        "raise RuntimeError('must never execute')\n"
        "class Service:\n    async def run(self): pass\n"
        "def prepare(): pass\n", encoding="utf-8",
    )
    errors, references, targets = validate(tmp_path, {"core/example.py"})
    assert errors == []
    assert (references, targets) == (1, 2)


def test_missing_and_renamed_owners_are_reported(tmp_path):
    make_map(tmp_path, "`core/example.py::OldOwner` `tests/test_removed.py`\n")
    (tmp_path / "core").mkdir()
    (tmp_path / "core/example.py").write_text("class NewOwner: pass\n", encoding="utf-8")
    errors, _, _ = validate(tmp_path, {"core/example.py", "tests/test_removed.py"})
    assert len(errors) == 2
    assert "missing Python definition" in errors[0]
    assert "missing file" in errors[1]


def test_companion_sources_and_harness_are_exact_nonexecuted_targets(tmp_path):
    paths = {
        "integrations/swarmui/CollectiGenReadOnlyInventory/InventoryContract.cs",
        "integrations/swarmui/CollectiGenReadOnlyInventory/CollectiGenReadOnlyInventory.csproj",
        "integrations/swarmui/CollectiGenReadOnlyInventory/README.md",
        "tools/check_swarm_companion_contract.ps1",
        "tools/qualify_swarm_companion_host.ps1",
    }
    make_map(tmp_path, " ".join(f"`{path}`" for path in sorted(paths)))
    for relative in paths:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Not executable fixture content", encoding="utf-8")
    assert validate(tmp_path, paths) == ([], 1, 5)
    (tmp_path / SKILL / "references/example.md").write_text(
        "`integrations/unreviewed/private.cs` `tools/arbitrary.ps1`", encoding="utf-8",
    )
    errors, _, _ = validate(tmp_path, paths)
    assert len(errors) == 2
    assert all("not an allowed source/document path" in error for error in errors)


@pytest.mark.parametrize("target", [
    "data/private.py", "Training/private.py", "Output/private.md",
    "core/../data/private.py", "/outside/private.py", "C:/private.py",
    "core/untracked.py",
])
def test_unsafe_or_untracked_targets_are_not_opened(tmp_path, monkeypatch, target):
    make_map(tmp_path, f"`{target}::Secret`\n")
    original = Path.read_text
    reads = []

    def read_text(path, *args, **kwargs):
        reads.append(path)
        assert SKILL in path.as_posix()
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read_text)
    errors, _, _ = validate(tmp_path, {"core/../data/private.py"})
    assert errors
    assert len(reads) == 2  # Only the skill and its reference, never target data.


def test_linked_source_is_rejected_before_read(tmp_path, monkeypatch):
    make_map(tmp_path, "`core/example.py::Owner`\n")
    source = tmp_path / "core/example.py"
    source.parent.mkdir()
    source.write_text("class Owner: pass\n", encoding="utf-8")
    original = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda path: path == source or original(path))
    errors, _, _ = validate(tmp_path, {"core/example.py"})
    assert len(errors) == 1
    assert "linked paths" in errors[0]


def test_reference_cannot_escape_skill_folder(tmp_path):
    make_map(tmp_path, "`AGENTS.md`\n")
    (tmp_path / SKILL / "SKILL.md").write_text(
        "[Bad](references/../../private.md)\n", encoding="utf-8",
    )
    errors, _, _ = validate(tmp_path, set())
    assert len(errors) == 1
    assert "invalid reference name" in errors[0]


def test_invalid_python_and_empty_maps_fail(tmp_path):
    make_map(tmp_path, "`core/broken.py::Owner`\n")
    source = tmp_path / "core/broken.py"
    source.parent.mkdir()
    source.write_text("class :", encoding="utf-8")
    errors, _, _ = validate(tmp_path, {"core/broken.py"})
    assert len(errors) == 1
    (tmp_path / SKILL / "references/example.md").write_text("No paths\n", encoding="utf-8")
    assert "no navigation targets" in validate(tmp_path, set())[0][0]


@pytest.mark.parametrize("relative", ["../outside.md", "core/../outside.py", "core//file.py"])
def test_noncanonical_paths_are_rejected(tmp_path, relative):
    with pytest.raises(ValueError, match="non-canonical"):
        safe_file(tmp_path, relative)
