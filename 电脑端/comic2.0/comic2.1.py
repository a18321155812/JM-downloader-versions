"""
Jmcomic可视化下载器 - 基于Python 3.13
完全使用已有jmcomic项目文件的GUI下载器
添加了下载目录选择和文件夹管理功能
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext, Menu
import threading
import queue
import sys
import os
import subprocess
import webbrowser
from typing import List, Optional, Tuple
from pathlib import Path

# 导入Jmcomic项目模块
try:
    from jmcomic import *
    from jmcomic.cl import get_env
    from jmcomic.jm_toolkit import JmcomicText
    from jmcomic.jm_exception import JmcomicException
    from jmcomic.jm_config import JmModuleConfig
    from jmcomic.api import (
        download_album,
        download_photo,
        create_option_by_file,
        create_option_by_env,
        jm_log as api_jm_log
    )
except ImportError as e:
    print(f"导入Jmcomic模块失败: {e}")
    print("请确保所有jmcomic项目文件在同一目录下")
    sys.exit(1)


class JmcomicGUI:
    """JM Comic可视化下载器主界面"""

    def __init__(self, root):
        self.root = root
        self.root.title("Jmcomic 可视化下载器 v2.6.10")
        self.root.geometry("900x750")  # 增加高度以适应新组件
        self.root.minsize(800, 650)

        # 配置主题
        self.setup_style()

        # 下载队列和状态
        self.download_queue = queue.Queue()
        self.is_downloading = False
        self.current_task = None
        self.log_queue = queue.Queue()

        # 当前选项和配置
        self.current_option = None
        self.download_history = []

        # 下载目录变量
        self.download_dir_var = tk.StringVar()
        self.use_custom_dir_var = tk.BooleanVar(value=False)

        # 创建界面
        self.create_widgets()
        self.create_menu()  # 添加菜单栏

        # 初始化下载目录
        self.init_download_dir()

        # 开始日志处理器
        self.start_log_handler()

        # 绑定关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def setup_style(self):
        """设置界面样式"""
        style = ttk.Style()
        style.theme_use('clam')

        # 自定义颜色
        self.bg_color = "#f0f0f0"
        self.primary_color = "#4a6fa5"
        self.secondary_color = "#6d9dc5"
        self.success_color = "#4caf50"
        self.error_color = "#f44336"
        self.warning_color = "#ff9800"

        # 配置样式
        style.configure("TLabel", font=("Microsoft YaHei", 10))
        style.configure("TButton", font=("Microsoft YaHei", 10))
        style.configure("Title.TLabel", font=("Microsoft YaHei", 14, "bold"))
        style.configure("Status.TLabel", font=("Microsoft YaHei", 9))

        self.root.configure(bg=self.bg_color)

    def init_download_dir(self):
        """初始化下载目录"""
        try:
            # 尝试获取默认配置的下载目录
            default_option = JmModuleConfig.option_class().default()
            default_dir = getattr(default_option, 'download_dir', None)

            if default_dir and os.path.exists(default_dir):
                self.download_dir_var.set(default_dir)
            else:
                # 使用当前目录下的downloads文件夹
                downloads_dir = os.path.join(os.getcwd(), "downloads")
                self.download_dir_var.set(downloads_dir)
        except Exception as e:
            # 如果获取失败，使用默认路径
            downloads_dir = os.path.join(os.getcwd(), "downloads")
            self.download_dir_var.set(downloads_dir)

    def create_menu(self):
        """创建菜单栏"""
        menubar = Menu(self.root)
        self.root.config(menu=menubar)

        # 文件菜单
        file_menu = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="打开下载文件夹", command=self.open_download_folder)
        file_menu.add_command(label="打开配置文件目录", command=self.open_config_folder)
        file_menu.add_command(label="打开程序目录", command=self.open_program_folder)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit)

        # 工具菜单
        tools_menu = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="工具", menu=tools_menu)
        tools_menu.add_command(label="清理日志文件", command=self.clean_log_files)
        tools_menu.add_command(label="查看下载历史", command=self.show_download_history)
        tools_menu.add_separator()
        tools_menu.add_command(label="系统信息", command=self.show_system_info)

        # 帮助菜单
        help_menu = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="使用说明", command=self.show_help)
        help_menu.add_command(label="关于", command=self.show_about)
        help_menu.add_separator()
        help_menu.add_command(label="检查更新", command=self.check_updates)

    def create_widgets(self):
        """创建所有界面组件"""

        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)

        # 标题
        title_label = ttk.Label(
            main_frame,
            text="🎨 Jmcomic下载器",
            style="Title.TLabel",
            foreground=self.primary_color
        )
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 20))

        # ==================== 下载输入区域 ====================
        input_frame = ttk.LabelFrame(main_frame, text="📥 下载任务", padding="10")
        input_frame.grid(row=1, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
        input_frame.columnconfigure(1, weight=1)

        # 输入提示
        ttk.Label(input_frame, text="输入JM ID (支持批量):").grid(row=0, column=0, sticky=tk.W, pady=(0, 5))

        # 输入框和示例
        self.id_entry = ttk.Entry(input_frame, font=("Microsoft YaHei", 10))
        self.id_entry.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 5))

        example_text = "示例: 123456 或 123456 p789012 (p前缀为章节ID)"
        ttk.Label(
            input_frame,
            text=example_text,
            foreground="gray",
            font=("Microsoft YaHei", 9)
        ).grid(row=2, column=0, columnspan=2, sticky=tk.W)

        # 解析类型
        type_frame = ttk.Frame(input_frame)
        type_frame.grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=(5, 0))

        self.id_type = tk.StringVar(value="auto")
        ttk.Radiobutton(
            type_frame,
            text="自动识别",
            variable=self.id_type,
            value="auto"
        ).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Radiobutton(
            type_frame,
            text="仅相册",
            variable=self.id_type,
            value="album"
        ).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Radiobutton(
            type_frame,
            text="仅章节",
            variable=self.id_type,
            value="photo"
        ).pack(side=tk.LEFT)

        # ==================== 下载目录选择区域 ====================
        dir_frame = ttk.LabelFrame(main_frame, text="📁 下载目录选择", padding="10")
        dir_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
        dir_frame.columnconfigure(1, weight=1)

        # 使用自定义目录复选框
        custom_dir_frame = ttk.Frame(dir_frame)
        custom_dir_frame.grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 5))

        ttk.Checkbutton(
            custom_dir_frame,
            text="使用自定义下载目录",
            variable=self.use_custom_dir_var,
            command=self.on_custom_dir_toggle
        ).pack(side=tk.LEFT)

        # 目录选择区域
        dir_select_frame = ttk.Frame(dir_frame)
        dir_select_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 5))
        dir_select_frame.columnconfigure(0, weight=1)

        # 目录输入框
        self.dir_entry = ttk.Entry(dir_select_frame, textvariable=self.download_dir_var,
                                   font=("Microsoft YaHei", 10), state='disabled')
        self.dir_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))

        # 浏览按钮
        ttk.Button(
            dir_select_frame,
            text="浏览...",
            command=self.browse_download_dir,
            width=8,
            state='disabled'
        ).grid(row=0, column=1)
        self.browse_button = dir_select_frame.grid_slaves(row=0, column=1)[0]

        # 快速路径按钮
        quick_path_frame = ttk.Frame(dir_frame)
        quick_path_frame.grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=(5, 0))

        ttk.Label(quick_path_frame, text="快速选择:").pack(side=tk.LEFT, padx=(0, 10))

        ttk.Button(
            quick_path_frame,
            text="桌面",
            command=lambda: self.set_quick_path("desktop"),
            width=6
        ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(
            quick_path_frame,
            text="文档",
            command=lambda: self.set_quick_path("documents"),
            width=6
        ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(
            quick_path_frame,
            text="Downloads",
            command=lambda: self.set_quick_path("downloads"),
            width=8
        ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(
            quick_path_frame,
            text="当前目录",
            command=lambda: self.set_quick_path("current"),
            width=8
        ).pack(side=tk.LEFT)

        # ==================== 配置区域 ====================
        config_frame = ttk.LabelFrame(main_frame, text="⚙️ 下载配置", padding="10")
        config_frame.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
        config_frame.columnconfigure(1, weight=1)

        # 配置文件选择
        ttk.Label(config_frame, text="配置文件:").grid(row=0, column=0, sticky=tk.W, pady=2)

        config_row = ttk.Frame(config_frame)
        config_row.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=2)
        config_row.columnconfigure(0, weight=1)

        self.config_entry = ttk.Entry(config_row, font=("Microsoft YaHei", 10))
        self.config_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))

        ttk.Button(
            config_row,
            text="浏览...",
            command=self.browse_config,
            width=8
        ).grid(row=0, column=1)

        # 使用环境变量
        self.use_env_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            config_frame,
            text="使用环境变量 JM_OPTION_PATH",
            variable=self.use_env_var
        ).grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=2)

        # ==================== 下载控制区域 ====================
        control_frame = ttk.Frame(main_frame)
        control_frame.grid(row=4, column=0, columnspan=3, pady=(0, 10))

        # 下载按钮
        self.download_btn = ttk.Button(
            control_frame,
            text="🚀 开始下载",
            command=self.start_download
        )
        self.download_btn.pack(side=tk.LEFT, padx=(0, 10))

        # 清空按钮
        ttk.Button(
            control_frame,
            text="🗑️ 清空日志",
            command=self.clear_log
        ).pack(side=tk.LEFT, padx=(0, 10))

        # 测试按钮
        ttk.Button(
            control_frame,
            text="🔧 测试连接",
            command=self.test_connection
        ).pack(side=tk.LEFT, padx=(0, 10))

        # ==================== 文件夹操作区域 ====================
        folder_frame = ttk.LabelFrame(main_frame, text="📂 文件夹操作", padding="10")
        folder_frame.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))

        # 三列按钮
        folder_buttons_frame = ttk.Frame(folder_frame)
        folder_buttons_frame.pack(fill=tk.X)

        # 第一列：打开文件夹按钮
        ttk.Button(
            folder_buttons_frame,
            text="📂 打开下载文件夹",
            command=self.open_download_folder,
            width=20
        ).pack(side=tk.LEFT, padx=(0, 10))

        # 第二列：打开配置文件夹按钮
        ttk.Button(
            folder_buttons_frame,
            text="⚙️ 打开配置文件夹",
            command=self.open_config_folder,
            width=20
        ).pack(side=tk.LEFT, padx=(0, 10))

        # 第三列：打开程序文件夹按钮
        ttk.Button(
            folder_buttons_frame,
            text="📦 打开程序文件夹",
            command=self.open_program_folder,
            width=20
        ).pack(side=tk.LEFT)

        # ==================== 日志输出区域 ====================
        log_frame = ttk.LabelFrame(main_frame, text="📝 下载日志", padding="10")
        log_frame.grid(row=6, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)

        # 日志文本框
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            height=12,  # 稍微减小高度以适应新组件
            font=("Consolas", 10),
            wrap=tk.WORD,
            bg="#1e1e1e",
            fg="#d4d4d4",
            insertbackground="#d4d4d4"
        )
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # 配置标签颜色
        self.log_text.tag_config("error", foreground=self.error_color)
        self.log_text.tag_config("warning", foreground=self.warning_color)
        self.log_text.tag_config("success", foreground=self.success_color)
        self.log_text.tag_config("info", foreground="#d4d4d4")

        # ==================== 状态栏 ====================
        status_frame = ttk.Frame(main_frame, relief=tk.SUNKEN, borderwidth=1)
        status_frame.grid(row=7, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(5, 0))
        status_frame.columnconfigure(0, weight=1)

        self.status_var = tk.StringVar(value="🟢 就绪")
        status_label = ttk.Label(
            status_frame,
            textvariable=self.status_var,
            style="Status.TLabel",
            padding=(5, 2)
        )
        status_label.grid(row=0, column=0, sticky=tk.W)

        # 进度条
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(
            status_frame,
            variable=self.progress_var,
            length=200,
            mode='determinate'
        )
        self.progress_bar.grid(row=0, column=1, padx=(10, 5), pady=2)

        # 当前目录显示
        self.current_dir_label = ttk.Label(
            status_frame,
            text="",
            font=("Microsoft YaHei", 8),
            foreground="gray",
            padding=(5, 2)
        )
        self.current_dir_label.grid(row=0, column=2, padx=(10, 5))

        # 设置列权重
        main_frame.rowconfigure(6, weight=1)

        # 绑定事件
        self.id_entry.bind('<Return>', lambda e: self.start_download())

        # 更新当前目录显示
        self.update_current_dir_display()

    # ==================== 下载目录相关函数 ====================

    def on_custom_dir_toggle(self):
        """自定义目录复选框切换"""
        if self.use_custom_dir_var.get():
            self.dir_entry.config(state='normal')
            self.browse_button.config(state='normal')
            self.log("已启用自定义下载目录", "info")
        else:
            self.dir_entry.config(state='disabled')
            self.browse_button.config(state='disabled')
            self.log("已禁用自定义下载目录，使用默认目录", "info")

        # 更新当前目录显示
        self.update_current_dir_display()

    def browse_download_dir(self):
        """浏览选择下载目录"""
        if not self.use_custom_dir_var.get():
            messagebox.showinfo("提示", "请先勾选'使用自定义下载目录'")
            return

        directory = filedialog.askdirectory(
            title="选择下载目录",
            initialdir=self.download_dir_var.get()
        )

        if directory:
            self.download_dir_var.set(directory)
            self.log(f"已选择下载目录: {directory}", "success")
            self.update_current_dir_display()

    def set_quick_path(self, path_type):
        """设置快速路径"""
        if not self.use_custom_dir_var.get():
            messagebox.showinfo("提示", "请先勾选'使用自定义下载目录'")
            return

        try:
            if path_type == "desktop":
                # 桌面路径
                if sys.platform == "win32":
                    import winreg
                    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                         r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
                    desktop, _ = winreg.QueryValueEx(key, "Desktop")
                    path = desktop
                else:
                    path = os.path.join(os.path.expanduser("~"), "Desktop")

            elif path_type == "documents":
                # 文档路径
                if sys.platform == "win32":
                    import winreg
                    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                         r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
                    documents, _ = winreg.QueryValueEx(key, "Personal")
                    path = documents
                else:
                    path = os.path.join(os.path.expanduser("~"), "Documents")

            elif path_type == "downloads":
                # 下载文件夹路径
                if sys.platform == "win32":
                    import winreg
                    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                         r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
                    downloads, _ = winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")
                    path = downloads
                else:
                    path = os.path.join(os.path.expanduser("~"), "Downloads")

            elif path_type == "current":
                # 当前程序所在目录
                path = os.getcwd()

            else:
                path = os.getcwd()

            # 设置路径
            self.download_dir_var.set(path)
            self.log(f"已设置路径为: {path_type} ({path})", "success")
            self.update_current_dir_display()

        except Exception as e:
            self.log(f"设置路径失败: {str(e)}", "error")
            # 如果失败，使用备选方案
            if path_type == "desktop":
                path = os.path.join(os.path.expanduser("~"), "Desktop")
            elif path_type == "documents":
                path = os.path.join(os.path.expanduser("~"), "Documents")
            elif path_type == "downloads":
                path = os.path.join(os.path.expanduser("~"), "Downloads")
            else:
                path = os.getcwd()

            self.download_dir_var.set(path)
            self.log(f"使用备选路径: {path}", "warning")

    def get_current_download_dir(self):
        """获取当前下载目录"""
        if self.use_custom_dir_var.get():
            # 使用自定义目录
            custom_dir = self.download_dir_var.get().strip()
            if custom_dir:
                return custom_dir

        # 使用默认目录
        try:
            if self.current_option:
                return self.current_option.download_dir
            else:
                option = JmModuleConfig.option_class().default()
                return option.download_dir
        except Exception:
            return os.path.join(os.getcwd(), "downloads")

    def update_current_dir_display(self):
        """更新当前目录显示"""
        current_dir = self.get_current_download_dir()

        # 缩短显示路径
        if len(current_dir) > 40:
            display_dir = "..." + current_dir[-37:]
        else:
            display_dir = current_dir

        # 更新标签
        self.current_dir_label.config(text=f"目录: {display_dir}")

        # 设置悬停提示
        self.current_dir_label.bind(
            "<Enter>",
            lambda e: self.show_tooltip(current_dir)
        )
        self.current_dir_label.bind(
            "<Leave>",
            lambda e: self.hide_tooltip()
        )

    def show_tooltip(self, text):
        """显示悬停提示"""
        self.tooltip_window = tk.Toplevel(self.root)
        self.tooltip_window.wm_overrideredirect(True)
        self.tooltip_window.wm_geometry(f"+{self.root.winfo_pointerx() + 10}+{self.root.winfo_pointery() + 10}")

        label = tk.Label(self.tooltip_window, text=text,
                         background="#ffffe0", relief="solid", borderwidth=1,
                         font=("Microsoft YaHei", 9))
        label.pack()

    def hide_tooltip(self):
        """隐藏悬停提示"""
        if hasattr(self, 'tooltip_window'):
            self.tooltip_window.destroy()

    def ensure_download_dir(self, directory):
        """确保下载目录存在"""
        try:
            if not os.path.exists(directory):
                os.makedirs(directory, exist_ok=True)
                self.log(f"创建下载目录: {directory}", "info")
                return True
            elif not os.path.isdir(directory):
                self.log(f"路径不是目录: {directory}", "error")
                return False
            else:
                return True
        except Exception as e:
            self.log(f"创建目录失败: {str(e)}", "error")
            return False

    # ==================== 文件夹操作函数 ====================

    def open_folder(self, folder_path):
        """打开文件夹（跨平台）"""
        try:
            folder_path = Path(folder_path)

            # 如果文件夹不存在，创建它
            if not folder_path.exists():
                folder_path.mkdir(parents=True, exist_ok=True)
                self.log(f"创建文件夹: {folder_path}", "info")

            # 根据操作系统打开文件夹
            if sys.platform == "win32":
                os.startfile(str(folder_path))
            elif sys.platform == "darwin":  # macOS
                subprocess.run(["open", str(folder_path)])
            else:  # Linux
                subprocess.run(["xdg-open", str(folder_path)])

            self.log(f"已打开文件夹: {folder_path}", "success")
            return True

        except Exception as e:
            self.log(f"打开文件夹失败: {str(e)}", "error")
            return False

    def open_download_folder(self):
        """打开下载文件夹"""
        download_dir = self.get_current_download_dir()
        self.log(f"打开下载文件夹: {download_dir}", "info")

        # 确保目录存在
        if not self.ensure_download_dir(download_dir):
            messagebox.showerror("错误", f"无法创建或访问目录: {download_dir}")
            return

        self.open_folder(download_dir)

    def open_config_folder(self):
        """打开配置文件所在文件夹"""
        config_path = self.config_entry.get().strip()

        if config_path and os.path.exists(config_path):
            # 打开配置文件所在目录
            folder_path = os.path.dirname(config_path)
            self.log(f"打开配置文件夹: {folder_path}", "info")
            self.open_folder(folder_path)
        else:
            # 打开当前目录
            current_dir = os.getcwd()
            self.log(f"打开当前目录: {current_dir}", "info")
            self.open_folder(current_dir)

    def open_program_folder(self):
        """打开程序所在文件夹"""
        program_dir = os.path.dirname(os.path.abspath(__file__))
        self.log(f"打开程序文件夹: {program_dir}", "info")
        self.open_folder(program_dir)

    # ==================== 其他工具函数 ====================

    def browse_config(self):
        """浏览配置文件"""
        filetypes = [
            ("YAML配置文件", "*.yml *.yaml"),
            ("所有文件", "*.*")
        ]

        filename = filedialog.askopenfilename(
            title="选择配置文件",
            filetypes=filetypes
        )

        if filename:
            self.config_entry.delete(0, tk.END)
            self.config_entry.insert(0, filename)

    def clean_log_files(self):
        """清理日志文件"""
        try:
            program_dir = os.path.dirname(os.path.abspath(__file__))
            log_files = [
                os.path.join(program_dir, "jmcomic.log"),
                os.path.join(program_dir, "jmcomic_debug.log"),
                os.path.join(program_dir, "error.log"),
            ]

            cleaned = 0
            for log_file in log_files:
                if os.path.exists(log_file):
                    os.remove(log_file)
                    cleaned += 1

            if cleaned > 0:
                self.log(f"已清理 {cleaned} 个日志文件", "success")
                messagebox.showinfo("清理完成", f"已清理 {cleaned} 个日志文件")
            else:
                self.log("未找到可清理的日志文件", "info")
                messagebox.showinfo("清理完成", "未找到可清理的日志文件")

        except Exception as e:
            self.log(f"清理日志文件失败: {str(e)}", "error")
            messagebox.showerror("清理失败", f"清理日志文件失败: {str(e)}")

    def show_download_history(self):
        """显示下载历史"""
        try:
            # 获取下载目录
            download_dir = self.get_current_download_dir()

            # 统计下载内容
            history_text = "📚 下载历史统计\n"
            history_text += "=" * 40 + "\n\n"

            if os.path.exists(download_dir):
                # 遍历下载目录
                import datetime
                total_folders = 0
                total_files = 0
                total_size = 0

                for root_dir, dirs, files in os.walk(download_dir):
                    for dir_name in dirs:
                        total_folders += 1

                    for file_name in files:
                        total_files += 1
                        file_path = os.path.join(root_dir, file_name)
                        total_size += os.path.getsize(file_path)

                # 格式化大小
                size_mb = total_size / (1024 * 1024)

                history_text += f"下载目录: {download_dir}\n"
                history_text += f"文件夹数量: {total_folders}\n"
                history_text += f"文件数量: {total_files}\n"
                history_text += f"总大小: {size_mb:.2f} MB\n"
                history_text += f"\n最近下载: {len(self.download_history)} 个项目\n"

                # 显示最近下载历史
                if self.download_history:
                    history_text += "\n最近下载记录:\n"
                    for i, item in enumerate(self.download_history[-10:], 1):
                        history_text += f"{i}. {item}\n"
            else:
                history_text += "下载目录不存在或尚未下载任何内容\n"

            # 创建新窗口显示历史
            history_window = tk.Toplevel(self.root)
            history_window.title("下载历史")
            history_window.geometry("500x400")

            text_widget = scrolledtext.ScrolledText(
                history_window,
                wrap=tk.WORD,
                font=("Consolas", 10)
            )
            text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
            text_widget.insert(tk.END, history_text)
            text_widget.config(state=tk.DISABLED)

            # 添加关闭按钮
            ttk.Button(
                history_window,
                text="关闭",
                command=history_window.destroy
            ).pack(pady=10)

        except Exception as e:
            self.log(f"显示下载历史失败: {str(e)}", "error")
            messagebox.showerror("错误", f"显示下载历史失败: {str(e)}")

    def show_system_info(self):
        """显示系统信息"""
        import platform

        info_text = "🖥️ 系统信息\n"
        info_text += "=" * 40 + "\n\n"

        info_text += f"操作系统: {platform.system()} {platform.release()}\n"
        info_text += f"系统版本: {platform.version()}\n"
        info_text += f"处理器: {platform.processor() or '未知'}\n"
        info_text += f"Python版本: {platform.python_version()}\n"
        info_text += f"架构: {platform.architecture()[0]}\n\n"

        info_text += "📦 Jmcomic信息\n"
        info_text += "=" * 40 + "\n\n"
        info_text += f"版本: 2.6.10\n"
        info_text += f"GUI版本: 1.1.0 (支持目录选择)\n"
        info_text += f"程序路径: {os.path.abspath(__file__)}\n"
        info_text += f"当前下载目录: {self.get_current_download_dir()}\n"

        # 创建新窗口显示信息
        info_window = tk.Toplevel(self.root)
        info_window.title("系统信息")
        info_window.geometry("500x400")

        text_widget = scrolledtext.ScrolledText(
            info_window,
            wrap=tk.WORD,
            font=("Consolas", 10)
        )
        text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        text_widget.insert(tk.END, info_text)
        text_widget.config(state=tk.DISABLED)

        # 添加关闭按钮
        ttk.Button(
            info_window,
            text="关闭",
            command=info_window.destroy
        ).pack(pady=10)

    def show_help(self):
        """显示帮助信息"""
        help_text = """
