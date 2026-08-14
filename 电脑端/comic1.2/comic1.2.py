import requests
import os
import time
import random
import logging
from urllib.parse import urlparse
import sys

class ComicDownloader:
    def __init__(self, url, save_dir=None, max_images=200):
        """
        初始化漫画下载器
        
        Args:
            url: 漫画页面URL
            save_dir: 保存目录，如果为None则自动生成
            max_images: 最大图片数量
        """
        self.url = url
        self.save_dir = save_dir
        self.max_images = max_images
        
        # 从URL中提取漫画ID
        self.comic_id = self.extract_comic_id(url)
        self.comic_title = self.extract_comic_title(url)
        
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
        
        # 统计信息
        self.stats = {
            'total_downloaded': 0,
            'total_failed': 0,
            'consecutive_fails': 0,
            'max_consecutive_fails': 3,  # 连续失败3次就停止
            'start_time': time.time(),
            'end_time': None
        }
    
    def extract_comic_id(self, url):
        """从URL中提取漫画ID"""
        import re
        match = re.search(r'photo/(\d+)', url)
        if match:
            return match.group(1)
        else:
            # 如果无法提取，使用默认值
            return "unknown"
    
    def extract_comic_title(self, url):
        """从URL中提取漫画标题（简化版）"""
        # 这里可以扩展为从HTML中提取标题
        # 现在先使用漫画ID作为标题
        return f"comic_{self.comic_id}"
    
    def generate_save_dir(self):
        """根据漫画信息生成保存目录"""
        # 使用漫画ID和标题创建目录
        safe_title = "".join([c for c in self.comic_title if c.isalnum() or c in (' ', '-', '_')]).rstrip()
        dir_name = f"{self.comic_id}_{safe_title}"[:100]  # 限制目录名长度
        return dir_name
    
    def setup_logging(self):
        """设置日志"""
        # 创建日志目录
        log_dir = "logs"
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        # 设置日志文件名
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
    
    def generate_image_name(self, index):
        """
        生成图片文件名
        
        Args:
            index: 图片序号（从1开始）
        
        Returns:
            图片文件名
        """
        # 格式: 00001.webp, 00002.webp, ..., 00100.webp, ...
        return f"{index:05d}.webp"
    
    def get_random_delay(self):
        """获取随机延迟时间（0.5-2秒）"""
        return random.uniform(0.5, 2.0)
    
    def download_single_image(self, image_name, index):
        """
        下载单张图片
        
        Args:
            image_name: 图片文件名
            index: 图片序号
        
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
        
        try:
            self.logger.info(f"[{index}/{self.max_images}] 尝试下载: {image_name}")
            
            # 发送请求
            response = self.session.get(
                image_url_with_timestamp,
                headers=headers,
                timeout=30,
                stream=True  # 使用流式下载，避免内存占用过大
            )
            
            # 检查响应状态
            if response.status_code == 200:
                # 确定文件保存路径
                filepath = os.path.join(self.save_dir, image_name)
                
                # 检查文件是否已存在（断点续传）
                if os.path.exists(filepath):
                    self.logger.info(f"  文件已存在，跳过下载: {image_name}")
                    return True
                
                # 流式保存文件
                with open(filepath, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                
                # 获取文件大小
                file_size = os.path.getsize(filepath)
                self.logger.info(f"  下载成功: {image_name} ({file_size} bytes)")
                
                # 重置连续失败计数
                self.stats['consecutive_fails'] = 0
                
                return True
                
            elif response.status_code == 404:
                self.logger.warning(f"  图片不存在 (404): {image_name}")
                return False
                
            else:
                self.logger.error(f"  下载失败，状态码: {response.status_code}")
                return False
                
        except requests.exceptions.Timeout:
            self.logger.error(f"  请求超时: {image_name}")
            return False
            
        except requests.exceptions.ConnectionError:
            self.logger.error(f"  连接错误: {image_name}")
            return False
            
        except Exception as e:
            self.logger.error(f"  下载异常: {image_name} - {str(e)}")
            return False
    
    def download_all_images(self):
        """下载所有图片"""
        self.logger.info(f"开始下载漫画 {self.comic_id}")
        self.logger.info(f"漫画URL: {self.url}")
        self.logger.info(f"保存目录: {os.path.abspath(self.save_dir)}")
        self.logger.info(f"最大尝试数量: {self.max_images}")
        self.logger.info(f"基础URL: {self.base_url}")
        
        # 检查已存在的文件（断点续传）
        existing_count = self.check_existing_files()
        if existing_count > 0:
            self.logger.info(f"发现 {existing_count} 个已存在的文件，将进行断点续传")
        
        for i in range(1, self.max_images + 1):
            # 检查连续失败次数
            if self.stats['consecutive_fails'] >= self.stats['max_consecutive_fails']:
                self.logger.warning(f"连续失败 {self.stats['consecutive_fails']} 次，停止下载")
                break
            
            # 生成图片名称
            image_name = self.generate_image_name(i)
            
            # 检查文件是否已存在（断点续传）
            filepath = os.path.join(self.save_dir, image_name)
            if os.path.exists(filepath):
                self.logger.info(f"[{i}/{self.max_images}] 文件已存在，跳过: {image_name}")
                self.stats['total_downloaded'] += 1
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
                
                # 如果是第一次失败，尝试备用名称格式
                if self.stats['consecutive_fails'] == 1:
                    self.logger.info("尝试备用图片名称格式...")
                    
                    # 尝试jpg格式
                    jpg_name = f"{i:05d}.jpg"
                    self.logger.info(f"尝试下载: {jpg_name}")
                    if self.download_single_image(jpg_name, i):
                        self.stats['total_downloaded'] += 1
                        self.stats['total_failed'] -= 1
                        self.stats['consecutive_fails'] = 0
                        success = True
            
            # 如果下载失败且不是第一个文件，停止下载
            if not success and i > 1:
                self.logger.info(f"图片 {image_name} 下载失败，可能已到达漫画末尾")
                break
            
            # 随机延迟（下载成功后）
            if success:
                delay = self.get_random_delay()
                self.logger.debug(f"等待 {delay:.2f} 秒...")
                time.sleep(delay)
            else:
                # 如果下载失败，等待更长时间再重试
                time.sleep(2.0)
        
        # 记录结束时间
        self.stats['end_time'] = time.time()
    
    def check_existing_files(self):
        """检查已存在的文件数量"""
        count = 0
        if os.path.exists(self.save_dir):
            for filename in os.listdir(self.save_dir):
                if filename.endswith(('.webp', '.jpg', '.jpeg', '.png')):
                    count += 1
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
            print(f"平均下载速度: {self.stats['total_downloaded']/elapsed_time:.2f} 张/秒" if elapsed_time > 0 else "N/A")
        
        # 显示下载的文件列表（最多显示10个）
        if self.stats['total_downloaded'] > 0 and os.path.exists(self.save_dir):
            files = sorted([f for f in os.listdir(self.save_dir) if f.endswith(('.webp', '.jpg', '.jpeg', '.png'))])
            if files:
                print(f"\n已下载文件 ({len(files)} 个):")
                for file in files[:10]:  # 只显示前10个文件
                    filepath = os.path.join(self.save_dir, file)
                    size = os.path.getsize(filepath)
                    print(f"  {file} ({size} bytes)")
                
                if len(files) > 10:
                    print(f"  ... 还有 {len(files)-10} 个文件")
        
        print("="*60 + "\n")
        
        # 返回下载结果
        return {
            'comic_id': self.comic_id,
            'comic_title': self.comic_title,
            'total_downloaded': self.stats['total_downloaded'],
            'total_failed': self.stats['total_failed'],
            'elapsed_time': elapsed_time,
            'save_dir': self.save_dir
        }
    
    def run(self):
        """运行下载器"""
        try:
            self.download_all_images()
            return self.print_summary()
        except KeyboardInterrupt:
            self.logger.info("用户中断下载")
            self.stats['end_time'] = time.time()
            return self.print_summary()
        except Exception as e:
            self.logger.error(f"下载过程中出现异常: {e}")
            self.stats['end_time'] = time.time()
            return self.print_summary()


class BatchComicDownloader:
    """批量漫画下载器"""
    
    def __init__(self, url_file, output_dir="comics", max_images=200):
        """
        初始化批量下载器
        
        Args:
            url_file: 包含URL列表的文本文件路径
            output_dir: 输出目录
            max_images: 每个漫画最大图片数量
        """
        self.url_file = url_file
        self.output_dir = output_dir
        self.max_images = max_images
        
        # 创建输出目录
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        # 设置批量日志
        self.setup_batch_logging()
        
        # 读取URL列表
        self.urls = self.read_urls_from_file()
        
        # 批量统计信息
        self.batch_stats = {
            'total_comics': len(self.urls),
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
    
    def read_urls_from_file(self):
        """从文件中读取URL列表"""
        urls = []
        
        if not os.path.exists(self.url_file):
            self.logger.error(f"URL文件不存在: {self.url_file}")
            return urls
        
        try:
            with open(self.url_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    # 跳过空行和注释行
                    if line and not line.startswith('#'):
                        # 清理URL
                        url = line.split('#')[0].strip()  # 去除行内注释
                        if url:
                            urls.append(url)
            
            self.logger.info(f"从文件 {self.url_file} 中读取到 {len(urls)} 个URL")
            
            # 显示前几个URL
            for i, url in enumerate(urls[:5], 1):
                self.logger.info(f"  {i}. {url}")
            if len(urls) > 5:
                self.logger.info(f"  ... 还有 {len(urls)-5} 个URL")
                
        except Exception as e:
            self.logger.error(f"读取URL文件失败: {e}")
        
        return urls
    
    def download_all_comics(self):
        """下载所有漫画"""
        self.logger.info(f"开始批量下载 {len(self.urls)} 个漫画")
        self.logger.info(f"输出目录: {os.path.abspath(self.output_dir)}")
        
        for i, url in enumerate(self.urls, 1):
            self.logger.info(f"\n{'='*60}")
            self.logger.info(f"开始下载第 {i}/{len(self.urls)} 个漫画")
            self.logger.info(f"URL: {url}")
            
            try:
                # 创建单个漫画下载器
                comic_id = self.extract_comic_id(url)
                comic_save_dir = os.path.join(self.output_dir, f"comic_{comic_id}")
                
                downloader = ComicDownloader(
                    url=url,
                    save_dir=comic_save_dir,
                    max_images=self.max_images
                )
                
                # 运行下载
                result = downloader.run()
                
                # 更新统计信息
                self.batch_stats['completed_comics'] += 1
                self.batch_stats['total_images_downloaded'] += result['total_downloaded']
                self.batch_stats['comic_results'].append(result)
                
                # 漫画之间的延迟（避免请求过快）
                if i < len(self.urls):  # 最后一个漫画不需要延迟
                    delay = random.uniform(5, 10)  # 5-10秒随机延迟
                    self.logger.info(f"等待 {delay:.2f} 秒后开始下一个漫画...")
                    time.sleep(delay)
                    
            except Exception as e:
                self.logger.error(f"下载漫画失败: {url} - {e}")
                self.batch_stats['comic_results'].append({
                    'comic_id': self.extract_comic_id(url),
                    'error': str(e)
                })
        
        # 完成批量下载
        self.batch_stats['end_time'] = time.time()
        self.print_batch_summary()
    
    def extract_comic_id(self, url):
        """从URL中提取漫画ID"""
        import re
        match = re.search(r'photo/(\d+)', url)
        if match:
            return match.group(1)
        else:
            return "unknown"
    
    def print_batch_summary(self):
        """打印批量下载摘要"""
        elapsed_time = self.batch_stats['end_time'] - self.batch_stats['start_time']
        
        print("\n" + "="*80)
        print("批量漫画下载完成!")
        print("="*80)
        print(f"URL文件: {self.url_file}")
        print(f"输出目录: {os.path.abspath(self.output_dir)}")
        print(f"漫画总数: {self.batch_stats['total_comics']}")
        print(f"成功下载: {self.batch_stats['completed_comics']}")
        print(f"失败数量: {self.batch_stats['total_comics'] - self.batch_stats['completed_comics']}")
        print(f"总图片下载: {self.batch_stats['total_images_downloaded']} 张")
        print(f"总耗时: {elapsed_time:.2f} 秒 ({elapsed_time/60:.2f} 分钟)")
        
        if self.batch_stats['total_images_downloaded'] > 0:
            print(f"平均下载速度: {self.batch_stats['total_images_downloaded']/elapsed_time:.2f} 张/秒")
        
        # 显示每个漫画的下载结果
        if self.batch_stats['comic_results']:
            print(f"\n各漫画下载详情:")
            for i, result in enumerate(self.batch_stats['comic_results'], 1):
                if 'error' in result:
                    print(f"  {i}. 漫画ID: {result.get('comic_id', '未知')} - 失败: {result['error']}")
                else:
                    print(f"  {i}. {result['comic_title']} - 成功: {result['total_downloaded']} 张, "
                          f"失败: {result['total_failed']} 张, 耗时: {result['elapsed_time']:.2f} 秒")
        
        print("="*80)
    
    def run(self):
        """运行批量下载器"""
        try:
            if not self.urls:
                self.logger.error("没有可下载的URL，请检查URL文件")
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


def create_example_url_file():
    """创建示例URL文件"""
    example_content = """# 漫画URL列表文件
