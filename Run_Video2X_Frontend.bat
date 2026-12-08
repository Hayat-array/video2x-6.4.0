@echo off
setlocal
title Video2X Studio Web Frontend
cd /d "%~dp0"

echo ========================================================
echo          Video2X Studio Modern Web Frontend
echo ========================================================
echo.
echo Starting local web server on http://127.0.0.1:7860...
echo Opening application in your browser...
echo.

python web_ui\server.py

pause
