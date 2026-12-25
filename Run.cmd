@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  call Setup.cmd
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -X utf8 -B run.py %*
if errorlevel 1 goto fail
if "%~1"=="" pause
exit /b 0
:fail
echo Run failed. See README.md. Requires 64-bit CPython 3.12.
pause
exit /b 1
