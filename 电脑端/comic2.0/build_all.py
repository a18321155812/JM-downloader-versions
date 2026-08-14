"""
一键打包脚本 - 三版本打包
用法: python build_all.py [tkinter|web|pyside6|all]
"""
import os
import sys
import shutil
import subprocess
from pathlib import Path

PROJECT_DIR = Path(__file__).parent
DIST_DIR = PROJECT_DIR / "dist"
BUILD_DIR = PROJECT_DIR / "build"

# 打包排除的不必要模块
EXCLUDES = [
    "matplotlib", "matplotlib_inline", "IPython", "ipykernel",
    "jupyter", "notebook", "nbconvert", "nbformat",
    "pandas", "numpy", "scipy", "sqlalchemy",
    "tkinter",  # 非 tkinter 版本排除
    "PyQt5", "PyQt6",  # 非 Qt 版本排除
]

HIDDEN_IMPORTS = [
    "jmcomic", "jmcomic.cl", "jmcomic.jm_toolkit",
    "jmcomic.jm_exception", "jmcomic.jm_config",
    "jmcomic.api", "jmcomic.jm_downloader", "jmcomic.jm_option",
    "jmcomic.jm_entity", "jmcomic.jm_plugin", "jmcomic.jm_client_impl",
    "jmcomic.jm_client_interface",
    "common", "yaml", "bs4", "PIL",
    "gui_core",
]


def clean():
    """清理旧的构建文件"""
    for d in [DIST_DIR, BUILD_DIR]:
        if d.exists():
            shutil.rmtree(d)
    for spec in PROJECT_DIR.glob("*.spec"):
        spec.unlink()
    print("✓ 已清理旧的构建文件")


def install_deps(gui_type):
    """安装必要依赖"""
    print(f"\n📦 安装 {gui_type} 所需依赖...")

    base_deps = "PyYAML requests beautifulsoup4 Pillow curl_cffi pyinstaller"
    if gui_type == "web":
        extra = "flask flask-socketio python-socketio"
    elif gui_type == "pyside6":
        extra = "PySide6"
    else:
        extra = ""

    subprocess.run(
        f"{sys.executable} -m pip install {base_deps} {extra} --quiet",
        shell=True, check=True
    )
    print("✓ 依赖安装完成")


def build_tkinter():
    """打包 Tkinter 增强版"""
    print("\n" + "=" * 60)
    print("  打包 Tkinter 增强版")
    print("=" * 60)

    install_deps("tkinter")

    # 检查是否有 icon
    icon_path = PROJECT_DIR / "icon.ico"
    icon_arg = f'--icon="{icon_path}"' if icon_path.exists() else ""

    cmd = f'''
{sys.executable} -m PyInstaller ^
    --onefile ^
    --windowed ^
    --name "Jmcomic下载器_Tkinter增强版" ^
    --clean --noconfirm ^
    {icon_arg} ^
    --hidden-import gui_core ^
    {" ".join(f'--hidden-import {h}' for h in HIDDEN_IMPORTS)} ^
    {" ".join(f'--exclude-module {e}' for e in EXCLUDES)} ^
    --exclude-module flask ^
    --exclude-module flask_socketio ^
    --exclude-module PySide6 ^
    --collect-all jmcomic ^
    gui_tkinter_v3.py
    '''
    subprocess.run(cmd, shell=True, check=True, cwd=str(PROJECT_DIR))
    print("✓ Tkinter 增强版打包完成")
    _show_result("Jmcomic下载器_Tkinter增强版")


def build_web():
    """打包 Web 版"""
    print("\n" + "=" * 60)
    print("  打包 Web 版")
    print("=" * 60)

    install_deps("web")

    icon_path = PROJECT_DIR / "icon.ico"
    icon_arg = f'--icon="{icon_path}"' if icon_path.exists() else ""

    cmd = f'''
{sys.executable} -m PyInstaller ^
    --onefile ^
    --console ^
    --name "Jmcomic下载器_Web版" ^
    --clean --noconfirm ^
    {icon_arg} ^
    --hidden-import gui_core ^
    {" ".join(f'--hidden-import {h}' for h in HIDDEN_IMPORTS)} ^
    --hidden-import flask --hidden-import flask_socketio ^
    --hidden-import socketio --hidden-import engineio ^
    {" ".join(f'--exclude-module {e}' for e in EXCLUDES)} ^
    --exclude-module PySide6 ^
    --add-data "gui_web/templates;gui_web/templates" ^
    --add-data "gui_web/static;gui_web/static" ^
    --collect-all jmcomic ^
    --collect-all flask ^
    --collect-all flask_socketio ^
    gui_web/app.py
    '''
    subprocess.run(cmd, shell=True, check=True, cwd=str(PROJECT_DIR))
    print("✓ Web 版打包完成")
    _show_result("Jmcomic下载器_Web版")


def build_pyside6():
    """打包 PySide6 版"""
    print("\n" + "=" * 60)
    print("  打包 PySide6 版")
    print("=" * 60)

    install_deps("pyside6")

    icon_path = PROJECT_DIR / "icon.ico"
    icon_arg = f'--icon="{icon_path}"' if icon_path.exists() else ""

    cmd = f'''
{sys.executable} -m PyInstaller ^
    --onefile ^
    --windowed ^
    --name "Jmcomic下载器_PySide6版" ^
    --clean --noconfirm ^
    {icon_arg} ^
    --hidden-import gui_core ^
    {" ".join(f'--hidden-import {h}' for h in HIDDEN_IMPORTS)} ^
    --hidden-import PySide6.QtCore ^
    --hidden-import PySide6.QtGui ^
    --hidden-import PySide6.QtWidgets ^
    {" ".join(f'--exclude-module {e}' for e in EXCLUDES)} ^
    --exclude-module flask ^
    --exclude-module flask_socketio ^
    --exclude-module tkinter ^
    --collect-all jmcomic ^
    --collect-all PySide6 ^
    gui_pyside6.py
    '''
    subprocess.run(cmd, shell=True, check=True, cwd=str(PROJECT_DIR))
    print("✓ PySide6 版打包完成")
    _show_result("Jmcomic下载器_PySide6版")


def _show_result(name):
    """显示打包结果"""
    exe_path = DIST_DIR / f"{name}.exe"
    if exe_path.exists():
        size_mb = exe_path.stat().st_size / (1024 * 1024)
        print(f"  📦 输出: {exe_path}")
        print(f"  📏 大小: {size_mb:.1f} MB")
    else:
        print(f"  ⚠️ 未找到输出文件: {exe_path}")


def build_all():
    """打包所有版本"""
    build_tkinter()
    build_web()
    build_pyside6()

    print("\n" + "=" * 60)
    print("  🎉 全部打包完成！")
    print("=" * 60)
    print(f"\n  输出目录: {DIST_DIR}")
    for f in sorted(DIST_DIR.glob("*.exe")):
        size_mb = f.stat().st_size / (1024 * 1024)
        print(f"  📦 {f.name} ({size_mb:.1f} MB)")


def main():
    print("=" * 60)
    print("  Jmcomic 多版本打包工具")
    print("=" * 60)
    print()
    print("  可用选项: tkinter | web | pyside6 | all | clean")
    print()

    target = sys.argv[1] if len(sys.argv) > 1 else "all"

    if target == "clean":
        clean()
        return

    if target in ("tkinter", "all"):
        build_tkinter()
    if target in ("web", "all"):
        build_web()
    if target in ("pyside6", "all"):
        build_pyside6()


if __name__ == "__main__":
    main()
