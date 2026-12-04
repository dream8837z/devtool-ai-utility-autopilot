"""ToolForge page layout on the shared design system (D-09, D-10; plan 3.2-3.4, R-07, R-13, R-14).

Every page is rendered here: one hashed stylesheet ``assets/site.<hash>.css`` (tokens.css + site.css
WS-1 copies + the ToolForge accent block), the English header with the three hub links, the site
subnav (four section hubs + Reference), breadcrumb, footer, toast, and a deferred ``assets/app.<hash>.js``.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .catalog import SECTIONS, SECTION_BY_SLUG
from .config import ToolForgeConfig

WEB = Path(__file__).resolve().parent / "web"
BRAND = "ToolForge"
DATE_PLACEHOLDER = "__TF_DATE_MODIFIED__"
ICON_MOON = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" '
             'aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>')
HEAD_THEME_JS = (
    "<script>(function(){try{var o=localStorage.getItem('mpl-theme');"
    "if(o&&!localStorage.getItem('ygg-theme'))localStorage.setItem('ygg-theme',o);"
    "var s=localStorage.getItem('ygg-theme');if(s)document.documentElement.setAttribute('data-theme',s);}catch(e){}})();</script>"
)
AFFILIATE_DISCLOSURE_EN = (
    "Disclosure: some links are affiliate links. If you buy through them, "
    "we may earn a commission at no extra cost to you."
)


def fit_desc(text: str, limit: int = 155) -> str:
    """L-10 EN description <= 155: keep whole sentences, else cut at a word."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    out = ""
    for sent in text.replace(". ", ".\n").split("\n"):
        if len(out) + len(sent) + 1 > limit:
            break
        out = f"{out} {sent}".strip()
    if out:
        return out
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "."


def esc(s: Any) -> str:
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------- assets


def minify_css(src: str) -> str:
    """Stage-3 weight pass: drop comments and whitespace around {};,> only (spaces inside calc() and
    media queries are kept). Sources under web/ds stay byte-identical to the WS-1 originals."""
    s = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s*([{};,>])\s*", r"\1", s)
    return s.replace(";}", "}").strip() + "\n"


@lru_cache(maxsize=1)
def assets() -> dict[str, bytes]:
    """{published path: bytes} for the hashed CSS and JS (one file each)."""
    raw = b"".join((WEB / "ds" / n).read_bytes() for n in ("tokens.css", "site.css")) + (WEB / "devtool.css").read_bytes()
    css = minify_css(raw.decode("utf-8")).encode("utf-8")
    js = (WEB / "app.js").read_bytes()
    out = {}
    for name, ext, data in (("site", "css", css), ("app", "js", js)):
        h = hashlib.sha256(data).hexdigest()[:10]
        out[f"assets/{name}.{h}.{ext}"] = data
    return out


def asset_path(kind: str) -> str:
    return next(p for p in assets() if p.startswith(f"assets/{kind}."))


# ---------------------------------------------------------------- urls


def base_path(cfg: ToolForgeConfig) -> str:
    return urlparse(cfg.site_url).path.rstrip("/")


def page_url(cfg: ToolForgeConfig, rel: str) -> str:
    """Root-absolute path of a page (directory URL for index.html)."""
    bp = base_path(cfg)
    if rel == "index.html":
        return f"{bp}/"
    if rel.endswith("/index.html"):
        return f"{bp}/{rel[: -len('index.html')]}"
    return f"{bp}/{rel}"


def canonical(cfg: ToolForgeConfig, rel: str) -> str:
    origin = cfg.site_url[: len(cfg.site_url) - len(base_path(cfg))]
    return origin + page_url(cfg, rel)