# 每行一个URL，支持行内注释（使用#号）
# 空行会被忽略

# 示例漫画1
https://18comic.vip/photo/1136963

# 示例漫画2
https://18comic.vip/photo/1145933

# 示例漫画3
https://18comic.vip/photo/1154470

# 示例漫画4
https://18comic.vip/photo/1162757

# 示例漫画5
https://18comic.vip/photo/1169833
"""
    
    example_file = "comic_urls_example.txt"
    with open(example_file, 'w', encoding='utf-8') as f:
        f.write(example_content)
    
    print(f"已创建示例URL文件: {example_file}")
    return example_file


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='漫画批量下载器')
    parser.add_argument('--url-file', type=str, help='包含漫画URL的文本文件')
    parser.add_argument('--single-url', type=str, help='单个漫画URL')
    parser.add_argument('--output', type=str, default='comics', help='输出目录')
    parser.add_argument('--max', type=int, default=200, help='每个漫画最大图片数量')
    parser.add_argument('--create-example', action='store_true', help='创建示例URL文件')
    
    args = parser.parse_args()
    
    # 如果指定了创建示例文件
    if args.create_example:
        create_example_url_file()
        return
    
    # 单个URL下载模式
    if args.single_url:
        print(f"单个漫画下载模式: {args.single_url}")
        downloader = ComicDownloader(
            url=args.single_url,
            save_dir=None,  # 自动生成目录
            max_images=args.max
        )
        downloader.run()
        return
    
    # 批量下载模式
    if args.url_file:
        if not os.path.exists(args.url_file):
            print(f"错误: URL文件不存在: {args.url_file}")
            print("请使用 --create-example 参数创建示例文件")
            return
        
        print(f"批量下载模式: {args.url_file}")
        batch_downloader = BatchComicDownloader(
            url_file=args.url_file,
            output_dir=args.output,
            max_images=args.max
        )
        batch_downloader.run()
        return
    
    # 如果没有参数，显示帮助
    parser.print_help()
    print("\n使用示例:")
    print("  1. 批量下载: python comic_downloader.py --url-file urls.txt")
    print("  2. 单个下载: python comic_downloader.py --single-url https://18comic.vip/photo/1136963")
    print("  3. 创建示例: python comic_downloader.py --create-example")


def interactive_mode():
    """交互式模式"""
    print("欢迎使用漫画下载器")
    print("="*50)
    
    while True:
        print("\n请选择模式:")
        print("  1. 单个漫画下载")
        print("  2. 批量漫画下载")
        print("  3. 创建示例URL文件")
        print("  4. 退出")
        
        choice = input("请输入选择 (1-4): ").strip()
        
        if choice == '1':
            url = input("请输入漫画URL: ").strip()
            if url:
                downloader = ComicDownloader(url=url, max_images=200)
                downloader.run()
            else:
                print("URL不能为空")
        
        elif choice == '2':
            url_file = input("请输入URL文件路径: ").strip()
            if url_file and os.path.exists(url_file):
                output_dir = input(f"请输入输出目录 (默认: comics): ").strip() or "comics"
                batch_downloader = BatchComicDownloader(
                    url_file=url_file,
                    output_dir=output_dir,
                    max_images=200
                )
                batch_downloader.run()
            else:
                print(f"文件不存在: {url_file}")
        
        elif choice == '3':
            example_file = create_example_url_file()
            print(f"示例文件已创建: {example_file}")
            print("请编辑此文件，添加您要下载的漫画URL")
        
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