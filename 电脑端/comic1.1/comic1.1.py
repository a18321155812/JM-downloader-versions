import requests
import re
import os
import time
from bs4 import BeautifulSoup

class ComicSpider:
    def __init__(self, url, save_dir="comic_images"):
        self.url = url
        self.save_dir = save_dir
        self.session = requests.Session()
        
        # 设置请求头
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Referer': 'https://18comic.vip/',
            'Connection': 'keep-alive',
        }
        
        # 创建保存目录
        if not os.path.exists(save_dir):
            os.makedirs(save_dir)
    
    def extract_page_arr_from_js(self, html_content):
        """从JavaScript中提取page_arr数组"""
        # 查找var page_arr = [...]的格式
        pattern = r'var\s+page_arr\s*=\s*\[(.*?)\];'
        match = re.search(pattern, html_content, re.DOTALL)
        
        if match:
            # 提取数组内容
            arr_content = match.group(1)
            # 提取文件名
            file_pattern = r'"([^"]+\.(?:webp|jpg|jpeg|png|gif))"'
            filenames = re.findall(file_pattern, arr_content)
            return filenames
        
        # 尝试其他可能的模式
        patterns = [
            r'page_arr\s*=\s*\[(.*?)\]',
            r'page_arr:\[(.*?)\]',
            r'pageArr\s*=\s*\[(.*?)\]',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, html_content, re.DOTALL)
            if match:
                arr_content = match.group(1)
                file_pattern = r'["\']([^"\']+\.(?:webp|jpg|jpeg|png|gif))["\']'
                filenames = re.findall(file_pattern, arr_content)
                if filenames:
                    return filenames
        
        return []
    
    def extract_base_url(self, html_content):
        """从HTML中提取图片的基础URL"""
        # 尝试从img标签的data-original属性中提取基地址
        soup = BeautifulSoup(html_content, 'html.parser')
        img_tags = soup.find_all('img', {'data-original': True})
        
        for img in img_tags[:3]:  # 检查前几个img标签
            data_original = img.get('data-original', '')
            if 'media/photos' in data_original:
                # 提取基地址，例如：https://cdn-msp2.18comic.vip/media/photos/1136963/
                parts = data_original.split('/')
                if len(parts) >= 5:
                    base_url = '/'.join(parts[:5]) + '/'
                    return base_url
        
        # 如果找不到，使用默认模式
        # 从URL中提取漫画ID
        comic_id_match = re.search(r'photo/(\d+)', self.url)
        if comic_id_match:
            comic_id = comic_id_match.group(1)
            return f"https://cdn-msp2.18comic.vip/media/photos/{comic_id}/"
        
        # 最后尝试通用的CDN地址
        return "https://cdn-msp2.18comic.vip/media/photos/1136963/"
    
    def fetch_page(self):
        """获取页面内容"""
        try:
            response = self.session.get(self.url, headers=self.headers, timeout=10)
            response.encoding = 'utf-8'
            return response.text
        except Exception as e:
            print(f"获取页面失败: {e}")
            return None
    
    def download_image(self, image_url, index, total, referer=None):
        """下载单张图片"""
        try:
            headers = self.headers.copy()
            if referer:
                headers['Referer'] = referer
            
            print(f"[{index}/{total}] 下载: {image_url}")
            
            response = self.session.get(image_url, headers=headers, timeout=30)
            
            if response.status_code == 200:
                # 从URL提取文件名
                filename = image_url.split('/')[-1].split('?')[0]  # 去除查询参数
                
                # 如果没有扩展名，添加扩展名
                if '.' not in filename:
                    filename = f"page_{index:03d}.webp"
                else:
                    # 确保文件名有序
                    name_parts = filename.split('.')
                    if len(name_parts) == 2:
                        ext = name_parts[1]
                        filename = f"page_{index:03d}.{ext}"
                    else:
                        filename = f"page_{index:03d}_{filename}"
                
                filepath = os.path.join(self.save_dir, filename)
                
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                
                print(f"  已保存: {filename} ({len(response.content)} bytes)")
                return True
            else:
                print(f"  下载失败，状态码: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"  下载失败: {e}")
            return False
    
    def run(self):
        """运行爬虫"""
        print(f"开始爬取漫画: {self.url}")
        
        # 1. 获取页面HTML
        html = self.fetch_page()
        if not html:
            print("无法获取页面内容")
            return
        
        print("页面获取成功，正在分析...")
        
        # 2. 从JavaScript中提取图片文件名
        filenames = self.extract_page_arr_from_js(html)
        if not filenames:
            print("未找到图片文件名，尝试其他方法...")
            # 尝试从HTML中直接查找
            soup = BeautifulSoup(html, 'html.parser')
            img_tags = soup.find_all('img', {'data-original': True})
            for img in img_tags:
                src = img.get('data-original', '')
                if src and ('.webp' in src or '.jpg' in src or '.png' in src):
                    # 提取文件名
                    filename = src.split('/')[-1]
                    if filename and filename not in filenames:
                        filenames.append(filename)
        
        if not filenames:
            print("未找到任何图片文件")
            return
        
        print(f"找到 {len(filenames)} 个图片文件")
        for i, filename in enumerate(filenames[:10], 1):  # 只显示前10个
            print(f"  {i}. {filename}")
        if len(filenames) > 10:
            print(f"  ... 还有 {len(filenames)-10} 个文件")
        
        # 3. 获取基础URL
        base_url = self.extract_base_url(html)
        print(f"图片基地址: {base_url}")
        
        # 4. 构建完整的图片URL列表
        image_urls = []
        for filename in filenames:
            # 如果文件名已经包含完整URL，直接使用
            if filename.startswith('http'):
                image_urls.append(filename)
            else:
                # 否则拼接基础URL
                image_url = base_url + filename
                # 可以添加时间戳参数避免缓存
                image_url += f"?t={int(time.time())}"
                image_urls.append(image_url)
        
        # 5. 下载所有图片
        print(f"\n开始下载 {len(image_urls)} 张图片...")
        
        successful = 0
        failed_urls = []
        
        for i, url in enumerate(image_urls, 1):
            if self.download_image(url, i, len(image_urls), referer=self.url):
                successful += 1
            else:
                failed_urls.append(url)
            
            # 添加延迟，避免请求过快
            time.sleep(1)
        
        print(f"\n下载完成!")
        print(f"成功: {successful}/{len(image_urls)}")
        
        if successful > 0:
            print(f"图片已保存到: {os.path.abspath(self.save_dir)}")
        
        if failed_urls:
            print(f"失败的URL ({len(failed_urls)}个):")
            for url in failed_urls:
                print(f"  {url}")
        
        return successful

def main():
    # 漫画页面URL
    comic_url = "https://18comic.vip/photo/1136963"
    
    # 创建爬虫实例
    spider = ComicSpider(
        url=comic_url,
        save_dir="我的升级方式不太对劲"
    )
    
    # 运行爬虫
    spider.run()

if __name__ == "__main__":
    main()