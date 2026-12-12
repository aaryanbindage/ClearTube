import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
from pathlib import Path

from cleartube_net import tv
from cleartube_net.stats import STATS


def chunk(events) -> str:
    body = json.dumps(events) + "\n"
    return f"{len(body)}\n{body}"


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class FakeYouTube:
    """Stands in for _http: records requests, answers from a script."""

    def __init__(self, poll_events=None):
        self.calls = []
        self.poll_events = list(poll_events or [])
        self.bind_status = None

    def commands(self):
        return [(d["req0__sc"], {k[5:]: v for k, v in d.items() if k.startswith("req0_") and k != "req0__sc"})
                for _, p, d in self.calls if d and "req0__sc" in d]

    def __call__(self, url, *, data=None, params=None, headers=None, timeout=30):
        self.calls.append((url, params or {}, data))
        if url.endswith("/pairing/get_screen"):
            if data["pairing_code"] != "123456789012":
                raise urllib.error.HTTPError(url, 404, "nope", {}, None)
            return Resp(json.dumps({"screen": {"screenId": "scr1", "loungeToken": "tok1",
                                               "screenName": "Living Room", "expiration": 1}}).encode())
        if url.endswith("/pairing/get_lounge_token_batch"):
            return Resp(json.dumps({"screens": [{"screenId": "scr1", "loungeToken": "tok2"}]}).encode())
        if url == tv.BIND:
            if self.bind_status:
                code, self.bind_status = self.bind_status, None
                raise urllib.error.HTTPError(url, code, "err", {}, None)
            if params.get("RID") == "rpc":
                ev = self.poll_events.pop(0) if self.poll_events else []
                return Resp(chunk(ev).encode())
            if data and "req0__sc" in data:
                return Resp(b"")
            return Resp(chunk([[0, ["c", "SID1", "", 8]], [1, ["S", "GS1"]],
                               [2, ["loungeStatus", {"devices": "[]"}]]]).encode())
        raise AssertionError(url)


class Parser(unittest.TestCase):
    def test_chunks_split_anywhere(self):
        stream = chunk([[0, ["c", "x"]]]) + chunk([[1, ["noop"]], [2, ["adPlaying", {"a": "é"}]]])
        for cut in range(len(stream) + 1):
            p = tv.ChunkParser()
            got = p.feed(stream[:cut]) + p.feed(stream[cut:])
            self.assertEqual([e[0] for e in got], [0, 1, 2], cut)

    def test_wrong_length_prefix_is_tolerated(self):
        p = tv.ChunkParser()
        self.assertEqual(p.feed('3\n[[5,["noop"]]]\n'), [[5, ["noop"]]])


class Pairing(unittest.TestCase):
    def test_code_formats(self):
        self.assertEqual(tv.clean_code("123 456 789 012"), "123456789012")
        self.assertEqual(tv.clean_code("123-456-789-012"), "123456789012")
        with self.assertRaises(ValueError):
            tv.clean_code("1234")

    def test_pair_and_store(self):
        yt = FakeYouTube()
        screen = tv.pair("123 456 789 012", yt)
        self.assertEqual(screen, {"screenId": "scr1", "name": "Living Room", "loungeToken": "tok1", "expiration": 1})
        with self.assertRaisesRegex(ValueError, "fresh one"):
            tv.pair("999 999 999 999", yt)
        with tempfile.TemporaryDirectory() as d:
            s = tv.Store(Path(d))
            s.upsert(screen)
            s.upsert(dict(screen, name="Renamed"))
            again = tv.Store(Path(d))
            self.assertEqual([x["name"] for x in again.screens], ["Renamed"])
            self.assertEqual(again.data["device_id"], s.data["device_id"])
            self.assertTrue(again.remove("scr1"))
            self.assertEqual(tv.Store(Path(d)).screens, [])


