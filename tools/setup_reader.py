"""Interactive USB setup for the bundled eReader Privacy Guard release."""
import argparse
from contextlib import contextmanager, redirect_stdout
from dataclasses import dataclass
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path
import re
import subprocess
import sys

# Isolated Python (-I) and the Windows embedded runtime omit the script directory.
ROOT = Path(__file__).resolve().parent
if __package__:
    from . import privacy, reader_audit
else:
    sys.path.insert(0, str(ROOT))
    import privacy
    import reader_audit

GUARD = reader_audit.GUARD
VERSION_CODE = "6"
CHECK_ERRORS = (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError)


def tr(en, ko):
    return ko if os.getenv("GUARD_LANG") == "ko" else en


class Stopped(Exception):
    """A message safe to display without device IDs, app inventories or local paths."""


@contextmanager
def on_failure(en, ko):
    try:
        yield
    except (*CHECK_ERRORS, KeyboardInterrupt) as exc:
        raise Stopped(tr(en, ko)) from exc


def adb(path, *args, timeout=20):
    env = os.environ.copy()
    for key in ("ANDROID_SERIAL", "ADB_SERVER_SOCKET", "ANDROID_ADB_SERVER_ADDRESS",
                "ANDROID_ADB_SERVER_PORT", "ADB_TRACE"):
        env.pop(key, None)
    result = subprocess.run([str(path), *args], stdin=subprocess.DEVNULL, capture_output=True,
                            encoding="utf-8", errors="replace", env=env, timeout=timeout, check=True)
    return result.stdout.strip()


def usb(path):
    # -d also works with USB backends that omit the usb: field in devices -l.
    serial = adb(path, "-d", "get-serialno")
    privacy.require(re.fullmatch(r"[A-Za-z0-9_.-]+", serial) and serial.lower() != "unknown"
                    and not serial.startswith("emulator-") and "_adb-tls-" not in serial, "USB serial")
    rows = [line.split() for line in adb(path, "devices", "-l").splitlines()]
    matches = [row for row in rows if row and row[0] == serial]
    privacy.require(len(matches) == 1 and matches[0][1:2] == ["device"], "USB authorization")
    ids = [field for field in matches[0] if re.fullmatch(r"transport_id:[1-9][0-9]*", field)]
    privacy.require(len(ids) == 1, "USB transport")
    return serial, ids[0].split(":")[1]


@dataclass(frozen=True)
class Reader:
    path: Path
    serial: str
    transport: str

    def run(self, *args, timeout=20):
        # Pin this connection, even if the user swaps readers at the confirmation prompt.
        return adb(self.path, "-t", self.transport, *args, timeout=timeout)

    def shell(self, *args):
        return self.run("shell", *args)

    def identify(self):
        with on_failure("Unlock the reader. Setup requires only the owner account and no other profiles.",
                        "잠금을 해제하세요. 리더기에 소유자 계정만 있고 다른 프로필이 없어야 합니다."):
            privacy.check_owner(self.shell)
        with on_failure("Use a BOOX, Bigme, Meebook or Moaan reader with Android 8 or later. "
                        "Setup could not identify a single supported reader profile.",
                        "안드로이드 8 이상인 BOOX, Bigme, Meebook, Moaan 리더기를 사용하세요. "
                        "기본 앱 목록에서 지원 기종을 하나로 확인하지 못했습니다."):
            maker, model, sdk = (self.shell("getprop", key) for key in
                                 ("ro.product.manufacturer", "ro.product.model", "ro.build.version.sdk"))
            privacy.require(model.isprintable() and model.lower() not in ("", "unknown")
                            and re.fullmatch(r"[0-9]+", sdk) and int(sdk) >= 26, "Android version")
            system = reader_audit.packages(self.shell, "-s", "--user", "0")
            profiles = reader_audit.matching_profiles(system)
            privacy.require(len(profiles) == 1, "Reader profile")
            return profiles[0], maker, model, sdk


