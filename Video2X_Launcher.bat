@echo off
setlocal enabledelayedexpansion

if "%~1"=="" (
    echo Launching Video2X GUI Application...
    start "" "C:\Program Files\Video2X Qt6\video2x-qt6.exe"
    exit /b
)

set "INPUT=%~1"
set "OUTPUT=%~dpn1_enhanced.mp4"

echo =======================================================
echo          Video2X Fast GPU Video Enhancer
echo =======================================================
echo.
echo Input Video : %INPUT%
echo Output Video: %OUTPUT%
echo.
echo Enhancing video at high speed...
echo.

"C:\Program Files\Video2X Qt6\video2x.exe" -i "%INPUT%" -o "%OUTPUT%" -p libplacebo --libplacebo-shader anime4k-v4-c -w 1200 -h 1680 -c libx264 -e preset=faster -e crf=20

echo.
echo =======================================================
echo  Enhancement Complete! 
echo  Saved to: %OUTPUT%
echo =======================================================
echo.
pause
