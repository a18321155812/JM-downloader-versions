import requests
import os
import time
import random
import logging
import sys
import signal
import struct
from pathlib import Path

class ComicDownloader:
    def __init__(self, comic_id, save_dir=None):
        """
        初始化漫画下载器
        
        Args:
            comic_id: 漫画代号（数字）
            save_dir: 保存目录，如果为None则自动生成
        """
        self.comic_id = comic_id
        self.save_dir = save_dir
        self.is_paused = False
        self.should_stop = False
        
        # 构建完整URL
        self.url = f"https://18comic.vip/photo/{comic_id}"
        self.comic_title = f"comic_{comic_id}"
        
        # 如果未指定保存目录，自动生成
        if self.save_dir is None:
            self.save_dir = self.generate_save_dir()
        
        # 基础URL
        self.base_url = f"https://cdn-msp2.18comic.vip/media/photos/{self.comic_id}/"
        
        # 设置日志
        self.setup_logging()
        
        # 创建保存目录
        self.create_save_dir()
        
        # 初始化会话
        self.session = requests.Session()
        self.setup_headers()
        
        # 设置信号处理
        self.setup_signal_handlers()
        
        # 统计信息
        self.stats = {
            'total_downloaded': 0,
            'total_failed': 0,
            'consecutive_fails': 0,
            'max_consecutive_fails': 5,
            'start_time': time.time(),
            'end_time': None,
            'comic_length_detected': False,
            'estimated_length': 0,
            'check_ahead_count': 5
        }
    
    def setup_signal_handlers(self):
        """设置信号处理，支持Ctrl+C暂停/继续/终止"""
        def signal_handler(sig, frame):
            if not self.is_paused:
                print("\n检测到Ctrl+C，正在暂停... (再次按Ctrl+C继续，按两次Ctrl+C终止)")
                self.is_paused = True
            else:
                # 如果已经暂停，再次按Ctrl+C则询问是否终止
                print("\n已暂停，是否终止下载？(y/n): ", end='')
                import msvcrt  # Windows特定的键盘输入
                try:
                    # 给用户几秒钟时间决定
                    start_time = time.time()
                    while time.time() - start_time < 3:
                        if msvcrt.kbhit():
                            key = msvcrt.getch().decode('utf-8', errors='ignore').lower()
                            if key == 'y':
                                print("y - 终止下载")
                                self.should_stop = True
                                return
                            elif key == 'n':
                                print("n - 继续下载")
                                self.is_paused = False
                                return
                        time.sleep(0.1)
                    # 超时后继续
                    print("\n超时，继续下载...")
                    self.is_paused = False
                except:
                    # 非Windows系统或出错时使用简单方式
                    print("\n恢复下载...")
                    self.is_paused = False
        
        # 设置Ctrl+C信号处理
        signal.signal(signal.SIGINT, signal_handler)
        
        # 尝试设置SIGBREAK（Windows的终止信号）
        try:
            if hasattr(signal, 'SIGBREAK'):
                signal.signal(signal.SIGBREAK, lambda sig, frame: setattr(self, 'should_stop', True))
        except:
            pass
    
    def generate_save_dir(self):
        """根据漫画信息生成保存目录"""
        dir_name = f"comic_{self.comic_id}"[:100]
        return dir_name
    
    def setup_logging(self):
        """设置日志"""
        log_dir = "logs"
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        log_file = os.path.join(log_dir, f"comic_{self.comic_id}_{time.strftime('%Y%m%d_%H%M%S')}.log")
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(f"Comic_{self.comic_id}")
    
    def create_save_dir(self):
        """创建保存目录"""
        if not os.path.exists(self.save_dir):
            os.makedirs(self.save_dir)
            self.logger.info(f"创建保存目录: {self.save_dir}")
        else:
            self.logger.info(f"使用现有目录: {self.save_dir}")
    
    def setup_headers(self):
        """设置请求头"""
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Referer': 'https://18comic.vip/',
            'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        }
    
    def check_image_validity(self, filepath):
        """
        检查下载的图片是否有效
        
        Args:
            filepath: 文件路径
            
        Returns:
            bool: 是否有效
        """
        try:
            # 检查文件大小
            file_size = os.path.getsize(filepath)
            if file_size == 0:
                self.logger.warning(f"文件大小为0字节: {filepath}")
                return False
            
            # 检查是否为HTML/文本文件
            with open(filepath, 'rb') as f:
                header = f.read(1024)  # 读取前1024字节检查
            
            # 检查是否包含HTML/错误标记
            try:
                text_content = header.decode('utf-8', errors='ignore').lower()
                html_markers = ['<!doctype', '<html', '<script', 'error', '404', 'not found', 'access denied']
                if any(marker in text_content for marker in html_markers):
                    self.logger.warning(f"文件包含HTML/错误内容: {filepath}")
                    return False
            except:
                pass
            
            # 检查是否为有效的图片格式
            # WEBP: RIFF....WEBP
            if filepath.lower().endswith('.webp'):
                if len(header) >= 12 and header[0:4] == b'RIFF' and header[8:12] == b'WEBP':
                    return True
                # 有些WEBP文件可能以其他方式开始，尝试验证文件内容
                return file_size > 100  # 如果大于100字节，可能是有效的WEBP
            
            # JPEG: FF D8 FF
            elif filepath.lower().endswith(('.jpg', '.jpeg')):
                if len(header) >= 3 and header[0:3] == b'\xff\xd8\xff':
                    return True
                # 检查是否有JPEG结束标记
                if b'\xff\xd9' in header[-2:]:
                    return True
                return file_size > 100
            
            # PNG: 89 50 4E 47 0D 0A 1A 0A
            elif filepath.lower().endswith('.png'):
                if len(header) >= 8 and header[0:8] == b'\x89PNG\r\n\x1a\n':
                    return True
                return file_size > 100
            
            # 其他格式，检查文件大小
            return file_size > 100  # 大于100字节才认为是可能有效的
            
        except Exception as e:
            self.logger.error(f"检查文件有效性时出错: {e}")
            return False
    
    def generate_image_name(self, index):
        """
        生成图片文件名
        
        Args:
            index: 图片序号（从1开始）
        
        Returns:
            图片文件名
        """
        return f"{index:05d}.webp"
    
    def get_random_delay(self):
        """获取随机延迟时间（0.5-2秒）"""
        return random.uniform(0.5, 2.0)
    
    def quick_check_image(self, image_name, retry_count=0):
        """
        快速检查图片是否存在（HEAD请求）
        
        Args:
            image_name: 图片文件名
            retry_count: 重试次数
            
        Returns:
            bool: 是否存在
        """
        # 构建完整URL
        image_url = self.base_url + image_name
        
        # 添加时间戳参数避免缓存
        image_url_with_timestamp = f"{image_url}?t={int(time.time())}"
        
        # 设置Referer为漫画页面
        headers = self.headers.copy()
        headers['Referer'] = self.url
        
        try:
            # 使用HEAD请求快速检查
            response = self.session.head(
                image_url_with_timestamp,
                headers=headers,
                timeout=10,
                allow_redirects=True  # 允许重定向
            )
            
            # 检查重定向
            if len(response.history) > 0:
                self.logger.debug(f"图片 {image_name} 发生重定向，最终URL: {response.url}")
                # 检查最终URL是否还是图片URL
                if not response.url.startswith(self.base_url):
                    return False
            
            # 检查响应状态
            if response.status_code == 200:
                # 检查Content-Type是否为图片
                content_type = response.headers.get('Content-Type', '').lower()
                if any(img_type in content_type for img_type in ['image/webp', 'image/jpeg', 'image/png', 'image/jpg']):
                    return True
                else:
                    self.logger.debug(f"图片 {image_name} 的Content-Type不是图片: {content_type}")
                    return False
            elif response.status_code == 404:
                return False
            else:
                # 如果是服务器错误，可以重试
                if retry_count < 2 and response.status_code in [500, 502, 503, 504]:
                    time.sleep(1)
                    return self.quick_check_image(image_name, retry_count + 1)
                return False
                
        except Exception as e:
            # 如果是连接错误，可以重试
            if retry_count < 2:
                time.sleep(1)
                return self.quick_check_image(image_name, retry_count + 1)
            self.logger.debug(f"快速检查异常: {e}")
            return False
    
    def download_single_image(self, image_name, index, max_retries=3):
        """
        下载单张图片
        
        Args:
            image_name: 图片文件名
            index: 图片序号
            max_retries: 最大重试次数
        
        Returns:
            bool: 是否下载成功
        """
        # 构建完整URL
        image_url = self.base_url + image_name
        
        # 添加时间戳参数避免缓存
        image_url_with_timestamp = f"{image_url}?t={int(time.time())}"
        
        # 设置Referer为漫画页面
        headers = self.headers.copy()
        headers['Referer'] = self.url
        
        for retry in range(max_retries):
            try:
                self.logger.info(f"[{index}] 尝试下载: {image_name} (尝试 {retry+1}/{max_retries})")
                
                # 检查是否应该停止
                if self.should_stop:
                    self.logger.info("用户请求终止下载")
                    return False
                
                # 发送请求
                response = self.session.get(
                    image_url_with_timestamp,
                    headers=headers,
                    timeout=30,
                    stream=True,
                    allow_redirects=True  # 允许重定向
                )
                
                # 检查重定向
                if len(response.history) > 0:
                    self.logger.warning(f"图片 {image_name} 发生重定向")
                    # 如果重定向到非图片URL，跳过
                    final_url = response.url
                    if not any(final_url.endswith(ext) for ext in ['.webp', '.jpg', '.jpeg', '.png']):
                        self.logger.warning(f"重定向到非图片URL: {final_url}")
                        return False
                
                # 检查响应状态
                if response.status_code == 200:
                    # 检查Content-Type
                    content_type = response.headers.get('Content-Type', '').lower()
                    if not any(img_type in content_type for img_type in ['image/webp', 'image/jpeg', 'image/png', 'image/jpg']):
                        self.logger.warning(f"响应Content-Type不是图片: {content_type}")
                        return False
                    
                    # 确定文件保存路径
                    filepath = os.path.join(self.save_dir, image_name)
                    
                    # 检查文件是否已存在且有效
                    if os.path.exists(filepath):
                        if self.check_image_validity(filepath):
                            self.logger.info(f"  文件已存在且有效，跳过: {image_name}")
                            return True
                        else:
                            self.logger.warning(f"  文件已存在但无效，重新下载: {image_name}")
                            os.remove(filepath)
                    
                    # 流式保存文件
                    with open(filepath, 'wb') as f:
                        total_size = 0
                        for chunk in response.iter_content(chunk_size=8192):
                            if chunk:
                                f.write(chunk)
                                total_size += len(chunk)
                    
                    # 检查文件有效性
                    if self.check_image_validity(filepath):
                        file_size = os.path.getsize(filepath)
                        self.logger.info(f"  下载成功: {image_name} ({file_size} bytes)")
                        
                        # 重置连续失败计数
                        self.stats['consecutive_fails'] = 0
                        return True
                    else:
                        self.logger.warning(f"  下载的文件无效，删除: {image_name}")
                        if os.path.exists(filepath):
                            os.remove(filepath)
                        
                        # 如果不是最后一次重试，则等待后重试
                        if retry < max_retries - 1:
                            wait_time = (retry + 1) * 2
                            self.logger.info(f"  等待 {wait_time} 秒后重试...")
                            time.sleep(wait_time)
                            continue
                        else:
                            return False
                        
                elif response.status_code == 404:
                    self.logger.warning(f"  图片不存在 (404): {image_name}")
                    return False
                    
                else:
                    self.logger.error(f"  下载失败，状态码: {response.status_code}")
                    if retry < max_retries - 1:
                        wait_time = (retry + 1) * 2
                        self.logger.info(f"  等待 {wait_time} 秒后重试...")
                        time.sleep(wait_time)
                        continue
                    return False
                    
            except requests.exceptions.Timeout:
                self.logger.error(f"  请求超时: {image_name}")
                if retry < max_retries - 1:
                    wait_time = (retry + 1) * 2
                    self.logger.info(f"  等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                continue
                
            except requests.exceptions.ConnectionError:
                self.logger.error(f"  连接错误: {image_name}")
                if retry < max_retries - 1:
                    wait_time = (retry + 1) * 2
                    self.logger.info(f"  等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                continue
                
            except Exception as e:
                self.logger.error(f"  下载异常: {image_name} - {str(e)}")
                if retry < max_retries - 1:
                    wait_time = (retry + 1) * 2
                    self.logger.info(f"  等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                continue
        
        return False
    
    def detect_comic_length(self):
        """
        检测漫画长度（自动检测漫画有多少页）
        
        Returns:
            int: 预估的漫画长度
        """
        self.logger.info("开始检测漫画长度...")
        
        # 首先检查漫画页面是否存在
        try:
            response = self.session.get(self.url, timeout=10)
            if response.status_code != 200:
                self.logger.warning(f"漫画页面访问失败，状态码: {response.status_code}")
                return 0
        except Exception as e:
            self.logger.warning(f"无法访问漫画页面: {e}")
            return 0
        
        # 方法1: 二分查找
        left, right = 1, 300  # 假设最大300页
        last_success = 0
        
        # 先快速检查几个关键点
        test_points = [1, 10, 50, 100, 150, 200, 250, 300]
        max_found = 0
        for point in test_points:
            if self.quick_check_image(self.generate_image_name(point)):
                max_found = point
                self.logger.debug(f"检测到第 {point} 页存在")
        
        if max_found > 0:
            right = max_found + 50  # 稍微扩大范围
        
        # 二分查找
        while left <= right:
            mid = (left + right) // 2
            if self.quick_check_image(self.generate_image_name(mid)):
                last_success = mid
                left = mid + 1
                time.sleep(0.1)  # 避免请求过快
            else:
                right = mid - 1
        
        if last_success > 0:
            self.logger.info(f"检测到漫画大约有 {last_success} 页")
            return last_success
        
        # 如果没有检测到，尝试递增查找
        self.logger.info("二分查找未找到，尝试递增查找...")
        for i in range(1, 51):  # 检查前50页
            if self.quick_check_image(self.generate_image_name(i)):
                last_success = i
            else:
                break
            time.sleep(0.1)
        
        if last_success > 0:
            self.logger.info(f"递增查找发现 {last_success} 页")
            return last_success
        
        self.logger.warning("无法检测漫画长度，可能漫画不存在或格式不同")
        return 0
    
    def check_ahead_for_more_images(self, current_index):
        """
        向前检查是否还有更多图片
        
        Args:
            current_index: 当前失败的索引
            
        Returns:
            bool: 是否还有更多图片
        """
        self.logger.info(f"检查 {current_index} 之后是否还有图片...")
        
        # 检查后面几张图片
        for i in range(1, self.stats['check_ahead_count'] + 1):
            check_index = current_index + i
            image_name = self.generate_image_name(check_index)
            
            if self.quick_check_image(image_name):
                self.logger.info(f"发现第 {check_index} 张图片存在，继续下载")
                return True
        
        self.logger.info(f"连续 {self.stats['check_ahead_count']} 张图片都不存在，可能已到达漫画末尾")
        return False
    
    def wait_if_paused(self):
        """如果暂停，等待用户恢复"""
        while self.is_paused and not self.should_stop:
            print(f"\r下载已暂停，按 Ctrl+C 恢复 (按两次Ctrl+C可终止)...", end='', flush=True)
            time.sleep(0.5)
        
        if self.should_stop:
            raise KeyboardInterrupt("用户终止下载")
    
    def download_all_images(self):
        """下载所有图片（自动检测漫画结束）"""
        self.logger.info(f"开始下载漫画 {self.comic_id}")
        self.logger.info(f"漫画URL: {self.url}")
        self.logger.info(f"保存目录: {os.path.abspath(self.save_dir)}")
        self.logger.info(f"基础URL: {self.base_url}")
        
        # 检查已存在的文件（断点续传）
        existing_count = self.check_existing_files()
        if existing_count > 0:
            self.logger.info(f"发现 {existing_count} 个已存在的文件，将进行断点续传")
        
        # 检测漫画长度
        estimated_length = self.detect_comic_length()
        self.stats['estimated_length'] = estimated_length
        
        if estimated_length > 0:
            self.logger.info(f"预估漫画长度: {estimated_length} 页")
            max_images = estimated_length + 20
        else:
            self.logger.info("使用动态检测模式，自动检测漫画结束")
            max_images = 500
        
        # 从1开始下载
        i = 1
        comic_ended = False
        
        while not comic_ended and i <= max_images:
            try:
                # 检查暂停和停止
                self.wait_if_paused()
                
                # 检查是否应该停止
                if self.should_stop:
                    self.logger.info("用户请求停止下载")
                    break
                
                # 检查连续失败次数
                if self.stats['consecutive_fails'] >= self.stats['max_consecutive_fails']:
                    self.logger.warning(f"连续失败 {self.stats['consecutive_fails']} 次，停止下载")
                    comic_ended = True
                    break
                
                # 生成图片名称
                image_name = self.generate_image_name(i)
                
                # 检查文件是否已存在（断点续传）
                filepath = os.path.join(self.save_dir, image_name)
                if os.path.exists(filepath):
                    if self.check_image_validity(filepath):
                        self.logger.info(f"[{i}] 文件已存在且有效，跳过: {image_name}")
                        self.stats['total_downloaded'] += 1
                        i += 1
                        continue
                    else:
                        self.logger.warning(f"[{i}] 文件已存在但无效，重新下载: {image_name}")
                        os.remove(filepath)
                
                # 先快速检查图片是否存在
                if not self.quick_check_image(image_name):
                    self.logger.info(f"快速检查发现图片 {image_name} 不存在")
                    
                    # 尝试备用格式
                    jpg_name = f"{i:05d}.jpg"
                    png_name = f"{i:05d}.png"
                    
                    for alt_name in [jpg_name, png_name]:
                        if self.quick_check_image(alt_name):
                            self.logger.info(f"发现备用格式图片: {alt_name}")
                            success = self.download_single_image(alt_name, i)
                            if success:
                                self.stats['total_downloaded'] += 1
                                self.stats['consecutive_fails'] = 0
                                i += 1
                                continue
                    
                    # 向前检查是否还有更多图片
                    if i > 1 and not self.check_ahead_for_more_images(i):
                        self.logger.info("确认已到达漫画末尾")
                        comic_ended = True
                        break
                    else:
                        # 如果前面检查发现有图片，只是这张可能缺失
                        self.logger.info(f"跳过缺失的图片 {image_name}")
                        self.stats['total_failed'] += 1
                        self.stats['consecutive_fails'] += 1
                        i += 1
                        continue
                
                # 下载图片
                success = self.download_single_image(image_name, i)
                
                # 更新统计信息
                if success:
                    self.stats['total_downloaded'] += 1
                    self.stats['consecutive_fails'] = 0
                else:
                    self.stats['total_failed'] += 1
                    self.stats['consecutive_fails'] += 1
                    
                    # 尝试备用格式
                    if self.stats['consecutive_fails'] == 1:
                        self.logger.info("尝试备用图片格式...")
                        
                        for ext in ['.jpg', '.png']:
                            alt_name = f"{i:05d}{ext}"
                            if self.quick_check_image(alt_name):
                                self.logger.info(f"尝试下载备用格式: {alt_name}")
                                if self.download_single_image(alt_name, i):
                                    self.stats['total_downloaded'] += 1
                                    self.stats['total_failed'] -= 1
                                    self.stats['consecutive_fails'] = 0
                                    success = True
                                    break
                
                # 如果下载失败且不是第一个文件，向前检查
                if not success and i > 1:
                    if not self.check_ahead_for_more_images(i):
                        self.logger.info("确认已到达漫画末尾")
                        comic_ended = True
                        break
                
                # 随机延迟（下载成功后）
                if success:
                    delay = self.get_random_delay()
                    self.logger.debug(f"等待 {delay:.2f} 秒...")
                    time.sleep(delay)
                else:
                    # 如果下载失败，等待更长时间再重试
                    time.sleep(2.0)
                
                i += 1
                
            except KeyboardInterrupt:
                self.logger.info("用户中断下载")
                raise
            except Exception as e:
                self.logger.error(f"下载过程中出错: {e}")
                self.stats['consecutive_fails'] += 1
                i += 1
        
        # 记录结束时间
        self.stats['end_time'] = time.time()
        
        # 标记已检测到漫画长度
        self.stats['comic_length_detected'] = True
        self.stats['estimated_length'] = self.stats['total_downloaded']
    
    def check_existing_files(self):
        """检查已存在的文件数量"""
        count = 0
        if os.path.exists(self.save_dir):
            for filename in os.listdir(self.save_dir):
                if filename.endswith(('.webp', '.jpg', '.jpeg', '.png')):
                    filepath = os.path.join(self.save_dir, filename)
                    if self.check_image_validity(filepath):
                        count += 1
                    else:
                        self.logger.warning(f"发现无效文件，将删除: {filename}")
                        try:
                            os.remove(filepath)
                        except:
                            pass
        return count
    
    def print_summary(self):
        """打印下载摘要"""
        elapsed_time = self.stats['end_time'] - self.stats['start_time'] if self.stats['end_time'] else 0
        
        print("\n" + "="*60)
        print(f"漫画下载完成: {self.comic_title}")
        print("="*60)
        print(f"漫画ID: {self.comic_id}")
        print(f"漫画URL: {self.url}")
        print(f"保存目录: {os.path.abspath(self.save_dir)}")
        print(f"成功下载: {self.stats['total_downloaded']} 张")
        print(f"下载失败: {self.stats['total_failed']} 张")
        print(f"总耗时: {elapsed_time:.2f} 秒")
        
        if self.stats['total_downloaded'] > 0:
            if elapsed_time > 0:
                print(f"平均下载速度: {self.stats['total_downloaded']/elapsed_time:.2f} 张/秒")
        
        # 显示下载的文件列表
        if self.stats['total_downloaded'] > 0 and os.path.exists(self.save_dir):
            files = sorted([f for f in os.listdir(self.save_dir) if f.endswith(('.webp', '.jpg', '.jpeg', '.png'))])
            if files:
                print(f"\n已下载文件 ({len(files)} 个):")
                for file in files[:10]:
                    filepath = os.path.join(self.save_dir, file)
                    size = os.path.getsize(filepath)
                    print(f"  {file} ({size} bytes)")
                
                if len(files) > 10:
                    print(f"  ... 还有 {len(files)-10} 个文件")
        
        print("="*60 + "\n")
        
        return {
            'comic_id': self.comic_id,
            'comic_title': self.comic_title,
            'total_downloaded': self.stats['total_downloaded'],
            'total_failed': self.stats['total_failed'],
            'elapsed_time': elapsed_time,
            'save_dir': self.save_dir,
            'comic_length_detected': self.stats['comic_length_detected'],
            'estimated_length': self.stats['estimated_length']
        }
    
    def run(self):
        """运行下载器"""
        try:
            self.download_all_images()
            return self.print_summary()
        except KeyboardInterrupt:
            self.logger.info("用户终止下载")
            self.stats['end_time'] = time.time()
            return self.print_summary()
        except Exception as e:
            self.logger.error(f"下载过程中出现异常: {e}")
            self.stats['end_time'] = time.time()
            return self.print_summary()


class BatchComicDownloader:
    """批量漫画下载器"""
    
    def __init__(self, comic_ids_file, output_dir="comics"):
        """
        初始化批量下载器
        
        Args:
            comic_ids_file: 包含漫画代号的文本文件路径
            output_dir: 输出目录
        """
        self.comic_ids_file = comic_ids_file
        self.output_dir = output_dir
        
        # 创建输出目录
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        # 设置批量日志
        self.setup_batch_logging()
        
        # 读取漫画代号列表
        self.comic_ids = self.read_comic_ids_from_file()
        
        # 批量统计信息
        self.batch_stats = {
            'total_comics': len(self.comic_ids),
            'completed_comics': 0,
            'total_images_downloaded': 0,
            'start_time': time.time(),
            'comic_results': []
        }
    
    def setup_batch_logging(self):
        """设置批量日志"""
        batch_log_dir = "batch_logs"
        if not os.path.exists(batch_log_dir):
            os.makedirs(batch_log_dir)
        
        batch_log_file = os.path.join(batch_log_dir, f"batch_{time.strftime('%Y%m%d_%H%M%S')}.log")
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(batch_log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger("BatchDownloader")
    
    def read_comic_ids_from_file(self):
        """从文件中读取漫画代号列表"""
        comic_ids = []
        
        if not os.path.exists(self.comic_ids_file):
            self.logger.error(f"漫画代号文件不存在: {self.comic_ids_file}")
            return comic_ids
        
        try:
            with open(self.comic_ids_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    # 跳过空行和注释行
                    if line and not line.startswith('#'):
                        # 清理代号
                        comic_id = line.split('#')[0].strip()  # 去除行内注释
                        if comic_id:
                            comic_ids.append(comic_id)
            
            self.logger.info(f"从文件 {self.comic_ids_file} 中读取到 {len(comic_ids)} 个漫画代号")
            
            # 显示前几个漫画代号
            for i, comic_id in enumerate(comic_ids[:5], 1):
                self.logger.info(f"  {i}. 漫画 {comic_id}")
            if len(comic_ids) > 5:
                self.logger.info(f"  ... 还有 {len(comic_ids)-5} 个漫画")
                
        except Exception as e:
            self.logger.error(f"读取漫画代号文件失败: {e}")
        
        return comic_ids
    
    def download_all_comics(self):
        """下载所有漫画"""
        self.logger.info(f"开始批量下载 {len(self.comic_ids)} 个漫画")
        self.logger.info(f"输出目录: {os.path.abspath(self.output_dir)}")
        
        for i, comic_id in enumerate(self.comic_ids, 1):
            self.logger.info(f"\n{'='*60}")
            self.logger.info(f"开始下载第 {i}/{len(self.comic_ids)} 个漫画")
            self.logger.info(f"漫画代号: {comic_id}")
            
            try:
                # 创建单个漫画下载器
                comic_save_dir = os.path.join(self.output_dir, f"comic_{comic_id}")
                
                downloader = ComicDownloader(
                    comic_id=comic_id,
                    save_dir=comic_save_dir
                )
                
                # 运行下载
                result = downloader.run()
                
                # 更新统计信息
                self.batch_stats['completed_comics'] += 1
                self.batch_stats['total_images_downloaded'] += result['total_downloaded']
                self.batch_stats['comic_results'].append(result)
                
                # 漫画之间的延迟（避免请求过快）
                if i < len(self.comic_ids):  # 最后一个漫画不需要延迟
                    delay = random.uniform(5, 10)  # 5-10秒随机延迟
                    self.logger.info(f"等待 {delay:.2f} 秒后开始下一个漫画...")
                    time.sleep(delay)
                    
            except Exception as e:
                self.logger.error(f"下载漫画失败: {comic_id} - {e}")
                self.batch_stats['comic_results'].append({
                    'comic_id': comic_id,
                    'error': str(e)
                })
        
        # 完成批量下载
        self.batch_stats['end_time'] = time.time()
        self.print_batch_summary()
    
    def print_batch_summary(self):
        """打印批量下载摘要"""
        elapsed_time = self.batch_stats['end_time'] - self.batch_stats['start_time']
        
        print("\n" + "="*80)
        print("批量漫画下载完成!")
        print("="*80)
        print(f"漫画代号文件: {self.comic_ids_file}")
        print(f"输出目录: {os.path.abspath(self.output_dir)}")
        print(f"漫画总数: {self.batch_stats['total_comics']}")
        print(f"成功下载: {self.batch_stats['completed_comics']}")
        print(f"失败数量: {self.batch_stats['total_comics'] - self.batch_stats['completed_comics']}")
        print(f"总图片下载: {self.batch_stats['total_images_downloaded']} 张")
        print(f"总耗时: {elapsed_time:.2f} 秒 ({elapsed_time/60:.2f} 分钟)")
        
        if self.batch_stats['total_images_downloaded'] > 0 and elapsed_time > 0:
            print(f"平均下载速度: {self.batch_stats['total_images_downloaded']/elapsed_time:.2f} 张/秒")
        
        # 显示每个漫画的下载结果
        if self.batch_stats['comic_results']:
            print(f"\n各漫画下载详情:")
            for i, result in enumerate(self.batch_stats['comic_results'], 1):
                if 'error' in result:
                    print(f"  {i}. 漫画 {result.get('comic_id', '未知')} - 失败: {result['error']}")
                else:
                    print(f"  {i}. 漫画 {result['comic_id']} - 成功: {result['total_downloaded']} 张, "
                          f"失败: {result['total_failed']} 张, 耗时: {result['elapsed_time']:.2f} 秒")
        
        print("="*80)
    
    def run(self):
        """运行批量下载器"""
        try:
            if not self.comic_ids:
                self.logger.error("没有可下载的漫画，请检查漫画代号文件")
                return
            
            self.download_all_comics()
        except KeyboardInterrupt:
            self.logger.info("用户中断批量下载")
            self.batch_stats['end_time'] = time.time()
            self.print_batch_summary()
        except Exception as e:
            self.logger.error(f"批量下载过程中出现异常: {e}")
            self.batch_stats['end_time'] = time.time()
            self.print_batch_summary()


def create_example_comic_ids_file():
    """创建示例漫画代号文件"""
    example_content = """# 漫画代号列表文件
# 每行一个漫画代号，支持行内注释（使用#号）
# 空行会被忽略

# 示例漫画1
1136963

# 示例漫画2
1145933

# 示例漫画3
1154470

# 示例漫画4
1162757

# 示例漫画5
1169833
"""
    
    example_file = "comic_ids_example.txt"
    with open(example_file, 'w', encoding='utf-8') as f:
        f.write(example_content)
    
    print(f"已创建示例漫画代号文件: {example_file}")
    return example_file


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='漫画批量下载器')
    parser.add_argument('--comic-id', type=str, help='单个漫画代号')
    parser.add_argument('--comic-ids-file', type=str, help='包含漫画代号的文本文件')
    parser.add_argument('--output', type=str, default='comics', help='输出目录')
    parser.add_argument('--create-example', action='store_true', help='创建示例漫画代号文件')
    
    args = parser.parse_args()
    
    if args.create_example:
        create_example_comic_ids_file()
        return
    
    if args.comic_id:
        print(f"单个漫画下载模式: 漫画 {args.comic_id}")
        print("提示: 按 Ctrl+C 暂停/继续 (按两次Ctrl+C可终止)")
        downloader = ComicDownloader(comic_id=args.comic_id)
        downloader.run()
        return
    
    if args.comic_ids_file:
        if not os.path.exists(args.comic_ids_file):
            print(f"错误: 漫画代号文件不存在: {args.comic_ids_file}")
            print("请使用 --create-example 参数创建示例文件")
            return
        
        print(f"批量下载模式: {args.comic_ids_file}")
        batch_downloader = BatchComicDownloader(
            comic_ids_file=args.comic_ids_file,
            output_dir=args.output
        )
        batch_downloader.run()
        return
    
    parser.print_help()
    print("\n使用示例:")
    print("  1. 单个漫画下载: python comic_downloader.py --comic-id 1136963")
    print("  2. 批量漫画下载: python comic_downloader.py --comic-ids-file comic_ids.txt")
    print("  3. 创建示例: python comic_downloader.py --create-example")


def interactive_mode():
    """交互式模式"""
    print("欢迎使用漫画下载器")
    print("="*50)
    print("提示: 按 Ctrl+C 暂停/继续 (按两次Ctrl+C可终止)")
    print("="*50)
    
    while True:
        print("\n请选择模式:")
        print("  1. 单个漫画下载")
        print("  2. 批量漫画下载")
        print("  3. 创建示例漫画代号文件")
        print("  4. 退出")
        
        choice = input("请输入选择 (1-4): ").strip()
        
        if choice == '1':
            comic_id = input("请输入漫画代号: ").strip()
            if comic_id:
                downloader = ComicDownloader(comic_id=comic_id)
                downloader.run()
            else:
                print("漫画代号不能为空")
        
        elif choice == '2':
            comic_ids_file = input("请输入漫画代号文件路径: ").strip()
            if comic_ids_file and os.path.exists(comic_ids_file):
                output_dir = input(f"请输入输出目录 (默认: comics): ").strip() or "comics"
                batch_downloader = BatchComicDownloader(
                    comic_ids_file=comic_ids_file,
                    output_dir=output_dir
                )
                batch_downloader.run()
            else:
                print(f"文件不存在: {comic_ids_file}")
        
        elif choice == '3':
            example_file = create_example_comic_ids_file()
            print(f"示例文件已创建: {example_file}")
            print("请编辑此文件，添加您要下载的漫画代号")
        
        elif choice == '4':
            print("谢谢使用，再见!")
            break
        
        else:
            print("无效选择，请重新输入")


if __name__ == "__main__":
    # 如果有命令行参数，使用命令行模式
    if len(sys.argv) > 1:
        main()
    else:
        # 否则使用交互式模式
        interactive_mode()