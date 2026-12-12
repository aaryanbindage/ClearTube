"""Skip and mute ads in the YouTube app on Apple TV and other TVs.

The YouTube TV apps pin Google's certificates, so the proxy can't filter them.
Instead ClearTube pairs with the app the way a phone does ("Link with TV code")
and acts as a remote control: YouTube tells paired remotes when an ad starts,
when it becomes skippable, and when it ends. ClearTube presses Skip as soon as
YouTube allows it and mutes ads that can't be skipped.

Standard library only, so it also runs on a Raspberry Pi Zero W.

Standalone use (no Pi needed, e.g. to try it on a Mac):
    python -m cleartube_net.tv pair 123 456 789 012    # code from the TV's Settings > Link with TV code
    python -m cleartube_net.tv run
"""
from __future__ import annotations

import argparse
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

from .stats import STATS

API = "https://www.youtube.com/api/lounge"
BIND = API + "/bc/bind"
DEVICE_NAME = "ClearTube"
APP = "youtube-desktop"
TV_FILE = "tv.json"
USER_AGENT = "Mozilla/5.0 ClearTube"


def _log(msg: str):
    print(f"[cleartube] tv: {msg}", flush=True)


def _http(url: str, *, data: dict | None = None, params: dict | None = None,
          headers: dict | None = None, timeout: float = 30):
    """Open a request; returns the response object (caller reads/closes it)."""
    if params:
        url += "?" + urllib.parse.urlencode(params)
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers={"User-Agent": USER_AGENT, **(headers or {})})
    return urllib.request.urlopen(req, timeout=timeout)


# ---------------------------------------------------------------- pairing ----

class Store:
    """Paired TVs, saved in confdir/tv.json."""

    def __init__(self, confdir: Path):
        self.path = Path(confdir) / TV_FILE
        self.lock = threading.Lock()
        try:
            self.data = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.data = {}
        self.data.setdefault("device_id", str(uuid.uuid4()))
        self.data.setdefault("screens", [])

    def save(self):
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=1))
            tmp.replace(self.path)

    @property
    def screens(self) -> list[dict]:
        return self.data["screens"]

    def upsert(self, screen: dict):
        self.data["screens"] = [s for s in self.screens if s["screenId"] != screen["screenId"]] + [screen]
        self.save()

    def remove(self, screen_id: str) -> bool:
        before = len(self.screens)
        self.data["screens"] = [s for s in self.screens if s["screenId"] != screen_id]
        self.save()
        return len(self.screens) != before


def clean_code(code: str) -> str:
    digits = "".join(ch for ch in code if ch.isdigit())
    if len(digits) != 12:
        raise ValueError("The TV code is 12 digits (YouTube app: Settings > Link with TV code).")
    return digits


def pair(code: str, http=_http) -> dict:
    """Exchange a 'Link with TV code' code for a long-lived screen id + token."""
    try:
        with http(API + "/pairing/get_screen", data={"pairing_code": clean_code(code)}) as r:
            screen = json.load(r)["screen"]
    except urllib.error.HTTPError as e:
        if e.code in (400, 404):
            raise ValueError("YouTube didn't accept that code. Codes expire after a few minutes; get a fresh one.") from e
        raise
    return {
        "screenId": screen["screenId"],
        "name": screen.get("screenName") or screen.get("name") or "TV",
        "loungeToken": screen["loungeToken"],
        "expiration": screen.get("expiration", 0),
    }


def refresh_token(screen: dict, http=_http) -> dict:
    with http(API + "/pairing/get_lounge_token_batch", data={"screen_ids": screen["screenId"]}) as r:
        got = json.load(r)["screens"][0]
    screen["loungeToken"] = got["loungeToken"]
    screen["expiration"] = got.get("expiration", 0)
    return screen


# ------------------------------------------------------------- the stream ----

class ChunkParser:
    """Parses YouTube's long-poll stream: '<length>\\n<json array>' repeated.

    The length prefix is in UTF-16 units, so rather than trust it the parser
    decodes one JSON value after each length line and waits for more data if
    the value is incomplete.
    """

    def __init__(self):
        self.buf = ""
        self.dec = json.JSONDecoder()

    def feed(self, text: str) -> list:
        self.buf += text
        out = []
        while True:
            s = self.buf.lstrip()
            nl = s.find("\n")
            if nl < 0 or not s[:nl].strip().isdigit():
                self.buf = s
                return out
            try:
                value, end = self.dec.raw_decode(s, nl + 1)
            except ValueError:
                self.buf = s
                return out
            out.extend(value)
            self.buf = s[end:]


