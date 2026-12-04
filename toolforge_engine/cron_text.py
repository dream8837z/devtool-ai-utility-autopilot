"""Plain-language cron description and next run times (D-05 cron family, same wording as the cron tool JS)."""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from .recipe_checks import parse_cron

MON = ["", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
       "November", "December"]
DOW = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_STEP = re.compile(r"^\*/(\d+)$")


def _list(items: list[str]) -> str:
    if len(items) < 3:
        return " and ".join(items)
    return ", ".join(items[:-1]) + ", and " + items[-1]


def describe(expr: str) -> str:
    r = expr.split()
    v = [sorted(s) for s in parse_cron(expr)]
    v[4] = sorted({0 if x == 7 else x for x in v[4]})
    if r[0] == "*" and r[1] == "*":
        t = "Every minute"
    elif _STEP.match(r[0]) and r[1] == "*":
        t = f"Every {_STEP.match(r[0]).group(1)} minutes"
    elif r[0].isdigit() and r[1] == "*":
        t = "Every hour, on the hour" if r[0] == "0" else f"Every hour at minute {r[0]}"
    elif r[0].isdigit() and _STEP.match(r[1]):
        t = f"Every {_STEP.match(r[1]).group(1)} hours" + ("" if r[0] == "0" else f" at minute {r[0]}")
    elif len(v[0]) * len(v[1]) <= 4 and r[0] != "*" and r[1] != "*":
        t = "At " + _list([f"{h:02d}:{m:02d}" for h in v[1] for m in v[0]])
    else:
        t = f"At minute {r[0]} past hour {r[1]}"
    d = ""
    if r[2] != "*" and r[4] != "*":
        d = f"on day {_list([str(x) for x in v[2]])} of the month or on {_list([DOW[x] for x in v[4]])}"
    elif r[4] != "*":
        m = re.match(r"^(\d)-(\d)$", r[4])
        d = f"{DOW[int(m.group(1))]} through {DOW[int(m.group(2))]}" if m else "on " + _list([DOW[x] for x in v[4]])
    elif r[2] != "*":
        d = f"on day {_list([str(x) for x in v[2]])} of the month"
    elif t.startswith("At "):
        d = "every day"
    mo = "" if r[3] == "*" else "in " + _list([MON[x] for x in v[3]])
    return ", ".join(x for x in (t, d, mo) if x) + "."


def next_runs(expr: str, start: datetime, n: int = 5) -> list[datetime]:
    """Next ``n`` UTC run times strictly after ``start`` (naive UTC)."""
    r = expr.split()
    minute, hour, dom, month, dow = parse_cron(expr)
    out: list[datetime] = []
    day = datetime(start.year, start.month, start.day)
    for _ in range(366 * 5):
        if day.month in month:
            dm = day.day in dom
            dw = ((day.weekday() + 1) % 7) in dow
            ok = (dm and dw) if (r[2] == "*" or r[4] == "*") else (dm or dw)
            if ok:
                for h in sorted(hour):
                    for m in sorted(minute):
                        at = day + timedelta(hours=h, minutes=m)
                        if at > start:
                            out.append(at)
                            if len(out) == n:
                                return out
        day += timedelta(days=1)
    return out
