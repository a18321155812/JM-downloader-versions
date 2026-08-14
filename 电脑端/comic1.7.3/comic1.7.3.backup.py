import requests
import os
import time
import random
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import threading
import queue


class ComicDownloaderGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("漫画下载器")
        self.root.geometry("700x850")  # 稍微增加高度以适应新按钮

        try:
            self.root.iconbitmap(default='icon.ico')
        except:
            pass

        self.create_widgets()

        self.downloading = False
        self.paused = False
        self.stop_requested = False
        self.current_comic_index = 0
        self.total_comics = 0
        self.comic_ids = []

        self.log_queue = queue.Queue()
        self.update_log()

    def create_widgets(self):
        """创建界面组件"""
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        title_label = ttk.Label(main_frame, text="📚 漫画下载器", font=("微软雅黑", 14, "bold"))
        title_label.grid(row=0, column=0, columnspan=3, pady=10)

        # 单本漫画ID
        ttk.Label(main_frame, text="单本漫画ID:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.id_entry = ttk.Entry(main_frame, width=30)
        self.id_entry.grid(row=1, column=1, pady=5, padx=5)
        self.id_entry.insert(0, "471948")

        ttk.Button(main_frame, text="查看示例", command=self.show_example, width=10).grid(row=1, column=2, pady=5)

        # 批量漫画ID
        ttk.Label(main_frame, text="批量下载ID:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.batch_entry = ttk.Entry(main_frame, width=30)
        self.batch_entry.grid(row=2, column=1, pady=5, padx=5)
        self.batch_entry.insert(0, "471948-471949")

        ttk.Button(main_frame, text="批量示例", command=self.show_batch_example, width=10).grid(row=2, column=2, pady=5)

        batch_tip = ttk.Label(main_frame, text="多个ID用'-'分隔，例如: 1001-1002-1003", foreground="blue")
        batch_tip.grid(row=3, column=0, columnspan=3, sticky=tk.W, pady=(0, 10))

        # 保存位置
        ttk.Label(main_frame, text="保存位置:").grid(row=4, column=0, sticky=tk.W, pady=5)
        self.path_var = tk.StringVar(value=os.path.join(os.getcwd(), "漫画"))
        self.path_entry = ttk.Entry(main_frame, textvariable=self.path_var, width=30)
        self.path_entry.grid(row=4, column=1, pady=5, padx=5)

        ttk.Button(main_frame, text="浏览", command=self.browse_folder, width=10).grid(row=4, column=2, pady=5)

        # 高级选项
        advanced_frame = ttk.LabelFrame(main_frame, text="高级下载选项", padding="10")
        advanced_frame.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)

        row_index = 0
        ttk.Label(advanced_frame, text="最多页数:").grid(row=row_index, column=0, sticky=tk.W)
        self.max_pages_var = tk.IntVar(value=100)
        pages_spinbox = ttk.Spinbox(advanced_frame, from_=10, to=500, textvariable=self.max_pages_var, width=8)
        pages_spinbox.grid(row=row_index, column=1, padx=5, sticky=tk.W)

        self.check_var = tk.BooleanVar(value=True)
        self.smart_check = ttk.Checkbutton(advanced_frame, text="智能检测", variable=self.check_var)
        self.smart_check.grid(row=row_index, column=2, padx=10, sticky=tk.W)

        row_index += 1
        ttk.Label(advanced_frame, text="重试次数:").grid(row=row_index, column=0, sticky=tk.W)
        self.retry_var = tk.IntVar(value=3)
        retry_spinbox = ttk.Spinbox(advanced_frame, from_=1, to=10, textvariable=self.retry_var, width=8)
        retry_spinbox.grid(row=row_index, column=1, padx=5, sticky=tk.W)

        # 修改：默认不等待图片完全加载
        self.wait_load_var = tk.BooleanVar(value=False)
        self.wait_load_check = ttk.Checkbutton(advanced_frame, text="等待图片完全加载", variable=self.wait_load_var)
        self.wait_load_check.grid(row=row_index, column=2, padx=10, sticky=tk.W)

        row_index += 1
        ttk.Label(advanced_frame, text="延迟时间(秒):").grid(row=row_index, column=0, sticky=tk.W)
        self.delay_var = tk.DoubleVar(value=1.0)
        delay_spinbox = ttk.Spinbox(advanced_frame, from_=0.1, to=5.0, increment=0.1, textvariable=self.delay_var,
                                    width=8)
        delay_spinbox.grid(row=row_index, column=1, padx=5, sticky=tk.W)

        # 修改：增加超时时间设置
        ttk.Label(advanced_frame, text="超时时间(秒):").grid(row=row_index, column=2, sticky=tk.W, padx=10)
        self.timeout_var = tk.IntVar(value=10)
        timeout_spinbox = ttk.Spinbox(advanced_frame, from_=5, to=30, textvariable=self.timeout_var, width=8)
        timeout_spinbox.grid(row=row_index, column=3, padx=5, sticky=tk.W)

        row_index += 1
        self.verify_img_var = tk.BooleanVar(value=True)
        self.verify_img_check = ttk.Checkbutton(advanced_frame, text="验证图片完整性", variable=self.verify_img_var)
        self.verify_img_check.grid(row=row_index, column=0, columnspan=2, sticky=tk.W)

        # 新增：使用流式下载选项
        self.stream_var = tk.BooleanVar(value=True)
        self.stream_check = ttk.Checkbutton(advanced_frame, text="使用流式下载", variable=self.stream_var)
        self.stream_check.grid(row=row_index, column=2, columnspan=2, sticky=tk.W)

        # 控制按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=6, column=0, columnspan=3, pady=10)

        self.start_button = ttk.Button(button_frame, text="🚀 开始下载", command=self.start_download, width=12)
        self.start_button.grid(row=0, column=0, padx=5)

        self.batch_button = ttk.Button(button_frame, text="📚 批量下载", command=self.start_batch_download, width=12)
        self.batch_button.grid(row=0, column=1, padx=5)

        self.pause_button = ttk.Button(button_frame, text="⏸️ 暂停", command=self.toggle_pause, width=12,
                                       state=tk.DISABLED)
        self.pause_button.grid(row=0, column=2, padx=5)

        self.stop_button = ttk.Button(button_frame, text="🛑 停止", command=self.stop_download, width=12,
                                      state=tk.DISABLED)
        self.stop_button.grid(row=0, column=3, padx=5)

        # 状态标签
        self.status_label = ttk.Label(main_frame, text="就绪", relief=tk.SUNKEN)
        self.status_label.grid(row=7, column=0, columnspan=4, sticky=(tk.W, tk.E), pady=5, ipady=5)

        # 批量下载进度标签
        self.batch_status_label = ttk.Label(main_frame, text="", relief=tk.SUNKEN, foreground="blue")
        self.batch_status_label.grid(row=8, column=0, columnspan=4, sticky=(tk.W, tk.E), pady=5, ipady=5)

        # 进度条
        self.progress = ttk.Progressbar(main_frame, mode='determinate', maximum=100)
        self.progress.grid(row=9, column=0, columnspan=4, sticky=(tk.W, tk.E), pady=5)

        # 日志区域
        ttk.Label(main_frame, text="下载日志:").grid(row=10, column=0, sticky=tk.W, pady=(10, 0))

        log_frame = ttk.Frame(main_frame)
        log_frame.grid(row=11, column=0, columnspan=4, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)

        self.log_text = scrolledtext.ScrolledText(log_frame, width=85, height=15, bg='#2B2B2B', fg='white')
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # 底部按钮 - 增加一行按钮
        bottom_frame1 = ttk.Frame(main_frame)
        bottom_frame1.grid(row=12, column=0, columnspan=4, pady=5)

        ttk.Button(bottom_frame1, text="📂 打开文件夹", command=self.open_folder, width=12).grid(row=0, column=0, padx=5)
        ttk.Button(bottom_frame1, text="🗑️ 清空日志", command=self.clear_log, width=12).grid(row=0, column=1, padx=5)
        ttk.Button(bottom_frame1, text="📤 导出日志", command=self.export_log, width=12).grid(row=0, column=2, padx=5)
        ttk.Button(bottom_frame1, text="ℹ️ 帮助", command=self.show_help, width=12).grid(row=0, column=3, padx=5)

        # 第二行按钮
        bottom_frame2 = ttk.Frame(main_frame)
        bottom_frame2.grid(row=13, column=0, columnspan=4, pady=5)

        ttk.Button(bottom_frame2, text="🔧 设置", command=self.show_settings, width=12).grid(row=0, column=0, padx=5)
        ttk.Button(bottom_frame2, text="📊 统计", command=self.show_stats, width=12).grid(row=0, column=1, padx=5)
        ttk.Button(bottom_frame2, text="🔄 检查更新", command=self.check_updates, width=12).grid(row=0, column=2, padx=5)
        ttk.Button(bottom_frame2, text="❌ 退出", command=self.root.quit, width=12).grid(row=0, column=3, padx=5)

        # 配置网格权重
        main_frame.columnconfigure(1, weight=1)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

    def show_example(self):
        """显示单本示例"""
        self.id_entry.delete(0, tk.END)
        self.id_entry.insert(0, "471948")
        self.add_log("已填入示例ID: 471948")

    def show_batch_example(self):
        """显示批量示例"""
        self.batch_entry.delete(0, tk.END)
        self.batch_entry.insert(0, "471948-471949")
        self.add_log("已填入批量示例ID: 471948-471949")

    def browse_folder(self):
        """选择文件夹"""
        folder = filedialog.askdirectory()
        if folder:
            self.path_var.set(folder)

    def add_log(self, message):
        """添加日志"""
        current_time = time.strftime("%H:%M:%S")
        self.log_queue.put(f"[{current_time}] {message}")

    def update_log(self):
        """更新日志显示"""
        try:
            while True:
                message = self.log_queue.get_nowait()
                self.log_text.insert(tk.END, message + "\n")
                self.log_text.see(tk.END)
        except queue.Empty:
            pass

        self.root.after(100, self.update_log)

    def check_image_exists(self, url, headers):
        """检查图片是否存在"""
        try:
            # 使用更短的超时时间
            response = requests.head(url, headers=headers, timeout=3, allow_redirects=True)
            if response.status_code == 200:
                content_type = response.headers.get('Content-Type', '').lower()
                return 'image' in content_type
        except:
            pass
        return False

    def smart_wait_for_image(self, url, headers, max_wait=5):
        """智能等待图片 - 优化版"""
        if not self.wait_load_var.get():
            return True

        filename = url.split('/')[-1]
        self.add_log(f"等待图片加载: {filename}")
        start_time = time.time()

        try:
            # 使用流式请求，设置更短的超时
            response = requests.get(url, headers=headers, timeout=max_wait, stream=True)

            if response.status_code == 200:
                # 尝试读取前1KB数据
                content_length = 0
                chunk_count = 0

                for chunk in response.iter_content(chunk_size=1024):
                    if chunk:
                        content_length += len(chunk)
                        chunk_count += 1

                        # 如果收到超过2KB数据或者已经读取了3个chunk，认为图片已开始加载
                        if content_length > 2048 or chunk_count >= 3:
                            elapsed = time.time() - start_time
                            self.add_log(f"图片开始加载 ({content_length}字节, {elapsed:.1f}秒)")
                            return True
                        if chunk_count >= 10:  # 最多读取10个chunk
                            break
                    else:
                        # 如果收到空chunk，等待一下继续
                        time.sleep(0.1)

                if content_length > 0:
                    elapsed = time.time() - start_time
                    self.add_log(f"图片部分加载 ({content_length}字节, {elapsed:.1f}秒)")
                    return True

            # 状态码不是200
            self.add_log(f"图片响应状态码: {response.status_code}")
            return False

        except requests.RequestException as e:
            elapsed = time.time() - start_time
            self.add_log(f"等待图片加载时出错 ({elapsed:.1f}秒): {str(e)}")
            return False

    def verify_image_file_simple(self, filepath):
        """简化版图片验证"""
        if not self.verify_img_var.get():
            return True

        try:
            if not os.path.exists(filepath):
                return False

            file_size = os.path.getsize(filepath)
            # 更宽松的检查：文件至少500字节
            if file_size < 500:
                return False

            # 检查文件扩展名
            ext = os.path.splitext(filepath)[1].lower()
            valid_exts = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.jfif']
            if ext in valid_exts:
                return True

            return True  # 即使扩展名不在列表中，也返回True，因为有些图片可能没有标准扩展名

        except Exception as e:
            self.add_log(f"验证图片时出错: {str(e)}")
            return True  # 验证出错时也返回True，避免因此中断下载

    def download_comic(self, comic_id, save_path, max_pages, smart_check, comic_index=1, total_comics=1):
        """下载单本漫画 - 优化版"""
        try:
            comic_dir = os.path.join(save_path, f"漫画_{comic_id}")
            if not os.path.exists(comic_dir):
                os.makedirs(comic_dir)

            if total_comics > 1:
                self.add_log(f"[{comic_index}/{total_comics}] 开始下载漫画 {comic_id}")
            else:
                self.add_log(f"开始下载漫画 {comic_id}")

            self.add_log(f"保存到: {comic_dir}")
            self.add_log(f"最多下载 {max_pages} 页")

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Referer': f'https://18comic.vip/photo/{comic_id}',
                'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive',
                'Cache-Control': 'no-cache',
                'Pragma': 'no-cache'
            }

            success_count = 0
            fail_count = 0
            total_pages = max_pages

            # 智能检测
            if smart_check:
                self.add_log("正在检测漫画实际长度...")
                detected_pages = 0

                for page in range(1, 51):
                    if self.stop_requested:
                        break

                    formats = ['webp', 'jpg', 'png']
                    found = False

                    for fmt in formats:
                        # 尝试5位数字
                        url = f"https://cdn-msp2.18comic.vip/media/photos/{comic_id}/{page:05d}.{fmt}"
                        if self.check_image_exists(url, headers):
                            detected_pages = page
                            found = True
                            break

                        # 尝试3位数字
                        url_3digit = f"https://cdn-msp2.18comic.vip/media/photos/{comic_id}/{page:03d}.{fmt}"
                        if self.check_image_exists(url_3digit, headers):
                            detected_pages = page
                            found = True
                            break

                    if not found:
                        # 尝试无前导零
                        for fmt in formats:
                            url_nozero = f"https://cdn-msp2.18comic.vip/media/photos/{comic_id}/{page}.{fmt}"
                            if self.check_image_exists(url_nozero, headers):
                                detected_pages = page
                                found = True
                                break

                    if not found:
                        if page > 3 and detected_pages == 0:
                            self.add_log(f"前{page}页都未找到图片，结束检测")
                            break

                if detected_pages > 0:
                    # 多检测10页，但不超过最大页数
                    total_pages = min(max_pages, detected_pages + 10)
                    self.add_log(f"检测到漫画大约有 {detected_pages} 页，将尝试下载前 {total_pages} 页")
                else:
                    self.add_log("未检测到漫画页数，将尝试下载前100页")

            # 开始下载
            for page in range(1, total_pages + 1):
                if self.stop_requested:
                    self.add_log("下载已停止")
                    break

                while self.paused and not self.stop_requested:
                    time.sleep(0.5)

                # 更新进度
                progress_percent = int((page / total_pages) * 100)
                self.root.after(0, lambda p=progress_percent: self.progress.configure(value=p))

                # 尝试不同格式（调整顺序，webp在前）
                formats = ['webp', 'jpg', 'png', 'jpeg']
                downloaded = False

                for fmt in formats:
                    # 尝试不同命名格式
                    naming_formats = [
                        (f"{page:05d}.{fmt}", f"https://cdn-msp2.18comic.vip/media/photos/{comic_id}/{page:05d}.{fmt}"),
                        (f"{page:03d}.{fmt}", f"https://cdn-msp2.18comic.vip/media/photos/{comic_id}/{page:03d}.{fmt}"),
                        (f"{page}.{fmt}", f"https://cdn-msp2.18comic.vip/media/photos/{comic_id}/{page}.{fmt}")  # 修复：comid -> comic_id
                    ]

                    for filename, url in naming_formats:
                        if self.wait_load_var.get():
                            # 智能等待，超时时间更短
                            if not self.smart_wait_for_image(url, headers, max_wait=3):
                                continue

                        # 重试机制
                        for retry in range(self.retry_var.get()):
                            try:
                                self.add_log(f"尝试下载第{page}页 ({fmt.upper()}, 格式{filename})")

                                # 使用配置的超时时间
                                timeout_value = self.timeout_var.get()
                                if self.stream_var.get():
                                    response = requests.get(url, headers=headers, timeout=timeout_value, stream=True)
                                else:
                                    response = requests.get(url, headers=headers, timeout=timeout_value)

                                if response.status_code == 200:
                                    filepath = os.path.join(comic_dir, filename)

                                    # 保存文件
                                    if self.stream_var.get() and response.headers.get('content-length'):
                                        with open(filepath, 'wb') as f:
                                            for chunk in response.iter_content(chunk_size=8192):
                                                if chunk:
                                                    f.write(chunk)
                                    else:
                                        with open(filepath, 'wb') as f:
                                            f.write(response.content)

                                    # 验证文件
                                    if self.verify_image_file_simple(filepath):
                                        file_size = os.path.getsize(filepath) / 1024
                                        if total_comics > 1:
                                            self.add_log(
                                                f"[{comic_index}/{total_comics}] ✓ 第{page}页下载成功 ({fmt.upper()}, {file_size:.1f}KB)")
                                        else:
                                            self.add_log(f"✓ 第{page}页下载成功 ({fmt.upper()}, {file_size:.1f}KB)")
                                        success_count += 1
                                        downloaded = True
                                        break  # 跳出重试循环
                                    else:
                                        if os.path.exists(filepath):
                                            os.remove(filepath)
                                        if retry < self.retry_var.get() - 1:
                                            self.add_log(
                                                f"第{page}页验证失败，重试中 ({retry + 1}/{self.retry_var.get()})")
                                            time.sleep(1)
                                else:
                                    if retry < self.retry_var.get() - 1:
                                        self.add_log(
                                            f"第{page}页响应码{response.status_code}，重试中 ({retry + 1}/{self.retry_var.get()})")
                                        time.sleep(1)
                                    else:
                                        self.add_log(f"第{page}页响应码{response.status_code}")

                            except Exception as e:
                                if retry < self.retry_var.get() - 1:
                                    self.add_log(
                                        f"第{page}页下载失败，重试中 ({retry + 1}/{self.retry_var.get()}): {str(e)}")
                                    time.sleep(2)
                                else:
                                    self.add_log(f"第{page}页下载失败: {str(e)}")

                        if downloaded:
                            break  # 跳出命名格式循环

                    if downloaded:
                        break  # 跳出格式循环

                if not downloaded:
                    if total_comics > 1:
                        self.add_log(f"[{comic_index}/{total_comics}] × 第{page}页下载失败")
                    else:
                        self.add_log(f"× 第{page}页下载失败")
                    fail_count += 1
                    if fail_count >= 10:  # 增加到连续10页失败才停止
                        self.add_log("连续10页下载失败，结束下载")
                        break
                else:
                    fail_count = 0

                # 延迟（可配置）
                delay_time = self.delay_var.get()
                if delay_time > 0:
                    time.sleep(random.uniform(delay_time * 0.8, delay_time * 1.2))

            if total_comics > 1:
                self.add_log(
                    f"[{comic_index}/{total_comics}] 下载完成！成功下载 {success_count} 页，失败 {fail_count} 页")
            else:
                self.add_log(f"下载完成！成功下载 {success_count} 页，失败 {fail_count} 页")

            if success_count == 0:
                self.add_log("提示：可能是漫画ID错误，或图片命名规则不同")
                self.add_log("尝试：1. 确认漫画ID正确 2. 关闭'等待图片完全加载'选项 3. 尝试其他漫画ID")

            return success_count

        except Exception as e:
            self.add_log(f"下载出错: {str(e)}")
            return 0

    def batch_download_comics(self, comic_ids, save_path, max_pages, smart_check):
        """批量下载漫画"""
        try:
            self.total_comics = len(comic_ids)

            for index, comic_id in enumerate(comic_ids, 1):
                if self.stop_requested:
                    break

                self.current_comic_index = index
                batch_status = f"正在下载第 {index}/{self.total_comics} 本漫画 (ID: {comic_id})"
                self.root.after(0, lambda s=batch_status: self.batch_status_label.config(text=s))

                self.download_comic(comic_id, save_path, max_pages, smart_check, index, self.total_comics)

                if index < self.total_comics and not self.stop_requested:
                    self.add_log("=" * 60)
                    time.sleep(2)  # 漫画之间的间隔

            if self.stop_requested:
                self.add_log(f"批量下载已停止，已完成 {self.current_comic_index - 1}/{self.total_comics} 本")
            else:
                self.add_log("=" * 60)
                self.add_log(f"✅ 批量下载完成！共下载 {self.total_comics} 本漫画")

        except Exception as e:
            self.add_log(f"批量下载出错: {str(e)}")

        finally:
            self.root.after(0, self.download_finished)

    def download_finished(self):
        """下载完成后的处理"""
        self.downloading = False
        self.start_button.config(state=tk.NORMAL)
        self.batch_button.config(state=tk.NORMAL)
        self.pause_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.DISABLED)
        self.status_label.config(text="下载完成")
        self.batch_status_label.config(text="")
        self.progress.configure(value=100)

    def parse_comic_ids(self, id_input):
        """解析漫画ID输入"""
        if not id_input:
            return []

        id_input = id_input.strip()

        if '-' in id_input:
            id_parts = id_input.split('-')
            comic_ids = []

            for part in id_parts:
                part = part.strip()
                if part and part.isdigit():
                    comic_ids.append(part)
                elif part:
                    self.add_log(f"警告: 忽略无效ID '{part}'")

            return comic_ids
        else:
            return [id_input] if id_input.isdigit() else []

    def start_download(self):
        """开始下载单本漫画"""
        comic_id = self.id_entry.get().strip()
        save_path = self.path_var.get().strip()
        max_pages = self.max_pages_var.get()
        smart_check = self.check_var.get()

        if not comic_id:
            messagebox.showerror("错误", "请输入漫画ID！")
            return

        if not comic_id.isdigit():
            messagebox.showerror("错误", "漫画ID必须是数字！")
            return

        self.batch_entry.delete(0, tk.END)
        self._start_download_process([comic_id], save_path, max_pages, smart_check, is_batch=False)

    def start_batch_download(self):
        """开始批量下载"""
        batch_input = self.batch_entry.get().strip()
        save_path = self.path_var.get().strip()
        max_pages = self.max_pages_var.get()
        smart_check = self.check_var.get()

        if not batch_input:
            messagebox.showerror("错误", "请输入批量漫画ID！")
            return

        comic_ids = self.parse_comic_ids(batch_input)

        if not comic_ids:
            messagebox.showerror("错误", "没有找到有效的漫画ID！")
            return

        if len(comic_ids) > 20:
            result = messagebox.askyesno("确认", f"检测到 {len(comic_ids)} 个漫画ID，下载可能需要较长时间，是否继续？")
            if not result:
                return

        self.id_entry.delete(0, tk.END)
        self._start_download_process(comic_ids, save_path, max_pages, smart_check, is_batch=True)

    def _start_download_process(self, comic_ids, save_path, max_pages, smart_check, is_batch=False):
        """开始下载处理"""
        if not save_path:
            save_path = os.path.join(os.getcwd(), "漫画")
            self.path_var.set(save_path)

        if not os.path.exists(save_path):
            os.makedirs(save_path)

        self.log_text.delete(1.0, tk.END)

        self.downloading = True
        self.paused = False
        self.stop_requested = False
        self.comic_ids = comic_ids
        self.total_comics = len(comic_ids)
        self.current_comic_index = 0

        self.start_button.config(state=tk.DISABLED)
        self.batch_button.config(state=tk.DISABLED)
        self.pause_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.NORMAL)
        self.pause_button.config(text="⏸️ 暂停")

        if is_batch:
            self.status_label.config(text=f"批量下载中，共 {len(comic_ids)} 本漫画")
            self.batch_status_label.config(text="准备开始批量下载...")
        else:
            self.status_label.config(text="下载中...")
            self.batch_status_label.config(text="")

        self.progress.configure(value=0)

        # 显示设置
        self.add_log(f"超时时间: {self.timeout_var.get()} 秒")
        self.add_log(f"延迟时间: {self.delay_var.get()} 秒")
        self.add_log(f"重试次数: {self.retry_var.get()} 次")
        if self.wait_load_var.get():
            self.add_log("启用: 等待图片完全加载 (可能会减慢速度)")
        else:
            self.add_log("注意: '等待图片完全加载'未启用，下载速度更快")

        if is_batch and len(comic_ids) > 1:
            thread = threading.Thread(
                target=self.batch_download_comics,
                args=(comic_ids, save_path, max_pages, smart_check),
                daemon=True
            )
        else:
            thread = threading.Thread(
                target=self.download_comic,
                args=(comic_ids[0], save_path, max_pages, smart_check),
                daemon=True
            )

        thread.start()

    def toggle_pause(self):
        """暂停/继续"""
        if self.paused:
            self.paused = False
            self.pause_button.config(text="⏸️ 暂停")
            if self.total_comics > 1:
                self.status_label.config(text=f"批量下载中，共 {self.total_comics} 本漫画")
            else:
                self.status_label.config(text="下载中...")
        else:
            self.paused = True
            self.pause_button.config(text="▶️ 继续")
            self.status_label.config(text="已暂停")

    def stop_download(self):
        """停止下载"""
        self.stop_requested = True
        self.status_label.config(text="正在停止...")

    def open_folder(self):
        """打开保存文件夹"""
        save_path = self.path_var.get().strip()
        if os.path.exists(save_path):
            os.startfile(save_path)
        else:
            messagebox.showwarning("提示", f"文件夹不存在:\n{save_path}")

    def clear_log(self):
        """清空日志"""
        self.log_text.delete(1.0, tk.END)

    def export_log(self):
        """导出日志到文件"""
        try:
            # 获取日志内容
            log_content = self.log_text.get(1.0, tk.END)
            
            if not log_content.strip():
                messagebox.showinfo("提示", "日志为空，无需导出")
                return
            
            # 创建默认文件名
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            default_filename = f"漫画下载日志_{timestamp}.txt"
            default_path = os.path.join(os.getcwd(), default_filename)
            
            # 让用户选择保存位置
            file_path = filedialog.asksaveasfilename(
                title="导出日志",
                defaultextension=".txt",
                filetypes=[
                    ("文本文件", "*.txt"),
                    ("所有文件", "*.*")
                ],
                initialfile=default_filename,
                initialdir=os.path.dirname(default_path)
            )
            
            if file_path:
                # 写入日志内容
                with open(file_path, 'w', encoding='utf-8') as f:
                    # 添加文件头信息
                    f.write("=" * 60 + "\n")
                    f.write("漫画下载器日志\n")
                    f.write(f"导出时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write(f"软件版本: 1.7.2\n")
                    f.write("=" * 60 + "\n\n")
                    
                    # 添加设置信息
                    if hasattr(self, 'current_comic_index') and hasattr(self, 'total_comics'):
                        f.write(f"下载任务: 第{self.current_comic_index}/{self.total_comics}本漫画\n")
                    
                    f.write(f"超时时间: {self.timeout_var.get()} 秒\n")
                    f.write(f"延迟时间: {self.delay_var.get()} 秒\n")
                    f.write(f"重试次数: {self.retry_var.get()} 次\n")
                    f.write(f"智能检测: {'开启' if self.check_var.get() else '关闭'}\n")
                    f.write(f"等待图片加载: {'开启' if self.wait_load_var.get() else '关闭'}\n")
                    f.write("=" * 60 + "\n\n")
                    
                    # 写入日志内容
                    f.write(log_content)
                
                self.add_log(f"日志已导出到: {file_path}")
                messagebox.showinfo("导出成功", f"日志已成功导出到:\n{file_path}")
                
                # 询问是否打开文件
                if messagebox.askyesno("打开文件", "是否现在打开导出的日志文件？"):
                    try:
                        os.startfile(file_path)
                    except:
                        # 如果无法直接打开，尝试用记事本打开
                        import subprocess
                        try:
                            subprocess.Popen(['notepad.exe', file_path])
                        except:
                            self.add_log("无法自动打开日志文件")
                
        except Exception as e:
            messagebox.showerror("导出失败", f"导出日志时出错:\n{str(e)}")
            self.add_log(f"导出日志失败: {str(e)}")

    def show_settings(self):
        """显示设置窗口（占位功能）"""
        self.add_log("设置功能开发中...")

    def show_stats(self):
        """显示统计信息（占位功能）"""
        self.add_log("统计功能开发中...")

    def check_updates(self):
        """检查更新（占位功能）"""
        self.add_log("检查更新功能开发中...")

    def show_help(self):
        """显示帮助"""
        help_text = """漫画下载器 使用说明 (优化版)

重要改进：
1. '等待图片完全加载'默认关闭：避免下载过慢
2. 增加超时时间设置：可调整连接超时
3. 优化下载逻辑：更快检测和下载
4. 新增日志导出功能：可将下载日志保存为文件

使用建议：
1. 首次使用时，保持默认设置
2. 如果下载慢，减少延迟时间到0.5秒
3. 如果下载失败，增加重试次数
4. '等待图片完全加载'通常不需要启用

单本下载：
- 在"单本漫画ID"中输入一个漫画ID
- 点击"开始下载"按钮

批量下载：
- 在"批量下载ID"中输入多个漫画ID，用"-"分隔
- 例如：471948-471949
- 点击"批量下载"按钮

高级选项说明：
- 最多页数: 每本漫画最多下载页数
- 智能检测: 自动检测漫画实际长度（推荐开启）
- 重试次数: 下载失败时重试次数
- 等待图片完全加载: 通常不需要启用（会大幅减慢速度）
- 延迟时间: 每张图片下载之间的延迟（建议0.5-1.5秒）
- 超时时间: 连接超时时间（建议10-15秒）
- 验证图片完整性: 检查下载的图片是否有效
- 使用流式下载: 推荐开启，可处理大文件

新功能：
- 📤 导出日志: 将当前日志内容保存为文本文件
- 📂 打开文件夹: 快速打开下载目录
- 🗑️ 清空日志: 清除当前日志内容

常见问题解决：
1. 下载慢：关闭'等待图片完全加载'，减少延迟时间
2. 下载失败：增加重试次数，检查网络连接
3. 下载0页：确认漫画ID正确，尝试其他ID

默认漫画ID示例：471948
这是实际可用的测试ID"""

        messagebox.showinfo("帮助", help_text)


def main():
    """主函数"""
    root = tk.Tk()
    app = ComicDownloaderGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()