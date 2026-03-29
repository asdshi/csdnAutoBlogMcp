# CSDN Publisher MCP Server

这个目录是独立的 MCP 服务，用于把 Markdown 文章发布到 CSDN。

## 目录结构

- `server.py` MCP 服务入口
- `requirements.txt` 独立依赖

## 本地部署

1. 安装依赖

```powershell
pip install -r mcp_server/requirements.txt
playwright install chromium
```

2. 准备登录态

- 如果项目根目录已有 `csdn_auth.json`，服务会直接复用。
- 如果登录态失效，调用 `ensure_login` 工具后在打开的浏览器里手动登录一次。

3. 启动 MCP 服务

```powershell
python mcp_server/server.py
```

## 可用工具

- `check_login_status` 检查登录是否有效
- `ensure_login` 确保登录可用（必要时手动登录）
- `list_blog_files` 列出待发布 Markdown 文件
- `publish_file` 按文件发布
- `publish_markdown` 按文本发布
- `shutdown_browser` 主动关闭浏览器

## 可选环境变量

- `CSDN_HEADLESS`：`true/false`，默认 `false`
- `CSDN_STORAGE_STATE`：登录状态文件路径，默认 `./csdn_auth.json`

## 在 MCP 客户端中接入

如果客户端支持 stdio 配置，可使用：

- command: `python`
- args: `mcp_server/server.py`
- cwd: 项目根目录

这样客户端就可以直接调用本服务的发布工具。

## 本地快速调用（调试）

如果你想先在终端验证工具调用，可以使用：

```powershell
# 列出工具
python mcp_server/call_tool.py

# 调用工具（示例：列出 blogs 目录）
python mcp_server/call_tool.py list_blog_files --args "{}"

# 调用工具（示例：按文件发布）
python mcp_server/call_tool.py publish_file --args '{"file_path":"blogs/example-blog.md"}'
```
