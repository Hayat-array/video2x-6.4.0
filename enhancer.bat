@echo off
setlocal EnableExtensions EnableDelayedExpansion
rem ============================================================================
rem Fast Video Enhancer (FFmpeg single-pass edition)
rem Routine enhancement is deliberately done with fast spatial filters, not AI.
rem AI super-resolution processes every frame and is normally the largest cost.
rem ============================================================================

set "APPDIR=%~dp0"
set "FFMPEG=%APPDIR%ffmpeg.exe"
set "FFPROBE=%APPDIR%ffprobe.exe"
if not exist "%FFMPEG%" set "FFMPEG=C:\Program Files\Video2X Qt6\ffmpeg.exe"
if not exist "%FFPROBE%" set "FFPROBE=C:\Program Files\Video2X Qt6\ffprobe.exe"
if not exist "%FFMPEG%" for /f "delims=" %%I in ('where ffmpeg.exe 2^>nul') do if not defined FFMPEG set "FFMPEG=%%I"
if not exist "%FFPROBE%" for /f "delims=" %%I in ('where ffprobe.exe 2^>nul') do if not defined FFPROBE set "FFPROBE=%%I"
rem Winget's portable FFmpeg package is intentionally kept out of PATH. Find it
rem here so a normal Winget install works without copying 100+ MB of binaries.
if not exist "%FFMPEG%" for /f "usebackq delims=" %%I in (`powershell -NoProfile -Command "Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages') -Recurse -Filter ffmpeg.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName"`) do set "FFMPEG=%%I"
if not exist "%FFPROBE%" for /f "usebackq delims=" %%I in (`powershell -NoProfile -Command "Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages') -Recurse -Filter ffprobe.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName"`) do set "FFPROBE=%%I"

if not exist "%FFMPEG%" (
  echo ERROR: ffmpeg.exe was not found.
  echo Put ffmpeg.exe and ffprobe.exe beside this file, install FFmpeg on PATH,
  echo or install the Video2X Qt package that includes them.
  pause
  exit /b 1
)
if not exist "%FFPROBE%" (
  echo ERROR: ffprobe.exe was not found. It is required to avoid needless processing.
  pause
  exit /b 1
)

if not "%~1"=="" (
  set "INPUT=%~f1"
) else (
  rem Native file picker avoids a manual path and has no persistent background process.
  for /f "usebackq delims=" %%I in (`powershell -NoProfile -ExecutionPolicy Bypass -Command "Add-Type -AssemblyName System.Windows.Forms; $d=New-Object System.Windows.Forms.OpenFileDialog; $d.Filter='Video files|*.mp4;*.mkv;*.mov;*.avi;*.webm;*.m4v;*.ts|All files|*.*'; $d.Multiselect=$false; if($d.ShowDialog() -eq 'OK'){[Console]::Write($d.FileName)}"`) do set "INPUT=%%I"
)
if not defined INPUT exit /b 0
if not exist "%INPUT%" (
  echo ERROR: Input file not found: "%INPUT%"
  pause
  exit /b 1
)

set "OUTPUT=%~dpn1_enhanced%~x1"
if "%~1"=="" for %%I in ("%INPUT%") do set "OUTPUT=%%~dpnI_enhanced%%~xI"
if /i "%INPUT%"=="%OUTPUT%" (
  echo ERROR: Refusing to overwrite the source file.
  pause
  exit /b 1
)
for %%I in ("%OUTPUT%") do set "OUTEXT=%%~xI"
set "MOVFLAGS="
if /i "%OUTEXT%"==".mp4" set "MOVFLAGS=-movflags +faststart"
if /i "%OUTEXT%"==".m4v" set "MOVFLAGS=-movflags +faststart"
if /i "%OUTEXT%"==".mov" set "MOVFLAGS=-movflags +faststart"
if exist "%OUTPUT%" (
  echo ERROR: Output already exists: "%OUTPUT%"
  echo Rename or move it, then run again. The source will never be overwritten.
  pause
  exit /b 1
)

