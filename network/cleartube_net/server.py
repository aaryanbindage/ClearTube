"""ClearTube network filter: DNS sinkhole + YouTube filtering proxy + TV ad skipper + dashboard."""
from __future__ import annotations

import argparse
import asyncio
import re
import socket
import threading
import time
from pathlib import Path

from . import dns, tv, web
from .rules import INTERCEPT_DOMAINS, Blocklist
from .stats import STATS

REFRESH_SECONDS = 24 * 3600


def lan_ip() -> str:
    """This machine's address on the LAN (no packets are sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cleartube", description=__doc__)
    p.add_argument("--listen", default="0.0.0.0", help="address to listen on (default: all)")
    p.add_argument("--advertise", help="address devices should use to reach this box (default: LAN IP)")
    p.add_argument("--proxy-port", type=int, default=8080)
    p.add_argument("--web-port", type=int, default=80)
    p.add_argument("--dns", action=argparse.BooleanOptionalAction, default=True, help="run the DNS sinkhole")
    p.add_argument("--dns-port", type=int, default=53)
    p.add_argument("--proxy", action=argparse.BooleanOptionalAction, default=True,
                   help="run the YouTube filtering proxy (needs mitmproxy; turn off on a Pi Zero / 32-bit OS)")
    p.add_argument("--tv", action=argparse.BooleanOptionalAction, default=True,
                   help="skip/mute ads in the YouTube app on paired TVs (Apple TV, smart TVs)")
    p.add_argument("--upstream", action="append", help="upstream DNS server (repeatable; default 1.1.1.1, 9.9.9.9)")
    p.add_argument("--blocklist", action="append", default=[], help="extra hosts-format blocklist URL (repeatable)")
    p.add_argument("--confdir", type=Path, default=Path.home() / ".cleartube")
    p.add_argument("--verbose", action="store_true")
    return p


def _refresh_loop(blocklist: Blocklist):
    while True:
        n = blocklist.refresh()
        print(f"[cleartube] blocklist: {n:,} domains")
        if not blocklist.urls:
            return
        time.sleep(REFRESH_SECONDS)


async def run(args: argparse.Namespace, on_ready=None):
    ip = args.advertise or (lan_ip() if args.listen in ("0.0.0.0", "::") else args.listen)
    blocklist = Blocklist(args.blocklist)
    threading.Thread(target=_refresh_loop, args=(blocklist,), daemon=True).start()

    if args.proxy:
        from . import ca  # needs the cryptography package, which comes with mitmproxy
        ca.ensure_ca(args.confdir)
    skipper = tv.start(args.confdir) if args.tv else None
    web.start(args.listen, args.web_port, ip=ip, proxy_port=args.proxy_port, confdir=args.confdir,
              dns=args.dns, proxy=args.proxy, tv=skipper)
    print(f"[cleartube] dashboard  http://{ip}{'' if args.web_port == 80 else f':{args.web_port}'}/")

    if args.dns:
        resolver = dns.Resolver(blocklist, args.upstream or ["1.1.1.1", "9.9.9.9"], ip)
        await dns.serve(resolver, args.listen, args.dns_port)
        print(f"[cleartube] dns        {args.listen}:{args.dns_port}")
    if skipper:
        print(f"[cleartube] tv         {len(skipper.store.screens)} paired")

    if not args.proxy:
        if on_ready:
            on_ready(ip)
        await asyncio.Event().wait()   # DNS, web and TV run on their own; just stay alive
        return

    from mitmproxy.options import Options
    from mitmproxy.tools.dump import DumpMaster

    from .addon import ClearTube

    pattern = "|".join(re.escape(d) for d in INTERCEPT_DOMAINS)
    opts = Options(
        listen_host=args.listen,
        listen_port=args.proxy_port,
        confdir=str(args.confdir),
    )
    master = DumpMaster(opts, with_termlog=args.verbose, with_dumper=False)
    master.options.update(
        # Only YouTube is decrypted; every other HTTPS connection is a blind tunnel.
        allow_hosts=[rf"^(.+\.)?({pattern})(:\d+)?$"],
        # Leaf certs name only the requested host, so they stay inside the
        # CA's name constraints (copying upstream SANs would break that).
        upstream_cert=False,
    )
    master.addons.add(ClearTube(blocklist))
    print(f"[cleartube] proxy      {args.listen}:{args.proxy_port}")
    if on_ready:
        on_ready(ip)
    await master.run()


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        pass
    print(f"[cleartube] stopped: {STATS.snapshot()['counts']}")


if __name__ == "__main__":
    main()
