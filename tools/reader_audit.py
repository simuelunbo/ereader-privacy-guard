"""Read device settings and selected system app permissions for Android user 0."""
import re

GUARD = "local.poke7.guard"
# Keep these markers and candidate packages in sync with Targets.kt.
PROFILES = {
    "BOOX": ({"com.onyx"}, {
        "com.onyx.android.ksync", "com.onyx.aiassistant", "com.onyx.appmarket", "com.onyx.igetshop",
    }),
    "Bigme": ({"com.xrz.ebook.launcher", "com.xrz.ebook.shelf"}, {
        "com.xrz.bigmecloud", "com.xrz.appstore", "com.xrz.bookmall", "com.xrz.ai",
    }),
    "Meebook": ({"com.haoqing.app.hqreader"}, {
        "com.haoqing.app.fileCloud", "com.haoqing.appstore",
    }),
    "Moaan": ({"com.moan.browser"}, {"com.moan.cloudservices", "com.moan.appstore"}),
}


def packages(shell, *options):
    lines = shell("pm", "list", "packages", *options).splitlines()
    if not all(re.fullmatch(r"package:[\w.]+", line) for line in lines):
        raise ValueError("Could not read the package list.")
    return {line.removeprefix("package:") for line in lines}


def settings(shell):
    try:
        installed = "installed" if GUARD in packages(shell, "--user", "0", GUARD) else "not installed"
    except ValueError:
        installed = "unknown"
    print("eReader Privacy Guard:", installed)

    def secure(key):
        try:
            return shell("settings", "--user", "0", "get", "secure", key)
        except ValueError:
            return ""

    vpn = secure("always_on_vpn_app")
    other = "another app" if re.fullmatch(r"\w+(?:\.\w+)+", vpn) else "unknown"
    always_on = {GUARD: "eReader Privacy Guard", "null": "none"}.get(vpn, other)
    print("Always-on VPN:", always_on)
    lockdown = secure("always_on_vpn_lockdown")
    modes = {"1": "on", "0": "off", "null": "unset"}
    block = modes.get(lockdown, "unknown")
    print("Block connections without VPN:", block)
    print("This audit does not check VPN connectivity, traffic blocking or actual permission use.")
    return installed, always_on, block


def grant(record, name):
    permission = "android.permission." + name
    requested, header, installed = record.partition("    install permissions:\n")
    if not header or "    requested permissions:\n" not in requested:
        return "unknown"
    entries = re.findall(r"(?m)^      " + re.escape(permission) + r": (.*)$", installed)
    if permission not in requested.split():
        return "unknown" if entries else "not requested"
    if len(entries) != 1:
        return "unknown"
    match = re.fullmatch(r"granted=(true|false)(?:, flags=.*)?", entries[0])
    if not match:
        return "unknown"
    return "granted" if match[1] == "true" else "not granted"


def inspect_app(shell, app):
    dump = shell("dumpsys", "package", app)
    # Ignore the original firmware copy under "Hidden system packages" after an update.
    record = re.search(r"(?m)^Packages:\n  Package \[" + re.escape(app) +
                       r"\] .*:\n((?:    .*\n)+)", dump + "\n")
    details = record[1] if record else ""
    uids = re.findall(r"(?m)^    (?:userId|appId)=(\d+)$", details)
    if len(uids) != 1:
        print(app, "skipped (unknown app identity)")
        return
    uid = uids[0]
    if (int(uid) < 10000 or "sharedUser=" in details or
            shell("pm", "list", "packages", "--uid", uid, "--user", "0") != f"package:{app} uid:{uid}"):
        print(app, "skipped (system, shared or unverified UID)")
        return
    logs = grant(details, "READ_LOGS")
    usage = grant(details, "PACKAGE_USAGE_STATS")
    print(app, "read logs:", logs, "| usage statistics permission:", usage)
    return logs, usage


def matching_profiles(system):
    return [name for name, (markers, _) in PROFILES.items() if markers <= system]


def audit(shell):
    """Print read-only findings. Return True for the separate Poke7 permission audit."""
    device = tuple(shell("getprop", key) for key in
                   ("ro.product.manufacturer", "ro.product.model", "ro.build.version.sdk"))
    for label, value in zip(("Manufacturer:", "Model:", "SDK:"), device):
        print(label, value if value and value.isprintable() else "unknown")
    settings(shell)
    if device == ("ONYX", "Poke7", "30"):
        return True

    system = packages(shell, "-s", "--user", "0")
    matches = matching_profiles(system)
    if len(matches) != 1:
        print(f"Skipped app permissions. Expected one matching reader profile and found {len(matches)}.")
        return False
    name = matches[0]
    print("Reader profile:", name)
    targets = PROFILES[name][1] & system & packages(shell, "-s", "-e", "--user", "0")
    if not targets:
        print("No matching enabled system apps.")
    for app in sorted(targets):
        try:
            inspect_app(shell, app)
        except ValueError:
            print(app, "skipped (could not verify permissions)")
    return False
