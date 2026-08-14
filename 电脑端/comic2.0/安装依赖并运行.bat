@echo off
chcp 65001 > nul
title Jmcomic 下载器 - 启动菜单
echo ============================================
echo   Jmcomic 下载器 v3.0 - 启动菜单
echo ============================================
echo.
echo   [1] Tkinter 增强版 (原版改进)
echo   [2] Web 版 (浏览器访问)
echo   [3] PySide6 版 (现代桌面界面)
echo   [4] 打包所有版本为 EXE
echo   [5] 安装所有依赖
echo   [0] 退出
echo.
set /p choice=请输入选项 (0-5):

if "%choice%"=="1" goto tkinter
if "%choice%"=="2" goto web
if "%choice%"=="3" goto pyside6
if "%choice%"=="4" goto build
if "%choice%"=="5" goto install
if "%choice%"=="0" goto end

echo 无效选项！
pause
goto end

:tkinter
echo.
echo 启动 Tkinter 增强版...
python gui_tkinter_v3.py
goto end

:web
echo.
echo 启动 Web 服务器...
echo 启动后在浏览器打开: http://localhost:5000
echo.
python gui_web\app.py
goto end

:pyside6
echo.
echo 启动 PySide6 版...
python gui_pyside6.py
goto end

:build
echo.
echo 开始打包...
python build_all.py all
pause
goto end

:install
echo.
echo 安装所有依赖...
pip install PyYAML requests beautifulsoup4 Pillow curl_cffi flask flask-socketio python-socketio PySide6 pyinstaller
echo.
echo 安装完成！
pause
goto end

:end
