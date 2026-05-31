$ErrorActionPreference = 'Stop'

$ProjectDir = (Split-Path -Parent $PSScriptRoot)
$ProjectDir = (Resolve-Path -LiteralPath $ProjectDir).Path
Set-Location -LiteralPath $ProjectDir

function Stop-HotkeysInstances {
    Get-Process -Name 'hotkeys' -ErrorAction SilentlyContinue |
        Stop-Process -Force -ErrorAction SilentlyContinue

    # Also stop a direct Python run of this same app, so global hooks do not fight the exe.
    Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object {
            $_.CommandLine -and
            ($_.Name -in @('python.exe', 'pythonw.exe', 'py.exe')) -and
            ($_.CommandLine -like "*$ProjectDir*hotkeys.py*")
        } |
        ForEach-Object {
            Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        }

    Start-Sleep -Milliseconds 350
}

function Remove-PathWithRetry([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return }
    for ($i = 1; $i -le 8; $i++) {
        try {
            Remove-Item -LiteralPath $Path -Recurse -Force -ErrorAction Stop
            return
        } catch {
            if ($i -eq 8) { throw }
            Start-Sleep -Milliseconds (250 * $i)
        }
    }
}

function Invoke-Python([string[]]$Arguments) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 @Arguments
    } else {
        & python @Arguments
    }
    if ($LASTEXITCODE -ne 0) {
        throw "Python command failed with exit code ${LASTEXITCODE}: $($Arguments -join ' ')"
    }
}

$Exe = Join-Path $ProjectDir 'hotkeys.exe'
$BuildDir = Join-Path $ProjectDir 'build'
$DistDir = Join-Path $ProjectDir 'dist'
$FeatureDir = Join-Path $ProjectDir 'py-features'
$Entry = Join-Path $ProjectDir 'hotkeys.py'
$AssetDir = Join-Path $ProjectDir 'assets'
$IconScript = Join-Path $ProjectDir 'scripts\create_app_icon.py'
$IconPath = Join-Path $AssetDir 'py-controller.ico'

if (-not (Test-Path -LiteralPath $FeatureDir -PathType Container)) {
    throw "Feature directory not found: $FeatureDir"
}
if (-not (Test-Path -LiteralPath $Entry -PathType Leaf)) {
    throw "Entry script not found: $Entry"
}

Write-Host "Stopping previous hotkeys instances..." -ForegroundColor Yellow
Stop-HotkeysInstances

Write-Host "Installing build dependencies..." -ForegroundColor Cyan
Invoke-Python @('-m', 'pip', 'install', '-r', (Join-Path $ProjectDir 'requirements.txt'))
Invoke-Python @('-m', 'pip', 'install', '--upgrade', 'pyinstaller')

Write-Host "Preparing app icon..." -ForegroundColor Cyan
if (Test-Path -LiteralPath $IconScript -PathType Leaf) {
    Invoke-Python @($IconScript)
}
if (-not (Test-Path -LiteralPath $IconPath -PathType Leaf)) {
    throw "Icon was not generated: $IconPath"
}

Write-Host "Cleaning old build outputs..." -ForegroundColor Cyan
Remove-PathWithRetry $Exe
Remove-PathWithRetry $BuildDir
Remove-PathWithRetry $DistDir

New-Item -ItemType Directory -Path $BuildDir -Force | Out-Null

# Let PyInstaller analyze the modules inside py-features as code instead of
# loading them as loose data files at runtime. Loading app.py from _MEIPASS hid
# stdlib modules such as queue from the frozen importer.
$HiddenImports = @(
    'app',
    'bindings',
    'clipboard_history',
    'clipboard_io',
    'context',
    'dialogs',
    'execute',
    'menu',
    'paste',
    'prompts',
    'run_clipboard',
    'screenshot_ocr',
    'scripts_build_exe',
    'scripts_env',
    'scripts_ext_zip',
    'scripts_zip',
    'tooltip',
    'winapi',
    'queue'
)

Write-Host "Building hotkeys.exe..." -ForegroundColor Cyan
$PyInstallerArgs = @(
    '-m', 'PyInstaller',
    '--noconsole',
    '--onefile',
    '--clean',
    '--name', 'hotkeys',
    '--icon', $IconPath,
    '--distpath', $ProjectDir,
    '--workpath', $BuildDir,
    '--specpath', $BuildDir,
    '--paths', $ProjectDir,
    '--paths', $FeatureDir
)

foreach ($HiddenImport in $HiddenImports) {
    $PyInstallerArgs += @('--hidden-import', $HiddenImport)
}

$PyInstallerArgs += $Entry
Invoke-Python $PyInstallerArgs

if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) {
    throw "Build finished but hotkeys.exe was not found at $Exe"
}

Write-Host "Starting: $Exe" -ForegroundColor Green
Start-Process -FilePath $Exe -WorkingDirectory $ProjectDir
Write-Host "Done." -ForegroundColor Green
