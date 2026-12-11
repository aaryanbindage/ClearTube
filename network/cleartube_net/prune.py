"""Strip ad data from YouTube responses and inject the page scripts into HTML."""
from __future__ import annotations

import base64
import hashlib
import json
import re

from .assets import page_assets
from .rules import AD_KEYS


def prune_player(obj) -> int:
    if not isinstance(obj, dict):
        return 0
    n = 0
    for k in AD_KEYS:
        if k in obj:
            del obj[k]
            n += 1
    return n


def prune(obj) -> int:
    """Remove ad keys from a player response, wherever YouTube put it. Returns count."""
    items = obj if isinstance(obj, list) else [obj]
    n = 0
    for o in items:
        if isinstance(o, dict):
            n += prune_player(o)
            n += prune_player(o.get("playerResponse"))
    return n


def prune_json_bytes(body: bytes) -> tuple[bytes, int]:
    if not any(k.encode() in body for k in AD_KEYS):
        return body, 0
    try:
        data = json.loads(body)
    except ValueError:
        return body, 0
    n = prune(data)
    if not n:
        return body, 0
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode(), n


# --- HTML injection ---------------------------------------------------------

_HEAD = re.compile(rb"<head(\s[^>]*)?>", re.I)


def _directive(policy: str, name: str):
    for part in policy.split(";"):
        tokens = part.split()
        if tokens and tokens[0].lower() == name:
            return tokens
    return None


def _allow_inline(policy: str, kind: str, body: str) -> tuple[str, str]:
    """Make `body` (a <script> or <style>) allowed by one CSP header.

    Returns (updated_policy, nonce). Reuses the page's own nonce when it has one;
    otherwise adds a hash, unless 'unsafe-inline' already allows it (adding a
    hash would switch 'unsafe-inline' off for the rest of the page).
    """
    name = f"{kind}-src"
    tokens = _directive(policy, name) or _directive(policy, "default-src")
    if tokens is None:
        return policy, ""
    for t in tokens[1:]:
        m = re.fullmatch(r"'nonce-([^']+)'", t)
        if m:
            return policy, m.group(1)
    if "'unsafe-inline'" in tokens:
        return policy, ""
    digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
    src = f"'sha256-{digest}'"
    if _directive(policy, name) is None:
        # Copy default-src into a new directive so we don't loosen other kinds.
        return f"{policy}; {name} {' '.join(tokens[1:])} {src}", ""
    parts = []
    for part in policy.split(";"):
        t = part.split()
        if t and t[0].lower() == name:
            part = f"{part.rstrip()} {src}"
        parts.append(part)
    return ";".join(parts), ""


def inject_html(body: bytes, csp_headers: list[str]) -> tuple[bytes, list[str], bool]:
    """Insert ClearTube's CSS and scripts right after <head>.

    Returns (new_body, new_csp_headers, injected).
    """
    m = _HEAD.search(body)
    if not m or b"data-cleartube" in body[:4096]:
        return body, csp_headers, False

    css, scripts = page_assets()
    policies = list(csp_headers)
    tags = []

    def allow(kind: str, text: str) -> str:
        nonce = ""
        for i, p in enumerate(policies):
            policies[i], n = _allow_inline(p, kind, text)
            nonce = nonce or n
        return f' nonce="{nonce}"' if nonce else ""

    tags.append(f"<style data-cleartube{allow('style', css)}>{css}</style>")
    for js in scripts:
        tags.append(f"<script data-cleartube{allow('script', js)}>{js}</script>")

    blob = "".join(tags).encode()
    return body[: m.end()] + blob + body[m.end():], policies, True
