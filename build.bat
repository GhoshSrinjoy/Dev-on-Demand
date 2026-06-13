@echo off
setlocal

echo ========================================
echo   DoD Build Script (using uv)
echo ========================================
echo.

:: Check if uv is installed
where uv >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] uv is not installed. Install it with:
    echo   powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
    exit /b 1
)

:: Set variables
set VENV_DIR=dod_build.venv
set PROJECT_DIR=%~dp0

cd /d %PROJECT_DIR%

:: Create venv if it doesn't exist
if not exist %VENV_DIR% (
    echo [1/4] Creating virtual environment...
    uv venv %VENV_DIR% --python 3.11
) else (
    echo [1/4] Virtual environment exists, skipping creation...
)

:: Install dependencies
echo [2/4] Installing dependencies...
uv pip install -e ".[build]" --python %VENV_DIR%\Scripts\python.exe

:: Clean old builds
echo [3/4] Cleaning old builds...
if exist dist rmdir /s /q dist
if exist build rmdir /s /q build

:: Run PyInstaller
echo [4/4] Building executable...
%VENV_DIR%\Scripts\python.exe -m PyInstaller --clean --noconfirm dod.spec

:: Check result
if exist dist\dod.exe (
    echo.
    echo ========================================
    echo   Build successful!
    echo   Output: dist\dod.exe
    echo ========================================

    :: Show file size
    for %%A in (dist\dod.exe) do echo   Size: %%~zA bytes
) else (
    echo.
    echo [ERROR] Build failed!
    exit /b 1
)

:: Clean build folder
if exist build rmdir /s /q build

endlocal
