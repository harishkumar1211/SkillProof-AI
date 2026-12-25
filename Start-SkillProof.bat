@echo off
setlocal
cd /d "%~dp0"
title SkillProof AI - Local Workspace
echo SkillProof AI
echo Keep this window open while using the app.
if exist ".venv\Scripts\python.exe" goto dependencies
py -3 -c "import sys;sys.exit(sys.version_info[:2] < (3,11))" >nul 2>&1
if not errorlevel 1 (
    py -3 -m venv .venv
    if errorlevel 1 goto problem
    goto dependencies
)
python -c "import sys;sys.exit(sys.version_info[:2] < (3,11))" >nul 2>&1
if errorlevel 1 (
    echo Install Python 3.12 from https://www.python.org/downloads/ and enable Add Python to PATH.
    echo Then double-click Start-SkillProof.bat again.
    pause
    exit /b 1
)
python -m venv .venv
if errorlevel 1 goto problem
:dependencies
".venv\Scripts\python.exe" -c "import flask, sqlalchemy, waitress, google.auth" >nul 2>&1
if not errorlevel 1 goto run
echo First start needs internet to install the Python packages.
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto problem
:run
".venv\Scripts\python.exe" app.py --open
if errorlevel 1 goto problem
exit /b 0
:problem
echo Startup failed. Check the error above and the Troubleshooting section of README.md.
pause
exit /b 1
