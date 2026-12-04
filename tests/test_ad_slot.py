"""R-08: ad placement = plan 3.3 `.ad-slot`; no slot-less <ins>, no dashed placeholder box; at 390px a 100px
bottom anchor stub never covers inputs, the result button or any focused control.

Static checks run on every build. The browser checks need node playwright (skipped otherwise); the anchor
itself is AdSense-controlled, so per plan 10 it is replaced by a `[data-ygg-stub="anchor"]` 100px fixed box.
"""
from __future__ import annotations

import atexit
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from _support import default_build, html_files, make_cfg, node_playwright_ok, run_node, serve

from toolforge_engine.pipeline import run_pipeline

BP = "/devtool-ai-utility-autopilot"
INS = re.compile(r"<ins\b[^>]*>", re.S)
SLOT_ENV = {"ADSENSE_SLOT_TOOL": "1234567890"}
AFF = (("Compare hosting plans", "https://partner.example.invalid/hosting"),)
_CACHE: dict = {}


def slot_build() -> Path:
    """Build with a manual unit id and one affiliate link (so `.aff-box` and `.ad-slot` both render)."""
    if "dist" not in _CACHE:
        tmp = Path(tempfile.mkdtemp(prefix="tf-adslot-"))
        atexit.register(shutil.rmtree, tmp, True)
        old = {k: os.environ.get(k) for k in SLOT_ENV}
        os.environ.update(SLOT_ENV)
        try:
            run_pipeline(make_cfg(tmp / "dist", affiliate_us=AFF))
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        _CACHE["dist"] = tmp / "dist"
    return _CACHE["dist"]


def css_text(dist: Path) -> str:
    return "".join(p.read_text(encoding="utf-8") for p in (dist / "assets").glob("*.css"))


class TestAdSlotStatic(unittest.TestCase):
    def test_default_build_has_no_ins_and_no_dashed_box(self) -> None:
        dist, _ = default_build()
        for rel, t in html_files(dist).items():
            self.assertNotIn("<ins", t, rel)                  # no unit id -> no ad markup at all
            self.assertNotIn('class="ad-slot"', t, rel)
            self.assertNotIn("ad-slot-placeholder", t, rel)
            self.assertNotRegex(t, r"border[^;\"]*dashed", rel)
        self.assertNotIn("dashed", css_text(dist))

    def test_every_ins_has_a_slot(self) -> None:
        dist = slot_build()
        seen = 0
        for rel, t in html_files(dist).items():
            for tag in INS.findall(t):
                seen += 1
                self.assertRegex(tag, r'data-ad-slot="\d+"', rel)
                self.assertIn('data-ad-client="ca-pub-', tag, rel)
                self.assertIn('class="adsbygoogle"', tag, rel)
            # an <ins> only ever sits inside the single .ad-slot
            self.assertLessEqual(t.count('class="ad-slot"'), 1, rel)
            self.assertEqual(t.count("<ins"), t.count('class="ad-slot"'), rel)
        self.assertGreater(seen, 0)
        self.assertNotIn("dashed", css_text(dist))

    def test_slot_below_result_and_aff_box(self) -> None:
        t = html_files(slot_build())["tools/json-formatter-validator.html"]
        self.assertEqual(t.count('class="ad-slot"'), 1)
        slot = t.index('class="ad-slot"')
        self.assertLess(t.index("data-tool="), slot)                   # below the tool and its result
        self.assertLess(t.index('class="aff-box"'), slot)
        self.assertLess(slot, t.index('class="ygg-footer"'))
        block = t[slot:t.index("</main>")]
        self.assertIn('<p class="ad-label">Advertisement</p>', block)
        self.assertIn('class="related"', block)                         # unfilled fallback, same height
        self.assertIn('data-ad-status="pending"', block)

    def test_anchor_reserve_only_with_ad_script(self) -> None:
        for rel, t in html_files(slot_build()).items():
            has_script = "adsbygoogle.js" in t
            self.assertEqual('data-anchor-ad="reserve"' in t, has_script, rel)
            if 'content="noindex' in t:
                self.assertFalse(has_script, rel)


