@echo off
setlocal
cd /d "%~dp0"
python herramientas\compilar.py %*
exit /b %errorlevel%
