> **New to this? Follow the [step-by-step guide](https://github.com/aaryanbindage/ClearTube/blob/main/INSTALL.md#iphone-or-ipad)**: no tech skills needed.

ClearTube for Safari on iPhone and iPad. It filters YouTube ads on **m.youtube.com in Safari**. The YouTube app itself can't be filtered, because iOS doesn't let extensions run inside other apps.

### Install
iOS only installs apps signed by Apple, so this **unsigned .ipa has to be signed with your own Apple ID** when you install it:

1. Download **ClearTube-iOS-unsigned.ipa**.
2. Install it with a sideloading tool such as [AltStore](https://altstore.io) or [Sideloadly](https://sideloadly.io), signing in with your Apple ID.
   - **Free Apple ID:** the app has to be refreshed every 7 days. AltStore can do this automatically.
   - **Paid developer account:** it lasts a year.
3. On the iPhone, go to **Settings → Apps → Safari → Extensions → ClearTube**. Turn it on, and under Permissions set youtube.com to **Allow**.
4. Watch YouTube at **m.youtube.com** in Safari.

You can also build and install it straight from Xcode on a Mac: `cd apple && xcodegen generate`, pick your team, then run `ClearTube-iOS` on your device.

Requires iOS 17 or later.
