"""Index decisions for ToolForge (R-01, R-02, R-03, L-17; D-05).

- Tools, hubs, family lists, home, and legal pages are indexed.
- R-03 / D-05: a recipe page with fewer than 300 words of its own content is ``noindex, follow``.
- R-01, within a family, against the representative pages kept so far (most GSC clicks first, then most words):
  5-gram Jaccard J >= 0.8 -> ``rel=canonical`` to that representative only (no noindex);
  0.6 <= J < 0.8 -> ``noindex, follow`` only, with a self canonical; J < 0.6 -> index.
  A page never carries noindex and another URL's canonical at the same time.
- R-02: ``data/gsc_pages_devtool.csv`` (last 90 days). URLs with clicks >= 10 or impressions >= 300 are exempt
  from noindex. Without the CSV only the R-01 canonical applies, so J gives noindex 0. A CSV row outside this
  site's URL prefix fails the build (seo audit).
- L-17: the site never lists more than 45 pages; the shortest non-exempt recipe pages drop first.
Pages that are noindex or canonicalised are not listed (sitemap, search, IndexNow) and carry no ad code (R-07).
"""
from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Callable

from .templates import Page

MIN_WORDS = 300
MAX_INDEX = 45
J_NOINDEX = 0.6
J_CANONICAL = 0.8
GSC_MIN_CLICKS = 10
GSC_MIN_IMPRESSIONS = 300

_RELATED = re.compile(r'<section class="sec" aria-labelledby="rel-t">.*?</section>', re.S)
_SCRIPT = re.compile(r"<script\b.*?</script>", re.S)
_TAG = re.compile(r"<[^>]+>")
_WORD = re.compile(r"[A-Za-z0-9가-힣][\w'.-]*")

Gsc = dict[str, tuple[int, int]]   # url -> (clicks, impressions)


class GscPrefixError(ValueError):
    """R-02: the GSC CSV holds a URL outside this site's path prefix."""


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


def _num(v: str | None) -> int:
    try:
        return int(float((v or "0").replace(",", "").strip() or 0))
    except ValueError:
        return 0


def load_gsc(path: Path, site_url: str) -> Gsc | None:
    """Read a GSC pages export (URL column + Clicks + Impressions). Missing file -> None (R-02 default)."""
    if not path.exists():
        return None
    prefix = site_url.rstrip("/") + "/"
    out: Gsc = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = csv.DictReader(fh)
        fields = {f.strip().lower(): f for f in rows.fieldnames or []}
        url_col = next((fields[k] for k in ("top pages", "page", "pages", "url", "landing page") if k in fields), None)
        if url_col is None and rows.fieldnames:
            url_col = rows.fieldnames[0]
        c_col, i_col = fields.get("clicks"), fields.get("impressions")
        for row in rows:
            url = (row.get(url_col) or "").strip()
            if not url:
                continue
            if not (url + "/").startswith(prefix):
                raise GscPrefixError(f"R-02: GSC CSV URL outside {prefix}: {url}")
            out[url] = (_num(row.get(c_col)), _num(row.get(i_col)))
    return out


def apply_policy(pages: list[Page], gsc: Gsc | None = None,
                 url_of: Callable[[Page], str] | None = None, *, standalone: bool = True) -> dict[str, int]:
    url_of = url_of or (lambda p: p.rel)

    def clicks(p: Page) -> int:
        return (gsc or {}).get(url_of(p), (0, 0))[0]

    def exempt(p: Page) -> bool:
        c, i = (gsc or {}).get(url_of(p), (0, 0))
        return c >= GSC_MIN_CLICKS or i >= GSC_MIN_IMPRESSIONS

    for p in pages:
        p.words = content_words(p.body)
        p.index = True
        p.canonical_rel = None
    recipes = [p for p in pages if p.kind == "recipe"]
    if not standalone:
        for p in pages:
            p.index = False
            p.canonical_rel = None
        return {
            "index": 0,
            "noindex": len(pages),
            "canonical_other": 0,
            "j_noindex": 0,
            "recipe_index": 0,
            "gsc_csv": int(gsc is not None),
        }
    for p in recipes:
        p.index = p.words >= MIN_WORDS or exempt(p)
    by_fam: dict[str, list[Page]] = {}
    for p in recipes:
        if p.index:
            by_fam.setdefault(p.family or "", []).append(p)
    j_noindex = 0
    for fam_pages in by_fam.values():
        # representative = most clicks in the group (R-02), then most words
        fam_pages.sort(key=lambda p: (-clicks(p), -p.words, p.rel))
        kept: list[tuple[Page, set]] = []
        for p in fam_pages:
            g = grams(content_text(p.body))
            best_j, best = 0.0, None
            for kp, kg in kept:
                j = jaccard(g, kg)
                if j > best_j:
                    best_j, best = j, kp
            if best is not None and best_j >= J_CANONICAL and not exempt(p):
                p.index, p.canonical_rel = False, best.rel
            elif best_j >= J_NOINDEX and gsc is not None and not exempt(p):
                p.index = False
                j_noindex += 1
            else:
                kept.append((p, g))
    over = sum(p.index for p in pages) - MAX_INDEX
    if over > 0:
        for p in sorted((p for p in recipes if p.index), key=lambda p: (exempt(p), p.words))[:over]:
            p.index = False
    listed = {p.rel for p in pages if p.index}
    for p in pages:
        if p.canonical_rel and p.canonical_rel not in listed:
            p.canonical_rel = None   # representative dropped: plain noindex with a self canonical
    return {
        "index": sum(p.index for p in pages),
        "noindex": sum(not p.index and not p.canonical_rel for p in pages),
        "canonical_other": sum(bool(p.canonical_rel) for p in pages),
        "j_noindex": j_noindex,
        "recipe_index": sum(p.index for p in recipes),
        "gsc_csv": int(gsc is not None),
    }
