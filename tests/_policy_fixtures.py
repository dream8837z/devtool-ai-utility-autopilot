"""Synthetic recipe pages with known 5-gram Jaccard to a representative (R-01 / R-02 tests)."""
from __future__ import annotations

from _support import ROOT  # noqa: F401 - puts the repo on sys.path
from toolforge_engine.templates import Page

N = 400
BASE = [f"alpha{i}" for i in range(N)]


def body(shared: int, tag: str, extra: int = 0) -> str:
    """First `shared` words equal BASE, the rest unique to `tag`. J = (s-4) / (2(N-4) - (s-4))."""
    words = BASE[:shared] + [f"{tag}{i}" for i in range(N - shared + extra)]
    return "<p>" + " ".join(words) + "</p>"


def recipe(slug: str, shared: int = N, family: str = "cron", extra: int = 0) -> Page:
    return Page(rel=f"{family}/{slug}.html", title=f"{slug} example", description=f"{slug} description",
                body=body(shared, slug.replace("-", ""), extra), kind="recipe", section="reference", family=family,
                crumbs=[("Reference", None)])


def family_pages() -> dict[str, Page]:
    # rep has the most words, so it leads its family without GSC data. J to rep:
    # near ~0.88 (canonical), mid / mid2 ~0.69 (noindex when a CSV exists), far ~0.30 (index)
    return {"rep": recipe("rep", extra=10), "near": recipe("near", 380), "mid": recipe("mid", 330),
            "mid2": recipe("mid2", 335), "far": recipe("far", 190)}
