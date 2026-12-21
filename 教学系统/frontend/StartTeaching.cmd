@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONHOME=
set PYTHONPATH=
set "SPPA_RUNTIME=%LOCALAPPDATA%\SPPA_Undergrad_Show_v3"
set "P=%SPPA_RUNTIME%\venv\Scripts\python.exe"
if not exist "%P%" (
    py -3.11 -m venv "%SPPA_RUNTIME%\venv"
    if errorlevel 1 goto fail
)
if not exist "%SPPA_RUNTIME%\deps.ok" (
    "%P%" -m pip install --disable-pip-version-check -r "backend\requirements-show.in"
    if errorlevel 1 goto fail
    echo OK>"%SPPA_RUNTIME%\deps.ok"
)
if not exist "dist\index.html" goto build
if /i "%~1"=="rebuild" goto build
goto launch
:build
call npm.cmd ci
if errorlevel 1 goto fail
call npm.cmd run build
if errorlevel 1 goto fail
:launch
"%P%" -X utf8 backend\show_teaching.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo STOP: check the error above. Required: Python 3.11, Node 22.12+ and free 5174 / 8000.
pause
exit /b 1
