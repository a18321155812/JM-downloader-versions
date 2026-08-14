@echo off
chcp 65001 >nul
title JMComic Downloader
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python 3.7+ first.
    pause
    exit /b 1
)

python -c "import jmcomic" >nul 2>nul
if errorlevel 1 (
    echo [INFO] jmcomic library not found, installing...
    pip install jmcomic -q
)

echo Starting JMComic Downloader...
python "JMComicDownloader.py"

echo.
echo Program exited.
pause
