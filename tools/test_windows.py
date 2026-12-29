"""Exercise Windows.cmd with local ZIP fixtures and a harmless setup script."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

LAUNCHER = Path(__file__).parent / "launchers" / "Windows.cmd"
SOURCE = LAUNCHER.read_text(encoding="utf-8")
COMMAND = SOURCE.split(" -Command ^\n")[1].split('\nset "result=')[0]
SHELL = shutil.which("powershell.exe") or shutil.which("pwsh")
FETCH = """function Invoke-WebRequest([switch]$UseBasicParsing, $Uri, $OutFile, $TimeoutSec, $MaximumRedirection) {
    [IO.File]::AppendAllText((Join-Path $env:LOCALAPPDATA 'downloads'), '!');
    [IO.File]::Copy((Join-Path $env:LOCALAPPDATA ([uri]$Uri).Segments[-1]), $OutFile);
};"""


class BatchTest(unittest.TestCase):
    def test_inline_command_fits_cmd_and_keeps_paths_out_of_source(self):
        self.assertLess(len(COMMAND) + 300, 8191)
        self.assertTrue(COMMAND.isascii())
        for part in COMMAND.split(" ^\n"):
            self.assertRegex(part, r'^  "[^"%]+"$')
        self.assertIn('set "GUARD_CMD=%~f0"', SOURCE)
        self.assertIn("DisableDelayedExpansion", SOURCE)


@unittest.skipUnless(SHELL, "Requires Windows PowerShell or pwsh")
class WindowsLauncherTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Guard 한글 & !' [1] ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.cmd = self.root / LAUNCHER.name
        self.cache = self.root / "eReader Privacy Guard"
        self.log = self.root / "downloads"
        payload = self.root / "payload"
        payload.mkdir()
        for name in ("guard.apk", "guard.apk.sha256", "privacy.py", "reader_audit.py"):
            (payload / name).touch()
        self.setup = payload / "setup_reader.py"
        self.setup.write_text("""
import os, sys
from pathlib import Path
assert sys.flags.isolated and sys.dont_write_bytecode
assert sys.argv[1] == '--adb'
adb = Path(sys.argv[2])
assert adb.is_absolute() and adb.read_bytes() == b'adb'
assert (adb.parents[1] / 'python' / 'python.exe').read_bytes() == b'python'
Path(__file__).with_suffix('.result').write_text(os.environ['GUARD_LANG'])
sys.exit(7)
""")
        self.result = self.setup.with_suffix(".result")
        names = re.findall(r"https://[^']+/([^/']+\.zip)'", COMMAND)
        self.archives = [self.root / name for name in names]
        for archive, entry in zip(self.archives, ("python.exe", "platform-tools/adb.exe")):
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr(entry, Path(entry).stem)
        digests = iter(hashlib.sha256(p.read_bytes()).hexdigest() for p in self.archives)
        command = re.sub(r"[a-f0-9]{64}", lambda _: next(digests), COMMAND)
        command = command.replace("$PSUICulture", "$env:TEST_LANG").replace("& $python ", "& $env:TEST_PYTHON ")
        command = '  "' + ' '.join(FETCH.splitlines()) + '" ^\n' + command
        self.cmd.write_bytes(SOURCE.replace(COMMAND, command).replace("\n", "\r\n").encode())
        if os.name == "nt":
            self.args = [os.environ["COMSPEC"], "/d", "/c", self.cmd.name]
        else:
            parts = [part.strip()[1:-1] for part in command.split(" ^\n")]
            self.args = [SHELL, "-NoProfile", "-Command", *parts]

    def launch(self, answer, code, language="ko-KR"):
        env = dict(os.environ, GUARD_CMD=str(self.cmd), LOCALAPPDATA=str(self.root),
                   PROCESSOR_ARCHITECTURE="AMD64", TEST_LANG=language, TEST_PYTHON=sys.executable)
        run = subprocess.run(self.args, cwd=self.root, input=answer + "\n\n", capture_output=True, text=True,
                             errors="replace", timeout=20, env=env)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)

    def test_only_explicit_consent_downloads_tools(self):
        self.launch("Y & exit 9", 0)
        self.assertFalse(self.log.exists())
        self.assertFalse(self.result.exists())
        self.assertFalse(self.cache.exists())

    def test_missing_payload_stops_before_download(self):
        self.setup.unlink()
        self.launch("Y", 1)
        self.assertFalse(self.log.exists())

    def test_failed_download_does_not_leave_a_cache_entry(self):
        self.archives[0].unlink()
        self.launch("Y", 1)
        self.assertFalse(self.result.exists())
        self.assertEqual(list(self.cache.iterdir()), [])

    def test_rechecks_cache_and_forwards_language_and_exit_code(self):
        self.launch("Y", 7)
        self.assertEqual(self.result.read_text(), "ko")
        self.assertEqual(self.log.read_text(), "!!")
        bad = self.cache / self.archives[0].name
        bad.write_bytes(b"corrupt")
        self.launch("y", 7, "fr-FR")
        self.assertEqual(self.result.read_text(), "en")
        self.assertEqual(self.log.read_text(), "!!!")
        self.assertEqual(bad.read_bytes(), self.archives[0].read_bytes())
        self.assertCountEqual([p.name for p in self.cache.iterdir()], [p.name for p in self.archives])

    def test_modified_zip_stops_before_running_python(self):
        with zipfile.ZipFile(self.archives[1], "a") as z:
            z.writestr("unexpected.dll", "bad")
        self.launch("Y", 1)
        self.assertFalse(self.result.exists())
        self.assertEqual([p.name for p in self.cache.iterdir()], [self.archives[0].name])