def connect(path):
    while True:
        try:
            return Reader(path, *usb(path))
        except (OSError, subprocess.SubprocessError, ValueError):
            print(tr("Connect just one reader with a USB data cable. Unlock it, turn on USB debugging "
                     "and approve this computer on the reader.",
                     "데이터 전송용 USB 케이블로 리더기 한 대만 연결하세요. 리더기의 잠금을 해제하고 "
                     "USB 디버깅을 켠 뒤 이 컴퓨터를 허용하세요."))
            if input(tr("R to retry, Enter to exit > ", "R 재시도, Enter 종료 > ")).strip().lower() != "r":
                raise Stopped(tr("No changes made.", "기기를 변경하지 않았습니다."))


def audit(reader, profile, poke7):
    shell = reader.shell
    with redirect_stdout(StringIO()):
        installed, always_on, block = reader_audit.settings(shell)
    labels = {"installed": "설치됨", "not installed": "설치 안 됨", "none": "없음", "unknown": "확인 불가",
              "eReader Privacy Guard": "전자책 리더 통신 차단", "another app": "다른 앱",
              "on": "켜짐", "off": "꺼짐", "unset": "설정 안 됨"}
    print(tr(f"eReader Privacy Guard · {installed}", f"전자책 리더 통신 차단 · {labels[installed]}"))
    print(tr(f"Always-on VPN · {always_on}", f"항상 켜짐 VPN · {labels[always_on]}"))
    print(tr(f"Block connections without VPN · {block}", f"VPN 없는 연결 차단 · {labels[block]}"))
    print(tr("Check the VPN connection on the reader. Settings alone do not prove blocking.",
             "VPN 연결은 리더기에서 확인하세요. 설정만으로 실제 차단 여부는 알 수 없습니다."))
    if poke7:
        with redirect_stdout(StringIO()):
            states, _ = privacy.inspect(shell, {})
        granted = privacy.allowed(states)
        count = len(granted.keys() - {"usage"})
        total = len(states.keys() - {"usage"})
        print(tr(f"System log access · {count} of {total} checked apps",
                 f"시스템 로그 읽기 허용 · 점검한 앱 {total}개 중 {count}개"))
        if "usage" in states:
            print(tr("Factory test app usage access · ", "공장 검사 앱의 사용 기록 조회 · ") +
                  (tr("allowed", "허용") if "usage" in granted else tr("restricted", "제한")))
        return
    targets = reader_audit.PROFILES[profile][1] & reader_audit.packages(shell, "-s", "-e", "--user", "0")
    if not targets:
        print(tr("No matching enabled system apps.", "점검할 기본 앱이 없습니다."))
        return
    grants = {"granted": "허용", "not granted": "미허용", "not requested": "요청 안 함", "unknown": "확인 불가"}
    for app in sorted(targets):
        with redirect_stdout(StringIO()):
            pair = reader_audit.inspect_app(shell, app)
        logs, usage = pair or ("unknown", "unknown")
        print(app, tr(f"· system logs {logs} · usage statistics {usage}",
                      f"· 시스템 로그 읽기 {grants[logs]} · 사용 기록 조회 {grants[usage]}"))


def install(reader):
    apk = ROOT / "guard.apk"
    with on_failure("The app file is missing or damaged. Download and extract the complete setup package again.",
                    "앱 파일이 없거나 손상됐습니다. 설치 파일 전체를 다시 내려받아 압축을 푸세요."):
        expected = (ROOT / "guard.apk.sha256").read_bytes()
        privacy.require(re.fullmatch(rb"[0-9a-fA-F]{64}\n", expected)
                        and sha256(apk.read_bytes()).hexdigest() == expected[:64].decode().lower(), "APK hash")
    print(tr("Installing the app. Approve installation on the reader if asked.",
             "앱을 설치합니다. 리더기에 설치 요청이 뜨면 허용하세요."))
    with on_failure("Could not confirm installation. Built-in app permissions are unchanged. "
                    "Keep the existing app, check USB and available space, then run option 2.",
                    "설치를 확인하지 못했습니다. 설치 프로그램은 기본 앱 권한을 바꾸지 않았습니다. "
                    "기존 앱을 지우지 말고 USB 연결과 저장 공간을 확인한 뒤 2번으로 점검하세요."):
        result = reader.run("install", "-r", "--no-incremental", str(apk), timeout=180)
        privacy.require(result.splitlines()[-1:] == ["Success"], "Install result")
        privacy.require(GUARD in reader_audit.packages(reader.shell, "--user", "0", GUARD), "Installed package")
        dump = reader.shell("dumpsys", "package", GUARD)
        codes = re.findall(r"(?m)^[ \t]*versionCode=(\S+)", dump)
        privacy.require(codes == [VERSION_CODE], "Installed version")
    print(tr("Installation verified.", "앱 설치를 확인했습니다."))


