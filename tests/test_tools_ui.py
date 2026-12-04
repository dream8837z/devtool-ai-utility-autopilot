"""D-07/D-08 Playwright checks: cron translation and next runs, Markdown preview escaping, prompt estimate,
copy toast instead of alert, no console errors on any tool page."""
from __future__ import annotations

import unittest

from _support import default_build, node_playwright_ok, run_node, serve
from toolforge_engine.catalog import TOOLS
from toolforge_engine.cron_text import describe
from toolforge_engine.recipes_db import CRON_RECIPES

BP = "/devtool-ai-utility-autopilot"


@unittest.skipUnless(node_playwright_ok(), "node playwright missing")
class TestToolsUi(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        dist, _ = default_build()
        cls.base = serve(dist)

    def test_cron_every_15(self) -> None:
        out = run_node("""
          await page.goto(cfg.base + cfg.bp + '/tools/cron-expression-builder.html');
          await page.fill('#cIn', '*/15 * * * *');
          const say = await page.textContent('#cSay');
          const rows = await page.$$eval('#cNext tr', r => r.map(x => x.cells[0].textContent));
          await page.fill('#cIn', '0 9 * *');
          await page.press('#cIn', 'Enter');
          const err = await page.textContent('#cErr');
          const inv = await page.getAttribute('#cIn', 'aria-invalid');
          await page.fill('#cIn', '0 9 * * 1-5');
          const inv2 = await page.getAttribute('#cIn', 'aria-invalid');
          const js = await page.evaluate(list => list.map(e => window.tfCronSay(e)), cfg.exprs);
          return {say, rows, err, inv, inv2, js};""", {"base": self.base, "bp": BP, "exprs": [r["expr"] for r in CRON_RECIPES]})
        self.assertIn("Every 15 minutes", out["say"])
        self.assertEqual(len(out["rows"]), 5)
        for r in out["rows"]:
            self.assertIn(r[14:16], ("00", "15", "30", "45"))
        self.assertEqual(out["err"], "Enter a valid cron expression with 5 fields.")
        self.assertEqual(out["inv"], "true")
        self.assertIsNone(out["inv2"])
        self.assertEqual(out["js"], [describe(r["expr"]) for r in CRON_RECIPES])

    def test_markdown_escapes_html(self) -> None:
        out = run_node("""
          await page.goto(cfg.base + cfg.bp + '/tools/markdown-html-converter.html');
          await page.fill('#mdIn', '# Hi\\n\\n<img src=x onerror=alert(1)> **b**');
          return {html: await page.textContent('#mdOut'), imgs: await page.$$eval('#mdPrev img', x => x.length)};""",
                       {"base": self.base, "bp": BP})
        self.assertIn("<h1>Hi</h1>", out["html"])
        self.assertIn("&lt;img", out["html"])
        self.assertIn("<strong>b</strong>", out["html"])
        self.assertEqual(out["imgs"], 0)

    def test_prompt_estimate_and_toast(self) -> None:
        out = run_node("""
          await page.goto(cfg.base + cfg.bp + '/tools/ai-prompt-optimizer.html');
          let dialogs = 0; page.on('dialog', d => { dialogs++; d.dismiss(); });
          const tok = await page.textContent('#pTok');
          await page.context().grantPermissions(['clipboard-read', 'clipboard-write'], {origin: cfg.base});
          await page.click('[data-copy="pOut"]');
          await page.waitForSelector('#toast:not([hidden])');
          return {tok, toast: await page.textContent('#toast'), role: await page.getAttribute('#toast', 'role'), dialogs};""",
                       {"base": self.base, "bp": BP})
        self.assertRegex(out["tok"], r"^About \d+ tokens \(estimate")
        self.assertEqual(out["toast"], "Copied.")
        self.assertEqual(out["role"], "status")
        self.assertEqual(out["dialogs"], 0)

    def test_no_console_errors(self) -> None:
        out = run_node("""
          const errs = [];
          page.on('pageerror', e => errs.push(String(e)));
          page.on('console', m => { if (m.type() === 'error' && !/ERR_FAILED|blocked/.test(m.text())) errs.push(m.text()); });
          for (const p of cfg.paths) { await page.goto(cfg.base + p, {waitUntil: 'load'}); await page.waitForTimeout(100); }
          return errs;""", {"base": self.base, "paths": [f"{BP}/tools/{t['slug']}.html" for t in TOOLS] + [f"{BP}/"]})
        self.assertEqual(out, [])


if __name__ == "__main__":
    unittest.main()
