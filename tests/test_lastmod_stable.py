"""R-16 / D-11: lastmod comes from content hashes; a rebuild with no change keeps dates and changes nothing."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from _support import make_cfg
from toolforge_engine.pipeline import run_pipeline


class TestLastmodStable(unittest.TestCase):
    def test_second_build_is_stable(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = make_cfg(Path(td) / "dist")
            first = run_pipeline(cfg)
            self.assertFalse(first["cache_hit"])
            self.assertEqual(first["indexnow"], "skipped(cache_miss)")
            hp = Path(td) / "data" / "page_hashes.json"
            data = json.loads(hp.read_text(encoding="utf-8"))
            for v in data.values():
                v["lastmod"] = "2026-01-02"
            hp.write_text(json.dumps(data), encoding="utf-8")
            sm1 = (cfg.dist_dir / "sitemap.xml").read_text(encoding="utf-8")
            second = run_pipeline(cfg)
            self.assertTrue(second["cache_hit"])
            self.assertEqual(second["changed_urls"], 0)
            self.assertEqual(second["indexnow"], "queued:0")
            self.assertEqual(json.loads((Path(td) / "data" / "indexnow_pending.json").read_text()), [])
            sm2 = (cfg.dist_dir / "sitemap.xml").read_text(encoding="utf-8")
            self.assertNotEqual(sm1, sm2)
            self.assertIn("<lastmod>2026-01-02</lastmod>", sm2)
            self.assertNotIn("Updated ", (cfg.dist_dir / "index.html").read_text(encoding="utf-8"))
            app = (cfg.dist_dir / "tools" / "json-formatter-validator.html").read_text(encoding="utf-8")
            self.assertIn('"dateModified": "2026-01-02"', app)

    def test_cache_miss_uses_live_sitemap(self) -> None:
        fixture = Path(__file__).resolve().parent / "fixtures" / "live_sitemap.xml"
        old = os.environ.get("LIVE_SITEMAP_URL")
        os.environ["LIVE_SITEMAP_URL"] = str(fixture)
        try:
            with tempfile.TemporaryDirectory() as td:
                cfg = make_cfg(Path(td) / "dist")
                res = run_pipeline(cfg)
                self.assertFalse(res["cache_hit"])
                self.assertEqual(res["live_sitemap_urls"], 2)
                self.assertEqual(res["indexnow"], "skipped(cache_miss)")
                pending = json.loads((Path(td) / "data" / "indexnow_pending.json").read_text())
                self.assertEqual(pending, [])
                sm = (cfg.dist_dir / "sitemap.xml").read_text(encoding="utf-8")
                base = "https://dream8837z.github.io/devtool-ai-utility-autopilot/"
                self.assertIn(f"<loc>{base}</loc><lastmod>2026-03-04</lastmod>", sm)
                self.assertIn(f"<loc>{base}tools/json-formatter-validator.html</loc><lastmod>2026-03-04</lastmod>", sm)
                app = (cfg.dist_dir / "tools" / "json-formatter-validator.html").read_text(encoding="utf-8")
                self.assertIn('"dateModified": "2026-03-04"', app)
                # URLs missing from the live sitemap fall back to the build date
                self.assertIn(f"<loc>{base}tools/regex-tester-cheatsheet.html</loc><lastmod>{res['build_date']}</lastmod>", sm)
                hashes = json.loads((Path(td) / "data" / "page_hashes.json").read_text())
                self.assertEqual(hashes["tools/json-formatter-validator.html"]["lastmod"], "2026-03-04")
        finally:
            if old is None:
                os.environ.pop("LIVE_SITEMAP_URL", None)
            else:
                os.environ["LIVE_SITEMAP_URL"] = old


if __name__ == "__main__":
    unittest.main()
