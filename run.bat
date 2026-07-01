@echo off
setlocal
set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"

if not exist "%PYTHON_EXE%" (
    where python >nul 2>&1
    if not errorlevel 1 (
        set "PYTHON_EXE=python"
    ) else (
        echo Python was not found. Install Python 3.11 from https://www.python.org/downloads/ and try again.
        exit /b 1
    )
)

"%PYTHON_EXE%" app.py
