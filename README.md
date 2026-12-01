# Piano Coach

Piano practice with a MIDI keyboard: chord quiz, scale practice, progressive chord levels
and sight reading (treble and bass clef). It runs on a desktop computer and on Android
phones and tablets.

## Running on a computer

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python main.py
```

Connect a MIDI keyboard by USB. The app finds it automatically, even if you plug it in after
starting the app.

## Building and installing on an Android tablet

The app is packaged for Android with [Buildozer](https://buildozer.readthedocs.io/). The
piano connects to the tablet through a USB-OTG adapter.

### What you need

- **A Linux computer to build on.** Buildozer doesn't build Android apps on Windows (use WSL)
  and only partly supports macOS.
- **JDK 17** and **adb**. On Debian/Ubuntu:
  ```bash
  sudo apt install openjdk-17-jdk adb
  ```
- **Buildozer**, installed in the project's virtual environment:
  ```bash
  source .venv/bin/activate
  pip install buildozer
  ```
  Buildozer also needs some build tools: `git`, `zip`, `unzip`, `autoconf`, `libtool`,
  `pkg-config`, `zlib1g-dev`, `libncurses-dev`, `cmake`, `libffi-dev` and `libssl-dev`.
  If the build stops with a missing-tool error, install that package with `apt`.
- **A tablet running Android 7.0 or newer, with a 64-bit (arm64) processor.** Almost every
  tablet from the last several years qualifies.
- **A USB-OTG adapter** (USB-C or micro-USB to USB-A) to connect the piano's USB cable to the
  tablet.

### 1. Build the APK

From the project folder:

```bash
source .venv/bin/activate
buildozer android debug
```

The result is `bin/pianocoach-0.1.0-arm64-v8a-debug.apk`.

The first build takes a long time (often 20–40 minutes), because Buildozer downloads the
Android SDK and NDK and compiles Python and pygame for Android. These are kept in
`.buildozer/`, so later builds take a few minutes.

Rebuild whenever you change the code. The APK contains a copy of the app's files at the time
of the build.

### 2. Prepare the tablet (first time only)

1. **Turn on Developer options:** open **Settings → About tablet** and tap
   **Build number** seven times. On some tablets it's under
   **About tablet → Software information**.
2. **Turn on USB debugging:** open **Settings → Developer options** and turn on
   **USB debugging**.
3. **Connect the tablet to the computer** with a USB cable, then tap **Allow** on the
   *Allow USB debugging?* prompt. Tick *Always allow from this computer* to skip the prompt
   next time.
4. **Check that the computer can see the tablet:**
   ```bash
   adb devices
   ```
   The tablet should be listed as `device`. If it shows `unauthorized`, look for the prompt on
   the tablet. If it isn't listed at all, try another cable; some cables only charge.

### 3. Install and run

With the tablet connected:

```bash
buildozer android deploy run logcat
```

This installs the app, starts it, and shows its log output in the terminal. The log helps if
the app crashes on startup. Press Ctrl+C to stop the log; the app keeps running.

To install without starting the app or showing the log:

```bash
adb install -r bin/pianocoach-0.1.0-arm64-v8a-debug.apk
```

Installing a new build over the old one keeps your saved progress. Uninstalling the app
deletes it.

### 4. Play

1. Unplug the tablet from the computer.
2. Plug the USB-OTG adapter into the tablet, then plug the piano's USB cable into the adapter.
3. Open **Piano Coach**. The app looks for a piano every second, so the order doesn't matter.
   Once it's found, the piano's name appears just above the on-screen keyboard.

Touch works like a mouse: tap menu items and level cards, use the on-screen **Back** button,
and tap to close the results screens. The tablet's own Back gesture or button also goes back.

### Troubleshooting

| Problem | What to try |
|---|---|
| "No MIDI device found" with the piano plugged in | Check that the adapter is a real OTG adapter and that the piano is switched on. Some tablets need **OTG** turned on in Settings. Some pianos need more power than a tablet provides; try a powered USB hub. |
| The app closes right after opening | Run `buildozer android deploy run logcat` with the tablet connected and look for the Python error near the end of the log. |
| The build fails partway through | Read the first error in the output; it's usually a missing build tool (see *What you need*). If a build was interrupted, `buildozer android clean` followed by a new build often fixes it. |
| The app isn't offered for installation on the tablet | The app requires Android's MIDI support (Android 7.0+). Some very cheap tablets don't have it. |
