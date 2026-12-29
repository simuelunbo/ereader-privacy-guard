# Check your reader over USB

[English](README.md) · [한국어](README.ko.md)

For guided setup without installing Python, [download the USB installer](../README.md). The commands below are optional.

Run this optional Python tool on your computer. It adds nothing to the APK. It checks whether the firewall is installed and how Android's always-on VPN settings are configured. Those settings alone do not prove that a VPN is connected.

On the [four reader families](../docs/readers.md), the tool also checks selected built-in apps for permission to read system logs and usage statistics. A grant does not prove that an app read or sent anything.

## Check settings

1. Use a reader with just the owner profile. Install Python 3.9 or later and [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools) on your computer. Check that `python3 --version` and `adb version` work.
2. Enable USB debugging, connect the reader by USB and approve the computer on the reader.
3. From the repository root, run `python3 tools/privacy.py`. This is the same as `python3 tools/privacy.py audit`. Neither command makes changes.
4. If you have several readers connected, run `adb devices -l`. Replace `SERIAL` in `python3 tools/privacy.py --serial SERIAL audit` with the reader's serial number. The same option works with `apply` and `restore`.

For automatic startup, open Android's VPN settings and enable **Always-on VPN** for eReader Privacy Guard. Leave **Block connections without VPN** off so other apps can get online. Check the connection in Android. The tool leaves VPN settings alone.

## Limit access on the BOOX Poke7 with Android 11

Only this model and Android version support permission changes. The tool can revoke system log access from up to [15 ONYX apps](privacy.py) and restrict the factory test app's access to usage statistics. It skips shared Android user IDs, including the launcher. Changing a permission may restart an app and reduce diagnostic information available to BOOX support. Android and apps can still write logs.

1. Run `python3 tools/privacy.py apply`. Keep the original settings in `~/.poke7-privacy-guard/` on this computer.
2. Run `python3 tools/privacy.py` again. Look for `read logs: not granted` and `usage statistics: ignore` for the factory test app.
3. Recheck after a reboot or firmware update. Run `apply` again if previously restricted apps regained access. If the tool reports a new grant outside the backup, run `restore` before applying again.

## Restore

1. From the same computer and user account, run `python3 tools/privacy.py restore`. Removing the APK does not restore permissions.
2. Run `python3 tools/privacy.py` to check the result. The tool verifies the restored settings and archives the original backup as `.restored.json`. If Android confirms a saved system app was removed for the owner, the tool skips that app and archives the backup as `.partial.json`. It never reinstalls apps.
3. When you finish, turn off USB debugging if you no longer need it.
