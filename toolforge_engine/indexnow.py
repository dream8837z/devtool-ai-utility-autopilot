"""Post-deploy IndexNow ping for the URLs whose content hash changed (D-12, R-16).

Usage: python -m toolforge_engine.indexnow [PENDING_JSON]
Sends nothing unless ENABLE_INDEXNOW=true and DRY_RUN is not true. An external failure is a warning (plan 7.1).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .config import load_config
from .pipeline import hashes_path, ping_indexnow


def main(argv: list[str]) -> int:
    cfg = load_config()
    path = Path(argv[0]) if argv else hashes_path(cfg).parent / "indexnow_pending.json"
    urls = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    res = ping_indexnow(cfg, urls)
    print(f"indexnow: {res} ({len(urls)} changed URLs)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
