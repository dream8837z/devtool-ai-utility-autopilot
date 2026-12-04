"""Workflow policy (plan 7.4, 7.6, CI-4): every automatic job has the AUTOPILOT_PAUSED kill switch,
every workflow uses its own concurrency group with cancel-in-progress false, and every job has
timeout-minutes <= 90.
"""
from __future__ import annotations

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF_DIR = ROOT / ".github" / "workflows"
KILL = "vars.AUTOPILOT_PAUSED != 'true'"
MAX_TIMEOUT = 90


def load(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if True in data:  # YAML 1.1 reads `on:` as True
        data["on"] = data.pop(True)
    return data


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


if __name__ == "__main__":
    unittest.main()
