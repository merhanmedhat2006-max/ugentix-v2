# UGENTIX على ويندوز / UGENTIX on Windows

**بالعربي:** دوسي مرتين على `start-ugentix.bat`. الملف بيعمل كل حاجة لوحده: بيتأكد من بايثون 3.12
وبيسطّبه لو ناقص، بيعمل بيئة معزولة، بيسطّب الحزم والمتصفح، بيعمل ملف `.env` أول مرة، بيشغّل التطبيق
على بورت فاضي، وبيفتح المتصفح. أول مرة بيوقف بعد إنشاء `.env` علشان تلصقي المفاتيح؛ بعد كده كل مرة
بيشغّل التطبيق على طول. لو أي خطوة فشلت، النافذة بتفضل مفتوحة ومكتوب فيها الخطوة اللي فشلت بالإنجليزي
والعربي، واسم الملف اللي تبعتيلي محتواه.

**English:** double-click `start-ugentix.bat`. It checks for Python 3.12 and installs it if missing,
creates a virtual environment, installs the dependencies and the browser, creates `.env` on the first
run, starts the app on a free port and opens the browser. The first run stops after creating `.env` so
you can paste your keys; every later run goes straight to the app. If a step fails the window stays
open, names the failing step in English and Arabic, and says which log file to send.

## المفاتيح / Keys
Put these in `.env` next to `ugentix-backend` (the launcher copies `.env.example` there):
`TAVILY_API_KEY`, `GROQ_API_KEY`, `GEMINI_API_KEY`, `SECRET_KEY`. The app runs without them; market
research needs Tavily, and the report says when a key is missing instead of inventing an answer.

## ماذا يفعل الملف بالتفصيل / What it does, step by step
1. Python 3.12: `py -3.12`, else `python` if it is 3.12, else `winget install Python.Python.3.12`,
   else the official installer `python-3.12.10-amd64.exe` with `/quiet InstallAllUsers=0 PrependPath=1`.
2. `.venv` in the same folder, created once.
3. `pip install -r requirements.txt` (playwright is in it), recorded in `.venv\.deps-ok`.
4. `playwright install chromium`, recorded in `.venv\.chromium-ok`.
5. `.env` from `.env.example` on the first run, then pause.
6. A free port, uvicorn in a minimised window, wait for `/api/health`, open the browser.

Re-running skips 2-4, so it is also the everyday launcher. Logs: `launcher-log.txt` and `server-log.txt`
next to the launcher.
