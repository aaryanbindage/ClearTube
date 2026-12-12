"""Dashboard, proxy auto-config (PAC/WPAD), CA download and TV pairing — one small HTTP server."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .rules import AD_DOMAINS, INTERCEPT_DOMAINS
from .stats import STATS


def pac_script(proxy: str) -> str:
    def cond(domains):
        return " ||\n      ".join(f'host == "{d}" || dnsDomainIs(host, ".{d}")' for d in sorted(domains))

    return f"""// ClearTube: send YouTube (and ad networks, to be refused) through the filter.
function FindProxyForURL(url, host) {{
  host = host.toLowerCase();
  if ({cond(INTERCEPT_DOMAINS)})
    return "PROXY {proxy}; DIRECT";
  if ({cond(AD_DOMAINS)})
    return "PROXY {proxy}";
  return "DIRECT";
}}
"""


DASHBOARD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ClearTube</title>
<style>
:root { --bg:#f7f7f8; --card:#fff; --fg:#111827; --muted:#6b7280; --line:#e5e7eb; --accent:#dc2626; }
@media (prefers-color-scheme: dark) { :root { --bg:#0f0f12; --card:#18181b; --fg:#f4f4f5; --muted:#a1a1aa; --line:#27272a; --accent:#f87171; } }
* { box-sizing:border-box } body { margin:0; background:var(--bg); color:var(--fg);
  font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; }
main { max-width:860px; margin:0 auto; padding:28px 16px 48px; }
h1 { font-size:24px; margin:0 0 4px } h2 { font-size:17px; margin:0 0 10px }
.sub { color:var(--muted); margin:0 0 24px }
.grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin-bottom:24px }
.card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px }
.num { font-size:28px; font-weight:700; font-variant-numeric:tabular-nums }
.lbl { color:var(--muted); font-size:13px }
section.card { margin-bottom:16px } ol { margin:0; padding-left:20px } li { margin:4px 0 }
code { background:var(--bg); border:1px solid var(--line); border-radius:6px; padding:1px 6px; font-size:13px; word-break:break-all }
a.btn { display:inline-block; margin:4px 8px 4px 0; padding:8px 14px; border-radius:8px; background:var(--accent); color:#fff; text-decoration:none; font-weight:600 }
table { width:100%; border-collapse:collapse } td { padding:4px 0; border-bottom:1px solid var(--line) } td:last-child { text-align:right; font-variant-numeric:tabular-nums }
.muted { color:var(--muted) }
form { display:flex; gap:8px; flex-wrap:wrap; margin:10px 0 }
input { flex:1; min-width:180px; padding:8px 10px; border-radius:8px; border:1px solid var(--line); background:var(--bg); color:var(--fg); font:inherit; letter-spacing:1px }
button { padding:8px 14px; border-radius:8px; border:0; background:var(--accent); color:#fff; font:inherit; font-weight:600; cursor:pointer }
td button { padding:2px 8px; font-size:12px; background:var(--line); color:var(--fg) }
</style></head><body><main>
<h1>ClearTube</h1>
<p class="sub">YouTube ad filter for this network &middot; up <span id="up">–</span></p>
<div class="grid">
  <div class="card"><div class="num" id="ad_fields_stripped">0</div><div class="lbl">YouTube ad slots stripped</div></div>
  <div class="card"><div class="num" id="pages_filtered">0</div><div class="lbl">YouTube pages filtered</div></div>
  <div class="card"><div class="num" id="blocked">0</div><div class="lbl">ad requests blocked</div></div>
  <div class="card"><div class="num" id="tv_ads">0</div><div class="lbl">TV ads skipped or muted</div></div>
  <div class="card"><div class="num" id="dns_queries">0</div><div class="lbl">DNS queries answered</div></div>
</div>

<section class="card">
  <h2>1 &middot; Network-wide blocking (every device)</h2>
  __DNS_HELP__
</section>

__PROXY_SECTION__

__TV_SECTION__

<section class="card">
  <h2>Most blocked</h2>
  <table id="top"><tr><td class="muted">Nothing yet</td><td></td></tr></table>
</section>
</main>
<script>
const fmt = (n) => Number(n || 0).toLocaleString();
const dur = (s) => s < 3600 ? Math.floor(s / 60) + 'm' : s < 86400 ? Math.floor(s / 3600) + 'h' : Math.floor(s / 86400) + 'd';
async function load() {
  try {
    const s = await (await fetch('/stats.json')).json();
    const c = s.counts;
    for (const k of ['ad_fields_stripped', 'pages_filtered', 'dns_queries']) document.getElementById(k).textContent = fmt(c[k]);
    document.getElementById('blocked').textContent = fmt((c.dns_blocked || 0) + (c.proxy_blocked || 0));
    document.getElementById('tv_ads').textContent = fmt((c.tv_ads_skipped || 0) + (c.tv_ads_muted || 0));
    document.getElementById('up').textContent = dur(s.uptime);
    const t = document.getElementById('top');
    if (s.top_blocked.length) {
      t.replaceChildren(...s.top_blocked.map(([d, n]) => {
        const tr = document.createElement('tr');
        tr.append(Object.assign(document.createElement('td'), { textContent: d }),
                  Object.assign(document.createElement('td'), { textContent: fmt(n) }));
        return tr;
      }));
    }
  } catch {}
}
load(); setInterval(load, 5000);

async function loadTv() {
  const list = document.getElementById('tvlist');
  if (!list) return;
  try {
    const tvs = await (await fetch('/tv.json')).json();
    list.replaceChildren(...(tvs.length ? tvs.map((t) => {
      const tr = document.createElement('tr');
      const btn = Object.assign(document.createElement('button'), { textContent: 'Remove', type: 'button' });
      btn.onclick = async () => { await post('/tv/unpair', { id: t.id }); loadTv(); };
      const st = Object.assign(document.createElement('td'), { textContent: t.status });
      st.append(' ', btn);
      tr.append(Object.assign(document.createElement('td'), { textContent: t.name }), st);
      return tr;
    }) : [Object.assign(document.createElement('tr'), { innerHTML: '<td class="muted">No TVs paired yet</td><td></td>' })]));
  } catch {}
}
async function post(url, body) {
  const r = await fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  return [r.ok, await r.json().catch(() => ({}))];
}
const form = document.getElementById('tvform');
if (form) form.onsubmit = async (e) => {
  e.preventDefault();
  const msg = document.getElementById('tvmsg');
  msg.textContent = 'Pairing…';
  const [ok, res] = await post('/tv/pair', { code: form.code.value });
  msg.textContent = ok ? 'Paired with ' + res.name + '.' : (res.error || 'Pairing failed.');
  if (ok) form.reset();
  loadTv();
};
loadTv(); setInterval(loadTv, 10000);
</script></body></html>
"""

