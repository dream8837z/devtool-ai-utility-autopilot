"""D-04: every recipe has positive and negative samples that agree with its pattern."""
from __future__ import annotations

import re
import sys
import unittest
import zipfile
import io
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from toolforge_engine.downloads import recipes_count, recipes_zip_bytes  # noqa: E402
from toolforge_engine.recipe_checks import (  # noqa: E402
    cron_cases,
    cron_matches,
    cron_test_table,
    parse_cron,
    parse_sample_time,
    regex_cases,
    regex_test_table,
)
from toolforge_engine.recipes_db import (  # noqa: E402
    CRON_RECIPES,
    HTTP_CODES,
    PROMPT_RECIPES,
    REGEX_RECIPES,
)


class TestRegexRecipes(unittest.TestCase):
    def test_every_regex_has_positive_and_negative_sample(self) -> None:
        self.assertEqual(len(REGEX_RECIPES), 20)
        for item in REGEX_RECIPES:
            with self.subTest(slug=item["slug"]):
                self.assertTrue(item.get("sample"))
                self.assertTrue(item.get("neg"))
                self.assertNotEqual(item["sample"], item["neg"])

    def test_every_regex_sample_agrees(self) -> None:
        for item in REGEX_RECIPES:
            for value, expected, actual in regex_cases(item):
                with self.subTest(slug=item["slug"], value=value):
                    self.assertEqual(actual, expected)

    def test_strong_password_accepts_hash_symbol(self) -> None:
        item = next(r for r in REGEX_RECIPES if r["slug"] == "strong-password")
        rx = re.compile(item["pattern"])
        self.assertIn("#", item["sample"])
        self.assertTrue(rx.search("Forge#2027!"))
        self.assertTrue(rx.search("Abcdef1#"))  # '#' as the only symbol
        self.assertFalse(rx.search("Abcdefg1"))  # no symbol
        self.assertFalse(rx.search("Ab1#"))  # too short

    def test_regex_page_table_renders_pass_rows(self) -> None:
        for item in REGEX_RECIPES:
            table = regex_test_table(item)
            self.assertEqual(table.count("<tr><td>"), 2)
            self.assertNotIn(">Fail<", table)

    def test_mismatched_sample_fails_build(self) -> None:
        broken = dict(REGEX_RECIPES[0], neg=REGEX_RECIPES[0]["sample"])
        with self.assertRaises(ValueError):
            regex_test_table(broken)


class TestCronRecipes(unittest.TestCase):
    def test_every_cron_is_valid_five_fields(self) -> None:
        self.assertEqual(len(CRON_RECIPES), 20)
        for item in CRON_RECIPES:
            with self.subTest(slug=item["slug"]):
                self.assertEqual(len(parse_cron(item["expr"])), 5)

    def test_every_cron_has_fire_and_skip_sample(self) -> None:
        for item in CRON_RECIPES:
            with self.subTest(slug=item["slug"]):
                self.assertTrue(item.get("fires"))
                if item["expr"] == "* * * * *":
                    self.assertIsNone(item["skips"])  # fires every minute, no skip time exists
                else:
                    self.assertTrue(item.get("skips"))

    def test_every_cron_sample_agrees(self) -> None:
        for item in CRON_RECIPES:
            for value, expected, actual in cron_cases(item):
                with self.subTest(slug=item["slug"], value=value):
                    self.assertEqual(actual, expected)

    def test_cron_matcher_basics(self) -> None:
        t = parse_sample_time
        self.assertTrue(cron_matches("*/15 * * * *", t("2026-12-03 10:45")))
        self.assertFalse(cron_matches("*/15 * * * *", t("2026-12-03 10:46")))
        self.assertTrue(cron_matches("0 9 * * 1-5", t("2026-12-04 09:00")))  # Friday
        self.assertFalse(cron_matches("0 9 * * 1-5", t("2026-12-06 09:00")))  # Sunday
        self.assertTrue(cron_matches("0 0 * * 7", t("2026-12-06 00:00")))  # 7 == Sunday
        with self.assertRaises(ValueError):
            parse_cron("* * * *")
        with self.assertRaises(ValueError):
            parse_cron("61 * * * *")

    def test_daily_run_counts_match_descriptions(self) -> None:
        expected = {"every-minute": 1440, "every-10-minutes": 144, "every-30-minutes": 48,
                    "every-6-hours": 4, "every-12-hours": 2}
        for item in CRON_RECIPES:
            if item["slug"] not in expected:
                continue
            day = [parse_sample_time(f"2026-12-03 {h:02d}:{m:02d}") for h in range(24) for m in range(60)]
            runs = sum(cron_matches(item["expr"], d) for d in day)
            self.assertEqual(runs, expected[item["slug"]], item["slug"])

    def test_cron_page_table_renders(self) -> None:
        for item in CRON_RECIPES:
            self.assertNotIn(">Fail<", cron_test_table(item))


class TestOtherRecipes(unittest.TestCase):
    def test_http_codes_consistent(self) -> None:
        self.assertEqual(len(HTTP_CODES), 20)
        for item in HTTP_CODES:
            with self.subTest(slug=item["slug"]):
                self.assertTrue(item["slug"].startswith(item["code"] + "-"))
                self.assertRegex(item["code"], r"^[1-5]\d\d$")
                self.assertTrue(item["meaning"] and item["fix"])

    def test_prompts_non_empty_and_unique(self) -> None:
        self.assertEqual(len(PROMPT_RECIPES), 20)
        slugs = [p["slug"] for p in PROMPT_RECIPES]
        self.assertEqual(len(slugs), len(set(slugs)))
        for item in PROMPT_RECIPES:
            with self.subTest(slug=item["slug"]):
                self.assertGreater(len(item["prompt"].split()), 15)
                self.assertEqual(item["prompt"].count("["), item["prompt"].count("]"))

    def test_unique_slugs_per_family(self) -> None:
        for fam in (CRON_RECIPES, REGEX_RECIPES, HTTP_CODES):
            slugs = [x["slug"] for x in fam]
            self.assertEqual(len(slugs), len(set(slugs)))


class TestRecipesZip(unittest.TestCase):
    def test_zip_holds_80_recipes_and_is_deterministic(self) -> None:
        self.assertEqual(recipes_count(), 80)
        data = recipes_zip_bytes()
        self.assertLess(len(data), 20 * 1024)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            self.assertEqual(len(names), 4)
            self.assertTrue(all(n.endswith(".txt") for n in names))
            text = "".join(zf.read(n).decode("utf-8") for n in names)
        self.assertEqual(text.count("Expression: "), 20)
        self.assertEqual(text.count("Pattern: "), 20)
        self.assertEqual(text.count("Meaning: "), 20)
        recipes_zip_bytes.cache_clear()
        self.assertEqual(recipes_zip_bytes(), data)


if __name__ == "__main__":
    unittest.main()
