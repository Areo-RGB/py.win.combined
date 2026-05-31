@echo off
set "TARGET=%~1"
if "%TARGET%"=="" set "TARGET=%CD%"
if exist "%TARGET%" (
  cd /d "%TARGET%"
) else (
  echo Directory not found: %TARGET%
)
echo.
echo Project: %CD%
echo.
if exist ".venv\Scripts\activate.bat" (
  call ".venv\Scripts\activate.bat"
  echo Activated .venv
)
if exist "venv\Scripts\activate.bat" (
  call "venv\Scripts\activate.bat"
  echo Activated venv
)
echo Ready.
