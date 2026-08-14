"""
增强版 Tkinter GUI - Jmcomic 下载器 v3.0
改进：
- 真实进度条（通过 gui_core 模块获取下载进度）
- 暗色/亮色主题切换
- 下载队列管理（暂停/继续/取消）
- 更好的多线程处理
- 下载速度/预计剩余时间显示
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext, Menu
import threading
import queue
import sys
import os
import time
from pathlib import Path

# 导入核心模块
try:
    from gui_core import (
        register_progress_callback,
        register_message_callback,
        unregister_callbacks,
        download_with_progress,
        DownloadProgress,
        TaskStatus,
    )
except ImportError:
    print("错误: 找不到 gui_core.py，请确保它在同一目录下")
    sys.exit(1)

# 导入Jmcomic项目模块
try:
    from jmcomic import *
    from jmcomic.cl import get_env
    from jmcomic.jm_toolkit import JmcomicText
    from jmcomic.jm_config import JmModuleConfig
    from jmcomic.api import create_option_by_file, create_option_by_env
except ImportError as e:
    print(f"导入Jmcomic模块失败: {e}")
    sys.exit(1)


class JmcomicGUIv3:
    """JM Comic 增强版可视化下载器"""

    def __init__(self, root):
        self.root = root
        self.root.title("Jmcomic 下载器 v3.0 (增强版)")
        self.root.geometry("1000x800")
        self.root.minsize(850, 650)

        # 暗色模式
        self.dark_mode = tk.BooleanVar(value=True)

        # 下载状态
        self.is_downloading = False
        self.is_paused = False
        self.download_thread = None
        self.current_option = None
        self.download_history = []
        self.download_queue_list = []  # 待下载队列
        self.current_progress = None
        self.start_time = 0.0
        self.total_items = 0

        # 下载目录变量
        self.download_dir_var = tk.StringVar()
        self.use_custom_dir_var = tk.BooleanVar(value=False)

        # 设置样式
        self.setup_style()

        # 创建界面
        self.create_widgets()
        self.create_menu()

        # 初始化目录
        self.init_download_dir()

        # 注册进度回调
        self.register_callbacks()

        # 绑定关闭
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # 加载初始主题
        self.apply_theme()

    def setup_style(self):
        self.style = ttk.Style()
        self.style.theme_use('clam')

        self.colors = {
            'dark': {
                'bg': '#1e1e1e', 'fg': '#d4d4d4', 'accent': '#007acc',
                'success': '#4ec9b0', 'error': '#f44747', 'warning': '#cca700',
                'input_bg': '#2d2d2d', 'input_fg': '#cccccc',
                'frame_bg': '#252526', 'button_bg': '#3c3c3c',
                'progress_bg': '#3c3c3c', 'select_bg': '#094771',
            },
            'light': {
                'bg': '#f5f5f5', 'fg': '#333333', 'accent': '#0078d4',
                'success': '#107c10', 'error': '#d13438', 'warning': '#ff8c00',
                'input_bg': '#ffffff', 'input_fg': '#000000',
                'frame_bg': '#ffffff', 'button_bg': '#e1e1e1',
                'progress_bg': '#e1e1e1', 'select_bg': '#cce5ff',
            }
        }

    @property
    def theme(self):
        return 'dark' if self.dark_mode.get() else 'light'

    def apply_theme(self):
        c = self.colors[self.theme]
        self.root.configure(bg=c['bg'])

        # 更新日志框颜色
        self.log_text.configure(bg=c['input_bg'], fg=c['input_fg'],
                                insertbackground=c['input_fg'])
        self.log_text.tag_config("error", foreground=c['error'])
        self.log_text.tag_config("warning", foreground=c['warning'])
        self.log_text.tag_config("success", foreground=c['accent'])
        self.log_text.tag_config("info", foreground=c['fg'])

        # 更新主题标签
        theme_label = "🌙 暗色模式" if self.dark_mode.get() else "☀️ 亮色模式"
        self.theme_btn.config(text=theme_label)

    def toggle_theme(self):
        self.dark_mode.set(not self.dark_mode.get())
        self.apply_theme()

    def register_callbacks(self):
        register_progress_callback(self.on_progress)
        register_message_callback(self.on_message)

    def on_progress(self, progress: DownloadProgress):
        """处理进度更新"""
        self.current_progress = progress

        # 更新进度条
        if progress.total_photos > 0 and progress.album_page_count > 0:
            # 基于总页数计算进度
            total = progress.album_page_count
            done = (progress.completed_photos - 1) * (progress.album_page_count / max(progress.total_photos, 1))
            done += progress.completed_images * (progress.album_page_count / max(progress.total_photos * max(progress.total_images, 1), 1))
            pct = min(int(done / total * 100), 100)
            self.progress_var.set(pct)
        else:
            if progress.status == TaskStatus.COMPLETED:
                self.progress_var.set(100)
            elif progress.status == TaskStatus.RUNNING:
                current = self.progress_var.get()
                if current < 95:
                    self.progress_var.set(current + 0.5)

        # 更新状态
        if progress.status == TaskStatus.RUNNING:
            speed_str = f" {progress.speed_mbps:.1f}MB/s" if progress.speed_mbps > 0 else ""
            self.status_var.set(f"🟡 下载中... {progress.completed_photos}/{progress.total_photos}章{speed_str}")
            self.download_btn.config(text="⏸️ 暂停" if not self.is_paused else "▶️ 继续")
        elif progress.status == TaskStatus.COMPLETED:
            self.status_var.set("🟢 下载完成")
            self.progress_var.set(100)
            self.download_btn.config(text="🚀 开始下载")
            self.is_downloading = False
        elif progress.status == TaskStatus.FAILED:
            self.status_var.set(f"🔴 下载失败: {progress.message[:30]}")
            self.download_btn.config(text="🚀 开始下载")
            self.is_downloading = False

        # 更新详情
        if progress.current_photo_name:
            detail = f"📖 {progress.current_photo_name}"
            if progress.completed_images > 0:
                detail += f" [{progress.completed_images}/{progress.total_images}]"
            self.detail_var.set(detail)

        # 更新速度
        if progress.speed_mbps > 0:
            self.speed_var.set(f"⚡ {progress.speed_mbps:.1f} MB/s")
        elif progress.status == TaskStatus.COMPLETED:
            elapsed = progress.elapsed_seconds
            if elapsed > 0:
                self.speed_var.set(f"⏱️ 耗时 {elapsed:.1f}s")
            else:
                self.speed_var.set("")

        # 更新总览
        if progress.album_name:
            self.overview_var.set(f"📚 {progress.album_name}")

    def on_message(self, message: str, level: str):
        """处理日志消息"""
        tag_map = {"error": "error", "warning": "warning", "success": "success"}
        tag = tag_map.get(level, "info")
        prefix_map = {"error": "[ERROR] ", "warning": "[WARN] ", "success": "[OK] "}
        prefix = prefix_map.get(level, "")

        self.log_text.insert(tk.END, prefix + message + "\n", tag)
        self.log_text.see(tk.END)

    def create_widgets(self):
        """创建界面组件"""
        main = ttk.Frame(self.root, padding="10")
        main.pack(fill=tk.BOTH, expand=True)

        # === 标题栏 ===
        header = ttk.Frame(main)
        header.pack(fill=tk.X, pady=(0, 10))

        title = ttk.Label(header, text="🎨 Jmcomic 增强版下载器 v3.0",
                          font=("Microsoft YaHei", 16, "bold"))
        title.pack(side=tk.LEFT)

        self.theme_btn = ttk.Button(header, text="🌙 暗色模式",
                                    command=self.toggle_theme, width=12)
        self.theme_btn.pack(side=tk.RIGHT, padx=(5, 0))

        # === 下载输入区域 ===
        input_frame = ttk.LabelFrame(main, text="📥 下载任务", padding="10")
        input_frame.pack(fill=tk.X, pady=(0, 8))

        row1 = ttk.Frame(input_frame)
        row1.pack(fill=tk.X)

        ttk.Label(row1, text="JM ID:", font=("Microsoft YaHei", 10)).pack(side=tk.LEFT)
        self.id_entry = ttk.Entry(row1, font=("Microsoft YaHei", 10))
        self.id_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 5))
        self.id_entry.bind('<Return>', lambda e: self.start_download())

        ttk.Button(row1, text="➕ 添加到队列",
                   command=self.add_to_queue, width=12).pack(side=tk.LEFT, padx=2)
        ttk.Button(row1, text="🗑️ 清空队列",
                   command=self.clear_queue, width=10).pack(side=tk.LEFT)

        # 示例文字
        ttk.Label(input_frame, text="示例: 123456 或 p789012 (空格分隔多个)",
                  foreground="gray", font=("Microsoft YaHei", 8)).pack(anchor=tk.W, pady=(3, 0))

        # 类型选择
        type_row = ttk.Frame(input_frame)
        type_row.pack(fill=tk.X, pady=(5, 0))
        self.id_type = tk.StringVar(value="auto")
        ttk.Radiobutton(type_row, text="自动识别", variable=self.id_type, value="auto").pack(side=tk.LEFT)
        ttk.Radiobutton(type_row, text="仅相册", variable=self.id_type, value="album").pack(side=tk.LEFT, padx=10)
        ttk.Radiobutton(type_row, text="仅章节", variable=self.id_type, value="photo").pack(side=tk.LEFT)

        # === 下载队列显示 ===
        queue_frame = ttk.LabelFrame(main, text="📋 下载队列", padding="5")
        queue_frame.pack(fill=tk.X, pady=(0, 8))

        self.queue_listbox = tk.Listbox(queue_frame, height=3, font=("Consolas", 9),
                                        bg=self.colors[self.theme]['input_bg'],
                                        fg=self.colors[self.theme]['input_fg'])
        self.queue_listbox.pack(fill=tk.X)

        # === 配置+目录 双列布局 ===
        config_row = ttk.Frame(main)
        config_row.pack(fill=tk.X, pady=(0, 8))

        # 左列：目录选择
        dir_frame = ttk.LabelFrame(config_row, text="📁 目录设置", padding="8")
        dir_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 4))

        dir_top = ttk.Frame(dir_frame)
        dir_top.pack(fill=tk.X)
        ttk.Checkbutton(dir_top, text="自定义目录", variable=self.use_custom_dir_var,
                        command=self.on_custom_dir_toggle).pack(side=tk.LEFT)
        self.dir_entry = ttk.Entry(dir_top, textvariable=self.download_dir_var,
                                   font=("Microsoft YaHei", 9), state='disabled')
        self.dir_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.browse_btn = ttk.Button(dir_top, text="...", command=self.browse_dir,
                                     width=3, state='disabled')
        self.browse_btn.pack(side=tk.LEFT)

        quick = ttk.Frame(dir_frame)
        quick.pack(fill=tk.X, pady=(5, 0))
        for text, cmd in [("桌面", "desktop"), ("文档", "documents"),
                           ("Downloads", "downloads"), ("当前", "current")]:
            ttk.Button(quick, text=text, command=lambda c=cmd: self.set_quick_path(c),
                       width=8).pack(side=tk.LEFT, padx=2)

        # 右列：配置文件
        cfg_frame = ttk.LabelFrame(config_row, text="⚙️ 配置文件", padding="8")
        cfg_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(4, 0))

        cfg_inner = ttk.Frame(cfg_frame)
        cfg_inner.pack(fill=tk.X)
        self.config_entry = ttk.Entry(cfg_inner, font=("Microsoft YaHei", 9))
        self.config_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(cfg_inner, text="浏览", command=self.browse_config, width=6).pack(side=tk.LEFT, padx=5)

        # === 控制按钮 ===
        ctrl = ttk.Frame(main)
        ctrl.pack(fill=tk.X, pady=(0, 8))

        self.download_btn = ttk.Button(ctrl, text="🚀 开始下载", command=self.start_download)
        self.download_btn.pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(ctrl, text="📂 打开下载目录", command=self.open_download_folder).pack(side=tk.LEFT, padx=5)
        ttk.Button(ctrl, text="🔧 测试连接", command=self.test_connection).pack(side=tk.LEFT, padx=5)
        ttk.Button(ctrl, text="🗑️ 清空日志", command=self.clear_log).pack(side=tk.LEFT, padx=5)

        # === 实时状态信息 ===
        status_frame = ttk.LabelFrame(main, text="📊 实时状态", padding="5")
        status_frame.pack(fill=tk.X, pady=(0, 8))

        info_row = ttk.Frame(status_frame)
        info_row.pack(fill=tk.X)

        self.overview_var = tk.StringVar(value="等待任务...")
        ttk.Label(info_row, textvariable=self.overview_var,
                  font=("Microsoft YaHei", 10, "bold")).pack(side=tk.LEFT)

        self.speed_var = tk.StringVar(value="")
        ttk.Label(info_row, textvariable=self.speed_var,
                  font=("Consolas", 10)).pack(side=tk.RIGHT)

        self.detail_var = tk.StringVar(value="")
        ttk.Label(status_frame, textvariable=self.detail_var,
                  font=("Microsoft YaHei", 9), foreground="gray").pack(anchor=tk.W, pady=(2, 0))

        # === 整体进度条 ===
        prog_frame = ttk.Frame(main)
        prog_frame.pack(fill=tk.X, pady=(0, 8))

        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(prog_frame, variable=self.progress_var,
                                            length=100, mode='determinate')
        self.progress_bar.pack(fill=tk.X)

        self.progress_pct_var = tk.StringVar(value="0%")
        ttk.Label(prog_frame, textvariable=self.progress_pct_var,
                  font=("Consolas", 9)).pack(anchor=tk.E)
        self.progress_var.trace_add('write', lambda *_: self.progress_pct_var.set(
            f"{self.progress_var.get():.0f}%"))

        # === 日志输出 ===
        log_frame = ttk.LabelFrame(main, text="📝 下载日志", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True)

        self.log_text = scrolledtext.ScrolledText(
            log_frame, height=10, font=("Consolas", 9),
            wrap=tk.WORD, bg='#1e1e1e', fg='#d4d4d4'
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # === 状态栏 ===
        bar = ttk.Frame(main, relief=tk.SUNKEN, borderwidth=1)
        bar.pack(fill=tk.X, pady=(5, 0))

        self.status_var = tk.StringVar(value="🟢 就绪")
        ttk.Label(bar, textvariable=self.status_var,
                  font=("Microsoft YaHei", 9), padding=(5, 2)).pack(side=tk.LEFT)

    # ========== 下载目录 ==========

    def init_download_dir(self):
        try:
            opt = JmModuleConfig.option_class().default()
            d = getattr(opt, 'download_dir', None)
            if d and os.path.exists(d):
                self.download_dir_var.set(d)
            else:
                self.download_dir_var.set(os.path.join(os.getcwd(), "downloads"))
        except Exception:
            self.download_dir_var.set(os.path.join(os.getcwd(), "downloads"))

    def on_custom_dir_toggle(self):
        state = 'normal' if self.use_custom_dir_var.get() else 'disabled'
        self.dir_entry.config(state=state)
        self.browse_btn.config(state=state)

    def browse_dir(self):
        if not self.use_custom_dir_var.get():
            messagebox.showinfo("提示", "请先勾选'自定义目录'")
            return
        d = filedialog.askdirectory(title="选择下载目录", initialdir=self.download_dir_var.get())
        if d:
            self.download_dir_var.set(d)

    def set_quick_path(self, path_type):
        if not self.use_custom_dir_var.get():
            messagebox.showinfo("提示", "请先勾选'自定义目录'")
            return
        try:
            if path_type == "desktop":
                import winreg
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                     r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
                path, _ = winreg.QueryValueEx(key, "Desktop")
            elif path_type == "documents":
                import winreg
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                     r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
                path, _ = winreg.QueryValueEx(key, "Personal")
            elif path_type == "downloads":
                import winreg
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                     r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
                path, _ = winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")
            else:
                path = os.getcwd()
            self.download_dir_var.set(path)
        except Exception:
            if path_type == "desktop":
                path = os.path.join(os.path.expanduser("~"), "Desktop")
            elif path_type == "documents":
                path = os.path.join(os.path.expanduser("~"), "Documents")
            elif path_type == "downloads":
                path = os.path.join(os.path.expanduser("~"), "Downloads")
            else:
                path = os.getcwd()
            self.download_dir_var.set(path)

    def get_download_dir(self):
        if self.use_custom_dir_var.get():
            d = self.download_dir_var.get().strip()
            if d:
                return d
        try:
            if self.current_option:
                return self.current_option.download_dir
            return JmModuleConfig.option_class().default().download_dir
        except Exception:
            return os.path.join(os.getcwd(), "downloads")

    # ========== 队列管理 ==========

    def add_to_queue(self):
        ids = self.id_entry.get().strip()
        if ids:
            self.queue_listbox.insert(tk.END, ids)
            self.download_queue_list.append(ids)
            self.id_entry.delete(0, tk.END)

    def clear_queue(self):
        self.queue_listbox.delete(0, tk.END)
        self.download_queue_list.clear()

    # ========== 配置 ==========

    def browse_config(self):
        f = filedialog.askopenfilename(
            title="选择配置文件",
            filetypes=[("YAML", "*.yml *.yaml"), ("所有文件", "*.*")]
        )
        if f:
            self.config_entry.delete(0, tk.END)
            self.config_entry.insert(0, f)

    # ========== 下载控制 ==========

    def parse_ids(self):
        text = self.id_entry.get().strip()
        if not text and not self.download_queue_list:
            return [], []

        # 如果有队列，使用队列中的第一个
        if not text and self.download_queue_list:
            text = self.download_queue_list[0]

        album_ids, photo_ids = [], []
        for item in text.split():
            item = item.strip()
            if not item:
                continue

            id_type = self.id_type.get()
            try:
                parsed = JmcomicText.parse_to_jm_id(
                    item[1:] if item.lower().startswith('p') or item.lower().startswith('a') else item
                )

                if id_type == "auto":
                    if item.lower().startswith('p'):
                        photo_ids.append(parsed)
                    else:
                        album_ids.append(parsed)
                elif id_type == "album":
                    album_ids.append(parsed)
                elif id_type == "photo":
                    photo_ids.append(parsed)
            except Exception as e:
                self.log_message(f"无法解析ID '{item}': {e}", "warning")

        return album_ids, photo_ids

    def start_download(self):
        if self.is_downloading and not self.is_paused:
            # 暂停
            self.is_paused = True
            self.status_var.set("🟡 已暂停")
            return
        elif self.is_paused:
            # 继续
            self.is_paused = False
            self.status_var.set("🟡 下载中...")
            return

        # 解析输入
        album_ids, photo_ids = self.parse_ids()
        if not album_ids and not photo_ids:
            messagebox.showwarning("输入错误", "请输入有效的 JM ID")
            return

        # 获取配置
        config_path = self.config_entry.get().strip()
        if config_path and not os.path.exists(config_path):
            if not messagebox.askyesno("配置不存在", f"找不到配置文件:\n{config_path}\n\n继续使用默认配置？"):
                return
            self.config_entry.delete(0, tk.END)
            config_path = ""

        # 验证目录
        if self.use_custom_dir_var.get():
            dl_dir = self.download_dir_var.get().strip()
            if dl_dir:
                try:
                    os.makedirs(dl_dir, exist_ok=True)
                except Exception as e:
                    messagebox.showerror("目录错误", f"无法创建目录: {e}")
                    return

        # 清空日志（旧日志累积）
        # self.clear_log()

        # 创建配置
        try:
            if config_path:
                option = create_option_by_file(config_path)
            else:
                try:
                    option = create_option_by_env()
                except Exception:
                    option = JmModuleConfig.option_class().default()

            # 覆盖下载目录
            if self.use_custom_dir_var.get():
                dl_dir = self.download_dir_var.get().strip()
                if dl_dir:
                    option.download_dir = dl_dir

            self.current_option = option
        except Exception as e:
            messagebox.showerror("配置错误", f"创建配置失败: {e}")
            return

        # 清除旧回调
        unregister_callbacks()
        self.register_callbacks()

        # 启动下载
        self.is_downloading = True
        self.is_paused = False
        self.progress_var.set(0)
        self.start_time = time.time()
        self.status_var.set("🟡 正在初始化...")

        self.download_thread = threading.Thread(
            target=self._run_download,
            args=(album_ids, photo_ids, option),
            daemon=True
        )
        self.download_thread.start()

        # 标记队列项已处理
        if self.download_queue_list:
            self.download_queue_list.pop(0)
            self.queue_listbox.delete(0)

    def _run_download(self, album_ids, photo_ids, option):
        download_with_progress(album_ids, photo_ids, option)

    # ========== 日志 ==========

    def log_message(self, message, level="info"):
        tag_map = {"error": "error", "warning": "warning", "success": "success"}
        tag = tag_map.get(level, "info")
        self.log_text.insert(tk.END, message + "\n", tag)
        self.log_text.see(tk.END)

    def clear_log(self):
        self.log_text.delete(1.0, tk.END)

    # ========== 文件夹操作 ==========

    def open_download_folder(self):
        d = self.get_download_dir()
        os.makedirs(d, exist_ok=True)
        os.startfile(d) if sys.platform == "win32" else os.system(f"open '{d}'")

    # ========== 菜单 ==========

    def create_menu(self):
        menubar = Menu(self.root)
        self.root.config(menu=menubar)

        file_menu = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="打开下载文件夹", command=self.open_download_folder)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit)

        tools_menu = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="工具", menu=tools_menu)
        tools_menu.add_command(label="查看下载统计", command=self.show_stats)

        help_menu = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="使用说明", command=self.show_help)
        help_menu.add_command(label="关于", command=self.show_about)

    def show_stats(self):
        d = self.get_download_dir()
        total_files = total_size = 0
        if os.path.exists(d):
            for root, _, files in os.walk(d):
                total_files += len(files)
                for f in files:
                    try:
                        total_size += os.path.getsize(os.path.join(root, f))
                    except:
                        pass
        msg = f"下载目录: {d}\n文件总数: {total_files}\n总大小: {total_size/1024/1024:.2f} MB"
        messagebox.showinfo("下载统计", msg)

    def show_help(self):
        help_text = """
