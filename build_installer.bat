@echo off
rem Build the Windows installer: out\KiaseCut-Setup-<version>.exe
rem   needs: Python 3.11-3.13, Kdenlive (its MLT and ffmpeg get built in), Inno Setup 6
rem   build_installer.bat [--skip-build]     (--skip-build reuses the app-build-exec folder as it is)
setlocal
set ASK_PAUSE=1
if defined KIASECUT_NOPAUSE set ASK_PAUSE=
cd /d "%~dp0"
set ISCC=
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe") do if exist %%P set ISCC=%%~P
if not defined ISCC (
  where iscc >nul 2>nul && set ISCC=iscc
)
if not defined ISCC (
  echo Inno Setup 6 not found. Install it:  winget install --id JRSoftware.InnoSetup -e
  if defined ASK_PAUSE pause
  exit /b 1
)
for /f "tokens=2 delims==" %%V in ('findstr /b /c:"version = " pyproject.toml') do set VER=%%~V
set VER=%VER: =%
set VER=%VER:"=%
if not defined VER (
  echo Could not read the version from pyproject.toml.
  if defined ASK_PAUSE pause
  exit /b 1
)
set KIASECUT_NOPAUSE=1
if /i not "%~1"=="--skip-build" (
  call build_exec.bat --bundle-mlt
  if errorlevel 1 goto :fail
)
if not exist app-build-exec\kiasecut\kiasecut.exe goto :fail
if not exist .cache\app-icon.ico goto :fail
"%ISCC%" /DAppVersion=%VER% packaging\windows\kiasecut.iss || goto :fail
echo Built: %CD%\out\KiaseCut-Setup-%VER%.exe
if defined ASK_PAUSE pause
exit /b 0

:fail
echo Installer build failed (see above).
if defined ASK_PAUSE pause
exit /b 1
