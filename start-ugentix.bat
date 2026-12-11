@echo off
rem UGENTIX launcher. Double-click this file.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launcher.ps1"
if errorlevel 1 (
  echo.
  echo Something failed. The window stays open so you can read the message above.
  pause
)
