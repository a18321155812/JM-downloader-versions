"""
共享核心模块 - 为所有GUI提供带进度回调的下载功能
所有GUI版本（Tkinter、Web、PySide6）共用此模块
"""
import threading
import queue
import time
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class DownloadProgress:
    """下载进度数据结构"""
    task_id: str = ""
    album_id: str = ""
    album_name: str = ""
    total_photos: int = 0
    completed_photos: int = 0
    current_photo_id: str = ""
    current_photo_index: int = 0
    current_photo_name: str = ""
    total_images: int = 0
    completed_images: int = 0
    current_image_index: int = 0
    total_size_mb: float = 0.0
    downloaded_mb: float = 0.0
    status: TaskStatus = TaskStatus.PENDING
    message: str = ""
    speed_mbps: float = 0.0
    elapsed_seconds: float = 0.0
    album_page_count: int = 0


# 全局进度回调注册表
_progress_callbacks: List[Callable] = []
_message_callbacks: List[Callable] = []


def register_progress_callback(callback: Callable[[DownloadProgress], None]):
    """注册进度回调"""
    _progress_callbacks.append(callback)


def register_message_callback(callback: Callable[[str, str], None]):
    """注册消息回调 (message, level)"""
    _message_callbacks.append(callback)


def unregister_callbacks():
    """清除所有回调"""
    _progress_callbacks.clear()
    _message_callbacks.clear()


def emit_progress(progress: DownloadProgress):
    """发送进度到所有回调"""
    for cb in _progress_callbacks:
        try:
            cb(progress)
        except Exception:
            pass


def emit_message(message: str, level: str = "info"):
    """发送消息到所有回调"""
    for cb in _message_callbacks:
        try:
            cb(message, level)
        except Exception:
            pass


class ProgressDownloader:
    """
    带进度通知的下载器包装类
    包装 JmDownloader，在下载过程中发送进度和消息
    """

    def __init__(self):
        self._task_id = ""
        self._album_id = ""
        self._album_name = ""
        self._total_photos = 0
        self._completed_photos = 0
        self._start_time = 0.0
        self._total_bytes = 0
        self._album_page_count = 0
        self._lock = threading.Lock()

    def start_task(self, task_id: str, album_id: str):
        with self._lock:
            self._task_id = task_id
            self._album_id = album_id
            self._start_time = time.time()
            self._completed_photos = 0
            self._total_bytes = 0 / 1024 / 1024

    def on_album_start(self, album):
        """相册开始下载"""
        with self._lock:
            self._album_name = getattr(album, 'name', str(album.id))
            self._total_photos = len(album) if hasattr(album, '__len__') else 1
            self._album_page_count = getattr(album, 'page_count', 0)

        emit_progress(DownloadProgress(
            task_id=self._task_id,
            album_id=str(album.id),
            album_name=self._album_name,
            total_photos=self._total_photos,
            completed_photos=0,
            album_page_count=self._album_page_count,
            status=TaskStatus.RUNNING,
            message=f"开始下载相册: {self._album_name}"
        ))
        emit_message(f"📚 开始下载相册: {self._album_name} (共{self._total_photos}章)", "info")

    def on_album_done(self, album):
        """相册下载完成"""
        elapsed = time.time() - self._start_time
        emit_progress(DownloadProgress(
            task_id=self._task_id,
            album_id=str(album.id),
            album_name=self._album_name,
            total_photos=self._total_photos,
            completed_photos=self._total_photos,
            album_page_count=self._album_page_count,
            status=TaskStatus.COMPLETED,
            message=f"相册下载完成",
            elapsed_seconds=elapsed,
        ))
        emit_message(f"✅ 相册下载完成: {self._album_name}", "success")

    def on_photo_start(self, photo):
        """章节开始下载"""
        with self._lock:
            self._completed_photos += 1
            idx = getattr(photo, 'index', self._completed_photos)
            total = len(photo.from_album) if hasattr(photo, 'from_album') and photo.from_album else self._total_photos
            photo_images = len(photo) if hasattr(photo, '__len__') else 0

        emit_progress(DownloadProgress(
            task_id=self._task_id,
            album_id=str(photo.album_id),
            album_name=self._album_name,
            total_photos=total or self._total_photos,
            completed_photos=self._completed_photos,
            current_photo_id=str(photo.id),
            current_photo_index=idx,
            current_photo_name=getattr(photo, 'name', ''),
            total_images=photo_images,
            completed_images=0,
            album_page_count=self._album_page_count,
            status=TaskStatus.RUNNING,
            message=f"下载章节 {idx}/{total}: {getattr(photo, 'name', photo.id)}"
        ))
        emit_message(f"  📖 [{idx}/{total or self._total_photos}] {getattr(photo, 'name', photo.id)} ({photo_images}页)", "info")

    def on_photo_done(self, photo):
        """章节下载完成"""
        emit_message(f"  ✅ 章节完成: {getattr(photo, 'name', photo.id)}", "success")

    def on_image_done(self, image, img_save_path):
        """单张图片下载完成"""
        elapsed = time.time() - self._start_time
        with self._lock:
            try:
                import os
                if os.path.exists(img_save_path):
                    size_bytes = os.path.getsize(img_save_path)
                    self._total_bytes += size_bytes
            except Exception:
                pass

        photo = image.from_photo if hasattr(image, 'from_photo') else None
        album = photo.from_album if photo and hasattr(photo, 'from_album') else None

        photo_total = len(photo) if photo and hasattr(photo, '__len__') else 1
        photo_idx = getattr(image, 'index', 0)

        try:
            speed = (self._total_bytes / 1024 / 1024) / elapsed if elapsed > 0 else 0
        except:
            speed = 0

        emit_progress(DownloadProgress(
            task_id=self._task_id,
            album_id=str(album.id) if album else self._album_id,
            album_name=self._album_name,
            total_photos=self._total_photos,
            completed_photos=self._completed_photos,
            current_photo_id=str(photo.id) if photo else "",
            current_photo_index=getattr(photo, 'index', 0) if photo else 0,
            current_photo_name=getattr(photo, 'name', '') if photo else "",
            total_images=photo_total,
            completed_images=photo_idx,
            current_image_index=photo_idx,
            album_page_count=self._album_page_count,
            status=TaskStatus.RUNNING,
            message=f"图片 {photo_idx}/{photo_total}",
            speed_mbps=speed,
            elapsed_seconds=elapsed,
        ))


