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


MARKDOWN_FORMAT_GUIDE = """# CSDN 博客 Markdown 严格规范（机器可执行）

## 强制要求

1. 必须输出完整 Markdown 文件，不允许输出解释文字。
2. 文件只能有一个 Front Matter，且必须在文件最开头。
3. Front Matter 结束后必须空一行，再开始正文。
4. Front Matter 字段顺序必须固定，不能增删、不能换序：
     - title
     - tags
     - category
     - use_ai_summary
     - activity
     - topic
5. use_ai_summary 只能是 true 或 false（小写）。
6. activity 和 topic 为空时必须写 null（小写），不能写空字符串。
7. tags 必须是 YAML 数组（一行一个 `- `），即使为空也要保留 `tags:` 行。
8. 正文必须包含至少一个一级标题（`# 标题`）。

## 唯一允许的模板

```markdown
---
title: 文章标题（5-100字）
tags:
    - 标签1
    - 标签2
category: 技术分享
use_ai_summary: true
activity: null
topic: null
---

# 文章标题

正文内容...
```

## 字段校验规则

- title: 必填，长度 5-100。
- tags: 必填键，值为数组；可空数组。
- category: 必填，非空字符串。
- use_ai_summary: 必填，布尔值。
- activity: 必填，可为字符串或 null。
- topic: 必填，可为字符串或 null。

## 纠错流程（必须执行）

1. 先读取原文。
2. 按上方“唯一允许的模板”重写为规范格式。
3. 不保留重复 front matter、重复 title 字段、或 front matter 外的元数据残留。
4. 再执行格式校验；若失败，继续修正直到通过。

## 失败处理

- 如果 title 缺失：从正文第一个一级标题提取；仍缺失则使用“未命名技术分享”。
- 如果正文没有一级标题：自动在正文顶部补 `# {title}`。
- 如果字段缺失：按默认值补齐。
"""


def _to_bool(value: str, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


REQUIRED_FRONT_MATTER_ORDER = ["title", "tags", "category", "use_ai_summary", "activity", "topic"]


def _normalize_text(content: str) -> str:
    return content.replace("\r\n", "\n").lstrip("\ufeff")


def _split_front_matter(content: str) -> tuple[str | None, str]:
    text = _normalize_text(content).lstrip("\n")
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.DOTALL)
    if not match:
        return None, text.strip()
    return match.group(1), match.group(2).strip()


def _parse_front_matter(frontmatter_text: str | None) -> dict[str, Any]:
    metadata: dict[str, Any] = {}
    if not frontmatter_text:
        return metadata

    current_key: str | None = None
    for raw_line in frontmatter_text.split("\n"):
        line = raw_line.rstrip()
        if not line.strip():
            continue

        if line.lstrip().startswith("- "):
            if current_key and isinstance(metadata.get(current_key), list):
                metadata[current_key].append(line.lstrip()[2:].strip())
            continue

        if ":" not in line:
            continue

        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        current_key = key

        if value == "":
            metadata[key] = []
        elif value.lower() == "true":
            metadata[key] = True
        elif value.lower() == "false":
            metadata[key] = False
        elif value.lower() == "null":
            metadata[key] = None
        else:
            metadata[key] = value

    return metadata


def _extract_title_from_body(body: str) -> str | None:
    title_match = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
    if title_match:
        return title_match.group(1).strip()
    return None


def _normalize_title(title: str | None) -> str:
    value = (title or "").strip()
    if not value:
        value = "未命名技术分享"
    if len(value) < 5:
        value = f"{value} 技术分享"
    if len(value) > 100:
        value = value[:100].strip()
    return value


def _normalize_tags(tags: Any) -> list[str]:
    values: list[str]
    if tags is None:
        values = []
    elif isinstance(tags, list):
        values = [str(tag).strip() for tag in tags]
    else:
        values = [segment.strip() for segment in str(tags).split(",")]

    unique: list[str] = []
    for item in values:
        if item and item not in unique:
            unique.append(item)
    return unique


def _build_canonical_markdown(metadata: dict[str, Any], body: str) -> str:
    lines: list[str] = ["---"]
    lines.append(f"title: {metadata['title']}")
    lines.append("tags:")
    for tag in metadata["tags"]:
        lines.append(f"  - {tag}")
    lines.append(f"category: {metadata['category']}")
    lines.append(f"use_ai_summary: {'true' if metadata['use_ai_summary'] else 'false'}")
    lines.append(f"activity: {metadata['activity'] if metadata['activity'] is not None else 'null'}")
    lines.append(f"topic: {metadata['topic'] if metadata['topic'] is not None else 'null'}")
    lines.append("---")
    lines.append("")
    lines.append(body.strip())
    lines.append("")
    return "\n".join(lines)


