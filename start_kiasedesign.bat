@echo off
rem Start KiaseDesign on Windows: the same set-up as KiaseCut's (start_kiasecut.bat: .venv, the packages), then KiaseDesign.
rem   start_kiasedesign.bat [file.kdesign ...]
set "KIASE_START=kiasedesign"
call "%~dp0start_kiasecut.bat" %*
