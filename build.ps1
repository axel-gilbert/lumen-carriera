# Builds dist\Lumen-Setup.exe  -  usage: right-click > Run with PowerShell, or  .\build.ps1
$ErrorActionPreference = "Continue"
function Check($m) { if ($LASTEXITCODE -ne 0) { Write-Host "ERROR: $m" -ForegroundColor Red; exit 1 } }
$root = $PSScriptRoot
Set-Location $root

Write-Host "1/3  Python dependencies..." -ForegroundColor Cyan
python -m pip install --quiet --disable-pip-version-check --upgrade -r requirements.txt pyinstaller 2>$null
Check "dependency install"

Write-Host "2/3  Building the app..." -ForegroundColor Cyan
$app = Join-Path $root "app"
$ver = if ($env:LUMEN_VERSION) { $env:LUMEN_VERSION } else { "1.1.0" }
Set-Content -Path "$app\_version.py" -Value "__version__ = '$ver'" -Encoding ascii   # read by the auto-updater
$bd = Join-Path $env:TEMP "lumen_build"   # short path (Windows 260-character limit)
python -m PyInstaller --noconfirm --clean --windowed --name Lumen `
  --icon "$app\assets\icon.ico" --add-data "$app\ui;ui" --add-data "$app\assets;assets" --add-data "$app\pixel_modes.json;." `
  --collect-all bleak --collect-all soundcard --collect-submodules winrt --collect-all webview `
  --distpath "$bd\dist" --workpath "$bd\work" --specpath "$bd" "$app\main.py" 2>$null
Check "PyInstaller"

Write-Host "3/3  Building the installer..." -ForegroundColor Cyan
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe") |
  Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
  winget install --id JRSoftware.InnoSetup -e --scope user --silent --accept-package-agreements --accept-source-agreements
  $iscc = "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
}
& $iscc "/DAppVersion=$ver" "/DBuildDir=$bd\dist\Lumen" "$root\installer\Lumen.iss" | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
Write-Host "OK -> $root\dist\Lumen-Setup.exe" -ForegroundColor Green
