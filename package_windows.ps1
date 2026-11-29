$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$srcDir = Join-Path $projectRoot "src"
$buildRoot = Join-Path $projectRoot "build"
$distRoot = Join-Path $projectRoot "dist"
$appDir = Join-Path $distRoot "GoBackN_Windows"

python -m PyInstaller --version | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller is not installed. Run: python -m pip install -r requirements-build.txt"
}

New-Item -ItemType Directory -Force -Path $buildRoot, $distRoot, $appDir | Out-Null

$commonArgs = @(
    "--clean",
    "--noconfirm",
    "--onefile",
    "--console",
    "--distpath", (Join-Path $buildRoot "pyinstaller-dist"),
    "--workpath", (Join-Path $buildRoot "pyinstaller-work"),
    "--specpath", (Join-Path $buildRoot "spec"),
    "--paths", $srcDir
)

python -m PyInstaller @commonArgs --name GoBackN (Join-Path $srcDir "gbn_app.py")
if ($LASTEXITCODE -ne 0) {
    throw "Failed to build GoBackN.exe"
}

python -m PyInstaller @commonArgs --name GBNLogAnalyzer (Join-Path $srcDir "analyze_logs.py")
if ($LASTEXITCODE -ne 0) {
    throw "Failed to build GBNLogAnalyzer.exe"
}

Copy-Item (Join-Path $buildRoot "pyinstaller-dist\GoBackN.exe") $appDir -Force
Copy-Item (Join-Path $buildRoot "pyinstaller-dist\GBNLogAnalyzer.exe") $appDir -Force
Copy-Item (Join-Path $srcDir "config.ini") $appDir -Force
Copy-Item (Join-Path $srcDir "README.md") $appDir -Force

$deliverables = @(
    Get-Item (Join-Path $appDir "GoBackN.exe")
    Get-Item (Join-Path $appDir "GBNLogAnalyzer.exe")
    Get-Item (Join-Path $appDir "config.ini")
    Get-Item (Join-Path $appDir "README.md")
)

Write-Host "Windows app folder: $appDir"
$deliverables | Select-Object FullName, Length
