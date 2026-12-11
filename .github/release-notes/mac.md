> **New to this? Follow the [step-by-step guide](https://github.com/aaryanbindage/ClearTube/blob/main/INSTALL.md#mac)**: no tech skills needed.

ClearTube for Safari on Mac. Strips YouTube video ads before they load, skips any that get through, and hides promoted videos and banners.

### Install
1. Download **ClearTube-macOS.zip**, unzip it, and move **ClearTube.app** to Applications.
2. This build isn't notarized by Apple. The first time, **right-click ClearTube.app → Open → Open**. If macOS still refuses, run `xattr -dr com.apple.quarantine /Applications/ClearTube.app` in Terminal.
3. Safari only loads extensions that aren't App Store-signed when you allow it:
   - **Safari → Settings → Advanced →** turn on **Show features for web developers**.
   - **Develop → Allow Unsigned Extensions** (Safari turns this off again each time it quits).
4. Open ClearTube and click **Open Safari Extension Settings**. Turn on ClearTube, then set youtube.com to **Allow**.

Requires macOS 13 or later.

The unsigned-extension step goes away with a build signed with an Apple Developer ID. To sign it yourself, build from source: `cd apple && xcodegen generate`, then set your team in Xcode.
