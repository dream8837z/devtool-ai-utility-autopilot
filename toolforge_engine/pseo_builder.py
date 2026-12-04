"""Recipe pages (80), family indexes, section hubs, home, and legal pages (D-05, D-06, D-09, D-10).

Recipe pages carry content that is unique to the recipe (cron: plain-language reading and next runs;
regex: code and a build-time test table; prompts: the placeholders to fill; HTTP: what to check and
the status class). Whether a page is indexed is decided later by ``index_policy`` (R-01, R-03).
"""
from __future__ import annotations

import re
from datetime import datetime

from .catalog import FAMILIES, FAMILY_BY_KEY, SECTION_BY_SLUG, SECTIONS, TOOL_BY_SLUG, TOOLS, fit, tools_in
from .config import ToolForgeConfig
from .cron_text import describe, next_runs
from .http_details import HEURISTIC_CACHEABLE, HTTP_DETAILS, HTTP_EXAMPLES, HTTP_EXTRA_CAUSE
from .downloads import RECIPES_ZIP_REL, recipes_count, recipes_zip_kb
from .recipe_checks import cron_test_table, regex_test_table
from .recipes_db import CRON_RECIPES, HTTP_CODES, PROMPT_RECIPES, REGEX_RECIPES
from .templates import Page, base_path, esc

# fixed example start time for "next runs" so the page only changes when the recipe does (R-16)
CRON_EXAMPLE_START = datetime(2026, 12, 1, 0, 0)


def _head(h1: str, lead: str) -> str:
    return f'<div class="page-head"><h1>{esc(h1)}</h1><p class="lead">{lead}</p></div>'


def _links(items: list[tuple[str, str]]) -> str:
    return '<ul class="link-list">' + "".join(f'<li><a href="{esc(u)}">{esc(t)}</a></li>' for t, u in items) + "</ul>"


def _neighbours(items: list, idx: int, k: int = 6) -> list:
    """k other items around idx (wraps), so every recipe gets a different related set and inbound links."""
    n = len(items)
    return [items[(idx + d) % n] for d in (1, 2, 3, -1, -2, -3)][:k]


def _family_crumbs(cfg: ToolForgeConfig, fam: str, current: str) -> list[tuple[str, str | None]]:
    bp = base_path(cfg)
    f = FAMILY_BY_KEY[fam]
    return [("Reference", f"{bp}/reference/"), (f["label"], f"{bp}/{f['dir']}/"), (current, None)]


def _tool_related(cfg: ToolForgeConfig, slugs: list[str]) -> list[tuple[str, str]]:
    bp = base_path(cfg)
    return [(f"{TOOL_BY_SLUG[s]['task']} tool", f"{bp}/tools/{s}.html") for s in slugs]


# ---------------------------------------------------------------- recipes


