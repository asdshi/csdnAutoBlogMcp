"""
CSDN 博客自动发布库
基于 Playwright Python 版本

这是一个纯库文件，提供 CSDNBlogPublisher 类和 Markdown 解析功能。
使用示例请参考 example_publish.py 或 README.md
"""

import os
import re
from typing import Dict, Any
from playwright.async_api import async_playwright

# 登录状态存储路径 (只保存一个 JSON 文件)
STORAGE_STATE_PATH = "./csdn_auth.json"
EDITOR_URL = "https://editor.csdn.net/md/"


def parse_markdown_with_frontmatter(file_path: str) -> Dict[str, Any]:
    """
    解析带有 Front Matter 的 Markdown 文件
    
    Front Matter 格式示例:
    ---
    title: 文章标题
    tags: 
      - python
      - 自动化
    category: Python
    use_ai_summary: true
    activity: null
    topic: null
    ---
    
    # 文章正文...
    
    Args:
        file_path: Markdown 文件路径
    
    Returns:
        包含 metadata 和 content 的字典
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 兼容 Windows 换行与 UTF-8 BOM
    content = content.replace('\r\n', '\n').lstrip('\ufeff')
    
    # 匹配 Front Matter (YAML 格式)
    frontmatter_pattern = r'^---\s*\n(.*?)\n---\s*\n?(.*)$'
    match = re.match(frontmatter_pattern, content, re.DOTALL)
    
    if match:
        frontmatter_text = match.group(1)
        body = match.group(2).strip()
        
        # 简单解析 YAML (支持基本格式)
        metadata = {}
        current_key = None
        lines = frontmatter_text.split('\n')
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # 列表项
            if line.startswith('- '):
                if current_key and isinstance(metadata.get(current_key), list):
                    metadata[current_key].append(line[2:].strip())
            # 键值对
            elif ':' in line:
                key, value = line.split(':', 1)
                key = key.strip()
                value = value.strip()
                
                # 处理不同类型的值
                if value.lower() == 'true':
                    metadata[key] = True
                elif value.lower() == 'false':
                    metadata[key] = False
                elif value.lower() == 'null' or value == '':
                    metadata[key] = None
                elif value.isdigit():
                    metadata[key] = int(value)
                else:
                    metadata[key] = value
                
                current_key = key
                
                # 如果值为空，可能是列表开始
                if not value:
                    metadata[key] = []
        
        # 从正文中提取标题（如果 metadata 中没有）
        if 'title' not in metadata or not metadata['title']:
            title_match = re.search(r'^#\s+(.+)$', body, re.MULTILINE)
            if title_match:
                metadata['title'] = title_match.group(1).strip()
        
        return {
            'metadata': metadata,
            'content': body
        }
    else:
        # 没有 Front Matter，仍保留正文并尽量提取标题
        title_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
        title = title_match.group(1).strip() if title_match else os.path.splitext(os.path.basename(file_path))[0]

        return {
            'metadata': {
                'title': title,
            },
            'content': content.strip()
        }


class CSDNBlogPublisher:
    def __init__(self, storage_state_path: str = STORAGE_STATE_PATH):
        """初始化发布器"""
        self.storage_state_path = storage_state_path
        self.browser = None
        self.context = None
        self.page = None
        self.playwright = None

    async def start(self, headless: bool = False):
        """启动浏览器，自动加载已保存的登录状态"""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=headless,
        )
        
        # 如果存在保存的登录状态，则加载
        if os.path.exists(self.storage_state_path):
            print(f"✅ 加载已保存的登录状态: {self.storage_state_path}")
            self.context = await self.browser.new_context(
                storage_state=self.storage_state_path,
                viewport={"width": 1280, "height": 900},
                locale="zh-CN",
            )
        else:
            print("🆕 首次运行，将在登录后保存状态")
            self.context = await self.browser.new_context(
                viewport={"width": 1280, "height": 900},
                locale="zh-CN",
            )
        
        self.page = await self.context.new_page()
        print("✅ 浏览器已启动")

    async def save_login_state(self):
        """保存登录状态到 JSON 文件"""
        if self.context:
            await self.context.storage_state(path=self.storage_state_path)
            print(f"✅ 登录状态已保存到: {self.storage_state_path}")

    async def close(self):
        """关闭浏览器"""
        if self.context:
            await self.context.close()
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        print("✅ 浏览器已关闭")

    async def check_login(self) -> bool:
        """检查是否已登录"""
        await self.page.goto(EDITOR_URL)
        await self.page.wait_for_timeout(3000)
        
        # 如果跳转到登录页面，说明未登录
        if "passport.csdn.net" in self.page.url or "login" in self.page.url:
            return False
        
        # 检查编辑器是否加载
        try:
            await self.page.wait_for_selector('[placeholder*="请输入文章标题"]', timeout=5000)
            return True
        except:
            return False

    async def wait_for_login(self):
        """等待用户登录（如果未登录）"""
        is_logged_in = await self.check_login()
        
        if not is_logged_in:
            print("⚠️  未检测到登录状态，请在浏览器中完成登录...")
            print("   登录后状态会自动保存到一个小的 JSON 文件")
            # 等待用户登录完成，最多等待 5 分钟
            await self.page.wait_for_url("**editor.csdn.net/md/**", timeout=300000)
            # 保存登录状态
            await self.save_login_state()
            print("✅ 登录成功！")
        else:
            print("✅ 已检测到登录状态")
        
        # 等待编辑器加载完成
        await self.page.wait_for_selector('[placeholder*="请输入文章标题"]', timeout=30000)
        print("✅ 编辑器已加载")

    async def publish_blog(
        self,
        title: str,
        content: str,
        tags: list[str] = None,
        category: str = None,
        use_ai_summary: bool = True,
        activity: str = None,
        topic: str = None,
    ):
        """
        发布博客文章（全自动）
        
        Args:
            title: 文章标题 (5-100字)
            content: 文章内容 (Markdown 格式)
            tags: 文章标签列表，如 ["java", "python"]
            category: 标签分类，如 "Java", "Python", "前端" 等
            use_ai_summary: 是否使用 AI 提取摘要
            activity: 创作活动名称（可选）
            topic: 创作话题（可选）
        """
        tags = tags or []
        
        # 1. 确保在编辑器页面
        if "editor.csdn.net/md" not in self.page.url:
            await self.page.goto(EDITOR_URL)
            await self.page.wait_for_load_state("networkidle")
            await self.page.wait_for_timeout(2000)

        # 2. 填写标题
        print(f"📝 填写标题: {title}")
        title_input = self.page.locator('[placeholder*="请输入文章标题"]').first
        await title_input.click()
        await title_input.fill(title)

        # 3. 填写内容
        print("📝 填写内容...")
        try:
            # md 编辑器：先聚焦编辑区，Ctrl/Cmd+A 全选后覆盖输入
            try:
                await self.page.get_by_text("@TOC").first.click(timeout=2000)
            except Exception:
                editor = self.page.locator(".cm-content, .CodeMirror, [contenteditable='true']").first
                await editor.click(timeout=3000)

            await self.page.wait_for_timeout(500)
            await self.page.keyboard.press("ControlOrMeta+A")
            await self.page.keyboard.type(content, delay=5)
        except Exception as e:
            print(f"⚠️  md 编辑器操作失败: {e}")
            try:
                editor = self.page.locator(".editor-content, .markdown-body, [contenteditable='true'], .cm-content").first
                await editor.click()
                await editor.fill(content)
            except:
                print("❌ 无法定位编辑器")
                return False

        # 4. 关闭可能出现的提示框
        try:
            close_btn = self.page.locator(".edit-title-close")
            if await close_btn.is_visible():
                await close_btn.click()
                await self.page.wait_for_timeout(500)
        except:
            pass

        # 5. 先点击“发布文章”打开发布弹层
        print("⚙️  打开发布设置...")
        try:
            publish_panel_btn = self.page.get_by_role("button", name="发布文章")
            await publish_panel_btn.first.click()
            await self.page.wait_for_selector("button:has-text('添加文章标签')", timeout=5000)
            await self.page.wait_for_timeout(1000)
        except Exception as e:
            print(f"⚠️  打开发布设置失败: {e}")
            return False

        # 6. 添加文章标签
        if tags:
            print(f"🏷️  添加标签: {tags}")
            try:
                add_tag_btn = self.page.get_by_role("button", name="添加文章标签")
                if await add_tag_btn.is_visible():
                    await add_tag_btn.click()
                    await self.page.wait_for_timeout(800)

                    # 新版交互：在标签输入框中输入后按 Enter 添加
                    tag_input = self.page.get_by_role("textbox", name="文章标签*")
                    if not await tag_input.is_visible():
                        tag_input = self.page.locator('[placeholder*="Enter键入可添加自定义标签"]').first

                    for tag in tags:
                        tag_text = str(tag).strip()
                        if not tag_text:
                            continue

                        try:
                            await tag_input.click()
                            await self.page.wait_for_timeout(400)
                            await tag_input.fill(tag_text)
                            await self.page.wait_for_timeout(500)
                            await tag_input.press("Enter")
                            await self.page.wait_for_timeout(900)
                        except Exception as tag_err:
                            print(f"⚠️  标签 '{tag_text}' 添加失败，已跳过: {tag_err}")
                            continue

                    close_btn = self.page.get_by_role("button", name="关闭").nth(2)
                    if await close_btn.is_visible():
                        await close_btn.click()
                        await self.page.wait_for_timeout(700)
            except Exception as e:
                print(f"⚠️  添加标签失败: {e}")
                try:
                    close_btn = self.page.get_by_role("button", name="关闭").nth(2)
                    if await close_btn.is_visible():
                        await close_btn.click()
                        await self.page.wait_for_timeout(500)
                except:
                    pass
        else:
            print("ℹ️  未提供 tags，跳过标签设置")

        # 7. AI 提取摘要
        if use_ai_summary:
            print("🤖 使用 AI 提取摘要...")
            try:
                ai_summary_btn = self.page.get_by_text("AI提取摘要")
                if await ai_summary_btn.is_visible():
                    await ai_summary_btn.click()
                    await self.page.wait_for_timeout(3000)

                    # 提取后关闭右侧 AI 助手，避免遮挡底部发布按钮
                    ai_close_btn = self.page.locator(
                        "body > div.app.app--light > div.layout > div.layout__panel.flex.flex--row > div > div.layout__panel.flex.flex--row > div.layout__panel.layout__panel--side-bar.show-ai > div > div.side-title.flex.flex--row.is-assistant > button"
                    )
                    if await ai_close_btn.is_visible():
                        await ai_close_btn.click()
                        await self.page.wait_for_timeout(300)
            except:
                print("⚠️  AI 摘要功能不可用")

        # 8. 选择创作活动（未指定时默认选择第一个）
        print(f"🎯 选择创作活动: {activity if activity else '默认第一个'}")
        try:
            activity_selector = self.page.get_by_role("textbox", name="请选择创作活动")
            if not await activity_selector.is_visible():
                activity_selector = self.page.locator("div").filter(has_text="请选择创作活动").first
            await activity_selector.click()
            await self.page.wait_for_timeout(500)

            selected = False
            if activity:
                activity_option = self.page.get_by_text(activity, exact=True)
                if await activity_option.first.is_visible():
                    await activity_option.first.click()
                    selected = True
                    await self.page.wait_for_timeout(500)

            if not selected:
                first_activity = self.page.locator(
                    "body > div.el-select-dropdown.el-popper.drop-activity-popper > div.el-scrollbar > div.el-select-dropdown__wrap.el-scrollbar__wrap > ul > li:nth-child(1)"
                )
                if not await first_activity.is_visible():
                    first_activity = self.page.locator("[role='option']:not([aria-disabled='true'])").first
                if await first_activity.is_visible():
                    await first_activity.click()
                    await self.page.wait_for_timeout(500)
                else:
                    print("⚠️  未找到可选创作活动")
        except Exception as e:
            print(f"⚠️  选择创作活动失败: {e}")

        # 9. 选择创作话题
        if topic:
            print(f"💬 选择创作话题: {topic}")
            try:
                topic_selector = self.page.locator("div").filter(has_text="请选择创作话题").nth(3)
                await topic_selector.click()
                await self.page.wait_for_timeout(500)
                
                topic_option = self.page.get_by_text(topic)
                if await topic_option.is_visible():
                    await topic_option.click()
                    await self.page.wait_for_timeout(500)
            except:
                print(f"⚠️  创作话题 '{topic}' 未找到")

        # 10. 自动点击发布按钮
        print("🚀 发布博客...")
        try:
            publish_btn = self.page.get_by_label("Insert publishArticle").get_by_role("button", name="发布文章")
            if await publish_btn.is_visible():
                await publish_btn.click()
            else:
                raise Exception("发布弹层按钮不可见")
        except Exception:
            # 兼容旧页面文案
            publish_btn = self.page.get_by_role("button", name="发布博客")
            await publish_btn.click()
        
        # 等待发布完成
        await self.page.wait_for_timeout(3000)
        
        # 检查是否发布成功（检查 URL 变化或成功提示）
        if "success" in self.page.url or "detail" in self.page.url:
            print("✅ 博客发布成功！")
            print(f"📄 文章链接: {self.page.url}")
            return True
        else:
            print("✅ 发布请求已提交，请检查发布结果")
            return True


    async def publish_from_file(self, file_path: str) -> bool:
        """
        从 Markdown 文件读取并发布博客
        
        Args:
            file_path: Markdown 文件路径
        
        Returns:
            发布是否成功
        """
        print(f"\n📄 读取文件: {file_path}")
        
        # 解析文件
        data = parse_markdown_with_frontmatter(file_path)
        metadata = data['metadata']
        content = data['content']
        
        # 提取参数
        title = metadata.get('title') or os.path.splitext(os.path.basename(file_path))[0]
        tags = metadata.get('tags')
        category = metadata.get('category')
        use_ai_summary = metadata.get('use_ai_summary', True)
        activity = metadata.get('activity')
        topic = metadata.get('topic')

        # 兼容 "tags: python,自动化" 这种字符串格式
        if isinstance(tags, str):
            tags = [x.strip() for x in tags.split(',') if x.strip()]
        
        print(f"📝 标题: {title}")
        print(f"🏷️  标签: {tags if tags else '未设置'}")
        print(f"📂 分类: {category if category else '未设置'}")
        
        # 发布
        return await self.publish_blog(
            title=title,
            content=content,
            tags=tags,
            category=category,
            use_ai_summary=use_ai_summary,
            activity=activity,
            topic=topic,
        )


# 纯库文件，不包含执行逻辑
# 使用示例请参考 example_publish.py
