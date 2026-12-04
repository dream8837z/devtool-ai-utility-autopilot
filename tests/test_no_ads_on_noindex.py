"""R-07: noindex pages carry no ad code; R-08/R-09: a manual unit only with ADSENSE_SLOT_TOOL."""
from __future__ import annotations

import unittest

from _support import build, default_build, html_files


class TestNoAdsOnNoindex(unittest.TestCase):
    def test_default(self) -> None:
        dist, _ = default_build()
        files = html_files(dist)
        noindex = [r for r, t in files.items() if 'content="noindex' in t]
        self.assertGreater(len(noindex), 0)
        for r in noindex:
            self.assertNotIn("adsbygoogle", files[r], r)
            self.assertNotIn("googlesyndication", files[r], r)
        # without a unit id there is no manual slot anywhere
        self.assertFalse(any('class="ad-slot"' in t for t in files.values()))

    def test_unit_only_on_index_pages(self) -> None:
        dist, _ = build(ADSENSE_SLOT_TOOL="1234567890")
        files = html_files(dist)
        tool = files["tools/json-formatter-validator.html"]
        self.assertEqual(tool.count('class="ad-slot"'), 1)
        self.assertEqual(tool.count('class="adsbygoogle"'), 1)
        for r, t in files.items():
            if 'content="noindex' in t:
                self.assertNotIn("adsbygoogle", t, r)


if __name__ == "__main__":
    unittest.main()