def build_cron_pages(cfg: ToolForgeConfig) -> list[Page]:
    bp = base_path(cfg)
    pages = []
    for idx, item in enumerate(CRON_RECIPES):
        expr = item["expr"]
        rel = f"cron/cron-{item['slug']}.html"
        title = fit(f"{item['title']} cron expression", f"Cron {expr}: {item['title']}", f"Cron schedule {expr}")
        runs = next_runs(expr, CRON_EXAMPLE_START, 5)
        rows = "".join(
            f'<tr><td>{d:%Y-%m-%d %H:%M}</td><td>{d:%A}</td></tr>' for d in runs
        )
        rel_items = [(r["title"], f"{bp}/cron/cron-{r['slug']}.html") for r in _neighbours(CRON_RECIPES, idx)]
        body = (
            _head(title, f"{esc(item['desc'])} {esc(item['use'])}")
            + '<section class="result" aria-label="Expression">'
            f'<p class="result__main"><code>{esc(expr)}</code></p><p>{esc(describe(expr))}</p></section>'
            '<div class="actions">'
            f'<button type="button" class="btn btn-primary" data-copy-text="{esc(expr)}">Copy expression</button>'
            f'<a class="btn btn-secondary" href="{bp}/tools/cron-expression-builder.html">Open in the cron explainer</a></div>'
            '<section class="sec" aria-labelledby="runs-t"><h2 id="runs-t">Next 5 runs</h2>'
            '<div class="table-wrap" tabindex="0" role="region" aria-label="Next 5 runs">'
            f"<table><caption>After {CRON_EXAMPLE_START:%Y-%m-%d %H:%M} UTC, an example start time</caption>"
            '<thead><tr><th scope="col">Time (UTC)</th><th scope="col">Day</th></tr></thead>'
            f"<tbody>{rows}</tbody></table></div></section>"
            '<section class="sec prose" aria-labelledby="use-t"><h2 id="use-t">Crontab and GitHub Actions</h2>'
            f'<pre class="code">{esc(expr)} /usr/bin/python3 /opt/jobs/job.py</pre>'
            f'<pre class="code">on:\n  schedule:\n    - cron: "{esc(expr)}"</pre>'
            "<p>GitHub Actions reads the schedule in UTC. Crontab uses the server time zone unless the file sets <code>CRON_TZ</code>.</p></section>"
            f'<section class="sec" aria-labelledby="chk-t"><h2 id="chk-t">Schedule check</h2>{cron_test_table(item)}</section>'
            f'<section class="sec" aria-labelledby="rel-t"><h2 id="rel-t">Related schedules</h2>{_links(rel_items)}</section>'
        )
        pages.append(Page(
            rel=rel, title=title,
            description=f"Cron expression {expr}: {describe(expr)} Next run times, crontab and GitHub Actions lines, and a build-time check.",
            body=body, kind="recipe", section="reference", family="cron",
            crumbs=_family_crumbs(cfg, "cron", title),
            related=_tool_related(cfg, ["cron-expression-builder", "json-formatter-validator", "regex-tester-cheatsheet"]),
        ))
    return pages


def build_regex_pages(cfg: ToolForgeConfig) -> list[Page]:
    bp = base_path(cfg)
    pages = []
    for idx, item in enumerate(REGEX_RECIPES):
        short = re.sub(r"\s*\(.*?\)", "", item["name"]).strip()
        rel = f"regex/regex-{item['slug']}.html"
        title = fit(f"Regex for {item['name']}", f"Regex for {short}", f"{short} regex")
        pat = item["pattern"]
        rel_items = [(r["name"], f"{bp}/regex/regex-{r['slug']}.html") for r in _neighbours(REGEX_RECIPES, idx)]
        js = f"const re = /{pat}/;\nconsole.log(re.test({item['sample']!r}));"
        py = f"import re\n\npattern = re.compile(r\"{pat}\")\nprint(bool(pattern.search({item['sample']!r})))"
        body = (
            _head(title, esc(item["note"]))
            + '<section class="result" aria-label="Pattern">'
            f'<pre class="out" id="rxP">{esc(pat)}</pre></section>'
            '<div class="actions"><button type="button" class="btn btn-primary" data-copy="rxP">Copy pattern</button>'
            f'<a class="btn btn-secondary" href="{bp}/tools/regex-tester-cheatsheet.html">Try it in the regex tester</a></div>'
            f'<section class="sec" aria-labelledby="tc-t"><h2 id="tc-t">Test cases</h2>{regex_test_table(item)}</section>'
            '<section class="sec prose" aria-labelledby="code-t"><h2 id="code-t">Use it in code</h2>'
            f'<p class="out-label">JavaScript</p><pre class="code">{esc(js)}</pre>'
            f'<p class="out-label">Python</p><pre class="code">{esc(py)}</pre></section>'
            f'<section class="sec" aria-labelledby="rel-t"><h2 id="rel-t">Related patterns</h2>{_links(rel_items)}</section>'
        )
        pages.append(Page(
            rel=rel, title=title,
            description=f"Regular expression for {short.lower()}. {item['note']} Includes JavaScript and Python code and test cases.",
            body=body, kind="recipe", section="reference", family="regex",
            crumbs=_family_crumbs(cfg, "regex", title),
            related=_tool_related(cfg, ["regex-tester-cheatsheet", "json-formatter-validator", "base64-url-hash-encoder"]),
        ))
    return pages