# 创建全局单例
progress_downloader = ProgressDownloader()


def create_downloader_with_progress(option):
    """
    创建一个带进度通知的 JmDownloader 实例

    通过子类化并重写回调方法来实现进度通知
    """
    from jmcomic.jm_downloader import JmDownloader as BaseDownloader

    class GuiDownloader(BaseDownloader):
        def before_album(self, album):
            super().before_album(album)
            progress_downloader.on_album_start(album)

        def after_album(self, album):
            super().after_album(album)
            progress_downloader.on_album_done(album)

        def before_photo(self, photo):
            super().before_photo(photo)
            progress_downloader.on_photo_start(photo)

        def after_photo(self, photo):
            super().after_photo(photo)
            progress_downloader.on_photo_done(photo)

        def before_image(self, image, img_save_path):
            super().before_image(image, img_save_path)

        def after_image(self, image, img_save_path):
            super().after_image(image, img_save_path)
            progress_downloader.on_image_done(image, img_save_path)

    return GuiDownloader(option)


def download_with_progress(album_ids, photo_ids, option, task_id=None):
    """
    执行带进度通知的下载

    返回 (success, error_message)
    """
    import uuid

    task_id = task_id or str(uuid.uuid4())[:8]

    try:
        from jmcomic.api import download_album, download_photo

        # 注册自定义下载器
        from jmcomic.jm_config import JmModuleConfig
        original_class = JmModuleConfig.CLASS_DOWNLOADER
        JmModuleConfig.CLASS_DOWNLOADER = lambda opt: create_downloader_with_progress(opt)

        try:
            if album_ids:
                task_id_album = f"{task_id}_album"
                progress_downloader.start_task(task_id_album, album_ids[0])
                for aid in album_ids:
                    progress_downloader.start_task(task_id_album, aid)
                    download_album(aid, option)

            if photo_ids:
                task_id_photo = f"{task_id}_photo"
                progress_downloader.start_task(task_id_photo, photo_ids[0])
                for pid in photo_ids:
                    progress_downloader.start_task(task_id_photo, pid)
                    download_photo(pid, option)
        finally:
            JmModuleConfig.CLASS_DOWNLOADER = original_class

        emit_progress(DownloadProgress(
            task_id=task_id,
            status=TaskStatus.COMPLETED,
            message="全部下载完成！"
        ))
        emit_message("✅ 全部下载任务完成！", "success")
        return True, None

    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()
        emit_progress(DownloadProgress(
            task_id=task_id,
            status=TaskStatus.FAILED,
            message=str(e)
        ))
        emit_message(f"❌ 下载失败: {str(e)}", "error")
        return False, error_detail
