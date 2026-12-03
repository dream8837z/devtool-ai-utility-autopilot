"""R-01: 5-gram J >= 0.8 -> canonical only; 0.6 <= J < 0.8 -> noindex,follow only (self canonical); J < 0.6 -> index.
Never noindex plus another URL's canonical on one page."""
from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from _policy_fixtures import family_pages, recipe
from _support import default_build, html_files, make_cfg
from toolforge_engine.index_policy import J_CANONICAL, J_NOINDEX, apply_policy, content_text, grams, jaccard
from toolforge_engine.templates import canonical, render_page

GSC_EMPTY: dict = {}   # a CSV with no rows: J noindex applies, nothing is exempt


def j(a, b) -> float:
    return jaccard(grams(content_text(a.body)), grams(content_text(b.body)))


class TestIndexRules(unittest.TestCase):
    def test_fixture_bands(self) -> None:
        f = family_pages()
        self.assertGreaterEqual(j(f["near"], f["rep"]), J_CANONICAL)
        self.assertTrue(J_NOINDEX <= j(f["mid"], f["rep"]) < J_CANONICAL)
        self.assertLess(j(f["far"], f["rep"]), J_NOINDEX)

    def test_bands_with_csv(self) -> None:
        f = family_pages()
        res = apply_policy(list(f.values()), GSC_EMPTY)
        self.assertTrue(f["rep"].index)
        self.assertIsNone(f["rep"].canonical_rel)
        # >= 0.8: canonical to the representative, not noindex-listed
        self.assertEqual(f["near"].canonical_rel, "cron/rep.html")
        # 0.6-0.8: noindex with self canonical
        for k in ("mid", "mid2"):
            self.assertFalse(f[k].index)
            self.assertIsNone(f[k].canonical_rel)
        self.assertTrue(f["far"].index)
        self.assertEqual(res["canonical_other"], 1)
        self.assertEqual(res["j_noindex"], 2)

    def test_render_never_noindex_with_foreign_canonical(self) -> None:
        f = family_pages()
        pages = list(f.values())
        apply_policy(pages, GSC_EMPTY)
        with tempfile.TemporaryDirectory() as td:
            cfg = make_cfg(Path(td) / "dist")
            for p in pages:
                doc = render_page(cfg, p)
                robots = re.search(r'<meta name="robots" content="([^"]+)"', doc).group(1)
                canon = re.search(r'<link rel="canonical" href="([^"]+)"', doc).group(1)
                self.assertFalse("noindex" in robots and canon != canonical(cfg, p.rel), p.rel)
                if p.canonical_rel:
                    self.assertEqual(robots, "index, follow")
                    self.assertEqual(canon, canonical(cfg, "cron/rep.html"))
                if not p.index:   # R-07: noindex and canonicalised pages carry no ad code
                    self.assertNotIn("googlesyndication", doc, p.rel)

    def test_short_pages_stay_noindex(self) -> None:
        short = recipe("short", 40)
        short.body = "<p>" + " ".join(f"w{i}" for i in range(120)) + "</p>"
        apply_policy([recipe("rep"), short])
        self.assertFalse(short.index)
        self.assertIsNone(short.canonical_rel)

    def test_other_family_is_independent(self) -> None:
        a, b = recipe("rep"), recipe("near", 380, family="regex")
        apply_policy([a, b], GSC_EMPTY)
        self.assertTrue(a.index and b.index)

    def test_built_site_has_no_noindex_with_foreign_canonical(self) -> None:
        dist, _ = default_build()
        for rel, t in html_files(dist).items():
            robots = re.search(r'<meta name="robots" content="([^"]+)"', t).group(1)
            canon = re.search(r'<link rel="canonical" href="([^"]+)"', t).group(1)
            path = rel[: -len("index.html")] if rel.endswith("index.html") else rel
            if "noindex" in robots:
                self.assertTrue(canon.endswith("/devtool-ai-utility-autopilot/" + path), rel)


if __name__ == "__main__":
    unittest.main()
