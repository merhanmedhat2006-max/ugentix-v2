@echo off
REM UGENTIX - stop the app.
cd /d "%~dp0"
docker compose down
echo UGENTIX stopped. Your data (accounts, reports) is kept for the next start.
pause