PROXY_SECTION = """<section class="card">
  <h2>2 &middot; YouTube video ads (per device, browsers)</h2>
  <p class="muted">Video ads come from the same servers as the videos, so DNS can't stop them. Devices that
  trust ClearTube's certificate and use its proxy get them stripped out. The certificate only works for
  YouTube addresses (<code>__DOMAINS__</code>) &mdash; it can't be used to read any other site.</p>
  <p><a class="btn" href="/ca.crt">Download certificate</a><a class="btn" href="/ca.pem">PEM format</a></p>
  <p class="muted">Fingerprint (SHA-1): <code>__FP__</code></p>
  <ol>
    <li><b>Proxy:</b> set the device's proxy to <b>Automatic</b> with URL <code>__PAC__</code>
      (Windows: Settings &rarr; Network &rarr; Proxy &rarr; Use setup script. iPhone: Wi-Fi &rarr; (i) &rarr; Configure Proxy &rarr; Automatic. Mac: Network &rarr; Details &rarr; Proxies &rarr; Automatic proxy configuration).</li>
    <li><b>Certificate:</b> open this page on the device and download it.
      iPhone/iPad: Settings &rarr; Profile Downloaded &rarr; Install, then Settings &rarr; General &rarr; About &rarr; Certificate Trust Settings &rarr; turn it on.
      Mac: open it in Keychain Access, set <i>Always Trust</i>.
      Windows: open it &rarr; Install &rarr; Current User &rarr; Trusted Root Certification Authorities.</li>
    <li>Watch YouTube in a browser (Safari, Chrome, Edge, Firefox). The YouTube <i>apps</i> pin Google's certificates and can't be filtered this way; for TVs, see section 3.</li>
  </ol>
</section>"""

PROXY_OFF = """<section class="card">
  <h2>2 &middot; YouTube video ads in browsers</h2>
  <p class="muted">The YouTube filtering proxy is off on this install (it needs a 64-bit Pi). For browsers,
  install the ClearTube extension instead: Chrome, Edge, Brave and Safari on Mac/iPhone are covered.</p>
</section>"""

TV_SECTION = """<section class="card">
  <h2>3 &middot; Apple TV and smart TVs (YouTube app)</h2>
  <p class="muted">The YouTube TV app can't be filtered like a browser, so ClearTube joins it as a remote control,
  the way your phone does. It presses <b>Skip</b> the moment YouTube allows it and mutes ads that can't be skipped.
  Ads still start on screen; they just get skipped or silenced. You'll see &ldquo;ClearTube&rdquo; listed as a
  connected device in the YouTube app.</p>
  <ol>
    <li>On the TV, open YouTube &rarr; Settings &rarr; <b>Link with TV code</b>.</li>
    <li>Type the 12-digit code here:</li>
  </ol>
  <form id="tvform" autocomplete="off">
    <input name="code" inputmode="numeric" placeholder="123 456 789 012" required>
    <button>Pair TV</button>
  </form>
  <p id="tvmsg" class="muted"></p>
  <table id="tvlist"></table>
</section>"""

