"""
URL 解析模块
解析小红书 URL，判断是博主主页还是作品主页，并提取相关信息
"""
import re
from typing import Dict, Optional
from urllib.parse import urlparse, parse_qs


class URLParser:
    """URL 解析器"""
    
    # 博主主页 URL 模式
    USER_PROFILE_PATTERNS = [
        r'xiaohongshu\.com/user/profile/([a-zA-Z0-9]+)',
        r'xiaohongshu\.com/user/([a-zA-Z0-9]+)',
    ]
    
    # 作品主页 URL 模式
    NOTE_PATTERNS = [
        r'xiaohongshu\.com/explore/([a-zA-Z0-9]+)',
        r'xiaohongshu\.com/discovery/item/([a-zA-Z0-9]+)',
    ]
    
    def __init__(self):
        """初始化 URL 解析器"""
        pass
    
    def parse(self, url: str) -> Dict[str, Optional[str]]:
        """
        解析 URL
        
        Args:
            url: 小红书 URL
            
        Returns:
            包含以下键的字典：
            - type: 'user' 或 'note' 或 None
            - user_id: 用户ID（如果是博主主页）
            - note_id: 作品ID（如果是作品主页）
            - original_url: 原始 URL
        """
        result = {
            "type": None,
            "user_id": None,
            "note_id": None,
            "original_url": url
        }
        
        # 检查是否是博主主页
        for pattern in self.USER_PROFILE_PATTERNS:
            match = re.search(pattern, url)
            if match:
                result["type"] = "user"
                result["user_id"] = match.group(1)
                return result
        
        # 检查是否是作品主页
        for pattern in self.NOTE_PATTERNS:
            match = re.search(pattern, url)
            if match:
                result["type"] = "note"
                result["note_id"] = match.group(1)
                return result
        
        return result
    
    def is_user_profile(self, url: str) -> bool:
        """
        判断是否是博主主页
        
        Args:
            url: 小红书 URL
            
        Returns:
            如果是博主主页返回 True
        """
        result = self.parse(url)
        return result["type"] == "user"
    
    def is_note(self, url: str) -> bool:
        """
        判断是否是作品主页
        
        Args:
            url: 小红书 URL
            
        Returns:
            如果是作品主页返回 True
        """
        result = self.parse(url)
        return result["type"] == "note"

