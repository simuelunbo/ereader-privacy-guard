import io
from contextlib import redirect_stdout
from pathlib import Path
import re
import unittest

import reader_audit

STORE = "com.moan.appstore"
MARKER = "com.moan.browser"
PRIVATE = "com.private.example"


class ReaderAuditTest(unittest.TestCase):
    def setUp(self):
        self.props = {"ro.product.manufacturer": "unknown", "ro.product.model": "reader",
                      "ro.build.version.sdk": "34"}
        self.system = {MARKER, STORE}
        self.disabled = set()
        self.queried = []
        self.guard = "package:local.poke7.guard"
        self.vpn = "local.poke7.guard"
        self.lockdown = "0"
        self.owners = f"package:{STORE} uid:12345"
        self.details = """    appId=12345
    requested permissions:
      android.permission.READ_LOGS
      android.permission.PACKAGE_USAGE_STATS
    install permissions:
      android.permission.READ_LOGS: granted=true, flags=[ GRANTED_BY_DEFAULT ]
      android.permission.PACKAGE_USAGE_STATS: granted=false"""

    def shell(self, *args):
        # Reject writes, serial number reads and unfiltered user app inventories.
        command = " ".join(args)
        if args[0] == "getprop":
            return self.props[args[1]]
        if command == "pm list packages --user 0 local.poke7.guard":
            return self.guard
        if command == "settings --user 0 get secure always_on_vpn_app":
            return self.vpn
        if command == "settings --user 0 get secure always_on_vpn_lockdown":
            return self.lockdown
        if command == "pm list packages -s --user 0":
            return "\n".join("package:" + app for app in self.system)
        if command == "pm list packages -s -e --user 0":
            return "\n".join("package:" + app for app in self.system - self.disabled)
        if command == "pm list packages --uid 12345 --user 0":
            return self.owners
        if args[:2] == ("dumpsys", "package"):
            self.queried.append(args[2])
            return f"Packages:\n  Package [{args[2]}] (a1b2):\n{self.details}"
        self.fail(command)

    def run_audit(self, legacy=False):
        with redirect_stdout(io.StringIO()) as output:
            self.assertIs(reader_audit.audit(self.shell), legacy)
        self.assertNotIn(PRIVATE, output.getvalue())
        self.assertNotIn("12345", output.getvalue())
        return output.getvalue()

    def test_profiles_match_kotlin_catalog(self):
        path = Path(__file__).resolve().parents[1] / "policy/src/main/kotlin/local/poke7/guard/Targets.kt"
        profiles = path.read_text().split("internal val profiles =", 1)[1]
        entries = re.findall(r'Profile\(\s*"(\w+)",\s*setOf\(([^)]*)\),\s*setOf\(([^)]*)\)', profiles)
        self.assertEqual(len(entries), profiles.count("Profile("))
        self.assertEqual(reader_audit.PROFILES, {
            name: (set(re.findall(r'"([^"]+)"', markers)), set(re.findall(r'"([^"]+)"', targets)))
            for name, markers, targets in entries
        })

    def test_system_markers_and_exact_targets(self):
        for family, model, markers, app in (
            ("BOOX", "Go 10.3", {"com.onyx"}, "com.onyx.aiassistant"),
            ("Bigme", "HiBreak", {"com.xrz.ebook.launcher", "com.xrz.ebook.shelf"}, "com.xrz.bigmecloud"),
            ("Meebook", "M6C", {"com.haoqing.app.hqreader"}, "com.haoqing.app.fileCloud"),
            ("Moaan", "InkPalm 5 Mini", {MARKER}, STORE),
        ):
            with self.subTest(family=family):
                self.props["ro.product.model"] = model
                self.system = markers | {app, app.lower(), app + ".extra", "com.onyx.mail"}
                self.owners = f"package:{app} uid:12345"
                self.queried.clear()
                output = self.run_audit()
                self.assertEqual(self.queried, [app])
                self.assertIn("Model: " + model, output)
                self.assertIn("Reader profile: " + family, output)
                self.assertIn(app + " read logs: granted | usage statistics permission: not granted", output)

    def test_poke7_uses_separate_audit_only_on_sdk_30(self):
        self.props.update({"ro.product.manufacturer": "ONYX", "ro.product.model": "Poke7",
                           "ro.build.version.sdk": "30"})
        self.system = {"com.onyx", "com.onyx.appmarket"}
        output = self.run_audit(legacy=True)
        self.assertIn("Manufacturer: ONYX", output)
        self.assertIn("SDK: 30", output)
        self.assertIn("eReader Privacy Guard: installed", output)
        self.assertIn("Always-on VPN: eReader Privacy Guard", output)
        self.assertIn("Block connections without VPN: off", output)
        self.assertIn("does not check VPN connectivity", output)
        self.assertFalse(self.queried)
        self.props["ro.build.version.sdk"] = "31"
        self.assertIn("Reader profile: BOOX", self.run_audit())

    def test_incomplete_and_ambiguous_profiles(self):
        for self.system in ({"com.xrz.ebook.launcher", "com.xrz.ai"}, {MARKER, STORE, "com.onyx"}, {STORE}):
            self.assertIn("Skipped app permissions", self.run_audit())
        self.assertFalse(self.queried)

    def test_disabled_target(self):
        self.disabled.add(STORE)
        self.assertIn("No matching enabled system apps", self.run_audit())
        self.assertFalse(self.queried)

    def test_private_and_missing_settings(self):
        self.guard += ".extra"
        self.vpn = PRIVATE
        self.lockdown = "1"
        output = self.run_audit()
        self.assertIn("eReader Privacy Guard: not installed", output)
        self.assertIn("Always-on VPN: another app", output)
        self.assertIn("Block connections without VPN: on", output)
        self.guard = "Error"
        self.vpn = self.lockdown = "null"
        output = self.run_audit()
        self.assertIn("eReader Privacy Guard: unknown", output)
        self.assertIn("Always-on VPN: none", output)
        self.assertIn("Block connections without VPN: unset", output)

    def test_shared_or_unverified_identity(self):
        self.owners += f"\npackage:{PRIVATE} uid:12345"
        self.assertIn("skipped", self.run_audit())
        self.owners = f"package:{STORE} uid:12345"
        for self.details in ("    userId=1000", "    appId=12345\n    sharedUser=shared", "bad data"):
            self.assertIn("skipped", self.run_audit())

    def test_only_current_package_explicit_grants(self):
        self.details = """    userId=12345
    requested permissions:
      android.permission.READ_LOGS
    install permissions:
      android.permission.READ_LOGS_EXTRA: granted=true
Hidden system packages:
  Package [com.moan.appstore] (c3d4):
    userId=12345
    install permissions:
      android.permission.READ_LOGS: granted=true"""
        self.assertIn("read logs: unknown | usage statistics permission: not requested", self.run_audit())

    def test_missing_or_conflicting_grants(self):
        self.details += "\n      android.permission.READ_LOGS: granted=false"
        self.assertIn("read logs: unknown", self.run_audit())
        self.details = "    appId=12345\n    requested permissions:\n      android.permission.READ_LOGS"
        self.assertIn("read logs: unknown | usage statistics permission: unknown", self.run_audit())

    def test_shell_errors_do_not_echo_private_values(self):
        def restricted(*args):
            if args[0] in ("settings", "dumpsys") or args[-1] == "local.poke7.guard":
                raise ValueError(PRIVATE)
            return self.shell(*args)

        with redirect_stdout(io.StringIO()) as output:
            reader_audit.audit(restricted)
        self.assertNotIn(PRIVATE, output.getvalue())
        self.assertIn("Always-on VPN: unknown", output.getvalue())
        self.assertIn("Block connections without VPN: unknown", output.getvalue())
        self.assertIn("skipped (could not verify permissions)", output.getvalue())
