@echo off
setlocal

pushd "%~dp0backend"
if errorlevel 1 (
    echo Could not open the backend folder.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo The backend virtual environment is missing.
    echo Follow the setup instructions in README.md before running this file.
    popd
    pause
    exit /b 1
)

echo Farraz: http://127.0.0.1:8000
echo Press Ctrl+C to stop the server.
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
set "FARRAZ_EXIT=%ERRORLEVEL%"
popd

if not "%FARRAZ_EXIT%"=="0" (
    echo Farraz exited with error code %FARRAZ_EXIT%.
    pause
)
exit /b %FARRAZ_EXIT%
