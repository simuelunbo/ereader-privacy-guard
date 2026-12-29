import io
import os
from contextlib import ExitStack, redirect_stdout
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import setup_reader as setup
from test_privacy import Device


SERIAL = "private-serial"
USB = "-d get-serialno"
DEVICES = "devices -l"
LIST = f"List of devices attached\n{SERIAL} device product:fixture transport_id:8\n"
SYSTEM = "pm list packages -s --user 0"
GUARD = setup.GUARD
START = f"am start -W --user 0 -n {GUARD}/.Main"


class SetupTest(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="USB setup ")))
        self.adb = self.root / "adb"
        self.adb.touch()
        self.apk = self.root / "guard.apk"
        self.apk.write_bytes(b"fixture")
        self.hash = self.root / "guard.apk.sha256"
        self.hash.write_bytes(sha256(self.apk.read_bytes()).hexdigest().encode() + b"\n")
        self.backup = self.root / ".poke7-privacy-guard"
        self.dev = Device()
        self.calls = []
        self.responses = {USB: SERIAL, DEVICES: LIST, "install": "Performing Streamed Install\nSuccess",
                          f"pm list packages --user 0 {GUARD}": f"package:{GUARD}",
                          f"dumpsys package {GUARD}": "  versionCode=6 minSdk=26 targetSdk=34",
                          START: "Starting\nStatus: ok\nComplete",
                          "settings --user 0 get secure always_on_vpn_app": "com.private.vpn",
                          "settings --user 0 get secure always_on_vpn_lockdown": "0"}
        stack.enter_context(patch.object(setup, "ROOT", self.root))
        stack.enter_context(patch.object(Path, "home", return_value=self.root))
        stack.enter_context(patch.dict(os.environ, {"GUARD_LANG": "en", "ANDROID_SERIAL": "wireless",
                                                   "ADB_SERVER_SOCKET": "tcp:other:5037"}))
        stack.enter_context(patch.object(subprocess, "run", self.run_adb))

    def run_adb(self, args, **options):
        self.assertEqual(args[0], str(self.adb))
        self.assertNotIn("ANDROID_SERIAL", options["env"])
        self.assertNotIn("ADB_SERVER_SOCKET", options["env"])
        self.assertEqual(options["stdin"], subprocess.DEVNULL)
        self.assertTrue(options["check"])
        if args[1] in ("-d", "devices"):
            command = " ".join(args[1:])
        else:
            self.assertEqual(args[1:3], ["-t", "8"])
            if args[3] == "install":
                self.assertEqual(args[4:], ["-r", "--no-incremental", str(self.apk)])
                command = "install"
            else:
                self.assertEqual(args[3], "shell")
                command = " ".join(args[4:])
        self.calls.append(command)
        if command in self.responses:
            result = self.responses[command]
            if isinstance(result, list):
                result = result.pop(0)
            if isinstance(result, BaseException):
                raise result
        else:
            result = self.dev(*args[4:])
        return subprocess.CompletedProcess(args, 0, result or "")

    def invoke(self, *answers, code=0):
        self.calls.clear()
        self.dev.writes.clear()
        with patch("builtins.input", side_effect=answers), redirect_stdout(io.StringIO()) as output:
            actual = setup.main(["--adb", str(self.adb)])
        text = output.getvalue()
        self.assertEqual(actual, code, text)
        for private in (SERIAL, "com.private.vpn", "kr.co.aladin.ebook", str(self.root)):
            self.assertNotIn(private, text)
        return text

    def unchanged(self):
        self.assertNotIn("install", self.calls)
        self.assertNotIn(START, self.calls)
        self.assertFalse(self.dev.writes)
        self.assertFalse(self.backup.exists())

    def test_default_install_reapply_and_restore(self):
        before = self.dev.logs.copy()
        text = self.invoke("", "Y")
        self.assertIn("BOOX Poke7", text)
        self.assertIn("Verified 3 settings", text)
        self.assertIn("approve the VPN request", text)
        self.assertIn("Leave Block connections without VPN off", text)
        self.assertLess(self.calls.index("install"), self.calls.index(f"dumpsys package {GUARD}"))
        self.assertLess(self.calls.index(f"dumpsys package {GUARD}"), self.calls.index(self.dev.writes[0]))
        self.assertEqual(self.calls[-1], START)
        self.assertFalse(any(self.dev.logs.values()))
        self.assertEqual(self.dev.mode, "ignore")
        path = next(self.backup.glob("*.json"))
        saved = path.read_bytes()
        self.dev.logs["com.onyx.kime"] = True
        self.invoke("1", "y")
        self.assertEqual(len(self.dev.writes), 1)
        self.assertEqual(path.read_bytes(), saved)
        self.apk.unlink()
        self.hash.unlink()
        self.assertIn("Restore finished", self.invoke("3", "y"))
        self.assertNotIn("install", self.calls)
        self.assertNotIn(START, self.calls)
        self.assertEqual(self.dev.logs, before)
        self.assertEqual(self.dev.mode, "default")
        self.assertEqual(path.with_suffix(".restored.json").read_bytes(), saved)
        self.assertIn("No valid original backup", self.invoke("3", "y", code=1))
        self.assertFalse(self.dev.writes)

    def test_skipped_app_during_restore(self):
        self.invoke("1", "y")
        self.dev.removed.add("com.onyx.kime")
        self.assertIn("Skipped 1 removed", self.invoke("3", "y"))
        self.assertTrue(list(self.backup.glob("*.partial.json")))

    def test_exit_decline_or_closed_input(self):
        self.invoke("0")
        self.assertFalse(self.calls)
        self.invoke("bad", code=1)
        self.assertFalse(self.calls)
        for op in ("1", "3"):
            for decline in ("n", "", "1", EOFError(), KeyboardInterrupt()):
                self.assertIn("Cancelled", self.invoke(op, decline))
                self.unchanged()

    def test_unusable_or_ambiguous_usb(self):
        for command, invalid in (
            (USB, ["", "unknown", "one\ntwo", "host:5555", "adb-w._adb-tls-connect._tcp",
                   "emulator-5554", subprocess.TimeoutExpired([SERIAL], 20),
                   subprocess.CalledProcessError(1, [SERIAL])]),
            (DEVICES, ["", LIST.replace(" device ", " unauthorized "), LIST.replace(" device ", " offline "),
                       LIST + LIST, LIST.replace("transport_id:8", ""), LIST.replace(SERIAL, "changed")]),
        ):
            for response in invalid:
                with self.subTest(response=response), patch.dict(self.responses, {command: response}):
                    self.assertIn("one reader", self.invoke("1", "", code=1))
                    self.unchanged()

    def test_retry_after_debugging_approval(self):
        self.responses[DEVICES] = [LIST.replace(" device ", " unauthorized "), LIST]
        self.assertIn("System log access", self.invoke("2", "r"))
        self.unchanged()

    def test_swapped_device_or_changed_users_after_prompt(self):
        for key, output in ((DEVICES, [LIST, LIST.replace("transport_id:8", "transport_id:9")]),
                            ("am get-current-user", ["0", "10"]),
                            ("getprop ro.product.model", ["Poke7", "Other"])):
            with self.subTest(key=key), patch.dict(self.responses, {key: output}):
                self.invoke("1", "y", code=1)
                self.unchanged()

    def test_unsupported_reader_stops_before_confirmation(self):
        for key, output in (("am get-current-user", "10"), ("pm list users", "UserInfo{0:Owner}\nUserInfo{10:Guest}"),
                            ("getprop ro.build.version.sdk", "25"), ("getprop ro.build.version.sdk", "error"),
                            ("getprop ro.product.model", "unknown"), (SYSTEM, "package:unknown"),
                            (SYSTEM, "package:com.onyx\npackage:com.moan.browser")):
            with self.subTest(key=key), patch.dict(self.responses, {key: output}):
                self.invoke("1", code=1)
                self.unchanged()

    def test_other_profiles_install_launch_and_audit_only(self):
        cases = (("BOOX", "Go", "30"), ("BOOX", "Poke7", "31"), ("Bigme", "HiBreak", "26"),
                 ("Meebook", "M6C", "34"), ("Moaan", "InkPalm", "27"))
        for family, model, sdk in cases:
            markers, targets = setup.reader_audit.PROFILES[family]
            target = sorted(targets)[0]
            system = "\n".join("package:" + app for app in markers | {target})
            self.responses.update({"getprop ro.product.model": model, "getprop ro.build.version.sdk": sdk,
                                   SYSTEM: system, "pm list packages -s -e --user 0": system,
                                   f"dumpsys package {target}": "unknown identity"})
            with self.subTest(family=family, model=model):
                text = self.invoke("1", "y")
                self.assertIn("unchanged", text)
                self.assertIn(target, text)
                self.assertLess(self.calls.index("install"), self.calls.index(f"dumpsys package {target}"))
                self.assertEqual(self.calls.count("install"), 1)
                self.assertEqual(self.calls[-1], START)
                self.assertNotIn("getprop ro.serialno", self.calls)
                self.assertFalse(self.dev.writes)
                self.assertFalse(self.backup.exists())
                self.assertIn(target, self.invoke("2"))
                self.unchanged()
                self.invoke("3", code=1)
                self.unchanged()

    def test_read_only_check_failure_still_launches_installed_app(self):
        self.dev.model = "Go"
        self.responses["pm list packages -s -e --user 0"] = subprocess.TimeoutExpired([SERIAL], 20)
        text = self.invoke("1", "y")
        self.assertIn("The check failed", text)
        self.assertIn("Blocking", text)
        self.assertEqual(self.calls[-1], START)
        self.assertFalse(self.dev.writes)
        self.assertFalse(self.backup.exists())

    def test_korean_audit_redacts_vpn_name_and_checks_only(self):
        self.apk.unlink()
        os.environ["GUARD_LANG"] = "ko"
        text = self.invoke("2")
        self.assertIn("다른 앱", text)
        self.assertIn("시스템 로그 읽기 허용 · 점검한 앱 3개 중 2개", text)
        self.assertNotIn("skipped", text)
        self.unchanged()

    def test_other_profile_shows_verified_grants_in_korean(self):
        os.environ["GUARD_LANG"] = "ko"
        app = "com.moan.appstore"
        system = f"package:com.moan.browser\npackage:{app}"
        self.responses.update({
            "getprop ro.product.model": "InkPalm",
            SYSTEM: system, "pm list packages -s -e --user 0": system,
            "pm list packages --uid 12345 --user 0": f"package:{app} uid:12345",
            f"dumpsys package {app}": f"""Packages:
  Package [{app}] (a1b2):
    appId=12345
    requested permissions:
      android.permission.READ_LOGS
    install permissions:
      android.permission.READ_LOGS: granted=true"""})
        text = self.invoke("2")
        self.assertIn("시스템 로그 읽기 허용 · 사용 기록 조회 요청 안 함", text)
        self.unchanged()

    def test_corrupt_or_missing_files(self):
        for data in (b"a" * 64 + b"\n", self.hash.read_bytes().rstrip(), self.hash.read_bytes() + b"extra"):
            self.hash.write_bytes(data)
            self.assertIn("damaged", self.invoke("1", "y", code=1))
            self.unchanged()
        self.hash.unlink()
        self.invoke("1", "y", code=1)
        self.unchanged()

    def test_unverified_install_never_changes_permissions(self):
        for key, bad in (("install", "Failure"), ("install", subprocess.CalledProcessError(1, [SERIAL])),
                         (f"pm list packages --user 0 {GUARD}", f"package:{GUARD}.other"),
                         (f"dumpsys package {GUARD}", "versionCode=5"),
                         (f"dumpsys package {GUARD}", "versionCode=60"),
                         (f"dumpsys package {GUARD}", "versionCode=6\nversionCode=6")):
            with self.subTest(key=key), patch.dict(self.responses, {key: bad}):
                self.assertIn("Could not confirm", self.invoke("1", "y", code=1))
                self.assertNotIn(START, self.calls)
                self.assertFalse(self.dev.writes)
                self.assertFalse(self.backup.exists())

    def test_partial_failure_keeps_backup_and_guides_recovery(self):
        self.dev.fail = True
        text = self.invoke("1", "Y", code=1)
        self.assertIn("restore with option 3", text)
        self.assertNotIn(START, self.calls)
        self.assertTrue(list(self.backup.glob("*.json")))

    def test_launch_failure_reports_install_and_manual_next_step(self):
        self.responses[START] = "Error: Could not start activity"
        text = self.invoke("1", "y", code=1)
        self.assertIn("Installation verified", text)
        self.assertIn("open eReader Privacy Guard manually", text)
        self.assertIn("Always-on VPN", text)


class EntryPointTest(unittest.TestCase):
    def test_isolated_imports_from_any_directory_and_rejects_relative_adb(self):
        with tempfile.TemporaryDirectory() as cwd:
            (Path(cwd) / "privacy.py").write_text("raise AssertionError()")
            result = subprocess.run([sys.executable, "-I", "-B", str(setup.ROOT / "setup_reader.py"),
                                     "--adb", "adb"], cwd=cwd, input="1\n", capture_output=True, text=True,
                                    env=dict(os.environ, GUARD_LANG="en"))
            self.assertEqual(result.returncode, 1)
            self.assertIn("USB tools are missing", result.stdout)
            self.assertFalse(result.stderr)
