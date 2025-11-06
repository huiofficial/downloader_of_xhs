# downloader_of_xhs

小红书下载神器

## 安装依赖

```bash
# 使用 pip 安装 Python 包（不是 cnpm）
pip3 install -r requirements.txt

# 安装 Playwright 浏览器
playwright install chromium
```

## 使用方法

```bash
# 下载博主所有作品
python3 main.py --url https://www.xiaohongshu.com/user/profile/{user_id}

# 下载单个作品
python3 main.py --url https://www.xiaohongshu.com/explore/{note_id}

# 更新模式（只下载新内容）
python3 main.py --url https://www.xiaohongshu.com/user/profile/{user_id} --update
```

## 功能说明

- 自动检测登录状态，未登录时会打开浏览器等待用户手动登录
- 支持下载博主主页的所有作品或单个作品
- 自动保存登录状态，下次运行无需重新登录
- 支持增量更新，只下载新内容
- 下载记录保存在 `records/` 目录
- 下载的文件保存在 `downloads/` 目录
