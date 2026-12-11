import asyncio
import json
import socket
import struct
import unittest

from cleartube_net import dns, prune, rules, web


def query(name: str, qtype: int = 1, qid: int = 0x1234) -> bytes:
    q = b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\0"
    return struct.pack("!HHHHHH", qid, 0x0100, 1, 0, 0, 0) + q + struct.pack("!HH", qtype, 1)


class Rules(unittest.TestCase):
    def test_blocklist(self):
        b = rules.Blocklist()
        b.domains |= {"ads.example.com", "youtube.com", "googlevideo.com"}
        self.assertTrue(b.blocks("securepubads.g.doubleclick.net"))
        self.assertTrue(b.blocks("x.ads.example.com"))
        self.assertTrue(b.blocks("adservice.google.com"))       # listed ad host under google.com
        self.assertFalse(b.blocks("www.youtube.com"))            # never blocked, even if listed
        self.assertFalse(b.blocks("rr3---sn-abc.googlevideo.com"))
        self.assertFalse(b.blocks("example.com"))

    def test_parse_hosts(self):
        got = rules.parse_hosts("# c\n0.0.0.0 a.com\n127.0.0.1 localhost\nb.net # x\n\n0.0.0.0 0.0.0.0\n")
        self.assertEqual(got, {"a.com", "b.net"})

    def test_paths(self):
        self.assertTrue(rules.BLOCKED_PATHS.match("/pagead/conversion/1"))
        self.assertTrue(rules.BLOCKED_PATHS.match("/api/stats/ads?ver=2"))
        self.assertFalse(rules.BLOCKED_PATHS.match("/api/stats/watchtime"))
        self.assertTrue(rules.PRUNE_PATHS.match("/youtubei/v1/player?key=x"))
        self.assertFalse(rules.PRUNE_PATHS.match("/youtubei/v1/log_event"))


class Prune(unittest.TestCase):
    def test_json(self):
        body = json.dumps({"videoDetails": {"videoId": "a"}, "adPlacements": [1], "playerAds": [2]}).encode()
        out, n = prune.prune_json_bytes(body)
        self.assertEqual(n, 2)
        self.assertEqual(json.loads(out), {"videoDetails": {"videoId": "a"}})

    def test_nested_and_untouched(self):
        body = json.dumps([{"page": "watch"}, {"playerResponse": {"adSlots": [], "x": 1}}]).encode()
        out, n = prune.prune_json_bytes(body)
        self.assertEqual((n, json.loads(out)[1]["playerResponse"]), (1, {"x": 1}))
        clean = b'{"a":1}'
        self.assertEqual(prune.prune_json_bytes(clean), (clean, 0))

    def test_inject_uses_page_nonce(self):
        html = b"<!doctype html><html><head><title>t</title></head><body></body></html>"
        csp = ["script-src 'nonce-abc' 'strict-dynamic'; style-src 'nonce-abc'", "require-trusted-types-for 'script'"]
        out, new_csp, ok = prune.inject_html(html, csp)
        self.assertTrue(ok)
        self.assertEqual(new_csp, csp)                      # nonce reused, policy unchanged
        self.assertIn(b'<script data-cleartube nonce="abc">', out)
        self.assertLess(out.index(b"data-cleartube"), out.index(b"<title>"))
        self.assertEqual(prune.inject_html(out, csp)[2], False)  # never twice

    def test_inject_skips_header_tag(self):
        out, _, ok = prune.inject_html(b"<html><header-x></header-x><head></head></html>", [])
        self.assertTrue(ok)
        self.assertTrue(out.index(b"data-cleartube") > out.index(b"<head>"))

    def test_inject_adds_hash_without_nonce(self):
        html = b"<html><head></head></html>"
        out, new_csp, ok = prune.inject_html(html, ["script-src 'self'"])
        self.assertTrue(ok)
        self.assertEqual(new_csp[0].count("'sha256-"), 2)   # inject.js + content.js
        self.assertNotIn(b"nonce=", out)

    def test_inject_leaves_unsafe_inline_alone(self):
        csp = ["script-src 'self' 'unsafe-inline'"]
        self.assertEqual(prune.inject_html(b"<head></head>", csp)[1], csp)


class Dns(unittest.TestCase):
    def setUp(self):
        self.r = dns.Resolver(rules.Blocklist(), ["1.1.1.1"], "192.168.1.5")

    def test_parse(self):
        self.assertEqual(dns.parse_question(query("Ads.Example.com", 28))[:2], ("ads.example.com", 28))
        self.assertIsNone(dns.parse_question(b"\0" * 5))

    def test_blocked_a_and_aaaa(self):
        out = self.r.local_answer(query("googleads.g.doubleclick.net"))
        qid, flags, qd, an = struct.unpack("!HHHH", out[:8])
        self.assertEqual((qid, flags & 0x8000, qd, an), (0x1234, 0x8000, 1, 1))
        self.assertEqual(out[-4:], b"\0\0\0\0")
        self.assertEqual(self.r.local_answer(query("doubleclick.net", 28))[-16:], b"\0" * 16)
        # other record types for a blocked name: empty NOERROR
        out = self.r.local_answer(query("doubleclick.net", 16))
        self.assertEqual(struct.unpack("!H", out[6:8])[0], 0)

    def test_wpad_points_here(self):
        out = self.r.local_answer(query("wpad.lan"))
        self.assertEqual(socket.inet_ntoa(out[-4:]), "192.168.1.5")
        self.assertIsNone(self.r.local_answer(query("wpad.example.co.uk.evil.com")))

    def test_passthrough(self):
        self.assertIsNone(self.r.local_answer(query("www.youtube.com")))

    def test_live_udp_server(self):
        async def go():
            server = await dns.serve(self.r, "127.0.0.1", 0)
            port = server.sockets[0].getsockname()[1]   # TCP port; bind UDP on same below
            server.close()
            await dns.serve(self.r, "127.0.0.1", port)
            loop = asyncio.get_running_loop()
            fut = loop.create_future()

            class C(asyncio.DatagramProtocol):
                def datagram_received(self, data, addr):
                    fut.set_result(data)

            t, _ = await loop.create_datagram_endpoint(C, remote_addr=("127.0.0.1", port))
            t.sendto(query("www.example.com"))
            data = await asyncio.wait_for(fut, 5)
            t.close()
            return data

        data = asyncio.run(go())
        self.assertGreaterEqual(struct.unpack("!H", data[6:8])[0], 1, "expected a forwarded answer")


class Addon(unittest.TestCase):
    def test_service_worker_replaced(self):
        from mitmproxy.test import tflow
        from cleartube_net.addon import ClearTube
        f = tflow.tflow()
        f.request.host, f.request.path = "www.youtube.com", "/sw.js"
        f.request.headers["Service-Worker"] = "script"
        ClearTube(rules.Blocklist()).request(f)
        self.assertIn(b"unregister", f.response.content)

    def test_other_scripts_untouched(self):
        from mitmproxy.test import tflow
        from cleartube_net.addon import ClearTube
        f = tflow.tflow()
        f.request.host, f.request.path = "www.youtube.com", "/s/player/base.js"
        ClearTube(rules.Blocklist()).request(f)
        self.assertIsNone(f.response)


class Pac(unittest.TestCase):
    def test_pac(self):
        pac = web.pac_script("10.0.0.2:8080")
        self.assertIn('dnsDomainIs(host, ".youtube.com")', pac)
        self.assertIn('return "PROXY 10.0.0.2:8080; DIRECT"', pac)
        self.assertIn('return "DIRECT"', pac)


if __name__ == "__main__":
    unittest.main()
