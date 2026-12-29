import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import privacy


class Device:
    def __init__(self):
        self.logs = {privacy.TEST: True, "com.onyx.kime": True, "com.onyx.mail": False}
        self.uids = {privacy.TEST: 10001, "com.onyx.kime": 10002, "com.onyx.mail": 10003,
                     "com.onyx": 1000, "com.onyx.android.ksync": 1000,
                     "kr.co.aladin.ebook": 10100}
        self.mode = "default"
        self.model = "Poke7"
        self.removed = set()
        self.responses = {}
        self.writes = []
        self.fail = False

    def __call__(self, *args):
        cmd = " ".join(args)
        if cmd in self.responses:
            return self.responses[cmd]
        if args[0] == "getprop":
            return {"ro.product.manufacturer": "ONYX", "ro.product.model": self.model,
                    "ro.build.version.sdk": "30", "ro.serialno": "fixture"}[args[1]]
        if cmd == "am get-current-user":
            return "0"
        if cmd == "pm list users":
            return "UserInfo{0:Owner}"
        if cmd == "pm list packages -U -u --user 0":
            return "\n".join(f"package:{app} uid:{uid}" for app, uid in self.uids.items())
        if cmd == "pm list packages -s --user 0":
            return "\n".join(f"package:{app}" for app in self.uids if app not in self.removed)
        if cmd.startswith("dumpsys package"):
            app = args[-1]
            package = (f"    userId={self.uids[app]}\n    pkgFlags=[ SYSTEM HAS_CODE ]\n"
                       f"    User 0: ceDataInode=0 installed={str(app not in self.removed).lower()} hidden=false\n")
            if app in self.removed:
                return package + "    User 0:\n  User 0:  \n"
            return (package + f"requested permissions:\n{privacy.LOGS}\n"
                    f"install permissions:\n{privacy.LOGS}: granted={str(self.logs[app]).lower()}\n"
                    f"{privacy.USAGE}: granted=true")
        if cmd.startswith("cmd appops get"):
            return ("No operations.\nDefault mode: default" if self.mode == "default"
                    else f"GET_USAGE_STATS: {self.mode}")
        self.writes.append(cmd)
        if cmd.startswith("cmd appops set"):
            self.mode = args[-1]
        elif args[0] == "pm" and args[1] in ("grant", "revoke"):
            if not self.fail:
                self.logs[args[-2]] = args[1] == "grant"
        else:
            raise AssertionError(cmd)


