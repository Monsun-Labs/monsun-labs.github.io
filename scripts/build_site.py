#!/usr/bin/env python3
"""Build English + Indonesian Monsun Labs sites into one deployment tree.

Order matters: English writes to site/, then Indonesian to site/id/.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS_EN = ROOT / "docs"
DOCS_ID = ROOT / "docs-id"
SITE = ROOT / "site"
INVENTORY = ROOT / "translation-inventory.yaml"

SHARED_STYLE = Path("stylesheets/home.css")
SHARED_JS = Path("javascripts/language-switch.js")
MEDIA_GLOB = "**/media"


def _load_yaml(path: Path) -> dict:
    try:
        import yaml  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise SystemExit(
            "PyYAML is required (install zensical or pyyaml)"
        ) from exc
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise SystemExit(f"Invalid inventory structure in {path}")
    return data


def sync_shared_assets() -> None:
    """Copy shared CSS/JS and English media trees into docs-id."""
    for rel in (SHARED_STYLE, SHARED_JS):
        src = DOCS_EN / rel
        dst = DOCS_ID / rel
        if not src.is_file():
            raise SystemExit(f"Missing shared asset: {src}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        print(f"synced {rel.as_posix()}")

    for media_dir in DOCS_EN.glob(MEDIA_GLOB):
        if not media_dir.is_dir():
            continue
        rel = media_dir.relative_to(DOCS_EN)
        dst = DOCS_ID / rel
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(media_dir, dst)
        print(f"synced media {rel.as_posix()}/")


def run_zensical(config: Path, *, clean: bool, strict: bool) -> None:
    cmd = [sys.executable, "-m", "zensical", "build", "--config-file", str(config)]
    # Prefer the zensical console script when available.
    zensical_bin = shutil.which("zensical")
    if zensical_bin:
        cmd = [zensical_bin, "build", "--config-file", str(config)]
    if clean:
        cmd.append("--clean")
    if strict:
        cmd.append("--strict")
    print("→", " ".join(cmd))
    subprocess.run(cmd, cwd=ROOT, check=True)


def md_to_url_key(en_path: str) -> str:
    """Map a Markdown source path to the published directory URL key."""
    path = (en_path or "").strip().lstrip("/")
    if path in ("", "index.md"):
        return ""
    if path.endswith("/index.md"):
        return path[: -len("index.md")]
    if path.endswith("index.md"):
        return path[: -len("index.md")]
    if path.endswith(".md"):
        return path[: -len(".md")] + "/"
    return path if path.endswith("/") else path + "/"


def write_language_map(inventory: dict) -> None:
    pages: dict[str, str] = {}
    statuses: dict[str, str] = {}
    for entry in inventory.get("pages") or []:
        en_path = (entry.get("en_path") or "").strip().lstrip("/")
        status = (entry.get("status") or "missing").strip()
        key = md_to_url_key(en_path)
        statuses[key] = status
        pages[key] = entry.get("id_path") or ""

    payload = {
        "en_root": "https://monsun.io/labs/",
        "id_root": "https://monsun.io/labs/id/",
        "pages": pages,
        "statuses": statuses,
    }
    SITE.mkdir(parents=True, exist_ok=True)
    targets = [SITE / "language-map.json", SITE / "id" / "language-map.json"]
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    for target in targets:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(f"wrote {target.relative_to(ROOT).as_posix()}")


def verify_outputs() -> None:
    required = [
        SITE / "index.html",
        SITE / "id" / "index.html",
        SITE / "language-map.json",
        SITE / "id" / "language-map.json",
        SITE / "sitemap.xml",
        SITE / "id" / "sitemap.xml",
    ]
    missing = [p for p in required if not p.is_file()]
    if missing:
        raise SystemExit(
            "Build verification failed; missing:\n"
            + "\n".join(f"  - {p.relative_to(ROOT)}" for p in missing)
        )
    print("verified dual-language site outputs")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--no-clean",
        action="store_true",
        help="Do not pass --clean to zensical",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Pass --strict to zensical",
    )
    parser.add_argument(
        "--skip-sync",
        action="store_true",
        help="Skip copying shared assets into docs-id",
    )
    args = parser.parse_args()

    if not INVENTORY.is_file():
        raise SystemExit(f"Missing {INVENTORY.name}")

    inventory = _load_yaml(INVENTORY)
    if not args.skip_sync:
        sync_shared_assets()

    run_zensical(ROOT / "zensical.toml", clean=not args.no_clean, strict=args.strict)
    # Indonesian must run after English so site/id/ is not wiped.
    run_zensical(
        ROOT / "zensical.id.toml", clean=not args.no_clean, strict=args.strict
    )
    write_language_map(inventory)
    verify_outputs()
    print("Dual-language build complete → site/ and site/id/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
