"""R-12 / D-02 / D-03: English site CTA policy.

- coupang 0 (links, partner ID, Korean promo copy) in every built file
- affiliate links only from AFFILIATE_US_<KEY>_URL + _LABEL, with the English
  disclosure rendered above the links
- no unsigned Chrome-extension ZIP CTA; the only ZIP link is the free recipes ZIP
"""
from __future__ import annotations

import dataclasses
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from toolforge_engine.config import ToolForgeConfig, parse_affiliate_us  # noqa: E402
from toolforge_engine.pipeline import run_pipeline  # noqa: E402
from toolforge_engine.templates import AFFILIATE_DISCLOSURE_EN, render_affiliate_box  # noqa: E402

FORBIDDEN = re.compile(r"coupang|coupa\.ng|쿠팡|AF9272027|골드박스|로켓배송|Chrome Extension|extension-v\d", re.I)


def _cfg(dist: Path, **kw) -> ToolForgeConfig:
    base = ToolForgeConfig(
        site_name="ToolForge",
        site_url="https://dream8837z.github.io/devtool-ai-utility-autopilot",
        host="dream8837z.github.io",
        root_portal_url="https://dream8837z.github.io/",
        kr_hub_url="https://dream8837z.github.io/pseo-revenue-autopilot/",
        wealthstack_url="https://dream8837z.github.io/passive-income-microsaas-autopilot/",
        adsense_client_id="",
        indexnow_key="testindexnowkey",
        enable_indexnow=False,
        contact_email="contact@example.invalid",
        dist_dir=dist,
    )
    return dataclasses.replace(base, **kw)


def _all_text(dist: Path) -> dict[str, str]:
    out = {}
    for f in dist.rglob("*"):
        if f.is_file() and f.suffix in {".html", ".txt", ".xml"}:
            out[f.relative_to(dist).as_posix()] = f.read_text(encoding="utf-8")
    return out


class TestDefaultBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._td = tempfile.TemporaryDirectory()
        cls.dist = Path(cls._td.name) / "dist"
        cls.res = run_pipeline(_cfg(cls.dist))
        cls.files = _all_text(cls.dist)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._td.cleanup()

    def test_audit_passes(self) -> None:
        self.assertEqual(self.res["audit"]["status"], "PASS")
        self.assertEqual(self.res["audit"]["page_count"], 104)  # 95 published URLs + 4 section hubs, reference, 4 family lists

    def test_no_coupang_anywhere(self) -> None:
        hits = [(n, m.group(0)) for n, t in self.files.items() for m in [FORBIDDEN.search(t)] if m]
        self.assertEqual(hits, [])

    def test_no_affiliate_box_without_env(self) -> None:
        for name, txt in self.files.items():
            self.assertNotIn("aff-box", txt, name)
            self.assertNotIn('rel="sponsored', txt, name)
            self.assertNotIn("nofollow sponsored", txt, name)

    def test_only_zip_link_is_free_recipes_zip(self) -> None:
        zips = set()
        for name, txt in self.files.items():
            if name.endswith(".html"):
                zips.update(h for h in re.findall(r'href="([^"]+)"', txt) if ".zip" in h.lower())
        self.assertTrue(zips)
        for href in zips:
            self.assertTrue(href.endswith("downloads/toolforge-recipes.zip"), href)
            self.assertFalse(href.startswith("http"), href)
        self.assertTrue((self.dist / "downloads" / "toolforge-recipes.zip").is_file())

    def test_download_label_states_real_size(self) -> None:
        idx = self.files["index.html"]
        m = re.search(r"Free download: 80 recipes as text files \(ZIP, (\d+)KB\)", idx)
        self.assertIsNotNone(m)
        size = (self.dist / "downloads" / "toolforge-recipes.zip").stat().st_size
        self.assertEqual(int(m.group(1)), max(1, round(size / 1024)))

    def test_regex_and_cron_pages_have_test_tables(self) -> None:
        rx = self.files["regex/regex-strong-password.html"]
        self.assertIn("Test cases", rx)
        self.assertIn("Forge#2027!", rx)
        self.assertNotIn(">Fail<", rx)
        cron = self.files["cron/cron-every-15-minutes.html"]
        self.assertIn("Schedule check", cron)
        self.assertNotIn(">Fail<", cron)


class TestAffiliateEnv(unittest.TestCase):
    def test_parse_requires_url_and_label(self) -> None:
        env = {
            "AFFILIATE_US_HOSTING_URL": "https://partner.example.net/ref?id=1",
            "AFFILIATE_US_HOSTING_LABEL": "Compare hosting plans",
            "AFFILIATE_US_NOLABEL_URL": "https://partner.example.net/x",
        }
        self.assertEqual(parse_affiliate_us(env), (("Compare hosting plans", "https://partner.example.net/ref?id=1"),))

    def test_parse_rejects_coupang_and_http(self) -> None:
        env = {
            "AFFILIATE_US_A_URL": "https://link.coupang.com/a/iSVrev2q5s",
            "AFFILIATE_US_A_LABEL": "Deals",
            "AFFILIATE_US_B_URL": "http://partner.example.net/x",
            "AFFILIATE_US_B_LABEL": "Plain http",
            "AFFILIATE_US_C_URL": "https://coupa.ng/abc",
            "AFFILIATE_US_C_LABEL": "Short link",
        }
        self.assertEqual(parse_affiliate_us(env), ())

    def test_legacy_coupang_env_is_ignored(self) -> None:
        env = {"AFFILIATE_CLOUD_URL": "https://link.coupang.com/a/x", "AFFILIATE_AI_URL": "https://link.coupang.com/a/y"}
        self.assertEqual(parse_affiliate_us(env), ())
        fields = {f.name for f in dataclasses.fields(ToolForgeConfig)}
        for gone in ("affiliate_ai_url", "affiliate_cloud_url", "coupang_partner_id", "chrome_ext_url", "gumroad_vault_url"):
            self.assertNotIn(gone, fields)

    def test_box_has_disclosure_above_links(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = _cfg(Path(td) / "dist", affiliate_us=(("Compare hosting plans", "https://partner.example.net/ref?id=1"),))
            box = render_affiliate_box(cfg)
            self.assertIn(AFFILIATE_DISCLOSURE_EN, box)
            self.assertLess(box.index(AFFILIATE_DISCLOSURE_EN), box.index("https://partner.example.net"))
            self.assertIn('rel="sponsored nofollow noopener"', box)
            self.assertEqual(box.count("<a "), 1)
            res = run_pipeline(cfg)
            self.assertEqual(res["audit"]["status"], "PASS")
            idx = (cfg.dist_dir / "index.html").read_text(encoding="utf-8")
            self.assertEqual(idx.count("aff-box"), 1)
            self.assertIsNone(FORBIDDEN.search(idx))


if __name__ == "__main__":
    unittest.main()
