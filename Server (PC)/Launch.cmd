@echo off
setlocal
cd /d "%~dp0" || goto failed
set "VENV=%LOCALAPPDATA%\HaptiCS\venv"
set "APP_PY=%VENV%\Scripts\python.exe"
if exist "%APP_PY%" goto check

echo Setting up HaptiCS for the first time. Please wait...
py -3 -c "import sys, tkinter; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 (
    py -3 -m venv "%VENV%" || goto failed
    goto check
)
python -c "import sys, tkinter; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 goto python_missing
python -m venv "%VENV%" || goto failed

:check
"%APP_PY%" -B -c "import tkinter" >nul 2>&1
if errorlevel 1 goto python_missing
"%APP_PY%" -B -c "import aiohttp, psutil" >nul 2>&1
if not errorlevel 1 goto launch
echo Downloading required files. Please stay connected to the internet...
"%APP_PY%" -m pip install --disable-pip-version-check -q -r requirements.txt || goto failed

:launch
echo Opening HaptiCS...
"%APP_PY%" -B app.py || goto failed
exit /b 0

:python_missing
echo HaptiCS needs Python 3.11 or newer with Tkinter.
echo Install Python from https://www.python.org/downloads/windows/ and run Launch.cmd again.
pause
exit /b 1

:failed
echo HaptiCS could not start. Check the message above and see USER_GUIDE.md.
pause
exit /b 1
