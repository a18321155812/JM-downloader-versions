# JM Downloader —— 全版本演进（电脑端 + 安卓端）

禁漫天堂（JMComic）下载器的完整版本演进仓库，记录了从最初的 Python 脚本一步步演进到完全独立 Android App 的开发历程。

> ⚠️ **免责声明**
> 本项目仅供**学习与研究**使用，请勿用于任何侵犯版权或违反当地法律法规的用途。下载内容请于 24 小时内删除，并支持正版。使用本项目所产生的一切后果由使用者自行承担。

## 版本演进时间线

### 💻 电脑端（Windows）

| 版本 | 说明 | Git Tag |
|---|---|---|
| comic1.0 ~ comic1.5 | 纯 Python 脚本阶段（命令行） | v1.0 ~ v1.5 |
| comic1.5.1 ~ comic1.5.2 | 脚本完善（可完整运行所有功能） | v1.5.1 ~ v1.5.2 |
| comic1.6 ~ comic1.6.2 | GUI 化（Tkinter + PyInstaller 打包） | v1.6 ~ v1.6.2 |
| comic1.7 ~ comic1.7.3 | 增加批量下载等功能 | v1.7 ~ v1.7.3 |
| comic2.0 | 模块化重构（jmcomic 拆分 + 多套 GUI） | v2.0 |
| comic2.1 ~ comic2.3 | 电脑端 GUI 稳定版（完整功能可运行） | v2.1 ~ v2.3 |

### 📱 安卓端（Android）

| 版本 | 说明 | Git Tag |
|---|---|---|
| comic3.0 | 安卓 App + Windows 后端（分离架构） | v3.0 |
| comic4.0 | 完全独立安卓 App（Chaquopy 内嵌 Python） | v4.0 |

## 最新版本

- **安卓最新版**（完全独立 App，持续维护）：https://github.com/a18321155812/JM-downloader
- **电脑端最新版**：`电脑端/comic2.3（完整功能可运行）`

## 目录结构

```
├── 电脑端/     # Windows 版演进（comic1.x → comic2.x）
│   ├── comic1.0/ ... comic1.7.3/
│   └── comic2.0/ ... comic2.3/
├── 安卓端/     # Android 版演进（comic3.0 → comic4.0）
│   ├── comic3.0（安卓app+win后端）/
│   └── comic4.0（完全独立安卓app）/
├── README.md
├── LICENSE
└── .gitignore
```

## 版本更迭说明

本仓库用 Git 历史与 Tag 完整记录了版本演进：每个版本对应一次提交，可通过 Tag 回溯到任意历史版本：

```bash
git tag -l                # 查看所有版本
git checkout v1.0         # 回到最早的脚本版
git checkout v2.3         # 电脑端最终版
git checkout v4.0         # 安卓独立版
```

> 说明：各版本目录内的 `.exe`/`.apk` 构建产物与已下载漫画内容已排除，仓库只保留源码。需要可运行产物请到 [JM-downloader Releases](https://github.com/a18321155812/JM-downloader/releases) 下载安卓最新版。

## 技术栈演进

- **comic1.x**：Python 单脚本 → Tkinter GUI → PyInstaller 打包
- **comic2.x**：模块化重构，集成 [jmcomic](https://github.com/hect0x7/JMComic-Crawler-Python)
- **comic3.0**：Kotlin + Compose（Android 端）+ Windows 后端
- **comic4.0**：Kotlin + Compose + Chaquopy（内嵌 Python）+ Flask + jmcomic

## License

[MIT](LICENSE)

本项目基于 [jmcomic](https://github.com/hect0x7/JMComic-Crawler-Python)（MIT License）构建，部分版本目录内包含其源码拷贝，版权归原作者 hect0x7 所有。
