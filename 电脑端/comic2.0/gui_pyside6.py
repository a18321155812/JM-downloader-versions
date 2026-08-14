"""
PySide6 版 GUI - Jmcomic 下载器 v3.0
现代化桌面界面，支持暗色/亮色主题、多任务、实时进度
"""
import sys
import os
import threading
import time
from pathlib import Path

# 确保 gui_core 可导入
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QTextEdit, QProgressBar,
    QGroupBox, QRadioButton, QCheckBox, QFileDialog, QMessageBox,
    QListWidget, QListWidgetItem, QSplitter, QFrame, QTabWidget,
    QStatusBar, QComboBox, QGridLayout
)
from PySide6.QtCore import (
    Qt, QThread, Signal, QTimer, QSize
)
from PySide6.QtGui import (
    QFont, QColor, QPalette, QIcon, QTextCursor
)

from gui_core import (
    register_progress_callback, register_message_callback,
    unregister_callbacks, download_with_progress,
    DownloadProgress, TaskStatus
)
from jmcomic.api import create_option_by_file, create_option_by_env
from jmcomic.jm_config import JmModuleConfig
from jmcomic.jm_toolkit import JmcomicText


class DownloadWorker(QThread):
    """下载工作线程"""
    progress_signal = Signal(object)
    message_signal = Signal(str, str)
    finished_signal = Signal(bool, str)

    def __init__(self, album_ids, photo_ids, option):
        super().__init__()
        self.album_ids = album_ids
        self.photo_ids = photo_ids
        self.option = option

    def run(self):
        unregister_callbacks()
        register_progress_callback(self._on_progress)
        register_message_callback(self._on_message)
        try:
            success, error = download_with_progress(
                self.album_ids, self.photo_ids, self.option
            )
            self.finished_signal.emit(success, error or "")
        except Exception as e:
            self.finished_signal.emit(False, str(e))

    def _on_progress(self, progress):
        self.progress_signal.emit(progress)

    def _on_message(self, msg, level):
        self.message_signal.emit(msg, level)


