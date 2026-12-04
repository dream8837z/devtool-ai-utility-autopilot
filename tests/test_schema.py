"""R-14 / D-14: JSON-LD types, BreadcrumbList, no FAQPage, brand names without repo words."""
from __future__ import annotations

import json
import re
import unittest

from _support import default_build, html_files


def graph(t: str) -> list[dict]:
    out = []
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
        out += json.loads(block).get("@graph", [])
    return out


class TestSchema(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist, _ = default_build()
        cls.files = html_files(cls.dist)

    def types(self, rel: str) -> list[str]:
        return [g["@type"] for g in graph(self.files[rel])]

    def test_types(self) -> None:
        self.assertEqual(self.types("index.html"), ["WebSite"])
        self.assertEqual(self.types("tools/cron-expression-builder.html"), ["WebApplication", "BreadcrumbList"])
        self.assertEqual(self.types("cron/cron-every-15-minutes.html"), ["TechArticle", "BreadcrumbList"])
        self.assertEqual(self.types("validate/index.html"), ["CollectionPage", "BreadcrumbList"])
        self.assertEqual(self.types("http/index.html"), ["CollectionPage", "BreadcrumbList"])

    def test_webapplication_fields(self) -> None:
        app = graph(self.files["tools/json-formatter-validator.html"])[0]
        for k in ("name", "applicationCategory", "operatingSystem", "offers", "publisher", "dateModified"):
            self.assertIn(k, app)
        self.assertEqual(app["offers"]["price"], "0")
        self.assertEqual(app["publisher"]["@id"], "https://dream8837z.github.io/#org")
        self.assertRegex(app["dateModified"], r"^\d{4}-\d{2}-\d{2}$")

    def test_breadcrumb_starts_at_site_home(self) -> None:
        bc = graph(self.files["regex/regex-uuid-v4.html"])[1]
        first = bc["itemListElement"][0]
        self.assertEqual(first["name"], "ToolForge")
        self.assertEqual(first["item"], "https://dream8837z.github.io/devtool-ai-utility-autopilot/")

    def test_no_faq_and_clean_names(self) -> None:
        bad = re.compile(r"pseo|autopilot|microsaas|devtool", re.I)
        for rel, t in self.files.items():
            self.assertNotIn("FAQPage", t, rel)
            site = re.search(r'<meta property="og:site_name" content="([^"]+)"', t).group(1)
            title = re.search(r'<meta property="og:title" content="([^"]+)"', t).group(1)
            self.assertEqual(site, "ToolForge")
            self.assertIsNone(bad.search(title), rel)
            for g in graph(t):
                if g["@type"] == "BreadcrumbList":
                    for it in g["itemListElement"]:
                        self.assertIsNone(bad.search(it["name"]), rel)


if __name__ == "__main__":
    unittest.main()
