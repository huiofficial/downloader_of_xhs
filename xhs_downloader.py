"""
核心下载器模块
负责解析页面内容、下载图片和视频
"""
import os
import re
import time
from pathlib import Path
from typing import List, Dict, Optional
from playwright.sync_api import BrowserContext, Page
import requests
from urllib.parse import urlparse


class XHSDownloader:
    """小红书下载器"""
    
    def __init__(self, context: BrowserContext, downloads_dir: str = "downloads"):
        """
        初始化下载器
        
        Args:
            context: Playwright BrowserContext（已登录状态）
            downloads_dir: 下载目录
        """
        self.context = context
        self.downloads_dir = Path(downloads_dir)
        self.downloads_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
    
    def _sanitize_filename(self, filename: str) -> str:
        """
        清理文件名，移除非法字符
        
        Args:
            filename: 原始文件名
            
        Returns:
            清理后的文件名
        """
        illegal_chars = ['/', '\\', ':', '*', '?', '"', '<', '>', '|']
        for char in illegal_chars:
            filename = filename.replace(char, '_')
        # 限制文件名长度
        if len(filename) > 100:
            filename = filename[:100]
        return filename.strip()
    
    def _download_file(self, url: str, filepath: Path, max_retries: int = 3) -> bool:
        """
        下载文件
        
        Args:
            url: 文件 URL
            filepath: 保存路径
            max_retries: 最大重试次数
            
        Returns:
            下载成功返回 True，否则返回 False
        """
        for attempt in range(max_retries):
            try:
                response = self.session.get(url, timeout=30, stream=True)
                response.raise_for_status()
                
                filepath.parent.mkdir(parents=True, exist_ok=True)
                with open(filepath, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                
                return True
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                else:
                    print(f"下载失败: {url}, 错误: {e}")
                    return False
        return False
    
    def _extract_note_data(self, page: Page, max_retries: int = 3) -> Optional[Dict]:
        """
        从作品页面提取数据
        
        Args:
            page: Playwright Page 对象
            max_retries: 最大重试次数
            
        Returns:
            包含作品信息的字典，如果提取失败返回 None
        """
        for attempt in range(max_retries):
            try:
                # 等待页面加载
                page.wait_for_load_state("networkidle", timeout=15000)
                
                # 尝试从页面脚本中提取数据
                note_data = page.evaluate("""
                    () => {
                        // 尝试从 window.__INITIAL_STATE__ 或其他全局变量获取数据
                        if (window.__INITIAL_STATE__) {
                            return window.__INITIAL_STATE__;
                        }
                        if (window.__REDUX_STATE__) {
                            return window.__REDUX_STATE__;
                        }
                        // 尝试从页面文本中提取
                        return null;
                    }
                """)
                
                if note_data:
                    return note_data
                
                # 如果无法从脚本获取，尝试从 DOM 提取
                # 提取标题
                title_elem = page.query_selector('h1, [class*="title"], [class*="Title"]')
                title = title_elem.inner_text() if title_elem else "未命名作品"
                
                # 提取图片和视频 URL
                images = []
                videos = []
                
                # 查找图片
                img_elements = page.query_selector_all('img[src*="sns-img"], img[src*="xhs"], img[class*="image"]')
                for img in img_elements:
                    src = img.get_attribute('src') or img.get_attribute('data-src')
                    if src and ('http' in src or '//' in src):
                        if src.startswith('//'):
                            src = 'https:' + src
                        images.append(src)
                
                # 查找视频
                video_elements = page.query_selector_all('video source, video[src]')
                for video in video_elements:
                    src = video.get_attribute('src') or video.get_attribute('data-src')
                    if src:
                        if src.startswith('//'):
                            src = 'https:' + src
                        videos.append(src)
                
                return {
                    "title": title,
                    "images": images,
                    "videos": videos
                }
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"提取作品数据失败，重试中 ({attempt + 1}/{max_retries}): {e}")
                    time.sleep(2)
                else:
                    print(f"提取作品数据失败: {e}")
                    return None
        return None
    
    def download_note(self, note_url: str, author_name: str, note_id: str, title: str, max_retries: int = 3) -> bool:
        """
        下载单个作品
        
        Args:
            note_url: 作品 URL
            author_name: 博主名称
            note_id: 作品ID
            title: 作品标题
            max_retries: 最大重试次数
            
        Returns:
            下载成功返回 True，否则返回 False
        """
        for attempt in range(max_retries):
            try:
                page = self.context.new_page()
                page.goto(note_url, wait_until="networkidle", timeout=30000)
                
                # 提取作品数据
                note_data = self._extract_note_data(page)
                if not note_data:
                    print(f"无法提取作品数据: {note_url}")
                    page.close()
                    if attempt < max_retries - 1:
                        continue
                    return False
                
                # 创建保存目录
                safe_title = self._sanitize_filename(title)
                save_dir = self.downloads_dir / self._sanitize_filename(author_name) / f"{note_id}_{safe_title}"
                save_dir.mkdir(parents=True, exist_ok=True)
                
                # 下载图片
                images = note_data.get("images", [])
                if isinstance(images, list):
                    for idx, img_url in enumerate(images, 1):
                        if not img_url:
                            continue
                        # 尝试获取高清图片
                        if '?' in img_url:
                            img_url = img_url.split('?')[0] + '?imageView2/2/w/1080/format/jpg'
                        ext = 'jpg'
                        if '.png' in img_url.lower():
                            ext = 'png'
                        elif '.webp' in img_url.lower():
                            ext = 'webp'
                        
                        img_path = save_dir / f"image_{idx}.{ext}"
                        if not img_path.exists():
                            self._download_file(img_url, img_path)
                            time.sleep(0.5)  # 避免请求过快
                
                # 下载视频
                videos = note_data.get("videos", [])
                if isinstance(videos, list):
                    for idx, video_url in enumerate(videos, 1):
                        if not video_url:
                            continue
                        video_path = save_dir / f"video_{idx}.mp4"
                        if not video_path.exists():
                            self._download_file(video_url, video_path)
                            time.sleep(1)  # 视频下载间隔稍长
                
                page.close()
                print(f"下载完成: {title} -> {save_dir}")
                return True
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"下载作品失败，重试中 ({attempt + 1}/{max_retries}): {e}")
                    time.sleep(3)
                    if 'page' in locals():
                        try:
                            page.close()
                        except:
                            pass
                else:
                    print(f"下载作品失败: {note_url}, 错误: {e}")
                    if 'page' in locals():
                        try:
                            page.close()
                        except:
                            pass
                    return False
        return False
    
    def get_user_notes(self, user_url: str, max_retries: int = 3) -> List[Dict]:
        """
        获取博主的所有作品列表
        
        Args:
            user_url: 博主主页 URL
            max_retries: 最大重试次数
            
        Returns:
            作品列表，每个元素包含 note_id, title, url 等信息
        """
        notes = []
        page = None
        for attempt in range(max_retries):
            try:
                page = self.context.new_page()
                page.goto(user_url, wait_until="networkidle", timeout=30000)
                
                # 等待页面加载
                time.sleep(2)
                
                # 滚动加载所有作品
                last_height = 0
                scroll_attempts = 0
                max_scrolls = 50  # 最多滚动50次
                
                while scroll_attempts < max_scrolls:
                    # 滚动到底部
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    time.sleep(2)  # 等待加载
                    
                    # 检查是否还有新内容
                    current_height = page.evaluate("document.body.scrollHeight")
                    if current_height == last_height:
                        scroll_attempts += 1
                        if scroll_attempts >= 3:
                            break
                    else:
                        scroll_attempts = 0
                        last_height = current_height
                
                # 提取作品链接
                note_links = page.query_selector_all('a[href*="/explore/"], a[href*="/discovery/item/"]')
                seen_urls = set()
                
                for link in note_links:
                    href = link.get_attribute('href')
                    if not href:
                        continue
                    
                    # 构建完整 URL
                    if href.startswith('/'):
                        href = 'https://www.xiaohongshu.com' + href
                    elif not href.startswith('http'):
                        continue
                    
                    if href in seen_urls:
                        continue
                    seen_urls.add(href)
                    
                    # 提取作品ID
                    match = re.search(r'/explore/([a-zA-Z0-9]+)|/discovery/item/([a-zA-Z0-9]+)', href)
                    if match:
                        note_id = match.group(1) or match.group(2)
                        
                        # 尝试获取标题
                        title_elem = link.query_selector('[class*="title"], [class*="Title"]')
                        title = title_elem.inner_text() if title_elem else f"作品_{note_id}"
                        
                        notes.append({
                            "note_id": note_id,
                            "title": title,
                            "url": href
                        })
                
                page.close()
                print(f"找到 {len(notes)} 个作品")
                return notes
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"获取作品列表失败，重试中 ({attempt + 1}/{max_retries}): {e}")
                    if page:
                        try:
                            page.close()
                        except:
                            pass
                    time.sleep(3)
                else:
                    print(f"获取作品列表失败: {e}")
                    if page:
                        try:
                            page.close()
                        except:
                            pass
                    return notes
        return notes
    
    def get_author_name(self, user_url: str, max_retries: int = 3) -> str:
        """
        获取博主名称
        
        Args:
            user_url: 博主主页 URL
            max_retries: 最大重试次数
            
        Returns:
            博主名称
        """
        for attempt in range(max_retries):
            try:
                page = self.context.new_page()
                page.goto(user_url, wait_until="networkidle", timeout=30000)
                time.sleep(2)
                
                # 尝试提取博主名称
                name_selectors = [
                    '[class*="username"]',
                    '[class*="name"]',
                    'h1',
                    '[class*="nickname"]'
                ]
                
                for selector in name_selectors:
                    elem = page.query_selector(selector)
                    if elem:
                        name = elem.inner_text().strip()
                        if name:
                            page.close()
                            return name
                
                page.close()
                # 如果无法获取，使用 user_id
                match = re.search(r'/user/profile/([a-zA-Z0-9]+)', user_url)
                if match:
                    return f"user_{match.group(1)}"
                return "unknown_author"
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"获取博主名称失败，重试中 ({attempt + 1}/{max_retries}): {e}")
                    if 'page' in locals():
                        try:
                            page.close()
                        except:
                            pass
                    time.sleep(2)
                else:
                    print(f"获取博主名称失败: {e}")
                    if 'page' in locals():
                        try:
                            page.close()
                        except:
                            pass
                    # 如果无法获取，使用 user_id
                    match = re.search(r'/user/profile/([a-zA-Z0-9]+)', user_url)
                    if match:
                        return f"user_{match.group(1)}"
                    return "unknown_author"
        return "unknown_author"

