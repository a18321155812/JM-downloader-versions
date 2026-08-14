import PyInstaller.__main__
import os

# 打包参数
args = [
    'comic_gui.py',               # 主程序文件
    '--name=漫画下载器',           # 程序名称
    '--onefile',                  # 打包为单个exe
    '--windowed',                 # 不显示控制台窗口
    '--icon=favicon.ico',         # 图标文件（可选）
    '--add-data=downloads;downloads',  # 包含下载目录
    '--clean',                    # 清理临时文件
    '--noconfirm',                # 不确认覆盖
]

# 执行打包
PyInstaller.__main__.run(args)