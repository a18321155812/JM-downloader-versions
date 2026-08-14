import requests
import os
import time
import random
import logging
import sys
import signal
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
            'check_ahead_count': 3  # 减少向前检查次数
        }
    
    def setup_signal_handlers(self):
        """设置信号处理，支持Ctrl+C暂停/继续/终止"""
        def signal_handler(sig, frame):
            if not self.is_paused:
                print("\n检测到Ctrl+C，正在暂停... (再次按Ctrl+C继续，按两次Ctrl+C终止)")
                self.is_paused = True
            else:
                print("\n恢复下载...")
                self.is_paused = False
        
        # 设置Ctrl+C信号处理
        signal.signal(signal.SIGINT, signal_handler)
    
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
    
    def setup_headers(self):
        """设置请求头"""
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Referer': 'https://18comic.vip/',
            'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        }
    
    def quick_check_image_exists(self, image_name):
        """
        快速检查图片是否存在（优化版）
        
        Args:
            image_name: 图片文件名
            
        Returns:
            tuple: (是否存在, 文件格式)
        """
        # 构建完整URL
        image_url = self.base_url + image_name
        
        # 设置Referer
        headers = self.headers.copy()
        headers['Referer'] = self.url
        
        try:
            # 使用HEAD请求快速检查
            response = self.session.head(
                image_url,
                headers=headers,
                timeout=5,
                allow_redirects=True
            )
            
            # 检查响应状态和Content-Type
            if response.status_code == 200:
                content_type = response.headers.get('Content-Type', '').lower()
                # 返回是否存在及文件格式
                if 'webp' in content_type:
                    return True, 'webp'
                elif 'jpeg' in content_type or 'jpg' in content_type:
                    return True, 'jpg'
                elif 'png' in content_type:
                    return True, 'png'
                else:
                    return False, None
            return False, None
                
        except Exception:
            return False, None
    
    def check_image_validity_fast(self, filepath):
        """
        快速检查下载的图片是否有效
        
        Args:
            filepath: 文件路径
            
        Returns:
            bool: 是否有效
        """
        try:
            # 检查文件大小
            file_size = os.path.getsize(filepath)
            return file_size > 1024  # 大于1KB才认为是有效的
            
        except Exception:
            return False
    
    def generate_image_name(self, index, file_format='webp'):
        """
        生成图片文件名
        
        Args:
            index: 图片序号（从1开始）
            file_format: 文件格式
            
        Returns:
            图片文件名
        """
        return f"{index:05d}.{file_format}"
    
    def get_random_delay(self):
        """获取随机延迟时间（1-3秒）"""
        return random.uniform(1.0, 3.0)
    
    def download_single_image(self, image_name, index, max_retries=2):
        """
        下载单张图片（优化版，减少检验）
        
        Args:
            image_name: 图片文件名
            index: 图片序号
            max_retries: 最大重试次数
        
        Returns:
            bool: 是否下载成功
        """
        # 构建完整URL
        image_url = self.base_url + image_name
        
        # 设置Referer
        headers = self.headers.copy()
        headers['Referer'] = self.url
        
        for retry in range(max_retries):
            try:
                if self.should_stop:
                    return False
                
                # 发送请求
                response = self.session.get(
                    image_url,
                    headers=headers,
                    timeout=15,
                    stream=True
                )
                
                if response.status_code == 200:
                    # 确定文件保存路径
                    filepath = os.path.join(self.save_dir, image_name)
                    
                    # 流式保存文件
                    with open(filepath, 'wb') as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            if chunk:
                                f.write(chunk)
                    
                    # 快速检查文件有效性
                    if self.check_image_validity_fast(filepath):
                        file_size = os.path.getsize(filepath)
                        self.logger.info(f"[{index}] 下载成功: {image_name} ({file_size/1024:.1f} KB)")
                        return True
                    else:
                        # 删除无效文件
                        if os.path.exists(filepath):
                            os.remove(filepath)
                        
                        if retry < max_retries - 1:
                            time.sleep(1)
                            continue
                        return False
                        
                elif response.status_code == 404:
                    self.logger.debug(f"[{index}] 图片不存在: {image_name}")
                    return False
                    
                else:
                    if retry < max_retries - 1:
                        time.sleep(1)
                        continue
                    return False
                    
            except Exception as e:
                self.logger.debug(f"[{index}] 下载异常: {str(e)[:50]}")
                if retry < max_retries - 1:
                    time.sleep(1)
                continue
        
        return False
    
    def detect_comic_length_simple(self):
        """
        简单检测漫画长度
        Returns:
            int: 预估的漫画长度
        """
        self.logger.info("检测漫画长度...")
        
        # 检查前5页和后5页
        max_pages = 0
        check_points = [1, 2, 3, 4, 5, 10, 20, 30, 40, 50]
        
        for page in check_points:
            if self.quick_check_image_exists(f"{page:05d}.webp")[0]:
                max_pages = page
        
        if max_pages > 0:
            # 再检查max_pages + 5
            for i in range(1, 6):
                page = max_pages + i
                if self.quick_check_image_exists(f"{page:05d}.webp")[0]:
                    max_pages = page
        
        if max_pages > 0:
            self.logger.info(f"预估漫画长度: {max_pages} 页")
            return max_pages
        
        return 0
    
    def check_ahead_for_more_images_simple(self, current_index):
        """
        向前检查是否还有更多图片（简化版）
        
        Args:
            current_index: 当前失败的索引
            
        Returns:
            bool: 是否还有更多图片
        """
        # 只检查后面2张图片
        for i in range(1, 3):
            check_index = current_index + i
            exists, _ = self.quick_check_image_exists(f"{check_index:05d}.webp")
            if exists:
                return True
        return False
    
    def wait_if_paused(self):
        """如果暂停，等待用户恢复"""
        while self.is_paused and not self.should_stop:
            time.sleep(0.5)
        
        if self.should_stop:
            raise KeyboardInterrupt("用户终止下载")
    
    def download_all_images_smart(self):
        """
        智能下载所有图片（优化版，减少检验次数）
        """
        self.logger.info(f"开始下载漫画 {self.comic_id}")
        
        # 检测漫画长度
        estimated_length = self.detect_comic_length_simple()
        self.stats['estimated_length'] = estimated_length
        
        if estimated_length > 0:
            self.logger.info(f"预估漫画长度: {estimated_length} 页")
            max_images = estimated_length + 10
        else:
            self.logger.info("使用动态检测模式")
            max_images = 200
        
        # 从1开始下载
        i = 1
        comic_ended = False
        
        while not comic_ended and i <= max_images:
            try:
                # 检查暂停和停止
                self.wait_if_paused()
                
                if self.should_stop:
                    break
                
                # 检查连续失败次数
                if self.stats['consecutive_fails'] >= 3:
                    self.logger.warning("连续失败多次，停止下载")
                    comic_ended = True
                    break
                
                # 检查文件是否已存在
                filepath_webp = os.path.join(self.save_dir, f"{i:05d}.webp")
                if os.path.exists(filepath_webp):
                    if self.check_image_validity_fast(filepath_webp):
                        self.logger.info(f"[{i}] 文件已存在，跳过")
                        self.stats['total_downloaded'] += 1
                        i += 1
                        continue
                
                # 检查图片是否存在（同时检查格式）
                exists, file_format = self.quick_check_image_exists(f"{i:05d}.webp")
                
                if not exists:
                    # 尝试jpg格式
                    exists_jpg, _ = self.quick_check_image_exists(f"{i:05d}.jpg")
                    if exists_jpg:
                        file_format = 'jpg'
                        exists = True
                
                if not exists:
                    # 尝试png格式
                    exists_png, _ = self.quick_check_image_exists(f"{i:05d}.png")
                    if exists_png:
                        file_format = 'png'
                        exists = True
                
                if exists:
                    # 下载图片
                    image_name = f"{i:05d}.{file_format}"
                    success = self.download_single_image(image_name, i)
                    
                    if success:
                        self.stats['total_downloaded'] += 1
                        self.stats['consecutive_fails'] = 0
                        
                        # 随机延迟
                        delay = self.get_random_delay()
                        time.sleep(delay)
                    else:
                        self.stats['total_failed'] += 1
                        self.stats['consecutive_fails'] += 1
                else:
                    # 向前检查是否还有更多图片
                    if not self.check_ahead_for_more_images_simple(i):
                        self.logger.info("到达漫画末尾")
                        comic_ended = True
                        break
                    else:
                        self.stats['consecutive_fails'] = 0
                        self.logger.info(f"[{i}] 图片不存在，跳过")
                
                i += 1
                
            except KeyboardInterrupt:
                raise
            except Exception as e:
                self.logger.error(f"[{i}] 出错: {e}")
                self.stats['consecutive_fails'] += 1
                i += 1
        
        # 记录结束时间
        self.stats['end_time'] = time.time()
    
    def print_summary(self):
        """打印下载摘要"""
        elapsed_time = self.stats['end_time'] - self.stats['start_time'] if self.stats['end_time'] else 0
        
        print("\n" + "="*50)
        print(f"漫画下载完成: {self.comic_title}")
        print("="*50)
        print(f"漫画ID: {self.comic_id}")
        print(f"保存目录: {os.path.abspath(self.save_dir)}")
        print(f"成功下载: {self.stats['total_downloaded']} 张")
        print(f"下载失败: {self.stats['total_failed']} 张")
        print(f"总耗时: {elapsed_time:.2f} 秒")
        
        if self.stats['total_downloaded'] > 0 and elapsed_time > 0:
            print(f"平均速度: {self.stats['total_downloaded']/elapsed_time:.2f} 张/秒")
        
        # 显示文件列表
        if os.path.exists(self.save_dir):
            files = [f for f in os.listdir(self.save_dir) if f.endswith(('.webp', '.jpg', '.jpeg', '.png'))]
            if files:
                print(f"\n已下载文件 ({len(files)} 个):")
                for file in sorted(files)[:5]:
                    filepath = os.path.join(self.save_dir, file)
                    size = os.path.getsize(filepath) / 1024
                    print(f"  {file} ({size:.1f} KB)")
                
                if len(files) > 5:
                    print(f"  ... 还有 {len(files)-5} 个文件")
        
        print("="*50)
        
        return {
            'comic_id': self.comic_id,
            'total_downloaded': self.stats['total_downloaded'],
            'total_failed': self.stats['total_failed'],
            'elapsed_time': elapsed_time,
            'save_dir': self.save_dir
        }
    
    def run(self):
        """运行下载器"""
        try:
            self.download_all_images_smart()
            return self.print_summary()
        except KeyboardInterrupt:
            self.logger.info("用户终止下载")
            self.stats['end_time'] = time.time()
            return self.print_summary()
        except Exception as e:
            self.logger.error(f"下载异常: {e}")
            self.stats['end_time'] = time.time()
            return self.print_summary()


