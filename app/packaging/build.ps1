# Build the installed app and its installer:  powershell -File packaging\build.ps1
#   1. PyInstaller -> dist\maxio\maxio.exe (one folder)
#   2. Inno Setup  -> dist\maxio-setup-<version>.exe, and its SHA-256 for release\latest.json
# Run from app\ with the virtual environment set up (pip install -e .[dev] pyinstaller).
$ErrorActionPreference = "Stop"
$app = Split-Path -Parent $PSScriptRoot
Set-Location $app

$version = (& .venv\Scripts\python -c "import maxio; print(maxio.__version__)").Trim()
Write-Host "Building maxio $version"

& .venv\Scripts\python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed; not building." }

& .venv\Scripts\python -m PyInstaller packaging\maxio.spec --noconfirm --distpath dist --workpath build
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
          "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    Write-Host "Inno Setup 6 is not installed, so only dist\maxio\ was built (winget install JRSoftware.InnoSetup)."
    exit 0
}
& $iscc "/DAppVersion=$version" packaging\maxio.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed." }

$setup = Join-Path $app "dist\maxio-setup-$version.exe"
$hash = (Get-FileHash $setup -Algorithm SHA256).Hash.ToLower()
$size = (Get-Item $setup).Length
Write-Host ""
Write-Host "Installer: $setup"
Write-Host "For release\latest.json:  `"version`": `"$version`", `"sha256`": `"$hash`", `"size`": $size"
