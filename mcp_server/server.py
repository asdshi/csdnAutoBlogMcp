"""MCP server for publishing Markdown blogs to CSDN."""

import asyncio
import os
import re
import sys
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

# Ensure project root is importable when starting from this folder.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from csdn_blog_publisher import CSDNBlogPublisher  # noqa: E402

mcp = FastMCP("csdn-publisher")


MARKDOWN_FORMAT_GUIDE = """# CSDN 博客 Markdown 格式规范

## 文件结构

你的 Markdown 博客必须遵循以下格式：

### 1. Front Matter（YAML 元数据）
文件顶部必须包含 YAML Front Matter，格式如下：

\`\`\`yaml
---
title: 文章标题（必填，5-100字）
tags: 
  - python
  - 自动化
category: Python
use_ai_summary: true
activity: null
topic: null
---
\`\`\`

**字段说明：**
- `title` (string, 必填): 文章标题，5-100 个字
- `tags` (array): 标签列表，每个标签一行以 `- ` 开头
- `category` (string): 文章分类（如 Python、Java、前端、后端等）
- `use_ai_summary` (boolean): 是否使用 AI 提取摘要（true/false）
- `activity` (string or null): 创作活动名称，无则填 null
- `topic` (string or null): 创作话题，无则填 null

**顺序严格要求：** title → tags → category → use_ai_summary → activity → topic

### 2. 正文内容

紧跟 Front Matter 后，写文章正文。

**格式要求：**
- 使用 Markdown 语法：# 标题、## 小标题、### 三级标题
- 包含段落、列表（有序/无序）、代码块等结构
- 保持段落清晰，逻辑完整
- 代码块使用标准 Markdown 语法：\`\`\`language 代码 \`\`\`

**内容结构建议：**
1. 简介（说明文章目的和主要内容）
2. 分点说明（核心知识点或步骤）
3. 总结（要点回顾或建议）

## 验证清单

发布前请确保：
- [ ] Front Matter 存在且格式正确
- [ ] title 字数在 5-100 之间
- [ ] tags 是数组格式，每个标签独占一行
- [ ] 所有必填字段都有值（或用 null）
- [ ] 正文包含至少一个 # 标题
- [ ] 正文内容不为空
- [ ] 代码块标记正确闭合

## 例子

\`\`\`markdown
---
title: Python 自动化测试最佳实践
tags: 
  - python
  - 自动化
  - 测试
category: Python
use_ai_summary: true
activity: null
topic: null
---

# Python 自动化测试最佳实践

## 简介

自动化测试是现代软件开发的必需能力...

## 核心要点

1. 使用 pytest 框架
2. 编写可重用的 fixture
3. 定期运行测试

## 总结

...
\`\`\`
"""


