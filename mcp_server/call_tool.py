"""Simple MCP stdio client for calling tools on this local server."""

import argparse
import asyncio
import json
import os
import pathlib

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def _run(tool_name: str | None, arguments: dict) -> None:
    root = pathlib.Path(__file__).resolve().parents[1]
    server_file = pathlib.Path(__file__).resolve().parent / "server.py"

    server_params = StdioServerParameters(
        command="python",
        args=[str(server_file)],
        cwd=str(root),
        env={
            **os.environ,
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
        },
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            if not tool_name:
                tools = await session.list_tools()
                print(json.dumps([t.name for t in tools.tools], ensure_ascii=False, indent=2))
                return

            result = await session.call_tool(tool_name, arguments=arguments)
            output = {
                "isError": result.isError,
                "structuredContent": result.structuredContent,
                "content": [
                    c.model_dump() if hasattr(c, "model_dump") else str(c)
                    for c in (result.content or [])
                ],
            }
            print(json.dumps(output, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Call local MCP server tools.")
    parser.add_argument("tool", nargs="?", help="Tool name. Omit to list tools.")
    parser.add_argument(
        "--args",
        default="{}",
        help="JSON object for tool arguments, e.g. '{\"folder\":\"blogs\"}'",
    )

    ns = parser.parse_args()

    try:
        args_obj = json.loads(ns.args)
        if not isinstance(args_obj, dict):
            raise ValueError("--args must be a JSON object")
    except Exception as ex:
        raise SystemExit(f"Invalid --args JSON: {ex}")

    asyncio.run(_run(ns.tool, args_obj))


if __name__ == "__main__":
    main()
