from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import bundle_setup


class BundleTest(TestCase):
    def setUp(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.base = Path(holder.name)
        self.apk = self.base / "sample.apk"
        self.apk.write_bytes(b"signed test bytes")
        self.out = self.base / "release"
        (self.base / "launchers").mkdir()
        for file in ("privacy.py", "setup_reader.py", "reader_audit.py", "personal.json", "key.p12"):
            (self.base / file).write_bytes(b"data")
        for launcher in ("Mac.command", "Windows.cmd"):
            (self.base / "launchers" / launcher).write_bytes(b"launcher\n")

    @patch("bundle_setup.verify_release")
    def test_same_apk_no_private_files_and_executable_mac_launcher(self, verify):
        bundle_setup.bundle(self.apk, self.out, tools=self.base)
        verify.assert_called_once_with(self.apk)
        self.assertEqual(len(list(self.out.glob("*.zip"))), 2)
        for system, launcher in (("mac", "Mac.command"), ("windows", "Windows.cmd")):
            with ZipFile(next(self.out.glob(f"*-{system}.zip"))) as archive:
                self.assertEqual(set(archive.namelist()), {
                    launcher, "payload/guard.apk", "payload/guard.apk.sha256",
                    "payload/reader_audit.py", "payload/setup_reader.py", "payload/privacy.py",
                })
                self.assertEqual(archive.read("payload/guard.apk"), self.apk.read_bytes())
                self.assertEqual(archive.read("payload/guard.apk.sha256").decode().strip(),
                                 sha256(self.apk.read_bytes()).hexdigest())
                if system == "mac":
                    self.assertTrue((archive.getinfo(launcher).external_attr >> 16) & 0o100)
                else:
                    self.assertEqual(archive.read(launcher), b"launcher\r\n")

    @patch("bundle_setup.subprocess.run")
    @patch("bundle_setup.subprocess.check_output")
    def test_reject_wrong_app_or_permission(self, metadata, verify):
        good = "package: name='local.poke7.guard' versionCode='6' versionName='1.0.0'"
        for text in (good.replace("guard", "other"), good.replace("'6'", "'5'"),
                     good + "\nuses-permission: name='android.permission.INTERNET'"):
            metadata.return_value = text
            with self.assertRaises(ValueError):
                bundle_setup.bundle(self.apk, self.out, tools=self.base)
            self.assertFalse(self.out.exists())
        verify.assert_called_with(["apksigner", "verify", str(self.apk)], check=True)
