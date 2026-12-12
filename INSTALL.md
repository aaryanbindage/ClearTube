# How to install ClearTube

ClearTube removes ads from YouTube. Pick the device you want it on:

- [Windows computer](#windows-computer) (easiest: works in every browser)
- [Google Chrome](#google-chrome) (also Microsoft Edge and Brave, on any computer)
- [Mac](#mac) (for Safari)
- [iPhone or iPad](#iphone-or-ipad) (for Safari; needs a computer to set up)

Each section takes about 5 minutes. You never have to type any code.

> **Is it safe?** ClearTube is free and open source: anyone can read exactly what it does. Your computer will show a few "are you sure?" warnings during setup. These show up only because ClearTube isn't sold through an app store, and this guide tells you exactly which button to press each time.

---

## Windows computer

This works in every browser on the PC at once: Chrome, Edge, Firefox, all of them.

### 1. Download

Click here: **[Download ClearTube-Setup.exe](https://github.com/aaryanbindage/ClearTube/releases/download/windows-v1.0.0/ClearTube-Setup.exe)**

Your browser may ask whether to keep the file. Choose **Keep**.

### 2. Open it

Open your **Downloads** folder and double-click **ClearTube-Setup**.

A blue box might say **"Windows protected your PC"**. That's normal for free apps.
1. Click the small **More info** link.
2. Click **Run anyway**.

### 3. Install

1. Leave the box **"Start ClearTube automatically when I sign in"** ticked.
2. Click **Next**, then **Install**, then **Finish**.

### 4. Say Yes to the certificate

A window titled **Security Warning** appears and mentions **"ClearTube YouTube Filter"**. Click **Yes**.

This lets ClearTube take ads out of YouTube pages. It only works on YouTube and can't see anything else you do.

### 5. Done

Close any YouTube tabs and open YouTube again. Ads should be gone.

**To check it's working:** open the Start menu and click **ClearTube Dashboard**. The numbers on that page go up as ads are blocked.

**To remove it:** Start menu → **Settings** → **Apps** → find **ClearTube** → **Uninstall**. Everything goes back to how it was.

---

## Google Chrome

These steps also work in **Microsoft Edge** and **Brave**, on Windows, Mac or Chromebook.

### 1. Download

Click here: **[Download ClearTube-Chrome.zip](https://github.com/aaryanbindage/ClearTube/releases/download/chrome-v1.0.0/ClearTube-Chrome.zip)**

### 2. Unzip it

- **Windows:** open **Downloads**, right-click **ClearTube-Chrome**, choose **Extract All…**, then **Extract**.
- **Mac:** open **Downloads** and double-click **ClearTube-Chrome.zip**.

You now have a folder called **ClearTube-Chrome**. Move it somewhere it won't get deleted, like your **Documents** folder. Chrome needs it to stay there.

### 3. Open the extensions page

1. Click the address bar at the top of Chrome.
2. Type `chrome://extensions` and press **Enter**. (In Edge, type `edge://extensions`.)
3. At the top right, turn on the **Developer mode** switch. (In Edge it's on the left.)

### 4. Add ClearTube

1. Click **Load unpacked**.
2. Find the **ClearTube-Chrome** folder and click it **once**. Don't open it.
3. Click **Select Folder**.

ClearTube appears in the list with a red icon.

> **Error saying "Manifest file is missing"?** You picked the wrong folder. Click **Load unpacked** again and choose the folder that has a file called `manifest.json` inside it.

### 5. Done

Reload any YouTube tabs.

**Tip:** click the puzzle-piece icon at the top right of Chrome, then the pin next to **ClearTube**. The ClearTube button stays visible, showing how many ads it blocked and an on/off switch.

Chrome may sometimes show a message about "developer mode extensions". Click the **X** to close it. ClearTube keeps working.

**To remove it:** go to `chrome://extensions` and click **Remove** under ClearTube.

---

## Mac

This is for the **Safari** browser. If you use Chrome on your Mac, follow the [Chrome steps](#google-chrome) instead, which are simpler.

### 1. Download and move it

1. Click here: **[Download ClearTube-macOS.zip](https://github.com/aaryanbindage/ClearTube/releases/download/mac-v1.0.0/ClearTube-macOS.zip)**
2. Open **Downloads** and double-click the zip. **ClearTube** appears.
3. Drag **ClearTube** into your **Applications** folder.

### 2. Open it the first time

1. Open **Applications**.
2. **Right-click** (or hold **Control** and click) **ClearTube**.
3. Choose **Open**.
4. A warning says Apple can't check it. Click **Open**.

> **No Open button?** Click **Done**. Go to the Apple menu  → **System Settings** → **Privacy & Security** and scroll down. Next to the message about ClearTube, click **Open Anyway**.

### 3. Let Safari use it

ClearTube isn't from the App Store, so Safari needs one extra setting:

1. Open **Safari**.
2. In the menu bar, click **Safari** → **Settings…** → **Advanced**.
3. Tick **Show features for web developers**. Close the window.
4. A new **Develop** menu appears at the top. Click **Develop** → **Allow Unsigned Extensions**. Type your Mac password if asked.

### 4. Turn it on

1. Go back to the **ClearTube** window and click **Open Safari Extension Settings**.
2. Tick the box next to **ClearTube**.
3. Click **Edit Websites…** (or look next to ClearTube), find **youtube.com**, and set it to **Allow**.

### 5. Done

Open YouTube in Safari. Ads should be gone.

> **Important:** Safari forgets step 3.4 every time you quit Safari completely. If ads come back after restarting your Mac, click **Develop** → **Allow Unsigned Extensions** again.

**To remove it:** drag **ClearTube** from Applications to the Trash.

---

## iPhone or iPad

ClearTube works in **Safari** on your iPhone, at **m.youtube.com**. It **can't** block ads inside the YouTube app; Apple doesn't let anything change other apps.

Apple only lets you install apps from the App Store. Getting ClearTube onto an iPhone takes a free helper program on a **Windows PC or Mac** and a USB cable. Allow about 15 minutes.

### 1. On your computer: get the files

1. Download ClearTube: **[ClearTube-iOS-unsigned.ipa](https://github.com/aaryanbindage/ClearTube/releases/download/ios-v1.0.0/ClearTube-iOS-unsigned.ipa)**
2. Download and install **Sideloadly** from [sideloadly.io](https://sideloadly.io). It's free.
   - On Windows you'll also need **iTunes**. Sideloadly tells you if it's missing.

### 2. Put ClearTube on the phone

1. Plug your iPhone into the computer with its cable. If the phone asks **"Trust This Computer?"**, tap **Trust**.
2. Open **Sideloadly**.
3. Drag **ClearTube-iOS-unsigned.ipa** into the Sideloadly window.
4. Type your **Apple ID email** (the one you use for the App Store) and click **Start**.
5. Type your Apple ID password when asked. It goes only to Apple, which uses it to approve the app for **your** phone.
6. Wait until it says **Done**.

### 3. On the iPhone: allow the app

1. Open **Settings** → **General** → **VPN & Device Management**.
2. Tap your email address, then **Trust**, then **Trust** again.
3. On iOS 16 or newer, also go to **Settings** → **Privacy & Security** → **Developer Mode**, turn it **on**, and let the phone restart. After the restart, tap **Turn On**.

### 4. Turn on ClearTube in Safari

1. Open **Settings** → **Apps** → **Safari** → **Extensions**. On older iPhones it's **Settings** → **Safari** → **Extensions**.
2. Tap **ClearTube** and turn it **on**.
3. Under **Permissions**, tap **youtube.com** and choose **Allow**.

### 5. Done

Open **Safari** and go to **m.youtube.com**. Ads should be gone.

> **Every 7 days:** with a free Apple ID, Apple makes the app stop opening after 7 days. To renew it, plug the phone in and repeat **step 2** in Sideloadly. Your settings are kept.

**To remove it:** press and hold the ClearTube icon on your Home Screen → **Remove App** → **Delete App**.

---

## Something not working?

| Problem | Try this |
|---|---|
| I still see an ad | Close the YouTube tab and open it again. YouTube changes often; check back for a newer ClearTube version. |
| YouTube shows "Ad blockers are not allowed" | Reload the page. ClearTube closes that message automatically. |
| Windows: the certificate window never appeared | Start menu → **ClearTube**. It asks again. |
| Videos won't load at all (Windows) | Start menu → Settings → Apps → uninstall ClearTube. Your internet goes straight back to normal. |

Still stuck? [Open an issue](https://github.com/aaryanbindage/ClearTube/issues) and describe what you see. A screenshot helps.

---

### For the tech-savvy person in the house: whole network on a Raspberry Pi

A Raspberry Pi (even a $15 Pi Zero W) can block ad websites for every device on your Wi-Fi, and skip or mute the ads in the YouTube app on your **Apple TV** or smart TV. See the [Raspberry Pi section of the README](README.md#raspberry-pi-whole-network).