def permissions(reader, restore):
    folder = Path.home() / ".poke7-privacy-guard"
    if restore:
        with on_failure("No valid original backup found. Use the computer and account that ran setup.",
                        "이 리더기의 원본 백업을 찾지 못했습니다. 설정할 때 쓴 컴퓨터와 사용자 계정으로 실행하세요."):
            device = privacy.device_id(reader.shell)
            privacy.read_backup(folder / (device + ".json"), device)
        print(tr("Restoring saved permissions…", "백업한 권한을 복구합니다."))
    else:
        print(tr("Saving the original permissions and checking each change…",
                 "원래 권한을 백업하고 변경 결과를 하나씩 확인합니다."))
    with on_failure("Some permissions may have changed. Keep the original backup in ~/.poke7-privacy-guard/. "
                    "Reconnect the reader, check with option 2 and restore with option 3 on this computer.",
                    "권한 변경 중 문제가 생겼습니다. 일부 권한은 이미 바뀌었을 수도 있습니다. "
                    "~/.poke7-privacy-guard/의 원본 백업을 보관하세요. "
                    "리더기를 다시 연결하고 이 컴퓨터에서 2번으로 점검한 뒤 3번으로 복구하세요."):
        with redirect_stdout(StringIO()):
            verified, skipped = privacy.run(reader.shell, "restore" if restore else "apply", folder)
    print(tr(f"Verified {verified} settings. Keep the backup in ~/.poke7-privacy-guard/.",
             f"설정 {verified}건을 확인했습니다. ~/.poke7-privacy-guard/에 있는 백업을 보관하세요."))
    if skipped:
        print(tr(f"Skipped {skipped} removed apps. Their permissions were left unchanged.",
                 f"사용자가 삭제한 기본 앱 {skipped}개의 권한은 그대로 두었습니다."))


def launch(reader):
    steps = tr(
        "1. Unlock the reader. Unless it shows Blocking, check the list, tap Start blocking "
        "and approve the VPN request. Blocking stays off if the list is empty.\n"
        "2. In VPN settings, enable Always-on VPN. Leave Block connections without VPN off.\n"
        "3. Check the VPN connection on the reader. Turn off USB debugging when finished.",
        "1. 리더기 잠금을 풀고 ‘차단 중’인지 확인하세요. 차단이 꺼져 있으면 목록을 확인하고 "
        "‘차단 시작’을 눌러 VPN 요청을 승인하세요. 대상 앱이 없으면 차단이 시작되지 않습니다.\n"
        "2. ‘VPN 설정 열기’에서 ‘항상 켜짐’을 켜세요. ‘VPN 없는 연결 차단’은 꺼 두세요.\n"
        "3. 리더기에서 VPN 연결을 확인하세요. 작업을 마치면 USB 디버깅을 끄세요.")
    with on_failure("Installation succeeded. Unlock the reader and open eReader Privacy Guard manually.\n" + steps,
                    "설치를 마쳤습니다. 리더기 잠금을 해제하고 ‘전자책 리더 통신 차단’을 직접 여세요.\n" + steps):
        result = reader.shell("am", "start", "-W", "--user", "0", "-n", GUARD + "/.Main")
        privacy.require("Status: ok" in result.splitlines(), "App launch")
    print(steps)


