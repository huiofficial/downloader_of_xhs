"""
下载记录管理模块
使用 JSON 文件存储每个博主的下载记录
"""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional


class DownloadRecord:
    """下载记录管理器"""
    
    def __init__(self, records_dir: str = "records"):
        """
        初始化下载记录管理器
        
        Args:
            records_dir: 记录文件存储目录
        """
        self.records_dir = Path(records_dir)
        self.records_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_record_file(self, author_name: str) -> Path:
        """
        获取博主的记录文件路径
        
        Args:
            author_name: 博主名称
            
        Returns:
            记录文件路径
        """
        safe_name = self._sanitize_filename(author_name)
        return self.records_dir / f"{safe_name}.json"
    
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
        return filename.strip()
    
    def _load_records(self, author_name: str) -> Dict:
        """
        加载博主的下载记录
        
        Args:
            author_name: 博主名称
            
        Returns:
            记录字典，如果文件不存在则返回空字典
        """
        record_file = self._get_record_file(author_name)
        if record_file.exists():
            try:
                with open(record_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {"author_name": author_name, "records": []}
        return {"author_name": author_name, "records": []}
    
    def _save_records(self, author_name: str, records_data: Dict):
        """
        保存博主的下载记录
        
        Args:
            author_name: 博主名称
            records_data: 记录数据
        """
        record_file = self._get_record_file(author_name)
        with open(record_file, 'w', encoding='utf-8') as f:
            json.dump(records_data, f, ensure_ascii=False, indent=2)
    
    def is_downloaded(self, author_name: str, note_id: str) -> bool:
        """
        检查作品是否已下载
        
        Args:
            author_name: 博主名称
            note_id: 作品ID
            
        Returns:
            如果已下载返回 True，否则返回 False
        """
        records_data = self._load_records(author_name)
        records = records_data.get("records", [])
        return any(record.get("note_id") == note_id for record in records)
    
    def add_record(self, author_name: str, note_id: str, title: str, download_time: Optional[str] = None):
        """
        添加下载记录
        
        Args:
            author_name: 博主名称
            note_id: 作品ID
            title: 作品标题
            download_time: 下载时间，如果为 None 则使用当前时间
        """
        if download_time is None:
            download_time = datetime.now().isoformat()
        
        records_data = self._load_records(author_name)
        records = records_data.get("records", [])
        
        if not self.is_downloaded(author_name, note_id):
            records.append({
                "note_id": note_id,
                "title": title,
                "download_time": download_time
            })
            records_data["records"] = records
            self._save_records(author_name, records_data)
    
    def get_all_records(self, author_name: str) -> List[Dict]:
        """
        获取博主的所有下载记录
        
        Args:
            author_name: 博主名称
            
        Returns:
            作品ID列表
        """
        records_data = self._load_records(author_name)
        return records_data.get("records", [])
    
    def get_downloaded_note_ids(self, author_name: str) -> List[str]:
        """
        获取已下载的作品ID列表
        
        Args:
            author_name: 博主名称
            
        Returns:
            作品ID列表
        """
        records = self.get_all_records(author_name)
        return [record.get("note_id") for record in records if record.get("note_id")]