class JmcomicPySide6GUI(QMainWindow):
    """PySide6 主窗口"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Jmcomic 下载器 v3.0 (PySide6)")
        self.setMinimumSize(900, 700)
        self.resize(1000, 750)

        self.current_option = None
        self.download_workers = []
        self.is_dark = True

        self._init_ui()
        self._init_statusbar()
        self._load_default_dir()
        self._apply_theme()

    def _init_ui(self):
        """初始化界面"""
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # 标题行
        header = QHBoxLayout()
        title = QLabel("🎨 Jmcomic 增强版下载器")
        title.setFont(QFont("Microsoft YaHei", 16, QFont.Bold))
        header.addWidget(title)
        header.addStretch()
        self.theme_btn = QPushButton("🌙 暗色模式")
        self.theme_btn.setFixedWidth(120)
        self.theme_btn.clicked.connect(self._toggle_theme)
        header.addWidget(self.theme_btn)
        layout.addLayout(header)

        # Tab 控件
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # === Tab 1: 下载 ===
        download_tab = QWidget()
        dl_layout = QVBoxLayout(download_tab)

        # ID 输入
        id_group = QGroupBox("📥 下载任务")
        id_layout = QVBoxLayout(id_group)

        id_row = QHBoxLayout()
        id_row.addWidget(QLabel("JM ID:"))
        self.id_input = QLineEdit()
        self.id_input.setPlaceholderText("输入JM ID，多个用空格分隔。示例: 123456 p789012")
        self.id_input.returnPressed.connect(self._start_download)
        id_row.addWidget(self.id_input, 1)
        self.add_queue_btn = QPushButton("➕ 加入队列")
        self.add_queue_btn.clicked.connect(self._add_to_queue)
        id_row.addWidget(self.add_queue_btn)
        id_layout.addLayout(id_row)

        # 类型 + 标签
        type_row = QHBoxLayout()
        self.radio_auto = QRadioButton("自动识别")
        self.radio_auto.setChecked(True)
        self.radio_album = QRadioButton("仅相册")
        self.radio_photo = QRadioButton("仅章节")
        type_row.addWidget(self.radio_auto)
        type_row.addWidget(self.radio_album)
        type_row.addWidget(self.radio_photo)
        type_row.addStretch()
        id_layout.addLayout(type_row)

        dl_layout.addWidget(id_group)

        # 队列
        q_group = QGroupBox("📋 下载队列")
        q_layout = QVBoxLayout(q_group)
        self.queue_list = QListWidget()
        self.queue_list.setMaximumHeight(80)
        q_layout.addWidget(self.queue_list)
        q_btns = QHBoxLayout()
        self.clear_queue_btn = QPushButton("🗑️ 清空队列")
        self.clear_queue_btn.clicked.connect(self._clear_queue)
        q_btns.addWidget(self.clear_queue_btn)
        q_btns.addStretch()
        q_layout.addLayout(q_btns)
        dl_layout.addWidget(q_group)

        # 目录 + 配置
        cfg_grid = QGridLayout()
        cfg_grid.setSpacing(8)

        self.cb_custom_dir = QCheckBox("自定义下载目录")
        self.cb_custom_dir.toggled.connect(self._on_custom_dir_toggle)
        cfg_grid.addWidget(self.cb_custom_dir, 0, 0)

        self.dir_input = QLineEdit()
        self.dir_input.setEnabled(False)
        cfg_grid.addWidget(self.dir_input, 0, 1, 1, 2)

        self.browse_dir_btn = QPushButton("浏览...")
        self.browse_dir_btn.setEnabled(False)
        self.browse_dir_btn.clicked.connect(self._browse_dir)
        cfg_grid.addWidget(self.browse_dir_btn, 0, 3)

        cfg_grid.addWidget(QLabel("配置文件:"), 1, 0)
        self.config_input = QLineEdit()
        self.config_input.setPlaceholderText("可选，留空使用默认配置")
        cfg_grid.addWidget(self.config_input, 1, 1, 1, 2)
        self.browse_cfg_btn = QPushButton("浏览...")
        self.browse_cfg_btn.clicked.connect(self._browse_config)
        cfg_grid.addWidget(self.browse_cfg_btn, 1, 3)

        dl_layout.addLayout(cfg_grid)

        # 控制按钮
        btn_row = QHBoxLayout()
        self.download_btn = QPushButton("🚀 开始下载")
        self.download_btn.setMinimumHeight(40)
        self.download_btn.clicked.connect(self._start_download)
        btn_row.addWidget(self.download_btn, 2)

        self.open_dir_btn = QPushButton("📂 打开下载目录")
        self.open_dir_btn.clicked.connect(self._open_download_dir)
        btn_row.addWidget(self.open_dir_btn)

        self.test_btn = QPushButton("🔧 测试连接")
        self.test_btn.clicked.connect(self._test_connection)
        btn_row.addWidget(self.test_btn)

        self.clear_log_btn = QPushButton("🗑️ 清空日志")
        self.clear_log_btn.clicked.connect(self._clear_log)
        btn_row.addWidget(self.clear_log_btn)
        dl_layout.addLayout(btn_row)

        # 进度
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(True)
        dl_layout.addWidget(self.progress_bar)

        # 实时状态
        status_row = QHBoxLayout()
        self.overview_label = QLabel("等待任务...")
        self.overview_label.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        status_row.addWidget(self.overview_label)
        status_row.addStretch()
        self.speed_label = QLabel("")
        self.speed_label.setFont(QFont("Consolas", 10))
        status_row.addWidget(self.speed_label)
        dl_layout.addLayout(status_row)

        self.detail_label = QLabel("")
        self.detail_label.setStyleSheet("color: gray;")
        dl_layout.addWidget(self.detail_label)

        # 日志
        log_group = QGroupBox("📝 下载日志")
        log_layout = QVBoxLayout(log_group)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Consolas", 9))
        log_layout.addWidget(self.log_text)
        dl_layout.addWidget(log_group, 2)

        self.tabs.addTab(download_tab, "📥 下载")

        # === Tab 2: 文件浏览 ===
        files_tab = QWidget()
        fl_layout = QVBoxLayout(files_tab)

        fl_btns = QHBoxLayout()
        self.refresh_files_btn = QPushButton("🔄 刷新")
        self.refresh_files_btn.clicked.connect(self._load_files)
        fl_btns.addWidget(self.refresh_files_btn)
        fl_btns.addWidget(self.open_dir_btn)
        fl_btns.addStretch()
        fl_layout.addLayout(fl_btns)

        self.files_label = QLabel("点击刷新加载已下载文件")
        self.files_label.setWordWrap(True)
        fl_layout.addWidget(self.files_label, 1)

        self.tabs.addTab(files_tab, "📂 文件")

        # === Tab 3: 关于 ===
        about_tab = QWidget()
        ab_layout = QVBoxLayout(about_tab)
        about_text = QLabel("""
