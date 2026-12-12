# ClearTube

A YouTube ad filter for **Chrome**, **Mac (Safari)**, **iPhone/iPad (Safari)**, **Windows**, and a **Raspberry Pi** that covers your whole network and skips ads in the YouTube app on **Apple TV** and other TVs. They all share the same filtering code.

| Platform | What it is | Where |
|---|---|---|
| Chrome, Edge, Brave, Arc | browser extension | `extension/` |
| Mac, iPhone, iPad | Safari extension inside an app | `apple/` |
| Windows | `ClearTube.exe`: filters every browser on the PC | `network/windows/` |
| Raspberry Pi | DNS ad blocker for the network + YouTube filtering proxy + TV ad skipper | `network/pi/` |
| Apple TV, smart TVs | the Pi (or any computer) skips/mutes ads in the YouTube app | `network/cleartube_net/tv.py` |

**Just want to install it? Follow the [step-by-step install guide](INSTALL.md)**, written for everyone, no tech skills needed.

## How it works

ClearTube uses three layers, so an ad that gets past one layer is caught by the next:

1. **Ad data is stripped before the player sees it** (`extension/src/inject.js`). The script runs in the page and removes `adPlacements`, `adSlots`, `playerAds` and `adBreakHeartbeatParams` from YouTube's player responses. It does this through `JSON.parse`, `Response.json()`, and the inline `ytInitialPlayerResponse` bootstrap. With no ad data, the player never schedules the ads.
2. **Ad and tracking requests are blocked** (`extension/rules/ad_rules.json`). `declarativeNetRequest` blocks DoubleClick, Google ad syndication and the IMA SDK, plus YouTube's `/pagead`, `/api/stats/ads`, `/ptracking` and mid-roll endpoints.
3. **Leftover ads are skipped and hidden** (`extension/src/content.js` and `content.css`).
   - If a video ad still plays, ClearTube mutes it, jumps to its end and clicks Skip.
   - Overlay ads get closed, and the "ad blockers are not allowed" dialog gets removed.
   - Promoted videos, feed ads, masthead banners, merch shelves and the mobile-web ad slots are hidden with CSS.

The popup has an on/off switch and shows how many ads have been blocked.

```
extension/        the web extension (Chrome + Safari share this folder)
apple/            Xcode project spec (XcodeGen) for the Mac and iOS Safari containers
network/          Python filter for Windows and Raspberry Pi (DNS + YouTube proxy)
test/             Node tests for the ad-stripping logic
scripts/          icon generator, validator, Chrome packager
```

## Chrome (also Edge, Brave, Arc)

1. Open `chrome://extensions` and turn on **Developer mode**.
2. Click **Load unpacked** and select the `extension/` folder.
3. Reload any open YouTube tabs.

To build a Web Store zip, run `npm run package:chrome`. The zip is written to `dist/`.

## Mac and iPhone (Safari)

Safari extensions have to ship inside an app, and the app is built with Xcode on a Mac.

```sh
brew install xcodegen
cd apple
xcodegen generate
open ClearTube.xcodeproj
```

- **Mac:** run the `ClearTube-macOS` scheme. Click **Open Safari Extension Settings**, turn on ClearTube, and allow it on youtube.com.
  - If the app isn't signed with your Apple ID team, first turn on Safari's developer settings: **Safari → Settings → Advanced → Show features for web developers**. Then go to **Develop → Allow Unsigned Extensions**.
- **iPhone/iPad:** pick your team under *Signing & Capabilities* for both iOS targets, then run `ClearTube-iOS` on your device.
  - Then go to **Settings → Apps → Safari → Extensions → ClearTube**, turn it on, and set youtube.com to **Allow**.
  - Watch YouTube at **m.youtube.com** in Safari. The YouTube app itself can't be filtered, because iOS doesn't let extensions run inside other apps.

The `apple/` targets don't keep their own copy of the web extension. A build phase copies `extension/` into each `.appex`, so a change to the shared code reaches every platform.

## Windows

`ClearTube.exe` filters YouTube in every browser on the PC (Chrome, Edge, Firefox, Brave), with no extension needed.

```
ClearTube.exe              run it (Ctrl+C or close the window to stop)
ClearTube.exe install      start automatically when you sign in
ClearTube.exe uninstall    remove autostart, the proxy setting and the certificate
ClearTube.exe status
```

The first time it runs, Windows asks you to confirm a certificate. That certificate lets ClearTube rewrite YouTube pages, and it's **name-constrained to YouTube domains**, so it can't be used to read any other site. It's installed for your user only and doesn't need admin rights.

While running, ClearTube sets Windows' *proxy setup script* to a local PAC file. The PAC sends only YouTube and known ad networks through the filter; all other traffic goes direct. When ClearTube exits, it puts your previous setting back. Stats are at http://127.0.0.1:8971/.

To build the exe: `powershell -ExecutionPolicy Bypass -File network\windows\build.ps1`. It writes `dist\ClearTube.exe`.

## Raspberry Pi (whole network)

