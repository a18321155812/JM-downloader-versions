@echo off
chcp 65001 > nul
echo Jmcomic手动打包工具
echo ===================
echo.

echo 1. 安装必要依赖...
pip install pyinstaller

echo.
echo 2. 创建配置文件...
if not exist config.yml (
    echo # Jmcomic配置> config.yml
)

echo.
echo 3. 开始打包...
pyinstaller --onefile ^
            --windowed ^
            --name "Jmcomic下载器" ^
            --clean ^
            --noconfirm ^
            --add-data "config.yml;." ^
            --exclude-module matplotlib ^
            --exclude-module matplotlib_inline ^
            --exclude-module PyQt5 ^
            --exclude-module IPython ^
            --hidden-import jmcomic ^
            --hidden-import jmcomic.cl ^
            --hidden-import jmcomic.jm_toolkit ^
            --hidden-import jmcomic.jm_exception ^
            --hidden-import jmcomic.jm_config ^
            --hidden-import jmcomic.api ^
            --hidden-import common ^
            --hidden-import yaml ^
            --hidden-import bs4 ^
            --hidden-import PIL ^
            comic2.1.py

echo.
if exist "dist\Jmcomic下载器.exe" (
    echo ✓ 打包成功！
    echo 文件位置: dist\Jmcomic下载器.exe
) else (
    echo ✗ 打包失败
)

pause