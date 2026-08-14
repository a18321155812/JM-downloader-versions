import requests
import os
import time

def download_comic_images():
    """直接根据已知模式下载漫画图片"""
    
    # 漫画ID（从URL中提取）
    comic_id = "1136963"
    
    # 基础URL
    base_url = f"https://cdn-msp2.18comic.vip/media/photos/{comic_id}/"
    
    # 图片文件名列表（从HTML中提取的）
    image_files = [
        "00001.webp", "00002.webp", "00003.webp", "00004.webp", "00005.webp",
        "00006.webp", "00007.webp", "00008.webp", "00009.webp", "00010.webp",
        "00011.webp", "00012.webp", "00013.webp", "00014.webp", "00015.webp",
        "00016.webp", "00017.webp", "00018.webp", "00019.webp", "00020.webp",
        "00021.webp", "00022.webp", "00023.webp", "00024.webp", "00025.webp",
        "00026.webp", "00027.webp", "00028.webp", "00029.webp", "00030.webp",
        "00031.webp", "00032.webp", "00033.webp", "00034.webp", "00035.webp",
        "00036.webp", "00037.webp", "00038.webp", "00039.webp"
    ]
    
    # 创建保存目录
    save_dir = f"comic_{comic_id}"
    if not os.path.exists(save_dir):
        os.makedirs(save_dir)
    
    # 设置请求头
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Referer': f'https://18comic.vip/photo/{comic_id}',
    }
    
    session = requests.Session()
    
    print(f"开始下载漫画 {comic_id} 的 {len(image_files)} 张图片...")
    
    successful = 0
    failed = []
    
    for i, filename in enumerate(image_files, 1):
        image_url = base_url + filename
        print(f"[{i}/{len(image_files)}] 下载: {filename}")
        
        try:
            # 尝试下载
            response = session.get(image_url, headers=headers, timeout=30)
            
            if response.status_code == 200:
                # 保存文件
                filepath = os.path.join(save_dir, f"{i:03d}_{filename}")
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                
                print(f"  成功: {len(response.content)} bytes")
                successful += 1
            else:
                print(f"  失败: 状态码 {response.status_code}")
                failed.append(filename)
                
        except Exception as e:
            print(f"  异常: {e}")
            failed.append(filename)
        
        # 延迟，避免请求过快
        time.sleep(0.5)
    
    print(f"\n下载完成!")
    print(f"成功: {successful}/{len(image_files)}")
    print(f"失败: {len(failed)}")
    
    if failed:
        print("失败的图片:")
        for f in failed:
            print(f"  {f}")
    
    return successful

if __name__ == "__main__":
    download_comic_images()