class PermissionTest(unittest.TestCase):
    def setUp(self):
        self.dev = Device()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "backup"

    def invoke(self, operation):
        with redirect_stdout(io.StringIO()) as output:
            privacy.run(self.dev, operation, self.root)
        return output.getvalue()

    def test_audit_is_read_only(self):
        output = self.invoke("audit")
        self.assertIn("com.onyx.kime read logs: granted", output)
        self.assertIn("com.onyx.mail read logs: not granted", output)
        self.assertIn("usage statistics: default", output)
        self.assertFalse(self.root.exists())
        self.assertFalse(self.dev.writes)

    def test_repeat_and_restore(self):
        before = self.dev.logs.copy()
        self.invoke("apply")
        self.assertEqual(len(self.dev.writes), 3)
        self.assertEqual(self.dev.mode, "ignore")
        self.assertFalse(any(self.dev.logs.values()))
        self.invoke("apply")
        self.assertEqual(len(self.dev.writes), 3)
        self.invoke("restore")
        self.assertEqual(self.dev.logs, before)
        self.assertEqual(self.dev.mode, "default")

    def test_removed_system_apps_do_not_block_other_permissions(self):
        app = "com.onyx.kime"
        self.dev.logs["com.onyx.mail"] = True
        self.invoke("apply")
        path = next(self.root.glob("*.json"))
        original = path.read_bytes()
        self.dev.removed.update((app, "com.onyx.mail"))
        self.dev.logs[privacy.TEST] = True
        self.dev.writes.clear()
        result = self.invoke("apply")
        self.assertIn(f"{app} skipped (uninstalled for user 0)", result)
        self.assertIn("Settings verified: 2", result)
        self.assertEqual(self.dev.writes, [f"pm revoke --user 0 {privacy.TEST} {privacy.LOGS}"])
        self.assertEqual(path.read_bytes(), original)
        self.dev.writes.clear()
        result = self.invoke("restore")
        self.assertIn("Settings verified: 2", result)
        self.assertIn("Partial restore", result)
        self.assertEqual(self.dev.writes, [
            f"pm grant --user 0 {privacy.TEST} {privacy.LOGS}",
            f"cmd appops set --user 0 {privacy.TEST} GET_USAGE_STATS default",
        ])
        self.assertFalse(path.exists())
        self.assertEqual(path.with_suffix(".partial.json").read_bytes(), original)

    def test_partial_restore_allows_a_fresh_backup_and_later_recovery(self):
        self.invoke("apply")
        path = next(self.root.glob("*.json"))
        original = path.read_bytes()
        self.dev.removed.add(privacy.TEST)
        self.dev.logs["com.onyx.mail"] = True
        self.dev.writes.clear()
        with self.assertRaisesRegex(ValueError, "restore.*apply"):
            self.invoke("apply")
        self.assertFalse(self.dev.writes)
        self.assertIn("Settings verified: 1", self.invoke("restore"))
        self.assertEqual(self.dev.writes, [f"pm grant --user 0 com.onyx.kime {privacy.LOGS}"])
        partial = path.with_suffix(".partial.json")
        self.invoke("apply")
        self.assertFalse(self.dev.logs["com.onyx.mail"])
        self.invoke("restore")
        self.assertEqual(partial.read_bytes(), original)
        self.assertFalse(path.exists())
        self.dev.removed.clear()
        partial.rename(path)
        self.assertIn("Settings verified: 3", self.invoke("restore"))
        self.assertEqual(self.dev.mode, "default")
        self.assertTrue(self.dev.logs[privacy.TEST])
        self.assertIn(original, [file.read_bytes() for file in self.root.glob("*.json")])

    def test_all_removed_reports_zero_and_preserves_previous_archives(self):
        self.invoke("apply")
        path = next(self.root.glob("*.json"))
        original = path.read_bytes()
        previous = path.with_suffix(".partial.json")
        previous.write_bytes(b"older backup")
        self.dev.removed.update(self.dev.logs)
        self.dev.writes.clear()
        self.assertIn("Settings verified: 0", self.invoke("apply"))
        self.assertIn("Settings verified: 0", self.invoke("restore"))
        self.assertFalse(self.dev.writes)
        self.assertEqual(previous.read_bytes(), b"older backup")
        self.assertEqual(path.with_suffix(".partial.1.json").read_bytes(), original)

    def test_unconfirmed_removal_stops_before_writes(self):
        self.invoke("apply")
        path = next(self.root.glob("*.json"))
        original = path.read_bytes()
        app = "com.onyx.kime"
        self.dev.removed.add(app)
        self.dev.logs[privacy.TEST] = True
        self.dev.writes.clear()
        query = f"dumpsys package {app}"
        dump = self.dev(*query.split())
        for response in ("", dump.replace("SYSTEM", "UPDATED_SYSTEM_APP"),
                         dump.replace("10002", "10003"), dump.replace("User 0", "User 10"),
                         dump.replace("installed=false", "installed=true"),
                         dump.replace("installed=false", "installed=unknown"),
                         dump + "User 0: installed=true", dump + "sharedUser=other",
                         dump.replace("installed=false", ""), "User 0:\n" + dump.split("User 0:")[0]):
            self.dev.responses[query] = response
            for operation in ("apply", "restore"):
                with self.subTest(response=response, operation=operation), self.assertRaises(ValueError):
                    self.invoke(operation)
                self.assertFalse(self.dev.writes)
                self.assertEqual(path.read_bytes(), original)

    def test_incomplete_package_list_stops_before_writes(self):
        self.invoke("apply")
        self.dev.removed.add("com.onyx.kime")
        self.dev.writes.clear()
        for query in ("pm list packages -U -u --user 0", "pm list packages -s --user 0"):
            for response in ("", self.dev(*query.split()) + "\nError: incomplete"):
                self.dev.responses = {query: response}
                with self.subTest(query=query, response=response), self.assertRaises(ValueError):
                    self.invoke("restore")
                self.assertFalse(self.dev.writes)

    def test_missing_changed_or_shared_uid_blocks_removal(self):
        self.invoke("apply")
        app = "com.onyx.kime"
        self.dev.removed.add(app)
        self.dev.writes.clear()
        original = self.dev.uids.copy()
        for uid in (None, 1000, 10061, original[app]):
            self.dev.uids = original.copy()
            if uid is None:
                del self.dev.uids[app]
            elif uid == original[app]:
                self.dev.uids["other"] = uid
            else:
                self.dev.uids[app] = uid
            with self.subTest(uid=uid), self.assertRaises(ValueError):
                self.invoke("restore")
            self.assertFalse(self.dev.writes)

    def test_invalid_backup_entry_for_removed_app_stops_before_writes(self):
        self.invoke("apply")
        path = next(self.root.glob("*.json"))
        data = json.loads(path.read_text())
        self.dev.removed.add(privacy.TEST)
        self.dev.writes.clear()
        for entry in ([10001, False], [10001, 1], [10001.0, True], [10001], None):
            data["changes"][privacy.TEST] = entry
            path.write_text(json.dumps(data))
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                self.invoke("restore")
            self.assertFalse(self.dev.writes)

    def test_new_log_grant_stops_reapply_before_writes(self):
        self.invoke("apply")
        path = next(self.root.glob("*.json"))
        before = path.read_bytes()
        self.dev.logs["com.onyx.kime"] = True
        self.dev.logs["com.onyx.mail"] = True
        self.dev.writes.clear()
        with self.assertRaisesRegex(ValueError, "restore.*apply"):
            self.invoke("apply")
        self.assertFalse(self.dev.writes)
        self.assertEqual(path.read_bytes(), before)
        self.invoke("restore")
        self.assertTrue(self.dev.logs["com.onyx.mail"])
        self.invoke("apply")
        self.assertFalse(any(self.dev.logs.values()))

    def test_new_usage_grant_stops_reapply(self):
        self.dev.mode = "ignore"
        self.invoke("apply")
        self.dev.mode = "allow"
        self.dev.writes.clear()
        with self.assertRaisesRegex(ValueError, "restore.*apply"):
            self.invoke("apply")
        self.assertFalse(self.dev.writes)
        self.invoke("restore")
        self.invoke("apply")
        self.assertEqual(self.dev.mode, "ignore")

    def test_skip_shared_uid_and_system_uid(self):
        self.dev.uids["other"] = self.dev.uids["com.onyx.kime"]
        self.dev.uids[privacy.TEST] = 1000
        self.invoke("apply")
        self.assertFalse(self.dev.writes)

    def test_wrong_model(self):
        self.dev.model = "Another"
        with self.assertRaisesRegex(ValueError, "only supports the ONYX Poke7"):
            self.invoke("apply")
        self.assertFalse(self.dev.writes)

    def test_failed_verification_keeps_backup(self):
        self.dev.fail = True
        with self.assertRaises(ValueError):
            self.invoke("apply")
        self.assertEqual(len(list(self.root.glob("*.json"))), 1)
        self.invoke("restore")

    def test_untrusted_backup_target(self):
        self.invoke("apply")
        path = next(self.root.glob("*.json"))
        data = json.loads(path.read_text())
        data["changes"]["kr.co.aladin.ebook"] = [10100, True]
        path.write_text(json.dumps(data))
        self.dev.writes.clear()
        with self.assertRaises(ValueError):
            self.invoke("restore")
        self.assertFalse(self.dev.writes)


if __name__ == "__main__":
    unittest.main()
