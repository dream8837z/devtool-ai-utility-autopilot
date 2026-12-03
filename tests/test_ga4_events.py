"""R-13: GA4 only with GA4_MEASUREMENT_ID; calc_complete once, 600 ms after the last edit."""
from __future__ import annotations

import unittest

from _support import build, default_build, html_files, node_playwright_ok, run_node, serve

BP = "/devtool-ai-utility-autopilot"


class TestGa4(unittest.TestCase):
    def test_no_env_no_gtag(self) -> None:
        dist, _ = default_build()
        for rel, t in html_files(dist).items():
            self.assertNotIn("googletagmanager", t, rel)
            self.assertNotIn("gtag(", t, rel)

    @unittest.skipUnless(node_playwright_ok(), "node playwright missing")
    def test_calc_complete(self) -> None:
        dist, _ = build(GA4_MEASUREMENT_ID="G-TEST12345")
        t = (dist / "tools" / "regex-tester-cheatsheet.html").read_text(encoding="utf-8")
        head = t.split("</head>")[0]
        self.assertIn('async src="https://www.googletagmanager.com/gtag/js?id=G-TEST12345"', head)
        self.assertIn("'consent','default'", head)
        base = serve(dist)
        out = run_node("""
          await page.goto(cfg.base + cfg.bp + '/tools/regex-tester-cheatsheet.html');
          await page.type('#rTxt', ' more', {delay: 50});
          await page.waitForTimeout(400);
          const early = await page.evaluate(() => dataLayer.filter(a => a[0] === 'event' && a[1] === 'calc_complete').length);
          await page.waitForTimeout(500);
          await page.type('#rTxt', ' again');
          await page.waitForTimeout(800);
          const ev = await page.evaluate(() => dataLayer.filter(a => a[0] === 'event' && a[1] === 'calc_complete').map(a => a[2]));
          return {early, ev};""", {"base": base, "bp": BP})
        self.assertEqual(out["early"], 0)
        self.assertEqual(out["ev"], [{"calc_id": "regex-tester-cheatsheet", "category": "validate"}])


if __name__ == "__main__":
    unittest.main()
