from pathlib import Path
import re
import pytest
from tools.distribution_readme import render_distribution_readme


def test_readme_uses_versioned_notes_and_package_relative_help_links(tmp_path):
    version = "0.98.0-alpha.1"
    notes = f"# CollectiGen v{version}\r\n\r\n## New features\r\n\r\n- Review duplicates.\r\n\r\n## Known limitations\r\n\r\nUnsigned testing build.\r\n"
    result = render_distribution_readme(version, notes)
    assert result.index("Review duplicates.") < result.index("## Start and test safely")
    assert result.index("Unsigned testing build.") < result.index("## Start and test safely")
    assert "Image and video requests can be drafted and reused" in result
    assert "execution depends on configured, supported adapters" in result
    assert "Start_CollectiGen.bat" in result
    links = re.findall(r"\]\(([^)]+)\)", result)
    assert links == ["docs/USER_GUIDE.md", f"docs/releases/v{version}.md", "WINDOWS_PREREQUISITES.md", "SUPPORT.md", "PRIVACY.md"]
    assert all(not Path(link).is_absolute() and ".." not in Path(link).parts for link in links)
    assert "\r" not in result


def test_readme_refuses_wrong_version_notes():
    with pytest.raises(ValueError, match="match"):
        render_distribution_readme("0.98.0-alpha.1", "# CollectiGen v0.97.0-alpha.1\n")
    with pytest.raises(ValueError, match="Invalid"):
        render_distribution_readme("../private", "# CollectiGen v../private\n")


def test_package_builder_generates_readme_before_inventory():
    text = (Path(__file__).resolve().parents[1] / "tools" / "Build-PortablePackage.ps1").read_text(encoding="utf-8")
    root_files = text.split("$RootFiles = @(", 1)[1].split(")", 1)[0]
    assert '"README.md"' not in root_files
    assert text.index('"distribution_readme.py"') < text.index('$PackageManifest')
