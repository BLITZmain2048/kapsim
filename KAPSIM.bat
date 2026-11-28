@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0python"
set "PYTHONDONTWRITEBYTECODE=1"
rem # --- mejora/identidad ---
set "KAPSIM_PYTHON=.venv\Scripts\python.exe"
if not exist "%KAPSIM_PYTHON%" if exist ".git" if not exist ".git\" (
  set "KAPSIM_PYTHON=..\..\kapsim\.venv\Scripts\python.exe"
)
if not exist "%KAPSIM_PYTHON%" (
  echo Falta el entorno Python. Consulte docs\INSTALACION.md.
  pause
  exit /b 1
)
if exist "build\kapsim_core.dll" set "KAPSIM_DLL=%~dp0build\kapsim_core.dll"
"%KAPSIM_PYTHON%" -B -m kapsim.cli gui %*
exit /b %errorlevel%
rem # --- mejora/identidad ---