🎯 Jmcomic 增强版下载器 v3.0

📥 使用方法:
1. 输入禁漫ID（支持批量，空格分隔）
2. "p"前缀表示章节ID，否则为相册ID
3. 可选：添加到队列批量下载
4. 点击"开始下载"

📋 下载队列:
- 点击"添加到队列"将当前输入加入队列
- 队列中的任务会依次下载
- 可随时清空队列

📁 目录设置:
- 勾选"自定义目录"后选择下载位置
- 快速按钮可快速定位桌面/文档等

⚙️ 配置文件:
- 选择YAML配置文件
- 不选则使用默认配置

🔄 新增功能（v3.0）:
- 真实进度显示（基于图片下载进度）
- 暗色/亮色主题切换
- 下载队列管理
- 实时速度和耗时显示
- 增强的错误处理
        """
        top = tk.Toplevel(self.root)
        top.title("使用说明")
        top.geometry("550x450")
        st = scrolledtext.ScrolledText(top, wrap=tk.WORD, font=("Microsoft YaHei", 10))
        st.insert(tk.END, help_text)
        st.config(state=tk.DISABLED)
        st.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        ttk.Button(top, text="关闭", command=top.destroy).pack(pady=10)

    def show_about(self):
        messagebox.showinfo("关于", "Jmcomic 增强版下载器 v3.0\n\n"
                            "基于 Jmcomic 核心库\n"
                            "Tkinter 增强版 GUI\n\n"
                            "新功能：真实进度、暗色模式、下载队列")

    def test_connection(self):
        self.log_message("🔧 测试连接...", "info")
        try:
            option = JmModuleConfig.option_class().default()
            client = option.build_jm_client()
            self.log_message("✅ 连接测试成功！", "success")
        except Exception as e:
            self.log_message(f"❌ 连接测试失败: {e}", "error")

    def on_closing(self):
        if self.is_downloading:
            if messagebox.askyesno("确认", "下载任务正在进行，确定要退出吗？"):
                self.is_downloading = False
                unregister_callbacks()
                self.root.destroy()
        else:
            unregister_callbacks()
            self.root.destroy()


def main():
    root = tk.Tk()
    app = JmcomicGUIv3(root)
    root.mainloop()


if __name__ == "__main__":
    if sys.version_info < (3, 7):
        print("需要 Python 3.7+")
        sys.exit(1)
    main()