class BatchComicDownloader:
    """批量漫画下载器（简化版）"""
    
    def __init__(self, comic_ids_file, output_dir="comics"):
        self.comic_ids_file = comic_ids_file
        self.output_dir = output_dir
        
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        # 读取漫画代号列表
        self.comic_ids = self.read_comic_ids_from_file()
        
        # 统计信息
        self.batch_stats = {
            'total_comics': len(self.comic_ids),
            'completed_comics': 0,
            'total_images_downloaded': 0,
            'start_time': time.time(),
            'comic_results': []
        }
    
    def read_comic_ids_from_file(self):
        """从文件中读取漫画代号列表"""
        comic_ids = []
        
        if not os.path.exists(self.comic_ids_file):
            print(f"文件不存在: {self.comic_ids_file}")
            return comic_ids
        
        try:
            with open(self.comic_ids_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        comic_id = line.split('#')[0].strip()
                        if comic_id:
                            comic_ids.append(comic_id)
            
            print(f"读取到 {len(comic_ids)} 个漫画代号")
            
        except Exception as e:
            print(f"读取文件失败: {e}")
        
        return comic_ids
    
    def download_all_comics(self):
        """下载所有漫画"""
        print(f"开始批量下载 {len(self.comic_ids)} 个漫画")
        
        for i, comic_id in enumerate(self.comic_ids, 1):
            print(f"\n{'='*50}")
            print(f"开始下载第 {i}/{len(self.comic_ids)} 个漫画: {comic_id}")
            
            try:
                comic_save_dir = os.path.join(self.output_dir, f"comic_{comic_id}")
                
                downloader = ComicDownloader(
                    comic_id=comic_id,
                    save_dir=comic_save_dir
                )
                
                result = downloader.run()
                
                # 更新统计信息
                self.batch_stats['completed_comics'] += 1
                self.batch_stats['total_images_downloaded'] += result['total_downloaded']
                self.batch_stats['comic_results'].append(result)
                
                # 漫画之间的延迟
                if i < len(self.comic_ids):
                    delay = random.uniform(3, 5)
                    time.sleep(delay)
                    
            except Exception as e:
                print(f"下载漫画失败: {comic_id} - {e}")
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
        
        print("\n" + "="*60)
        print("批量漫画下载完成!")
        print("="*60)
        print(f"漫画总数: {self.batch_stats['total_comics']}")
        print(f"成功下载: {self.batch_stats['completed_comics']}")
        print(f"失败数量: {self.batch_stats['total_comics'] - self.batch_stats['completed_comics']}")
        print(f"总图片下载: {self.batch_stats['total_images_downloaded']} 张")
        print(f"总耗时: {elapsed_time/60:.2f} 分钟")
        
        if self.batch_stats['total_images_downloaded'] > 0 and elapsed_time > 0:
            print(f"平均速度: {self.batch_stats['total_images_downloaded']/elapsed_time:.2f} 张/秒")
        
        print("="*60)
    
    def run(self):
        """运行批量下载器"""
        try:
            if not self.comic_ids:
                print("没有可下载的漫画")
                return
            
            self.download_all_comics()
        except KeyboardInterrupt:
            print("用户中断批量下载")
            self.batch_stats['end_time'] = time.time()
            self.print_batch_summary()
        except Exception as e:
            print(f"批量下载异常: {e}")
            self.batch_stats['end_time'] = time.time()
            self.print_batch_summary()


def create_example_comic_ids_file():
    """创建示例漫画代号文件"""
    example_content = """# 漫画代号列表
1136963
1145933
1154470
"""
    
    example_file = "comic_ids.txt"
    with open(example_file, 'w', encoding='utf-8') as f:
        f.write(example_content)
    
    print(f"已创建示例文件: {example_file}")
    return example_file


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='漫画下载器')
    parser.add_argument('--comic-id', type=str, help='单个漫画代号')
    parser.add_argument('--comic-ids-file', type=str, help='包含漫画代号的文本文件')
    parser.add_argument('--output', type=str, default='comics', help='输出目录')
    parser.add_argument('--create-example', action='store_true', help='创建示例文件')
    
    args = parser.parse_args()
    
    if args.create_example:
        create_example_comic_ids_file()
        return
    
    if args.comic_id:
        print(f"下载漫画: {args.comic_id}")
        print("提示: 按 Ctrl+C 暂停/继续")
        downloader = ComicDownloader(comic_id=args.comic_id)
        downloader.run()
        return
    
    if args.comic_ids_file:
        if not os.path.exists(args.comic_ids_file):
            print(f"文件不存在: {args.comic_ids_file}")
            return
        
        print(f"批量下载: {args.comic_ids_file}")
        batch_downloader = BatchComicDownloader(
            comic_ids_file=args.comic_ids_file,
            output_dir=args.output
        )
        batch_downloader.run()
        return
    
    # 交互模式
    print("欢迎使用漫画下载器")
    print("="*40)
    
    while True:
        print("\n请选择:")
        print("  1. 单个漫画下载")
        print("  2. 批量漫画下载")
        print("  3. 创建示例文件")
        print("  4. 退出")
        
        choice = input("请输入选择 (1-4): ").strip()
        
        if choice == '1':
            comic_id = input("请输入漫画代号: ").strip()
            if comic_id:
                downloader = ComicDownloader(comic_id=comic_id)
                downloader.run()
        
        elif choice == '2':
            comic_ids_file = input("请输入漫画代号文件路径: ").strip()
            if comic_ids_file and os.path.exists(comic_ids_file):
                batch_downloader = BatchComicDownloader(
                    comic_ids_file=comic_ids_file,
                    output_dir="comics"
                )
                batch_downloader.run()
            else:
                print(f"文件不存在: {comic_ids_file}")
        
        elif choice == '3':
            create_example_comic_ids_file()
        
        elif choice == '4':
            print("再见!")
            break
        
        else:
            print("无效选择")


if __name__ == "__main__":
    main()