def normalize_markdown_format(content: str) -> tuple[str, dict[str, Any], list[str]]:
    frontmatter_text, body = _split_front_matter(content)
    parsed = _parse_front_matter(frontmatter_text)
    changes: list[str] = []

    title_source = parsed.get("title") or _extract_title_from_body(body)
    title = _normalize_title(str(title_source) if title_source is not None else None)
    if parsed.get("title") != title:
        changes.append("title 已规范化")

    tags = _normalize_tags(parsed.get("tags"))
    if parsed.get("tags") != tags:
        changes.append("tags 已规范化为数组")

    category = parsed.get("category")
    if not category:
        category = "技术分享"
        changes.append("category 缺失，已补默认值")
    else:
        category = str(category).strip()

    use_ai_summary = parsed.get("use_ai_summary")
    if not isinstance(use_ai_summary, bool):
        use_ai_summary = True
        changes.append("use_ai_summary 非布尔值，已修正为 true")

    activity = parsed.get("activity")
    if activity is not None:
        activity = str(activity).strip() or None

    topic = parsed.get("topic")
    if topic is not None:
        topic = str(topic).strip() or None

    normalized_body = body.strip()
    if not normalized_body:
        normalized_body = f"# {title}\n\n请补充正文内容。"
        changes.append("正文为空，已生成占位正文")
    elif not re.search(r"^#\s+", normalized_body, re.MULTILINE):
        normalized_body = f"# {title}\n\n{normalized_body}"
        changes.append("正文缺少一级标题，已补齐")

    normalized_metadata = {
        "title": title,
        "tags": tags,
        "category": category,
        "use_ai_summary": use_ai_summary,
        "activity": activity,
        "topic": topic,
    }
    canonical = _build_canonical_markdown(normalized_metadata, normalized_body)

    if _normalize_text(content).strip() != canonical.strip():
        changes.append("Front Matter 顺序与格式已统一")

    return canonical, normalized_metadata, changes


def validate_markdown_format(content: str) -> tuple[bool, list[str]]:
    """
    验证 Markdown 内容是否符合 CSDN 博客格式规范。

    Returns:
        (is_valid, list_of_errors)
    """
    errors: list[str] = []
    text = _normalize_text(content)

    frontmatter_text, body = _split_front_matter(text)
    if frontmatter_text is None:
        return False, ["❌ 缺少或无法解析 Front Matter（文件需以 --- 开头并正确闭合）"]

    metadata = _parse_front_matter(frontmatter_text)

    for field in REQUIRED_FRONT_MATTER_ORDER:
        if field not in metadata:
            errors.append(f"❌ Front Matter 缺少字段: {field}")

    title = str(metadata.get("title", "")).strip()
    if not title:
        errors.append("❌ title 不能为空")
    elif len(title) < 5 or len(title) > 100:
        errors.append(f"❌ title 字数不符合要求（当前 {len(title)}，需 5-100）")

    tags = metadata.get("tags")
    if not isinstance(tags, list):
        errors.append("❌ tags 必须是数组格式")

    if not isinstance(metadata.get("use_ai_summary"), bool):
        errors.append("❌ use_ai_summary 必须是布尔值（true/false）")

    if not body.strip():
        errors.append("❌ 正文不能为空")
    elif not re.search(r"^#\s+", body, re.MULTILINE):
        errors.append("❌ 正文必须包含至少一个一级标题（# 标题）")

    return len(errors) == 0, errors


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
async def get_blog_format_prompt() -> dict[str, Any]:
    """返回给 Agent 的严格格式化 Prompt（仅返回规范文本，不改文件）。

    适用场景：
    - 客户端不支持 MCP prompt 能力
    - 需要通过 tool 调用拿到完整格式规范
    """
    return {
        "ok": True,
        "prompt": MARKDOWN_FORMAT_GUIDE,
        "message": "请将 prompt 原文交给 Agent，按规范改写 Markdown 文件后再调用 publish_file。",
    }


@mcp.tool()
async def publish_file(file_path: str) -> dict[str, Any]:
    """发布一个 Markdown 文件到 CSDN。
    
    这个工具会：
    1. 读取 Markdown 文件
    2. 强制校验格式（不可跳过）
    3. 解析 Front Matter 元数据
    4. 自动发布到 CSDN
    
    Args:
        file_path: 相对或绝对路径，如 'blogs/my-article.md'
    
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

    is_valid, errors = validate_markdown_format(content)
    if not is_valid:
        return {
            "ok": False,
            "validation_errors": errors,
            "message": "格式校验失败。请先根据 blog_format_guide 修正文档后再发布。",
        }

    normalized_content, metadata, _ = normalize_markdown_format(content)
    _, body = _split_front_matter(normalized_content)
    publish_body = body if body else content
    title = metadata["title"]
    tags = metadata["tags"]
    category = metadata["category"]
    use_ai_summary = metadata["use_ai_summary"]
    activity = metadata["activity"]
    topic = metadata["topic"]

    # 发布文件
    async with runtime._lock:
        publisher = await runtime.get_publisher()
        await publisher.wait_for_login()
        ok = await publisher.publish_blog(
            title=title,
            content=publish_body,
            tags=tags,
            category=category,
            use_ai_summary=use_ai_summary,
            activity=activity,
            topic=topic,
        )
        return {
            "ok": bool(ok),
            "file": abs_path,
            "message": "✅ 发布成功" if ok else "⚠️ 发布请求已提交，请检查 CSDN 发布结果",
        }


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
