"""Build orchestrator: pages, index policy, content-hash lastmod, sitemap, search index, feeds, audit.

R-16: ``lastmod`` (sitemap, JSON-LD ``dateModified``, feed) is the date a page's content hash last
changed, kept in ``data/page_hashes.json`` (restored from the Actions cache in CI). On a cache miss
(file missing or unreadable) the build reads the live sitemap with one read-only GET and uses each URL's
``<lastmod>``; only URLs absent from it get the build date. A cache-miss run queues no IndexNow URLs.
Otherwise IndexNow gets only the changed index URLs, and only when ``ENABLE_INDEXNOW=true`` (D-12).
``LIVE_SITEMAP_URL`` overrides the source: an http(s) URL, a local file path, or ``off``.
"""
from __future__ import annotations

import hashlib
import html as html_lib
import json
import os
import re
import shutil
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .catalog import SECTION_BY_SLUG
from .config import ToolForgeConfig, load_config
from .downloads import RECIPES_ZIP_REL, recipes_zip_bytes
from .index_policy import GscPrefixError, apply_policy, load_gsc
from .pseo_builder import (
    build_core_pages,
    build_cron_pages,
    build_family_indexes,
    build_http_pages,
    build_prompt_pages,
    build_regex_pages,
    build_section_hubs,
)
from .templates import DATE_PLACEHOLDER, Page, assets, base_path, canonical, page_url, render_page
from .tools_builder import build_all_tools


def _write(base: Path, rel: str, content: str | bytes) -> None:
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        p.write_bytes(content)
    else:
        p.write_text(content, encoding="utf-8")


def hashes_path(cfg: ToolForgeConfig) -> Path:
    env = os.environ.get("PAGE_HASHES_PATH", "").strip()
    return Path(env) if env else cfg.dist_dir.parent / "data" / "page_hashes.json"


_SM_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})")


