"""Check reader settings over USB and optionally restrict permissions on the Poke7."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

if __package__:
    from . import reader_audit
else:
    import reader_audit

LOGS = "android.permission.READ_LOGS"
USAGE = "android.permission.PACKAGE_USAGE_STATS"
TEST = "com.onyx.android.production.test"
# The launcher and ksync share Android's system UID. Never change them.
APPS = {"com.onyx." + name for name in (
    "dict", "kime", "mail", "clock", "android.production.test", "latinime",
    "musicplayer", "easytransfer", "kreader", "gallery", "floatingbutton",
    "aiassistant", "voicerecorder", "appmarket", "calculator",
)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def connect(serial):
    def shell(*args):
        result = subprocess.run(["adb", "-s", serial, "shell", *args],
                                text=True, capture_output=True, timeout=20)
        require(result.returncode == 0, "Android could not complete the request. "
                "Check the USB connection and authorize debugging on the reader.")
        return result.stdout.strip()
    return shell


def check_owner(shell):
    users = shell("pm", "list", "users")
    require(shell("am", "get-current-user") == "0" and users.count("UserInfo{") == 1
            and "UserInfo{0:" in users,
            "Use a device with only the owner account active and no other users.")


def device_id(shell):
    require([shell("getprop", key) for key in
             ("ro.product.manufacturer", "ro.product.model", "ro.build.version.sdk")]
            == ["ONYX", "Poke7", "30"], "This command only supports the ONYX Poke7 running Android 11.")
    check_owner(shell)
    serial = shell("getprop", "ro.serialno")
    require(serial and serial.lower() != "unknown", "Could not read the device serial number.")
    return sha256(serial.encode()).hexdigest()


def package_dump(shell, app, uid):
    dump = shell("dumpsys", "package", app)
    require(re.findall(r"(?m)^[ \t]*userId=(\S+)", dump) == [str(uid)]
            and not re.search(r"\bsharedUser(?:Id)?\s*=", dump),
            f"Could not verify the UID for {app}.")
    return dump


def removed_for_owner(dump):
    flags = re.findall(r"(?m)^[ \t]*pkgFlags=\[([^\]\r\n]*)\][ \t]*$", dump)
    # Other dumpsys sections also use empty "User 0:" headings.
    owner = re.findall(r"(?m)^[ \t]*User 0:[ \t]*(\S.*)$", dump)
    return (len(flags) == 1 and "SYSTEM" in flags[0].split() and len(owner) == 1
            and [item for item in owner[0].split() if item.startswith("installed=")] == ["installed=false"])


def inspect(shell, changes):
    uids = {}
    for line in shell("pm", "list", "packages", "-U", "-u", "--user", "0").splitlines():
        match = re.fullmatch(r"package:(\S+) uid:(\d+)", line)
        require(match and match[1] not in uids, "Could not read the package UIDs.")
        uids[match[1]] = int(match[2])
    counts = Counter(uids.values())
    system = set()
    for line in shell("pm", "list", "packages", "-s", "--user", "0").splitlines():
        match = re.fullmatch(r"package:(\S+)", line)
        require(match and match[1] in uids and match[1] not in system,
                "Could not verify the system package list.")
        system.add(match[1])
    require(system, "No system packages found.")
    states = {}
    removed = {}
    for app in sorted(APPS):
        uid = uids.get(app, 0)
        backed_up = app in changes or (app == TEST and "usage" in changes)
        if uid < 10000 or counts[uid] != 1 or (app not in system and not backed_up):
            print(app, "skipped (missing, user-installed, or using a system or shared UID)")
            continue
        dump = package_dump(shell, app, uid)
        if app not in system:
            require(removed_for_owner(dump), f"Could not confirm removal of {app} for user 0.")
            removed[app] = uid
            continue
        require("requested permissions:" in dump and "install permissions:" in dump
                and not re.search(r"(?m)^[ \t]*User 0:.*\binstalled=false\b", dump),
                f"Could not verify permissions for {app}.")
        if LOGS in dump.split():
            states[app] = [uid, f"{LOGS}: granted=true" in dump]
        if app == TEST and f"{USAGE}: granted=true" in dump:
            mode = usage_mode(shell)
            states["usage"] = [uid, mode]
    require(states or removed, "No supported app permissions found.")
    return states, removed


def usage_mode(shell):
    output = shell("cmd", "appops", "get", "--user", "0", TEST, "GET_USAGE_STATS")
    match = re.fullmatch(r"(?:No operations\.\s+Default mode|GET_USAGE_STATS): "
                         r"(default|ignore|allow|deny|foreground)(?:;.*)?", output)
    require(match, "Could not read the usage statistics setting. Stopping.")
    return match[1]


def allowed(states):
    return {key: value for key, value in states.items()
            if (value[1] in ("allow", "default") if key == "usage" else value[1])}


def backup(path, device, changes):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"device": device, "changes": changes}, f, indent=2)
        f.flush()
        os.fsync(f.fileno())


def read_backup(path, device):
    def unique_keys(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "Duplicate key in backup.")
        return result

    require(path.is_file() and not path.is_symlink(), "No valid backup found for this device.")
    data = json.loads(path.read_text(), object_pairs_hook=unique_keys)
    require(isinstance(data, dict) and data.keys() == {"device", "changes"}
            and data["device"] == device and isinstance(data["changes"], dict),
            "The backup is invalid or belongs to another device.")
    for key, entry in data["changes"].items():
        require((key == "usage" or key in APPS) and isinstance(entry, list) and len(entry) == 2
                and type(entry[0]) is int and entry[0] >= 10000
                and (entry[1] in ("default", "allow") if key == "usage" else entry[1] is True),
                f"Invalid backup entry for {key}.")
    return data["changes"]


def archive(path, partial):
    # Never replace an earlier backup, even after multiple restore cycles.
    suffix = ".partial" if partial else ".restored"
    index = 0
    while True:
        target = path.with_suffix(suffix + (f".{index}" if index else "") + ".json")
        try:
            os.link(path, target)
        except FileExistsError:
            index += 1
            continue
        path.unlink()
        return target


def run(shell, command, directory):
    require(command in ("audit", "apply", "restore"), "Unknown command.")
    device = device_id(shell)
    path = directory / (device + ".json")
    existing = command == "restore" or (command == "apply" and path.exists())
    changes = read_backup(path, device) if existing else {}
    states, removed = inspect(shell, changes)
    if command == "audit":
        for key, (_, value) in states.items():
            if key == "usage":
                print(TEST, "usage statistics:", value)
            else:
                print(key, "read logs:", "granted" if value else "not granted")
        log_grants = [granted for key, (_, granted) in states.items() if key != "usage"]
        print(f"System log access granted: {sum(log_grants)} of {len(log_grants)} checked apps.")
        if allowed(states):
            print("To back up and restrict these permissions, run this tool with apply.")
        else:
            print("Recheck permissions after a reboot or firmware update.")
        return
    if not existing:
        backup(path, device, allowed(states))
        changes = read_backup(path, device)
    if command == "apply":
        new = allowed(states).keys() - changes.keys()
        if new:
            names = sorted(TEST + " (usage statistics)" if k == "usage" else k for k in new)
            raise ValueError(f"New permissions granted since the backup ({', '.join(names)}). "
                             "Run restore, then run apply again.")
    active = {}
    for key, (uid, original) in changes.items():
        app = TEST if key == "usage" else key
        if removed.get(app) == uid:
            continue
        require(key in states and uid == states[key][0],
                f"The current state of {key} no longer matches the backup.")
        if key == "usage":
            require(states[key][1] in (original, "ignore"), "The usage statistics setting changed outside this tool.")
        active[key] = original
    print("Using the original settings in ~/.poke7-privacy-guard/")
    for app in removed:
        print(app, "skipped (uninstalled for user 0)")
    for key, original in active.items():
        goal = original if command == "restore" else ("ignore" if key == "usage" else False)
        if states[key][1] == goal:
            continue
        if key == "usage":
            shell("cmd", "appops", "set", "--user", "0", TEST, "GET_USAGE_STATS", goal)
            actual = usage_mode(shell)
        else:
            shell("pm", "grant" if goal else "revoke", "--user", "0", key, LOGS)
            dump = package_dump(shell, key, states[key][0])
            require("requested permissions:" in dump and "install permissions:" in dump
                    and LOGS in dump.split(), f"Could not verify the log permission for {key}.")
            actual = f"{LOGS}: granted=true" in dump
        require(actual == goal, f"Could not change the setting for {key}.")
        print(TEST if key == "usage" else key, "verified")
    if command == "restore":
        saved = archive(path, bool(removed))
        if removed:
            print("Partial restore. Removed apps remain uninstalled and their settings were skipped.")
        print("Original backup saved at:", saved)
    print("Settings verified:", len(active))
    return len(active), len(removed)


def usb_serial():
    # Ask adb to select exactly one USB transport. Never fall back to Wi-Fi.
    result = subprocess.run(["adb", "-d", "get-serialno"], text=True, capture_output=True, timeout=10)
    serial = result.stdout.strip()
    require(result.returncode == 0 and serial.lower() != "unknown" and len(serial.split()) == 1,
            "Connect one reader by USB and approve debugging. "
            "For multiple readers, run adb devices -l and specify --serial SERIAL.")
    return serial


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Only apply and restore change permissions. Both require a single-user BOOX Poke7 on Android 11.")
    parser.add_argument("--serial", help="select a reader by its adb serial instead of detecting one USB device")
    parser.add_argument("command", nargs="?", default="audit", choices=["audit", "apply", "restore"],
                        help="audit (default) checks settings, apply limits access, restore uses the local backup")
    args = parser.parse_args(argv)
    try:
        shell = connect(args.serial or usb_serial())
        if args.command == "audit":
            check_owner(shell)
            if not reader_audit.audit(shell):
                print("Read-only audit. Permission changes require a BOOX Poke7 on Android 11.")
                return 0
        run(shell, args.command, Path.home() / ".poke7-privacy-guard")
        return 0
    except subprocess.TimeoutExpired:
        print("Stopped: adb timed out. Reconnect the reader and audit permissions.", file=sys.stderr)
    except FileNotFoundError as e:
        message = "Install Android Platform Tools and add adb to PATH." if e.filename == "adb" else str(e)
        print("Stopped:", message, file=sys.stderr)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as e:
        print("Stopped:", e, file=sys.stderr)
        if args.command != "audit":
            print("Run audit to check for partial changes. Use restore to undo saved changes.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
