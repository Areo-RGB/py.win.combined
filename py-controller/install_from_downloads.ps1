$ErrorActionPreference = 'Stop'

$Name = 'py-controller'
$Downloads = Join-Path $env:USERPROFILE 'Downloads'
$ProjectsRoot = Join-Path $env:USERPROFILE 'Documents\.projects'
$ProjectDir = Join-Path $ProjectsRoot $Name
$TempRoot = Join-Path $env:TEMP ("${Name}_install_" + [guid]::NewGuid().ToString('N'))

# Running this installer from inside the project blocks deleting/replacing that project.
# Relaunch a temporary copy first so ProjectDir can be overwritten cleanly.
if ($env:PY_CONTROLLER_INSTALL_CHILD -ne '1') {
    $LauncherRoot = Join-Path $env:TEMP ("${Name}_installer_launcher_" + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $LauncherRoot -Force | Out-Null

    $TempScript = Join-Path $LauncherRoot 'install_from_downloads.ps1'
    Copy-Item -LiteralPath $PSCommandPath -Destination $TempScript -Force

    Write-Host "Relaunching installer from temp so the project folder can be replaced..." -ForegroundColor Cyan
    Write-Host "Temp runner: $TempScript" -ForegroundColor DarkGray

    $psi = [System.Diagnostics.ProcessStartInfo]::new()
    $psi.FileName = 'powershell.exe'
    $psi.Arguments = '-NoExit -NoProfile -ExecutionPolicy Bypass -File "' + $TempScript + '"'
    $psi.WorkingDirectory = $env:TEMP
    $psi.UseShellExecute = $false
    $psi.EnvironmentVariables['PY_CONTROLLER_INSTALL_CHILD'] = '1'
    [System.Diagnostics.Process]::Start($psi) | Out-Null
    exit 0
}

Set-Location -LiteralPath $env:TEMP

$zip = Get-ChildItem -LiteralPath $Downloads -Filter "$Name*.zip" -File |
    Where-Object { $_.BaseName -match "^$([regex]::Escape($Name))( \((\d+)\))?$" } |
    ForEach-Object {
        $number = 0
        if ($_.BaseName -match '\((\d+)\)$') { $number = [int]$Matches[1] }
        [pscustomobject]@{ File = $_; Number = $number; LastWriteTime = $_.LastWriteTime }
    } |
    Sort-Object @{ Expression = { $_.Number }; Descending = $true }, @{ Expression = { $_.LastWriteTime }; Descending = $true } |
    Select-Object -First 1

if (-not $zip) {
    throw "No $Name.zip / $Name (n).zip found in $Downloads"
}

$ZipFile = $zip.File
Write-Host "Installing from: $($ZipFile.FullName)" -ForegroundColor Cyan
Write-Host "To:              $ProjectDir" -ForegroundColor Cyan

if (Test-Path -LiteralPath $TempRoot) { Remove-Item -LiteralPath $TempRoot -Recurse -Force }
New-Item -ItemType Directory -Path $TempRoot -Force | Out-Null
Expand-Archive -LiteralPath $ZipFile.FullName -DestinationPath $TempRoot -Force

$Nested = Join-Path (Join-Path $TempRoot $Name) $Name
$Single = Join-Path $TempRoot $Name
if (Test-Path -LiteralPath $Nested -PathType Container) {
    $Source = $Nested
} elseif (Test-Path -LiteralPath $Single -PathType Container) {
    $Source = $Single
} else {
    $Source = $TempRoot
}

# Try to stop the old executable if it is running, so overwrite does not fail on hotkeys.exe.
Get-Process -Name 'hotkeys' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 350

$BackupDir = $null
if (Test-Path -LiteralPath $ProjectDir) {
    $BackupDir = Join-Path $ProjectsRoot ("$Name.__old__" + [guid]::NewGuid().ToString('N'))
    Rename-Item -LiteralPath $ProjectDir -NewName (Split-Path -Leaf $BackupDir) -Force
}

try {
    New-Item -ItemType Directory -Path $ProjectDir -Force | Out-Null
    Copy-Item -Path (Join-Path $Source '*') -Destination $ProjectDir -Recurse -Force

    if ($BackupDir -and (Test-Path -LiteralPath $BackupDir)) {
        Remove-Item -LiteralPath $BackupDir -Recurse -Force -ErrorAction SilentlyContinue
    }
} catch {
    if ((-not (Test-Path -LiteralPath $ProjectDir)) -and $BackupDir -and (Test-Path -LiteralPath $BackupDir)) {
        Rename-Item -LiteralPath $BackupDir -NewName $Name -Force
    }
    throw
} finally {
    if (Test-Path -LiteralPath $TempRoot) {
        Remove-Item -LiteralPath $TempRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}

Write-Host "Installed py-controller." -ForegroundColor Green
Write-Host "Run:" -ForegroundColor Yellow
Write-Host "  cd `"$ProjectDir`""
Write-Host "  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_run_hotkeys_exe.ps1"