@dataclass
class Page:
    rel: str
    title: str                      # task part, brand appended by the layout
    description: str
    body: str
    kind: str                       # home | hub | family | tool | recipe | legal
    section: str | None = None
    crumbs: list[tuple[str, str | None]] = field(default_factory=list)   # after the ToolForge home crumb
    schema: list[dict[str, Any]] = field(default_factory=list)
    related: list[tuple[str, str]] = field(default_factory=list)         # (label, root-absolute href)
    family: str | None = None
    index: bool = True              # listed: sitemap, search, ads, IndexNow
    words: int = 0
    canonical_rel: str | None = None   # R-01 J >= 0.8: rel=canonical to the family representative, no noindex


# ---------------------------------------------------------------- shell


def header_html(cfg: ToolForgeConfig, page: Page) -> str:
    bp = base_path(cfg)
    cur = ' aria-current="page"' if page.kind == "home" else ' aria-current="true"'
    return (
        '<a class="skip-link" href="#main">Skip to content</a>\n<header class="ygg-header">\n'
        f'  <a class="ygg-logo" href="{bp}/">{BRAND}</a>\n'
        '  <nav class="ygg-nav" aria-label="Main"><ul role="list">'
        '<li><a href="/passive-income-microsaas-autopilot/">Calculators</a></li>'
        f'<li><a href="{bp}/"{cur}>Developer tools</a></li>'
        '<li><a href="/" lang="ko" hreflang="ko">한국어(핀툴랩)</a></li></ul></nav>\n'
        f'  <button type="button" class="theme-toggle" aria-label="Dark mode" aria-pressed="false">{ICON_MOON}</button>\n'
        "</header>"
    )


def subnav_html(cfg: ToolForgeConfig, page: Page) -> str:
    bp = base_path(cfg)
    items = []
    for s in SECTIONS:
        cur = ""
        if page.section == s["slug"]:
            cur = ' aria-current="page"' if page.kind == "hub" else ' aria-current="true"'
        items.append(f'<li><a href="{bp}/{s["slug"]}/"{cur}>{esc(s["label"])}</a></li>')
    return '<nav class="ygg-subnav" aria-label="Site sections"><ul role="list">' + "".join(items) + "</ul></nav>"


def breadcrumb_html(cfg: ToolForgeConfig, page: Page) -> str:
    if page.kind == "home":
        return ""
    bp = base_path(cfg)
    trail = [(BRAND, f"{bp}/")] + list(page.crumbs)
    lis = []
    for label, href in trail:
        if href:
            lis.append(f'<li><a href="{esc(href)}" data-hit>{esc(label)}</a></li>')
        else:
            lis.append(f'<li aria-current="page">{esc(label)}</li>')
    parent = [c for c in trail if c[1]][-1]
    return (
        '<nav class="ygg-breadcrumb" aria-label="Breadcrumb"><ol>' + "".join(lis) + "</ol>"
        f'<a class="bc-mobile" href="{esc(parent[1])}" data-hit>&lsaquo; {esc(parent[0])}</a></nav>'
    )


@lru_cache(maxsize=1)
def _ko_nav() -> list[dict[str, str]]:
    return json.loads((WEB / "ds" / "nav_links_ko.json").read_text(encoding="utf-8"))


def footer_html(cfg: ToolForgeConfig) -> str:
    bp = base_path(cfg)
    svc = "".join(f'<li><a href="{esc(c["href"])}" lang="ko">{esc(c["nav_label"])}</a></li>' for c in _ko_nav())
    svc += (
        '<li><a href="/shortform-agency/" lang="ko">숏폼랩</a></li>'
        '<li><a href="/passive-income-microsaas-autopilot/">WealthStack</a></li>'
        f'<li><a href="{bp}/">ToolForge</a></li>'
    )
    info = (
        f'<li><a href="{bp}/about.html">About</a></li><li><a href="/contact.html">Contact</a></li>'
        f'<li><a href="{bp}/privacy.html">Privacy</a></li><li><a href="{bp}/disclaimer.html">Disclaimer</a></li>'
        '<li><a href="/">FinToolLab</a></li>'
    )
    return (
        '<footer class="ygg-footer" lang="en">\n'
        f'  <nav aria-labelledby="ft-svc"><h2 id="ft-svc">Services</h2><ul>{svc}</ul></nav>\n'
        f'  <nav class="ft-info" aria-labelledby="ft-info"><h2 id="ft-info">Site information</h2><ul>{info}</ul></nav>\n'
        f'  <p>Some links may be affiliate links. <a class="inline" href="{bp}/about.html#affiliate">Details</a></p>\n'
        '  <p class="brand-line">A FinToolLab service.</p>\n'
        "</footer>"
    )


