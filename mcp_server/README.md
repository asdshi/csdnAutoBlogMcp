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

### 格式化和验证

- `blog_format_guide`（Prompt，非工具）：获取 CSDN 博客 Markdown 格式化完整指南。LLM 会主动读取此 Prompt 来了解格式要求。
- `validate_markdown_format_tool` 验证 Markdown 内容是否符合规范。发布前强烈建议使用此工具进行验证。

### 发布流程

- `check_login_status` 检查登录是否有效
- `ensure_login` 确保登录可用（必要时手动登录）
- `publish_file` 按文件发布（会自动验证格式）
- `publish_markdown` 按参数直接发布

### 工具列表

- `list_blog_files` 列出待发布 Markdown 文件
- `shutdown_browser` 主动关闭浏览器

## 工作流程建议

### 方案 1：从 Markdown 文件发布（推荐）
1. 准备符合格式的 Markdown 文件（包含 Front Matter）
2. 调用 `validate_markdown_format_tool` 验证格式
3. 如果验证通过，调用 `publish_file` 发布

### 方案 2：从原始文本发布
1. 阅读 `blog_format_guide` Prompt，了解格式要求
2. 提供原始文本给 LLM 格式化
3. 调用 `validate_markdown_format_tool` 验证格式化结果
4. 如果验证通过，调用 `publish_markdown` 发布

### 方案 3：使用 MCP 全流程（完整自动化）
```
原始文本 → LLM 读 blog_format_guide Prompt → LLM 格式化
→ validate_markdown_format_tool 验证 → publish_file/publish_markdown 发布
```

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
