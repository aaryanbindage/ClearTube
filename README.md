# ClearTube

A YouTube ad filter for **Chrome**, **Mac (Safari)**, and **iPhone/iPad (Safari)**, all built from one web extension.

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

## Development

```sh
npm test   # runs the ad-stripping tests and validates the manifest, rules and scripts
python scripts/make_icons.py   # regenerates all icons (needs Pillow)
```

CI (`.github/workflows/build.yml`) runs the tests, packages the Chrome zip, and builds unsigned macOS and iOS-simulator apps. It also checks that `manifest.json` ends up at the root of each Safari extension bundle.

## Notes

YouTube changes its ad delivery often. When ads start getting through, the usual fix is a new key in `AD_KEYS` (`inject.js`) or a new selector in `content.css`.

## License

MIT
