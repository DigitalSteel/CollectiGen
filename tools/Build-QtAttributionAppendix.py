from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import zipfile
from pathlib import Path


QT_VERSION="6.11.2"
QT_SOURCE_URL="https://download.qt.io/official_releases/qt/6.11/6.11.2/single/qt-everywhere-src-6.11.2.zip"
QT_SOURCE_SHA256="0bc81a7420e2d5c99ac241f5c37ca3fa3e666f91f178fbac4bb2b5de23b4757c"
PYSIDE_WHEEL="pyside6_essentials-6.11.2-cp310-abi3-win_amd64.whl"
PYSIDE_WHEEL_SHA256="c8a29def77032773a30879f7f24415b5395ad08592d147c170824ef4c735dfc1"


def _text_record(path: str,content: bytes) -> dict:
    text=content.decode("utf-8-sig",errors="replace")
    return {
        "path":path,
        "size_bytes":len(content),
        "sha256":hashlib.sha256(content).hexdigest(),
        "text_sha256":hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "text":text,
    }


def build(source_archive: Path) -> dict:
    digest=hashlib.sha256(source_archive.read_bytes()).hexdigest()
    if digest!=QT_SOURCE_SHA256:
        raise ValueError(f"Qt source archive hash mismatch: {digest}")
    with zipfile.ZipFile(source_archive) as archive:
        names=set(archive.namelist())
        attribution_paths=sorted(name for name in names if name.endswith("qt_attribution.json"))
        entries=[]
        for source_path in attribution_paths:
            payload=json.loads(archive.read(source_path).decode("utf-8-sig"),strict=False)
            values=payload if isinstance(payload,list) else [payload]
            if not all(isinstance(value,dict) for value in values):
                raise ValueError(f"invalid attribution payload: {source_path}")
            for index,value in enumerate(values):
                record={"source_path":source_path,"source_index":index,"metadata":value}
                license_name=str(value.get("LicenseFile") or "").strip()
                if license_name:
                    license_path=posixpath.normpath(posixpath.join(posixpath.dirname(source_path),license_name))
                    if license_path not in names:
                        raise ValueError(f"missing attribution license file: {license_path}")
                    record["license_file"]=_text_record(license_path,archive.read(license_path))
                entries.append(record)
        license_paths=sorted(
            name for name in names
            if "/LICENSES/" in name and not name.endswith("/")
        )
        unique_licenses={}
        for path in license_paths:
            record=_text_record(path,archive.read(path))
            unique_licenses.setdefault(record["sha256"],record)
    return {
        "schema_version":1,
        "roadmap_id":"REL-03",
        "qt_version":QT_VERSION,
        "pyside6_essentials_wheel":{
            "filename":PYSIDE_WHEEL,
            "sha256":PYSIDE_WHEEL_SHA256,
        },
        "qt_source":{
            "url":QT_SOURCE_URL,
            "sha256":QT_SOURCE_SHA256,
        },
        "scope":{
            "method":"conservative_upstream_superset",
            "statement":"The official PySide6 Essentials wheel does not carry Qt's build-time SBOM. This appendix retains every Qt 6.11.2 source attribution record and every unique source LICENSES text, then the package audit separately inventories every exact wheel-owned binary. The appendix can over-attribute source/example components; it does not claim undocumented wheel build flags.",
            "attribution_file_count":len(attribution_paths),
            "attribution_entry_count":len(entries),
            "unique_source_license_count":len(unique_licenses),
        },
        "attributions":entries,
        "source_licenses":[unique_licenses[key] for key in sorted(unique_licenses)],
    }


def main() -> int:
    parser=argparse.ArgumentParser(description="Build the Qt 6.11.2 conservative attribution appendix.")
    parser.add_argument("--source-archive",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    payload=build(args.source_archive.resolve())
    args.output.write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
