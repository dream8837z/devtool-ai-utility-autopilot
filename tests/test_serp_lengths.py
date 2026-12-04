"""R-15 / L-10: EN titles '{Task} ... | ToolForge' <= 60, descriptions <= 155, unique titles, no em dash."""
from __future__ import annotations

import html
import re
import unittest

from _support import default_build, html_files


class TestSerpLengths(unittest.TestCase):
    def test_lengths(self) -> None:
        dist, _ = default_build()
        titles = set()
        for rel, t in html_files(dist).items():
            title = html.unescape(re.search(r"<title>(.*?)</title>", t).group(1))
            desc = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', t).group(1))
            self.assertTrue(title.endswith(" | ToolForge"), rel)
            self.assertLessEqual(len(title), 60, rel)
            self.assertTrue(0 < len(desc) <= 155, (rel, len(desc)))
            self.assertNotIn("—", title)
            self.assertNotIn(title, titles)
            titles.add(title)
        tools = html_files(dist)["tools/regex-tester-cheatsheet.html"]
        self.assertIn("<title>Regex tester tool | ToolForge</title>", tools)


if __name__ == "__main__":
    unittest.main()