def build_prompt_pages(cfg: ToolForgeConfig) -> list[Page]:
    bp = base_path(cfg)
    pages = []
    for idx, item in enumerate(PROMPT_RECIPES):
        short = re.sub(r"\s*\(.*?\)", "", item["name"]).strip()
        rel = f"prompts/prompt-{item['slug']}.html"
        title = fit(f"{item['name']} prompt", f"{short} prompt", short)
        holders = list(dict.fromkeys(re.findall(r"\[([^\]]+)\]", item["prompt"])))
        fill = ("<ul>" + "".join(f"<li><code>[{esc(h)}]</code></li>" for h in holders) + "</ul>") if holders else \
            "<p>This template has no placeholders. Paste your material after it.</p>"
        rel_items = [(r["name"], f"{bp}/prompts/prompt-{r['slug']}.html") for r in _neighbours(PROMPT_RECIPES, idx)]
        body = (
            _head(title, f"Category: {esc(item['cat'])}. Replace the bracketed placeholders, then paste the prompt into the chat model you use.")
            + '<section class="result" aria-label="Prompt">'
            f'<pre class="out" id="prBox">{esc(item["prompt"])}</pre></section>'
            '<div class="actions"><button type="button" class="btn btn-primary" data-copy="prBox">Copy prompt</button>'
            f'<a class="btn btn-secondary" href="{bp}/tools/ai-prompt-optimizer.html">Edit in the prompt builder</a></div>'
            f'<section class="sec prose" aria-labelledby="ph-t"><h2 id="ph-t">Placeholders to fill</h2>{fill}</section>'
            f'<section class="sec" aria-labelledby="rel-t"><h2 id="rel-t">Related templates</h2>{_links(rel_items)}</section>'
        )
        pages.append(Page(
            rel=rel, title=title,
            description=f"Prompt template: {short}. Replace the placeholders and paste it into ChatGPT, Claude, or Gemini.",
            body=body, kind="recipe", section="reference", family="prompts",
            crumbs=_family_crumbs(cfg, "prompts", title),
            related=_tool_related(cfg, ["ai-prompt-optimizer", "markdown-html-converter", "seo-meta-og-generator"]),
        ))
    return pages


HTTP_CLASS = {
    "2": "Codes from 200 to 299 mean the server accepted the request. Problems with a 2xx response are usually in the body or the headers, not in the status itself.",
    "3": "Codes from 300 to 399 send the client somewhere else. Browsers follow them automatically; API clients may need a flag such as curl's <code>-L</code> to follow redirects.",
    "4": "Codes from 400 to 499 point at the request: the URL, the method, the headers, the body, or the credentials. Retrying the same request without a change gives the same answer.",
    "5": "Codes from 500 to 599 point at the server or something in front of it, such as a proxy or load balancer. Check server logs at the time of the request before changing the client.",
}


