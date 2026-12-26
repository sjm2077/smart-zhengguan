@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONNOUSERSITE=1
set PYTHONPATH=
set PYTHONHOME=
".\runtime\python.exe" -B -s -X utf8 launch.py
pause
