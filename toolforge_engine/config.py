"""Configuration for ToolForge (English developer tools site)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping
from urllib.parse import urlparse


@dataclass(frozen=True)
class ToolForgeConfig:
    site_name: str
    site_url: str
    host: str
    root_portal_url: str
    kr_hub_url: str
    wealthstack_url: str
    adsense_client_id: str
    indexnow_key: str
    enable_indexnow: bool
    contact_email: str
    dist_dir: Path
    # R-12: English-site affiliate links come only from AFFILIATE_US_<KEY>_URL +
    # AFFILIATE_US_<KEY>_LABEL env pairs; Coupang (KR) links are never accepted.
    affiliate_us: tuple[tuple[str, str], ...] = ()

    @property
    def adsense_pub_id(self) -> str:
        cid = self.adsense_client_id.strip()
        return cid[3:] if cid.startswith("ca-") else cid


def load_config(project_root: Path | None = None) -> ToolForgeConfig:
    root = project_root or Path(__file__).resolve().parent.parent
    if not root.is_dir():
        root = Path.cwd()
    site_url = os.environ.get(
        "SITE_URL",
        "https://dream8837z.github.io/devtool-ai-utility-autopilot",
    ).rstrip("/")
    return ToolForgeConfig(
        site_name=os.environ.get(
            "SITE_NAME",
            "ToolForge Pro — Free Online DevTools, Cron, Regex & AI Prompt Utilities",
        ),
        site_url=site_url,
        host="dream8837z.github.io",
        root_portal_url=os.environ.get("ROOT_PORTAL_URL", "https://dream8837z.github.io/"),
        kr_hub_url=os.environ.get("KR_HUB_URL", "https://dream8837z.github.io/pseo-revenue-autopilot/"),
        wealthstack_url=os.environ.get(
            "WEALTHSTACK_URL",
            "https://dream8837z.github.io/passive-income-microsaas-autopilot/",
        ),
        adsense_client_id=os.environ.get("ADSENSE_CLIENT_ID", "ca-pub-9014872001634608"),
        indexnow_key=os.environ.get("INDEXNOW_KEY", "toolforgeindexnowkey2026901487"),
        enable_indexnow=os.environ.get("ENABLE_INDEXNOW", "false").lower() == "true",
        contact_email=os.environ.get("CONTACT_EMAIL", "contact@toolforge.pro"),
        dist_dir=root / "dist",
        affiliate_us=parse_affiliate_us(os.environ),
    )


BLOCKED_AFFILIATE_HOSTS = ("coupang.com", "coupa.ng")


def parse_affiliate_us(env: Mapping[str, str]) -> tuple[tuple[str, str], ...]:
    """Return (label, url) pairs from AFFILIATE_US_<KEY>_URL / _LABEL env vars.

    A link is used only when both URL and label are set, the URL is https and the
    host is not a Coupang (Korean) domain. Sorted by key for stable output.
    """
    links: list[tuple[str, str, str]] = []
    for name, value in env.items():
        if not (name.startswith("AFFILIATE_US_") and name.endswith("_URL")):
            continue
        key = name[len("AFFILIATE_US_"):-len("_URL")]
        url = (value or "").strip()
        label = (env.get(f"AFFILIATE_US_{key}_LABEL") or "").strip()
        if not key or not url or not label:
            continue
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or not host:
            continue
        if any(host == b or host.endswith("." + b) for b in BLOCKED_AFFILIATE_HOSTS):
            continue
        links.append((key, label, url))
    return tuple((label, url) for _, label, url in sorted(links))
