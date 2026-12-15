# Builds installer\Output\my-journal-setup-<version>.exe
# Needs: Python with PySide6 and PyInstaller (python -m pip install PySide6 pyinstaller), and Inno Setup 6.
$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$root = Split-Path $here -Parent
$build = Join-Path $here "build"

$version = (Select-String -Path (Join-Path $root "journal.pyw") -Pattern '^APP_VERSION = "(.+)"').Matches[0].Groups[1].Value
Write-Host "Building My Journal $version"

if (Test-Path $build) { Remove-Item -Recurse -Force $build }
New-Item -ItemType Directory -Force $build | Out-Null

# 1. the icon and the wizard's pictures
python (Join-Path $here "make_art.py") $build
if ($LASTEXITCODE) { throw "Drawing the icon failed" }

# 2. the app itself, with Python packed in so nobody needs Python installed
#    (the typing and page sounds too, if there's a sounds folder: the app is silent without one)
$sounds = @()
if (Test-Path (Join-Path $root "sounds")) { $sounds = @("--add-data", "$(Join-Path $root 'sounds');sounds") }
$words = @("--add-data", "$(Join-Path $root 'words');words")
python -m PyInstaller (Join-Path $root "journal.pyw") `
    --name "my-journal" --windowed --noconfirm --clean `
    --icon (Join-Path $build "icon.ico") `
    $sounds $words `
    --distpath (Join-Path $build "dist") --workpath (Join-Path $build "work") --specpath $build `
    --exclude-module tkinter --exclude-module unittest
if ($LASTEXITCODE) { throw "PyInstaller failed" }

# 2b. the autofill helper the browser starts (a small console program, Python's standard library only),
#     and the browser extension, both next to the app
python -m PyInstaller (Join-Path $root "autofill_host.py") `
    --name "my-journal-autofill" --onefile --console --noconfirm `
    --icon (Join-Path $build "icon.ico") `
    --distpath (Join-Path $build "dist\my-journal") --workpath (Join-Path $build "work-autofill") --specpath $build `
    --exclude-module tkinter --exclude-module unittest
if ($LASTEXITCODE) { throw "PyInstaller failed on the autofill helper" }
Copy-Item -Recurse -Force (Join-Path $root "browser-extension") (Join-Path $build "dist\my-journal\browser-extension")

# 3. the setup wizard
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
          "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
          "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 isn't installed (winget install JRSoftware.InnoSetup)" }
& $iscc "/DAppVersion=$version" (Join-Path $here "my-journal.iss")
if ($LASTEXITCODE) { throw "Inno Setup failed" }

Get-ChildItem (Join-Path $here "Output") -Filter "my-journal-setup-$version.exe" | ForEach-Object {
    Write-Host ("Done: {0}  ({1:N1} MB)" -f $_.FullName, ($_.Length / 1MB))
}
