"""L-14 / WCAG 2.5.3: a card link's accessible name contains all of its visible text (axe label-content-name-mismatch)."""
from __future__ import annotations

import re
import unittest

from _support import default_build, html_files

CARD = re.compile(r'<a class="card card--tool"[^>]*>.*?</a>', re.S)


class TestCardNames(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist, _ = default_build()
        cls.files = html_files(cls.dist)

    def test_labelledby_covers_visible_text(self) -> None:
        checked = 0
        for rel, t in self.files.items():
            for card in CARD.findall(t):
                m = re.search(r'aria-labelledby="([^"]+)"', card)
                self.assertIsNotNone(m, f"{rel}: card without aria-labelledby")
                ids = m.group(1).split()
                spans = re.findall(r'<span[^>]*\bid="([^"]+)"[^>]*>([^<]*)</span>', card)
                visible = [sid for sid, txt in spans if txt.strip()]
                self.assertEqual(ids, visible, f"{rel}: name ids {ids} != visible text ids {visible}")
                self.assertNotIn("aria-describedby", card, f"{rel}: description would be read twice")
                checked += 1
        self.assertGreater(checked, 10)


if __name__ == "__main__":
    unittest.main()