# ---------------------------------------------------------------- money blocks


def render_affiliate_box(cfg: ToolForgeConfig) -> str:
    """R-12: only with AFFILIATE_US_* links; the English disclosure sits above the link."""
    if not cfg.affiliate_us:
        return ""
    links = "".join(
        f'<a class="btn btn-secondary" href="{esc(url)}" target="_blank" '
        f'rel="sponsored nofollow noopener">{esc(label)}</a>'
        for label, url in cfg.affiliate_us
    )
    return (
        '<aside class="aff-box" aria-label="Partner links">'
        '<p class="aff-title">Tools we link to</p>'
        f'<p class="aff-disc">{esc(AFFILIATE_DISCLOSURE_EN)}</p>'
        f"{links}</aside>"
    )


def ad_unit_html(cfg: ToolForgeConfig) -> str:
    """R-08/R-09: a manual unit only when both client and ADSENSE_SLOT_TOOL are set."""
    slot = os.environ.get("ADSENSE_SLOT_TOOL", "").strip()
    if not (cfg.adsense_client_id and slot):
        return ""
    return (
        f'<ins class="adsbygoogle" style="display:block" data-ad-client="{esc(cfg.adsense_client_id)}" '
        f'data-ad-slot="{esc(slot)}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
        "<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>"
    )


def related_html(related: list[tuple[str, str]]) -> str:
    items = "".join(f'<li><a href="{esc(u)}">{esc(t)}</a></li>' for t, u in related[:3])
    return f'<ul class="related" aria-label="Related tools">{items}</ul>'


def ad_slot_html(cfg: ToolForgeConfig, page: Page) -> str:
    """One `.ad-slot` below the result (plan 3.3); unfilled or without a unit, the related tools show."""
    if not page.related:
        return ""
    unit = ad_unit_html(cfg) if page.index else ""   # R-07: no ads on noindex pages
    if unit:
        return (f'<div class="ad-slot" data-ad-status="pending"><p class="ad-label">Advertisement</p>'
                f"{related_html(page.related)}{unit}</div>")
    return ('<section class="next-calc" aria-labelledby="next-t"><h2 id="next-t">Try next</h2>'
            f"{related_html(page.related)}</section>")


# ---------------------------------------------------------------- schema


def breadcrumb_schema(cfg: ToolForgeConfig, page: Page) -> dict[str, Any]:
    origin = canonical(cfg, "index.html")[: -len(page_url(cfg, "index.html"))]
    items = [(BRAND, canonical(cfg, "index.html"))]
    for label, href in page.crumbs:
        items.append((label, origin + href if href else canonical(cfg, page.rel)))
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)
        ],
    }


def org_id(cfg: ToolForgeConfig) -> str:
    return cfg.root_portal_url.rstrip("/") + "/#org"


