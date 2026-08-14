# -*- coding: utf-8 -*-
"""
JMComic 图形化下载器
=====================
基于 jmcomic 库的 GUI 下载工具，支持:
  - 本子/章节批量下载
  - 实时进度显示
  - 可视化配置
  - 插件开关 (ZIP/PDF/登录/收藏导出等)
  - 单文件打包为 EXE

Python 依赖: pip install jmcomic
运行: python main_gui.py
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import threading
import queue
import os
import sys
import time
import traceback
import tempfile
from PIL import Image, ImageTk

# ── 导入 jmcomic ──────────────────────────────────────────
try:
    import jmcomic
    from jmcomic import (
        JmOption, JmModuleConfig, JmMagicConstants,
        download_album, download_photo, download_batch,
        create_option, create_option_by_file, create_option_by_str,
        JmDownloader, JmApiClient, JmHtmlClient,
        JmAlbumDetail, JmPhotoDetail, JmImageDetail,
        DirRule, jm_log, disable_jm_log,
        MultiTaskLauncher,
    )
except ImportError:
    messagebox.showerror("依赖缺失", "请先安装 jmcomic 库:\npip install jmcomic")
    sys.exit(1)


# ══════════════════════════════════════════════════════════════
# 主窗口
# ══════════════════════════════════════════════════════════════

class JmGuiApp:
    """JMComic 图形化下载器主类"""

    # ── 常量 ──────────────────────────────────────────────
    DEFAULT_GEOMETRY = "960x700"
    MIN_SIZE = (750, 500)

    def __init__(self, root: tk.Tk):
        self.root = root
        root.title(f"JMComic 下载器 v{jmcomic.__version__}")
        root.geometry(self.DEFAULT_GEOMETRY)
        root.minsize(*self.MIN_SIZE)

        # 状态变量
        self.log_queue = queue.Queue()          # 线程安全日志队列
        self.progress_queue = queue.Queue()     # 进度更新队列
        self.running = False                    # 是否有任务在运行
        self.stop_flag = threading.Event()      # 停止信号
        self._download_thread = None
        self._monitor_id = None                 # after ID

        # 统计
        self.stats = {
            "album_total": 0, "album_done": 0, "album_fail": 0,
            "photo_total": 0, "photo_done": 0,
            "image_total": 0, "image_done": 0,
            "start_time": None,
        }

        # 暗色主题色调
        self.COLORS = {
            "bg": "#1e1e2e", "fg": "#cdd6f4",
            "accent": "#89b4fa", "success": "#a6e3a1",
            "error": "#f38ba8", "warn": "#fab387",
            "frame_bg": "#181825", "input_bg": "#313244",
            "btn_bg": "#45475a", "btn_active": "#585b70",
        }

        # 设置整体风格
        self._setup_style()
        self._create_widgets()
        self._setup_logging()
        self._start_polling()

        # 窗口关闭处理
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── 样式 ──────────────────────────────────────────────
    def _setup_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass

        # TFrame
        style.configure("TFrame", background=self.COLORS["bg"])
        style.configure("Card.TFrame", background=self.COLORS["frame_bg"], relief="flat")
        style.configure("Dark.TFrame", background=self.COLORS["frame_bg"])

        # TLabel
        style.configure("TLabel", background=self.COLORS["bg"], foreground=self.COLORS["fg"])
        style.configure("Card.TLabel", background=self.COLORS["frame_bg"], foreground=self.COLORS["fg"])
        style.configure("Title.TLabel", font=("Microsoft YaHei", 13, "bold"), foreground=self.COLORS["accent"])
        style.configure("Status.TLabel", font=("Microsoft YaHei", 9), foreground="#6c7086")

        # TButton
        style.configure("TButton", font=("Microsoft YaHei", 10), padding=6)
        style.configure("Accent.TButton", font=("Microsoft YaHei", 10, "bold"))
        style.configure("Danger.TButton", font=("Microsoft YaHei", 10))

        # TEntry
        style.configure("TEntry", fieldbackground=self.COLORS["input_bg"],
                         foreground=self.COLORS["fg"], padding=4)

        # TCombobox
        style.configure("TCombobox", fieldbackground=self.COLORS["input_bg"],
                         foreground=self.COLORS["fg"])

        # TNotebook
        style.configure("TNotebook", background=self.COLORS["bg"])
        style.configure("TNotebook.Tab", font=("Microsoft YaHei", 10), padding=[20, 6])

        # TProgressbar
        style.configure("TProgressbar", thickness=8)

        # TLabelframe
        style.configure("TLabelframe", background=self.COLORS["bg"], foreground=self.COLORS["fg"])
        style.configure("TLabelframe.Label", background=self.COLORS["bg"], foreground=self.COLORS["fg"],
                         font=("Microsoft YaHei", 10, "bold"))

        # TCheckbutton
        style.configure("TCheckbutton", background=self.COLORS["bg"], foreground=self.COLORS["fg"])
        style.configure("Card.TCheckbutton", background=self.COLORS["frame_bg"], foreground=self.COLORS["fg"])

        # TScale
        style.configure("TScale", background=self.COLORS["bg"])

        self.root.configure(bg=self.COLORS["bg"])

    # ── 界面构建 ──────────────────────────────────────────
    def _create_widgets(self):
        """构建整个界面"""
        # 顶部标题栏
        header = tk.Frame(self.root, bg=self.COLORS["frame_bg"], height=50)
        header.pack(fill=tk.X, side=tk.TOP)
        header.pack_propagate(False)

        title_lbl = tk.Label(header, text="📚 JMComic 下载器",
                            font=("Microsoft YaHei", 16, "bold"),
                            fg=self.COLORS["accent"], bg=self.COLORS["frame_bg"])
        title_lbl.pack(side=tk.LEFT, padx=20, pady=8)

        self.status_label = tk.Label(header, text="就绪",
                                     font=("Microsoft YaHei", 10),
                                     fg="#6c7086", bg=self.COLORS["frame_bg"])
        self.status_label.pack(side=tk.RIGHT, padx=20, pady=8)

        # 主区域 - Notebook 选项卡
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 4))

        # 三个选项卡
        self._create_download_tab()
        self._create_settings_tab()
        self._create_plugins_tab()
        self._create_log_tab()

        # 底部状态栏
        self._create_status_bar()

    # ── 下载选项卡 ────────────────────────────────────────
    def _create_download_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  📥 下载  ")

        # 左侧 - 输入区域
        left_frame = ttk.Frame(tab)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8, pady=8)

        # - ID 输入 -
        id_frame = ttk.LabelFrame(left_frame, text="下载目标", padding=8)
        id_frame.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(id_frame, text="本子/章节 ID (多个用空格隔开，章节加 p 前缀):",
                  style="Card.TLabel").pack(anchor=tk.W)
        self.id_entry = tk.Text(id_frame, height=3, width=40,
                                bg=self.COLORS["input_bg"], fg=self.COLORS["fg"],
                                insertbackground=self.COLORS["fg"],
                                relief=tk.FLAT, borderwidth=0,
                                font=("Consolas", 11), padx=6, pady=6)
        self.id_entry.pack(fill=tk.X, pady=(4, 8))
        self.id_entry.insert("1.0", "# 例如:  440871 450000 p123456")

        # - 保存目录 -
        ttk.Label(id_frame, text="保存目录:", style="Card.TLabel").pack(anchor=tk.W)
        dir_row = tk.Frame(id_frame, bg=self.COLORS["frame_bg"])
        dir_row.pack(fill=tk.X, pady=(2, 0))
        self.dir_var = tk.StringVar(value=os.getcwd())
        dir_entry = ttk.Entry(dir_row, textvariable=self.dir_var)
        dir_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(dir_row, text="浏览", command=self._browse_dir, width=8).pack(side=tk.LEFT, padx=(6, 0))

        # - 配置文件 -
        opt_frame = ttk.LabelFrame(left_frame, text="配置文件 (可选)", padding=8)
        opt_frame.pack(fill=tk.X, pady=(0, 8))
        self.opt_var = tk.StringVar(value="")
        opt_row = tk.Frame(opt_frame, bg=self.COLORS["frame_bg"])
        opt_row.pack(fill=tk.X)
        ttk.Entry(opt_row, textvariable=self.opt_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(opt_row, text="选择", command=self._browse_option, width=8).pack(side=tk.LEFT, padx=(6, 0))
        self.opt_status = ttk.Label(opt_frame, text="未选择配置文件，将使用默认配置",
                                     style="Status.TLabel")
        self.opt_status.pack(anchor=tk.W, pady=(4, 0))

        # - 操作按钮 -
        btn_frame = tk.Frame(left_frame, bg=self.COLORS["bg"])
        btn_frame.pack(fill=tk.X, pady=8)

        self.start_btn = tk.Button(btn_frame, text="▶  开始下载", font=("Microsoft YaHei", 12, "bold"),
                                    bg="#a6e3a1", fg="#1e1e2e", activebackground="#89d489",
                                    relief=tk.FLAT, cursor="hand2", padx=30, pady=6,
                                    command=self._start_download)
        self.start_btn.pack(side=tk.LEFT, padx=(0, 10))

        self.preview_btn = tk.Button(btn_frame, text="🔍 预览", font=("Microsoft YaHei", 11, "bold"),
                                      bg="#89b4fa", fg="#1e1e2e", activebackground="#6d9dc5",
                                      relief=tk.FLAT, cursor="hand2", padx=16, pady=6,
                                      command=self._open_preview)
        self.preview_btn.pack(side=tk.LEFT, padx=(0, 10))

        self.stop_btn = tk.Button(btn_frame, text="■ 停止", font=("Microsoft YaHei", 12, "bold"),
                                   bg="#f38ba8", fg="#1e1e2e", activebackground="#e06c8a",
                                   relief=tk.FLAT, cursor="hand2", padx=20, pady=6,
                                   command=self._stop_download, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT)

        # 右侧 - 进度面板
        right_frame = ttk.Frame(tab)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, padx=(0, 8), pady=8)

        progress_card = ttk.LabelFrame(right_frame, text="下载进度", padding=12)
        progress_card.pack(fill=tk.BOTH, expand=True)
        # 设置固定宽度
        progress_card.configure(width=320)
        progress_card.pack_propagate(False)

        # 总体进度
        ttk.Label(progress_card, text="总进度", font=("Microsoft YaHei", 11, "bold"),
                  style="Card.TLabel").pack(anchor=tk.W, pady=(0, 4))
        self.overall_progress = ttk.Progressbar(progress_card, mode="determinate", length=280)
        self.overall_progress.pack(fill=tk.X, pady=(0, 4))
        self.overall_label = ttk.Label(progress_card, text="等待开始...", style="Status.TLabel")
        self.overall_label.pack(anchor=tk.W)

        ttk.Separator(progress_card, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=8)

        # 本子进度
        ttk.Label(progress_card, text="本子 (Album)", font=("Microsoft YaHei", 10),
                  style="Card.TLabel").pack(anchor=tk.W, pady=(0, 2))
        self.album_progress = ttk.Progressbar(progress_card, mode="determinate", length=280)
        self.album_progress.pack(fill=tk.X, pady=(0, 2))
        self.album_label = ttk.Label(progress_card, text="0 / 0", style="Status.TLabel")
        self.album_label.pack(anchor=tk.W)

        ttk.Separator(progress_card, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=8)

        # 章节进度
        ttk.Label(progress_card, text="章节 (Photo)", font=("Microsoft YaHei", 10),
                  style="Card.TLabel").pack(anchor=tk.W, pady=(0, 2))
        self.photo_progress = ttk.Progressbar(progress_card, mode="determinate", length=280)
        self.photo_progress.pack(fill=tk.X, pady=(0, 2))
        self.photo_label = ttk.Label(progress_card, text="0 / 0", style="Status.TLabel")
        self.photo_label.pack(anchor=tk.W)

        ttk.Separator(progress_card, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=8)

        # 图片进度
        ttk.Label(progress_card, text="图片 (Image)", font=("Microsoft YaHei", 10),
                  style="Card.TLabel").pack(anchor=tk.W, pady=(0, 2))
        self.image_progress = ttk.Progressbar(progress_card, mode="determinate", length=280)
        self.image_progress.pack(fill=tk.X, pady=(0, 2))
        self.image_label = ttk.Label(progress_card, text="0 / 0", style="Status.TLabel")
        self.image_label.pack(anchor=tk.W)

        # 用时
        ttk.Separator(progress_card, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=8)
        self.time_label = ttk.Label(progress_card, text="已用时: --", style="Status.TLabel")
        self.time_label.pack(anchor=tk.W)

    # ── 设置选项卡 ────────────────────────────────────────
    def _create_settings_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  ⚙ 设置  ")

        canvas = tk.Canvas(tab, bg=self.COLORS["bg"], highlightthickness=0)
        scrollbar = ttk.Scrollbar(tab, orient=tk.VERTICAL, command=canvas.yview)
        scroll_frame = ttk.Frame(canvas)

        scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scroll_frame, anchor=tk.NW)
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 让滚轮生效
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel)

        pad = {"padx": 12, "pady": 8}

        # ── 客户端设置 ──
        cli_frame = ttk.LabelFrame(scroll_frame, text="客户端配置", padding=10)
        cli_frame.pack(fill=tk.X, **pad)

        ttk.Label(cli_frame, text="客户端类型:", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=4)
        self.client_type = tk.StringVar(value="api")
        ttk.Combobox(cli_frame, textvariable=self.client_type, values=["api", "html"],
                      state="readonly", width=10).grid(row=0, column=1, sticky=tk.W, padx=(10, 20), pady=4)
        ttk.Label(cli_frame, text="api=移动端接口(推荐)  html=网页端", style="Status.TLabel",
                  ).grid(row=0, column=2, sticky=tk.W, pady=4)

        ttk.Label(cli_frame, text="重试次数:", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=4)
        self.retry_times = tk.IntVar(value=5)
        ttk.Spinbox(cli_frame, from_=0, to=20, textvariable=self.retry_times, width=6
                     ).grid(row=1, column=1, sticky=tk.W, padx=10, pady=4)

        # 代理
        ttk.Label(cli_frame, text="HTTP 代理:", style="Card.TLabel").grid(row=2, column=0, sticky=tk.W, pady=4)
        self.proxy_var = tk.StringVar(value="")
        ttk.Entry(cli_frame, textvariable=self.proxy_var, width=35).grid(row=2, column=1, columnspan=2,
                                                                           sticky=tk.W, padx=10, pady=4)
        ttk.Label(cli_frame, text="留空=使用系统代理  格式: http://127.0.0.1:7890", style="Status.TLabel"
                  ).grid(row=3, column=1, columnspan=2, sticky=tk.W)

        # ── 下载设置 ──
        dl_frame = ttk.LabelFrame(scroll_frame, text="下载配置", padding=10)
        dl_frame.pack(fill=tk.X, **pad)

        ttk.Label(dl_frame, text="图片并发数:", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=4)
        self.image_threads = tk.IntVar(value=4)
        ttk.Scale(dl_frame, from_=1, to=32, variable=self.image_threads, orient=tk.HORIZONTAL, length=150
                  ).grid(row=0, column=1, sticky=tk.W, padx=10, pady=4)
        ttk.Label(dl_frame, textvariable=self.image_threads, width=3, style="Card.TLabel"
                  ).grid(row=0, column=2, sticky=tk.W, pady=4)

        ttk.Label(dl_frame, text="章节并发数:", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=4)
        self.photo_threads = tk.IntVar(value=2)
        ttk.Scale(dl_frame, from_=1, to=8, variable=self.photo_threads, orient=tk.HORIZONTAL, length=150
                  ).grid(row=1, column=1, sticky=tk.W, padx=10, pady=4)
        ttk.Label(dl_frame, textvariable=self.photo_threads, width=3, style="Card.TLabel"
                  ).grid(row=1, column=2, sticky=tk.W, pady=4)

        ttk.Label(dl_frame, text="⚠ 并发越高 CPU/带宽占用越大，电脑卡顿请调低", style="Status.TLabel"
                  ).grid(row=2, column=0, columnspan=3, sticky=tk.W, pady=2)

        self.decode_images = tk.BooleanVar(value=True)
        ttk.Checkbutton(dl_frame, text="解密图片 (禁漫图片已加密，需要解密)", variable=self.decode_images,
                        style="Card.TCheckbutton"
                        ).grid(row=3, column=0, columnspan=3, sticky=tk.W, pady=4)

        self.use_cache = tk.BooleanVar(value=True)
        ttk.Checkbutton(dl_frame, text="启用缓存 (跳过已下载的图片)", variable=self.use_cache,
                        style="Card.TCheckbutton"
                        ).grid(row=4, column=0, columnspan=3, sticky=tk.W, pady=4)

        # ── 路径规则 ──
        path_frame = ttk.LabelFrame(scroll_frame, text="文件路径规则", padding=10)
        path_frame.pack(fill=tk.X, **pad)

        ttk.Label(path_frame, text="路径规则:", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=4)
        self.rule_var = tk.StringVar(value="Bd_Aauthor_Pname")
        ttk.Combobox(path_frame, textvariable=self.rule_var,
                      values=["Bd_Aauthor_Pname", "Bd_Pname", "Bd_Aid_Pname",
                              "Bd_Aauthoroname_Pname", "Bd_Aidoname_Pname"],
                      width=24).grid(row=0, column=1, sticky=tk.W, padx=10, pady=4)
        ttk.Label(path_frame, text="""
