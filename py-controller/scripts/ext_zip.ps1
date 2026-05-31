$ErrorActionPreference = 'Stop'

# This script often runs from inside the project it is about to replace.
# Windows keeps the current working directory open, so deleting that project can fail.
# First hop to a temporary copy, then do the actual replacement from %TEMP%.
if ($env:PY_CONTROLLER_EXT_ZIP_CHILD -ne '1') {
    $LauncherRoot = Join-Path $env:TEMP ('ext_zip_launcher_' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $LauncherRoot -Force | Out-Null

    $TempScript = Join-Path $LauncherRoot 'ext_zip.ps1'
    Copy-Item -LiteralPath $PSCommandPath -Destination $TempScript -Force

    Write-Host "Relaunching updater from temp so the project folder can be replaced..." -ForegroundColor Cyan
    Write-Host "Temp runner: $TempScript" -ForegroundColor DarkGray

    $psi = [System.Diagnostics.ProcessStartInfo]::new()
    $psi.FileName = 'powershell.exe'
    $psi.Arguments = '-NoExit -NoProfile -ExecutionPolicy Bypass -File "' + $TempScript + '"'
    $psi.WorkingDirectory = $env:TEMP
    $psi.UseShellExecute = $false
    $psi.EnvironmentVariables['PY_CONTROLLER_EXT_ZIP_CHILD'] = '1'
    [System.Diagnostics.Process]::Start($psi) | Out-Null
    exit 0
}

Set-Location -LiteralPath $env:TEMP

$Downloads = Join-Path $env:USERPROFILE 'Downloads'
$ProjectsRoot = Join-Path $env:USERPROFILE 'Documents\.projects'
$TempRoot = Join-Path $env:TEMP ('ext_zip_' + [guid]::NewGuid().ToString('N'))

function Get-BaseZipName([string]$BaseName) {
    return ($BaseName -replace ' \(\d+\)$', '')
}

function Get-ZipNumber([string]$BaseName) {
    if ($BaseName -match ' \((\d+)\)$') { return [int]$Matches[1] }
    return 0
}

function Get-TopLevelEntries([string]$Path) {
    @(Get-ChildItem -LiteralPath $Path -Force -ErrorAction SilentlyContinue)
}

# Pick the most recently touched zip family, then use the highest-numbered copy in that family.
# Example: if py-controller.zip, py-controller (1).zip and py-controller (3).zip exist, use (3).
$latestAnyZip = Get-ChildItem -LiteralPath $Downloads -Filter '*.zip' -File |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1

if (-not $latestAnyZip) {
    throw "No .zip files found in $Downloads"
}

$Name = Get-BaseZipName $latestAnyZip.BaseName
$zip = Get-ChildItem -LiteralPath $Downloads -Filter "$Name*.zip" -File |
    Where-Object { (Get-BaseZipName $_.BaseName) -eq $Name } |
    ForEach-Object {
        [pscustomobject]@{
            File = $_
            Number = Get-ZipNumber $_.BaseName
            LastWriteTime = $_.LastWriteTime
        }
    } |
    Sort-Object `
        @{ Expression = { $_.Number }; Descending = $true }, `
        @{ Expression = { $_.LastWriteTime }; Descending = $true } |
    Select-Object -First 1

if (-not $zip) {
    throw "No matching .zip files found for $Name in $Downloads"
}

$ZipFile = $zip.File
$ProjectDir = Join-Path $ProjectsRoot $Name

Write-Host "Selected zip: $($ZipFile.FullName)" -ForegroundColor Cyan
Write-Host "Project:      $ProjectDir" -ForegroundColor Cyan

if (Test-Path -LiteralPath $TempRoot) { Remove-Item -LiteralPath $TempRoot -Recurse -Force }
New-Item -ItemType Directory -Path $TempRoot -Force | Out-Null
Expand-Archive -LiteralPath $ZipFile.FullName -DestinationPath $TempRoot -Force

$NestedSource = Join-Path (Join-Path $TempRoot $Name) $Name
$SingleSource = Join-Path $TempRoot $Name
if (Test-Path -LiteralPath $NestedSource -PathType Container) {
    $Source = $NestedSource
} elseif (Test-Path -LiteralPath $SingleSource -PathType Container) {
    $Source = $SingleSource
} else {
    $entries = Get-TopLevelEntries $TempRoot
    if ($entries.Count -eq 1 -and $entries[0].PSIsContainer) {
        $Source = $entries[0].FullName
    } else {
        $Source = $TempRoot
    }
}

# Stop likely running exe names before overwriting the destination.
$processNames = @($Name, 'hotkeys') | Where-Object { $_ } | Select-Object -Unique
foreach ($processName in $processNames) {
    Get-Process -Name $processName -ErrorAction SilentlyContinue |
        Stop-Process -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Milliseconds 350

# If Explorer/terminal still keeps a handle somewhere, renaming usually gives a clearer failure
# and avoids half-deleting the live project.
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

Write-Host "Extracted selected zip to: $ProjectDir" -ForegroundColor Green
Write-Host "You can close this updater window." -ForegroundColor Yellow