def schema_for(cfg: ToolForgeConfig, page: Page) -> list[dict[str, Any]]:
    url = canonical(cfg, page.rel)
    pub = {"@id": org_id(cfg)}
    graph: list[dict[str, Any]] = []
    if page.kind == "home":
        graph.append({"@type": "WebSite", "name": BRAND, "url": url, "inLanguage": "en", "publisher": pub})
    elif page.kind == "tool":
        tool = page.schema[0] if page.schema else {}
        graph.append({
            "@type": "WebApplication", "name": tool.get("name", page.title), "url": url,
            "applicationCategory": "DeveloperApplication", "operatingSystem": "Any (runs in the browser)",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "publisher": pub, "dateModified": DATE_PLACEHOLDER,
        })
    elif page.kind == "recipe":
        graph.append({
            "@type": "TechArticle", "headline": page.title, "url": url, "inLanguage": "en",
            "publisher": pub, "dateModified": DATE_PLACEHOLDER,
        })
    elif page.kind in ("hub", "family"):
        graph.append({"@type": "CollectionPage", "name": page.title, "url": url, "publisher": pub})
    if page.kind != "home":
        graph.append(breadcrumb_schema(cfg, page))
    return graph


# ---------------------------------------------------------------- page


def render_page(cfg: ToolForgeConfig, page: Page) -> str:
    """HTML with DATE_PLACEHOLDER still in JSON-LD (the pipeline fills it from page_hashes)."""
    bp = base_path(cfg)
    url = canonical(cfg, page.rel)
    canon_url = canonical(cfg, page.canonical_rel) if page.canonical_rel else url
    title = f"{page.title} | {BRAND}"
    page.description = fit_desc(page.description)
    # R-01: a canonicalised variant is never noindex at the same time; noindex pages keep a self canonical
    robots = "index, follow" if page.index or page.canonical_rel else "noindex, follow"
    graph = schema_for(cfg, page)
    ld = ""
    if graph:
        ld = ('<script type="application/ld+json">'
              + json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)
              + "</script>")
    adsense_head = ""
    if cfg.adsense_client_id and page.index:   # R-07: no ad script on noindex pages
        cid = esc(cfg.adsense_client_id)
        adsense_head = (f'<meta name="google-adsense-account" content="{cid}">\n  '
                        f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={cid}" '
                        'crossorigin="anonymous"></script>')
    ga4_head = ""
    gid = os.environ.get("GA4_MEASUREMENT_ID", "").strip()
    if gid:
        g = esc(gid)
        ga4_head = (
            "<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
            "gtag('consent','default',{ad_storage:'denied',analytics_storage:'denied',ad_user_data:'denied',"
            "ad_personalization:'denied',region:['AT','BE','BG','HR','CY','CZ','DK','EE','FI','FR','DE','GR','HU','IS',"
            "'IE','IT','LV','LI','LT','LU','MT','NL','NO','PL','PT','RO','SK','SI','ES','SE','GB','CH']});"
            f"gtag('js',new Date());gtag('config','{g}');</script>\n  "
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={g}"></script>'
        )
    aff = render_affiliate_box(cfg) if page.kind in ("home", "tool", "hub") else ""
    # R-08: Auto Ads may add a bottom anchor (<= 100px at 390); pages that load the ad script reserve that
    # space below the footer and app.js keeps focused controls above it (vignette/in-page are off in AdSense).
    anchor_attr = ' data-anchor-ad="reserve"' if adsense_head else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(page.description)}">
  <meta name="robots" content="{robots}">
  <link rel="canonical" href="{esc(canon_url)}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="{BRAND}">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(page.description)}">
  <meta property="og:url" content="{esc(url)}">
  <link rel="alternate" type="application/rss+xml" title="{BRAND}" href="{bp}/feed.xml">
  {HEAD_THEME_JS}
  <link rel="stylesheet" href="{bp}/{asset_path('site')}">
  {ld}
  {adsense_head}
  {ga4_head}
</head>
<body data-page-type="{esc(page.kind)}"{anchor_attr}>
{header_html(cfg, page)}
{subnav_html(cfg, page)}
<main id="main" class="wrap">
{breadcrumb_html(cfg, page)}
{page.body}
{aff}
{ad_slot_html(cfg, page)}
</main>
{footer_html(cfg)}
<div id="toast" class="toast" role="status" hidden></div>
<script src="{bp}/{asset_path('app')}" defer></script>
</body>
</html>
"""
