# eReader Privacy Guard

English · [한국어](README.ko.md)

I wanted to download books over Wi-Fi without giving the built-in store and cloud services internet access. This app lets you see which apps will go offline before you start.

Android asks for VPN access so the firewall can drop those apps’ traffic **on your reader**. It sends nothing to a VPN server. You can use only one VPN at a time.

## Which apps will go offline?

[See the block list for BOOX, Bigme, Meebook and Moaan](docs/readers.md)

On the BOOX Poke7 running Android 11, blocking can also interrupt online dictionary lookups and firmware updates.

## Choose a download

The app requires Android 8 or later.

- [Mac setup](https://github.com/simuelunbo/ereader-privacy-guard/releases/download/v1.0.0/ereader-privacy-guard-1.0.0-mac.zip) or [Windows setup](https://github.com/simuelunbo/ereader-privacy-guard/releases/download/v1.0.0/ereader-privacy-guard-1.0.0-windows.zip) installs the app over USB. On a **BOOX Poke7 running Android 11**, it also backs up and limits access to system logs. Other supported readers get a permission check only.
- [Android app only](https://github.com/simuelunbo/ereader-privacy-guard/releases/download/v1.0.0/ereader-privacy-guard-1.0.0.apk) works without a computer. Open the file on your reader, tap **Install** or **Update**, then skip to step 4. This leaves log permissions unchanged.

## Set up your reader

1. On the reader, turn on [USB debugging](docs/setup.md). Connect just this reader to your own computer with a USB data cable. Approve the connection on the reader when prompted.
2. Unzip the whole download. Double-click **Mac.command** or **Windows.cmd**. The first run asks to download the tools it needs. You don’t need to install Python or type commands.
3. Press **Enter** to install. Check the model and changes on screen before you confirm. When setup finishes, turn off USB debugging.
4. On the reader, open **eReader Privacy Guard**. Check the list, tap **Start blocking** and approve the VPN connection. If no apps match, blocking stays off.
5. For automatic startup, open **VPN settings** and turn on **Always-on VPN**. Leave **Block connections without VPN** off so your reading apps stay online. Try downloading a book.

**To undo** the firewall, turn off **Always-on VPN** and disconnect it in Android settings. To restore Poke7 permissions, reconnect to the same computer with USB debugging on, run setup and choose **3**. Uninstalling the app leaves those permissions unchanged.

[Setup help and privacy limits](docs/setup.md) · [Build from source](docs/build.md)
