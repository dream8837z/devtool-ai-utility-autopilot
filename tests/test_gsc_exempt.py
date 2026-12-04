"""R-02: GSC 90-day CSV exemption. Fixtures: a 12-click variant stays indexed, a URL outside the site prefix fails
the seo audit, and with no CSV J gives noindex 0 (R-01 canonical only)."""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from _policy_fixtures import family_pages
from _support import make_cfg
from toolforge_engine.index_policy import GscPrefixError, apply_policy, load_gsc
from toolforge_engine.pipeline import run_pipeline
from toolforge_engine.templates import canonical

FIX = Path(__file__).resolve().parent / "fixtures" / "gsc"
SITE = "https://dream8837z.github.io/devtool-ai-utility-autopilot"


def url_of(p) -> str:
    return f"{SITE}/{p.rel}"


class TestGscExempt(unittest.TestCase):
    def test_clicks_12_variant_kept(self) -> None:
        gsc = load_gsc(FIX / "gsc_pages_devtool.csv", SITE)
        self.assertEqual(gsc[f"{SITE}/cron/mid.html"], (12, 140))
        f = family_pages()
        res = apply_policy(list(f.values()), gsc, url_of=url_of)
        self.assertTrue(f["mid"].index)              # 12 clicks >= 10: exempt from noindex
        self.assertIsNone(f["mid"].canonical_rel)
        self.assertFalse(f["mid2"].index)            # 3 clicks, 80 impressions: J 0.6-0.8 noindex
        self.assertIsNone(f["mid2"].canonical_rel)
        self.assertEqual(f["near"].canonical_rel, "cron/rep.html")
        self.assertEqual(res["j_noindex"], 1)

    def test_representative_is_most_clicked(self) -> None:
        f = family_pages()
        gsc = {url_of(f["near"]): (50, 400), url_of(f["rep"]): (5, 100)}
        apply_policy(list(f.values()), gsc, url_of=url_of)
        self.assertTrue(f["near"].index)
        self.assertEqual(f["rep"].canonical_rel, "cron/near.html")

    def test_prefix_mismatch_fails(self) -> None:
        with self.assertRaises(GscPrefixError):
            load_gsc(FIX / "gsc_pages_devtool_foreign.csv", SITE)
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "data").mkdir()
            shutil.copy(FIX / "gsc_pages_devtool_foreign.csv", Path(td) / "data" / "gsc_pages_devtool.csv")
            with self.assertRaises(SystemExit) as cm:
                run_pipeline(make_cfg(Path(td) / "dist"))
            self.assertEqual(cm.exception.code, 1)

    def test_no_csv_gives_no_j_noindex(self) -> None:
        self.assertIsNone(load_gsc(FIX / "missing.csv", SITE))
        f = family_pages()
        res = apply_policy(list(f.values()), None, url_of=url_of)
        self.assertEqual(res["j_noindex"], 0)
        self.assertEqual(res["gsc_csv"], 0)
        for k in ("rep", "mid", "mid2", "far"):
            self.assertTrue(f[k].index, k)
        self.assertEqual(f["near"].canonical_rel, "cron/rep.html")   # R-01 canonical still applies
        self.assertEqual(res["noindex"], 0)

    def test_pipeline_with_csv_passes_audit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "data").mkdir()
            cfg = make_cfg(Path(td) / "dist")
            row = f"{canonical(cfg, 'tools/json-formatter-validator.html')},25,700,3.5%,5.0\n"
            (Path(td) / "data" / "gsc_pages_devtool.csv").write_text("Top pages,Clicks,Impressions,CTR,Position\n" + row)
            res = run_pipeline(cfg)
            self.assertEqual(res["audit"]["status"], "PASS")
            self.assertEqual(res["policy"]["gsc_csv"], 1)


if __name__ == "__main__":
    unittest.main()
