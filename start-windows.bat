@echo off
REM UGENTIX - Windows launcher (double-click). Needs Docker Desktop installed and running.
setlocal
cd /d "%~dp0"

where docker >nul 2>nul
if errorlevel 1 (
  echo Docker Desktop is not installed. Install it from https://www.docker.com/products/docker-desktop/ then run this file again.
  pause
  exit /b 1
)
docker info >nul 2>nul
if errorlevel 1 (
  echo Docker Desktop is installed but not running. Start Docker Desktop, wait for it to say "running", then run this file again.
  pause
  exit /b 1
)

if not exist .env (
  copy deploy.env.example .env >nul
  echo First run: created .env - opening it so you can fill in the values.
  echo You need: DB_PASSWORD and SECRET_KEY ^(any two long random strings^) and GEMINI_API_KEY ^(from https://aistudio.google.com/apikey^).
  notepad .env
  echo Save and close Notepad, then press any key to continue.
  pause
)

echo Building and starting UGENTIX (first build takes 10-15 minutes)...
docker compose up -d --build
if errorlevel 1 (
  echo Something failed. Scroll up for the error.
  pause
  exit /b 1
)
echo.
echo UGENTIX is starting. Give it a minute, then it lives at http://localhost
start "" http://localhost
pause
