@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 智慧人事系统 - http://localhost:3000
node server.js
pause
