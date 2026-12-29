"""Build the two desktop downloads from one signed Android release."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import zipfile

TOOLS = Path(__file__).resolve().parent
VERSION = "1.0.0"
VERSION_CODE = "6"
PAYLOAD = ("setup_reader.py", "privacy.py", "reader_audit.py")


def verify_release(apk):
    subprocess.run(["apksigner", "verify", str(apk)], check=True)
    metadata = subprocess.check_output(["aapt", "dump", "badging", str(apk)], text=True)
    info = dict(re.findall(r"(\w+)='([^']*)'", metadata.splitlines()[0]))
    expected = {"name": "local.poke7.guard", "versionName": VERSION, "versionCode": VERSION_CODE}
    if any(info.get(key) != value for key, value in expected.items()):
        raise ValueError("Expected the release APK for this version of eReader Privacy Guard.")
    for permission in ("INTERNET", "QUERY_ALL_PACKAGES"):
        if f"android.permission.{permission}'" in metadata:
            raise ValueError(f"Unexpected permission: {permission}")


def add(archive, name, data, mode=0o644):
    entry = zipfile.ZipInfo(name)
    entry.create_system = 3
    entry.external_attr = (0o100000 | mode) << 16
    archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)


def bundle(apk, output, tools=TOOLS):
    verify_release(apk)
    contents = apk.read_bytes()
    checksum = (hashlib.sha256(contents).hexdigest() + "\n").encode("ascii")
    scripts = {name: (tools / name).read_bytes() for name in PAYLOAD}
    output.mkdir(parents=True, exist_ok=True)
    for platform, start in (("mac", "Mac.command"), ("windows", "Windows.cmd")):
        name = f"ereader-privacy-guard-{VERSION}-{platform}.zip"
        launcher = (tools / "launchers" / start).read_bytes()
        with zipfile.ZipFile(output / name, "w") as archive:
            if platform == "windows":
                launcher = launcher.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            add(archive, start, launcher, 0o755)
            for script, data in scripts.items():
                add(archive, "payload/" + script, data)
            add(archive, "payload/guard.apk", contents)
            add(archive, "payload/guard.apk.sha256", checksum)
        print(output / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    bundle(args.apk, args.output)