Bd = 基础目录
Aauthor = 作者名目录     Pname = 章节名目录
Aid = 本子ID目录         Aidoname = [ID]名称
        """, style="Status.TLabel").grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=4)

        # ── 收藏夹 ──
        fav_frame = ttk.LabelFrame(scroll_frame, text="收藏夹导出", padding=10)
        fav_frame.pack(fill=tk.X, **pad)
        self.fav_export = tk.BooleanVar(value=False)
        ttk.Checkbutton(fav_frame, text="下载完成后导出收藏夹到 CSV", variable=self.fav_export,
                        style="Card.TCheckbutton").pack(anchor=tk.W)
        self.fav_zip = tk.BooleanVar(value=False)
        ttk.Checkbutton(fav_frame, text="同时打包为 ZIP", variable=self.fav_zip,
                        style="Card.TCheckbutton").pack(anchor=tk.W)

    # ── 插件选项卡 ────────────────────────────────────────
    def _create_plugins_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  🧩 插件  ")

        canvas = tk.Canvas(tab, bg=self.COLORS["bg"], highlightthickness=0)
        scrollbar = ttk.Scrollbar(tab, orient=tk.VERTICAL, command=canvas.yview)
        scroll_frame = ttk.Frame(canvas)

        scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scroll_frame, anchor=tk.NW)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        pad = {"padx": 12, "pady": 8}

        # ── 登录 ──
        login_frame = ttk.LabelFrame(scroll_frame, text="账号登录", padding=10)
        login_frame.pack(fill=tk.X, **pad)
        self.login_enable = tk.BooleanVar(value=False)
        ttk.Checkbutton(login_frame, text="启用登录", variable=self.login_enable,
                        style="Card.TCheckbutton").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Label(login_frame, text="用户名:", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=2, padx=(20,0))
        self.username_var = tk.StringVar()
        ttk.Entry(login_frame, textvariable=self.username_var, width=20).grid(row=1, column=1, pady=2)
        ttk.Label(login_frame, text="密码:", style="Card.TLabel").grid(row=1, column=2, sticky=tk.W, pady=2, padx=(10,0))
        self.password_var = tk.StringVar()
        ttk.Entry(login_frame, textvariable=self.password_var, show="*", width=20).grid(row=1, column=3, pady=2)

        # ── ZIP 压缩 ──
        zip_frame = ttk.LabelFrame(scroll_frame, text="ZIP 压缩", padding=10)
        zip_frame.pack(fill=tk.X, **pad)
        self.zip_enable = tk.BooleanVar(value=False)
        ttk.Checkbutton(zip_frame, text="下载后压缩为 ZIP", variable=self.zip_enable,
                        style="Card.TCheckbutton").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Label(zip_frame, text="压缩级别:", style="Card.TLabel").grid(row=0, column=1, sticky=tk.W, pady=2, padx=(20,0))
        self.zip_level = tk.StringVar(value="photo")
        ttk.Combobox(zip_frame, textvariable=self.zip_level, values=["photo", "album"],
                      state="readonly", width=8).grid(row=0, column=2, sticky=tk.W, pady=2, padx=(4,0))
        ttk.Label(zip_frame, text="photo=每章单独  album=整本打包", style="Status.TLabel"
                  ).grid(row=0, column=3, sticky=tk.W, pady=2, padx=(4,0))

        self.zip_delete = tk.BooleanVar(value=False)
        ttk.Checkbutton(zip_frame, text="压缩后删除原文件", variable=self.zip_delete,
                        style="Card.TCheckbutton").grid(row=1, column=0, sticky=tk.W)

        ttk.Label(zip_frame, text="压缩格式:", style="Card.TLabel").grid(row=1, column=1, sticky=tk.W, padx=(20,0))
        self.zip_format = tk.StringVar(value="标准ZIP")
        ttk.Combobox(zip_frame, textvariable=self.zip_format,
                     values=["标准ZIP", "加密ZIP(AES)", "7z"],
                     state="readonly", width=12).grid(row=1, column=2, sticky=tk.W, pady=2, padx=(4,0))
        ttk.Label(zip_frame, text="7z/加密需填密码", style="Status.TLabel"
                  ).grid(row=1, column=3, sticky=tk.W, pady=2, padx=(4,0))

        ttk.Label(zip_frame, text="加密密码 (留空不加密):", style="Card.TLabel"
                  ).grid(row=2, column=0, sticky=tk.W, pady=2, padx=(10,0))
        self.zip_password = tk.StringVar()
        ttk.Entry(zip_frame, textvariable=self.zip_password, width=20).grid(row=2, column=1, sticky=tk.W, pady=2)

        # ── PDF 转换 ──
        pdf_frame = ttk.LabelFrame(scroll_frame, text="PDF 转换", padding=10)
        pdf_frame.pack(fill=tk.X, **pad)
        self.pdf_enable = tk.BooleanVar(value=False)
        ttk.Checkbutton(pdf_frame, text="下载后转为 PDF", variable=self.pdf_enable,
                        style="Card.TCheckbutton").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.pdf_delete = tk.BooleanVar(value=False)
        ttk.Checkbutton(pdf_frame, text="转换后删除原图片", variable=self.pdf_delete,
                        style="Card.TCheckbutton").grid(row=0, column=1, sticky=tk.W, pady=2, padx=(20,0))

        ttk.Label(pdf_frame, text="PDF 密码 (留空不加密):", style="Card.TLabel"
                  ).grid(row=1, column=0, sticky=tk.W, pady=2, padx=(10,0))
        self.pdf_password = tk.StringVar()
        ttk.Entry(pdf_frame, textvariable=self.pdf_password, width=20).grid(row=1, column=1, sticky=tk.W, pady=2)

        ttk.Label(pdf_frame, text="文件名规则:", style="Card.TLabel"
                  ).grid(row=2, column=0, sticky=tk.W, pady=2, padx=(10,0))
        self.pdf_filename_rule = tk.StringVar(value="{Aid}_{Pname}")
        ttk.Entry(pdf_frame, textvariable=self.pdf_filename_rule, width=20).grid(row=2, column=1, sticky=tk.W, pady=2)
        ttk.Label(pdf_frame, text="{Aid}=本子ID {Pname}=章节名", style="Status.TLabel"
                  ).grid(row=2, column=2, columnspan=2, sticky=tk.W, pady=2, padx=(4,0))

        # ── 其他插件 ──
        other_frame = ttk.LabelFrame(scroll_frame, text="其他", padding=10)
        other_frame.pack(fill=tk.X, **pad)

        self.download_cover = tk.BooleanVar(value=False)
        ttk.Checkbutton(other_frame, text="下载封面图", variable=self.download_cover,
                        style="Card.TCheckbutton").grid(row=0, column=0, sticky=tk.W, pady=2)

        self.skip_few = tk.BooleanVar(value=False)
        ttk.Checkbutton(other_frame, text="跳过图片少于", variable=self.skip_few,
                        style="Card.TCheckbutton").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.skip_few_count = tk.IntVar(value=5)
        ttk.Spinbox(other_frame, from_=1, to=100, textvariable=self.skip_few_count, width=5
                     ).grid(row=1, column=1, sticky=tk.W, pady=2)
        ttk.Label(other_frame, text="的章节", style="Card.TLabel").grid(row=1, column=2, sticky=tk.W, pady=2)

        self.find_update = tk.BooleanVar(value=False)
        ttk.Checkbutton(other_frame, text="仅下载新章节 (增量更新，需指定起始章节号)",
                        variable=self.find_update, style="Card.TCheckbutton"
                        ).grid(row=2, column=0, columnspan=3, sticky=tk.W, pady=2)

    # ── 日志选项卡 ────────────────────────────────────────
    def _create_log_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  📋 日志  ")

        toolbar = tk.Frame(tab, bg=self.COLORS["frame_bg"], height=36)
        toolbar.pack(fill=tk.X, side=tk.TOP)
        toolbar.pack_propagate(False)

        tk.Label(toolbar, text="运行日志", font=("Microsoft YaHei", 10, "bold"),
                 fg=self.COLORS["accent"], bg=self.COLORS["frame_bg"]).pack(side=tk.LEFT, padx=12)
        tk.Button(toolbar, text="清空", font=("Microsoft YaHei", 9),
                  bg=self.COLORS["btn_bg"], fg=self.COLORS["fg"],
                  relief=tk.FLAT, cursor="hand2", padx=12,
                  command=self._clear_log).pack(side=tk.RIGHT, padx=8, pady=4)
        tk.Button(toolbar, text="导出日志", font=("Microsoft YaHei", 9),
                  bg=self.COLORS["btn_bg"], fg=self.COLORS["fg"],
                  relief=tk.FLAT, cursor="hand2", padx=12,
                  command=self._export_log).pack(side=tk.RIGHT, pady=4)

        self.log_text = scrolledtext.ScrolledText(
            tab, wrap=tk.WORD, font=("Consolas", 10),
            bg=self.COLORS["frame_bg"], fg=self.COLORS["fg"],
            insertbackground=self.COLORS["fg"],
            relief=tk.FLAT, borderwidth=0, padx=8, pady=8
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)
        self.log_text.configure(state=tk.DISABLED)

        # 日志颜色标签
        self.log_text.tag_configure("error", foreground=self.COLORS["error"])
        self.log_text.tag_configure("success", foreground=self.COLORS["success"])
        self.log_text.tag_configure("warn", foreground=self.COLORS["warn"])
        self.log_text.tag_configure("info", foreground=self.COLORS["accent"])
        self.log_text.tag_configure("title", foreground=self.COLORS["accent"],
                                     font=("Consolas", 10, "bold"))

    # ── 状态栏 ────────────────────────────────────────────
    def _create_status_bar(self):
        status_frame = tk.Frame(self.root, bg=self.COLORS["frame_bg"], height=28)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)
        status_frame.pack_propagate(False)

        self.stat_albums = tk.Label(status_frame, text="本子: 0/0",
                                     fg="#6c7086", bg=self.COLORS["frame_bg"],
                                     font=("Microsoft YaHei", 9))
        self.stat_albums.pack(side=tk.LEFT, padx=12)

        self.stat_photos = tk.Label(status_frame, text="章节: 0/0",
                                     fg="#6c7086", bg=self.COLORS["frame_bg"],
                                     font=("Microsoft YaHei", 9))
        self.stat_photos.pack(side=tk.LEFT, padx=12)

        self.stat_images = tk.Label(status_frame, text="图片: 0/0",
                                     fg="#6c7086", bg=self.COLORS["frame_bg"],
                                     font=("Microsoft YaHei", 9))
        self.stat_images.pack(side=tk.LEFT, padx=12)

        self.stat_elapsed = tk.Label(status_frame, text="",
                                      fg="#6c7086", bg=self.COLORS["frame_bg"],
                                      font=("Microsoft YaHei", 9))
        self.stat_elapsed.pack(side=tk.RIGHT, padx=12)

    # ═══════════════════════════════════════════════════════
    # 日志系统
    # ═══════════════════════════════════════════════════════

    def _setup_logging(self):
        """将 jmcomic 日志重定向到 GUI (jmcomic 2.7 的 EXECUTOR_LOG 接收 3 个参数)"""
        def gui_log(topic, msg, e=None):
            # 过滤高频冗余日志（图片级/请求级），防止海量日志拖慢 GUI
            if topic.startswith(("image.", "req.")):
                return
            self.log_queue.put(("info", f"[{topic}] {msg}\n"))
        JmModuleConfig.EXECUTOR_LOG = gui_log

    def _write_log(self, text: str, tag: str = "info"):
        """线程安全地写入日志（限制日志量，防止无限增长拖慢 GUI）"""
        try:
            self.log_text.configure(state=tk.NORMAL)
            # 日志超过 8000 行时，删除最旧的部分，避免 Text 组件越来越慢
            line_count = int(self.log_text.index("end-1c").split(".")[0])
            if line_count > 8000:
                self.log_text.delete("1.0", f"{line_count - 6000}.0")
            self.log_text.insert(tk.END, text, tag)
            self.log_text.see(tk.END)
            self.log_text.configure(state=tk.DISABLED)
        except Exception:
            pass

    def _clear_log(self):
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _export_log(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".log", filetypes=[("Log files", "*.log"), ("All files", "*.*")]
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.log_text.get("1.0", tk.END))
            self._write_log(f"日志已导出到: {path}\n", "success")

    # ═══════════════════════════════════════════════════════
    # 轮询机制 (线程安全)
    # ═══════════════════════════════════════════════════════

    def _start_polling(self):
        """每 100ms 轮询日志/进度队列。限制单次处理量，防止主线程被海量消息拖死。"""
        # 处理日志队列（单次最多 300 条，避免长时间占用主线程）
        cnt = 0
        try:
            while cnt < 300:
                item = self.log_queue.get_nowait()
                try:
                    if isinstance(item, tuple):
                        self._write_log(*item)
                    else:
                        self._write_log(item)
                except Exception as e:
                    self._safe_log_internal_error(f"日志消息处理出错: {e}")
                cnt += 1
        except queue.Empty:
            pass

        # 处理进度队列（单次最多 300 条）
        cnt = 0
        try:
            while cnt < 300:
                msg = self.progress_queue.get_nowait()
                try:
                    self._handle_progress(msg)
                except Exception as e:
                    self._safe_log_internal_error(f"进度消息处理出错: {e}")
                cnt += 1
        except queue.Empty:
            pass

        self._monitor_id = self.root.after(100, self._start_polling)

    def _safe_log_internal_error(self, text: str):
        """把内部错误写入日志框，失败则忽略（保证不中断主流程）"""
        try:
            self.log_text.configure(state=tk.NORMAL)
            self.log_text.insert(tk.END, f"[内部错误] {text}\n", "error")
            self.log_text.see(tk.END)
            self.log_text.configure(state=tk.DISABLED)
        except Exception:
            pass

    def _handle_progress(self, msg: dict):
        """处理进度更新消息"""
        action = msg.get("action", "")

        if action == "stats":
            self.stats.update(msg)
            self._update_stat_bars()

        elif action == "album_progress":
            self.album_progress["maximum"] = msg.get("total", 1)
            self.album_progress["value"] = msg.get("done", 0)
            self.album_label.configure(text=f"{msg.get('done',0)} / {msg.get('total',0)}")
            if msg.get("name"):
                self.status_label.configure(text=f"下载中: {msg['name']}")

        elif action == "photo_progress":
            self.photo_progress["maximum"] = msg.get("total", 1)
            self.photo_progress["value"] = msg.get("done", 0)
            self.photo_label.configure(text=f"{msg.get('done',0)} / {msg.get('total',0)}")

        elif action == "image_progress":
            self.image_progress["maximum"] = msg.get("total", 1)
            self.image_progress["value"] = msg.get("done", 0)
            self.image_label.configure(text=f"{msg.get('done',0)} / {msg.get('total',0)}")

        elif action == "overall_progress":
            self.overall_progress["maximum"] = msg.get("total", 1)
            self.overall_progress["value"] = msg.get("done", 0)
            self.overall_label.configure(text=msg.get("text", ""))

        elif action == "done":
            self._download_done()

    def _update_stat_bars(self):
        """更新底部统计栏"""
        self.stat_albums.configure(text=f"本子: {self.stats['album_done']}/{self.stats['album_total']}"
                                          f" (失败{self.stats['album_fail']})")
        self.stat_photos.configure(text=f"章节: {self.stats['photo_done']}/{self.stats['photo_total']}")
        self.stat_images.configure(text=f"图片: {self.stats['image_done']}/{self.stats['image_total']}")

        if self.stats.get("start_time"):
            elapsed = time.time() - self.stats["start_time"]
            m, s = divmod(int(elapsed), 60)
            self.stat_elapsed.configure(text=f"用时: {m}分{s}秒")

    # ═══════════════════════════════════════════════════════
    # 下载逻辑
    # ═══════════════════════════════════════════════════════

    def _start_download(self):
        """开始下载"""
        if self.running:
            messagebox.showwarning("提示", "已有下载任务在运行中")
            return

        # 解析 ID 列表
        raw_text = self.id_entry.get("1.0", tk.END).strip()
        id_list = self._parse_ids(raw_text)
        if not id_list:
            messagebox.showwarning("提示", "请至少输入一个本子或章节 ID")
            return

        save_dir = self.dir_var.get().strip()
        if not save_dir:
            messagebox.showwarning("提示", "请选择保存目录")
            return

        # 区分 album 和 photo ID
        album_ids = [i for i in id_list if not i.startswith("p")]
        photo_ids = [i[1:] for i in id_list if i.startswith("p")]

        if not album_ids and not photo_ids:
            messagebox.showwarning("提示", "未识别到有效的 ID")
            return

        # 在主线程预读取所有 GUI 配置（后台线程禁止访问 tkinter 变量，会造成 Tcl 死锁）
        self._cfg = {
            "save_dir": save_dir,
            "opt_path": self.opt_var.get().strip(),
            "rule": self.rule_var.get(),
            "client_type": self.client_type.get(),
            "retry_times": self.retry_times.get(),
            "proxy": self.proxy_var.get().strip(),
            "decode_images": self.decode_images.get(),
            "use_cache": self.use_cache.get(),
            "image_threads": self.image_threads.get(),
            "photo_threads": self.photo_threads.get(),
            # 插件
            "login_enable": self.login_enable.get(),
            "username": self.username_var.get().strip(),
            "password": self.password_var.get().strip(),
            "zip_enable": self.zip_enable.get(),
            "zip_password": self.zip_password.get().strip(),
            "zip_format": self.zip_format.get(),
            "zip_level": self.zip_level.get(),
            "zip_delete": self.zip_delete.get(),
            "pdf_enable": self.pdf_enable.get(),
            "pdf_password": self.pdf_password.get().strip(),
            "pdf_filename_rule": self.pdf_filename_rule.get().strip(),
            "pdf_delete": self.pdf_delete.get(),
            "download_cover": self.download_cover.get(),
            "skip_few": self.skip_few.get(),
            "skip_few_count": self.skip_few_count.get(),
        }

        # 更新 UI 状态
        self.running = True
        self.stop_flag.clear()
        self.start_btn.configure(state=tk.DISABLED, bg=self.COLORS["btn_bg"])
        self.stop_btn.configure(state=tk.NORMAL)

        # 重置统计
        self.stats = {
            "album_total": len(album_ids) + len(photo_ids),
            "album_done": 0, "album_fail": 0,
            "photo_total": 0, "photo_done": 0,
            "image_total": 0, "image_done": 0,
            "start_time": time.time(),
        }

        # 重置进度条
        for bar in [self.overall_progress, self.album_progress,
                     self.photo_progress, self.image_progress]:
            bar["value"] = 0
            bar["maximum"] = 1
        self.overall_label.configure(text="准备下载...")
        self.album_label.configure(text="0 / 0")
        self.photo_label.configure(text="0 / 0")
        self.image_label.configure(text="0 / 0")
        self.status_label.configure(text="启动中...")

        self._write_log("=" * 60 + "\n", "title")
        self._write_log(f"开始下载任务\n", "title")
        self._write_log(f"  本子: {album_ids}\n", "info")
        self._write_log(f"  章节: {photo_ids}\n", "info")
        self._write_log(f"  目录: {save_dir}\n", "info")
        self._write_log("=" * 60 + "\n", "title")

        # 在后台线程执行
        self._download_thread = threading.Thread(
            target=self._download_task,
            args=(album_ids, photo_ids, save_dir),
            daemon=True
        )
        self._download_thread.start()

    def _parse_ids(self, text: str) -> list:
        """解析 ID 输入，支持空格/逗号/换行分隔"""
        import re
        # 去除注释
        lines = []
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("#"):
                continue
            lines.append(line)
        text = " ".join(lines)

        # 分割
        parts = re.split(r'[\s,;]+', text)
        result = []
        for p in parts:
            p = p.strip()
            if not p:
                continue
            # 识别 photo 前缀
            if p.lower().startswith('p') and p[1:].isdigit():
                result.append(f"p{p[1:]}")
            elif p.isdigit():
                result.append(p)
        return result

    def _download_task(self, album_ids: list, photo_ids: list, save_dir: str):
        """后台下载任务 (运行在非主线程)"""
        app = self  # 闭包引用

        # ── 自定义 Downloader（用类变量传递 app 引用） ──
        class GuiProgressDownloader(JmDownloader):
            gui_app = None          # 类变量，由外部设置
            _album_image_count = 0

            def __init__(self, option):
                super().__init__(option)
                self._app = GuiProgressDownloader.gui_app

            def before_album(self, album: JmAlbumDetail):
                super().before_album(album)
                self._app.log_queue.put(("info",
                    f"\n📖 本子: [{album.id}] {album.title}\n"))
                self._app.log_queue.put(("info",
                    f"   作者: {album.author}  章节: {len(album)}  总页数: {album.page_count}\n"))
                self._app.progress_queue.put({
                    "action": "overall_progress",
                    "text": f"正在下载: {album.id} - {album.title[:30]}..."
                })

            def after_album(self, album: JmAlbumDetail):
                super().after_album(album)
                self._app.log_queue.put(("success",
                    f"✅ 本子 [{album.id}] 完成!\n"))

            def before_photo(self, photo: JmPhotoDetail):
                super().before_photo(photo)
                GuiProgressDownloader._album_image_count = len(photo)
                self._app.log_queue.put(("info",
                    f"  📄 [{photo.photo_id}] {photo.name} ({len(photo)} 图)\n"))
                self._app.progress_queue.put({
                    "action": "photo_progress",
                    "done": photo.index - 1,
                    "total": len(photo.from_album),
                })
                self._app.progress_queue.put({
                    "action": "image_progress", "done": 0,
                    "total": GuiProgressDownloader._album_image_count,
                })

            def after_photo(self, photo: JmPhotoDetail):
                super().after_photo(photo)
                self._app.log_queue.put(("success",
                    f"  ✅ [{photo.photo_id}] 完成 ({len(photo)} 图)\n"))
                self._app.progress_queue.put({
                    "action": "stats",
                    "photo_done": app.stats["photo_done"] + 1,
                    "image_done": app.stats["image_done"] + len(photo),
                })

            def before_image(self, image: JmImageDetail, img_save_path):
                super().before_image(image, img_save_path)
                if self._app.stop_flag.is_set():
                    image.skip = True  # 用户点了停止，跳过后续图片下载
                self._app.progress_queue.put({
                    "action": "image_progress",
                    "done": image.index,
                    "total": GuiProgressDownloader._album_image_count,
                })

        # 注入类变量
        GuiProgressDownloader.gui_app = self

        try:
            # ── 构建 Option ────────────────────────────────
            cfg = getattr(self, "_cfg", None) or {}
            opt_path = cfg.get("opt_path", "")
            if opt_path and os.path.isfile(opt_path):
                option = create_option_by_file(opt_path)
                self.log_queue.put(("info", f"从配置文件加载: {opt_path}\n"))
            else:
                option = self._build_option(save_dir)

            # 覆盖并发配置（用缓存值，避免后台线程访问 tkinter 变量）
            _img_threads = cfg.get("image_threads", 4)
            _photo_threads = cfg.get("photo_threads", 2)
            option.decide_image_batch_count = lambda photo, _t=_img_threads: _t
            option.decide_photo_batch_count = lambda album, _t=_photo_threads: _t

            # 给所有网络请求加超时，防止请求挂起导致下载线程永久卡住
            _orig_build_client = option.build_jm_client
            def _build_client_with_timeout(*args, **kwargs):
                client = _orig_build_client(*args, **kwargs)
                try:
                    pm = client.postman
                    if pm is not None and not getattr(pm, '_claw_timeout_patched', False):
                        _get, _post = pm.get, pm.post
                        def _timed_get(url, _orig=_get, **kw):
                            kw.setdefault('timeout', 30)
                            return _orig(url, **kw)
                        def _timed_post(url, _orig=_post, **kw):
                            kw.setdefault('timeout', 30)
                            return _orig(url, **kw)
                        pm.get, pm.post = _timed_get, _timed_post
                        pm._claw_timeout_patched = True
                except Exception:
                    pass
                return client
            option.build_jm_client = _build_client_with_timeout

            # 注册为默认下载器
            GuiProgressDownloader.use()

            # ── 执行下载 ──────────────────────────────────
            total_albums = len(album_ids) + len(photo_ids)
            if total_albums == 0:
                self.log_queue.put(("warn", "没有可下载的任务\n"))
                return

            for i, aid in enumerate(album_ids):
                if self.stop_flag.is_set():
                    self.log_queue.put(("warn", "⏹ 用户停止下载\n"))
                    break

                self.progress_queue.put({
                    "action": "overall_progress", "done": i, "total": total_albums,
                    "text": f"下载本子 {i+1}/{total_albums}"
                })

                try:
                    self.log_queue.put(("info", f"⏳ 开始下载本子 [{aid}]...\n"))
                    album, dler = download_album(aid, option=option,
                                                   downloader=GuiProgressDownloader,
                                                   check_exception=False)
                    self.log_queue.put(("info",
                        f"✅ 本子 [{aid}] 下载完成，共 {len(album)} 章\n"))
                    self.stats["album_done"] += 1
                    if dler.has_download_failures:
                        self.stats["album_fail"] += 1
                        self.log_queue.put(("warn",
                            f"⚠ 本子 [{aid}] 有部分图片下载失败\n"))
                except Exception as e:
                    self.stats["album_fail"] += 1
                    self.log_queue.put(("error",
                        f"❌ 本子 [{aid}] 下载失败: {e}\n"))

            for pid in photo_ids:
                if self.stop_flag.is_set():
                    self.log_queue.put(("warn", "⏹ 用户停止下载\n"))
                    break
                try:
                    self.log_queue.put(("info", f"⏳ 开始下载章节 [{pid}]...\n"))
                    download_photo(pid, option=option,
                                   downloader=GuiProgressDownloader,
                                   check_exception=False)
                    self.log_queue.put(("info", f"✅ 章节 [{pid}] 下载完成\n"))
                    self.stats["album_done"] += 1
                except Exception as e:
                    self.log_queue.put(("error",
                        f"❌ 章节 [{pid}] 下载失败: {e}\n"))

            # ── 等待插件完成 ──────────────────────────────
            if option.need_wait_plugins:
                self.log_queue.put(("info", "⏳ 正在执行后处理（压缩/转PDF/封面等）...\n"))
                option.wait_all_plugins_finish()
                self.log_queue.put(("info", "✅ 后处理完成\n"))

            # ── 完成 ──────────────────────────────────────
            self.log_queue.put(("\n" + "=" * 60 + "\n", "title"))
            self.log_queue.put(("success",
                f"✅ 全部任务完成! "
                f"成功: {self.stats['album_done'] - self.stats['album_fail']}, "
                f"失败: {self.stats['album_fail']}\n"))

        except Exception as e:
            self.log_queue.put(("error", f"\n❌ 下载异常: {e}\n"))
            self.log_queue.put(("error", traceback.format_exc() + "\n"))
        finally:
            self.progress_queue.put({"action": "done"})

    def _build_option(self, save_dir: str) -> JmOption:
        """根据 GUI 设置构建 JmOption（使用主线程预读取的配置缓存）"""
        cfg = getattr(self, "_cfg", None) or {}
        option = JmOption.default()

        # 保存目录
        option.dir_rule.base_dir = save_dir
        option.dir_rule.rule_dsl = cfg.get("rule", "Bd_Aauthor_Pname")

        # 客户端类型
        option.client.impl = cfg.get("client_type", "api")

        # 重试次数
        option.client.retry_times = cfg.get("retry_times", 5)

        # 代理
        proxy = cfg.get("proxy", "")
        if proxy:
            option.client.postman.meta_data.proxies = {"http": proxy, "https": proxy}

        # 下载设置
        option.download.image.decode = cfg.get("decode_images", True)
        option.download.cache = cfg.get("use_cache", True)
        option.download.threading.image = cfg.get("image_threads", 4)
        option.download.threading.photo = cfg.get("photo_threads", 2)

        # ── 动态注入插件配置 ──────────────────────────────
        self._apply_plugins(option)

        return option

    def _apply_plugins(self, option: JmOption):
        """把 GUI 的插件设置注入到 option.plugins（使用配置缓存）"""
        cfg = getattr(self, "_cfg", None) or {}
        plugins = option.plugins.src_dict

        # 登录
        if cfg.get("login_enable"):
            username = cfg.get("username", "")
            password = cfg.get("password", "")
            if username and password:
                plugins.setdefault("after_init", []).append({
                    "plugin": "login",
                    "kwargs": {"username": username, "password": password}
                })

        # ZIP
        if cfg.get("zip_enable"):
            pw = cfg.get("zip_password", "")
            fmt = cfg.get("zip_format", "标准ZIP")
            if fmt == "7z":
                encrypt = {"password": pw, "impl": "7z"}
                suffix = "7z"
            elif fmt == "加密ZIP(AES)":
                encrypt = {"password": pw} if pw else {"password": "123456"}
                suffix = "zip"
            else:  # 标准ZIP
                encrypt = None
                suffix = "zip"
            plugins.setdefault("after_album", []).append({
                "plugin": "zip",
                "kwargs": {
                    "level": cfg.get("zip_level", "photo"),
                    "delete_original_file": cfg.get("zip_delete", False),
                    "zip_dir": option.dir_rule.base_dir,
                    "suffix": suffix,
                    "encrypt": encrypt,
                }
            })

        # PDF
        if cfg.get("pdf_enable"):
            pw = cfg.get("pdf_password", "")
            encrypt = {"password": pw} if pw else None
            rule = cfg.get("pdf_filename_rule", "") or "{Aid}_{Pname}"
            plugins.setdefault("after_photo", []).append({
                "plugin": "img2pdf",
                "kwargs": {
                    "pdf_dir": option.dir_rule.base_dir,  # PDF 输出到保存目录，避免散落在当前目录
                    "filename_rule": rule,  # 文件名规则，如 {Aid}_{Pname} = 本子ID_章节名
                    "delete_original_file": cfg.get("pdf_delete", False),
                    "encrypt": encrypt,
                }
            })

        # 封面
        if cfg.get("download_cover"):
            plugins.setdefault("after_album", []).append({
                "plugin": "download_cover",
                "kwargs": {"dir_rule": {
                    "rule": "Bd_Aid_cover",
                    "base_dir": option.dir_rule.base_dir  # 封面保存到保存目录，避免保存到错误位置
                }}
            })

        # 跳过图片少的章节
        if cfg.get("skip_few"):
            plugins.setdefault("before_photo", []).append({
                "plugin": "skip_photo_with_few_images",
                "kwargs": {"at_least_image_count": cfg.get("skip_few_count", 5)}
            })

    def _download_done(self):
        """下载完成后的 GUI 恢复（任何控件出错都不能阻止状态复位）"""
        self.running = False
        try:
            self.start_btn.configure(state=tk.NORMAL, bg="#a6e3a1")
            self.stop_btn.configure(state=tk.DISABLED)
            self.status_label.configure(text="就绪")
            self._update_stat_bars()
        except Exception as e:
            self._safe_log_internal_error(f"恢复界面状态出错: {e}")

    def _stop_download(self):
        """用户点击停止"""
        self.stop_flag.set()
        self.log_queue.put(("warn", "\n⏹ 正在停止下载...\n"))
        self.stop_btn.configure(state=tk.DISABLED)
        self.status_label.configure(text="正在停止...")

    # ═══════════════════════════════════════════════════════
    # 辅助方法
    # ═══════════════════════════════════════════════════════

    def _browse_dir(self):
        path = filedialog.askdirectory()
        if path:
            self.dir_var.set(path)

    def _browse_option(self):
        path = filedialog.askopenfilename(
            filetypes=[("YAML files", "*.yml *.yaml"), ("All files", "*.*")]
        )
        if path:
            self.opt_var.set(path)
            self.opt_status.configure(text=f"已选择: {os.path.basename(path)}",
                                       foreground=self.COLORS["success"])

    def _on_close(self):
        if self.running:
            if messagebox.askyesno("确认退出", "下载任务正在进行中，确定要退出吗？"):
                self.stop_flag.set()
                self.root.destroy()
        else:
            self.root.destroy()

    def _open_preview(self):
        """打开下载前预览窗口"""
        raw = self.id_entry.get("1.0", tk.END).strip()
        ids = self._parse_ids(raw)
        if not ids:
            messagebox.showwarning("提示", "请先输入要预览的本子或章节 ID")
            return
        first = ids[0]
        jm_id = first[1:] if first.startswith("p") else first
        PreviewWindow(self.root, self, jm_id)


# ══════════════════════════════════════════════════════════════
# 漫画预览窗口
# ══════════════════════════════════════════════════════════════

class PreviewWindow:
    """漫画下载前/图片预览窗口：显示标题、作者、封面、章节列表，并支持翻页预览章节图片"""

    def __init__(self, master, app, jm_id):
        self.app = app
        self.jm_id = str(jm_id)
        self.win = tk.Toplevel(master)
        self.win.title(f"漫画预览 - {self.jm_id}")
        self.win.geometry("960x700")
        self.win.minsize(820, 560)
        bg = app.COLORS["bg"]
        self.win.configure(bg=bg)

        self.msg_queue = queue.Queue()   # 后台线程 → 主线程消息
        self.client = None
        self.album = None
        self.photos = []                 # 章节列表
        self.current_photo = None        # 当前章节完整对象
        self._current_images = []        # 当前章节图片列表
        self._total_imgs = 0
        self.img_index = 0
        self._photo_images = []          # 保持 PhotoImage 引用，防止被 GC
        self._current_img_path = None    # 当前显示的大图原文件路径
        self._resize_job = None          # 窗口缩放节流 job
        self._tmpdir = tempfile.mkdtemp(prefix="jmc_preview_")

        self._build_ui()
        self._poll_queue()
        self.win.protocol("WM_DELETE_WINDOW", self._on_close)
        self.win.bind("<Configure>", self._on_win_resize)

        # 后台加载 album 信息
        threading.Thread(target=self._load_album, daemon=True).start()

        # 后台加载 album 信息
        threading.Thread(target=self._load_album, daemon=True).start()

    # ---------------- UI 构建 ----------------

    def _build_ui(self):
        bg = self.app.COLORS["bg"]
        fg = self.app.COLORS["fg"]
        accent = self.app.COLORS["accent"]

        main = tk.Frame(self.win, bg=bg)
        main.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)

        # ===== 左栏：封面 + 信息 =====
        left = tk.Frame(main, bg=bg, width=300)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 12))
        left.pack_propagate(False)

        self.cover_lbl = tk.Label(left, text="⏳ 加载封面中...", bg="#181825", fg="gray",
                                  width=34, height=15)
        self.cover_lbl.pack(pady=(0, 10))

        info = tk.Frame(left, bg=bg)
        info.pack(fill=tk.X)
        self.info_vars = {}
        rows = [("title", "标题"), ("author", "作者"), ("id", "ID"),
                ("tags", "标签"), ("count", "章节"), ("desc", "简介")]
        for key, label in rows:
            r = tk.Frame(info, bg=bg)
            r.pack(fill=tk.X, pady=1)
            tk.Label(r, text=label, bg=bg, fg="#6c7086", font=("Microsoft YaHei", 9),
                     width=5, anchor="w").pack(side=tk.LEFT)
            var = tk.StringVar(value="加载中...")
            tk.Label(r, textvariable=var, bg=bg, fg=fg, font=("Microsoft YaHei", 9),
                     anchor="w", wraplength=225, justify="left").pack(
                side=tk.LEFT, fill=tk.X, expand=True)
            self.info_vars[key] = var

        self.dl_btn = tk.Button(left, text="⬇ 下载这个", font=("Microsoft YaHei", 11, "bold"),
                                bg="#a6e3a1", fg="#1e1e2e", activebackground="#89d489",
                                relief=tk.FLAT, cursor="hand2", pady=6, state=tk.DISABLED,
                                command=self._download_this)
        self.dl_btn.pack(fill=tk.X, pady=(10, 0))

        # ===== 右栏：章节列表 + 图片预览 =====
        right = tk.Frame(main, bg=bg)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        tk.Label(right, text="📑 章节列表", bg=bg, fg=accent,
                 font=("Microsoft YaHei", 10, "bold")).pack(anchor="w")
        list_frame = tk.Frame(right, bg=bg)
        list_frame.pack(fill=tk.X, pady=(4, 6))
        self.photo_list = tk.Listbox(list_frame, height=4, bg="#313244", fg=fg,
                                     selectbackground="#585b70", relief=tk.FLAT,
                                     font=("Microsoft YaHei", 9), activestyle="none")
        sb = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.photo_list.yview)
        self.photo_list.configure(yscrollcommand=sb.set)
        self.photo_list.pack(side=tk.LEFT, fill=tk.X, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.photo_list.bind("<<ListboxSelect>>", self._on_select_photo)

        tk.Label(right, text="🖼 图片预览", bg=bg, fg=accent,
                 font=("Microsoft YaHei", 10, "bold")).pack(anchor="w")
        self.img_lbl = tk.Label(right, text="选中上方章节后，可预览其图片\n（缩略图加载中会自动出现）",
                                bg="#181825", fg="gray", height=11)
        self.img_lbl.pack(fill=tk.BOTH, expand=True, pady=(4, 4))

        # 缩略图网格（横向滚动）
        tk.Label(right, text="📎 页面缩略图（点击跳转）", bg=bg, fg="#6c7086",
                 font=("Microsoft YaHei", 9)).pack(anchor="w")
        thumb_area = tk.Frame(right, bg=bg)
        thumb_area.pack(fill=tk.X, pady=(2, 2))
        self.thumb_canvas = tk.Canvas(thumb_area, bg="#181825", height=118,
                                      highlightthickness=0)
        self.thumb_sb = ttk.Scrollbar(thumb_area, orient=tk.HORIZONTAL,
                                      command=self.thumb_canvas.xview)
        self.thumb_canvas.configure(xscrollcommand=self.thumb_sb.set)
        self.thumb_canvas.pack(side=tk.TOP, fill=tk.X)
        self.thumb_sb.pack(side=tk.BOTTOM, fill=tk.X)
        self.thumbs_inner = tk.Frame(self.thumb_canvas, bg="#181825")
        self._thumb_canvas_window = self.thumb_canvas.create_window(
            (0, 0), window=self.thumbs_inner, anchor="nw")
        self.thumbs_inner.bind(
            "<Configure>",
            lambda e: self.thumb_canvas.configure(
                scrollregion=self.thumb_canvas.bbox("all")))
        self._thumb_photos = []

        nav = tk.Frame(right, bg=bg)
        nav.pack(fill=tk.X, pady=(4, 0))
        self.nav_info = tk.Label(nav, text="", bg=bg, fg="#6c7086",
                                 font=("Microsoft YaHei", 9))
        self.nav_info.pack(side=tk.LEFT)
        tk.Button(nav, text="下一张 ▶", bg="#45475a", fg=fg, relief=tk.FLAT,
                  cursor="hand2", command=self._next_img).pack(side=tk.RIGHT, padx=(4, 0))
        tk.Button(nav, text="◀ 上一张", bg="#45475a", fg=fg, relief=tk.FLAT,
                  cursor="hand2", command=self._prev_img).pack(side=tk.RIGHT)

    # ---------------- 消息轮询（线程安全） ----------------

    def _poll_queue(self):
        try:
            while True:
                msg = self.msg_queue.get_nowait()
                self._handle_msg(msg)
        except queue.Empty:
            pass
        self.win.after(120, self._poll_queue)

    def _handle_msg(self, msg):
        typ = msg.get("type")
        try:
            if typ == "album_loaded":
                self._show_album(msg)
            elif typ == "cover_loaded":
                self._set_image(self.cover_lbl, msg["path"])
            elif typ == "photo_ready":
                self._photo_images = []
                self._total_imgs = msg["total"]
                self.nav_info.configure(text=f"图片 1 / {self._total_imgs}")
                self.img_lbl.configure(text="图片加载中...", image="")
            elif typ == "image_loaded":
                self._set_image(self.img_lbl, msg["path"], msg["index"])
            elif typ == "thumb_ready":
                self._add_thumb(msg["index"], msg["path"])
            elif typ == "clear_thumbs":
                self._clear_thumbs()
            elif typ == "error":
                self._show_error(msg["text"])
        except Exception:
            pass

    def _set_image(self, label, path, index=None):
        try:
            img = Image.open(path)
            # 计算显示尺寸：封面较小，大图跟随预览区尺寸
            if label is self.cover_lbl:
                img.thumbnail((260, 260), Image.LANCZOS)
            else:
                self._current_img_path = path
                img.thumbnail(self._get_preview_size(), Image.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            self._photo_images.append(photo)
            if len(self._photo_images) > 40:
                self._photo_images = self._photo_images[-40:]
            label.configure(image=photo, text="")
            if index is not None:
                self.nav_info.configure(text=f"图片 {index + 1} / {self._total_imgs}")
        except Exception as e:
            label.configure(text=f"图片加载失败: {e}")

    def _get_preview_size(self):
        """根据大图预览区当前实际尺寸计算缩放目标（留出边距，限制最大 1200px）"""
        w = max(self.img_lbl.winfo_width() - 8, 100)
        h = max(self.img_lbl.winfo_height() - 8, 100)
        return (min(w, 1200), min(h, 1200))

    def _on_win_resize(self, event):
        """窗口大小变化时，节流后重新按新尺寸缩放当前大图"""
        if event.widget is not self.win:
            return
        if not self._current_img_path:
            return
        if self._resize_job is not None:
            try:
                self.win.after_cancel(self._resize_job)
            except Exception:
                pass
        self._resize_job = self.win.after(120, self._refresh_large_image)

    def _refresh_large_image(self):
        self._resize_job = None
        if self._current_img_path:
            self._set_image(self.img_lbl, self._current_img_path, self.img_index)

    def _show_album(self, msg):
        self.album = msg["album"]
        self.photos = msg["photos"]
        self.info_vars["title"].set(str(self.album.title))
        self.info_vars["author"].set(str(self.album.author))
        self.info_vars["id"].set(str(self.album.id))
        self.info_vars["tags"].set(", ".join(self.album.tags) if getattr(self.album, "tags", None) else "-")
        self.info_vars["count"].set(f"{len(self.photos)} 章")
        desc = (getattr(self.album, "description", None) or "-")
        self.info_vars["desc"].set(desc[:200])
        self.photo_list.delete(0, tk.END)
        for p in self.photos:
            self.photo_list.insert(tk.END, f"[{p.id}] {p.title}")
        self.dl_btn.configure(state=tk.NORMAL)

    def _show_error(self, text):
        for var in self.info_vars.values():
            if var.get() == "加载中...":
                var.set("加载失败")
        self.cover_lbl.configure(text=f"❌ 加载失败\n{text[:80]}")
        self.img_lbl.configure(text=f"❌ {text[:120]}")

    # ---------------- 交互 ----------------

    def _on_select_photo(self, event=None):
        sel = self.photo_list.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx >= len(self.photos):
            return
        photo = self.photos[idx]
        threading.Thread(target=self._load_photo, args=(photo,), daemon=True).start()

    def _load_photo(self, photo):
        try:
            if self.client is None:
                self.msg_queue.put({"type": "error", "text": "客户端未就绪，请稍后再试"})
                return
            full = self.client.get_photo_detail(photo.id)
            self._current_images = list(full)
            self.img_index = 0
            self.msg_queue.put({"type": "clear_thumbs"})  # 主线程清空旧缩略图
            self.msg_queue.put({"type": "photo_ready", "total": len(self._current_images)})
            self._load_image_at(0)
            # 后台并发生成缩略图
            threading.Thread(target=self._generate_thumbs, daemon=True).start()
        except Exception as e:
            self.msg_queue.put({"type": "error", "text": f"章节加载失败: {e}"})

    def _load_image_at(self, idx):
        if not self._current_images or idx >= len(self._current_images):
            return
        self.img_index = idx  # 记录当前显示位置，供上一张/下一张使用
        img = self._current_images[idx]
        threading.Thread(target=self._download_preview_img, args=(img, idx), daemon=True).start()

    def _download_preview_img(self, img, idx):
        try:
            path = os.path.join(self._tmpdir, f"img_{self.jm_id}_{idx}.webp")
            resp = self.client.get_jm_image(img.img_url)
            resp.transfer_to(path, scramble_id=img.scramble_id, decode_image=True,
                             img_url=img.img_url)
            self.msg_queue.put({"type": "image_loaded", "path": path, "index": idx})
        except Exception as e:
            self.msg_queue.put({"type": "error", "text": f"图片加载失败: {e}"})

    # ---------------- 缩略图 ----------------

    def _clear_thumbs(self):
        for child in self.thumbs_inner.winfo_children():
            child.destroy()
        self._thumb_photos = []

    def _add_thumb(self, index, path):
        try:
            img = Image.open(path)
            photo = ImageTk.PhotoImage(img)
            self._thumb_photos.append(photo)
            if len(self._thumb_photos) > 120:
                self._thumb_photos = self._thumb_photos[-120:]
            thumb_lbl = tk.Label(self.thumbs_inner, image=photo, bg="#181825",
                                 cursor="hand2", bd=2, relief=tk.RAISED)
            thumb_lbl.bind("<Button-1>", lambda e, i=index: self._load_image_at(i))
            thumb_lbl.pack(side=tk.LEFT, padx=2, pady=2)
        except Exception:
            pass

    def _generate_thumbs(self):
        """后台并发下载章节图片并生成缩略图"""
        import concurrent.futures
        images = self._current_images
        if not images:
            return

        def gen(idx_img):
            idx, img = idx_img
            try:
                path = os.path.join(self._tmpdir, f"thumb_{idx}.webp")
                resp = self.client.get_jm_image(img.img_url)
                resp.transfer_to(path, scramble_id=img.scramble_id, decode_image=True,
                                 img_url=img.img_url)
                im = Image.open(path)
                im.thumbnail((100, 140), Image.LANCZOS)
                tp = os.path.join(self._tmpdir, f"thumb_{idx}.png")
                im.save(tp, "PNG")
                return idx, tp
            except Exception:
                return idx, None

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            for idx, tp in ex.map(gen, list(enumerate(images))):
                if tp:
                    self.msg_queue.put({"type": "thumb_ready", "index": idx, "path": tp})

    def _next_img(self):
        if not self._current_images:
            return
        self.img_index = (self.img_index + 1) % len(self._current_images)
        self._load_image_at(self.img_index)

    def _prev_img(self):
        if not self._current_images:
            return
        self.img_index = (self.img_index - 1) % len(self._current_images)
        self._load_image_at(self.img_index)

    def _download_this(self):
        if self.album is None:
            return
        self.app.id_entry.delete("1.0", tk.END)
        self.app.id_entry.insert("1.0", self.album.id)
        self.win.destroy()
        self.app._start_download()

    def _on_close(self):
        try:
            import shutil
            shutil.rmtree(self._tmpdir, ignore_errors=True)
        except Exception:
            pass
        self.win.destroy()

    # ---------------- 后台加载 album ----------------

    def _load_album(self):
        try:
            from jmcomic import JmOption
            opt = JmOption.default()
            client = opt.build_jm_client()
            # 给请求加超时，防止挂起
            try:
                pm = client.postman
                if pm is not None and not getattr(pm, '_claw_timeout_patched', False):
                    _get = pm.get
                    def _timed_get(url, _orig=_get, **kw):
                        kw.setdefault('timeout', 20)
                        return _orig(url, **kw)
                    pm.get = _timed_get
                    pm._claw_timeout_patched = True
            except Exception:
                pass
            self.client = client
            album = client.get_album_detail(self.jm_id)
            photos = list(album)
            self.msg_queue.put({"type": "album_loaded", "album": album, "photos": photos})
            # 下载封面（异步不阻塞）
            try:
                cover_path = os.path.join(self._tmpdir, "cover.jpg")
                client.download_album_cover(self.jm_id, cover_path, size='')
                if os.path.exists(cover_path):
                    self.msg_queue.put({"type": "cover_loaded", "path": cover_path})
            except Exception:
                pass
        except Exception as e:
            self.msg_queue.put({"type": "error", "text": f"获取漫画信息失败: {e}"})


# ══════════════════════════════════════════════════════════════
# 入口
# ══════════════════════════════════════════════════════════════

def main():
    # 解决 Windows 高 DPI 模糊问题
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    root = tk.Tk()
    app = JmGuiApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
