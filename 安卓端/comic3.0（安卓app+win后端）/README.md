# JMComic 安卓 App

配合电脑上的 jmcomic 后端服务使用的安卓控制端（Kotlin + Jetpack Compose）。

## 功能
- 输入漫画 ID 查询详情（封面/标题/作者/标签/章节列表）
- 章节图片预览（翻页）
- 提交下载任务（整本或单章节）
- 查看下载任务进度
- 浏览/打开已下载文件

## 编译方法（Android Studio）
1. 安装 Android Studio（Quail 3 或更新版本）
2. 打开本文件夹（`File → Open`，选择 `JMComic安卓App`）
3. 等待 Gradle 同步完成（首次需联网下载依赖，可能要几分钟）
4. `Build → Build APK` 或直接连接手机点运行

## 使用流程
1. 电脑上启动后端：`python server.py`（在 `JMComic后端` 文件夹）
2. 手机和电脑连同一 Wi-Fi
3. App 顶部填后端地址：`http://<电脑IP>:5000`
   - 查电脑 IP：命令行 `ipconfig`，找 IPv4 地址
4. 输入漫画 ID 查询 → 预览 → 下载

## 注意
- 后端必须保持运行，App 才能工作
- 手机与电脑需在同一局域网