echo.
echo ========================= Video analysis ================================
for /f "tokens=1,2 delims=x" %%A in ('"%FFPROBE%" -v error -select_streams v:0 -show_entries stream^=width,height -of csv^=p^=0 "%INPUT%"') do (
  set "W=%%A"
  set "H=%%B"
)
for /f "delims=" %%A in ('"%FFPROBE%" -v error -select_streams v:0 -show_entries stream^=r_frame_rate -of default^=noprint_wrappers^=1:nokey^=1 "%INPUT%"') do set "FPS=%%A"
for /f "delims=" %%A in ('"%FFPROBE%" -v error -select_streams v:0 -show_entries stream^=codec_name -of default^=noprint_wrappers^=1:nokey^=1 "%INPUT%"') do set "VCODEC=%%A"
for /f "delims=" %%A in ('"%FFPROBE%" -v error -show_entries format^=duration,bit_rate -of default^=noprint_wrappers^=1:nokey^=1 "%INPUT%"') do if not defined DURATION (set "DURATION=%%A") else set "BITRATE=%%A"
for /f "delims=" %%A in ('"%FFPROBE%" -v error -select_streams a:0 -show_entries stream^=codec_name -of default^=noprint_wrappers^=1:nokey^=1 "%INPUT%"') do set "ACODEC=%%A"
if not defined W (
  echo ERROR: No readable video stream was found.
  pause
  exit /b 1
)
if not defined ACODEC set "ACODEC=none"
echo Input:    %INPUT%
echo Video:    !W!x!H!, !FPS! fps, !VCODEC!
echo Duration: !DURATION! seconds   Bitrate: !BITRATE! bps   Audio: !ACODEC!
echo CPU:      %NUMBER_OF_PROCESSORS% logical processors

set "MODE=BALANCED"
echo.
set /p "MODECHOICE=Mode [F]ast, [B]alanced (default), [Q]uality: "
if /i "!MODECHOICE!"=="F" set "MODE=FAST"
if /i "!MODECHOICE!"=="Q" set "MODE=QUALITY"

rem Checking FFmpeg's compiled encoders is more reliable than guessing from GPU names.
set "ENCODER=libx264"
set "ENCODER_ARGS=-preset veryfast -crf 20"
set "GPU=CPU"
"%FFMPEG%" -hide_banner -encoders 2>nul | findstr /i /c:" h264_nvenc" >nul && (
  set "ENCODER=h264_nvenc"
  set "ENCODER_ARGS=-preset p4 -tune hq -rc vbr -cq 21 -b:v 0"
  set "GPU=NVIDIA NVENC"
)
if /i "!ENCODER!"=="libx264" "%FFMPEG%" -hide_banner -encoders 2>nul | findstr /i /c:" h264_amf" >nul && (
  set "ENCODER=h264_amf"
  set "ENCODER_ARGS=-quality speed -rc cqp -qp_i 21 -qp_p 23"
  set "GPU=AMD AMF"
)
if /i "!ENCODER!"=="libx264" "%FFMPEG%" -hide_banner -encoders 2>nul | findstr /i /c:" h264_qsv" >nul && (
  set "ENCODER=h264_qsv"
  set "ENCODER_ARGS=-preset medium -global_quality 21"
  set "GPU=Intel Quick Sync"
)
echo Encoder:  !GPU! ^(!ENCODER!^)