def setup(path, choice):
    if not path.is_absolute() or not path.is_file():
        raise Stopped(tr("USB tools are missing. Reopen setup from the extracted folder.",
                         "USB 연결 도구가 없습니다. 압축을 푼 폴더에서 설치 프로그램을 다시 여세요."))
    reader = connect(path)
    identity = reader.identify()
    profile, _, model, sdk = identity
    poke7 = identity == ("BOOX", "ONYX", "Poke7", "30")
    version = "11" if sdk == "30" else f"API {sdk}"
    print(tr(f"Reader · {profile} {model} (Android {version})",
             f"리더기 · {profile} {model} (안드로이드 {version})"))
    if choice == "2":
        with on_failure("Could not complete the check. Reconnect the reader and try option 2 again.",
                        "점검을 마치지 못했습니다. 리더기를 다시 연결하고 2번으로 다시 점검하세요."):
            audit(reader, profile, poke7)
        return

    restore = choice == "3"
    if restore:
        if not poke7:
            raise Stopped(tr("Only BOOX Poke7 on Android 11 supports permission restore.",
                             "안드로이드 11을 쓰는 BOOX Poke7에서만 권한을 복구합니다."))
        print(tr("Restore saved log and usage permissions. The app and VPN settings stay as they are.",
                 "백업한 시스템 로그 읽기와 사용 기록 조회 권한을 복구합니다. 앱과 VPN 설정은 그대로 둡니다."))
    else:
        print(tr("Install or update eReader Privacy Guard and open it. Existing app data stays on the reader.",
                 "기존 데이터를 유지한 채 ‘전자책 리더 통신 차단’을 설치하거나 업데이트하고 앱을 엽니다."))
        if poke7:
            print(tr("Save the original permissions on this computer. Limit log access for up to 15 ONYX "
                     "apps and usage access for the factory test app. Some apps may restart.",
                     "이 컴퓨터에 원래 권한을 백업합니다. ONYX 기본 앱 최대 15개의 시스템 로그 읽기와 "
                     "공장 검사 앱의 사용 기록 조회를 제한합니다. 일부 앱이 다시 시작되는 경우가 있습니다."))
        else:
            print(tr("Setup checks built-in app permissions and leaves them unchanged.",
                     "기본 앱 권한은 점검만 합니다."))
    if input(tr("Y to continue, Enter to cancel > ", "Y 진행, Enter 취소 > ")).strip().lower() != "y":
        print(tr("Cancelled. No changes made.", "취소했습니다. 기기를 변경하지 않았습니다."))
        return

    with on_failure("The USB connection changed. Reconnect just this reader and run setup again.",
                    "USB 연결이 바뀌었습니다. 이 리더기만 연결한 뒤 설치 프로그램을 다시 여세요."):
        privacy.require(usb(path) == (reader.serial, reader.transport) and reader.identify() == identity, "Reader")
    if restore:
        permissions(reader, True)
        print(tr("Restore finished. Removed apps stay removed.", "복구를 마쳤습니다. 삭제한 앱은 다시 설치하지 않습니다."))
        return

    install(reader)
    if poke7:
        permissions(reader, False)
    else:
        try:
            audit(reader, profile, poke7)
        except CHECK_ERRORS:
            print(tr("The app is installed. The check failed. Built-in app permissions are unchanged. "
                     "Retry with option 2 after reconnecting.",
                     "앱을 설치했지만 점검을 마치지 못했습니다. 기본 앱 권한은 바꾸지 않았습니다. "
                     "다시 연결한 뒤 2번으로 점검하세요."))
    launch(reader)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", required=True, type=Path)
    args = parser.parse_args(argv)
    print(tr("eReader Privacy Guard · USB setup\n"
             "Unlock one reader, enable USB debugging, connect by USB and approve this computer.\n"
             "1  Install and set up (default)\n2  Check only\n3  Restore permissions from backup\n0  Exit",
             "전자책 리더 통신 차단 · USB 설치\n"
             "리더기 한 대의 잠금을 풀고 USB 디버깅을 켜세요. USB로 연결한 뒤 이 컴퓨터를 허용하세요.\n"
             "1  설치 및 설정 (기본)\n2  점검만 하기\n3  백업에서 권한 복구\n0  종료"))
    try:
        choice = input(tr("Choose [1] > ", "선택 [1] > ")).strip() or "1"
        if choice == "0":
            return 0
        if choice not in ("1", "2", "3"):
            raise Stopped(tr("Choose 1, 2, 3 or 0.", "1, 2, 3, 0 중 하나를 선택하세요."))
        setup(args.adb, choice)
        return 0
    except (KeyboardInterrupt, EOFError):
        print(tr("Cancelled.", "취소했습니다."))
        return 0
    except Stopped as exc:
        print(tr("Stopped. ", "중단했습니다. ") + str(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
