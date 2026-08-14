@echo off
chcp 65001 >nul
title 漫画下载器打包工具
color 0A

echo ========================================
echo   漫画下载器 - 一键打包
echo ========================================

REM 检查Python
python --version >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到Python！
    echo 请先安装Python 3.6+
    pause
    exit /b 1
)

REM 检查依赖
echo [1/4] 检查依赖...
python -c "import requests" 2>nul
if errorlevel 1 (
    echo 安装requests库...
    pip install requests -i https://pypi.tuna.tsinghua.edu.cn/simple
)

REM 清理旧文件
echo [2/4] 清理旧文件...
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist
if exist "*.spec" del *.spec

REM 选择要打包的文件
set /p FILENAME="请输入要打包的Python文件名 (默认: comic_fixed_v2.py): "
if "%FILENAME%"=="" set FILENAME=comic_fixed_v2.py

if not exist "%FILENAME%" (
    echo [错误] 文件 %FILENAME% 不存在！
    pause
    exit /b 1
)

REM 打包
echo [3/4] 正在打包 %FILENAME%...
pyinstaller --onefile --windowed --name="漫画下载器" "%FILENAME%"

if errorlevel 1 (
    echo [错误] 打包失败！
    pause
    exit /b 1
)

REM 创建启动文件
echo [4/4] 创建启动文件...
echo @echo off > "启动漫画下载器.bat"
echo echo 正在启动漫画下载器... >> "启动漫画下载器.bat"
echo start "" "dist\漫画下载器.exe" >> "启动漫画下载器.bat"
echo exit >> "启动漫画下载器.bat"

echo.
echo ========================================
echo   打包成功！
echo ========================================
echo.
echo 文件位置: dist\漫画下载器.exe
echo 启动脚本: 启动漫画下载器.bat
echo.
echo 双击"启动漫画下载器.bat"即可运行！
echo.
pause