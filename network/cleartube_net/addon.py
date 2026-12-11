"""mitmproxy addon: block ad requests, strip ad data, inject the page filter."""
from __future__ import annotations

from mitmproxy import http

from . import prune
from .rules import BLOCKED_PATHS, PRUNE_PATHS, Blocklist, is_intercepted
from .stats import STATS


class ClearTube:
    def __init__(self, blocklist: Blocklist):
        self.blocklist = blocklist

    # CONNECT to an ad network: refuse before any TLS happens.
    def http_connect(self, flow: http.HTTPFlow):
        host = flow.request.host
        if self.blocklist.blocks(host):
            flow.response = http.Response.make(403, b"blocked by ClearTube")
            STATS.add("proxy_blocked", domain=host)

    def request(self, flow: http.HTTPFlow):
        host = flow.request.host
        if self.blocklist.blocks(host) or (is_intercepted(host) and BLOCKED_PATHS.match(flow.request.path)):
            flow.response = http.Response.make(204)
            STATS.add("proxy_blocked", domain=host)

    def response(self, flow: http.HTTPFlow):
        resp = flow.response
        if resp is None or resp.status_code != 200 or not is_intercepted(flow.request.host):
            return

        # Keep browsers on this proxied connection instead of hopping to QUIC.
        resp.headers.pop("alt-svc", None)

        ctype = resp.headers.get("content-type", "")
        if "json" in ctype and PRUNE_PATHS.match(flow.request.path):
            body, n = prune.prune_json_bytes(resp.content or b"")
            if n:
                resp.content = body
                STATS.add("ad_fields_stripped", n)
        elif "text/html" in ctype:
            csp = resp.headers.get_all("content-security-policy")
            body, csp, injected = prune.inject_html(resp.content or b"", csp)
            if injected:
                resp.content = body
                if csp:
                    resp.headers.set_all("content-security-policy", csp)
                STATS.add("pages_filtered")
