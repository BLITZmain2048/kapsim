@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0python"
set "PYTHONDONTWRITEBYTECODE=1"
if not exist ".venv\Scripts\python.exe" (
  echo Falta el entorno local. Consulte docs\INSTALACION.md.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -B -m kapsim.cli gui %*
