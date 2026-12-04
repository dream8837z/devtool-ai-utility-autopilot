"""R-07 / plan §10: the ad-removal impact record exists and states the no-data default (share 0, bulk removal)."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

DOC = Path(__file__).resolve().parents[1] / "data" / "ad_removal_impact.md"


class TestAdRemovalImpact(unittest.TestCase):
    def setUp(self) -> None:
        self.assertTrue(DOC.is_file(), "data/ad_removal_impact.md is missing")
        self.text = DOC.read_text(encoding="utf-8")

    def test_default_without_data(self) -> None:
        self.assertIn("R-07", self.text)
        self.assertIn("needs_data", self.text)
        self.assertIn("비중 0으로 기록하고 일괄 제거", self.text)
        self.assertRegex(self.text, r"20% 예외.*적용 안 함")

    def test_review_section(self) -> None:
        self.assertRegex(self.text, r"(?m)^## 재심사$")
        self.assertIn("U-4", self.text)

    def test_no_unsourced_figures(self) -> None:
        # while the data is pending, no revenue amount or measured share may appear
        self.assertIsNone(re.search(r"[$₩]\s?\d|\d[\d,]*\s?(원|USD|KRW)", self.text))
        shares = re.findall(r"\d+(?:\.\d+)?%", self.text)
        self.assertEqual(sorted(set(shares)), ["20%", "80%"])  # thresholds from the plan only


if __name__ == "__main__":
    unittest.main()