def _http_detail(code: str) -> str:
    """D-05: causes, fixes by server, client handling, and a facts table written for this one code."""
    d = HTTP_DETAILS.get(code)
    if not d:
        return ""
    facts = [("Defined in", d["spec"]), ("Cacheable by default", "Yes" if code in HEURISTIC_CACHEABLE else "No, only with explicit cache headers"),
             ("Retry automatically", d["retry"])]
    return (
        f'<section class="sec prose" aria-labelledby="why-t"><h2 id="why-t">Common causes of {code}</h2><ul>'
        + "".join(f"<li>{c}</li>" for c in [*d["causes"], HTTP_EXTRA_CAUSE.get(code, "")] if c) + "</ul></section>"
        f'<section class="sec prose" aria-labelledby="srv-t"><h2 id="srv-t">Fixes by server and setup</h2><ul>'
        + "".join(f"<li><strong>{esc(w)}.</strong> {t}</li>" for w, t in d["fixes"]) + "</ul></section>"
        f'<section class="sec prose" aria-labelledby="cli-t"><h2 id="cli-t">Handling {code} in client code</h2><p>{d["client"]}</p>'
        + (f'<p>An example response:</p><pre class="code">{esc(HTTP_EXAMPLES[code])}</pre>' if code in HTTP_EXAMPLES else "")
        +        '<div class="table-wrap"><table><caption class="sr-only">Facts about this status code</caption><tbody>'
        + "".join(f'<tr><th scope="row">{esc(k)}</th><td>{esc(v)}</td></tr>' for k, v in facts) + "</tbody></table></div></section>"
    )


def build_http_pages(cfg: ToolForgeConfig) -> list[Page]:
    bp = base_path(cfg)
    pages = []
    for idx, item in enumerate(HTTP_CODES):
        short = re.sub(r"\s*\(.*?\)", "", item["name"]).strip()
        rel = f"http/http-{item['slug']}.html"
        title = fit(f"HTTP {item['code']} {item['name']}: causes and fixes", f"HTTP {item['code']} {short}: causes and fixes",
                    f"HTTP {item['code']} {short}")
        rel_items = [(f"HTTP {r['code']} {r['name']}", f"{bp}/http/http-{r['slug']}.html") for r in _neighbours(HTTP_CODES, idx)]
        curl = f'curl -s -o /dev/null -w "%{{http_code}}\\n" https://example.com/path\ncurl -i https://example.com/path'
        body = (
            _head(f"HTTP {item['code']} {item['name']}", esc(item["meaning"]))
            + f'<section class="sec prose" aria-labelledby="fix-t"><h2 id="fix-t">What to check first</h2><p>{esc(item["fix"])}</p></section>'
            + _http_detail(item["code"])
            + '<section class="sec prose" aria-labelledby="see-t"><h2 id="see-t">See the status yourself</h2>'
            f'<pre class="code">{esc(curl)}</pre><p>The first command prints only the status code. The second prints the response headers, '
            "where <code>Location</code>, <code>Retry-After</code>, and <code>WWW-Authenticate</code> often explain the code.</p></section>"
            f'<section class="sec prose" aria-labelledby="cls-t"><h2 id="cls-t">The {item["code"][0]}xx class</h2><p>{HTTP_CLASS.get(item["code"][0], "")}</p></section>'
            f'<section class="sec" aria-labelledby="rel-t"><h2 id="rel-t">Other status codes</h2>{_links(rel_items)}</section>'
        )
        pages.append(Page(
            rel=rel, title=title,
            description=f"HTTP {item['code']} {short}: {item['meaning']} What to check first and how to see the status with curl.",
            body=body, kind="recipe", section="reference", family="http",
            crumbs=_family_crumbs(cfg, "http", f"HTTP {item['code']}"),
            related=_tool_related(cfg, ["json-formatter-validator", "jwt-decoder-inspector", "utm-campaign-builder"]),
        ))
    return pages


# ---------------------------------------------------------------- hubs


def _card(cfg: ToolForgeConfig, cid: str, href: str, title: str, desc: str, tag: str) -> str:
    # Accessible name = title + description + tag, in visual order. A title-only name fails WCAG 2.5.3
    # (axe label-content-name-mismatch, serious -> L-14), because the whole card is the link's visible label.
    # aria-describedby is dropped: the description is already part of the name and would be read twice.
    # The spaces between spans keep the visible text word-separated (axe joins inline text nodes as-is);
    # .card is a flex column, so they do not affect layout.
    return (f'<a class="card card--tool" href="{esc(href)}" aria-labelledby="{cid}-t {cid}-d {cid}-g">'
            f'<span class="card__title" id="{cid}-t">{esc(title)}</span> '
            f'<span class="card__desc" id="{cid}-d">{esc(desc)}</span> '
            f'<span class="tag" id="{cid}-g">{esc(tag)}</span></a>')


