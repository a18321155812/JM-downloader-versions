"""
Web GUI - Jmcomic 下载器
基于 Flask + Flask-SocketIO 的 Web 界面
支持实时进度推送和多任务管理
"""
import os
import sys
import json
import uuid
import threading
from pathlib import Path

from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_socketio import SocketIO, emit

# 切换到项目目录
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_DIR)

# 导入核心模块
from gui_core import (
    register_progress_callback,
    register_message_callback,
    unregister_callbacks,
    download_with_progress,
    DownloadProgress,
    TaskStatus,
)

# 导入 Jmcomic
from jmcomic.api import create_option_by_file, create_option_by_env
from jmcomic.jm_config import JmModuleConfig

app = Flask(__name__, template_folder='templates', static_folder='static')
app.config['SECRET_KEY'] = 'jmcomic-web-gui-secret'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# 全局状态
download_tasks = {}
download_lock = threading.Lock()


def init_option(config_path=None, download_dir=None):
    """初始化 JmOption"""
    if config_path and os.path.exists(config_path):
        option = create_option_by_file(config_path)
    else:
        try:
            option = create_option_by_env()
        except Exception:
            option = JmModuleConfig.option_class().default()

    if download_dir:
        os.makedirs(download_dir, exist_ok=True)
        option.download_dir = download_dir

    return option


# ========== Flask 路由 ==========

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/info')
def api_info():
    """获取系统信息"""
    import platform
    download_dir = os.path.join(os.getcwd(), "downloads")
    try:
        option = JmModuleConfig.option_class().default()
        dl = getattr(option, 'download_dir', download_dir)
    except:
        dl = download_dir

    return jsonify({
        'version': '3.0.0',
        'python': platform.python_version(),
        'os': f"{platform.system()} {platform.release()}",
        'download_dir': dl,
        'active_tasks': len([t for t in download_tasks.values() if t.get('status') == 'running']),
    })


@app.route('/api/start', methods=['POST'])
def api_start():
    """启动下载任务"""
    data = request.json
    ids_text = data.get('ids', '').strip()
    config_path = data.get('config_path', '').strip()
    download_dir = data.get('download_dir', '').strip()
    id_type = data.get('id_type', 'auto')

    if not ids_text:
        return jsonify({'success': False, 'error': '请输入JM ID'}), 400

    # 解析ID
    from jmcomic.jm_toolkit import JmcomicText
    album_ids, photo_ids = [], []

    for item in ids_text.split():
        item = item.strip()
        if not item:
            continue
        try:
            if id_type == 'auto':
                if item.lower().startswith('p'):
                    photo_ids.append(JmcomicText.parse_to_jm_id(item[1:]))
                elif item.lower().startswith('a'):
                    album_ids.append(JmcomicText.parse_to_jm_id(item[1:]))
                else:
                    album_ids.append(JmcomicText.parse_to_jm_id(item))
            elif id_type == 'album':
                album_ids.append(JmcomicText.parse_to_jm_id(item))
            elif id_type == 'photo':
                photo_ids.append(JmcomicText.parse_to_jm_id(item))
        except Exception as e:
            return jsonify({'success': False, 'error': f'解析ID失败: {item} - {e}'}), 400

    if not album_ids and not photo_ids:
        return jsonify({'success': False, 'error': '未解析到有效ID'}), 400

    # 创建任务
    task_id = str(uuid.uuid4())[:8]

    with download_lock:
        download_tasks[task_id] = {
            'id': task_id,
            'ids': ids_text,
            'album_ids': album_ids,
            'photo_ids': photo_ids,
            'status': 'running',
            'progress': 0,
            'message': '初始化中...',
            'detail': '',
            'speed': '',
        }

    # 配置
    try:
        option = init_option(
            config_path if config_path else None,
            download_dir if download_dir else None
        )
    except Exception as e:
        return jsonify({'success': False, 'error': f'配置初始化失败: {e}'}), 500

    # 注册进度回调和消息回调（使用task_id作为前缀）
    def progress_callback(progress: DownloadProgress):
        with download_lock:
            if task_id not in download_tasks:
                return
            task = download_tasks[task_id]

            if progress.status == TaskStatus.RUNNING:
                task['status'] = 'running'
                task['message'] = progress.message
                task['detail'] = progress.current_photo_name
                if progress.total_photos > 0:
                    base = (progress.completed_photos - 1) / max(progress.total_photos, 1) * 100
                    inc = (progress.completed_images / max(progress.total_images, 1)) * (100 / max(progress.total_photos, 1))
                    task['progress'] = min(int(base + inc), 99)
                if progress.speed_mbps > 0:
                    task['speed'] = f"{progress.speed_mbps:.1f} MB/s"
                task['album_name'] = progress.album_name
                task['photo_completed'] = progress.completed_photos
                task['photo_total'] = progress.total_photos
            elif progress.status == TaskStatus.COMPLETED:
                task['status'] = 'completed'
                task['progress'] = 100
                task['message'] = '下载完成'
                task['speed'] = f"耗时 {progress.elapsed_seconds:.1f}s" if progress.elapsed_seconds > 0 else ""
            elif progress.status == TaskStatus.FAILED:
                task['status'] = 'failed'
                task['message'] = progress.message

            socketio.emit('task_update', task)

    def message_callback(message: str, level: str):
        socketio.emit('log', {'task_id': task_id, 'message': message, 'level': level})

    register_progress_callback(progress_callback)
    register_message_callback(message_callback)

    # 启动下载线程
    def run():
        try:
            success, error = download_with_progress(album_ids, photo_ids, option, task_id)
            if not success:
                with download_lock:
                    if task_id in download_tasks:
                        download_tasks[task_id]['status'] = 'failed'
                        download_tasks[task_id]['message'] = str(error)[:100]
                        socketio.emit('task_update', download_tasks[task_id])
        except Exception as e:
            with download_lock:
                if task_id in download_tasks:
                    download_tasks[task_id]['status'] = 'failed'
                    download_tasks[task_id]['message'] = str(e)[:100]
                    socketio.emit('task_update', download_tasks[task_id])
        finally:
            unregister_callbacks()

    t = threading.Thread(target=run, daemon=True)
    t.start()

    with download_lock:
        download_tasks[task_id]['thread'] = t

    return jsonify({'success': True, 'task_id': task_id})


