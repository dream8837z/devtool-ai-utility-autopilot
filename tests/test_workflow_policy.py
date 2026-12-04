"""Workflow policy (plan 7.4, 7.6, CI-4): every automatic job has the AUTOPILOT_PAUSED kill switch,
every workflow uses its own concurrency group with cancel-in-progress false, and every job has
timeout-minutes <= 90.

Standard library only: CI runs this with a bare setup-python (no pip install), so the workflow
files are read by a small indentation-based parser instead of PyYAML.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WF_DIR = ROOT / ".github" / "workflows"
KILL = "vars.AUTOPILOT_PAUSED != 'true'"
MAX_TIMEOUT = 90


def _scalar(raw: str):
    """Plain YAML scalar: strip inline comment and quotes; ints and true/false are typed."""
    v = raw.strip()
    if v[:1] in ("'", '"'):
        q = v[0]
        end = v.find(q, 1)
        while q == "'" and end != -1 and v[end + 1:end + 2] == "'":
            end = v.find(q, end + 2)
        return v[1:end].replace("''", "'") if q == "'" else v[1:end]
    v = re.split(r"\s#", v, maxsplit=1)[0].strip()
    if v in ("true", "false"):
        return v == "true"
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    return v


_KEY = re.compile(r"^( *)([A-Za-z0-9_.-]+):(?:\s+(.*))?$")


def parse_workflow(text: str) -> dict:
    """Extract top-level `concurrency` (scalar keys) and `jobs` (each job's scalar keys).

    Only what the policy needs; nested blocks under a job (steps, env, ...) are skipped.
    """
    wf: dict = {}
    section = None
    job = None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = _KEY.match(line)
        indent = len(line) - len(line.lstrip(" "))
        if indent == 0:
            job = None
            section = m.group(2) if m else None
            if section in ("concurrency", "jobs"):
                rest = (m.group(3) or "").strip()
                if section == "concurrency" and rest and not rest.startswith("#"):
                    wf["concurrency"] = _scalar(rest)  # e.g. `concurrency: pages`
                else:
                    wf.setdefault(section, {})
            continue
        if not m:
            continue
        key, rest = m.group(2), m.group(3)
        if section == "concurrency" and indent == 2 and isinstance(wf.get("concurrency"), dict):
            wf["concurrency"][key] = _scalar(rest or "")
        elif section == "jobs" and indent == 2:
            job = wf["jobs"].setdefault(key, {})
        elif section == "jobs" and indent == 4 and job is not None and rest:
            job[key] = _scalar(rest)
    return wf


def load(path: Path) -> dict:
    return parse_workflow(path.read_text(encoding="utf-8"))


def violations(name: str, wf: dict) -> list[str]:
    out: list[str] = []
    conc = wf.get("concurrency")
    if not isinstance(conc, dict) or conc.get("group") != "${{ github.workflow }}":
        out.append(f"{name}: concurrency.group must be '${{{{ github.workflow }}}}'")
    elif conc.get("cancel-in-progress") is not False:
        out.append(f"{name}: concurrency.cancel-in-progress must be false")
    jobs = wf.get("jobs") or {}
    if not jobs:
        out.append(f"{name}: no jobs")
    for jid, job in jobs.items():
        cond = str(job.get("if", ""))
        if KILL not in cond:
            out.append(f"{name}:{jid}: missing kill switch `if: {KILL}`")
        t = job.get("timeout-minutes")
        if not isinstance(t, int) or isinstance(t, bool) or not 0 < t <= MAX_TIMEOUT:
            out.append(f"{name}:{jid}: timeout-minutes must be an int in 1..{MAX_TIMEOUT}, got {t!r}")
    return out


def workflows() -> list[Path]:
    return sorted(list(WF_DIR.glob("*.yml")) + list(WF_DIR.glob("*.yaml")))


class TestWorkflowPolicy(unittest.TestCase):
    def test_workflows_exist(self) -> None:
        self.assertTrue(workflows(), "no workflow files found")

    def test_all_workflows_follow_policy(self) -> None:
        problems = [v for p in workflows() for v in violations(p.name, load(p))]
        self.assertEqual(problems, [])

    def test_checker_rejects_violations(self) -> None:
        bad = {
            "concurrency": {"group": "pages", "cancel-in-progress": True},
            "jobs": {"a": {"runs-on": "ubuntu-latest"}, "b": {"if": KILL, "timeout-minutes": 120}},
        }
        v = violations("bad.yml", bad)
        self.assertTrue(any("concurrency.group" in x for x in v))
        self.assertTrue(any("a: missing kill switch" in x for x in v))
        self.assertTrue(any("a: timeout-minutes" in x for x in v))
        self.assertTrue(any("b: timeout-minutes" in x for x in v))
        bad2 = {"concurrency": {"group": "${{ github.workflow }}", "cancel-in-progress": True},
                "jobs": {"a": {"if": KILL, "timeout-minutes": 15}}}
        self.assertEqual(violations("bad2.yml", bad2), ["bad2.yml: concurrency.cancel-in-progress must be false"])
        good = {"concurrency": {"group": "${{ github.workflow }}", "cancel-in-progress": False},
                "jobs": {"a": {"if": KILL, "timeout-minutes": 90}}}
        self.assertEqual(violations("good.yml", good), [])

    def test_parser_reads_policy_fields(self) -> None:
        text = (
            "name: x\non:\n  push:\n    branches: [main]\n"
            "concurrency:\n  group: ${{ github.workflow }}\n  cancel-in-progress: false  # keep\n"
            "jobs:\n  a:\n    if: vars.AUTOPILOT_PAUSED != 'true'\n    runs-on: ubuntu-latest\n"
            "    timeout-minutes: 15\n    env:\n      timeout-minutes: 999\n    steps:\n"
            "      - run: echo hi\n  b:\n    runs-on: ubuntu-latest\n    timeout-minutes: \"120\"\n"
        )
        wf = parse_workflow(text)
        self.assertEqual(wf["concurrency"], {"group": "${{ github.workflow }}", "cancel-in-progress": False})
        self.assertEqual(wf["jobs"]["a"], {"if": KILL, "runs-on": "ubuntu-latest", "timeout-minutes": 15})
        v = violations("x.yml", wf)
        self.assertTrue(any("b: missing kill switch" in x for x in v))
        self.assertTrue(any("b: timeout-minutes" in x for x in v))
        self.assertFalse(any(":a:" in x for x in v))
        self.assertEqual(violations("c.yml", parse_workflow("concurrency: pages\njobs:\n  a:\n"
                                                          "    if: " + KILL + "\n    timeout-minutes: 5\n")),
                         ["c.yml: concurrency.group must be '${{ github.workflow }}'"])

    def test_no_third_party_imports(self) -> None:
        src = Path(__file__).read_text(encoding="utf-8")
        self.assertNotRegex(src, r"(?m)^\s*(import|from)\s+yaml\b")


if __name__ == "__main__":
    unittest.main()