TAG = {"validate": "Validate", "encode": "Encode", "generate": "Generate", "seo": "Content", "reference": "Reference"}


def _tool_cards(cfg: ToolForgeConfig, section: str) -> str:
    bp = base_path(cfg)
    return '<div class="card-grid card-grid--compact">' + "".join(
        _card(cfg, f"c-{t['slug']}", f"{bp}/tools/{t['slug']}.html", t["card"], t["card_desc"], TAG[section])
        for t in tools_in(section)
    ) + "</div>"


def _family_cards(cfg: ToolForgeConfig) -> str:
    bp = base_path(cfg)
    return '<div class="card-grid card-grid--compact">' + "".join(
        _card(cfg, f"f-{f['key']}", f"{bp}/{f['dir']}/", f["card"], f["card_desc"], "Reference") for f in FAMILIES
    ) + "</div>"


def _download_box(cfg: ToolForgeConfig) -> str:
    bp = base_path(cfg)
    return (
        '<div class="download">'
        f'<p class="title">Free download: {recipes_count()} recipes as text files (ZIP, {recipes_zip_kb()}KB)</p>'
        "<p>Cron schedules, regex patterns with test strings, prompt templates, and HTTP status notes in four plain-text files. No sign-up.</p>"
        f'<a class="btn btn-secondary" href="{bp}/{RECIPES_ZIP_REL}" download>Download the ZIP</a></div>'
    )


SECTION_PROSE = {
    "validate": [
        "Start with the JSON formatter when an API response or a config file will not parse: it shows the line and column of the first error. Use the regex tester when a pattern matches too much or too little, because it lists every match with its position. Use the cron explainer before you commit a schedule, since it shows the next five run times in UTC and in your own time zone.",
    ],
    "encode": [
        "Use the encoder when you need to put text into a URL, a data URL, or a header, or when you want a SHA-256 checksum to compare two files or strings. Use the JWT decoder when a login works in one place and fails in another: the expiry and issue times in the payload often explain an HTTP 401. Neither tool sends your input anywhere, but treat production tokens as secrets anyway.",
    ],
    "generate": [
        "The UUID and password generator uses the browser's secure random source, so the values are suitable for database keys, test fixtures, and new account passwords. The prompt builder does not call any model; it lays out a prompt in a fixed structure and estimates its length in tokens so you can keep long instructions under a model's limit.",
    ],
    "seo": [
        "Check a page title and description against search result limits before you publish, and copy the canonical and Open Graph tags in one step. Tag outbound campaign links with UTM parameters so analytics separates newsletter, partner, and social traffic. Convert Markdown notes to HTML when a CMS or email tool accepts only HTML.",
    ],
}


