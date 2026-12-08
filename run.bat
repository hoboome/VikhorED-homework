@echo off
setlocal
set "translator_python=python"
if exist "%~dp0.venv\Scripts\python.exe" set "translator_python=%~dp0.venv\Scripts\python.exe"
"%translator_python%" "%~dp0src\cli.py" %*
exit /b %errorlevel%