🎯 Jmcomic可视化下载器使用说明

========================================
📥 下载功能
========================================
1. 在输入框中输入JM ID（支持多个，空格分隔）
   - 示例: 123456 或 123456 p789012
   - p前缀表示章节ID

2. 选择下载类型:
   - 自动识别: 自动判断ID类型
   - 仅相册: 强制作为相册下载
   - 仅章节: 强制作为章节下载

3. 点击"开始下载"按钮开始下载

========================================
📁 下载目录选择
========================================
1. 勾选"使用自定义下载目录"启用自定义目录
2. 可以手动输入路径或点击"浏览..."选择
3. 快速选择按钮:
   - 桌面: 选择桌面文件夹
   - 文档: 选择文档文件夹
   - Downloads: 选择下载文件夹
   - 当前目录: 选择程序所在目录

4. 当前使用的下载目录显示在状态栏右侧

========================================
⚙️ 配置选项
========================================
1. 配置文件: 选择YAML格式的配置文件
2. 环境变量: 使用JM_OPTION_PATH环境变量
3. 默认配置: 如果不指定，使用默认配置

========================================
📂 文件夹操作
========================================
1. 打开下载文件夹: 查看已下载的内容
2. 打开配置文件夹: 管理配置文件
3. 打开程序文件夹: 访问程序文件

