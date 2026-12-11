@echo off
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python not found. Install Python 3.11+ from python.org and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
python -c "import PySide6,numpy,PIL,moderngl,pyclipper" 2>nul
if errorlevel 1 (
  call :install
  if errorlevel 1 exit /b 1
)
rem ffmpeg and MLT 7 (needed for export and video previews) both come with Kdenlive
if not exist "%LOCALAPPDATA%\Programs\Kdenlive\bin\libmlt-7.dll" if not exist "C:\Program Files\Kdenlive\bin\libmlt-7.dll" if not exist "C:\Program Files\Shotcut\libmlt-7.dll" if "%KIASECUT_MLT%"=="" call :mlt
rem a standalone ffmpeg on PATH as well (some PCs cannot use Kdenlive's copy)
where ffmpeg >nul 2>nul
if errorlevel 1 call :ffmpeg
rem development: an icon exported into icon\ (Lunacy) is copied to where the program reads it (tools\sync_icons.py)
if exist tools\sync_icons.py python tools\sync_icons.py
python -m kiasecut
pause
exit /b 0

:install
python -c "import sys; sys.exit(0 if (3,11) <= sys.version_info[:2] <= (3,13) else 1)" 2>nul
if errorlevel 1 (
  echo.
  echo Your Python version is not supported for the first-time install.
  echo Some packages ^(moderngl/glcontext, PySide6^) have no prebuilt files for it,
  echo so pip would try to compile them and fail.
  echo Please install Python 3.12 or 3.13 from python.org, then run this again.
  echo ^(If both are installed, run:  py -3.13 -m pip install PySide6 numpy Pillow moderngl pyclipper^)
  pause
  exit /b 1
)
python -m pip install PySide6 numpy Pillow moderngl pyclipper
exit /b 0

:mlt
echo ffmpeg and MLT not found ^(Kdenlive includes both^).
where winget >nul 2>nul
if errorlevel 1 (
  echo Please install Kdenlive from kdenlive.org, or set KIASECUT_MLT.
  exit /b 0
)
set /p ANS=Install Kdenlive now with winget? [Y/n] 
if /i "%ANS%"=="n" exit /b 0
winget install --id KDE.Kdenlive -e
exit /b 0

:ffmpeg
where winget >nul 2>nul
if errorlevel 1 (
  echo ffmpeg not on PATH. Install it from ffmpeg.org and add it to PATH.
  exit /b 0
)
echo ffmpeg not found on PATH.
set /p ANS=Install ffmpeg now with winget? [Y/n] 
if /i "%ANS%"=="n" exit /b 0
winget install --id Gyan.FFmpeg -e
echo ffmpeg installed. Close this window and run start_kiasecut.bat again so PATH is refreshed.
exit /b 0
