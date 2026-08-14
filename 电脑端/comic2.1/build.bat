@echo off
title JMComic EXE Builder
echo ============================================================
echo   JMComic Downloader - Build Single EXE
echo ============================================================
echo.

python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found. Please install Python 3.9+
    pause
    exit /b 1
)

echo [1/4] Creating clean virtual environment (isolated from Anaconda) ...
python -m venv _build_venv
if %errorlevel% neq 0 (
    echo [ERROR] Failed to create venv
    pause
    exit /b 1
)

call _build_venv\Scripts\activate.bat

echo [2/4] Installing only required packages ...
python -m pip install --upgrade pip --quiet
python -m pip install jmcomic pyinstaller --quiet

echo.
echo Installed packages:
python -m pip list
echo.

echo [3/4] Building EXE (this may take 2-5 minutes) ...
echo.

python -m PyInstaller ^
    --name "JMComicDownloader" ^
    --onefile ^
    --windowed ^
    --noconfirm ^
    --clean ^
    --exclude-module numpy ^
    --exclude-module pandas ^
    --exclude-module scipy ^
    --exclude-module matplotlib ^
    --exclude-module jupyter ^
    --exclude-module IPython ^
    --exclude-module sqlalchemy ^
    --exclude-module tkinter.test ^
    --exclude-module unittest ^
    --hidden-import common ^
    --hidden-import jmcomic ^
    --hidden-import jmcomic.api ^
    --hidden-import jmcomic.jm_client_impl ^
    --hidden-import jmcomic.jm_client_interface ^
    --hidden-import jmcomic.jm_config ^
    --hidden-import jmcomic.jm_downloader ^
    --hidden-import jmcomic.jm_entity ^
    --hidden-import jmcomic.jm_exception ^
    --hidden-import jmcomic.jm_option ^
    --hidden-import jmcomic.jm_plugin ^
    --hidden-import jmcomic.jm_toolkit ^
    --hidden-import PIL ^
    --hidden-import PIL.Image ^
    --hidden-import Crypto.Cipher.AES ^
    --hidden-import Crypto.Util.Padding ^
    --hidden-import curl_cffi ^
    main_gui.py

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Build failed!
    pause
    exit /b 1
)

echo.
echo [4/4] Cleanup ...
call deactivate
rmdir /s /q _build_venv

echo.
echo ============================================================
echo   BUILD SUCCESS!
echo   Output: dist\JMComicDownloader.exe
echo ============================================================
echo.
for %%A in ("dist\JMComicDownloader.exe") do echo   Size: %%~zA bytes
echo.
pause
start "" "%~dp0dist"
