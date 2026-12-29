# Which apps does the firewall block?

[Back to setup](../README.md) · [한국어](readers.ko.md)

Open **eReader Privacy Guard** and check **Selected apps** before tapping **Start blocking**. Those apps lose all internet access, including purchases and sync.

| Reader | Apps the firewall looks for |
| --- | --- |
| BOOX (e.g. Go 10.3) | Sync, AI assistant, app store and bookstore |
| BOOX Poke7 on Android 11 | The BOOX apps above, plus the built-in reader, dictionary, keyboards, update service, other system apps and APKPure if installed |
| Bigme (e.g. B6 Color) | Bigme Cloud, app store, bookstore and AI assistant |
| Meebook (e.g. M6C) | Netdisk and app store |
| Moaan (e.g. InkPalm 5 Mini) | Cloud services and app store |

## Why your list may differ

Built-in apps vary by model and firmware. The firewall skips disabled apps and apps that Android groups together for network access.

The **BOOX Poke7 on Android 11** is an exception. Its list includes disabled apps and shared system services, so blocking can also interrupt firmware updates.

**No matching apps** means the firewall couldn't identify the reader from its built-in apps or found nothing to block. It stays off.

If you install or remove an app in the table, disconnect the VPN and start blocking again to refresh the list.

[Full list of Android package names](../policy/src/main/kotlin/local/poke7/guard/Targets.kt) · [How the firewall selects apps](../policy/src/main/kotlin/local/poke7/guard/Policy.kt)