def live_sitemap_lastmods(cfg: ToolForgeConfig) -> dict[str, str]:
    """R-16 cache miss: {loc: YYYY-MM-DD} from the live sitemap (read-only GET). Any failure gives {}."""
    src = os.environ.get("LIVE_SITEMAP_URL", "").strip() or f"{cfg.site_url}/sitemap.xml"
    if src.lower() == "off":
        return {}
    try:
        if src.startswith(("http://", "https://")):
            req = urllib.request.Request(src, headers={"User-Agent": "toolforge-build"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read(5_000_000)
        else:
            raw = Path(src.removeprefix("file://")).read_bytes()
        tree = ET.fromstring(raw)
    except Exception as e:  # noqa: BLE001 - outage or bad XML: fall back to the build date (plan 7.1)
        print(f"::warning title=live-sitemap::{e.__class__.__name__}; cache-miss lastmod falls back to the build date")
        return {}
    out: dict[str, str] = {}
    for url in tree.iter(f"{_SM_NS}url"):
        loc = (url.findtext(f"{_SM_NS}loc") or "").strip()
        m = _DATE.match((url.findtext(f"{_SM_NS}lastmod") or "").strip())
        if loc and m:
            out[loc] = m.group(1)
    return out


def build_pages(cfg: ToolForgeConfig) -> list[Page]:
    tools = build_all_tools(cfg)
    recipes = build_cron_pages(cfg) + build_regex_pages(cfg) + build_prompt_pages(cfg) + build_http_pages(cfg)
    return build_core_pages(cfg) + build_section_hubs(cfg) + build_family_indexes(cfg, recipes) + tools + recipes


# ---------------------------------------------------------------- audit (D-13: five checks)

_HREF = re.compile(r'href="([^"]+)"')
_TITLE = re.compile(r"<title>(.*?)</title>", re.S)
_DESC = re.compile(r'<meta name="description" content="([^"]*)"')
_ROBOTS = re.compile(r'<meta name="robots" content="([^"]*)"')
_CANON = re.compile(r'<link rel="canonical" href="([^"]*)"')
_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


def audit_dist(cfg: ToolForgeConfig) -> dict[str, Any]:
    """1 required files and XML, 2 links, 3 titles and descriptions (L-10 EN), 4 index/ads/sitemap (R-05, R-07),
    5 canonical and JSON-LD (R-14)."""
    dist = cfg.dist_dir
    bp = base_path(cfg)
    files = sorted(dist.rglob("*.html"))
    errors: list[str] = []
    for req in ("sitemap.xml", "robots.txt", "ads.txt", "llms.txt", "feed.xml", "search-index.json", f"{cfg.indexnow_key}.txt"):
        if not (dist / req).exists():
            errors.append(f"check1: missing {req}")
    sitemap_urls: set[str] = set()
    for xml_name in ("sitemap.xml", "feed.xml"):
        xp = dist / xml_name
        if xp.exists():
            try:
                tree = ET.fromstring(xp.read_bytes())
                if xml_name == "sitemap.xml":
                    sitemap_urls = {e.text or "" for e in tree.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
            except ET.ParseError as e:
                errors.append(f"check1: {xml_name} invalid XML ({e})")
    seen: set[str] = set()
    for f in files:
        txt = f.read_text(encoding="utf-8")
        rel = f.relative_to(dist).as_posix()
        for href in _HREF.findall(re.sub(r"<script\b.*?</script>", "", txt, flags=re.S)):
            if href.startswith(("http://", "https://", "#", "mailto:")):
                continue
            path = href.split("#")[0].split("?")[0]
            if path.startswith("/"):
                if not path.startswith(bp + "/"):
                    continue   # another site on the same origin
                target = dist / path[len(bp) + 1:]
            else:
                target = f.parent / path
            if target.is_dir() or path.endswith("/"):
                target = target / "index.html"
            if not target.exists():
                errors.append(f"check2: {rel} broken link {href}")
        m = _TITLE.search(txt)
        title = html_lib.unescape(m.group(1).strip()) if m else ""
        desc = html_lib.unescape((_DESC.search(txt) or [None, ""])[1]) if _DESC.search(txt) else ""
        if not title or title in seen:
            errors.append(f"check3: {rel} missing or duplicate title {title!r}")
        seen.add(title)
        if len(title) > 60 or not 0 < len(desc) <= 155:
            errors.append(f"check3: {rel} title {len(title)} / description {len(desc)} out of range")
        robots = (_ROBOTS.search(txt) or [None, ""])[1] if _ROBOTS.search(txt) else ""
        canon = (_CANON.search(txt) or [None, ""])[1] if _CANON.search(txt) else ""
        noindex = "noindex" in robots
        if noindex and ("adsbygoogle" in txt or "googlesyndication" in txt):
            errors.append(f"check4: {rel} noindex page carries ad code")
        self_canon = canonical(cfg, rel)
        if noindex == (canon in sitemap_urls):
            errors.append(f"check4: {rel} sitemap membership disagrees with robots {robots!r}")
        if canon != self_canon:
            # R-01: only an indexable variant may point elsewhere, and only at a listed representative
            if noindex:
                errors.append(f"check5: {rel} noindex and canonical to another URL {canon}")
            elif canon not in sitemap_urls:
                errors.append(f"check5: {rel} canonical {canon} is not self or a listed representative")
            elif self_canon in sitemap_urls:
                errors.append(f"check4: {rel} canonicalised variant is in the sitemap")
            if "adsbygoogle" in txt or "googlesyndication" in txt:
                errors.append(f"check4: {rel} canonicalised variant carries ad code")
        for block in _LD.findall(txt):
            try:
                json.loads(block)
            except ValueError:
                errors.append(f"check5: {rel} JSON-LD does not parse")
        if DATE_PLACEHOLDER in txt:
            errors.append(f"check5: {rel} dateModified placeholder left")
    return {"status": "PASS" if not errors else "FAIL", "page_count": len(files), "error_count": len(errors), "errors": errors[:20]}


# ---------------------------------------------------------------- IndexNow (changed URLs only)


def ping_indexnow(cfg: ToolForgeConfig, urls: list[str]) -> str:
    if not cfg.enable_indexnow:
        return "disabled"
    if os.environ.get("DRY_RUN", "").lower() == "true":
        return "dry_run"
    if not urls:
        return "no_changes"
    payload = {
        "host": cfg.host,
        "key": cfg.indexnow_key,
        "keyLocation": f"{cfg.site_url}/{cfg.indexnow_key}.txt",
        "urlList": urls[:100],
    }
    try:
        req = urllib.request.Request(
            "https://api.indexnow.org/IndexNow",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            return f"http_{resp.status}"
    except Exception as e:  # noqa: BLE001 - external outage is a warning, not a failure (plan 7.1)
        print(f"::warning title=indexnow::{e.__class__.__name__}")
        return f"skipped({e.__class__.__name__})"


# ---------------------------------------------------------------- run


def run_pipeline(cfg: ToolForgeConfig | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    if cfg.dist_dir.exists():
        shutil.rmtree(cfg.dist_dir)
    cfg.dist_dir.mkdir(parents=True, exist_ok=True)

    pages = build_pages(cfg)
    gsc_errors: list[str] = []
    try:
        gsc = load_gsc(cfg.dist_dir.parent / "data" / "gsc_pages_devtool.csv", cfg.site_url)
    except GscPrefixError as e:   # R-02: a foreign URL in the CSV fails the seo audit
        gsc, gsc_errors = None, [f"check4: {e}"]
    policy = apply_policy(pages, gsc, url_of=lambda p: canonical(cfg, p.rel), standalone=cfg.is_standalone)

    hp = hashes_path(cfg)
    cache_hit = hp.exists()
    old: dict[str, dict[str, str]] = {}
    if cache_hit:
        try:
            old = json.loads(hp.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old, cache_hit = {}, False
    live = {} if cache_hit else live_sitemap_lastmods(cfg)
    new: dict[str, dict[str, str]] = {}
    changed: list[str] = []
    for p in pages:
        doc = render_page(cfg, p)
        h = hashlib.sha256(doc.encode("utf-8")).hexdigest()[:16]
        prev = old.get(p.rel)
        if cache_hit:
            lastmod = prev["lastmod"] if prev and prev.get("hash") == h else today
        else:
            lastmod = live.get(canonical(cfg, p.rel), today)
        if not prev or prev.get("hash") != h:
            if p.index:
                changed.append(canonical(cfg, p.rel))
        new[p.rel] = {"hash": h, "lastmod": lastmod}
        _write(cfg.dist_dir, p.rel, doc.replace(DATE_PLACEHOLDER, lastmod))
    hp.parent.mkdir(parents=True, exist_ok=True)
    hp.write_text(json.dumps(new, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    for rel, data in assets().items():
        _write(cfg.dist_dir, rel, data)

    indexed = [p for p in pages if p.index]
    entries = "\n".join(
        f"  <url><loc>{html_lib.escape(canonical(cfg, p.rel))}</loc><lastmod>{new[p.rel]['lastmod']}</lastmod></url>"
        for p in sorted(indexed, key=lambda p: p.rel)
    )
    _write(cfg.dist_dir, "sitemap.xml",
           '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           + entries + "\n</urlset>\n")
    _write(cfg.dist_dir, "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {cfg.site_url}/sitemap.xml\n")
    if cfg.adsense_pub_id:
        _write(cfg.dist_dir, "ads.txt", f"google.com, {cfg.adsense_pub_id}, DIRECT, f08c47fec0942fa0\n")
    else:
        _write(cfg.dist_dir, "ads.txt", "# no ad network configured\n")
    _write(cfg.dist_dir, f"{cfg.indexnow_key}.txt", f"{cfg.indexnow_key}\n")
    _write(cfg.dist_dir, ".nojekyll", "")
    _write(cfg.dist_dir, RECIPES_ZIP_REL, recipes_zip_bytes())

    # search index for the shared combobox (plan 3.5): index URLs only, {t,u,c,site,lang}
    rows = [
        {"t": p.title, "u": page_url(cfg, p.rel), "c": SECTION_BY_SLUG[p.section]["label"] if p.section else "ToolForge",
         "site": "devtool", "lang": "en"}
        for p in pages if p.index and p.kind in ("tool", "hub", "family", "recipe", "home")
    ]
    _write(cfg.dist_dir, "search-index.json", json.dumps(rows, ensure_ascii=False, separators=(",", ":")))

    tools = [p for p in pages if p.kind == "tool"]
    llms = [
        "# ToolForge",
        "> Developer tools that run in the browser: JSON formatter, regex tester, cron explainer, JWT decoder, encoders, and generators,",
        "> plus cron, regex, prompt, and HTTP status reference lists. A FinToolLab service.",
        "",
        "## Tools",
        *[f"- [{p.title}]({canonical(cfg, p.rel)}): {p.description}" for p in tools],
        "",
        "## Reference",
        *[f"- [{p.title}]({canonical(cfg, p.rel)})" for p in pages if p.kind in ("hub", "family")],
        "",
        "## Related sites",
        f"- [WealthStack savings and dividend calculators]({cfg.wealthstack_url})",
        f"- [FinToolLab Korean finance calculators]({cfg.kr_hub_url})",
    ]
    _write(cfg.dist_dir, "llms.txt", "\n".join(llms) + "\n")

    def rfc(d: str) -> str:
        return datetime.strptime(d, "%Y-%m-%d").strftime("%a, %d %b %Y 00:00:00 +0000")

    items = "".join(
        "    <item>\n"
        f"      <title>{html_lib.escape(p.title)}</title>\n"
        f"      <link>{html_lib.escape(canonical(cfg, p.rel))}</link>\n"
        f"      <guid isPermaLink=\"true\">{html_lib.escape(canonical(cfg, p.rel))}</guid>\n"
        f"      <description>{html_lib.escape(p.description)}</description>\n"
        f"      <pubDate>{rfc(new[p.rel]['lastmod'])}</pubDate>\n"
        "    </item>\n"
        for p in tools
    )
    last = max(new[p.rel]["lastmod"] for p in tools)
    _write(cfg.dist_dir, "feed.xml",
           '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0">\n  <channel>\n    <title>ToolForge</title>\n'
           f"    <link>{html_lib.escape(cfg.site_url)}/</link>\n"
           "    <description>Browser developer tools and reference lists</description>\n    <language>en</language>\n"
           f"    <lastBuildDate>{rfc(last)}</lastBuildDate>\n{items}  </channel>\n</rss>\n")

    audit = audit_dist(cfg)
    if gsc_errors:
        audit["errors"] = (gsc_errors + audit["errors"])[:20]
        audit["error_count"] += len(gsc_errors)
        audit["status"] = "FAIL"
    # IndexNow runs after deploy (python -m toolforge_engine.indexnow); a cache miss queues nothing (R-16)
    pending = sorted(changed) if cache_hit else []
    (hp.parent / "indexnow_pending.json").write_text(json.dumps(pending, indent=0) + "\n", encoding="utf-8")
    indexnow_res = f"queued:{len(pending)}" if cache_hit else "skipped(cache_miss)"
    result = {"build_date": today, "policy": policy, "changed_urls": len(changed), "cache_hit": cache_hit,
              "live_sitemap_urls": len(live),
              "indexnow": indexnow_res, "audit": audit}
    if audit["status"] != "PASS":
        print(json.dumps(result, indent=2, ensure_ascii=False))
        sys.exit(1)
    return result
