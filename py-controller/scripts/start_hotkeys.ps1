$ErrorActionPreference = 'Stop'
$ProjectDir = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $ProjectDir
py -3 -m pip install -r .\requirements.txt
py -3 .\hotkeys.py
