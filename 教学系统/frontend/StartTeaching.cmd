@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONHOME=
set PYTHONPATH=
set "SPPA_RUNTIME=%LOCALAPPDATA%\SPPA_Undergrad_Show_v3"
set "P=%SPPA_RUNTIME%\venv\Scripts\python.exe"
if exist "%P%" goto demo_env

rem Reuse a compatible project interpreter without installing anything into it.
set "PROJECT_PY=%~dp0backend\.venv\Scripts\python.exe"
if not exist "%PROJECT_PY%" goto create_env
"%PROJECT_PY%" -B -c "import sys, django, rest_framework, rest_framework_simplejwt, corsheaders, dotenv, tzdata; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 goto create_env
"%PROJECT_PY%" -B -m pip install --dry-run --no-index --disable-pip-version-check --no-input --quiet -r "backend\requirements-show.in" >nul 2>&1
if errorlevel 1 goto create_env
set "P=%PROJECT_PY%"
echo Using the project Python environment for the standalone SQLite demo.
goto frontend

:create_env
py -3.11 -m venv "%SPPA_RUNTIME%\venv"
if errorlevel 1 goto fail
goto install_deps
:demo_env
if exist "%SPPA_RUNTIME%\deps.ok" goto frontend
:install_deps
"%P%" -m pip install --disable-pip-version-check -r "backend\requirements-show.in"
if errorlevel 1 goto fail
echo OK>"%SPPA_RUNTIME%\deps.ok"

:frontend
if not exist "dist\index.html" goto build
if /i "%~1"=="rebuild" goto build
goto launch
:build
call npm.cmd ci
if errorlevel 1 goto fail
call npm.cmd run build
if errorlevel 1 goto fail
:launch
set "SHOW_FLAG="
if /i "%~1"=="--test" set "SHOW_FLAG=--test"
"%P%" -X utf8 backend\show_teaching.py %SHOW_FLAG%
if errorlevel 1 goto fail
exit /b 0
:fail
echo STOP: check the error above. Use a compatible backend\.venv or py -3.11, Node 22.12+ for builds, and free ports 5174 / 8000.
pause
exit /b 1
