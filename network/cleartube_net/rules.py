"""What ClearTube intercepts, blocks, and strips. Mirrors extension/rules/ad_rules.json."""
from __future__ import annotations

import re
import urllib.request

# Hosts the proxy decrypts. Everything else is tunnelled untouched, and the
# generated CA is name-constrained to these domains (see ca.py).
INTERCEPT_DOMAINS = ("youtube.com", "youtube-nocookie.com", "youtubei.googleapis.com")

# Keys removed from YouTube player responses (same list as inject.js).
AD_KEYS = ("adPlacements", "adSlots", "playerAds", "adBreakHeartbeatParams")

# YouTube API endpoints whose JSON may carry ad data.
PRUNE_PATHS = re.compile(r"^/youtubei/v1/(player|next|browse|reel|search)\b")

# Ad and ad-tracking paths on YouTube's own hosts.
BLOCKED_PATHS = re.compile(
    r"^/(pagead/|api/stats/ads|get_midroll_|pcs/activeview|ptracking|youtubei/v1/player/ad_break)"
)

# Ad networks blocked outright, by DNS on the Pi and at CONNECT in the proxy.
AD_DOMAINS = {
    "doubleclick.net",
    "googlesyndication.com",
    "googleadservices.com",
    "adservice.google.com",
    "imasdk.googleapis.com",
    "2mdn.net",
    "ads.youtube.com",
    "adnxs.com",
    "adsrvr.org",
    "amazon-adsystem.com",
    "criteo.com",
    "taboola.com",
    "outbrain.com",
    "moatads.com",
    "adsafeprotected.com",
    "doubleverify.com",
    "scorecardresearch.com",
}

# Never blocked, whatever a downloaded list says — blocking these breaks YouTube.
NEVER_BLOCK = {
    "youtube.com",
    "googlevideo.com",
    "ytimg.com",
    "ggpht.com",
    "youtubei.googleapis.com",
    "youtube-nocookie.com",
    "googleapis.com",
    "gstatic.com",
    "google.com",
}


def _suffixes(host: str):
    host = host.lower().rstrip(".")
    parts = host.split(".")
    for i in range(len(parts) - 1):
        yield ".".join(parts[i:])


def matches(host: str, domains) -> bool:
    """True if host is one of domains or a subdomain of one."""
    return any(s in domains for s in _suffixes(host))


def is_intercepted(host: str) -> bool:
    return matches(host, INTERCEPT_DOMAINS)


class Blocklist:
    """Domain blocklist: the built-in ad domains plus optional hosts-format lists."""

    def __init__(self, extra_urls: list[str] | None = None):
        self.urls = list(extra_urls or [])
        self.domains: set[str] = set(AD_DOMAINS)

    def refresh(self) -> int:
        domains = set(AD_DOMAINS)
        for url in self.urls:
            try:
                with urllib.request.urlopen(url, timeout=30) as resp:
                    domains |= parse_hosts(resp.read().decode("utf-8", "replace"))
            except OSError as e:
                print(f"[cleartube] could not fetch blocklist {url}: {e}")
        self.domains = domains
        return len(domains)

    def blocks(self, host: str) -> bool:
        host = host.lower().rstrip(".")
        # An exact NEVER_BLOCK match or subdomain of one wins, except for the
        # specific ad hosts we list ourselves (e.g. adservice.google.com).
        if matches(host, AD_DOMAINS):
            return True
        if matches(host, NEVER_BLOCK):
            return False
        return matches(host, self.domains)


def parse_hosts(text: str) -> set[str]:
    """Parse a hosts file ("0.0.0.0 ads.example.com") or a plain domain list."""
    out = set()
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        fields = line.split()
        host = fields[1] if len(fields) > 1 and fields[0] in ("0.0.0.0", "127.0.0.1", "::") else fields[0]
        host = host.lower().rstrip(".")
        if "." in host and host not in ("localhost", "localhost.localdomain", "0.0.0.0"):
            out.add(host)
    return out
