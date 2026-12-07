@echo off
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python not found. Install Python 3.11+ from python.org and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
python -c "import PySide6,numpy,PIL,moderngl" 2>nul
if errorlevel 1 (
  call :install
  if errorlevel 1 exit /b 1
)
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
  echo ^(If both are installed, run:  py -3.13 -m pip install PySide6 numpy Pillow moderngl^)
  pause
  exit /b 1
)
python -m pip install PySide6 numpy Pillow moderngl
exit /b 0
