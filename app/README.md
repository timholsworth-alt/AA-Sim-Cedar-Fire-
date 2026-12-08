# AA 230 Trainer — iOS and Android app

This folder wraps the web trainer (`../index.html`) as a native app with
[Capacitor](https://capacitorjs.com). The game code is the same file; the app
build adds:

- **Native speech.** `src/native-shim.js` stands in for the browser's speech
  API. Recognition uses the phone's own recognizer (Apple / Google), and
  radio voices use the system voices, which sound better than browser TTS.
  On iPhone/iPad you can install better voices under
  Settings → Accessibility → Spoken Content → Voices (e.g. an "Enhanced" or
  "Premium" English voice) and the trainer picks them up.
- **Offline.** three.js and the fonts ship inside the app, so it runs with
  no signal. Speech recognition may still need a connection on some devices.
- Landscape only on phones, full screen, its own icon.

You only edit `../index.html`. `npm run build` copies it into `www/` each time.

## Build it

Every push to `main` that touches the trainer runs **Actions → App build**:

- **Android:** download `aa230-android-debug` from the run's Artifacts, unzip,
  and open `app-debug.apk` on an Android phone (allow "install unknown apps").
- **iOS:** the run confirms the Xcode project compiles. To run it on a device
  you need a Mac with Xcode:

```sh
cd app
npm install
npm run ios        # builds www, syncs, opens Xcode
```

In Xcode, pick your team under Signing & Capabilities, plug in the iPad, and
press Run. `npm run android` does the same in Android Studio.

## Publish to the stores

| | Apple App Store | Google Play |
|---|---|---|
| Account | Apple Developer Program, $99/year | Play Console, $25 once |
| Upload | Xcode → Product → Archive → Distribute | `./gradlew bundleRelease` (signed .aab) |
| Testing first | TestFlight (up to 10,000 testers by link) | Internal / closed testing track |
| Needs | Privacy policy URL, screenshots, mic + speech usage text (already in Info.plist) | Privacy policy, data safety form, screenshots |

The app ID is `io.github.timholsworth.aa230` (in `capacitor.config.json`).
Change it **before** the first store upload. After that it is permanent.

## Files

- `src/native-shim.js` — native speech bridge (recognition + voices)
- `scripts/build-www.mjs` — builds `www/` from `../index.html`
- `capacitor.config.json` — app name, ID
- `android/`, `ios/` — native projects (generated, plus mic/speech permissions and orientation)
- `assets/` — icon and splash sources (`npx @capacitor/assets generate` rebuilds them)