set /a LONG=!W!
if !H! GTR !W! set /a LONG=!H!
set "SCALE="
set "TARGET=0"
if /i "!MODE!"=="FAST" (
  if !LONG! LSS 1080 set "TARGET=1280"
  set "DENOISE=hqdn3d=0.7:0.7:2:2"
  set "SHARP=unsharp=5:5:0.25:5:5:0.0"
)
if /i "!MODE!"=="BALANCED" (
  if !LONG! LEQ 854 set "TARGET=1280"
  if !LONG! GTR 854 if !LONG! LSS 1080 set "TARGET=1920"
  set "DENOISE=hqdn3d=1.1:1.1:3:3"
  set "SHARP=unsharp=5:5:0.35:5:5:0.0"
)
if /i "!MODE!"=="QUALITY" (
  if !LONG! LEQ 854 set "TARGET=1280"
  if !LONG! GTR 854 if !LONG! LSS 1080 set "TARGET=1920"
  set "DENOISE=hqdn3d=1.4:1.4:4:4"
  set "SHARP=unsharp=5:5:0.45:5:5:0.0"
  if /i "!ENCODER!"=="libx264" set "ENCODER_ARGS=-preset fast -crf 18"
)
if not "!TARGET!"=="0" (
  rem -2 preserves aspect ratio and guarantees encoder-safe even dimensions.
  if !W! GEQ !H! (set "SCALE=scale=!TARGET!:-2:flags=lanczos,") else set "SCALE=scale=-2:!TARGET!:flags=lanczos,"
  echo Strategy: !MODE! - upscale once to a maximum edge of !TARGET! px.
) else (
  rem 1080p+ avoids artificial enlargement; mild cleanup is materially faster than AI SR.
  echo Strategy: !MODE! - retain native resolution; apply mild cleanup only.
)
set "FILTER=!SCALE!!DENOISE!,!SHARP!,format=yuv420p"
set "AUDIO_ARGS=-c:a copy"

echo.
echo ====================== Single-pass enhancement ==========================
echo Output: %OUTPUT%
echo Progress below reports encoded frames, processing FPS, elapsed media time and speed.
echo ETA is estimated by FFmpeg's speed indicator; variable-frame-rate files may vary.
echo.
set "START=%TIME%"
call :ENCODE
set "RESULT=!ERRORLEVEL!"
if not "!RESULT!"=="0" if /i not "!ENCODER!"=="libx264" (
  echo.
  echo Hardware encoding failed. Retrying once with reliable CPU x264; no intermediate file is used.
  if exist "%OUTPUT%" del /q "%OUTPUT%" >nul 2>&1
  set "ENCODER=libx264"
  set "ENCODER_ARGS=-preset veryfast -crf 20"
  call :ENCODE
  set "RESULT=!ERRORLEVEL!"
)
if not "!RESULT!"=="0" (
  rem Some source audio codecs cannot be muxed into every extension (notably MP4).
  rem Re-encode audio only as a final compatibility fallback; the video is never run twice on success.
  echo.
  echo Stream-copying audio was not compatible with this container. Retrying once with AAC audio.
  if exist "%OUTPUT%" del /q "%OUTPUT%" >nul 2>&1
  set "AUDIO_ARGS=-c:a aac -b:a 192k"
  call :ENCODE
  set "RESULT=!ERRORLEVEL!"
)
set "END=%TIME%"
if not "!RESULT!"=="0" (
  echo ERROR: Enhancement failed. The source file is unchanged.
  if exist "%OUTPUT%" del /q "%OUTPUT%" >nul 2>&1
  pause
  exit /b !RESULT!
)

for /f "delims=" %%T in ('powershell -NoProfile -Command "$s=[TimeSpan]::Parse('%START%');$e=[TimeSpan]::Parse('%END%');if($e -lt $s){$e=$e.AddDays(1)};'{0:hh\:mm\:ss}' -f ($e-$s)"') do set "TOTAL=%%T"
echo.
echo Complete: %OUTPUT%
echo Total processing time: !TOTAL!
echo FPS and aspect ratio were preserved. Audio was copied unless container compatibility required AAC.
pause
exit /b 0

:ENCODE
rem One decode/filter/encode pass. -map_metadata retains title/date metadata; -c:a copy avoids audio work.
"%FFMPEG%" -hide_banner -y -stats -stats_period 0.5 -threads 0 -filter_threads %NUMBER_OF_PROCESSORS% -i "%INPUT%" -map 0:v:0 -map 0:a? -map_metadata 0 -vf "!FILTER!" -c:v !ENCODER! !ENCODER_ARGS! !AUDIO_ARGS! !MOVFLAGS! "%OUTPUT%"
exit /b !ERRORLEVEL!