| Pi | OS | What you get |
|---|---|---|
| Pi 3 / 4 / 5 / Zero 2 W | 64-bit Raspberry Pi OS | **Full**: DNS blocking, TV ad skipper, YouTube filtering proxy |
| Pi Zero W / Pi 1 / Pi 2, or any 32-bit OS | 32-bit Raspberry Pi OS (Bookworm or newer) | **Lite**: DNS blocking and TV ad skipper; no proxy |

The installer picks Lite automatically on a 32-bit OS (or pass `--lite`). Lite needs nothing beyond Python's standard library, so it installs in seconds, and with the StevenBlack list loaded it uses roughly 50–80 MB of the Zero W's 512 MB. The proxy is left out there because decrypting and rewriting YouTube traffic on a single 1 GHz ARMv6 core would slow YouTube down, and its dependencies (mitmproxy, cryptography) don't ship ready-made for ARMv6. The Pi Zero W only has 2.4 GHz Wi-Fi, so put it where the signal is good; every DNS lookup on the network goes through it.

```sh
git clone https://github.com/aaryanbindage/ClearTube && cd ClearTube
sudo ./network/pi/install.sh
```

Then open `http://<pi-address>/` for the dashboard and setup guide. The Pi provides three layers:

1. **DNS ad blocking for every device.** In your router, set the DNS server to the Pi. Every phone, laptop, TV and app on the network then stops reaching ad and tracking networks, using the built-in list plus the StevenBlack hosts list (refreshed daily).
2. **YouTube video ads, per device.** DNS can't stop YouTube's in-video ads, because they come from the same servers as the videos. Pi-hole has the same limit. For those, a device installs the Pi's certificate and switches its proxy to *Automatic*. The Pi answers WPAD lookups, so many devices find the proxy on their own. The YouTube pages that device loads then have ads stripped out, exactly like the browser extension does.
   - This works in browsers on any OS. The YouTube **apps** (iOS, Android, TV) pin Google's certificates, so no network filter can change what they receive. (Full install only.)
3. **Apple TV and smart TVs.** On the TV, open YouTube → Settings → *Link with TV code*, and type the code into the dashboard. The Pi joins the TV's YouTube app as a remote control, like a phone does, and YouTube then tells it when an ad starts. It presses **Skip** as soon as YouTube allows it (usually after 5 seconds) and mutes ads that can't be skipped, restoring the volume afterwards. Ads still start on screen; they're cut short or silenced rather than removed. Built for Apple TV; it uses the same protocol as every YouTube TV app with "Link with TV code", so Android/Google TV, Fire TV and smart TVs should work too.
   - No Pi? Any computer with Python 3.11+ can do it: `cd network && python -m cleartube_net.tv pair 123 456 789 012`, then `python -m cleartube_net.tv run`. (Mac with Python from python.org: run its *Install Certificates.command* once first, or HTTPS requests fail.)

Settings are in `/etc/cleartube/cleartube.conf`, for example `--no-dns` if you already run Pi-hole. Logs: `journalctl -u cleartube -f`.

### Security notes

- The proxy decrypts **only** `youtube.com`, `youtube-nocookie.com` and `youtubei.googleapis.com`. Every other HTTPS connection passes through as an opaque tunnel.
- The CA certificate has a critical *Name Constraints* extension limiting it to those domains. Even if its key were stolen, it couldn't be used to impersonate your bank or email.
- The CA key stays on the Pi (`/var/lib/cleartube`, mode 600, owned by the unprivileged `cleartube` user). On Windows it's in `%LOCALAPPDATA%\ClearTube`.

## Development

```sh
npm test   # runs the ad-stripping tests and validates the manifest, rules and scripts
python scripts/make_icons.py   # regenerates all icons (needs Pillow)

cd network && pip install mitmproxy
python -m unittest tests.test_net tests.test_tv   # network filter + TV skipper tests
python -m cleartube_net --no-dns --web-port 8081   # run the filter locally
```

CI (`.github/workflows/build.yml`) does the following:
- runs all the tests and packages the Chrome zip;
- builds unsigned macOS and iOS-simulator apps, and checks that `manifest.json` ends up at the root of each Safari extension bundle;
- builds `ClearTube.exe`;
- runs the Pi installer on an ARM64 Linux machine (the same CPU type as a Pi) and checks DNS blocking, the dashboard and YouTube filtering end to end, then does the same for a `--lite` install (what a Pi Zero W gets).

## Notes

The TV ad skipper uses YouTube's remote-control ("Lounge") protocol, which isn't publicly documented. If it stops skipping, run `python -m cleartube_net.tv run` and look at what it prints; the event names it reacts to are in `AdHandler` in `tv.py`.

YouTube changes its ad delivery often. When ads start getting through, the usual fix is a new key in `AD_KEYS` (in both `inject.js` and `network/cleartube_net/rules.py`) or a new selector in `content.css`. The Windows and Pi versions inject `content.css`, `inject.js` and `content.js` straight from `extension/src`, so those changes reach every platform.

## License

MIT
