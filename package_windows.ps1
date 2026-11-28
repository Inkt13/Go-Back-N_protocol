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

$appZip = Join-Path $distRoot "GoBackN_Windows.zip"
if (Test-Path $appZip) {
    Remove-Item $appZip -Force
}
Compress-Archive -Path (Join-Path $appDir "*") -DestinationPath $appZip

$sourceZip = Join-Path $distRoot "GoBackN_Source.zip"
if (Test-Path $sourceZip) {
    Remove-Item $sourceZip -Force
}
$sourceStage = Join-Path $buildRoot "source-package"
if (Test-Path $sourceStage) {
    Remove-Item $sourceStage -Recurse -Force
}
$stagedSrc = Join-Path $sourceStage "src"
$stagedDocs = Join-Path $sourceStage "docs"
New-Item -ItemType Directory -Force -Path $stagedSrc, $stagedDocs | Out-Null
Copy-Item (Join-Path $srcDir "*") $stagedSrc -Recurse -Force
Copy-Item (Join-Path $projectRoot "docs\*.pdf") $stagedDocs -Force
Copy-Item (Join-Path $projectRoot "package_windows.ps1") $sourceStage -Force
Copy-Item (Join-Path $projectRoot "requirements-build.txt") $sourceStage -Force
if (Test-Path (Join-Path $stagedSrc "__pycache__")) {
    Remove-Item (Join-Path $stagedSrc "__pycache__") -Recurse -Force
}
Compress-Archive -Path (Join-Path $sourceStage "*") -DestinationPath $sourceZip

$deliverables = @(
    Get-Item (Join-Path $appDir "GoBackN.exe")
    Get-Item (Join-Path $appDir "GBNLogAnalyzer.exe")
    Get-Item $appZip
    Get-Item $sourceZip
)
foreach ($file in $deliverables) {
    if ($file.Length -ge 250MB) {
        throw "$($file.FullName) exceeds the 250 MB upload limit"
    }
}

Write-Host "Windows app package: $appZip"
Write-Host "Complete source package: $sourceZip"
$deliverables | Select-Object FullName, Length