def build_section_hubs(cfg: ToolForgeConfig) -> list[Page]:
    bp = base_path(cfg)
    pages = []
    for s in SECTIONS:
        if s["slug"] == "reference":
            body = (
                _head(s["h1"], esc(s["lead"]))
                + '<section class="sec" aria-labelledby="fam-t"><h2 id="fam-t">Recipe lists</h2>' + _family_cards(cfg) + "</section>"
                + '<section class="sec prose" aria-labelledby="how-t"><h2 id="how-t">How the recipes are checked</h2>'
                "<p>Every cron recipe carries one time it must run at and one it must skip, and every regex recipe one string it must match "
                "and one it must not. The site build runs those checks with Python and stops if any of them fails, so a page never shows a "
                "pattern that disagrees with its own example. Prompt templates and HTTP notes are reviewed by hand.</p></section>"
                + f'<section class="sec" aria-labelledby="dl-t"><h2 id="dl-t">Download</h2>{_download_box(cfg)}</section>'
            )
        else:
            more = _links([(f"{t['task']} tool", f"{bp}/tools/{t['slug']}.html") for t in tools_in(s["slug"])])
            body = (
                _head(s["h1"], esc(s["lead"]))
                + f'<section class="sec" aria-labelledby="tools-t"><h2 id="tools-t">Tools</h2>{_tool_cards(cfg, s["slug"])}</section>'
                + '<section class="sec prose" aria-labelledby="pick-t"><h2 id="pick-t">Which tool to use</h2>'
                + "".join(f"<p>{p}</p>" for p in SECTION_PROSE[s["slug"]]) + "</section>"
                + f'<section class="sec" aria-labelledby="all-t"><h2 id="all-t">All {esc(s["label"])} tools</h2>{more}</section>'
            )
        pages.append(Page(
            rel=f"{s['slug']}/index.html", title=s["title"], description=s["desc"], body=body, kind="hub",
            section=s["slug"], crumbs=[(s["label"], None)],
        ))
    return pages


def build_family_indexes(cfg: ToolForgeConfig, recipe_pages: list[Page]) -> list[Page]:
    bp = base_path(cfg)
    pages = []
    for f in FAMILIES:
        items = [(p.title, f"{bp}/{p.rel}") for p in recipe_pages if p.family == f["key"]]
        tool = TOOL_BY_SLUG[f["tool"]]
        body = (
            _head(f["h1"], esc(f["lead"]))
            + f'<section class="sec" aria-labelledby="list-t"><h2 id="list-t">All {len(items)} {esc(f["label"].lower())}</h2>{_links(items)}</section>'
            + '<section class="sec prose" aria-labelledby="tool-t"><h2 id="tool-t">Need something else?</h2>'
            f'<p>Use the <a href="{bp}/tools/{tool["slug"]}.html">{esc(tool["task"].lower())} tool</a> to work with your own input.</p></section>'
        )
        pages.append(Page(
            rel=f"{f['dir']}/index.html", title=f"{f['h1']} list", description=f["lead"][:155], body=body, kind="family",
            section="reference", crumbs=[("Reference", f"{bp}/reference/"), (f["label"], None)],
        ))
    return pages


# ---------------------------------------------------------------- home + legal


HERO = "Format, validate, and decode developer data in your browser"