<h2>Jmcomic 增强版下载器 v3.0 (PySide6)</h2>
<hr>
<p><b>功能特点：</b></p>
<ul>
<li>✅ 真实下载进度显示（基于图片下载数量）</li>
<li>✅ 暗色/亮色双主题</li>
<li>✅ 多线程下载</li>
<li>✅ 下载队列管理</li>
<li>✅ 实时速度和耗时统计</li>
<li>✅ 文件浏览</li>
</ul>
<hr>
<p>基于 <a href='https://github.com/hect0x7/JMComic-Crawler-Python'>JMComic-Crawler-Python</a></p>
<p>GUI 框架: PySide6 (Qt for Python)</p>
        """)
        about_text.setOpenExternalLinks(True)
        about_text.setWordWrap(True)
        ab_layout.addWidget(about_text)
        self.tabs.addTab(about_tab, "ℹ️ 关于")

    def _init_statusbar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_label = QLabel("🟢 就绪")
        self.status_bar.addWidget(self.status_label)

    # ========== 下载目录 ==========

    def _load_default_dir(self):
        try:
            opt = JmModuleConfig.option_class().default()
            d = getattr(opt, 'download_dir', os.path.join(os.getcwd(), "downloads"))
            self.dir_input.setText(d)
        except:
            self.dir_input.setText(os.path.join(os.getcwd(), "downloads"))

    def _on_custom_dir_toggle(self, checked):
        self.dir_input.setEnabled(checked)
        self.browse_dir_btn.setEnabled(checked)

    def _browse_dir(self):
        d = QFileDialog.getExistingDirectory(self, "选择下载目录", self.dir_input.text())
        if d:
            self.dir_input.setText(d)

    def _get_download_dir(self):
        if self.cb_custom_dir.isChecked():
            d = self.dir_input.text().strip()
            if d:
                return d
        try:
            opt = JmModuleConfig.option_class().default()
            return opt.download_dir
        except:
            return os.path.join(os.getcwd(), "downloads")

    # ========== 配置 ==========

    def _browse_config(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "选择配置文件", "",
            "YAML文件 (*.yml *.yaml);;所有文件 (*.*)"
        )
        if f:
            self.config_input.setText(f)

    # ========== 队列 ==========

    def _add_to_queue(self):
        text = self.id_input.text().strip()
        if text:
            self.queue_list.addItem(text)
            self.id_input.clear()

    def _clear_queue(self):
        self.queue_list.clear()

    def _get_ids(self):
        """获取当前待下载ID"""
        text = self.id_input.text().strip()
        if not text and self.queue_list.count() > 0:
            text = self.queue_list.item(0).text()

        album_ids, photo_ids = [], []
        for item in text.split():
            item = item.strip()
            if not item:
                continue
            try:
                if self.radio_photo.isChecked():
                    photo_ids.append(JmcomicText.parse_to_jm_id(item))
                elif self.radio_album.isChecked():
                    album_ids.append(JmcomicText.parse_to_jm_id(item))
                else:
                    if item.lower().startswith('p'):
                        photo_ids.append(JmcomicText.parse_to_jm_id(item[1:]))
                    elif item.lower().startswith('a'):
                        album_ids.append(JmcomicText.parse_to_jm_id(item[1:]))
                    else:
                        album_ids.append(JmcomicText.parse_to_jm_id(item))
            except Exception as e:
                self._add_log(f"无法解析ID '{item}': {e}", "warning")

        return album_ids, photo_ids

    def _get_option(self):
        config_path = self.config_input.text().strip()
        if config_path and os.path.exists(config_path):
            option = create_option_by_file(config_path)
        else:
            try:
                option = create_option_by_env()
            except:
                option = JmModuleConfig.option_class().default()

        if self.cb_custom_dir.isChecked():
            dl_dir = self.dir_input.text().strip()
            if dl_dir:
                os.makedirs(dl_dir, exist_ok=True)
                option.download_dir = dl_dir

        return option

    # ========== 下载控制 ==========

    def _start_download(self):
        album_ids, photo_ids = self._get_ids()
        if not album_ids and not photo_ids:
            QMessageBox.warning(self, "输入错误", "请输入有效的 JM ID")
            return

        self.progress_bar.setValue(0)
        self.status_label.setText("🟡 正在初始化...")
        self.download_btn.setEnabled(False)
        self._clear_log()

        try:
            option = self._get_option()
        except Exception as e:
            QMessageBox.critical(self, "配置错误", f"创建配置失败: {e}")
            return

        # 清除队列中的当前项
        if self.queue_list.count() > 0:
            self.queue_list.takeItem(0)

        # 启动下载线程
        worker = DownloadWorker(album_ids, photo_ids, option)
        worker.progress_signal.connect(self._on_progress)
        worker.message_signal.connect(self._on_message)
        worker.finished_signal.connect(self._on_download_finished)
        worker.start()
        self.download_workers.append(worker)

    def _on_progress(self, progress: DownloadProgress):
        if progress.status == TaskStatus.RUNNING:
            self.status_label.setText(f"🟡 下载中... {progress.completed_photos}/{progress.total_photos}章")
            if progress.total_photos > 0:
                base = (progress.completed_photos - 1) / max(progress.total_photos, 1) * 100
                inc = 0
                if progress.total_images > 0 and progress.total_photos > 0:
                    inc = (progress.completed_images / progress.total_images) * (100 / progress.total_photos)
                self.progress_bar.setValue(min(int(base + inc), 99))
            self.overview_label.setText(f"📚 {progress.album_name}" if progress.album_name else "下载中...")
            self.detail_label.setText(
                f"📖 {progress.current_photo_name} [{progress.completed_images}/{progress.total_images}]"
                if progress.current_photo_name else progress.message
            )
            if progress.speed_mbps > 0:
                self.speed_label.setText(f"⚡ {progress.speed_mbps:.1f} MB/s")
        elif progress.status == TaskStatus.COMPLETED:
            self.progress_bar.setValue(100)
            self.status_label.setText("🟢 下载完成")
            self.speed_label.setText(f"⏱️ 耗时 {progress.elapsed_seconds:.1f}s")
        elif progress.status == TaskStatus.FAILED:
            self.status_label.setText(f"🔴 失败: {progress.message[:30]}")

    def _on_message(self, message: str, level: str):
        self._add_log(message, level)

    def _on_download_finished(self, success, error):
        self.download_btn.setEnabled(True)
        if success:
            self.status_label.setText("🟢 下载完成")
            self.progress_bar.setValue(100)
        else:
            self.status_label.setText("🔴 下载失败")
            self._add_log(f"下载失败: {error}", "error")

    # ========== 日志 ==========

    def _add_log(self, message: str, level: str = "info"):
        colors = {
            "error": "#f44747", "warning": "#cca700",
            "success": "#4ec9b0", "info": "#d4d4d4" if self.is_dark else "#333"
        }
        color = colors.get(level, colors["info"])
        prefix = {"error": "[ERR] ", "warning": "[WARN] ", "success": "[OK] "}.get(level, "")
        self.log_text.append(
            f'<span style="color:{color}">{prefix}{message}</span>'
        )
        # 滚动到底部
        cursor = self.log_text.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.log_text.setTextCursor(cursor)

    def _clear_log(self):
        self.log_text.clear()

    # ========== 文件浏览 ==========

    def _load_files(self):
        download_dir = self._get_download_dir()
        if not os.path.exists(download_dir):
            self.files_label.setText(f"下载目录不存在:\n{download_dir}")
            return

        lines = [f"<b>下载目录:</b> {download_dir}<br><br>"]
        items = sorted(os.listdir(download_dir), reverse=True)
        for name in items[:30]:
            full = os.path.join(download_dir, name)
            if os.path.isdir(full):
                count = sum(1 for _ in Path(full).rglob('*') if _.is_file())
                lines.append(f"📁 <b>{name}</b> — {count} 个文件<br>")
        if len(items) > 30:
            lines.append(f"<br>...还有 {len(items) - 30} 个文件夹")
        self.files_label.setText(''.join(lines))

    # ========== 文件夹 ==========

    def _open_download_dir(self):
        download_dir = self._get_download_dir()
        os.makedirs(download_dir, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(download_dir)
        elif sys.platform == "darwin":
            os.system(f"open '{download_dir}'")
        else:
            os.system(f"xdg-open '{download_dir}'")

    # ========== 测试连接 ==========

    def _test_connection(self):
        self._add_log("🔧 测试连接...", "info")
        try:
            option = JmModuleConfig.option_class().default()
            client = option.build_jm_client()
            self._add_log("✅ 连接测试成功！", "success")
        except Exception as e:
            self._add_log(f"❌ 连接测试失败: {e}", "error")

    # ========== 主题 ==========

    def _toggle_theme(self):
        self.is_dark = not self.is_dark
        self._apply_theme()

    def _apply_theme(self):
        if self.is_dark:
            self.setStyleSheet("""
                QMainWindow, QWidget { background-color: #1e1e1e; color: #d4d4d4; }
                QGroupBox { border: 1px solid #3c3c3c; border-radius: 6px; margin-top: 12px;
                           padding-top: 10px; font-weight: bold; }
                QGroupBox::title { subcontrol-origin: margin; padding: 0 8px; color: #007acc; }
                QLineEdit, QTextEdit, QListWidget {
                    background-color: #2d2d2d; border: 1px solid #3c3c3c;
                    border-radius: 4px; padding: 6px; color: #cccccc;
                }
                QPushButton {
                    background-color: #3c3c3c; border: 1px solid #555; border-radius: 4px;
                    padding: 6px 14px; color: #d4d4d4; }
                QPushButton:hover { background-color: #4a4a4a; border-color: #007acc; }
                QPushButton:disabled { background-color: #2d2d2d; color: #666; }
                QProgressBar { border: 1px solid #3c3c3c; border-radius: 4px; text-align: center;
                              background-color: #2d2d2d; color: #d4d4d4; }
                QProgressBar::chunk { background-color: #007acc; border-radius: 3px; }
                QRadioButton, QCheckBox { color: #d4d4d4; }
                QTabWidget::pane { border: 1px solid #3c3c3c; background-color: #1e1e1e; }
                QTabBar::tab { background-color: #2d2d2d; color: #999; padding: 6px 16px;
                              border: 1px solid #3c3c3c; border-bottom: none; }
                QTabBar::tab:selected { background-color: #1e1e1e; color: #007acc; }
                QStatusBar { background-color: #007acc; color: white; }
                QComboBox { background-color: #2d2d2d; border: 1px solid #3c3c3c;
                           border-radius: 4px; padding: 4px 8px; color: #cccccc; }
            """)
            self.theme_btn.setText("🌙 暗色模式")
            self.log_text.setStyleSheet(
                "background-color: #0a0a1a; color: #d4d4d4; "
                "border: 1px solid #3c3c3c; border-radius: 4px; padding: 8px;"
            )
        else:
            self.setStyleSheet("""
                QMainWindow, QWidget { background-color: #f5f5f5; color: #333; }
                QGroupBox { border: 1px solid #ddd; border-radius: 6px; margin-top: 12px;
                           padding-top: 10px; font-weight: bold; }
                QGroupBox::title { subcontrol-origin: margin; padding: 0 8px; color: #0078d4; }
                QLineEdit, QTextEdit, QListWidget {
                    background-color: #fff; border: 1px solid #ccc;
                    border-radius: 4px; padding: 6px; color: #333;
                }
                QPushButton {
                    background-color: #e1e1e1; border: 1px solid #ccc; border-radius: 4px;
                    padding: 6px 14px; color: #333; }
                QPushButton:hover { background-color: #d0d0d0; border-color: #0078d4; }
                QPushButton:disabled { background-color: #f0f0f0; color: #999; }
                QProgressBar { border: 1px solid #ccc; border-radius: 4px; text-align: center;
                              background-color: #e1e1e1; color: #333; }
                QProgressBar::chunk { background-color: #0078d4; border-radius: 3px; }
                QRadioButton, QCheckBox { color: #333; }
                QTabWidget::pane { border: 1px solid #ccc; background-color: #fff; }
                QTabBar::tab { background-color: #e1e1e1; color: #666; padding: 6px 16px;
                              border: 1px solid #ccc; border-bottom: none; }
                QTabBar::tab:selected { background-color: #fff; color: #0078d4; }
                QStatusBar { background-color: #0078d4; color: white; }
                QComboBox { background-color: #fff; border: 1px solid #ccc;
                           border-radius: 4px; padding: 4px 8px; color: #333; }
            """)
            self.theme_btn.setText("☀️ 亮色模式")
            self.log_text.setStyleSheet(
                "background-color: #fff; color: #333; "
                "border: 1px solid #ccc; border-radius: 4px; padding: 8px;"
            )

    def closeEvent(self, event):
        """关闭窗口时清理"""
        unregister_callbacks()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Jmcomic Downloader")
    app.setApplicationVersion("3.0.0")

    window = JmcomicPySide6GUI()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
