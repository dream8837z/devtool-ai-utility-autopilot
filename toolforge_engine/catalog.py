"""Site sections (D-05, plan 3.3 subnav) and the tool catalogue shared by every builder.

The subnav lists the four section hubs plus ``/reference/``; each tool and recipe family belongs to
exactly one section, which drives the breadcrumb, ``aria-current`` and the related links.
"""
from __future__ import annotations

SECTIONS: list[dict[str, str]] = [
    {
        "slug": "validate",
        "label": "Validate & Format",
        "h1": "Validate and format developer data",
        "title": "JSON, regex, and cron validator tools",
        "lead": "Paste JSON, a regular expression, or a cron schedule and see right away whether it is valid and what it does.",
        "desc": "Check JSON syntax, test regular expressions against sample text, and read cron schedules in plain words. Everything runs in your browser.",
    },
    {
        "slug": "encode",
        "label": "Encode & Decode",
        "h1": "Encode and decode tokens and text",
        "title": "Base64, URL, and JWT encoder tools",
        "lead": "Turn text into Base64, URL-safe strings, or a SHA-256 hash, and read the claims inside a JSON Web Token.",
        "desc": "Encode text to Base64 and URL form, hash it with SHA-256, and decode JWT headers and claims without sending them anywhere.",
    },
    {
        "slug": "generate",
        "label": "Generate",
        "h1": "Generate IDs, passwords, and prompts",
        "title": "UUID, password, and prompt generator tools",
        "lead": "Create random UUIDs and passwords with the Web Crypto API, or assemble a structured prompt for a language model.",
        "desc": "Generate UUID v4 values and strong passwords with the Web Crypto API, and build structured prompts with a token estimate.",
    },
    {
        "slug": "seo",
        "label": "SEO & Content",
        "h1": "Prepare pages, links, and content",
        "title": "Meta tag, UTM, and Markdown tools",
        "lead": "Check title and description length, tag campaign links for analytics, and turn Markdown into HTML you can paste.",
        "desc": "Write meta and Open Graph tags with length checks, build UTM campaign links, and convert Markdown to HTML with a preview.",
    },
    {
        "slug": "reference",
        "label": "Reference",
        "h1": "Reference: cron, regex, prompts, HTTP",
        "title": "Cron, regex, prompt, and HTTP reference",
        "lead": "Copy a tested cron schedule or regular expression, start from a prompt template, or look up what an HTTP status code means.",
        "desc": "Tested cron schedules and regular expressions, prompt templates with placeholders, and HTTP status codes with common causes and fixes.",
    },
]
SECTION_BY_SLUG = {s["slug"]: s for s in SECTIONS}

# slug -> metadata. ``rel`` keeps the published URL (no renames). Card copy follows L-09 compact limits
# (title <= 10, description <= 18 characters).
TOOLS: list[dict[str, str]] = [
    {"slug": "json-formatter-validator", "section": "validate", "task": "JSON formatter and validator",
     "card": "JSON", "card_desc": "Format, validate", "app": "ToolForge JSON formatter"},
    {"slug": "regex-tester-cheatsheet", "section": "validate", "task": "Regex tester",
     "card": "Regex", "card_desc": "Test live matches", "app": "ToolForge regex tester"},
    {"slug": "cron-expression-builder", "section": "validate", "task": "Cron expression explainer",
     "card": "Cron", "card_desc": "Explain schedules", "app": "ToolForge cron explainer"},
    {"slug": "jwt-decoder-inspector", "section": "encode", "task": "JWT decoder",
     "card": "JWT", "card_desc": "Read token claims", "app": "ToolForge JWT decoder"},
    {"slug": "base64-url-hash-encoder", "section": "encode", "task": "Base64, URL, and SHA-256 encoder",
     "card": "Base64", "card_desc": "Encode and hash", "app": "ToolForge encoder"},
    {"slug": "uuid-password-generator", "section": "generate", "task": "UUID and password generator",
     "card": "UUID", "card_desc": "IDs and passwords", "app": "ToolForge UUID and password generator"},
    {"slug": "ai-prompt-optimizer", "section": "generate", "task": "AI prompt builder",
     "card": "Prompt", "card_desc": "Structure a prompt", "app": "ToolForge prompt builder"},
    {"slug": "seo-meta-og-generator", "section": "seo", "task": "Meta and Open Graph tag",
     "card": "Meta tags", "card_desc": "Check title length", "app": "ToolForge meta tag generator"},
    {"slug": "utm-campaign-builder", "section": "seo", "task": "UTM campaign link",
     "card": "UTM links", "card_desc": "Tag campaign URLs", "app": "ToolForge UTM builder"},
    {"slug": "markdown-html-converter", "section": "seo", "task": "Markdown to HTML converter",
     "card": "Markdown", "card_desc": "Preview as HTML", "app": "ToolForge Markdown converter"},
]
TOOL_BY_SLUG = {t["slug"]: t for t in TOOLS}

# recipe families live under Reference; each has an index page at /<dir>/
FAMILIES: list[dict[str, str]] = [
    {"key": "cron", "dir": "cron", "label": "Cron schedules", "card": "Schedules", "card_desc": "20 cron recipes",
     "h1": "Cron schedule recipes", "tool": "cron-expression-builder",
     "lead": "Twenty common schedules with the expression, the next runs, and a build-time check that the expression fires when it should."},
    {"key": "regex", "dir": "regex", "label": "Regex patterns", "card": "Patterns", "card_desc": "20 tested patterns",
     "h1": "Regular expression patterns", "tool": "regex-tester-cheatsheet",
     "lead": "Twenty patterns for forms and text clean-up, each checked at build time against one string that must match and one that must not."},
    {"key": "prompts", "dir": "prompts", "label": "Prompt templates", "card": "Prompts", "card_desc": "20 templates",
     "h1": "Prompt templates", "tool": "ai-prompt-optimizer",
     "lead": "Twenty prompt templates for engineering, writing, and analysis. Replace the bracketed placeholders before you run them."},
    {"key": "http", "dir": "http", "label": "HTTP status codes", "card": "HTTP codes", "card_desc": "Causes and fixes",
     "h1": "HTTP status codes", "tool": "json-formatter-validator",
     "lead": "Twenty status codes you meet in APIs and on static hosting, with what each one means and where to look first."},
]
FAMILY_BY_KEY = {f["key"]: f for f in FAMILIES}


def tools_in(section: str) -> list[dict[str, str]]:
    return [t for t in TOOLS if t["section"] == section]


def fit(*candidates: str, limit: int = 48) -> str:
    """First candidate within ``limit`` characters (L-10 EN title 60 minus ' | ToolForge'), else cut at a word."""
    for c in candidates:
        if len(c) <= limit:
            return c
    words = candidates[-1].split()
    out = ""
    for w in words:
        if len(out) + len(w) + 1 > limit:
            break
        out = f"{out} {w}".strip()
    return out
