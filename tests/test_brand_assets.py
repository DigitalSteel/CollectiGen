from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image


ROOT=Path(__file__).resolve().parents[1]
BRAND=ROOT/"assets"/"brand"


def test_brand_sources_and_generated_asset_contract():
    for name in ("collectigen-mark.svg","collectigen-mark-dark.svg","collectigen-mark-monochrome.svg"):
        text=(BRAND/name).read_text(encoding="utf-8")
        assert 'viewBox="0 0 1024 1024"' in text
        assert "<title" in text and "<desc" in text
        assert all(marker not in text.casefold() for marker in ("<text","<filter","<image","<metadata"))
    assert "<linearGradient" in (BRAND/"collectigen-mark.svg").read_text(encoding="utf-8")
    assert "<linearGradient" in (BRAND/"collectigen-mark-dark.svg").read_text(encoding="utf-8")
    assert "<linearGradient" not in (BRAND/"collectigen-mark-monochrome.svg").read_text(encoding="utf-8")
    manifest=json.loads((BRAND/"assets.json").read_text(encoding="utf-8"))
    assert manifest["schema_version"]==1
    assert manifest["source"]=="CollectiGen BRAND-01 approved hybrid A"
    assert len(manifest["files"])==14

    for size in (16,24,32,48,64,128,256,512):
        with Image.open(BRAND/"raster"/f"collectigen-mark-{size}.png") as image:
            assert image.size==(size,size)
            assert image.mode=="RGBA"
            assert image.getpixel((0,0))[3]==0
            assert image.getbbox() is not None
    with Image.open(BRAND/"collectigen.ico") as icon:
        assert set(icon.ico.sizes())=={(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)}


def test_brand_assets_rebuild_deterministically():
    result=subprocess.run(
        [sys.executable,str(ROOT/"tools"/"Build-BrandAssets.py"),"--check"],
        cwd=ROOT,capture_output=True,text=True,check=False,
    )
    assert result.returncode==0,result.stdout+result.stderr
    assert "brand assets verified" in result.stdout.casefold()


def test_qt_brand_helpers_load_the_canonical_assets(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    from qt_app.brand import about_mark,application_icon

    app=QApplication.instance() or QApplication([])
    icon=application_icon()
    assert not icon.isNull()
    assert {(size.width(),size.height()) for size in icon.availableSizes()} >= {
        (16,16),(32,32),(48,48),(256,256),
    }
    mark=about_mark()
    assert not mark.isNull()
    assert (mark.width(),mark.height())==(112,112)
    app.processEvents()


def test_brand_is_integrated_into_qt_package_and_public_source():
    entry=(ROOT/"qt_main.py").read_text(encoding="utf-8")
    main=(ROOT/"qt_app"/"main_window.py").read_text(encoding="utf-8")
    package=(ROOT/"tools"/"Build-PortablePackage.ps1").read_text(encoding="utf-8")
    verify=(ROOT/"tools"/"Test-PortablePackage.ps1").read_text(encoding="utf-8")
    public=json.loads((ROOT/"tools"/"public-source-manifest.json").read_text(encoding="utf-8"))["files"]
    assert "setWindowIcon(application_icon())" in entry
    assert "SetCurrentProcessExplicitAppUserModelID" in entry
    assert "about_mark" in main and "setIconPixmap" in main
    assert "dark_background" not in main
    assert '"assets"' in package and '"CollectiGen.ico"' in package
    assert "assets\\brand\\collectigen.ico" in verify and "CollectiGen.ico" in verify
    assert {
        "assets/brand/collectigen-mark.svg",
        "assets/brand/collectigen.ico",
        "assets/brand/assets.json",
        "qt_app/brand.py",
        "tools/Build-BrandAssets.py",
    } <= set(public)