@app.route('/api/tasks')
def api_tasks():
    """获取所有任务列表"""
    with download_lock:
        tasks = []
        for tid, t in download_tasks.items():
            tasks.append({
                'id': tid,
                'ids': t.get('ids', ''),
                'status': t.get('status', 'unknown'),
                'progress': t.get('progress', 0),
                'message': t.get('message', ''),
                'album_name': t.get('album_name', ''),
                'speed': t.get('speed', ''),
                'photo_completed': t.get('photo_completed', 0),
                'photo_total': t.get('photo_total', 0),
            })
    return jsonify({'tasks': tasks})


@app.route('/api/cancel/<task_id>', methods=['POST'])
def api_cancel(task_id):
    """取消任务"""
    with download_lock:
        if task_id in download_tasks:
            download_tasks[task_id]['status'] = 'cancelled'
            socketio.emit('task_update', download_tasks[task_id])
            return jsonify({'success': True})
    return jsonify({'success': False, 'error': '任务不存在'}), 404


@app.route('/api/clear')
def api_clear():
    """清除已完成/失败的任务"""
    with download_lock:
        to_remove = [tid for tid, t in download_tasks.items()
                     if t.get('status') in ('completed', 'failed', 'cancelled')]
        for tid in to_remove:
            del download_tasks[tid]
    return jsonify({'success': True, 'cleared': len(to_remove)})


@app.route('/api/open_folder')
def api_open_folder():
    """打开下载目录"""
    try:
        download_dir = os.path.join(os.getcwd(), "downloads")
        os.makedirs(download_dir, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(download_dir)
        elif sys.platform == "darwin":
            os.system(f"open '{download_dir}'")
        else:
            os.system(f"xdg-open '{download_dir}'")
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/browse')
def api_browse():
    """浏览下载目录内容"""
    try:
        download_dir = os.path.join(os.getcwd(), "downloads")
        if not os.path.exists(download_dir):
            return jsonify({'files': [], 'dir': download_dir})

        items = []
        for name in os.listdir(download_dir):
            full = os.path.join(download_dir, name)
            if os.path.isdir(full):
                count = len([f for f in os.listdir(full) if os.path.isfile(os.path.join(full, f))])
                items.append({'name': name, 'type': 'folder', 'files': count})
        items.sort(key=lambda x: x['name'], reverse=True)
        return jsonify({'files': items[:20], 'dir': download_dir})
    except Exception as e:
        return jsonify({'error': str(e), 'files': []}), 500


# ========== SocketIO 事件 ==========

@socketio.on('connect')
def on_connect():
    """客户端连接"""
    emit('connected', {'status': 'ok'})
    # 发送当前任务状态
    with download_lock:
        for tid, t in download_tasks.items():
            emit('task_update', {
                'id': tid,
                'ids': t.get('ids', ''),
                'status': t.get('status', 'unknown'),
                'progress': t.get('progress', 0),
                'message': t.get('message', ''),
            })


def main():
    print("=" * 60)
    print("  Jmcomic Web GUI 服务器 v3.0")
    print("=" * 60)
    print()
    print("  启动后请在浏览器中打开: http://localhost:5000")
    print("  按 Ctrl+C 停止服务器")
    print()
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)


if __name__ == '__main__':
    main()
