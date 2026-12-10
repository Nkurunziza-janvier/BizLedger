@echo off
setlocal enableextensions
cd /d "%~dp0"

echo ============================================================
echo   BizLedger - Windows build
echo ============================================================
echo.

set "PYTHON=.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo [1/5] Creating virtual environment...
    where py >nul 2>nul
    if not errorlevel 1 (
        py -3.12 -m venv .venv 2>nul
        if errorlevel 1 py -3 -m venv .venv
    ) else (
        python -m venv .venv
    )
    if not exist "%PYTHON%" (
        echo ERROR: Could not create .venv. Install Python 3.12+ and try again.
        goto :error
    )
) else (
    echo [1/5] Using existing virtual environment.
)

echo [2/5] Updating pip...
"%PYTHON%" -m pip install --upgrade pip
if errorlevel 1 goto :error

echo [3/5] Installing dependencies...
"%PYTHON%" -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo [4/5] Running tests...
"%PYTHON%" -m pytest -q
if errorlevel 1 (
    echo.
    echo ERROR: Tests failed. The build was stopped so a broken app is not shipped.
    goto :error
)

echo [5/5] Packaging with PyInstaller...
"%PYTHON%" -m PyInstaller --clean --noconfirm BizLedger.spec
if errorlevel 1 goto :error

echo.
echo ============================================================
echo   Build complete.
echo   Executable: dist\BizLedger\BizLedger.exe
echo   Your data stays in: %%LOCALAPPDATA%%\BizLedger
echo ============================================================
exit /b 0

:error
echo.
echo Build failed. See the messages above.
exit /b 1
