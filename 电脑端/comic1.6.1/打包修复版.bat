@echo off
chcp 65001 >nul
title 漫画下载器修复版 - 打包工具
color 0A

echo ========================================
echo   漫画下载器修复版 - EXE打包
echo ========================================

REM 检查Python
where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到Python！
    echo 请先安装Python 3.6或更高版本
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/4] 检查依赖...
python -c "import requests" 2>nul
if errorlevel 1 (
    echo 安装requests库...
    pip install requests -i https://pypi.tuna.tsinghua.edu.cn/simple
)

echo [2/4] 打包程序...
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist
if exist "漫画下载器修复版.spec" del 漫画下载器修复版.spec

pyinstaller --onefile --windowed --name="漫画下载器修复版" comic_fixed.py

if errorlevel 1 (
    echo [错误] 打包失败！
    pause
    exit /b 1
)

echo [3/4] 创建使用说明...
echo 漫画下载器修复版 使用说明 > "使用说明.txt"
echo ============================= >> "使用说明.txt"
echo. >> "使用说明.txt"
echo 修复内容： >> "使用说明.txt"
echo 1. 支持5位数字图片命名（00001.webp） >> "使用说明.txt"
echo 2. 同时支持3位数字格式（001.webp） >> "使用说明.txt"
echo 3. 添加智能检测功能 >> "使用说明.txt"
echo 4. 显示文件大小信息 >> "使用说明.txt"
echo. >> "使用说明.txt"
echo 使用方法： >> "使用说明.txt"
echo 1. 运行 "漫画下载器修复版.exe" >> "使用说明.txt"
echo 2. 输入漫画ID（如：1136963） >> "使用说明.txt"
echo 3. 点击"开始下载"按钮 >> "使用说明.txt"
echo 4. 下载的漫画保存在"漫画"文件夹中 >> "使用说明.txt"
echo. >> "使用说明.txt"
echo 测试漫画ID： >> "使用说明.txt"
echo - 1136963（示例） >> "使用说明.txt"
echo - 可在网站上查找其他可用ID >> "使用说明.txt"

echo [4/4] 创建快捷启动...
echo @echo off > "启动漫画下载器.bat"
echo chcp 65001 >> "启动漫画下载器.bat"
echo echo 正在启动漫画下载器修复版... >> "启动漫画下载器.bat"
echo start "" "dist\漫画下载器修复版.exe" >> "启动漫画下载器.bat"
echo exit >> "启动漫画下载器.bat"

echo.
echo ========================================
echo   打包成功！
echo ========================================
echo.
echo 生成的文件：
echo   1. dist\漫画下载器修复版.exe - 主程序
echo   2. 启动漫画下载器.bat        - 启动脚本
echo   3. 使用说明.txt             - 使用说明
echo.
echo 双击 "启动漫画下载器.bat" 即可运行！
echo.
echo 按任意键退出...
pause >nul