"""Build-time checks for recipe samples (D-04).

Every regex recipe carries a positive sample (``sample``) and a negative sample
(``neg``); every cron recipe carries a time it fires at (``fires``) and a time it
skips (``skips``, ``None`` only for the every-minute schedule). The same helpers
render the per-page test table and back ``tests/test_recipes.py``, so a recipe
whose samples disagree with its pattern fails the build instead of shipping.
"""
from __future__ import annotations

import html
import re
from datetime import datetime

_CRON_RANGES = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))
_CRON_FIELD_RE = re.compile(r"^(\*|\d+(-\d+)?)(/\d+)?$")


def _expand_field(field: str, lo: int, hi: int) -> set[int]:
    values: set[int] = set()
    for part in field.split(","):
        if not _CRON_FIELD_RE.match(part):
            raise ValueError(f"invalid cron field part: {part!r}")
        base, _, step_s = part.partition("/")
        step = int(step_s) if step_s else 1
        if step < 1:
            raise ValueError(f"invalid cron step: {part!r}")
        if base == "*":
            start, end = lo, hi
        elif "-" in base:
            a, b = base.split("-")
            start, end = int(a), int(b)
        else:
            start = int(base)
            end = hi if step_s else start
        if start < lo or end > hi or start > end:
            raise ValueError(f"cron value out of range: {part!r} not in {lo}-{hi}")
        values.update(range(start, end + 1, step))
    return values


def parse_cron(expr: str) -> list[set[int]]:
    fields = expr.split()
    if len(fields) != 5:
        raise ValueError(f"cron expression needs 5 fields, got {len(fields)}: {expr!r}")
    parsed = [_expand_field(f, lo, hi) for f, (lo, hi) in zip(fields, _CRON_RANGES)]
    if 7 in parsed[4]:
        parsed[4].add(0)
    return parsed


def cron_matches(expr: str, when: datetime) -> bool:
    """True when the 5-field cron expression fires at minute ``when``."""
    minute, hour, dom, month, dow = parse_cron(expr)
    fields = expr.split()
    cron_dow = (when.weekday() + 1) % 7  # Python Monday=0 -> cron Sunday=0
    dom_ok = when.day in dom
    dow_ok = cron_dow in dow
    dom_star, dow_star = fields[2] == "*", fields[4] == "*"
    if dom_star or dow_star:
        day_ok = dom_ok and dow_ok
    else:  # Vixie cron: either restricted day field may match
        day_ok = dom_ok or dow_ok
    return when.minute in minute and when.hour in hour and when.month in month and day_ok


def parse_sample_time(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d %H:%M")


def regex_cases(item: dict) -> list[tuple[str, bool, bool]]:
    """(input, expected_match, actual_match) for a regex recipe."""
    rx = re.compile(item["pattern"])
    return [
        (item["sample"], True, rx.search(item["sample"]) is not None),
        (item["neg"], False, rx.search(item["neg"]) is not None),
    ]


def cron_cases(item: dict) -> list[tuple[str, bool, bool]]:
    """(time, expected_fire, actual_fire) for a cron recipe."""
    cases = [(item["fires"], True, cron_matches(item["expr"], parse_sample_time(item["fires"])))]
    if item.get("skips"):
        cases.append((item["skips"], False, cron_matches(item["expr"], parse_sample_time(item["skips"]))))
    return cases


def _table(caption: str, head: tuple[str, str, str], rows: list[tuple[str, bool, bool]], yes: str, no: str, slug: str) -> str:
    bad = [r for r in rows if r[1] != r[2]]
    if bad:
        raise ValueError(f"recipe {slug}: sample check failed {bad}")
    body = "".join(
        f"<tr><td><code>{html.escape(v)}</code></td><td>{yes if exp else no}</td>"
        f"<td>{'Pass' if exp == act else 'Fail'}</td></tr>"
        for v, exp, act in rows
    )
    return (
        f'<div class="table-wrap" tabindex="0" role="region" aria-label="{html.escape(caption)}">'
        f"<table><caption>{html.escape(caption)}</caption>"
        f"<thead><tr><th scope=\"col\">{head[0]}</th><th scope=\"col\">{head[1]}</th><th scope=\"col\">{head[2]}</th></tr></thead>"
        f"<tbody>{body}</tbody></table></div>"
    )


def regex_test_table(item: dict) -> str:
    return _table(
        "Test cases, checked with Python re at build time",
        ("Input", "Expected", "Result"),
        regex_cases(item),
        "Match",
        "No match",
        item["slug"],
    )


def cron_test_table(item: dict) -> str:
    return _table(
        "Schedule check, evaluated at build time",
        ("Time (UTC)", "Expected", "Result"),
        cron_cases(item),
        "Runs",
        "Does not run",
        item["slug"],
    )
