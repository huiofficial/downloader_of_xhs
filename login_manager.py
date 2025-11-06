"""
登录管理模块
检测登录状态，保存和加载登录 cookies
"""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page
from typing import Optional


class LoginManager:
    """登录管理器"""
    
    def __init__(self, storage_state_path: str = ".auth/state.json"):
        """
        初始化登录管理器
        
        Args:
            storage_state_path: 登录状态保存路径
        """
        self.storage_state_path = Path(storage_state_path)
        self.storage_state_path.parent.mkdir(parents=True, exist_ok=True)
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
    
    def start(self) -> BrowserContext:
        """
        启动浏览器并创建上下文
        
        Returns:
            BrowserContext 对象
        """
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=False)
        
        # 如果存在保存的登录状态，则加载
        if self.storage_state_path.exists():
            try:
                self.context = self.browser.new_context(
                    storage_state=str(self.storage_state_path)
                )
            except Exception:
                self.context = self.browser.new_context()
        else:
            self.context = self.browser.new_context()
        
        return self.context
    
    def is_logged_in(self, max_retries: int = 2) -> bool:
        """
        检测是否已登录
        
        Args:
            max_retries: 最大重试次数
            
        Returns:
            如果已登录返回 True，否则返回 False
        """
        if not self.context:
            return False
        
        for attempt in range(max_retries):
            try:
                page = self.context.new_page()
                page.goto("https://www.xiaohongshu.com", wait_until="networkidle", timeout=15000)
                
                # 检查是否存在登录标识
                # 常见的登录标识：用户头像、用户名、个人中心按钮等
                selectors = [
                    '[class*="avatar"]',
                    '[class*="user"]',
                    '[class*="profile"]',
                    'a[href*="/user/profile"]'
                ]
                
                logged_in = False
                for selector in selectors:
                    try:
                        element = page.query_selector(selector)
                        if element:
                            logged_in = True
                            break
                    except Exception:
                        continue
                
                # 检查是否存在登录按钮（如果存在说明未登录）
                try:
                    login_btn = page.query_selector('button:has-text("登录")')
                    if login_btn and not logged_in:
                        logged_in = False
                except Exception:
                    pass
                
                page.close()
                return logged_in
            except Exception as e:
                if attempt < max_retries - 1:
                    import time
                    time.sleep(2)
                    continue
                print(f"检测登录状态失败: {e}")
                return False
        return False
    
    def wait_for_login(self):
        """
        等待用户手动登录并关闭浏览器
        不主动检测登录状态，完全依赖用户手动关闭浏览器
        """
        if not self.context:
            raise RuntimeError("浏览器上下文未初始化，请先调用 start()")
        
        page = self.context.new_page()
        try:
            page.goto("https://www.xiaohongshu.com", wait_until="networkidle")
            
            print("\n" + "="*60)
            print("请在浏览器中完成登录...")
            print("登录完成后，请先不要关闭浏览器")
            print("按回车键保存登录状态，然后再关闭浏览器")
            print("="*60 + "\n")
            
            # 等待用户按回车（此时浏览器应该还在，可以保存登录状态）
            input("登录完成后，按回车键保存登录状态...")
            
            # 保存登录状态（此时浏览器应该还在）
            try:
                if self.context:
                    self.save_login_state()
                    print("✓ 登录状态已保存")
                else:
                    print("警告: 浏览器上下文不存在，无法保存登录状态")
            except Exception as e:
                print(f"\n警告: 保存登录状态时出错: {e}")
                print("请确保您已完成登录")
            
            # 提示用户关闭浏览器
            print("\n" + "="*60)
            print("登录状态已保存")
            print("现在可以关闭浏览器窗口了")
            print("关闭浏览器后，按回车键继续下一步...")
            print("="*60 + "\n")
            
            input("关闭浏览器后，按回车键继续...")
            
        except Exception as e:
            print(f"等待登录过程中出错: {e}")
        finally:
            try:
                page.close()
            except Exception:
                pass
    
    def save_login_state(self):
        """保存登录状态"""
        if not self.context:
            raise RuntimeError("浏览器上下文未初始化")
        
        self.context.storage_state(path=str(self.storage_state_path))
        print(f"登录状态已保存到: {self.storage_state_path}")
    
    def ensure_logged_in(self) -> BrowserContext:
        """
        确保用户已登录，如果未登录则等待用户登录
        登录完成后会关闭浏览器，需要重新启动浏览器进行下载
        
        Returns:
            BrowserContext 对象
        """
        if not self.context:
            self.start()
        
        # 先检查登录状态
        print("正在检查登录状态...")
        if not self.is_logged_in():
            print("未检测到登录状态，需要登录")
            # 等待用户登录，直到登录完成
            self.wait_for_login()
            # 登录完成后关闭浏览器
            print("正在关闭浏览器...")
            self.close()
            print("浏览器已关闭")
            # 重新启动浏览器（使用保存的登录状态）
            print("正在重新启动浏览器（使用保存的登录状态）...")
            self.start()
            # 再次确认登录状态
            if not self.is_logged_in():
                raise RuntimeError("登录验证失败，请重新运行程序")
            print("✓ 登录验证成功！")
        else:
            print("✓ 检测到已保存的登录状态")
        
        return self.context
    
    def check_and_login(self):
        """
        检查登录状态，如果未登录则引导用户登录
        用户登录完成后需要手动关闭浏览器，程序会等待浏览器关闭后再继续
        """
        print("\n" + "="*60)
        print("第一步：登录验证")
        print("="*60)
        
        # 检查是否有保存的登录状态
        if self.storage_state_path.exists():
            print("检测到已保存的登录状态")
            response = input("是否使用已保存的登录状态？(y/n，默认y): ").strip().lower()
            if response == '' or response == 'y':
                print("✓ 使用已保存的登录状态\n")
                return
        
        # 启动浏览器让用户登录
        print("正在启动浏览器...")
        if not self.context:
            self.start()
        
        print("未检测到登录状态，需要登录")
        # 等待用户登录并关闭浏览器
        self.wait_for_login()
        
        # 用户关闭浏览器后，我们也关闭上下文
        print("\n检测到浏览器已关闭")
        try:
            self.close()
        except Exception:
            pass
        print("✓ 登录流程完成\n")
    
    def close(self):
        """关闭浏览器"""
        if self.context:
            self.context.close()
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

