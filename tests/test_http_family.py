"""D-05 (P2): HTTP status pages carry per-code causes, fixes by server, client handling, and a facts table,
reach the 300-word rule, stay unique within the family (R-01 J < 0.6), and are indexed within the L-17 cap."""
from __future__ import annotations

import itertools
import re
import unittest

from _support import default_build, html_files
from toolforge_engine.http_details import HTTP_DETAILS, HTTP_EXAMPLES, HTTP_EXTRA_CAUSE
from toolforge_engine.index_policy import J_NOINDEX, MAX_INDEX, MIN_WORDS, content_text, content_words, grams, jaccard
from toolforge_engine.recipes_db import HTTP_CODES


class TestHttpFamily(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist, _ = default_build()
        cls.pages = {rel: t for rel, t in html_files(cls.dist).items() if rel.startswith("http/http-")}

    def test_every_code_has_details(self) -> None:
        codes = {c["code"] for c in HTTP_CODES}
        for table in (HTTP_DETAILS, HTTP_EXAMPLES, HTTP_EXTRA_CAUSE):
            self.assertEqual(set(table), codes)
        for code, d in HTTP_DETAILS.items():
            self.assertGreaterEqual(len(d["causes"]), 3, code)
            self.assertGreaterEqual(len(d["fixes"]), 4, code)

    def test_sections_words_and_index(self) -> None:
        self.assertEqual(len(self.pages), len(HTTP_CODES))
        for rel, t in self.pages.items():
            body = re.search(r"<main[^>]*>(.*?)</main>", t, re.S).group(1)
            for hid in ("why-t", "srv-t", "cli-t"):
                self.assertIn(f'id="{hid}"', body, rel)
            self.assertIn("<table>", body, rel)
            self.assertGreaterEqual(content_words(body), MIN_WORDS, rel)
            self.assertIn('content="index, follow"', t, rel)
            self.assertNotRegex(t, "—", rel)  # L-10: no em dash in this family

    def test_unique_within_family(self) -> None:
        g = {rel: grams(content_text(re.search(r"<main[^>]*>(.*?)</main>", t, re.S).group(1))) for rel, t in self.pages.items()}
        worst = max(jaccard(g[a], g[b]) for a, b in itertools.combinations(g, 2))
        self.assertLess(worst, J_NOINDEX)

    def test_total_index_cap(self) -> None:
        locs = re.findall(r"<loc>", (self.dist / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertLessEqual(len(locs), MAX_INDEX)


if __name__ == "__main__":
    unittest.main()
