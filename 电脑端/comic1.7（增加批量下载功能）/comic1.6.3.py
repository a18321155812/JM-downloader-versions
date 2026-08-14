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
        self.root.geometry("700x700")  # 增加窗口高度以容纳批量下载功能
        
        # 设置窗口图标（可选）
        try:
            self.root.iconbitmap(default='icon.ico')
        except:
            pass
        
        # 创建界面
        self.create_widgets()
        
        # 下载状态
        self.downloading = False
        self.paused = False
        self.stop_requested = False
        self.current_comic_index = 0  # 当前下载的漫画索引
        self.total_comics = 0  # 总漫画数
        self.comic_ids = []  # 漫画ID列表
        
        # 日志队列
        self.log_queue = queue.Queue()
        
        # 定期更新日志
        self.update_log()
    
    def create_widgets(self):
        """创建界面组件"""
        
        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 标题
        title_label = ttk.Label(main_frame, text="📚 漫画下载器v1.7", font=("微软雅黑", 14, "bold"))
        title_label.grid(row=0, column=0, columnspan=3, pady=10)
        
        # 漫画ID输入 - 单本
        ttk.Label(main_frame, text="单本漫画ID:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.id_entry = ttk.Entry(main_frame, width=30)
        self.id_entry.grid(row=1, column=1, pady=5, padx=5)
        self.id_entry.insert(0, "1136963")  # 默认填入示例ID
        
        # 示例按钮
        ttk.Button(main_frame, text="查看示例", command=self.show_example, width=10).grid(row=1, column=2, pady=5)
        
        # 批量漫画ID输入
        ttk.Label(main_frame, text="批量下载ID:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.batch_entry = ttk.Entry(main_frame, width=30)
        self.batch_entry.grid(row=2, column=1, pady=5, padx=5)
        self.batch_entry.insert(0, "1136963-1136964-1136965")  # 默认批量示例
        
        # 批量下载示例按钮
        ttk.Button(main_frame, text="批量示例", command=self.show_batch_example, width=10).grid(row=2, column=2, pady=5)
        
        # 批量下载提示
        batch_tip = ttk.Label(main_frame, text="多个ID用'-'分隔，例如: 1001-1002-1003", foreground="blue")
        batch_tip.grid(row=3, column=0, columnspan=3, sticky=tk.W, pady=(0, 10))
        
        # 保存位置
        ttk.Label(main_frame, text="保存位置:").grid(row=4, column=0, sticky=tk.W, pady=5)
        self.path_var = tk.StringVar(value=os.path.join(os.getcwd(), "漫画"))
        self.path_entry = ttk.Entry(main_frame, textvariable=self.path_var, width=30)
        self.path_entry.grid(row=4, column=1, pady=5, padx=5)
        
        # 浏览按钮
        ttk.Button(main_frame, text="浏览", command=self.browse_folder, width=10).grid(row=4, column=2, pady=5)
        
        # 选项
        ttk.Label(main_frame, text="下载选项:").grid(row=5, column=0, sticky=tk.W, pady=5)
        
        options_frame = ttk.Frame(main_frame)
        options_frame.grid(row=5, column=1, columnspan=2, sticky=tk.W, pady=5)
        
        self.max_pages_var = tk.IntVar(value=100)
        ttk.Label(options_frame, text="最多页数:").grid(row=0, column=0, sticky=tk.W)
        pages_spinbox = ttk.Spinbox(options_frame, from_=10, to=500, textvariable=self.max_pages_var, width=8)
        pages_spinbox.grid(row=0, column=1, padx=5)
        
        self.check_var = tk.BooleanVar(value=True)
        self.smart_check = ttk.Checkbutton(options_frame, text="智能检测", variable=self.check_var)
        self.smart_check.grid(row=0, column=2, padx=10)
        
        # 添加智能检测提示
        ttk.Label(options_frame, text="(先检测图片是否存在)").grid(row=0, column=3, padx=5)
        
        # 控制按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=6, column=0, columnspan=3, pady=10)
        
        self.start_button = ttk.Button(button_frame, text="🚀 开始下载", command=self.start_download, width=12)
        self.start_button.grid(row=0, column=0, padx=5)
        
        self.batch_button = ttk.Button(button_frame, text="📚 批量下载", command=self.start_batch_download, width=12)
        self.batch_button.grid(row=0, column=1, padx=5)
        
        self.pause_button = ttk.Button(button_frame, text="⏸️ 暂停", command=self.toggle_pause, width=12, state=tk.DISABLED)
        self.pause_button.grid(row=0, column=2, padx=5)
        
        self.stop_button = ttk.Button(button_frame, text="🛑 停止", command=self.stop_download, width=12, state=tk.DISABLED)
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
        
        # 创建滚动文本框
        self.log_text = scrolledtext.ScrolledText(log_frame, width=85, height=15, bg='#2B2B2B', fg='white')
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 底部按钮
        bottom_frame = ttk.Frame(main_frame)
        bottom_frame.grid(row=12, column=0, columnspan=4, pady=10)
        
        ttk.Button(bottom_frame, text="📂 打开文件夹", command=self.open_folder, width=12).grid(row=0, column=0, padx=5)
        ttk.Button(bottom_frame, text="🗑️ 清空日志", command=self.clear_log, width=12).grid(row=0, column=1, padx=5)
        ttk.Button(bottom_frame, text="ℹ️ 帮助", command=self.show_help, width=12).grid(row=0, column=2, padx=5)
        ttk.Button(bottom_frame, text="❌ 退出", command=self.root.quit, width=12).grid(row=0, column=3, padx=5)
        
        # 配置网格权重
        main_frame.columnconfigure(1, weight=1)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
    
    def show_example(self):
        """显示单本示例"""
        self.id_entry.delete(0, tk.END)
        self.id_entry.insert(0, "1136963")
        self.add_log("已填入示例ID: 1136963")
    
    def show_batch_example(self):
        """显示批量示例"""
        self.batch_entry.delete(0, tk.END)
        self.batch_entry.insert(0, "1136963-1136964-1136965")
        self.add_log("已填入批量示例ID: 1136963-1136964-1136965")
    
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
                self.log_text.see(tk.END)  # 自动滚动到底部
        except queue.Empty:
            pass
        
        # 每100毫秒检查一次
        self.root.after(100, self.update_log)
    
    def check_image_exists(self, url, headers):
        """检查图片是否存在"""
        try:
            response = requests.head(url, headers=headers, timeout=5, allow_redirects=True)
            if response.status_code == 200:
                content_type = response.headers.get('Content-Type', '').lower()
                return 'image' in content_type
        except:
            pass
        return False
    
    def download_comic(self, comic_id, save_path, max_pages, smart_check, comic_index=1, total_comics=1):
        """下载单本漫画"""
        try:
            # 创建漫画目录
            comic_dir = os.path.join(save_path, f"漫画_{comic_id}")
            if not os.path.exists(comic_dir):
                os.makedirs(comic_dir)
            
            # 如果是批量下载，显示当前进度
            if total_comics > 1:
                self.add_log(f"[{comic_index}/{total_comics}] 开始下载漫画 {comic_id}")
            else:
                self.add_log(f"开始下载漫画 {comic_id}")
                
            self.add_log(f"保存到: {comic_dir}")
            self.add_log(f"最多下载 {max_pages} 页")
            
            # 请求头
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Referer': f'https://18comic.vip/photo/{comic_id}'
            }
            
            success_count = 0
            fail_count = 0
            total_pages = max_pages
            
            # 首先尝试检测漫画的实际长度
            if smart_check:
                self.add_log("正在检测漫画实际长度...")
                detected_pages = 0
                
                # 尝试检测前50页
                for page in range(1, 51):
                    if self.stop_requested:
                        break
                    
                    # 尝试不同格式
                    formats = ['webp', 'jpg', 'png']
                    found = False
                    
                    for fmt in formats:
                        url = f"https://cdn-msp2.18comic.vip/media/photos/{comic_id}/{page:05d}.{fmt}"
                        if self.check_image_exists(url, headers):
                            detected_pages = page
                            found = True
                            break
                        # 尝试3位数字格式
                        url_3digit = f"https://cdn-msp2.18comic.vip/media/photos/{comic_id}/{page:03d}.{fmt}"
                        if self.check_image_exists(url_3digit, headers):
                            detected_pages = page
                            found = True
                            break
                    
                    if not found:
                        # 连续3页没找到，结束检测
                        if page > 3 and detected_pages == 0:
                            break
                
                if detected_pages > 0:
                    total_pages = min(max_pages, detected_pages + 10)  # 多检测10页
                    self.add_log(f"检测到漫画大约有 {detected_pages} 页")
            
            # 开始下载
            for page in range(1, total_pages + 1):
                if self.stop_requested:
                    self.add_log("下载已停止")
                    break
                
                # 检查暂停
                while self.paused and not self.stop_requested:
                    time.sleep(0.5)
                
                # 更新进度
                progress_percent = int((page / total_pages) * 100)
                self.root.after(0, lambda p=progress_percent: self.progress.configure(value=p))
                
                # 尝试不同格式
                formats = ['webp', 'jpg', 'png']
                downloaded = False
                
                for fmt in formats:
                    # 首先尝试5位数字格式 (00001.webp)
                    url = f"https://cdn-msp2.18comic.vip/media/photos/{comic_id}/{page:05d}.{fmt}"
                    filename = f"{page:05d}.{fmt}"
                    
                    try:
                        response = requests.get(url, headers=headers, timeout=10, stream=True)
                        
                        if response.status_code == 200:
                            # 保存文件
                            filepath = os.path.join(comic_dir, filename)
                            
                            with open(filepath, 'wb') as f:
                                for chunk in response.iter_content(chunk_size=8192):
                                    if chunk:
                                        f.write(chunk)
                            
                            # 检查文件大小
                            if os.path.exists(filepath) and os.path.getsize(filepath) > 1024:
                                file_size = os.path.getsize(filepath) / 1024
                                if total_comics > 1:
                                    self.add_log(f"[{comic_index}/{total_comics}] ✓ 第{page}页下载成功 ({fmt.upper()}, {file_size:.1f}KB)")
                                else:
                                    self.add_log(f"✓ 第{page}页下载成功 ({fmt.upper()}, {file_size:.1f}KB)")
                                success_count += 1
                                downloaded = True
                                break
                            else:
                                # 删除无效文件
                                if os.path.exists(filepath):
                                    os.remove(filepath)
                        
                    except Exception as e:
                        # 如果5位数字失败，尝试3位数字格式 (001.webp)
                        try:
                            url_3digit = f"https://cdn-msp2.18comic.vip/media/photos/{comic_id}/{page:03d}.{fmt}"
                            filename_3digit = f"{page:03d}.{fmt}"
                            
                            response = requests.get(url_3digit, headers=headers, timeout=10, stream=True)
                            
                            if response.status_code == 200:
                                filepath = os.path.join(comic_dir, filename_3digit)
                                
                                with open(filepath, 'wb') as f:
                                    for chunk in response.iter_content(chunk_size=8192):
                                        if chunk:
                                            f.write(chunk)
                                
                                if os.path.exists(filepath) and os.path.getsize(filepath) > 1024:
                                    file_size = os.path.getsize(filepath) / 1024
                                    if total_comics > 1:
                                        self.add_log(f"[{comic_index}/{total_comics}] ✓ 第{page}页下载成功 (3位格式, {fmt.upper()}, {file_size:.1f}KB)")
                                    else:
                                        self.add_log(f"✓ 第{page}页下载成功 (3位格式, {fmt.upper()}, {file_size:.1f}KB)")
                                    success_count += 1
                                    downloaded = True
                                    break
                        except:
                            continue
                
                if not downloaded:
                    if total_comics > 1:
                        self.add_log(f"[{comic_index}/{total_comics}] × 第{page}页不存在")
                    else:
                        self.add_log(f"× 第{page}页不存在")
                    fail_count += 1
                    if fail_count >= 5:  # 连续5页失败则停止
                        self.add_log("连续5页下载失败，结束下载")
                        break
                else:
                    fail_count = 0
                
                # 随机延迟
                time.sleep(random.uniform(0.5, 1.5))
            
            # 下载完成
            if total_comics > 1:
                self.add_log(f"[{comic_index}/{total_comics}] 下载完成！成功下载 {success_count} 页，失败 {fail_count} 页")
            else:
                self.add_log(f"下载完成！成功下载 {success_count} 页，失败 {fail_count} 页")
                
            if success_count == 0:
                self.add_log("提示：可能是漫画ID错误，或图片命名规则不同")
                self.add_log("尝试：1. 确认漫画ID正确 2. 尝试其他漫画ID")
            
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
                
                # 更新批量下载状态
                self.current_comic_index = index
                batch_status = f"正在下载第 {index}/{self.total_comics} 本漫画 (ID: {comic_id})"
                self.root.after(0, lambda s=batch_status: self.batch_status_label.config(text=s))
                
                # 下载单本漫画
                self.download_comic(comic_id, save_path, max_pages, smart_check, index, self.total_comics)
                
                # 如果不是最后一本，添加分隔线
                if index < self.total_comics and not self.stop_requested:
                    self.add_log("="*50)
                    time.sleep(2)  # 漫画之间的间隔
            
            # 批量下载完成
            if self.stop_requested:
                self.add_log(f"批量下载已停止，已完成 {self.current_comic_index-1}/{self.total_comics} 本")
            else:
                self.add_log("="*50)
                self.add_log(f"✅ 批量下载完成！共下载 {self.total_comics} 本漫画")
                
        except Exception as e:
            self.add_log(f"批量下载出错: {str(e)}")
        
        finally:
            # 下载完成，更新界面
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
        """解析漫画ID输入，支持单个ID和批量ID"""
        if not id_input:
            return []
        
        # 去除空格
        id_input = id_input.strip()
        
        # 检查是否包含"-"，表示批量ID
        if '-' in id_input:
            # 分割ID
            id_parts = id_input.split('-')
            comic_ids = []
            
            for part in id_parts:
                part = part.strip()
                if part:
                    # 尝试处理范围格式，如 1001-1005
                    if part.isdigit():
                        comic_ids.append(part)
                    else:
                        # 如果有其他非数字字符，跳过
                        self.add_log(f"警告: 忽略无效ID '{part}'")
            
            return comic_ids
        else:
            # 单个ID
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
        
        # 清空批量输入框，避免混淆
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
        
        # 清空单本输入框，避免混淆
        self.id_entry.delete(0, tk.END)
        
        self._start_download_process(comic_ids, save_path, max_pages, smart_check, is_batch=True)
    
    def _start_download_process(self, comic_ids, save_path, max_pages, smart_check, is_batch=False):
        """开始下载处理"""
        if not save_path:
            save_path = os.path.join(os.getcwd(), "漫画")
            self.path_var.set(save_path)
        
        # 创建保存目录
        if not os.path.exists(save_path):
            os.makedirs(save_path)
        
        # 清空日志
        self.log_text.delete(1.0, tk.END)
        
        # 更新界面状态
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
        
        # 启动下载线程
        if is_batch and len(comic_ids) > 1:
            thread = threading.Thread(
                target=self.batch_download_comics,
                args=(comic_ids, save_path, max_pages, smart_check),
                daemon=True
            )
        else:
            # 单本下载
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
    
    def show_help(self):
        """显示帮助"""
        help_text = """漫画下载器 使用说明 (批量下载版)

1. 单本下载：
   - 在"单本漫画ID"中输入一个漫画ID
   - 点击"开始下载"按钮

2. 批量下载：
   - 在"批量下载ID"中输入多个漫画ID，用"-"分隔
   - 例如：1136963-1136964-1136965
   - 点击"批量下载"按钮

3. 如何获取漫画ID？
   - 在网站URL中找到数字部分
   - 例如：https://18comic.vip/photo/1136963
     -> 漫画ID就是 1136963

4. 批量下载示例：
   - 1136963-1136964-1136965  (下载这三本漫画)
   - 1001-1002-1003-1004-1005 (下载这五本漫画)
   - 2001 (单个ID也可以用批量框)

5. 修复内容：
   - 支持5位数字图片命名（00001.webp）
   - 同时支持3位数字格式（001.webp）
   - 添加智能检测功能
   - 显示文件大小
   - 更好的错误处理

6. 功能说明：
   - 🚀 开始下载：下载单本漫画
   - 📚 批量下载：下载多本漫画
   - ⏸️ 暂停：暂停当前下载
   - 🛑 停止：停止当前下载
   - 📂 打开文件夹：打开保存目录
   - 🗑️ 清空日志：清空日志内容
   - 智能检测：自动检测漫画实际长度

7. 常见问题：
   - 如果下载失败，请确认漫画ID正确
   - 部分漫画可能需要科学上网
   - 下载速度受网络影响

8. 测试漫画ID：
   - 1136963（单本示例）
   - 1136963-1136964-1136965（批量示例）
   - 其他可用的ID可以在网站上查找"""
        
        messagebox.showinfo("帮助", help_text)

def main():
    """主函数"""
    root = tk.Tk()
    app = ComicDownloaderGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()
