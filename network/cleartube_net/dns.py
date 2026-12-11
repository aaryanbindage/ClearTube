"""A small DNS sinkhole: answers ad domains with 0.0.0.0 and forwards the rest.

Also answers `wpad` and `cleartube` with this machine's address so devices set
to "automatic proxy" find the YouTube filter on their own.
"""
from __future__ import annotations

import asyncio
import ipaddress
import struct

from .rules import Blocklist
from .stats import STATS

TYPE_A, TYPE_AAAA = 1, 28
LOCAL_NAMES = ("wpad", "cleartube")


def parse_question(msg: bytes) -> tuple[str, int, int] | None:
    """Return (qname, qtype, end_offset) for the first question, or None."""
    if len(msg) < 12 or struct.unpack("!H", msg[4:6])[0] < 1:
        return None
    i, labels = 12, []
    while True:
        if i >= len(msg):
            return None
        n = msg[i]
        if n == 0:
            i += 1
            break
        if n & 0xC0:  # compression pointers don't appear in queries
            return None
        labels.append(msg[i + 1 : i + 1 + n].decode("ascii", "replace"))
        i += 1 + n
    if i + 4 > len(msg):
        return None
    qtype = struct.unpack("!H", msg[i : i + 2])[0]
    return ".".join(labels).lower(), qtype, i + 4


def build_answer(query: bytes, q_end: int, qtype: int, address: str | None) -> bytes:
    """Answer the query with `address` (or an empty NOERROR answer)."""
    rd = query[2] & 0x01
    flags = struct.pack("!BB", 0x80 | (query[2] & 0x78) | rd, 0x80)  # QR, opcode, RD | RA
    rdata = b""
    if address:
        ip = ipaddress.ip_address(address)
        if (qtype == TYPE_A and ip.version == 4) or (qtype == TYPE_AAAA and ip.version == 6):
            rdata = ip.packed
    ancount = 1 if rdata else 0
    header = query[:2] + flags + struct.pack("!HHHH", 1, ancount, 0, 0)
    out = header + query[12:q_end]
    if rdata:
        out += b"\xc0\x0c" + struct.pack("!HHIH", qtype, 1, 60, len(rdata)) + rdata
    return out


class Resolver:
    def __init__(self, blocklist: Blocklist, upstreams: list[str], local_ip: str | None):
        self.blocklist = blocklist
        self.upstreams = upstreams
        self.local_ip = local_ip

    def local_answer(self, msg: bytes) -> bytes | None:
        q = parse_question(msg)
        if not q:
            return None
        name, qtype, end = q
        first = name.split(".", 1)[0]
        if self.local_ip and first in LOCAL_NAMES and name.count(".") <= 2:
            return build_answer(msg, end, qtype, self.local_ip)
        if self.blocklist.blocks(name):
            STATS.add("dns_blocked", domain=name)
            sink = "0.0.0.0" if qtype == TYPE_A else "::" if qtype == TYPE_AAAA else None
            return build_answer(msg, end, qtype, sink)
        return None

    async def forward_udp(self, msg: bytes) -> bytes | None:
        loop = asyncio.get_running_loop()
        for up in self.upstreams:
            fut = loop.create_future()

            class P(asyncio.DatagramProtocol):
                def datagram_received(self, data, addr):
                    if not fut.done():
                        fut.set_result(data)

                def error_received(self, exc):
                    if not fut.done():
                        fut.set_exception(exc)

            transport, _ = await loop.create_datagram_endpoint(P, remote_addr=(up, 53))
            try:
                transport.sendto(msg)
                return await asyncio.wait_for(fut, 3)
            except (asyncio.TimeoutError, OSError):
                continue
            finally:
                transport.close()
        return None

    async def forward_tcp(self, msg: bytes) -> bytes | None:
        for up in self.upstreams:
            try:
                r, w = await asyncio.wait_for(asyncio.open_connection(up, 53), 3)
                w.write(struct.pack("!H", len(msg)) + msg)
                await w.drain()
                n = struct.unpack("!H", await asyncio.wait_for(r.readexactly(2), 5))[0]
                data = await asyncio.wait_for(r.readexactly(n), 5)
                w.close()
                return data
            except (asyncio.TimeoutError, OSError, asyncio.IncompleteReadError):
                continue
        return None

    async def resolve(self, msg: bytes, tcp: bool = False) -> bytes | None:
        STATS.add("dns_queries")
        local = self.local_answer(msg)
        if local is not None:
            return local
        return await (self.forward_tcp(msg) if tcp else self.forward_udp(msg))


class _UDP(asyncio.DatagramProtocol):
    def __init__(self, resolver: Resolver):
        self.resolver = resolver

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        asyncio.ensure_future(self._reply(data, addr))

    async def _reply(self, data, addr):
        out = await self.resolver.resolve(data)
        if out:
            self.transport.sendto(out, addr)


async def serve(resolver: Resolver, host: str, port: int):
    loop = asyncio.get_running_loop()
    await loop.create_datagram_endpoint(lambda: _UDP(resolver), local_addr=(host, port))

    async def handle_tcp(r: asyncio.StreamReader, w: asyncio.StreamWriter):
        try:
            while True:
                n = struct.unpack("!H", await r.readexactly(2))[0]
                out = await resolver.resolve(await r.readexactly(n), tcp=True)
                if not out:
                    break
                w.write(struct.pack("!H", len(out)) + out)
                await w.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            w.close()

    return await asyncio.start_server(handle_tcp, host, port)
