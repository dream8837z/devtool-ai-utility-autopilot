"""Shared test helpers: one default build per process, a gzip server, and a node Playwright runner."""
from __future__ import annotations

import atexit
import dataclasses
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# R-16: a cache-miss build would GET the live sitemap; tests stay offline unless a case sets a fixture path.
os.environ.setdefault("LIVE_SITEMAP_URL", "off")
sys.path.insert(0, str(ROOT))

from toolforge_engine.config import ToolForgeConfig  # noqa: E402
from toolforge_engine.pipeline import run_pipeline  # noqa: E402

_STATE: dict = {}


def make_cfg(dist: Path, **kw) -> ToolForgeConfig:
    base = ToolForgeConfig(
        site_name="ToolForge",
        site_url="https://dream8837z.github.io/devtool-ai-utility-autopilot",
        host="dream8837z.github.io",
        root_portal_url="https://dream8837z.github.io/",
        kr_hub_url="https://dream8837z.github.io/pseo-revenue-autopilot/",
        wealthstack_url="https://dream8837z.github.io/passive-income-microsaas-autopilot/",
        adsense_client_id="ca-pub-9014872001634608",
        indexnow_key="testindexnowkey",
        enable_indexnow=False,
        contact_email="contact@example.invalid",
        dist_dir=dist,
        standalone_domain=kw.pop("standalone_domain", True),
    )
    return dataclasses.replace(base, **kw)


def build(**env) -> tuple[Path, dict]:
    """Fresh build in a temp dir with extra env vars (restored afterwards)."""
    tmp = Path(tempfile.mkdtemp(prefix="tf-test-"))
    atexit.register(shutil.rmtree, tmp, True)
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        standalone = None if "STANDALONE_DOMAIN" in env else True
        res = run_pipeline(make_cfg(tmp / "dist", standalone_domain=standalone))
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return tmp / "dist", res


def default_build() -> tuple[Path, dict]:
    if "dist" not in _STATE:
        _STATE["dist"], _STATE["res"] = build()
    return _STATE["dist"], _STATE["res"]


def html_files(dist: Path) -> dict[str, str]:
    return {f.relative_to(dist).as_posix(): f.read_text(encoding="utf-8") for f in dist.rglob("*.html")}


def node_playwright_ok() -> bool:
    if shutil.which("node") is None:
        return False
    return subprocess.run(["node", "-e", "require('playwright')"], capture_output=True, env=_node_env()).returncode == 0


def _node_env() -> dict:
    env = os.environ.copy()
    if shutil.which("npm"):
        root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
        env["NODE_PATH"] = os.pathsep.join(filter(None, [env.get("NODE_PATH"), root]))
    return env


def serve(dist: Path) -> str:
    key = f"srv:{dist}"
    if key in _STATE:
        return _STATE[key]
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts" / "serve_gzip.py"), str(dist), str(port),
                             "--mount", f"/devtool-ai-utility-autopilot/={dist}"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    atexit.register(lambda: (proc.terminate(), proc.wait()))
    for _ in range(50):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.1)
    _STATE[key] = f"http://127.0.0.1:{port}"
    return _STATE[key]


def run_node(script: str, payload: dict, width: int = 390) -> object:
    """script: body of async (page, cfg) => value; third-party requests are aborted."""
    src = (
        "const { chromium } = require('playwright');\nconst cfg = JSON.parse(process.argv[2]);\n"
        "(async () => { const browser = await chromium.launch();\n"
        f"  const ctx = await browser.newContext({{ viewport: {{ width: {width}, height: 844 }}, deviceScaleFactor: 1 }});\n"
        "  await ctx.route(u => !u.href.startsWith(cfg.base), r => r.abort());\n"
        "  const page = await ctx.newPage();\n"
        "  try { const out = await (async (page, cfg) => {" + script + "})(page, cfg);\n"
        "    console.log(JSON.stringify(out)); } finally { await browser.close(); } })()\n"
        "  .catch(e => { console.error(e); process.exit(1); });\n"
    )
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write(src)
        path = fh.name
    try:
        r = subprocess.run(["node", path, json.dumps(payload)], capture_output=True, text=True, timeout=180, env=_node_env())
    finally:
        os.unlink(path)
    if r.returncode != 0:
        raise AssertionError(r.stderr[-2000:])
    return json.loads(r.stdout.strip().splitlines()[-1])
