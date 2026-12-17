@echo off
setlocal DisableDelayedExpansion
title Practice Dummy for Bloodborne PC Vulkan
if not exist "%~dp0files\build.py" goto zipped
if not exist "%~dp0files\python\python.exe" goto zipped
chcp 65001 >nul
echo.
"%~dp0files\python\python.exe" -X utf8 "%~dp0files\build.py" %1
set "RC=%ERRORLEVEL%"
echo.
if not defined PD_NOPAUSE pause
exit /b %RC%
:zipped
echo This is still inside the zip. Unpack the whole folder first, then run this file from there.
echo If you did unpack it, an antivirus may have removed files\python\python.exe.
echo.
if not defined PD_NOPAUSE pause
exit /b 1
