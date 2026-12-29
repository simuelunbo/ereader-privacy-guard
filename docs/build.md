# Build and test

The Kotlin `policy` module identifies the reader, filters installed apps and returns a blocking plan. It has no Android dependencies. The USB installer runs on the computer. No Python runtime goes into the APK.

In the Android `app` module, [Main](../app/src/main/kotlin/local/poke7/guard/Main.kt) handles VPN consent. [Guard](../app/src/main/kotlin/local/poke7/guard/Guard.kt) starts and stops the service’s [session](../app/src/main/kotlin/local/poke7/guard/session/FirewallSession.kt). The session checks the installed apps again before opening the VPN. [FirewallModel](../app/src/main/kotlin/local/poke7/guard/ui/FirewallModel.kt) shows that session’s actual list until the VPN disconnects.

Keep each named Kotlin type in its own file. Put Android package lookups in `inventory`, VPN setup and notifications in `vpn`, connection lifetime and packet handling in `session`, and Compose screen state in `ui`.

## Build locally

1. Install a Gradle-compatible JDK (the project targets Java 17), Android SDK 37.1 and the SDK build tools. Set `ANDROID_HOME` and put `apksigner` and `aapt` on your PATH.
2. Run `./gradlew :policy:test :app:testDebugUnitTest :app:lintRelease :app:assembleRelease`. The release uses R8 and resource shrinking.
3. Run `python3 -m unittest discover -s tools` with Python 3.9 or later. These tests use simulated devices.
4. Sign `app/build/outputs/apk/release/app-release-unsigned.apk` with your own key for testing. Install it on a test device without the published app. Android rejects updates signed with a different key.
5. To build both setup ZIPs, run `python3 tools/bundle_setup.py signed.apk dist` with the signed file. Each ZIP includes the same APK, its SHA-256 checksum, the setup scripts and one launcher.

The launchers download pinned Python and Android Platform Tools archives with consent. See [Mac.command](../tools/launchers/Mac.command) and [Windows.cmd](../tools/launchers/Windows.cmd) for the URLs and checksums. When changing release versions, update the Android version, installer checks, tests and download links together.

## Changing the block list

1. Check which packages identify the firmware and which ones need blocking. For new readers, exclude the launcher, reader, keyboard, browser, dictionary, settings and file transfer apps from blocking. The Moaan browser, for example, identifies the reader and stays online.
2. Keep [Targets.kt](../policy/src/main/kotlin/local/poke7/guard/Targets.kt), the [manifest queries](../app/src/main/AndroidManifest.xml) and [USB checks](../tools/reader_audit.py) in sync. Update the [English](readers.md) and [Korean](readers.ko.md) guides.
3. Cover matches, exclusions and ambiguous devices in [PolicyTest.kt](../policy/src/test/kotlin/local/poke7/guard/PolicyTest.kt). [Inventory.kt](../app/src/main/kotlin/local/poke7/guard/inventory/Inventory.kt) checks app identities. [Tunnel.kt](../app/src/main/kotlin/local/poke7/guard/vpn/Tunnel.kt) rejects an empty list because [Android would route every app through the VPN](https://developer.android.com/reference/android/net/VpnService.Builder#addAllowedApplication(java.lang.String)).
4. Run the tests above. Check the preview on the reader, start blocking and confirm that a listed app loses access while a separate reading app can download a book. Check sleep, reboot and disconnect.

### Package references

Published package lists for [BOOX Go 10.3](https://appsec.space/posts/onyx-boox-go-10.3/), [Bigme B6 Color](https://gist.github.com/omgmog/2c0987faac4d7e4bc907af4e6830168c) ([B6 system apps](https://github.com/daaaaan/bigme-b6-mt6765)), [Meebook M6C](https://github.com/arpan2711/meebook-m6c-jailbreak/blob/f54131fff6fe3ddf104d21c63c8010b748fd2c72/docs/debloat-candidates.md) and [Moaan InkPalm 5 Mini](https://jacob.earth/post/2025/inkpalm-5-mini-ereader-setup/) identify preinstalled apps. They don’t show what those apps send.

The [Hanvon PA6 records](https://github.com/chenxiex/calibre-cloud/blob/892e927df280c598bae1b26cb9923cc0669ec2b0/app/verification/phase-3.md) and [iReader Neo 2 inventory](https://github.com/hashi173/MIRACLE-Ireader/blob/5dbe92c1e77f570a397b2615457fcf35f6a21b5a/docs/quality/neo2-live-audit.json) did not identify a separate store, cloud, sync or AI app to block. Neither device has its own rule.
