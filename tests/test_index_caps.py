"""R-03 / L-17 / D-05: index caps, 300-word rule, sitemap = index pages, subnav, click depth (L-16)."""
from __future__ import annotations

import re
import unittest
from collections import deque

from _support import default_build, html_files
from toolforge_engine.index_policy import MAX_INDEX, MIN_WORDS, content_words

BP = "/devtool-ai-utility-autopilot"


def robots(t: str) -> str:
    return re.search(r'<meta name="robots" content="([^"]+)"', t).group(1)


def canon_is_self(rel: str, t: str) -> bool:
    href = re.search(r'<link rel="canonical" href="([^"]+)"', t).group(1)
    path = rel[: -len("index.html")] if rel.endswith("index.html") else rel
    return href == f"https://dream8837z.github.io{BP}/{path}"


class TestIndexCaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist, cls.res = default_build()
        cls.files = html_files(cls.dist)
        # listed = indexable and self-canonical (R-01 canonicalised variants are not listed)
        cls.index = {r for r, t in cls.files.items() if "noindex" not in robots(t) and canon_is_self(r, t)}

    def test_cap(self) -> None:
        self.assertLessEqual(len(self.index), MAX_INDEX)
        self.assertGreaterEqual(len(self.index), 20)

    def test_short_recipes_are_noindex(self) -> None:
        for rel, t in self.files.items():
            if rel.split("/")[0] in ("cron", "regex", "prompts", "http") and not rel.endswith("index.html"):
                main = t.split('<main id="main" class="wrap">')[1].split("</main>")[0]
                if content_words(main) < MIN_WORDS - 40:   # chrome (breadcrumb, try-next) adds a few words
                    self.assertIn("noindex, follow", robots(t), rel)

    def test_sitemap_is_index_only(self) -> None:
        sm = (self.dist / "sitemap.xml").read_text(encoding="utf-8")
        locs = set(re.findall(r"<loc>https://dream8837z\.github\.io/devtool-ai-utility-autopilot/([^<]*)</loc>", sm))
        want = {r[: -len("index.html")] if r.endswith("index.html") else r for r in self.index}
        self.assertEqual(locs, want)

    def test_subnav_links(self) -> None:
        for rel, t in self.files.items():
            nav = re.search(r'<nav class="ygg-subnav"[^>]*>(.*?)</nav>', t, re.S).group(1)
            hrefs = re.findall(r'href="([^"]+)"', nav)
            self.assertEqual(hrefs, [f"{BP}/{s}/" for s in ("validate", "encode", "generate", "seo", "reference")], rel)
            self.assertNotIn("#", "".join(hrefs))
        hub = self.files["validate/index.html"]
        self.assertIn(f'href="{BP}/validate/" aria-current="page"', hub)
        self.assertIn(f'href="{BP}/validate/" aria-current="true"', self.files["tools/json-formatter-validator.html"])

    def test_click_depth_and_inbound(self) -> None:
        def links(rel: str) -> set[str]:
            out = set()
            for h in re.findall(r'href="([^"#?]+)', re.sub(r"<script\b.*?</script>", "", self.files[rel], flags=re.S)):
                if h.startswith(BP + "/"):
                    p = h[len(BP) + 1:]
                    p = p + "index.html" if p == "" or p.endswith("/") else p
                    if p in self.files:
                        out.add(p)
            return out
        depth = {"index.html": 0}
        q = deque(["index.html"])
        inbound: dict[str, set] = {}
        for rel in self.files:
            for t in links(rel):
                inbound.setdefault(t, set()).add(rel)
        while q:
            cur = q.popleft()
            for t in links(cur):
                if t not in depth:
                    depth[t] = depth[cur] + 1
                    q.append(t)
        for rel in self.index:
            self.assertLessEqual(depth.get(rel, 99), 2, rel)
            if rel != "index.html":
                self.assertGreaterEqual(len(inbound.get(rel, ())), 3, rel)


if __name__ == "__main__":
    unittest.main()