def build_core_pages(cfg: ToolForgeConfig) -> list[Page]:
    bp = base_path(cfg)
    popular = ["json-formatter-validator", "regex-tester-cheatsheet", "cron-expression-builder", "jwt-decoder-inspector"]
    cards = '<div class="card-grid card-grid--compact">' + "".join(
        _card(cfg, f"c-{t}", f"{bp}/tools/{t}.html", TOOL_BY_SLUG[t]["card"], TOOL_BY_SLUG[t]["card_desc"],
              TAG[TOOL_BY_SLUG[t]["section"]]) for t in popular) + "</div>"
    groups = "".join(
        f'<h3 id="h-{s["slug"]}"><a href="{bp}/{s["slug"]}/">{esc(s["label"])}</a></h3>'
        + _links([(f"{t['task']} tool", f"{bp}/tools/{t['slug']}.html") for t in tools_in(s["slug"])])
        for s in SECTIONS if s["slug"] != "reference"
    )
    secs = (f'<section class="sec" aria-labelledby="h-pop"><h2 id="h-pop">Most used</h2>{cards}</section>'
            f'<section class="sec tool-index" aria-labelledby="h-all"><h2 id="h-all">All tools by section</h2>{groups}</section>')
    idx_body = (
        f'<div class="page-head"><h1>{HERO}</h1><p class="lead">Paste JSON, a token, a cron schedule, or a pattern and get an answer on the same page. '
        "The tools run in your browser, so what you paste stays on your device.</p></div>"
        + secs
        + '<section class="sec" aria-labelledby="h-ref"><h2 id="h-ref">Reference</h2>' + _family_cards(cfg)
        + f'<p><a class="btn btn-ghost" href="{bp}/reference/">All reference lists</a></p></section>'
        + f'<section class="sec" aria-labelledby="h-dl"><h2 id="h-dl">Download</h2>{_download_box(cfg)}</section>'
    )
    about = (
        _head("About ToolForge", "ToolForge is a set of small developer tools and reference lists that run in your browser.")
        + '<section class="sec prose"><p>The tools format and validate JSON, test regular expressions, explain cron schedules, decode tokens, '
        "and prepare meta tags and campaign links. They are plain HTML and JavaScript; nothing you type is uploaded.</p>"
        "<p>ToolForge is run by FinToolLab, which also publishes Korean personal finance calculators and the WealthStack savings calculators.</p></section>"
        '<section class="sec prose" id="affiliate" aria-labelledby="aff-t"><h2 id="aff-t">Affiliate links and ads</h2>'
        "<p>Pages may show Google AdSense ads. When a page links to a paid product through an affiliate program, the link is marked and the "
        "disclosure appears above it. Affiliate links do not change what we recommend or the price you pay.</p></section>"
        '<section class="sec prose" id="contact" aria-labelledby="ct-t"><h2 id="ct-t">Contact</h2>'
        '<p>Send questions and corrections through the <a href="/contact.html">FinToolLab contact page</a>.</p></section>'
    )
    privacy = (
        _head("Privacy policy", "What ToolForge collects and what stays in your browser.")
        + '<section class="sec prose"><p>The tools run in your browser. JSON, tokens, patterns, prompts, and other input you type are not sent to any server.</p>'
        "<p>Your light or dark theme choice is saved in your browser's local storage under the key <code>ygg-theme</code>.</p>"
        "<p>Pages that show ads load Google AdSense, which may use cookies to show and measure ads. If analytics is turned on, Google Analytics 4 "
        "records page views and tool use without the text you type, with consent defaults set to denied in the EEA, the UK, and Switzerland. "
        'You can manage ad personalization at <a href="https://adssettings.google.com/">Google Ad Settings</a>.</p></section>'
    )
    disclaimer = (
        _head("Disclaimer", "Use the tools and recipes with care.")
        + '<section class="sec prose"><p>Code snippets, cron schedules, regular expressions, and prompt templates are provided as examples without warranty. '
        "Test them in your own environment before you use them in production. The JWT decoder does not verify signatures.</p></section>"
    )
    terms = (
        _head("Terms of use", "The rules for using ToolForge.")
        + '<section class="sec prose"><p>You may use the tools and copy the recipes for personal and commercial work. The site is provided as is, '
        "and we may change or remove tools at any time.</p></section>"
    )
    terms_link = f'<section class="sec prose"><p>See also the <a href="{bp}/terms.html">terms of use</a>.</p></section>'
    about += terms_link
    privacy += terms_link
    disclaimer += terms_link
    legal = [
        ("about.html", "About ToolForge", "What ToolForge is, who runs it, and how affiliate links and ads are handled.", about),
        ("privacy.html", "Privacy policy", "ToolForge tools run in your browser. What is stored locally and which third-party services may load.", privacy),
        ("disclaimer.html", "Disclaimer", "The code snippets, schedules, patterns, and prompts on ToolForge are examples without warranty.", disclaimer),
        ("terms.html", "Terms of use", "Terms for using the ToolForge developer tools and reference lists.", terms),
    ]
    pages = [Page(
        rel="index.html", title="Developer tools for JSON, regex, and cron",
        description="Format and validate JSON, test regex, read cron schedules, and decode JWTs in your browser. Plus tested cron and regex recipes.",
        body=idx_body, kind="home",
    )]
    for rel, title, desc, body in legal:
        pages.append(Page(rel=rel, title=title, description=desc, body=body, kind="legal", crumbs=[(title, None)]))
    return pages
