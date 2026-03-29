"""MCP server for publishing Markdown blogs to CSDN."""

import asyncio
import os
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


def _to_bool(value: str, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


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


@mcp.tool()
async def check_login_status() -> dict[str, Any]:
    """Check whether CSDN editor login state is valid."""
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
async def publish_file(file_path: str) -> dict[str, Any]:
    """Publish one Markdown file to CSDN using front matter metadata."""
    abs_path = str((PROJECT_ROOT / file_path).resolve()) if not Path(file_path).is_absolute() else file_path

    if not Path(abs_path).exists():
        return {"ok": False, "error": f"file not found: {file_path}"}

    async with runtime._lock:
        publisher = await runtime.get_publisher()
        await publisher.wait_for_login()
        ok = await publisher.publish_from_file(abs_path)
        return {
            "ok": bool(ok),
            "file": abs_path,
            "message": "published" if ok else "publish failed",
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
    """Publish markdown content directly to CSDN."""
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
