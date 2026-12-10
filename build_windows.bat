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

echo [4/6] Generating icons and running tests...
set "QT_QPA_PLATFORM=offscreen"
"%PYTHON%" scripts\generate_assets.py
if errorlevel 1 goto :error
"%PYTHON%" -m pytest -q
if errorlevel 1 (
    echo.
    echo ERROR: Tests failed. The build was stopped so a broken app is not shipped.
    goto :error
)

echo [5/6] Packaging with PyInstaller...
"%PYTHON%" -m PyInstaller --clean --noconfirm BizLedger.spec
if errorlevel 1 goto :error

echo [6/6] Building Windows installer (.exe) if Inno Setup 6 is installed...
set "ISCC="
for /f "delims=" %%I in ('where iscc 2^>nul') do set "ISCC=%%I"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if defined ISCC (
    "%PYTHON%" scripts\package_release.py windows v1.1.0
    if errorlevel 1 goto :error
    echo   Installer: release\BizLedger-Setup-v1.1.0.exe
) else (
    echo   Inno Setup 6 not found locally; skipped setup .exe (PyInstaller bundle ready).
)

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
