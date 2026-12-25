@echo off
setlocal
cd /d "%~dp0"
if not exist "wheels" (
  echo Please use the full release archive including wheels.
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" exit /b 1
".venv\Scripts\python.exe" -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8, 'Requires 64-bit Python 3.12'"
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m pip install --no-index --find-links wheels -r requirements.txt
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -X utf8 -B run.py check
exit /b %errorlevel%
