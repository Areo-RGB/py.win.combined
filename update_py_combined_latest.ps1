$ErrorActionPreference = 'Stop'

$ProjectDir = 'C:\Users\paul\Documents\.projects\py-combined_a'
$RepoUrl = 'https://github.com/Areo-RGB/py.win.combined.git'
$LatestBranch = 'py-controller-tab-gitignore-7z'

Write-Host "Updating py-combined app in: $ProjectDir" -ForegroundColor Cyan

# Stop things that commonly lock hotkeys.exe / app files.
Get-Process hotkeys -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -like '*py-combined_a*' -or $_.CommandLine -like '*py-controller*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

if (-not (Test-Path -LiteralPath $ProjectDir)) {
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $ProjectDir) | Out-Null
  git clone $RepoUrl $ProjectDir
}

Push-Location $ProjectDir
try {
  git fetch origin --prune

  # Switch to the branch containing the latest UI/backend changes.
  if (git show-ref --verify --quiet "refs/heads/$LatestBranch") {
    git switch $LatestBranch
  } else {
    git switch --track "origin/$LatestBranch"
  }
  git pull --ff-only origin $LatestBranch

  # Hotfix for an earlier generated helper name: use the actual helper present in py_controller_integration.py.
  $ProjectsFile = Join-Path $ProjectDir 'app\projects_integration.py'
  if (Test-Path -LiteralPath $ProjectsFile) {
    $content = Get-Content -LiteralPath $ProjectsFile -Raw
    $content = $content.Replace('base._expand_7zip_exclude_patterns(source) if ignore_gitignore else ["-xr!.git", "-xr!.git\\*"]', '[f"-xr!{pattern}" for pattern in base._make_7zip_filter_patterns(source)] if ignore_gitignore else ["-xr!.git", "-xr!.git\\*"]')
    Set-Content -LiteralPath $ProjectsFile -Value $content -Encoding UTF8
  }

  if (Test-Path '.\.venv\Scripts\python.exe') { $Python = '.\.venv\Scripts\python.exe' } else { $Python = 'python' }
  & $Python -m py_compile '.\app\main.py' '.\app\py_controller_integration.py' '.\app\projects_integration.py'
  if ($LASTEXITCODE -ne 0) { throw 'Python compile check failed.' }

  Write-Host ''
  Write-Host 'Updated. Start it with:' -ForegroundColor Green
  Write-Host '  powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1' -ForegroundColor Yellow
  Write-Host ''
  Write-Host 'Important: you are now on branch py-controller-tab-gitignore-7z, which contains the latest app UI changes.' -ForegroundColor Cyan
} finally {
  Pop-Location
}