TV_OFF = ""

DNS_ON = """<ol>
  <li>In your router's settings, set the <b>DNS server</b> (DHCP &rarr; DNS) to <code>__IP__</code>. Every device on the network then gets ad domains (trackers, banner and app ad networks) blocked, apps and smart TVs included. YouTube's own video ads come from YouTube's servers, so DNS can't stop those; see below.</li>
  __WPAD__
</ol>"""
WPAD_LINE = "<li>Devices with <b>automatic proxy detection</b> (WPAD) also find the YouTube filter below on their own.</li>"
DNS_OFF = "<p class=\"muted\">DNS blocking is off on this install. ClearTube is filtering this computer only.</p>"


class _Handler(BaseHTTPRequestHandler):
    server_version = "ClearTube"
    ctx: dict = {}

    def log_message(self, *args):
        pass

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj):
        self._send(code, json.dumps(obj).encode(), "application/json")

    def do_POST(self):
        tv = self.ctx.get("tv")
        path = self.path.split("?", 1)[0]
        if tv is None or path not in ("/tv/pair", "/tv/unpair"):
            return self._json(404, {"error": "not found"})
        # Plain JSON body only: a page on another site can't send this content type
        # without a CORS preflight, which this server never approves.
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            return self._json(415, {"error": "expected JSON"})
        try:
            n = min(int(self.headers.get("Content-Length") or 0), 4096)
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._json(400, {"error": "bad request"})
        if path == "/tv/unpair":
            return self._json(200, {"removed": tv.unpair(str(body.get("id", "")))})
        try:
            screen = tv.pair(str(body.get("code", "")))
        except ValueError as e:
            return self._json(400, {"error": str(e)})
        except OSError as e:
            return self._json(502, {"error": f"Couldn't reach YouTube: {e}"})
        self._json(200, {"name": screen["name"]})

    def do_GET(self):
        c = self.ctx
        path = self.path.split("?", 1)[0]
        if path == "/tv.json":
            return self._json(200, c["tv"].snapshot() if c.get("tv") else [])
        if not c["proxy"] and path in ("/wpad.dat", "/proxy.pac", "/ca.crt", "/ca.pem"):
            return self._send(404, b"proxy is off", "text/plain")
        if path in ("/wpad.dat", "/proxy.pac"):
            self._send(200, pac_script(c["proxy"]).encode(), "application/x-ns-proxy-autoconfig")
        elif path == "/stats.json":
            self._send(200, json.dumps(STATS.snapshot()).encode(), "application/json")
        elif path == "/ca.crt":
            from .ca import CA_DER
            self._send(200, (c["confdir"] / CA_DER).read_bytes(), "application/x-x509-ca-cert")
        elif path == "/ca.pem":
            from .ca import CA_PEM
            self._send(200, (c["confdir"] / CA_PEM).read_bytes(), "application/x-pem-file")
        elif path == "/":
            if c["proxy"]:
                from .ca import fingerprint
                proxy_html = PROXY_SECTION.replace("__FP__", fingerprint(c["confdir"]))
            else:
                proxy_html = PROXY_OFF
            html = (
                DASHBOARD.replace("__PROXY_SECTION__", proxy_html)
                .replace("__TV_SECTION__", TV_SECTION if c.get("tv") else TV_OFF)
                .replace("__DNS_HELP__", DNS_ON if c["dns"] else DNS_OFF)
                .replace("__WPAD__", WPAD_LINE if c["proxy"] else "")
                .replace("__IP__", c["ip"])
                .replace("__PAC__", c["pac_url"])
                .replace("__DOMAINS__", ", ".join(INTERCEPT_DOMAINS))
            )
            self._send(200, html.encode(), "text/html; charset=utf-8")
        else:
            self._send(404, b"not found", "text/plain")


def start(host: str, port: int, *, ip: str, proxy_port: int, confdir: Path, dns: bool,
          proxy: bool = True, tv=None) -> ThreadingHTTPServer:
    base = f"http://{ip}" + ("" if port == 80 else f":{port}")
    handler = type("Handler", (_Handler,), {"ctx": {
        "ip": ip,
        "proxy": f"{ip}:{proxy_port}",
        "pac_url": f"{base}/proxy.pac",
        "confdir": confdir,
        "dns": dns,
        "proxy": proxy,
        "tv": tv,
    }})
    httpd = ThreadingHTTPServer((host, port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True, name="cleartube-web").start()
    return httpd
