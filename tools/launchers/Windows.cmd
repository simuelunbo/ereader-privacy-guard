@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ERRORLEVEL="
set "GUARD_CMD=%~f0"
rem The UTF-8 messages below exit /b are data. Keep the command itself ASCII.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -Command ^
  "$ErrorActionPreference = 'Stop';" ^
  "$ProgressPreference = 'SilentlyContinue';" ^
  "$ko = $PSUICulture -like 'ko*';" ^
  "$env:GUARD_LANG = if ($ko) { 'ko' } else { 'en' };" ^
  "$msg = @{};" ^
  "foreach ($line in [IO.File]::ReadAllLines($env:GUARD_CMD)) {" ^
  "  if ($line -match '^::(\w+) (.+)$') { $msg[$Matches[1]] = $Matches[2].Split('|')[[int]$ko] }" ^
  "};" ^
  "function Expand-Verified($file, $digest, $folder) {" ^
  "  $stream = [IO.File]::OpenRead($file);" ^
  "  try {" ^
  "    if ((Get-FileHash -InputStream $stream -Algorithm SHA256).Hash -ne $digest) { return $false };" ^
  "    [IO.Compression.ZipFile]::ExtractToDirectory($file, $folder);" ^
  "    return $true;" ^
  "  } finally { $stream.Dispose() }" ^
  "};" ^
  "function Install-Tool($url, $digest, $folder) {" ^
  "  $name = ([uri]$url).Segments[-1];" ^
  "  $saved = Join-Path $cache $name;" ^
  "  if ([IO.File]::Exists($saved) -and (Expand-Verified $saved $digest $folder)) { return };" ^
  "  $part = Join-Path $run $name;" ^
  "  Write-Host $msg.download $name;" ^
  "  try { Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $part -TimeoutSec 120 -MaximumRedirection 0 }" ^
  "  catch { throw $msg.network };" ^
  "  if (-not (Expand-Verified $part $digest $folder)) { throw $msg.invalid };" ^
  "  [IO.File]::Delete($saved);" ^
  "  [IO.File]::Move($part, $saved);" ^
  "};" ^
  "$run = $null;" ^
  "try {" ^
  "  Write-Host 'eReader Privacy Guard';" ^
  "  if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -and $env:PROCESSOR_ARCHITEW6432 -ne 'AMD64') { throw $msg.cpu };" ^
  "  $payload = Join-Path ([IO.Path]::GetDirectoryName($env:GUARD_CMD)) 'payload';" ^
  "  foreach ($file in 'setup_reader.py','privacy.py','reader_audit.py','guard.apk','guard.apk.sha256') {" ^
  "    if (-not [IO.File]::Exists((Join-Path $payload $file))) { throw $msg.extract }" ^
  "  };" ^
  "  $cache = Join-Path $env:LOCALAPPDATA 'eReader Privacy Guard';" ^
  "  Write-Host $msg.first;" ^
  "  Write-Host $msg.reuse $cache;" ^
  "  Write-Host 'Android SDK   https://developer.android.com/studio/terms';" ^
  "  if ((Read-Host $msg.consent) -ne 'Y') { Write-Host $msg.cancel; exit 0 };" ^
  "  Write-Host $msg.prepare;" ^
  "  Add-Type -AssemblyName System.IO.Compression.FileSystem;" ^
  "  if ([Net.ServicePointManager]::SecurityProtocol -ne 0) {" ^
  "    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12" ^
  "  };" ^
  "  $run = Join-Path $cache ([guid]::NewGuid().ToString('N'));" ^
  "  [void][IO.Directory]::CreateDirectory($run);" ^
  "  $runtime = Join-Path $run 'python';" ^
  "  Install-Tool 'https://www.python.org/ftp/python/3.14.10/python-3.14.10-embed-amd64.zip'" ^
  "    '90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159' $runtime;" ^
  "  Install-Tool 'https://dl.google.com/android/repository/platform-tools_r37.0.3-win.zip'" ^
  "    '89d108360a3bf2924d3bea837239edaccc22fd6ff5befd3787c4348a9fe4f09d' $run;" ^
  "  $python = Join-Path $runtime 'python.exe';" ^
  "  $setup = Join-Path $payload 'setup_reader.py';" ^
  "  $adb = Join-Path $run 'platform-tools\adb.exe';" ^
  "  & $python -I -B $setup --adb $adb;" ^
  "  if ($LASTEXITCODE -ne 0) { Write-Host $msg.failed $LASTEXITCODE };" ^
  "  exit $LASTEXITCODE;" ^
  "} catch {" ^
  "  Write-Host $msg.failed $_.Exception.Message;" ^
  "  exit 1;" ^
  "} finally {" ^
  "  if ($run -and [IO.Directory]::Exists($run)) {" ^
  "    try { [IO.Directory]::Delete($run, $true) } catch { Write-Host $msg.cleanup $run }" ^
  "  };" ^
  "  Write-Host $msg.close;" ^
  "}"
set "result=%ERRORLEVEL%"
set /p "ignored="
exit /b %result%

::cpu Use Windows 10 or 11 on an x64 PC.|Windows 10 또는 11을 사용하는 x64 PC에서 실행하세요.
::extract Extract the entire ZIP before opening Windows.cmd.|ZIP 파일의 압축을 모두 푼 뒤 Windows.cmd를 실행하세요.
::first On first use, setup downloads Python from python.org and Android Platform-Tools from Google (about 21 MB).|처음 실행하면 python.org에서 Python을, Google에서 Android Platform-Tools를 내려받습니다(약 21 MB).
::reuse Setup checks and reuses the ZIP files in this folder.|다음 실행부터는 아래 폴더의 ZIP 파일을 검증한 뒤 다시 사용합니다.
::consent To accept the Android SDK terms and allow downloads, type Y and press Enter. Otherwise press Enter to cancel|Android SDK 약관과 다운로드에 동의하면 Y를 입력하고 Enter를 누르세요. 취소하려면 Enter만 누르세요
::cancel Setup canceled.|설치를 취소했습니다.
::prepare Checking the tools for this PC...|PC에서 사용할 도구를 확인하고 있습니다.
::download Downloading|내려받는 중
::network Download failed. Check your connection and free disk space, then try again.|파일을 내려받지 못했습니다. 인터넷 연결과 디스크 여유 공간을 확인한 뒤 다시 실행하세요.
::invalid The downloaded file failed the SHA-256 check. Download a new setup ZIP from the project.|내려받은 파일의 SHA-256 검증에 실패했습니다. 프로젝트에서 설치 ZIP 파일을 다시 받으세요.
::failed Setup stopped.|설치를 중단했습니다.
::cleanup Windows could not remove this temporary folder. Delete it after restarting your PC.|Windows에서 다음 임시 폴더를 지우지 못했습니다. PC를 다시 시작한 뒤 이 폴더만 지우세요.
::close Press Enter to close this window.|창을 닫으려면 Enter를 누르세요.
