@echo off
setlocal
call "%~dp0frontend\start.bat" %*
exit /b %errorlevel%
