@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title UGENTIX
cd /d "%~dp0"

rem ============================================================
rem  UGENTIX launcher. Double-click this file.
rem  Every message is printed in English and Arabic.
rem  Safe to run again: finished steps are skipped.
rem ============================================================

set "APP=ugentix-backend"
if not exist "%APP%\requirements.txt" set "APP=."
set "VENV=%~dp0.venv"
set "PY=%VENV%\Scripts\python.exe"
set "LOG=%~dp0launcher-log.txt"
set "PYURL=https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"

echo ============================================================
echo  UGENTIX
echo  English and Arabic messages follow each step.
echo ============================================================
echo.

if not exist "%APP%\requirements.txt" goto :no_app

rem ---------- 1. Python 3.12 -------------------------------------
echo [1/6] Python 3.12
echo       Checking for Python 3.12 ... / التحقق من بايثون 3.12 ...
set "PYBASE="
py -3.12 -c "import sys" >nul 2>&1 && set "PYBASE=py -3.12"
if not defined PYBASE (
  for /f "delims=" %%v in ('python -c "import sys;print(1 if sys.version_info[:2]==(3,12) else 0)" 2^>nul') do if "%%v"=="1" set "PYBASE=python"
)
if defined PYBASE goto :have_python
echo       Python 3.12 is missing. Installing it ... / بايثون غير موجود، جاري التثبيت ...
where winget >nul 2>&1 && (
  echo       winget install Python.Python.3.12
  winget install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements --silent
)
py -3.12 -c "import sys" >nul 2>&1 && set "PYBASE=py -3.12"
if defined PYBASE goto :have_python
echo       winget did not work. Downloading the official installer ... / تنزيل المثبّت الرسمي ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -UseBasicParsing '%PYURL%' -OutFile '%TEMP%\python-3.12-amd64.exe' } catch { exit 1 }"
if errorlevel 1 goto :fail_python
"%TEMP%\python-3.12-amd64.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1
py -3.12 -c "import sys" >nul 2>&1 && set "PYBASE=py -3.12"
if not defined PYBASE (
  for /f "delims=" %%v in ('python -c "import sys;print(1 if sys.version_info[:2]==(3,12) else 0)" 2^>nul') do if "%%v"=="1" set "PYBASE=python"
)
if not defined PYBASE goto :fail_python
:have_python
echo       OK / تم

rem ---------- 2. virtual environment ------------------------------
echo [2/6] Virtual environment / بيئة بايثون معزولة
if exist "%PY%" goto :have_venv
%PYBASE% -m venv "%VENV%" || goto :fail_venv
:have_venv
if not exist "%PY%" goto :fail_venv
echo       OK / تم

rem ---------- 3. dependencies -------------------------------------
echo [3/6] Dependencies / الحزم
if exist "%VENV%\.deps-ok" goto :have_deps
"%PY%" -m pip install --upgrade pip >>"%LOG%" 2>&1
"%PY%" -m pip install -r "%APP%\requirements.txt" || goto :fail_deps
echo ok> "%VENV%\.deps-ok"
:have_deps
echo       OK / تم

rem ---------- 4. Chromium -----------------------------------------
echo [4/6] Chromium browser / متصفح كروميوم
if exist "%VENV%\.chromium-ok" goto :have_chromium
"%PY%" -m playwright install chromium || goto :fail_chromium
echo ok> "%VENV%\.chromium-ok"
:have_chromium
echo       OK / تم

rem ---------- 5. .env ---------------------------------------------
echo [5/6] Keys / المفاتيح
if exist "%APP%\.env" goto :have_env
if exist "%APP%\.env.example" (
  copy /y "%APP%\.env.example" "%APP%\.env" >nul
  echo.
  echo   A settings file was created / تم إنشاء ملف الإعدادات:
  echo   %APP%\.env
  echo   Paste your keys in it, save, then run this launcher again.
  echo   الصقي المفاتيح في الملف واحفظيه، ثم شغّلي هذا الملف مرة أخرى.
  echo   TAVILY_API_KEY, GROQ_API_KEY, GEMINI_API_KEY, SECRET_KEY
  echo.
  pause
  exit /b 0
) else (
  echo       No .env.example found next to the app / لا يوجد ملف مثال للإعدادات
)
:have_env
echo       OK / تم

rem ---------- 6. start --------------------------------------------
echo [6/6] Starting UGENTIX / تشغيل التطبيق
set "PORT="
for /f "delims=" %%p in ('"%PY%" -c "import socket;s=socket.socket();s.bind(('127.0.0.1',0));print(s.getsockname()[1]);s.close()"') do set "PORT=%%p"
if not defined PORT goto :fail_start
echo       Port / المنفذ: %PORT%
start "UGENTIX server" /min cmd /c "cd /d "%~dp0%APP%" && "..\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port %PORT% >> "%~dp0server-log.txt" 2>&1"
"%PY%" -c "import time,urllib.request,sys;p='http://127.0.0.1:%PORT%/api/health';\nfor _ in range(60):\n try:\n  urllib.request.urlopen(p,timeout=2);print('up');break\n except Exception: time.sleep(1)\nelse: sys.exit(1)"
if errorlevel 1 goto :fail_start
start "" "http://127.0.0.1:%PORT%/"
echo.
echo   UGENTIX is running / التطبيق يعمل: http://127.0.0.1:%PORT%/
echo   Close the "UGENTIX server" window to stop it. / أغلقي نافذة الخادم للإيقاف.
echo.
pause
exit /b 0

:no_app
echo   requirements.txt was not found next to this file.
echo   Put this launcher inside the UGENTIX folder (next to ugentix-backend) and run it again.
echo   ضعي هذا الملف داخل مجلد UGENTIX بجوار مجلد ugentix-backend ثم شغّليه.
goto :fail

:fail_python
echo   STEP FAILED: Python 3.12 / فشل: تثبيت بايثون 3.12
echo   Send me this line: "python step failed" and the contents of launcher-log.txt
echo   أرسلي لي: "فشل تثبيت بايثون" ومحتوى ملف launcher-log.txt
goto :fail

:fail_venv
echo   STEP FAILED: virtual environment / فشل: إنشاء البيئة المعزولة
echo   Send me this line: "venv step failed"
echo   أرسلي لي: "فشل إنشاء البيئة"
goto :fail

:fail_deps
echo   STEP FAILED: pip install / فشل: تثبيت الحزم
echo   Send me the last lines of launcher-log.txt
echo   أرسلي لي آخر أسطر ملف launcher-log.txt
goto :fail

:fail_chromium
echo   STEP FAILED: playwright install chromium / فشل: تثبيت المتصفح
echo   Send me the last lines of launcher-log.txt
echo   أرسلي لي آخر أسطر ملف launcher-log.txt
goto :fail

:fail_start
echo   STEP FAILED: the server did not answer / فشل: الخادم لم يستجب
echo   Send me the last lines of server-log.txt
echo   أرسلي لي آخر أسطر ملف server-log.txt
goto :fail

:fail
echo.
echo   Nothing else was changed. The window stays open so you can read this.
echo   لم يتغيّر شيء آخر. النافذة باقية حتى تقرئي الرسالة.
pause
exit /b 1