PAGES = ["index.html", "tools/json-formatter-validator.html", "tools/cron-expression-builder.html",
         "tools/regex-tester-cheatsheet.html", "tools/uuid-password-generator.html", "validate/"]

ANCHOR_JS = r"""
const out = {};
const stub = () => page.evaluate(() => { const d = document.createElement('div'); d.setAttribute('data-ygg-stub', 'anchor');
  d.style.cssText = 'position:fixed;left:0;right:0;bottom:0;height:100px;z-index:2147483647;background:#888';
  document.body.appendChild(d); });
for (const p of cfg.pages) {
  await page.goto(cfg.base + cfg.bp + '/' + p, {waitUntil: 'load'});
  await stub();
  const n = await page.evaluate(() => {
    const sel = 'a[href],button,input,select,textarea,summary,[tabindex]:not([tabindex="-1"])';
    const els = [...document.querySelectorAll(sel)].filter(e => !e.closest('[data-ygg-stub],[hidden]'));
    els.forEach((e, i) => e.setAttribute('data-ygg-i', i));
    return els.length;
  });
  const covered = [];
  let checked = 0;
  for (let i = 0; i < n; i++) {
    const r = await page.evaluate(async (i) => {
      const e = document.querySelector('[data-ygg-i="' + i + '"]');
      const cs = getComputedStyle(e), b0 = e.getBoundingClientRect();
      if (cs.visibility === 'hidden' || cs.display === 'none' || b0.width < 1 || b0.height < 1) return null;
      e.focus({ preventScroll: false });
      if (document.activeElement !== e) return null;
      await new Promise(res => requestAnimationFrame(() => requestAnimationFrame(res)));
      const b = e.getBoundingClientRect(), top = innerHeight - 100;
      // a control taller than the free area only needs its top edge above the anchor
      const ok = b.height > top - 56 ? b.top < top : b.bottom <= top + 0.5;
      return { ok, tag: e.tagName.toLowerCase(), cls: (e.className || '').toString().slice(0, 40),
               text: (e.textContent || e.id || '').trim().slice(0, 30), bottom: Math.round(b.bottom) };
    }, i);
    if (!r) continue;
    checked++;
    if (!r.ok) covered.push(r);
  }
  // after a calculation the result button and output stay usable above the anchor
  const prim = await page.evaluate(() => { const b = document.querySelector('main .btn-primary'); if (!b) return null;
    b.focus(); return true; });
  if (prim) {
    await page.keyboard.press('Enter').catch(() => {});
    await page.evaluate(() => new Promise(res => requestAnimationFrame(() => requestAnimationFrame(res))));
    const pb = await page.evaluate(() => { const b = document.querySelector('main .btn-primary');
      b.focus(); return new Promise(res => requestAnimationFrame(() => requestAnimationFrame(() =>
        res(Math.round(b.getBoundingClientRect().bottom))))); });
    if (pb > 844 - 100) covered.push({ tag: 'result-button', bottom: pb });
  }
  // the page end (footer's last link) can scroll clear of the anchor
  const end = await page.evaluate(() => { window.scrollTo(0, document.documentElement.scrollHeight);
    const links = [...document.querySelectorAll('.ygg-footer a')]; const last = links[links.length - 1];
    return { bottom: Math.round(last.getBoundingClientRect().bottom),
             pad: getComputedStyle(document.body).paddingBottom, reserve: document.body.getAttribute('data-anchor-ad') }; });
  out[p] = { checked, covered, end };
}
return out;
"""

