"""Free recipe download (D-02): 80 recipes as plain-text files in one ZIP.

One text file per family (cron, regex, prompts, HTTP status), 20 recipes each.

The archive is built deterministically from ``recipes_db`` (fixed timestamps,
sorted entries) so repeated builds produce identical bytes, and the size shown
in the download label is the real size of the file that ships in ``dist/``.
"""
from __future__ import annotations

import io
import zipfile
from functools import lru_cache

from .recipes_db import CRON_RECIPES, HTTP_CODES, PROMPT_RECIPES, REGEX_RECIPES

RECIPES_ZIP_REL = "downloads/toolforge-recipes.zip"
_FIXED_TIME = (2026, 1, 1, 0, 0, 0)


def _recipe_entries() -> dict[str, list[str]]:
    return {
        "cron-schedules.txt": [
            f"{r['title']}\nExpression: {r['expr']}\n{r['desc']}\nBest for: {r['use']}\n"
            for r in CRON_RECIPES
        ],
        "regex-patterns.txt": [
            f"{r['name']}\nPattern: {r['pattern']}\nMatches: {r['sample']}\nDoes not match: {r['neg']}\n{r['note']}\n"
            for r in REGEX_RECIPES
        ],
        "ai-prompts.txt": [f"{r['name']} ({r['cat']})\n{r['prompt']}\n" for r in PROMPT_RECIPES],
        "http-status-codes.txt": [
            f"HTTP {r['code']} {r['name']}\nMeaning: {r['meaning']}\nHow to fix: {r['fix']}\n"
            for r in HTTP_CODES
        ],
    }


def _recipe_texts() -> list[tuple[str, str]]:
    sep = "\n" + "-" * 60 + "\n\n"
    return sorted((name, sep.join(items)) for name, items in _recipe_entries().items())


@lru_cache(maxsize=1)
def recipes_zip_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name, text in _recipe_texts():
            info = zipfile.ZipInfo(f"toolforge-recipes/{name}", date_time=_FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, text.encode("utf-8"))
    return buf.getvalue()


def recipes_count() -> int:
    return sum(len(items) for items in _recipe_entries().values())


def recipes_zip_kb() -> int:
    return max(1, round(len(recipes_zip_bytes()) / 1024))
