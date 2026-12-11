@echo off
REM UGENTIX portable - double-click to run. No Docker, no install.
setlocal
cd /d "%~dp0"

if not exist .env (
  echo GEMINI_API_KEY=> .env
  echo SECRET_KEY=change-this-to-a-long-random-string>> .env
  echo First run: opening .env - paste your Gemini key from https://aistudio.google.com/apikey after the = sign.
  echo ^(Without a key the agents run rule-based instead of AI.^) Save and close Notepad, then press a key.
  notepad .env
  pause
)

REM Close any old UGENTIX server still holding port 8000, so this run is the one that answers.
taskkill /F /IM ugentix-server.exe >nul 2>&1

set UGENTIX_ENV_FILE=%~dp0.env
set FRONTEND_DIST=%~dp0frontend
set PLAYWRIGHT_BROWSERS_PATH=%~dp0ms-playwright
set DATABASE_URL=sqlite:///%~dp0ugentix-data.db
set PORT=8000

echo Starting UGENTIX on http://localhost:8000 - keep this window open while you use it.

REM Open the browser only after the server answers (the exe needs a few seconds to boot).
start "" /min cmd /c "for /l %%i in (1,1,90) do (curl -s -o nul http://127.0.0.1:8000/api/health >nul 2>&1 && (start http://localhost:8000 & exit) & timeout /t 2 /nobreak >nul)"

"%~dp0ugentix-server.exe"