def _to_bool(value: str, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def validate_markdown_format(content: str) -> tuple[bool, list[str]]:
    """
    验证 Markdown 内容是否符合 CSDN 博客格式规范。
    
    Returns:
        (is_valid, list_of_errors)
    """
    errors = []
    
    # 检查 Front Matter
    if not content.startswith("---"):
        errors.append("❌ 文件必须以 --- 开头（YAML Front Matter）")
        return False, errors
    
    # 提取 Front Matter
    parts = content.split("---", 2)
    if len(parts) < 3:
        errors.append("❌ Front Matter 没有正确闭合（需要两行 ---）")
        return False, errors
    
    frontmatter_text = parts[1]
    body = parts[2].strip()
    
    # 验证 title 存在
    if "title:" not in frontmatter_text:
        errors.append("❌ Front Matter 缺少 title 字段")
    else:
        title_match = re.search(r'title:\s*(.+)', frontmatter_text)
        if title_match:
            title = title_match.group(1).strip()
            if len(title) < 5 or len(title) > 100:
                errors.append(f"⚠️ title 字数不符合要求（当前 {len(title)} 字，需要 5-100 字）: {title}")
    
    # 验证 tags 格式
    if "tags:" in frontmatter_text:
        tags_section = re.search(r'tags:\s*([\s\S]*?)(?=\n[a-z]|\Z)', frontmatter_text)
        if tags_section:
            tags_text = tags_section.group(1)
            if not re.search(r'^\s*-\s+\S', tags_text, re.MULTILINE):
                errors.append("⚠️ tags 格式不正确（应为数组格式，每行以 '- ' 开头）")
    
    # 验证必填字段
    required_fields = ["title", "category", "use_ai_summary"]
    for field in required_fields:
        if field not in frontmatter_text:
            errors.append(f"⚠️ Front Matter 缺少 {field} 字段")
    
    # 验证正文
    if not body:
        errors.append("❌ 文章正文为空")
        return False, errors
    
    # 检查是否有标题
    if not re.search(r'^#\s+', body, re.MULTILINE):
        errors.append("❌ 正文缺少 Markdown 标题（# 开头）")
    
    # 如果没有错误，返回成功
    if not errors:
        errors.append("✅ 格式验证通过")
    
    return len(errors) == 1, errors  # 只有一个"通过"信息时返回 True


class PublisherRuntime:
    """Shared runtime that serializes browser operations across tool calls."""

    def __init__(self) -> None:
        self._publisher: CSDNBlogPublisher | None = None
        self._lock = asyncio.Lock()
        self._headless = _to_bool(os.getenv("CSDN_HEADLESS"), default=False)
        self._storage = os.getenv("CSDN_STORAGE_STATE", "./csdn_auth.json")

    async def get_publisher(self) -> CSDNBlogPublisher:
        if self._publisher is None:
            publisher = CSDNBlogPublisher(storage_state_path=self._storage)
            await publisher.start(headless=self._headless)
            self._publisher = publisher
        return self._publisher

    async def close(self) -> None:
        if self._publisher is not None:
            await self._publisher.close()
            self._publisher = None


runtime = PublisherRuntime()


@mcp.prompt()
def blog_format_guide(context: str = "general") -> str:
    """获取 CSDN 博客 Markdown 格式化指南。
    
    这个 Prompt 包含完整的格式要求和验证清单，供你在格式化博客时参考。
    """
    return MARKDOWN_FORMAT_GUIDE


@mcp.tool()
async def validate_markdown_format_tool(markdown_content: str) -> dict[str, Any]:
    """验证 Markdown 内容是否符合 CSDN 博客格式规范。
    
    这个工具会检查：
    - Front Matter（YAML 头部）是否存在且格式正确
    - title 字数是否在 5-100 之间
    - tags 是否为数组格式
    - 必填字段（title、category、use_ai_summary）是否都有
    - 正文是否包含 Markdown 标题
    
    Args:
        markdown_content: 完整的 Markdown 文件内容
    
    Returns:
        {
            "valid": bool,
            "errors": list[str],
            "message": "具体反馈"
        }
    """
    is_valid, errors = validate_markdown_format(markdown_content)
    return {
        "valid": is_valid,
        "errors": errors,
        "message": "✅ 格式验证通过，可以发布" if is_valid else "❌ 格式验证失败，请按上述提示修正后再试"
    }


@mcp.tool()
async def check_login_status() -> dict[str, Any]:
    """检查 CSDN 编辑器的登录状态。
    
    这个工具检查保存的登录态（csdn_auth.json）是否仍然有效。
    如果无效，返回 logged_in=false，你可以后续调用 ensure_login 进行登录。
    
    Returns:
        {
            "logged_in": bool,
            "storage_state_path": str,
            "headless": bool,
            "message": str
        }
    """
    async with runtime._lock:
        publisher = await runtime.get_publisher()
        is_logged_in = await publisher.check_login()
        return {
            "logged_in": is_logged_in,
            "storage_state_path": runtime._storage,
            "headless": runtime._headless,
            "message": "login ok" if is_logged_in else "login required",
        }


@mcp.tool()
async def ensure_login() -> dict[str, Any]:
    """Ensure login is valid. If invalid, open page and wait for manual login."""
    async with runtime._lock:
        publisher = await runtime.get_publisher()
        await publisher.wait_for_login()
        return {
            "ok": True,
            "message": "editor ready and login confirmed",
            "storage_state_path": runtime._storage,
        }


@mcp.tool()
async def publish_file(file_path: str, skip_validation: bool = False) -> dict[str, Any]:
    """发布一个 Markdown 文件到 CSDN。
    
    这个工具会：
    1. 读取 Markdown 文件
    2. 验证格式是否符合规范（除非 skip_validation=true）
    3. 解析 Front Matter 元数据
    4. 自动发布到 CSDN
    
    Args:
        file_path: 相对或绝对路径，如 'blogs/my-article.md'
        skip_validation: 是否跳过格式验证（默认 false，建议保留验证）
    
    Returns:
        {
            "ok": bool,
            "file": str,
            "message": str,
            "validation_errors": list[str] (如果验证失败)
        }
    """
    abs_path = str((PROJECT_ROOT / file_path).resolve()) if not Path(file_path).is_absolute() else file_path

    if not Path(abs_path).exists():
        return {"ok": False, "error": f"file not found: {file_path}"}
    
    # 读取并验证文件内容
    try:
        with open(abs_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        return {"ok": False, "error": f"failed to read file: {e}"}
    
    # 验证格式（除非明确跳过）
    if not skip_validation:
        is_valid, errors = validate_markdown_format(content)
        if not is_valid:
            return {
                "ok": False,
                "validation_errors": errors,
                "message": "格式验证失败，请先修正文件格式再发布"
            }

    # 发布文件
    async with runtime._lock:
        publisher = await runtime.get_publisher()
        await publisher.wait_for_login()
        ok = await publisher.publish_from_file(abs_path)
        return {
            "ok": bool(ok),
            "file": abs_path,
            "message": "✅ 发布成功" if ok else "⚠️ 发布请求已提交，请检查 CSDN 发布结果",
        }


@mcp.tool()
async def publish_markdown(
    title: str,
    content: str,
    tags: list[str] | None = None,
    category: str | None = None,
    use_ai_summary: bool = True,
    activity: str | None = None,
    topic: str | None = None,
) -> dict[str, Any]:
    """直接发布 Markdown 内容到 CSDN（参数方式）。
    
    这个工具适用于你已经有格式化好的参数，直接组装发布的场景。
    如果你有完整的 Markdown 文件（包含 Front Matter），建议用 publish_file。
    
    Args:
        title: 文章标题（必填，5-100 字）
        content: 文章正文（Markdown 格式）
        tags: 标签列表，如 ["python", "自动化"]
        category: 文章分类，如 "Python"、"Java" 等
        use_ai_summary: 是否使用 AI 提取摘要（默认 true）
        activity: 创作活动名称（可选）
        topic: 创作话题（可选）
    
    Returns:
        {
            "ok": bool,
            "title": str,
            "message": str
        }
    
    Note:
        参数验证：
        - title: 必填，长度 5-100
        - content: 必填，不能为空
        - tags: 大小写不敏感，建议小写
    """
    async with runtime._lock:
        publisher = await runtime.get_publisher()
        await publisher.wait_for_login()
        ok = await publisher.publish_blog(
            title=title,
            content=content,
            tags=tags,
            category=category,
            use_ai_summary=use_ai_summary,
            activity=activity,
            topic=topic,
        )
        return {
            "ok": bool(ok),
            "title": title,
            "message": "published" if ok else "publish failed",
        }


@mcp.tool()
async def list_blog_files(folder: str = "blogs") -> dict[str, Any]:
    """List markdown files in a blog folder."""
    target = (PROJECT_ROOT / folder).resolve() if not Path(folder).is_absolute() else Path(folder)
    if not target.exists() or not target.is_dir():
        return {"ok": False, "error": f"folder not found: {folder}"}

    files = sorted(str(p.relative_to(PROJECT_ROOT)) for p in target.glob("*.md") if p.is_file())
    return {"ok": True, "folder": str(target), "count": len(files), "files": files}


@mcp.tool()
async def shutdown_browser() -> dict[str, Any]:
    """Close browser context to release resources."""
    async with runtime._lock:
        await runtime.close()
        return {"ok": True, "message": "browser closed"}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
