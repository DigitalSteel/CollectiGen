from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage,QPainter
from PySide6.QtSvg import QSvgRenderer


ROOT=Path(__file__).resolve().parents[1]
BRAND=ROOT/"assets"/"brand"
RASTER=BRAND/"raster"
PRIMARY_SIZES=(16,24,32,48,64,128,256,512)
ICO_SIZES=((16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256))
VARIANTS={
    "collectigen-mark": (BRAND/"collectigen-mark.svg",PRIMARY_SIZES),
    "collectigen-mark-dark": (BRAND/"collectigen-mark-dark.svg",(256,)),
    "collectigen-mark-monochrome": (BRAND/"collectigen-mark-monochrome.svg",(256,)),
}


def _render(source: Path,size: int) -> QImage:
    renderer=QSvgRenderer(str(source))
    if not renderer.isValid(): raise RuntimeError(f"Invalid SVG source: {source}")
    image=QImage(size,size,QImage.Format_RGBA8888)
    image.fill(Qt.transparent)
    painter=QPainter(image)
    renderer.render(painter)
    painter.end()
    return image


def _rgba(image: QImage) -> bytes:
    converted=image.convertToFormat(QImage.Format_RGBA8888)
    return bytes(converted.bits()[:converted.sizeInBytes()])


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _expected_paths() -> list[Path]:
    paths=[]
    for name,(_source,sizes) in VARIANTS.items():
        paths.extend(RASTER/f"{name}-{size}.png" for size in sizes)
    return paths


def _manifest() -> dict:
    files=[]
    for path in sorted(
        [value[0] for value in VARIANTS.values()]
        +_expected_paths()+[BRAND/"collectigen.ico"],
        key=lambda item:item.relative_to(BRAND).as_posix(),
    ):
        entry={
            "path":path.relative_to(BRAND).as_posix(),
            "sha256":_sha256(path),
            "size_bytes":path.stat().st_size,
        }
        if path.suffix.casefold() in {".png",".ico"}:
            with Image.open(path) as image:
                entry["pixel_size"]=[image.width,image.height]
                entry["mode"]=image.mode
        files.append(entry)
    return {
        "schema_version":1,
        "source":"CollectiGen BRAND-01 approved hybrid A",
        "files":files,
    }


def build() -> None:
    RASTER.mkdir(parents=True,exist_ok=True)
    for name,(source,sizes) in VARIANTS.items():
        for size in sizes:
            target=RASTER/f"{name}-{size}.png"
            if not _render(source,size).save(str(target),"PNG"):
                raise RuntimeError(f"Could not write {target}")
    primary=Image.open(RASTER/"collectigen-mark-256.png").convert("RGBA")
    primary.save(BRAND/"collectigen.ico",format="ICO",sizes=list(ICO_SIZES),bitmap_format="png")
    (BRAND/"assets.json").write_text(
        json.dumps(_manifest(),indent=2,ensure_ascii=False)+"\n",encoding="utf-8",
    )


def check() -> None:
    missing=[path for path in _expected_paths()+[BRAND/"collectigen.ico",BRAND/"assets.json"] if not path.is_file()]
    if missing: raise RuntimeError("Missing brand assets: "+", ".join(str(path) for path in missing))
    for name,(source,sizes) in VARIANTS.items():
        if not source.is_file(): raise RuntimeError(f"Missing SVG source: {source}")
        svg=source.read_text(encoding="utf-8")
        lowered=svg.casefold()
        if any(marker in lowered for marker in ("<filter","<image","<metadata")):
            raise RuntimeError(f"Disallowed generated or embedded content in {source}")
        for size in sizes:
            path=RASTER/f"{name}-{size}.png"
            with Image.open(path) as image:
                if image.size!=(size,size) or image.mode!="RGBA":
                    raise RuntimeError(f"Unexpected PNG contract: {path}: {image.size} {image.mode}")
                if image.getbbox() is None or image.getpixel((0,0))[3]!=0:
                    raise RuntimeError(f"PNG transparency or coverage is invalid: {path}")
                if image.convert("RGBA").tobytes()!=_rgba(_render(source,size)):
                    raise RuntimeError(f"PNG does not match SVG source: {path}")
    with Image.open(BRAND/"collectigen.ico") as icon:
        sizes=set(icon.ico.sizes())
        if sizes!=set(ICO_SIZES): raise RuntimeError(f"Unexpected ICO frames: {sorted(sizes)}")
        primary=Image.open(RASTER/"collectigen-mark-256.png").convert("RGBA")
        for size in ICO_SIZES:
            frame=icon.ico.getimage(size).convert("RGBA")
            expected=primary if size==(256,256) else primary.resize(size,Image.Resampling.LANCZOS)
            if frame.tobytes()!=expected.tobytes():
                raise RuntimeError(f"ICO frame is not the deterministic primary-mark resize: {size}")
    recorded=json.loads((BRAND/"assets.json").read_text(encoding="utf-8"))
    if recorded!=_manifest(): raise RuntimeError("assets.json does not match the checked-in brand assets")


def main() -> int:
    parser=argparse.ArgumentParser(description="Build or verify CollectiGen brand assets.")
    parser.add_argument("--check",action="store_true",help="Verify without writing files.")
    args=parser.parse_args()
    check() if args.check else build()
    if not args.check: check()
    print("CollectiGen brand assets verified.")
    return 0


if __name__=="__main__": raise SystemExit(main())
