param(
    [switch]$AI,
    [string]$Wheelhouse = "",
    [string]$ModelDirectory = ""
)
$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
Set-Location $PSScriptRoot
function Check-Exit([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed (exit $LASTEXITCODE)" }
}
if (-not [Environment]::Is64BitOperatingSystem) { throw "64-bit Windows is required." }
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    py -3.11 -m venv .venv
    Check-Exit "Creating Python 3.11 environment"
}
$Python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$PipArgs = @()
if ($Wheelhouse) {
    $PipArgs = @("--no-index", "--find-links", (Resolve-Path $Wheelhouse).Path)
}
& $Python -m pip install @PipArgs -r requirements.txt -r requirements-build.txt
Check-Exit "Installing base/build dependencies"
if ($AI) {
    & $Python -m pip install @PipArgs -r requirements-ai.txt
    Check-Exit "Installing AI runtime"
    if (-not $ModelDirectory) {
        throw "AI build requires -ModelDirectory with registered official checkpoints. No fake AI build."
    }
    $ModelDirectory = (Resolve-Path $ModelDirectory).Path
    & $Python validate_pretrained.py --directory $ModelDirectory
    Check-Exit "Real pretrained checkpoint inference"
}
& $Python generate_app_assets.py
Check-Exit "Preparing logo icon and static splash image"
& $Python validate.py
Check-Exit "Core regression tests"
& $Python benchmark.py
Check-Exit "Synthetic reference benchmark"
& $Python -m py_compile bootstrap.py generate_app_assets.py app.py
Check-Exit "Python syntax check"
$env:QT_QPA_PLATFORM = "offscreen"
& $Python bootstrap.py --smoke-test
Check-Exit "Static branded splash source smoke test"
$Arguments = @("--noconfirm", "--clean", "--windowed", "--onedir",
    "--name", "RepicVision", "--icon", "assets\RepicVision.ico",
    "--add-data", "assets;assets", "--add-data", "licenses;licenses",
    "--add-data", "README.md;.", "--add-data", "MODEL-STATUS.md;.")
if ($AI) {
    $Arguments += @("--collect-all", "torch", "--add-data", "$ModelDirectory;bundled-models")
} else {
    $Arguments += @("--exclude-module", "torch")
}
& $Python -m PyInstaller @Arguments bootstrap.py
Check-Exit "PyInstaller"
$Exe = Join-Path $PSScriptRoot "dist\RepicVision\RepicVision.exe"
$Smoke = Start-Process -FilePath $Exe -ArgumentList "--smoke-test" -PassThru -Wait
if ($Smoke.ExitCode -ne 0) { throw "Frozen splash and Qt smoke test failed" }
if (-not (Test-Path "dist\RepicVision\assets\RepicVision.ico")) { throw "Branded icon missing from package" }
if (-not (Test-Path "dist\RepicVision\assets\Repic-logo.png")) { throw "Branded splash logo missing from package" }
if (Test-Path "dist\RepicVision\assets\splash.gif") { throw "GIF must not be bundled" }
Remove-Item Env:\QT_QPA_PLATFORM -ErrorAction SilentlyContinue
& $Python -m pip freeze | Out-File -Encoding utf8 "dist\RepicVision\installed-dependencies.txt"
Check-Exit "Recording installed dependencies"
$ISCC = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($ISCC) {
    & $ISCC.Source installer.iss
} else {
    $Compiler = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"
    if (-not (Test-Path $Compiler)) { throw "Install Inno Setup 6 to produce Setup.exe." }
    & $Compiler installer.iss
}
Check-Exit "Inno Setup"
Get-ChildItem installer-output\*.exe | Get-FileHash -Algorithm SHA256 |
    Format-List | Out-File -Encoding utf8 installer-output\SHA256.txt
Write-Host "Unsigned preview installer built with static logo splash. Verify icon on Windows."