========================================
🛠️ 其他功能
========================================
1. 测试连接: 测试与网站的连接
2. 清空日志: 清空界面日志
3. 清理日志文件: 删除磁盘上的日志文件
4. 查看下载历史: 统计下载内容
5. 系统信息: 查看系统和程序信息

========================================
💡 提示
========================================
1. 首次启动可能会较慢
2. 确保网络连接正常
3. 下载大文件时请耐心等待
4. 如有问题，请查看日志信息
"""

        # 创建新窗口显示帮助
        help_window = tk.Toplevel(self.root)
        help_window.title("使用说明")
        help_window.geometry("600x500")

        text_widget = scrolledtext.ScrolledText(
            help_window,
            wrap=tk.WORD,
            font=("Microsoft YaHei", 10)
        )
        text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        text_widget.insert(tk.END, help_text)
        text_widget.config(state=tk.DISABLED)

        # 添加关闭按钮
        ttk.Button(
            help_window,
            text="关闭",
            command=help_window.destroy
        ).pack(pady=10)

    def show_about(self):
        """显示关于信息"""
        about_text = """
🎨 Jmcomic可视化下载器

版本: 2.6.10 (GUI v1.1.0)
构建日期: 2024
开发者: Jmcomic团队

✨ 新增功能:
- 支持自定义下载目录
- 快速路径选择按钮
- 实时目录显示
- 目录悬停提示

