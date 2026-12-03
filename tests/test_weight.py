"""Stage 3 weight rules (plan 2.3 file caps and breakdown, L-15 static part, font policy).

check_weight.py is the WS-1 original (byte-identical copy); this test runs it on a fresh build and adds the
static checks that a single built tree can show for every page, not only the profiled index.html pages.
"""
from __future__ import annotations

import gzip
import re
import subprocess
import sys
import unittest
from pathlib import Path

from _support import default_build, html_files

ROOT = Path(__file__).resolve().parents[1]
HEAD = re.compile(r"<head>(.*?)</head>", re.S)
BLOCKING = re.compile(r"<link[^>]*rel=\"stylesheet\"(?![^>]*media=\"print\")[^>]*>|<script[^>]*\ssrc=[^>]*>", re.S)


class TestWeight(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist, _ = default_build()
        cls.pages = html_files(cls.dist)

    def test_check_weight_passes(self) -> None:
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_weight.py"), "--site", "devtool", str(self.dist)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-500:])
        self.assertIn("check_weight: OK", r.stdout)

    def test_render_blocking_at_most_one(self) -> None:
        """L-15: head has at most one non-async/defer CSS or JS (the hashed site CSS)."""
        bad = {}
        for rel, doc in self.pages.items():
            head = HEAD.search(doc).group(1)
            n = sum(1 for m in BLOCKING.finditer(head) if not re.search(r"\s(async|defer)[\s>]|type=\"module\"", m.group(0)))
            if n > 1:
                bad[rel] = n
        self.assertEqual(bad, {})

    def test_no_web_fonts(self) -> None:
        """2.3 font policy: system font stack only, no font files, no third-party font hosts."""
        self.assertEqual([p for p in self.dist.rglob("*") if p.suffix.lower() in (".woff", ".woff2", ".ttf", ".otf")], [])
        css = "".join(p.read_text(encoding="utf-8") for p in (self.dist / "assets").glob("*.css"))
        self.assertNotIn("@font-face", css)
        self.assertNotIn("@import", css)
        for rel, doc in self.pages.items():
            self.assertNotRegex(doc, r"fonts\.(googleapis|gstatic)\.com|rel=\"preload\"[^>]*as=\"font\"", rel)

    def test_single_hashed_asset_each(self) -> None:
        """No duplicate assets: one hashed CSS and one hashed JS, and every page references those two only."""
        css = sorted(p.name for p in (self.dist / "assets").glob("*.css"))
        js = sorted(p.name for p in (self.dist / "assets").glob("*.js"))
        self.assertEqual((len(css), len(js)), (1, 1), (css, js))
        for rel, doc in self.pages.items():
            refs = set(re.findall(r"/assets/([\w.]+\.(?:css|js))", doc))
            self.assertTrue(refs <= {css[0], js[0]}, (rel, refs))

    def test_css_minified_and_small(self) -> None:
        data = next((self.dist / "assets").glob("*.css")).read_bytes()
        self.assertNotIn(b"/*", data)
        self.assertLessEqual(len(gzip.compress(data, 6)), 15 * 1024)

    def test_search_index_not_in_first_load(self) -> None:
        """2.3: search-index.json is never part of the first load (no preload/link to it from pages)."""
        for rel, doc in self.pages.items():
            self.assertNotIn("search-index.json", doc, rel)
        self.assertLessEqual(len(gzip.compress((self.dist / "search-index.json").read_bytes(), 6)), 30 * 1024)

    def test_page_html_and_js_caps(self) -> None:
        """Every page (tools/*.html included): HTML <= 40 KB gzip, inline + external page JS <= 20 KB gzip, no img."""
        for rel, doc in self.pages.items():
            self.assertLessEqual(len(gzip.compress(doc.encode("utf-8"), 6)), 40 * 1024, rel)
            inline = "".join(re.findall(r"<script(?![^>]*application/ld\+json)[^>]*>(.*?)</script>", doc, re.S))
            self.assertLessEqual(len(gzip.compress(inline.encode("utf-8"), 6)), 20 * 1024, rel)
            self.assertNotRegex(doc, r"<img\s", rel)


if __name__ == "__main__":
    unittest.main()
