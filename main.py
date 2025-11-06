"""
主程序入口
"""
import argparse
import json
import sys
import time
import traceback
from pathlib import Path

from login_manager import LoginManager
from url_parser import URLParser
from download_record import DownloadRecord
from xhs_downloader import XHSDownloader


def load_config() -> dict:
    """加载配置文件"""
    config_path = Path("config.json")
    if config_path.exists():
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {
        "storage_state_path": ".auth/state.json",
        "downloads_dir": "downloads",
        "records_dir": "records"
    }


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='小红书内容下载工具')
    parser.add_argument('--url', type=str, help='小红书URL（博主主页或作品主页）')
    parser.add_argument('--update', action='store_true', help='更新模式（只下载新内容）')
    
    args = parser.parse_args()
    
    # 加载配置
    config = load_config()
    
    # 初始化各个模块
    login_manager = LoginManager(config["storage_state_path"])
    url_parser = URLParser()
    download_record = DownloadRecord(config["records_dir"])
    
    try:
        # 第一步：检查并完成登录
        login_manager.check_and_login()
        
        # 第二步：获取用户输入的URL
        print("="*60)
        print("第二步：输入下载链接")
        print("="*60)
        
        if args.url:
            url = args.url
            print(f"使用命令行参数中的URL: {url}")
        else:
            url = input("\n请输入小红书URL（博主主页或作品主页）: ").strip()
            if not url:
                print("错误: 未输入URL")
                sys.exit(1)
        
        # 解析 URL
        url_info = url_parser.parse(url)
        
        if url_info["type"] is None:
            print("错误: 无法识别 URL 类型，请确保输入的是有效的小红书 URL")
            sys.exit(1)
        
        # 第三步：重新启动浏览器（使用保存的登录状态）进行下载
        print("\n" + "="*60)
        print("第三步：开始下载")
        print("="*60 + "\n")
        
        # 重新启动浏览器（使用保存的登录状态）
        print("正在启动浏览器（使用保存的登录状态）...")
        context = login_manager.start()
        
        # 验证登录状态
        if not login_manager.is_logged_in():
            print("警告: 登录状态可能已失效，请重新运行程序登录")
            sys.exit(1)
        
        print("✓ 浏览器已启动，登录状态正常\n")
        
        # 初始化下载器
        downloader = XHSDownloader(context, config["downloads_dir"])
        
        if url_info["type"] == "note":
            # 下载单个作品
            print(f"检测到作品主页，开始下载作品: {url_info['note_id']}")
            
            # 访问作品页面获取标题和博主信息
            page = context.new_page()
            try:
                page.goto(url, wait_until="networkidle", timeout=30000)
                time.sleep(2)
                
                # 提取标题
                title_elem = page.query_selector('h1, [class*="title"]')
                title = title_elem.inner_text() if title_elem else f"作品_{url_info['note_id']}"
                
                # 提取博主名称
                author_elem = page.query_selector('[class*="username"], [class*="author"]')
                author_name = author_elem.inner_text() if author_elem else "unknown_author"
            except Exception as e:
                print(f"获取作品信息失败: {e}")
                title = f"作品_{url_info['note_id']}"
                author_name = "unknown_author"
            finally:
                page.close()
            
            # 检查是否已下载
            if args.update and download_record.is_downloaded(author_name, url_info["note_id"]):
                print(f"作品已下载，跳过: {title}")
            else:
                # 下载作品
                success = downloader.download_note(
                    url,
                    author_name,
                    url_info["note_id"],
                    title
                )
                if success:
                    download_record.add_record(author_name, url_info["note_id"], title)
                    print(f"作品下载完成: {title}")
                else:
                    print(f"作品下载失败: {title}")
        
        elif url_info["type"] == "user":
            # 下载博主的所有作品
            print(f"检测到博主主页，开始下载博主的所有作品...")
            
            # 获取博主名称
            author_name = downloader.get_author_name(url)
            print(f"博主名称: {author_name}")
            
            # 获取所有作品
            notes = downloader.get_user_notes(url)
            
            if not notes:
                print("未找到任何作品")
                return
            
            # 获取已下载的作品ID列表
            downloaded_ids = set()
            if args.update:
                downloaded_ids = set(download_record.get_downloaded_note_ids(author_name))
                print(f"已下载 {len(downloaded_ids)} 个作品，将只下载新作品")
            
            # 下载每个作品
            success_count = 0
            skip_count = 0
            fail_count = 0
            
            for idx, note in enumerate(notes, 1):
                note_id = note["note_id"]
                title = note["title"]
                
                # 检查是否已下载
                if note_id in downloaded_ids:
                    print(f"[{idx}/{len(notes)}] 跳过已下载: {title}")
                    skip_count += 1
                    continue
                
                print(f"[{idx}/{len(notes)}] 正在下载: {title}")
                success = downloader.download_note(
                    note["url"],
                    author_name,
                    note_id,
                    title
                )
                
                if success:
                    download_record.add_record(author_name, note_id, title)
                    success_count += 1
                else:
                    fail_count += 1
                
                # 避免请求过快
                time.sleep(1)
            
            print(f"\n下载完成!")
            print(f"成功: {success_count}, 跳过: {skip_count}, 失败: {fail_count}")
        
    except KeyboardInterrupt:
        print("\n\n用户中断下载")
    except Exception as e:
        print(f"发生错误: {e}")
        traceback.print_exc()
    finally:
        # 关闭浏览器
        login_manager.close()


if __name__ == "__main__":
    main()