class SessionExpired(Exception):
    pass


class TokenExpired(Exception):
    pass


class Lounge:
    """One remote-control session with one TV."""

    def __init__(self, screen: dict, device_id: str, http=_http):
        self.screen = screen
        self.device_id = device_id
        self.http = http
        self.sid = self.gsession = None
        self.aid = 0
        self.rid = 0
        self.ofs = 0
        self.connected = False
        self.on_event = None

    def _base(self) -> dict:
        return {
            "name": DEVICE_NAME, "app": APP, "device": "REMOTE_CONTROL", "id": self.device_id,
            "loungeIdToken": self.screen["loungeToken"], "VER": 8, "CVER": 1, "v": 2,
        }

    def _headers(self) -> dict:
        return {"X-YouTube-LoungeId-Token": self.screen["loungeToken"]}

    def _call(self, params: dict, data: dict | None = None, timeout: float = 30):
        try:
            return self.http(BIND, params=params, data=data, headers=self._headers(), timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise TokenExpired() from e
            if e.code in (400, 404, 410):
                raise SessionExpired() from e
            raise

    def _dispatch(self, events: list):
        for item in events:
            try:
                eid, (name, *args) = item
            except (TypeError, ValueError):
                continue
            self.aid = max(self.aid, eid) if isinstance(eid, int) else self.aid
            if name == "c":
                self.sid = args[0]
            elif name == "S":
                self.gsession = args[0]
            elif name in ("stop", "loungeScreenDisconnected"):
                raise SessionExpired()
            elif self.on_event:
                self.on_event(name, args[0] if args else {})

    def connect(self):
        self.rid = 1
        self.aid = self.ofs = 0
        self.sid = self.gsession = None
        params = {**self._base(), "RID": self.rid, "CI": 0, "auth_failure_option": "send_error"}
        data = {
            "app": APP, "mdx-version": 3, "name": DEVICE_NAME, "id": self.device_id,
            "device": "REMOTE_CONTROL", "capabilities": "que,dsdtr,atp", "magnaKey": "cloudPairedDevice",
            "ui": "false", "theme": "cl",
        }
        with self._call(params, data) as r:
            parser = ChunkParser()
            self._dispatch(parser.feed(r.read().decode("utf-8", "replace")))
        if not (self.sid and self.gsession):
            raise SessionExpired()
        self.connected = True

    def poll(self, stop: threading.Event):
        """One long-poll: streams events until YouTube closes it (a few minutes)."""
        params = {**self._base(), "SID": self.sid, "gsessionid": self.gsession, "AID": self.aid,
                  "RID": "rpc", "CI": 0, "TYPE": "xmlhttp"}
        parser = ChunkParser()
        with self._call(params, timeout=300) as r:
            while not stop.is_set():
                line = r.readline()
                if not line:
                    return
                self._dispatch(parser.feed(line.decode("utf-8", "replace")))

    def command(self, name: str, **args):
        self.rid += 1
        params = {**self._base(), "SID": self.sid, "gsessionid": self.gsession, "AID": self.aid, "RID": self.rid}
        data = {"count": 1, "ofs": self.ofs, "req0__sc": name}
        data.update({f"req0_{k}": v for k, v in args.items()})
        self.ofs += 1
        with self._call(params, data) as r:
            r.read()


# ------------------------------------------------------------ ad handling ----

class AdHandler:
    """Turns ad events into Skip / Mute commands."""

    def __init__(self, send):
        self.send = send            # send(command_name, **args)
        self.volume = "100"
        self.user_muted = False
        self.we_muted = False

    def mute(self, on: bool):
        if on == self.we_muted or (on and self.user_muted):
            return
        self.we_muted = on
        self.send("setVolume", volume=self.volume, muted="true" if on else "false")
        if on:
            STATS.add("tv_ads_muted")

    def skip(self):
        self.send("skipAd")
        STATS.add("tv_ads_skipped")

    def __call__(self, name: str, data: dict):
        data = data if isinstance(data, dict) else {}
        if name == "onVolumeChanged":
            self.volume = str(data.get("volume", self.volume))
            if not self.we_muted:
                self.user_muted = data.get("muted") == "true"
        elif name == "adPlaying":
            self.mute(True)
        elif name == "onAdStateChange":
            state = str(data.get("adState", ""))
            if data.get("isSkipEnabled") == "true":
                self.skip()
            elif state == "0":                       # ad over, back to the video
                self.mute(False)
            else:
                self.mute(True)


# --------------------------------------------------------------- runtime ----

class TvSkipper:
    """Keeps a session open to every paired TV, reconnecting as needed."""

    def __init__(self, confdir: Path, http=_http):
        self.store = Store(confdir)
        self.http = http
        self.stop = threading.Event()
        self.threads: dict[str, threading.Thread] = {}
        self.status: dict[str, str] = {}

    def start(self):
        for screen in list(self.store.screens):
            self._spawn(screen)
        return self

    def pair(self, code: str) -> dict:
        screen = pair(code, self.http)
        self.store.upsert(screen)
        self._spawn(screen)
        _log(f"paired with {screen['name']}")
        return screen

    def unpair(self, screen_id: str) -> bool:
        self.status.pop(screen_id, None)
        return self.store.remove(screen_id)

    def snapshot(self) -> list[dict]:
        return [{"id": s["screenId"], "name": s["name"], "status": self.status.get(s["screenId"], "starting")}
                for s in self.store.screens]

    def _spawn(self, screen: dict):
        sid = screen["screenId"]
        if sid in self.threads and self.threads[sid].is_alive():
            return
        t = threading.Thread(target=self._run, args=(sid,), daemon=True, name=f"cleartube-tv-{sid[:6]}")
        self.threads[sid] = t
        t.start()

    def _screen(self, sid: str) -> dict | None:
        return next((s for s in self.store.screens if s["screenId"] == sid), None)

    def _run(self, sid: str):
        backoff = 5
        while not self.stop.is_set():
            screen = self._screen(sid)
            if screen is None:              # unpaired
                return
            lounge = Lounge(screen, self.store.data["device_id"], self.http)
            lounge.on_event = AdHandler(lambda name, **a: lounge.command(name, **a))
            started = time.monotonic()
            try:
                lounge.connect()
                self.status[sid] = "connected"
                backoff = 5
                while not self.stop.is_set() and self._screen(sid) is not None:
                    t = time.monotonic()
                    lounge.poll(self.stop)
                    if time.monotonic() - t < 1:     # an instant empty reply: don't spin
                        self.stop.wait(1)
            except TokenExpired:
                self.status[sid] = "refreshing login"
                try:
                    refresh_token(screen, self.http)
                    self.store.save()
                except (OSError, ValueError, KeyError, IndexError) as e:
                    self.status[sid] = "needs re-pairing"
                    _log(f"{screen['name']}: token refresh failed ({e}); pair again")
            except SessionExpired:
                pass                        # normal every so often; reconnect below
            except (OSError, ValueError, KeyError, TypeError) as e:
                self.status[sid] = "offline (retrying)"
                _log(f"{screen['name']}: {e}")
            if lounge.connected and time.monotonic() - started > 30:   # was working: reconnect quickly
                self.stop.wait(1)
            else:                           # never got in: back off so we don't hammer YouTube
                self.stop.wait(backoff)
                backoff = min(backoff * 2, 300)


def start(confdir: Path) -> TvSkipper:
    return TvSkipper(confdir).start()


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m cleartube_net.tv", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--confdir", type=Path, default=Path.home() / ".cleartube")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("pair", help="pair with a TV using its 'Link with TV code' code")
    sp.add_argument("code", nargs="+")
    sub.add_parser("list", help="list paired TVs")
    su = sub.add_parser("unpair", help="forget a TV")
    su.add_argument("screen_id")
    sub.add_parser("run", help="skip/mute ads on paired TVs until Ctrl-C")
    args = p.parse_args(argv)

    if args.cmd == "pair":
        store = Store(args.confdir)
        screen = pair(" ".join(args.code))
        store.upsert(screen)
        print(f"Paired with {screen['name']}. Now run:  python -m cleartube_net.tv run")
    elif args.cmd == "list":
        for s in Store(args.confdir).screens:
            print(s["screenId"], s["name"])
    elif args.cmd == "unpair":
        print("removed" if Store(args.confdir).remove(args.screen_id) else "not found")
    else:
        skipper = start(args.confdir)
        if not skipper.store.screens:
            p.exit(1, "No TVs paired yet. Run the 'pair' command first.\n")
        _log("running; Ctrl-C to stop")
        try:
            while True:
                time.sleep(5)
        except KeyboardInterrupt:
            skipper.stop.set()
        print(STATS.snapshot()["counts"])


if __name__ == "__main__":
    main()
