> **New to this? Follow the [step-by-step guide](https://github.com/aaryanbindage/ClearTube/blob/main/INSTALL.md#windows-computer)**: no tech skills needed.

ClearTube for Windows filters YouTube ads in **every browser on your PC** (Chrome, Edge, Firefox, Brave), with no extension needed.

### Downloads
- **ClearTube-Setup.exe** (recommended). Installs ClearTube for your user (no admin needed), adds it to the Start menu, and can start it automatically when you sign in.
- **ClearTube-Windows-portable.zip**. Just `ClearTube.exe`; run it from anywhere.
- **Source code**, below.

### First run
Windows asks you to confirm installing the **ClearTube certificate**. Click **Yes**. ClearTube needs it to remove ads from YouTube pages. The certificate is technically restricted to YouTube domains, so it can't be used to read any other site.

While running, ClearTube points Windows' automatic proxy setting at itself. Only YouTube and known ad networks go through it; everything else connects directly. Reload open YouTube tabs after starting it.

- Stats: http://127.0.0.1:8971/ (also in the Start menu as *ClearTube Dashboard*)
- Uninstall from **Settings → Apps**, or run `ClearTube.exe uninstall`. Either one restores your proxy setting and removes the certificate.

Note: Windows SmartScreen may warn that the app is unrecognized because it isn't code-signed. Click **More info → Run anyway**.

While ClearTube runs, YouTube's web notifications and offline mode don't work.
