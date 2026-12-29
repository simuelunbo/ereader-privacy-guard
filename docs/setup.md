# Set up over USB

[Back to installation](../README.md) · [한국어](setup.ko.md)

Use your own computer. USB debugging lets an approved computer install apps and change settings on your reader. If you prefer to leave it off, use the standalone APK for the firewall.

## Connect the reader

1. Unlock your reader. In Settings, look for **USB debugging**. On some BOOX readers, check **Apps → App management**. On standard Android, tap **Build number** seven times under **About device**, then open [Developer options](https://developer.android.com/studio/debug/dev-options) and turn on **USB debugging**. Menu names vary by firmware.
2. Use a USB data cable. Unplug other Android devices. Open the extracted setup folder on an Intel or Apple silicon Mac, or a Windows 10 or 11 x64 PC.
3. Double-click **Mac.command** or **Windows.cmd**. The computer launchers are unsigned. If your computer blocks the file or you don't trust it, stop and use the [Android app only](../README.md). Keep your computer’s security protections on.
4. Review the [Android SDK terms](https://developer.android.com/studio/terms). Enter **Y** if you agree. Setup fetches Python and Google's Android Platform Tools on first use and checks the downloads. It caches them on this computer. Nothing needs to be installed system-wide.
5. In the menu, press **Enter** to install. If the reader asks for USB access, approve this computer. If setup asks you to retry, type **R** and press **Enter**. If Windows still can't find the reader, check the [manufacturer's USB driver](https://developer.android.com/studio/run/oem-usb).
6. Check the model and proposed changes. Enter **Y** to continue or press **Enter** to cancel. Approve installation on the reader if asked. Leave it connected until setup finishes.
7. Turn off USB debugging. In the app, check the selected apps and tap **Start blocking**. Approve Android's VPN request. If the screen already says **Blocking**, the firewall is running.

## Check or undo

- **Check after a restart or update.** Reconnect over USB and choose **2**. On the Poke7, check how many apps still have system log access. If permissions return, choose **1** again. The original backup stays on the computer.
- **Restore permissions.** Run setup from the same computer account, connect the same Poke7 and choose **3**. Keep the backup in `~/.poke7-privacy-guard/`. Removed apps stay removed. Turn off USB debugging when finished.
- **Stop blocking.** In Android VPN settings, turn off **Always-on VPN** and disconnect the firewall. This restores normal network access without changing log permissions.

## What remains visible

The firewall blocks all traffic Android routes to it from listed apps. It cannot identify trackers, filter by country or prevent other apps from going online. Another VPN or the reader freezing the firewall can interrupt blocking.

The extra permission step is limited to the Android 11 Poke7 with one owner profile. It restricts up to 15 independent ONYX apps and the factory test app's access to usage statistics. It leaves shared system permissions alone. Android and apps can still write their own logs. [Details and manual commands](../tools/README.md)
