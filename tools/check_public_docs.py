"""Release-bar check for the public repo's README.md and CHANGELOG.md.

Verifies both files exist, every Markdown link resolves (relative paths and
anchors locally; GitHub release/tag/download links against the published
release set), and that expected current release tags appear in both files.

Usage:
    python tools/check_public_docs.py --releases-json releases.json \
        --expected-tag collectigen.suite-manager/v0.12.0-alpha.1
    python tools/check_public_docs.py --live \
        --allow-tag collectigen.suite-manager/v0.12.0-alpha.1
"""
from __future__ import annotations

import argparse, json, re, subprocess, sys, urllib.parse
from pathlib import Path

REPO = "https://github.com/DigitalSteel/CollectiGen"
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.M)
GH = r"C:\Program Files\GitHub CLI\gh.exe"

def slug(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[`*_~]", "", text).strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"\s+", "-", text)

def headings(path: Path) -> set[str]:
    return {slug(m.group(1)) for m in HEADING.finditer(path.read_text(encoding="utf-8"))}

def links(md: str) -> list[str]:
    # Ignore fenced code blocks so examples are not treated as live links.
    cleaned = re.sub(r"```.*?```", "", md, flags=re.S)
    return LINK.findall(cleaned)

def load_releases(args) -> dict[str, set[str]] | None:
    if args.releases_json:
        data = json.loads(Path(args.releases_json).read_text(encoding="utf-8"))
    elif args.live:
        cmd = [GH, "api", "--paginate", "-X", "GET", "repos/DigitalSteel/CollectiGen/releases", "-f", "per_page=100"]
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode != 0:
            raise RuntimeError(p.stderr.strip()[:400])
        out = p.stdout.strip()
        dec = json.JSONDecoder()
        data, i = [], 0
        while i < len(out):
            while i < len(out) and out[i] in " \r\n\t":
                i += 1
            if i >= len(out):
                break
            obj, j = dec.raw_decode(out, i)
            data.extend(obj if isinstance(obj, list) else [obj])
            i = j
    else:
        return None
    result: dict[str, set[str]] = {}
    for r in data:
        if r.get("draft"):
            continue
        result[r["tag_name"]] = {a["name"] for a in r.get("assets", [])}
    return result

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path.cwd())
    ap.add_argument("--releases-json", type=Path, help="Saved gh api releases JSON for offline checking")
    ap.add_argument("--live", action="store_true", help="Query GitHub releases via gh api")
    ap.add_argument("--allow-tag", action="append", default=[], help="Tag of the release being published (not yet public)")
    ap.add_argument("--expected-tag", action="append", default=[], help="Require this release tag in README.md and CHANGELOG.md")
    args = ap.parse_args()
    root = args.root.resolve()
    errors: list[str] = []
    docs = {}
    for name in ("README.md", "CHANGELOG.md"):
        p = root / name
        if not p.is_file() or not p.read_text(encoding="utf-8").strip():
            errors.append(f"missing or empty: {name}")
        else:
            docs[name] = p.read_text(encoding="utf-8")

    releases = load_releases(args)
    allowed = set(args.allow_tag)
    checked_remote = 0
    for name, md in docs.items():
        for url in links(md):
            if url.startswith("#"):
                if url[1:] not in headings(root / name):
                    errors.append(f"{name}: broken anchor {url}")
                continue
            parsed = urllib.parse.urlparse(url)
            if parsed.scheme in ("http", "https"):
                if releases is None or not parsed.path.startswith("/DigitalSteel/CollectiGen/releases/"):
                    continue
                parts = parsed.path.split("/")
                if len(parts) >= 6 and parts[4] == "tag":
                    tag = urllib.parse.unquote("/".join(parts[5:]))
                    if tag not in releases and tag not in allowed:
                        errors.append(f"{name}: unknown release tag {tag}")
                    checked_remote += 1
                elif len(parts) >= 7 and parts[4] == "download":
                    rest = [urllib.parse.unquote(p) for p in parts[5:]]
                    tag, asset = "/".join(rest[:-1]), rest[-1]
                    if tag not in allowed:
                        if tag not in releases:
                            errors.append(f"{name}: unknown download tag {tag}")
                        elif asset not in releases[tag]:
                            errors.append(f"{name}: missing asset {asset} on {tag}")
                    checked_remote += 1
                continue
            if parsed.scheme or parsed.netloc:
                continue
            target = (root / urllib.parse.unquote(parsed.path)).resolve()
            if not str(target).startswith(str(root)):
                errors.append(f"{name}: link escapes checkout: {url}")
                continue
            if not target.is_file():
                errors.append(f"{name}: broken relative link {url}")
                continue
            if parsed.fragment and target.suffix.lower() == ".md" and parsed.fragment not in headings(target):
                errors.append(f"{name}: broken anchor {url}")

    for tag in args.expected_tag:
        for name, md in docs.items():
            if tag not in md:
                errors.append(f"{name}: missing expected release tag {tag}")

    if errors:
        print("Public docs check FAILED:")
        for e in errors:
            print("  -", e)
        return 1
    print(f"Public docs check OK: README.md, CHANGELOG.md; {checked_remote} release links validated"
          + (f"; {len(args.expected_tag)} expected tags present" if args.expected_tag else ""))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