class Session(unittest.TestCase):
    def setUp(self):
        self.screen = {"screenId": "scr1", "name": "TV", "loungeToken": "tok1"}

    def test_connect_poll_command(self):
        yt = FakeYouTube([[[3, ["onVolumeChanged", {"volume": "40", "muted": "false"}]]]])
        lg = tv.Lounge(self.screen, "dev", yt)
        seen = []
        lg.on_event = lambda n, d: seen.append(n)
        lg.connect()
        self.assertEqual((lg.sid, lg.gsession), ("SID1", "GS1"))
        self.assertEqual(yt.calls[0][1]["loungeIdToken"], "tok1")
        lg.poll(threading.Event())
        self.assertEqual(seen, ["loungeStatus", "onVolumeChanged"])
        self.assertEqual(lg.aid, 3)
        lg.command("skipAd")
        lg.command("setVolume", volume="40", muted="true")
        url, params, data = yt.calls[-1]
        self.assertEqual((params["SID"], params["gsessionid"], params["AID"]), ("SID1", "GS1", 3))
        self.assertEqual(data["ofs"], 1)
        self.assertEqual(yt.commands(), [("skipAd", {}), ("setVolume", {"volume": "40", "muted": "true"})])

    def test_errors_map_to_reconnect_or_refresh(self):
        yt = FakeYouTube()
        lg = tv.Lounge(self.screen, "dev", yt)
        yt.bind_status = 401
        with self.assertRaises(tv.TokenExpired):
            lg.connect()
        yt.bind_status = 410
        with self.assertRaises(tv.SessionExpired):
            lg.connect()
        self.assertEqual(tv.refresh_token(self.screen, yt)["loungeToken"], "tok2")


class Ads(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.h = tv.AdHandler(lambda name, **a: self.sent.append((name, a)))
        STATS._c.clear()

    def test_skippable_ad(self):
        self.h("onVolumeChanged", {"volume": "35", "muted": "false"})
        self.h("adPlaying", {"isSkippable": "true"})
        self.h("onAdStateChange", {"adState": "1", "currentTime": "0", "isSkipEnabled": "false"})
        self.h("onAdStateChange", {"adState": "1", "currentTime": "5", "isSkipEnabled": "true"})
        self.h("onAdStateChange", {"adState": "0", "currentTime": "6", "isSkipEnabled": "false"})
        self.assertEqual(self.sent, [
            ("setVolume", {"volume": "35", "muted": "true"}),
            ("skipAd", {}),
            ("setVolume", {"volume": "35", "muted": "false"}),
        ])
        self.assertEqual(STATS.snapshot()["counts"], {"tv_ads_muted": 1, "tv_ads_skipped": 1})

    def test_unskippable_ad_is_muted_then_restored(self):
        self.h("adPlaying", {"isSkippable": "false"})
        self.h("onAdStateChange", {"adState": "1", "isSkipEnabled": "false"})
        # Our own mute echoes back as a volume change; that isn't the user muting.
        self.h("onVolumeChanged", {"volume": "100", "muted": "true"})
        self.h("onAdStateChange", {"adState": "0", "isSkipEnabled": "false"})
        self.assertEqual([a["muted"] for _, a in self.sent], ["true", "false"])

    def test_user_mute_is_left_alone(self):
        self.h("onVolumeChanged", {"volume": "20", "muted": "true"})
        self.h("adPlaying", {"isSkippable": "false"})
        self.h("onAdStateChange", {"adState": "0"})
        self.assertEqual(self.sent, [])


class Runtime(unittest.TestCase):
    def test_skipper_pairs_and_handles_ads_end_to_end(self):
        yt = FakeYouTube([
            [[3, ["adPlaying", {"isSkippable": "true"}]],
             [4, ["onAdStateChange", {"adState": "1", "isSkipEnabled": "true"}]]],
        ])
        with tempfile.TemporaryDirectory() as d:
            sk = tv.TvSkipper(Path(d), http=yt)
            sk.pair("123456789012")
            for _ in range(200):
                if ("skipAd", {}) in yt.commands():
                    break
                threading.Event().wait(0.01)
            sk.stop.set()
            self.assertIn(("skipAd", {}), yt.commands())
            self.assertEqual(sk.snapshot()[0]["status"], "connected")
            self.assertTrue(sk.unpair("scr1"))


if __name__ == "__main__":
    unittest.main()
