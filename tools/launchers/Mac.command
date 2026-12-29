#!/bin/bash
# Run from the extracted release folder. No system Python, admin account or PATH changes needed.
set -euo pipefail
umask 077
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
root=$(cd -P "$(dirname "$0")" && pwd)
cache="$HOME/Library/Caches/eReaderPrivacyGuard"
language=$(/usr/bin/defaults read -g AppleLocale 2>/dev/null || true)
export GUARD_LANG=en
case "$language" in ko*) GUARD_LANG=ko ;; esac

say_text() {
    if [[ $GUARD_LANG == ko ]]; then printf '%s\n' "$2"; else printf '%s\n' "$1"; fi
}

work=''
finish() {
    local status=$?
    if [[ -n $work ]]; then rm -rf -- "$work"; fi
    if [[ -t 0 ]]; then
        say_text 'Press Return to finish.' 'Return 키를 누르면 끝납니다.'
        read -r _ || true
    fi
    exit "$status"
}
trap finish EXIT
fail() {
    say_text 'Setup stopped. Check your connection and extract the entire ZIP again.' \
        '설치를 중단했습니다. 인터넷 연결을 확인하고 ZIP 파일 전체를 다시 풀어 주세요.' >&2
    exit 1
}

verified() {
    [[ -f $1 && ! -L $1 ]] && [[ $(shasum -a 256 < "$1" | cut -d' ' -f1) == "$2" ]]
}

fetch() {
    local archive=$1 url=$2 digest=$3
    if ! verified "$cache/$archive" "$digest"; then
        curl -q --proto '=https' --proto-redir '=https' -fsSL --connect-timeout 20 --max-time 240 \
            --retry 2 --output "$work/$archive.part" "$url" || fail
        verified "$work/$archive.part" "$digest" || fail
        mv -f "$work/$archive.part" "$cache/$archive" || fail
    fi
    # Extract the exact copy we verified, even if another launch updates the cache.
    cp "$cache/$archive" "$work/$archive" || fail
    verified "$work/$archive" "$digest" || fail
}

printf '\neReader Privacy Guard 1.0.0\n\n'
[[ -f "$root/payload/setup_reader.py" && -f "$root/payload/guard.apk" ]] || fail
case "$(uname -m)" in
    arm64) arch=aarch64; py_hash=d48c41b0e03bb060c3a87e18b00e4b1947671fb0286fa6c9066e1637f40c82c8 ;;
    x86_64) arch=x86_64; py_hash=f42a1c210e73a27dcbecb5bafc0ef6733b5d9f2606c73fc714ecef3e3428cfc0 ;;
    *) say_text 'Use a Mac with Apple silicon or an Intel Mac.' 'Apple Silicon 또는 Intel Mac에서 실행하세요.'; exit 1 ;;
esac
py_name="python-3.13.18-20261215-$arch.tar.gz"
py_url="https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.13.18%2B20261215-$arch-apple-darwin-install_only_stripped.tar.gz"
adb_name=platform-tools_r37.0.3-darwin.zip
adb_hash=df21339b9371fef9b19264404338dc686f59a88a1dce634b963da344909001d6
if ! verified "$cache/$py_name" "$py_hash" || ! verified "$cache/$adb_name" "$adb_hash"; then
    say_text 'Setup downloads Python from Astral and Android Platform Tools from Google (about 40 MB).' \
        '설치에 필요한 Python과 안드로이드 연결 도구를 Astral과 Google에서 내려받습니다(약 40MB).'
    say_text 'Review the Android SDK terms at' '안드로이드 개발 도구 이용 약관을 확인하세요.'
    echo 'https://developer.android.com/studio/terms'
    say_text 'Type Y and press Return to accept the terms and download. Any other answer cancels.' \
        '약관에 동의하고 내려받으려면 Y를 입력하고 Return 키를 누르세요. 다른 답을 입력하면 취소합니다.'
    read -r answer || exit 1
    [[ $answer == [Yy] ]] || exit 0
fi
say_text 'Preparing the USB tools…' 'USB 연결 도구를 준비하고 있습니다.'
mkdir -p "$cache" || fail
work=$(mktemp -d "$cache/run.XXXXXXXX") || fail
fetch "$py_name" "$py_url" "$py_hash"
fetch "$adb_name" "https://dl.google.com/android/repository/$adb_name" "$adb_hash"
tar -xzf "$work/$py_name" -C "$work" || fail
unzip -q "$work/$adb_name" 'platform-tools/adb' -d "$work" || fail
"$work/python/bin/python3" -I -B "$root/payload/setup_reader.py" --adb "$work/platform-tools/adb"
