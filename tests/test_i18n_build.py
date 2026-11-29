#!/usr/bin/env python3
"""Assertions for dual-language build outputs and translation inventory."""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
INVENTORY = ROOT / "translation-inventory.yaml"

sys.path.insert(0, str(ROOT / "scripts"))
from build_site import md_to_url_key  # noqa: E402


def load_inventory() -> dict:
    import yaml

    with INVENTORY.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


class InventoryTests(unittest.TestCase):
    def test_inventory_covers_published_english_pages(self) -> None:
        inv = load_inventory()
        listed = {(p.get("en_path") or "").strip() for p in inv.get("pages") or []}
        expected = {
            "index.md",
            "tutorials/index.md",
            "tutorials/extract-point/index.md",
            "tutorials/extract-point/body.md",
            "open-data/index.md",
            "community/index.md",
            "LICENSE-CONTENT.md",
        }
        self.assertTrue(expected.issubset(listed), msg=f"missing {expected - listed}")

    def test_url_key_normalization(self) -> None:
        self.assertEqual(md_to_url_key("index.md"), "")
        self.assertEqual(md_to_url_key("tutorials/index.md"), "tutorials/")
        self.assertEqual(
            md_to_url_key("tutorials/extract-point/body.md"),
            "tutorials/extract-point/body/",
        )
        self.assertEqual(md_to_url_key("LICENSE-CONTENT.md"), "LICENSE-CONTENT/")


class BuildOutputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not (SITE / "index.html").is_file() or not (SITE / "id" / "index.html").is_file():
            raise unittest.SkipTest(
                "site/ dual build missing; run: python scripts/build_site.py"
            )

    def test_language_map_present(self) -> None:
        for rel in ("language-map.json", "id/language-map.json"):
            path = SITE / rel
            self.assertTrue(path.is_file(), msg=rel)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertIn("statuses", data)
            self.assertEqual(data["statuses"].get(""), "translated")
            self.assertEqual(
                data["statuses"].get("tutorials/extract-point/body/"), "stub"
            )

    def test_html_lang_and_hreflang(self) -> None:
        en = (SITE / "index.html").read_text(encoding="utf-8")
        id_html = (SITE / "id" / "index.html").read_text(encoding="utf-8")
        self.assertRegex(en, r'<html[^>]*lang="en"')
        self.assertRegex(id_html, r'<html[^>]*lang="id"')
        for html, path in (
            (en, "tutorials/"),
            (id_html, "tutorials/"),
        ):
            self.assertIn('hreflang="en"', html)
            self.assertIn('hreflang="id"', html)
            self.assertIn('hreflang="x-default"', html)
            self.assertIn("https://monsun.io/labs/", html)
            self.assertIn("https://monsun.io/labs/id/", html)

        en_tut = (SITE / "tutorials" / "extract-point" / "index.html").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            'href="https://monsun.io/labs/tutorials/extract-point/"', en_tut
        )
        self.assertIn(
            'href="https://monsun.io/labs/id/tutorials/extract-point/"', en_tut
        )
        canon = re.search(r'rel="canonical" href="([^"]+)"', en_tut)
        self.assertIsNotNone(canon)
        self.assertEqual(
            canon.group(1), "https://monsun.io/labs/tutorials/extract-point/"
        )

    def test_language_selector_present(self) -> None:
        html = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertIn("Bahasa Indonesia", html)
        self.assertIn("English", html)
        self.assertIn("language-switch.js", html)

    def test_english_urls_unchanged_paths(self) -> None:
        for rel in (
            "index.html",
            "tutorials/index.html",
            "tutorials/extract-point/index.html",
            "open-data/index.html",
            "community/index.html",
        ):
            self.assertTrue((SITE / rel).is_file(), msg=rel)

    def test_indonesian_mirror_paths(self) -> None:
        for rel in (
            "id/index.html",
            "id/tutorials/index.html",
            "id/tutorials/extract-point/index.html",
            "id/tutorials/extract-point/body/index.html",
            "id/open-data/index.html",
            "id/community/index.html",
        ):
            self.assertTrue((SITE / rel).is_file(), msg=rel)

    def test_shared_media_on_indonesian_tutorial(self) -> None:
        media = SITE / "id" / "tutorials" / "extract-point" / "media"
        self.assertTrue(media.is_dir())
        self.assertTrue((media / "download_area.png").is_file())


if __name__ == "__main__":
    unittest.main()
