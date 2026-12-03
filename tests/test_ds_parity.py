"""V11 / plan 3.6: computed styles of shared selectors match the WS-1 reference gallery (devtool accent)."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from _support import default_build, node_playwright_ok, run_node, serve

REF = Path(__file__).resolve().parent / "fixtures" / "reference_styles.json"
PROPS = ("padding", "font-size", "font-weight", "border-radius", "height", "background-color", "color")
BP = "/devtool-ai-utility-autopilot"
PAGES = {
    ".ygg-header": "tools/cron-expression-builder.html",
    ".ygg-nav a": "tools/cron-expression-builder.html",
    ".ygg-subnav a": "tools/cron-expression-builder.html",
    ".ygg-breadcrumb": "tools/cron-expression-builder.html",
    ".chip": "tools/cron-expression-builder.html",
    ".field input": "tools/cron-expression-builder.html",
    ".field .hint": "tools/cron-expression-builder.html",
    ".btn-primary": "tools/cron-expression-builder.html",
    ".btn-secondary": "tools/cron-expression-builder.html",
    ".ygg-footer": "tools/cron-expression-builder.html",
    ".card": "validate/",
    ".card__title": "validate/",
    ".card__desc": "validate/",
    ".tag": "validate/",
}
# content-dependent heights; the reference measures the first nav/subnav link, which is the current one
SKIP = {(".ygg-breadcrumb", "height"), (".ygg-footer", "height"), (".card__title", "height"), (".card__desc", "height"),
        (".field .hint", "height"), (".ygg-header", "padding"), (".tag", "height"),
        (".card", "padding"),  # reference card is a --service/--featured variant (24/20); --tool is 16
        (".ygg-nav a", "color"), (".ygg-subnav a", "color")}


@unittest.skipUnless(node_playwright_ok() and REF.exists(), "node playwright or reference styles missing")
class TestDsParity(unittest.TestCase):
    def test_parity(self) -> None:
        dist, _ = default_build()
        base = serve(dist)
        ref = json.loads(REF.read_text(encoding="utf-8"))["devtool"]
        pages = sorted(set(PAGES.values()))
        out = run_node(
            """const res = {};
            for (const [p, sels] of cfg.pages) {
              await page.goto(cfg.base + cfg.bp + '/' + p, {waitUntil: 'load'});
              for (const s of sels) res[s] = await page.evaluate(([s, props]) => { const e = document.querySelector(s); if (!e) return null;
                const cs = getComputedStyle(e); const o = {}; for (const k of props) o[k] = cs.getPropertyValue(k); return o; }, [s, cfg.props]);
            }
            return res;""",
            {"base": base, "bp": BP, "props": list(PROPS), "pages": [[p, [s for s, q in PAGES.items() if q == p]] for p in pages]},
        )
        diffs = []
        for sel in PAGES:
            got = out.get(sel)
            self.assertIsNotNone(got, sel)
            for prop in PROPS:
                if (sel, prop) in SKIP or prop not in ref.get(sel, {}):
                    continue
                if got[prop] != ref[sel][prop]:
                    diffs.append(f"{sel} {prop}: {got[prop]} != {ref[sel][prop]}")
        self.assertEqual(diffs, [])


if __name__ == "__main__":
    unittest.main()
