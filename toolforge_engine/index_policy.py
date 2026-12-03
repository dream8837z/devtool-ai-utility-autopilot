"""Index decisions for ToolForge (R-01, R-03, L-17; D-05).

- Tools, hubs, family lists, home, and legal pages are indexed.
- A recipe page is indexed only when its own content has at least 300 words (R-03 devtool rule) and its
  5-gram Jaccard similarity to every other indexed page of the same family is below 0.6 (R-01).
  Otherwise it is ``noindex, follow`` with a self canonical and no ad code (R-07).
- The site never indexes more than 45 pages (L-17); the shortest recipe pages drop first.
"""
from __future__ import annotations

import re

from .templates import Page

MIN_WORDS = 300
MAX_INDEX = 45
J_NOINDEX = 0.6

_RELATED = re.compile(r'<section class="sec" aria-labelledby="rel-t">.*?</section>', re.S)
_SCRIPT = re.compile(r"<script\b.*?</script>", re.S)
_TAG = re.compile(r"<[^>]+>")
_WORD = re.compile(r"[A-Za-z0-9가-힣][\w'.-]*")


def content_text(body: str) -> str:
    text = _RELATED.sub(" ", body)
    text = _SCRIPT.sub(" ", text)
    return re.sub(r"\s+", " ", _TAG.sub(" ", text)).strip()


def content_words(body: str) -> int:
    return len(_WORD.findall(content_text(body)))


def grams(text: str, n: int = 5) -> set[tuple[str, ...]]:
    w = text.lower().split()
    return {tuple(w[i : i + n]) for i in range(max(0, len(w) - n + 1))}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if (a or b) else 0.0


def apply_policy(pages: list[Page]) -> dict[str, int]:
    for p in pages:
        p.words = content_words(p.body)
        p.index = True
    recipes = [p for p in pages if p.kind == "recipe"]
    for p in recipes:
        p.index = p.words >= MIN_WORDS
    by_fam: dict[str, list[Page]] = {}
    for p in recipes:
        if p.index:
            by_fam.setdefault(p.family or "", []).append(p)
    for fam_pages in by_fam.values():
        fam_pages.sort(key=lambda p: -p.words)
        kept: list[tuple[Page, set]] = []
        for p in fam_pages:
            g = grams(content_text(p.body))
            if any(jaccard(g, kg) >= J_NOINDEX for _, kg in kept):
                p.index = False
            else:
                kept.append((p, g))
    over = sum(p.index for p in pages) - MAX_INDEX
    if over > 0:
        for p in sorted((p for p in recipes if p.index), key=lambda p: p.words)[:over]:
            p.index = False
    return {
        "index": sum(p.index for p in pages),
        "noindex": sum(not p.index for p in pages),
        "canonical_other": 0,
        "recipe_index": sum(p.index for p in recipes),
    }
