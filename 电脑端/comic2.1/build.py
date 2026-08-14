# -*- coding: utf-8 -*-
"""
PyInstaller build script for JMComic Downloader
===============================================
Place this file in the same directory as main_gui.py, then run:
    python build.py
Or simply double-click:
    build.bat
Output: dist/JMComicDownloader.exe
"""

import os
import sys
import subprocess


def run(cmd: str) -> int:
    print(f"\n> {cmd}\n")
    return subprocess.call(cmd, shell=True)


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(base_dir)

    print("=" * 60)
    print("  JMComic Downloader - EXE Builder")
    print("=" * 60)

    # 1. Install dependencies
    print("\n[1/3] Installing dependencies ...")
    for pkg in ["jmcomic", "pyinstaller"]:
        ret = run(f'"{sys.executable}" -m pip install {pkg} -U --quiet')
        if ret != 0:
            print(f"  WARNING: Failed to install {pkg}")

    # 2. Check main script
    print("\n[2/3] Checking files ...")
    main_script = os.path.join(base_dir, "main_gui.py")
    if not os.path.exists(main_script):
        print(f"  ERROR: {main_script} not found!")
        sys.exit(1)
    print(f"  Source: {main_script}")

    # 3. Run PyInstaller
    print("\n[3/3] Building EXE (this may take several minutes) ...\n")

    icon_path = os.path.join(base_dir, "icon.ico")
    icon_flag = f'--icon="{icon_path}"' if os.path.exists(icon_path) else ""

    # Build command as a single string to avoid encoding issues on Windows
    cmd = (
        f'"{sys.executable}" -m PyInstaller '
        f'--name "JMComicDownloader" '
        f'--onefile '
        f'--windowed '
        f'--noconfirm '
        f'--clean '
        f'{icon_flag} '
        f'--hidden-import common '
        f'--hidden-import jmcomic '
        f'--hidden-import jmcomic.api '
        f'--hidden-import jmcomic.jm_client_impl '
        f'--hidden-import jmcomic.jm_client_interface '
        f'--hidden-import jmcomic.jm_config '
        f'--hidden-import jmcomic.jm_downloader '
        f'--hidden-import jmcomic.jm_entity '
        f'--hidden-import jmcomic.jm_exception '
        f'--hidden-import jmcomic.jm_option '
        f'--hidden-import jmcomic.jm_plugin '
        f'--hidden-import jmcomic.jm_toolkit '
        f'--hidden-import PIL '
        f'--hidden-import PIL.Image '
        f'--hidden-import PIL._imaging '
        f'--hidden-import Crypto.Cipher.AES '
        f'--hidden-import Crypto.Util.Padding '
        f'--hidden-import curl_cffi '
        f'--hidden-import json '
        f'--hidden-import queue '
        f'"{main_script}"'
    )

    ret = run(cmd)
    if ret != 0:
        print("\n  ERROR: PyInstaller build failed!")
        print("  Tip: If path too long, move project to a short path like D:\\jmcomic\\")
        sys.exit(1)

    # 4. Done
    print("\n" + "=" * 60)
    print("  SUCCESS!")
    print(f"  Output: {os.path.join(base_dir, 'dist', 'JMComicDownloader.exe')}")
    print("=" * 60)

    try:
        ans = input("\nOpen output folder? (y/n): ").strip().lower()
        if ans == "y":
            os.startfile(os.path.join(base_dir, "dist"))
    except (KeyboardInterrupt, EOFError):
        pass


if __name__ == "__main__":
    main()