SLOT_JS = r"""
const res = {};
await page.goto(cfg.base + cfg.bp + '/tools/json-formatter-validator.html', {waitUntil: 'load'});
const read = () => page.evaluate(() => {
  const s = document.querySelector('.ad-slot'), cs = getComputedStyle(s), lab = s.querySelector('.ad-label'),
        rel = s.querySelector('.related'), aff = document.querySelector('.aff-box'), tool = document.querySelector('[data-tool]');
  const lc = getComputedStyle(lab);
  return { minH: cs.minHeight, h: Math.round(s.getBoundingClientRect().height), mt: parseFloat(cs.marginTop),
    bt: parseFloat(cs.borderTopWidth), bts: cs.borderTopStyle, bg: cs.backgroundColor, bodyBg: getComputedStyle(document.body).backgroundColor,
    bl: cs.borderLeftStyle, br: cs.borderRightStyle, bb: cs.borderBottomStyle,
    labDisp: lc.display, labFs: lc.fontSize, relVis: getComputedStyle(rel).visibility, status: s.getAttribute('data-ad-status'),
    gapAff: Math.round(s.getBoundingClientRect().top - aff.getBoundingClientRect().bottom),
    gapTool: Math.round(s.getBoundingClientRect().top - tool.getBoundingClientRect().bottom) };
});
res.unfilled = await read();
await page.evaluate(() => document.querySelector('.ad-slot ins.adsbygoogle').setAttribute('data-ad-status', 'filled'));
await page.evaluate(() => new Promise(r => setTimeout(r, 50)));
res.filled = await read();
return res;
"""


@unittest.skipUnless(node_playwright_ok(), "node playwright unavailable")
class TestAdSlotBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dist = slot_build()
        cls.base = serve(cls.dist)

    def test_slot_spec_390(self) -> None:
        r = run_node(SLOT_JS, {"base": self.base, "bp": BP})
        u, f = r["unfilled"], r["filled"]
        self.assertEqual(u["minH"], "280px")
        self.assertGreaterEqual(u["h"], 280)
        self.assertGreaterEqual(u["mt"], 24)                       # >= 24px from the result
        self.assertGreaterEqual(u["bt"], 1)                        # + divider
        self.assertEqual(u["bts"], "solid")
        self.assertEqual((u["bl"], u["br"], u["bb"]), ("none", "none", "none"))   # no box border
        self.assertEqual(u["bg"], u["bodyBg"])                     # --bg background
        self.assertGreaterEqual(u["gapAff"], 24)                   # .aff-box spacing
        self.assertGreaterEqual(u["gapTool"], 24)
        self.assertEqual(u["labDisp"], "none")                     # unfilled: label hidden, related visible
        self.assertEqual(u["relVis"], "visible")
        self.assertEqual(f["status"], "filled")                    # app.js mirrors the unit status
        self.assertNotEqual(f["labDisp"], "none")
        self.assertEqual(f["labFs"], "13px")
        self.assertEqual(f["relVis"], "hidden")

    def test_slot_min_height_1280(self) -> None:
        r = run_node(SLOT_JS, {"base": self.base, "bp": BP}, width=1280)
        self.assertEqual(r["unfilled"]["minH"], "250px")

    def test_anchor_stub_covers_nothing_390(self) -> None:
        r = run_node(ANCHOR_JS, {"base": self.base, "bp": BP, "pages": PAGES})
        for p in PAGES:
            got = r[p]
            self.assertGreater(got["checked"], 5, p)
            self.assertEqual(got["covered"], [], p)
            self.assertEqual(got["end"]["reserve"], "reserve", p)
            self.assertEqual(got["end"]["pad"], "100px", p)
            self.assertLessEqual(got["end"]["bottom"], 844 - 100, p)

    def test_no_reserve_at_768(self) -> None:
        out = run_node("await page.goto(cfg.base + cfg.bp + '/index.html', {waitUntil: 'load'});"
                       "const pb = await page.evaluate(() => getComputedStyle(document.body).paddingBottom);"
                       "return pb === '0px' ? 'ok' : pb;",
                       {"base": self.base, "bp": BP}, width=768)
        self.assertEqual(out, "ok")


if __name__ == "__main__":
    unittest.main()
