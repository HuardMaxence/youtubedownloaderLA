@echo off
chcp 65001 >nul
title YT Downloader
color 0A

echo.
echo  ╔══════════════════════════════════════╗
echo  ║         YT Downloader  v1.0          ║
echo  ╚══════════════════════════════════════╝
echo.

REM Check Python
python --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo  [ERREUR] Python n'est pas installe !
    echo  Telechargez-le sur https://python.org/downloads
    echo  Cochez bien "Add Python to PATH" lors de l'installation.
    pause
    exit /b 1
)

REM Create venv if missing
if not exist "venv" (
    echo  Creation de l'environnement virtuel...
    python -m venv venv
)

REM Activate and install deps
call venv\Scripts\activate.bat
echo  Installation / mise a jour des dependances...
pip install -q --upgrade flask yt-dlp

echo.
echo  Ouverture du navigateur dans 2 secondes...
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://localhost:5000"

python app.py
pause
