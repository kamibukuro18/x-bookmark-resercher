@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
    echo Python launcher was not found. Install Python 3.11 or later from python.org.
    echo https://www.python.org/downloads/windows/
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating the Python environment...
    py -3 -c "import sys; sys.exit(not sys.version_info >= (3, 11))"
    if errorlevel 1 (
        echo Python 3.11 or later is required.
        pause
        exit /b 1
    )
    py -3 -m venv .venv
    if errorlevel 1 goto error
)

echo Checking dependencies...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto error

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo Created .env from .env.example. Edit it to enable sync and AI features.
)

echo Starting X Bookmark Search. Keep this window open; press Ctrl+C to stop.
".venv\Scripts\python.exe" -m streamlit run app.py
if errorlevel 1 goto error
exit /b 0

:error
echo Startup failed. Check the messages above and try again.
pause
exit /b 1
