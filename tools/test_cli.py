import io
import subprocess
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from unittest.mock import Mock, call, patch

import privacy


class CommandLineTest(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(redirect_stdout(io.StringIO()))
        self.errors = self.stack.enter_context(redirect_stderr(io.StringIO()))
        shell = Mock(side_effect=["UserInfo{0:Owner}", "0"])
        self.connect = self.mock("privacy.connect", return_value=shell)
        self.audit = self.mock("privacy.reader_audit.audit", return_value=True)
        self.run = self.mock("privacy.run")
        self.adb = self.mock("privacy.subprocess.run",
                             return_value=subprocess.CompletedProcess([], 0, "usb-reader\n"))

    def mock(self, name, **options):
        return self.stack.enter_context(patch(name, **options))

    def test_default_checks_one_usb_reader(self):
        self.assertEqual(privacy.main([]), 0)
        self.assertEqual(self.adb.call_args.args[0], ["adb", "-d", "get-serialno"])
        self.connect.assert_called_once_with("usb-reader")
        shell = self.connect.return_value
        self.assertEqual(shell.call_args_list, [call("pm", "list", "users"), call("am", "get-current-user")])
        self.audit.assert_called_once_with(shell)
        self.assertEqual(self.run.call_args.args[1], "audit")

    def test_no_usb_or_ambiguous_transport_never_connects(self):
        for code, stdout in ((1, ""), (0, "unknown"), (0, ""), (0, "one\ntwo")):
            self.adb.return_value = subprocess.CompletedProcess([], code, stdout)
            self.assertEqual(privacy.main(["apply"]), 1)
        self.connect.assert_not_called()
        self.run.assert_not_called()

    def test_timeout_does_not_print_serial(self):
        self.connect.return_value.side_effect = subprocess.TimeoutExpired(["adb", "-s", "private-serial"], 20)
        self.assertEqual(privacy.main([]), 1)
        self.assertIn("timed out", self.errors.getvalue())
        self.assertNotIn("private-serial", self.errors.getvalue())

    def test_explicit_selection_preserves_commands(self):
        for op in ("apply", "restore"):
            self.assertEqual(privacy.main(["--serial", "fixture", op]), 0)
            self.connect.assert_called_with("fixture")
            self.assertEqual(self.run.call_args.args[1], op)
        self.adb.assert_not_called()
        self.audit.assert_not_called()

    def test_other_reader_only_runs_read_only_checks(self):
        self.audit.return_value = False
        self.assertEqual(privacy.main(["audit"]), 0)
        self.run.assert_not_called()

    def test_multiple_users_stop_before_audit(self):
        self.connect.return_value.side_effect = ["UserInfo{0:Owner}\nUserInfo{10:Guest}", "0"]
        self.assertEqual(privacy.main([]), 1)
        self.audit.assert_not_called()
        self.run.assert_not_called()