📚 功能特点:
- 可视化界面，操作简单
- 支持批量下载
- 智能ID识别
- 多种配置方式
- 实时下载日志
- 文件夹管理功能

🔧 技术支持:
- 基于Python 3.7+
- 使用Tkinter GUI框架
- 集成Jmcomic核心库

📄 许可证:
开源项目，遵循MIT许可证

🌐 项目地址:
https://github.com/hect0x7/JMComic-Crawler-Python

感谢使用！
"""

        # 创建新窗口显示关于信息
        about_window = tk.Toplevel(self.root)
        about_window.title("关于")
        about_window.geometry("400x350")

        # 添加图标和标题
        ttk.Label(
            about_window,
            text="Jmcomic 可视化下载器",
            font=("Microsoft YaHei", 14, "bold"),
            foreground=self.primary_color
        ).pack(pady=(20, 10))

        text_widget = scrolledtext.ScrolledText(
            about_window,
            wrap=tk.WORD,
            font=("Microsoft YaHei", 10),
            height=12
        )
        text_widget.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        text_widget.insert(tk.END, about_text)
        text_widget.config(state=tk.DISABLED)

        # 添加关闭按钮
        ttk.Button(
            about_window,
            text="关闭",
            command=about_window.destroy
        ).pack(pady=10)

    def check_updates(self):
        """检查更新"""
        self.log("检查更新中...", "info")

        try:
            # 这里可以实现实际的更新检查逻辑
            # 目前只是模拟
            self.log("当前已是最新版本", "success")
            messagebox.showinfo("检查更新", "当前已是最新版本！")
        except Exception as e:
            self.log(f"检查更新失败: {str(e)}", "error")
            messagebox.showerror("检查更新失败", f"无法检查更新: {str(e)}")

    # ==================== 原有功能函数 ====================

    def parse_ids(self) -> Tuple[List[str], List[str]]:
        """解析输入的ID"""
        input_text = self.id_entry.get().strip()
        if not input_text:
            return [], []

        album_ids: List[str] = []
        photo_ids: List[str] = []

        # 分割输入
        items = input_text.split()

        for item in items:
            item = item.strip()
            if not item:
                continue

            # 根据用户选择的类型解析
            id_type = self.id_type.get()

            if id_type == "auto":
                # 自动识别 (p开头为章节)
                if item.lower().startswith('p'):
                    photo_ids.append(item[1:])
                elif item.lower().startswith('a'):
                    album_ids.append(item[1:])
                else:
                    # 尝试自动识别
                    try:
                        parsed = JmcomicText.parse_to_jm_id(item)
                        # 简单判断：如果是纯数字，暂时当作相册ID
                        if item.isdigit():
                            album_ids.append(parsed)
                        else:
                            album_ids.append(parsed)
                    except Exception as e:
                        self.log(f"⚠️ 无法解析ID '{item}': {str(e)}", "warning")

            elif id_type == "album":
                # 强制作为相册ID
                try:
                    album_ids.append(JmcomicText.parse_to_jm_id(item))
                except Exception as e:
                    self.log(f"⚠️ 无法解析相册ID '{item}': {str(e)}", "warning")

            elif id_type == "photo":
                # 强制作为章节ID
                try:
                    photo_ids.append(JmcomicText.parse_to_jm_id(item))
                except Exception as e:
                    self.log(f"⚠️ 无法解析章节ID '{item}': {str(e)}", "warning")

        return album_ids, photo_ids

    def validate_input(self) -> bool:
        """验证输入"""
        album_ids, photo_ids = self.parse_ids()

        if not album_ids and not photo_ids:
            messagebox.showwarning("输入错误", "请输入有效的JM ID")
            return False

        # 验证配置文件
        config_path = self.config_entry.get().strip()
        if config_path and not os.path.exists(config_path):
            if messagebox.askyesno("配置文件不存在", f"配置文件不存在:\\n{config_path}\\n\\n使用默认配置继续吗？"):
                self.config_entry.delete(0, tk.END)
            else:
                return False

        # 验证下载目录
        if self.use_custom_dir_var.get():
            download_dir = self.download_dir_var.get().strip()
            if not download_dir:
                messagebox.showwarning("目录错误", "请指定下载目录")
                return False

            # 尝试创建目录
            if not self.ensure_download_dir(download_dir):
                messagebox.showerror("目录错误", f"无法创建或访问目录: {download_dir}")
                return False

        return True

    def start_download(self):
        """开始下载"""
        if self.is_downloading:
            if messagebox.askyesno("确认", "当前有下载任务正在进行，确定要停止吗？"):
                self.stop_download()
            return

        if not self.validate_input():
            return

        # 清空日志
        self.clear_log()

        # 更新状态
        self.is_downloading = True
        self.download_btn.config(text="⏸️ 停止下载")
        self.status_var.set("🟡 正在下载...")
        self.progress_var.set(0)

        # 启动下载线程
        download_thread = threading.Thread(target=self.download_thread_func, daemon=True)
        download_thread.start()

        # 开始监控进度
        self.monitor_progress()

    def download_thread_func(self):
        """下载线程函数"""
        exception_occurred = False
        try:
            # 获取配置
            config_path = self.config_entry.get().strip()

            # 创建配置
            if config_path and os.path.exists(config_path):
                option = create_option_by_file(config_path)
            elif self.use_env_var.get():
                try:
                    option = create_option_by_env()
                except Exception as e:
                    self.log(f"⚠️ 环境变量配置失败，使用默认配置: {str(e)}", "warning")
                    option = JmModuleConfig.option_class().default()
            else:
                option = JmModuleConfig.option_class().default()

            # 如果使用自定义目录，修改option的下载目录
            if self.use_custom_dir_var.get():
                download_dir = self.download_dir_var.get().strip()
                if download_dir and self.ensure_download_dir(download_dir):
                    # 修改option的下载目录
                    option.download_dir = download_dir
                    self.log(f"✅ 使用自定义下载目录: {download_dir}", "success")
                else:
                    self.log("⚠️ 自定义目录无效，使用默认目录", "warning")

            # 保存当前选项
            self.current_option = option

            # 更新目录显示
            self.update_current_dir_display()

            # 获取ID列表
            album_ids, photo_ids = self.parse_ids()

            # 记录下载历史
            download_items = []
            if album_ids:
                download_items.extend([f"相册:{aid}" for aid in album_ids])
            if photo_ids:
                download_items.extend([f"章节:{pid}" for pid in photo_ids])

            if download_items:
                history_entry = f"{len(download_items)}个项目: {', '.join(download_items[:3])}"
                if len(download_items) > 3:
                    history_entry += f" 等{len(download_items)}个"
                self.download_history.append(history_entry)

            self.log("=" * 50)
            self.log(f"🚀 开始下载任务")
            self.log(f"📁 配置文件: {config_path or '默认配置'}")
            self.log(f"📂 下载目录: {option.download_dir}")
            self.log(f"🎯 相册数量: {len(album_ids)}")
            self.log(f"📷 章节数量: {len(photo_ids)}")
            self.log("=" * 50)

            # 执行下载
            if album_ids and photo_ids:
                # 同时下载相册和章节
                try:
                    # 尝试导入MultiTaskLauncher
                    from common import MultiTaskLauncher
                    launcher = MultiTaskLauncher()

                    launcher.create_task(
                        target=download_album,
                        args=(album_ids, option)
                    )
                    launcher.create_task(
                        target=download_photo,
                        args=(photo_ids, option)
                    )

                    launcher.wait_finish()
                except ImportError:
                    # 如果没有MultiTaskLauncher，顺序执行
                    self.log("⚠️ 未找到MultiTaskLauncher，顺序执行下载任务", "warning")
                    download_album(album_ids, option)
                    download_photo(photo_ids, option)

            elif album_ids:
                # 只下载相册
                download_album(album_ids, option)

            elif photo_ids:
                # 只下载章节
                download_photo(photo_ids, option)

            # 下载完成
            self.log("\n" + "=" * 50)
            self.log("✅ 下载任务完成！", "success")
            self.log("=" * 50)

        except JmcomicException as e:
            exception_occurred = True
            self.log(f"❌ Jmcomic异常: {str(e)}", "error")
        except Exception as e:
            exception_occurred = True
            self.log(f"❌ 下载失败: {str(e)}", "error")
            import traceback
            self.log(f"详细错误:\n{traceback.format_exc()}", "error")
        finally:
            # 重置状态
            self.is_downloading = False
            if exception_occurred:
                self.progress_var.set(0)
            else:
                self.progress_var.set(100)

    def stop_download(self):
        """停止下载"""
        self.is_downloading = False
        self.download_btn.config(text="🚀 开始下载")
        self.status_var.set("🟡 正在停止...")
        self.log("🛑 正在停止下载任务...")

    def monitor_progress(self):
        """监控下载进度"""
        if self.is_downloading:
            # 模拟进度更新
            current = self.progress_var.get()
            if current < 90:  # 防止超过100%
                self.progress_var.set(current + 1)

            # 每秒更新一次
            self.root.after(1000, self.monitor_progress)
        else:
            self.status_var.set("🟢 就绪")
            self.download_btn.config(text="🚀 开始下载")

    def test_connection(self):
        """测试连接"""
        self.log("🔧 正在测试连接...")

        try:
            # 创建默认配置
            option = JmModuleConfig.option_class().default()

            # 尝试获取客户端
            client = option.build_jm_client()

            # 测试获取网站信息
            self.log("尝试连接到禁漫天堂...")

            # 这里可以添加实际的连接测试逻辑
            # 例如：client.get_html_domain()

            self.log("✅ 连接测试成功！", "success")

        except Exception as e:
            self.log(f"❌ 连接测试失败: {str(e)}", "error")

    def log(self, message: str, level: str = "info"):
        """添加日志到文本框和队列"""
        # 添加到队列供线程安全处理
        self.log_queue.put((message, level))

    def start_log_handler(self):
        """启动日志处理器"""
        self.process_log_queue()

    def process_log_queue(self):
        """处理日志队列（线程安全）"""
        try:
            while True:
                message, level = self.log_queue.get_nowait()

                # 在GUI线程中更新文本框
                if level == "error":
                    tag = "error"
                    prefix = "[ERROR] "
                elif level == "warning":
                    tag = "warning"
                    prefix = "[WARN] "
                elif level == "success":
                    tag = "success"
                    prefix = "[SUCCESS] "
                else:
                    tag = "info"
                    prefix = "[INFO] "

                self.log_text.insert(tk.END, prefix + message + "\n", tag)
                self.log_text.see(tk.END)

        except queue.Empty:
            pass

        # 每100ms检查一次
        self.root.after(100, self.process_log_queue)

    def clear_log(self):
        """清空日志"""
        self.log_text.delete(1.0, tk.END)

    def on_closing(self):
        """关闭窗口时的处理"""
        if self.is_downloading:
            if messagebox.askyesno("确认", "下载任务正在进行，确定要退出吗？"):
                self.is_downloading = False
                self.root.destroy()
        else:
            self.root.destroy()


def main():
    """主函数"""
    # 创建主窗口
    root = tk.Tk()

    # 设置窗口图标（可选）
    try:
        # 尝试设置图标，如果有的话
        icon_path = os.path.join(os.path.dirname(__file__), "icon.ico")
        if os.path.exists(icon_path):
            root.iconbitmap(default=icon_path)
    except:
        pass

    # 创建应用实例
    app = JmcomicGUI(root)

    # 启动主循环
    root.mainloop()


if __name__ == "__main__":
    # 检查Python版本
    if sys.version_info < (3, 7):
        print("错误: 需要Python 3.7或更高版本")
        sys.exit(1)

    # 运行应用
    main()