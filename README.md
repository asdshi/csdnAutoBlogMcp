# csdnAutoBlogMcp

自动化 CSDN 博客发布工具，支持 MCP 集成。  
核心目标：**让 Agent 先按规范生成/修正 Markdown，再一键自动发布到 CSDN**。

## 项目结构

- `mcp_server/server.py`：MCP 服务入口，提供 Prompt + 工具能力。
- `mcp_server/call_tool.py`：本地调试用的工具调用脚本。
- `csdn_blog_publisher.py`：基于 Playwright 的发布实现。
- `requirements.txt`：项目依赖（`mcp`、`playwright`）。

## 环境要求

- Python 3.10+（建议）
- 已安装 Chromium（通过 Playwright 安装）

## 快速开始

1. 安装依赖

```bash
pip install -r requirements.txt
pip install -r mcp_server/requirements.txt
playwright install chromium
```

2. 启动 MCP 服务

```bash
python mcp_server/server.py
```

3. （可选）本地调试工具调用

```bash
# 查看可用工具
python mcp_server/call_tool.py

# 示例：列出待发布文章
python mcp_server/call_tool.py list_blog_files --args "{}"
```

## 核心工具（推荐主流程）

### 1) `get_blog_format_prompt`

- 类型：MCP tool
- 作用：返回严格的 CSDN Markdown 格式规范与示例 Prompt（仅返回文本，不处理文件）
- 典型用途：
  1. 先调用它获取格式规范；
  2. 把规范交给 Agent 生成/修正文章；
  3. 再调用 `publish_file` 发布。

### 2) `publish_file`

- 类型：MCP tool
- 作用：将指定 Markdown 文件发布到 CSDN
- 约束：
  - 发布前会强制执行格式校验（不可跳过）
  - 校验失败会直接返回错误，需要先修正后再发布
- 成功返回：`ok=true`

## 推荐工作流

1. 调用 `get_blog_format_prompt` 获取格式规范；
2. 让 Agent 按规范输出最终 Markdown；
3. 调用 `publish_file` 发布；
4. 如失败，按错误信息修正后重试。

## 登录态与环境变量

- 默认登录态文件：`./csdn_auth.json`
- 可用环境变量：
  - `CSDN_HEADLESS`：`true/false`，默认 `false`
  - `CSDN_STORAGE_STATE`：登录态文件路径，默认 `./csdn_auth.json`

> 若登录态失效，可通过服务内登录相关工具重新登录（详见 `mcp_server/README.md`）。

## 相关文档

- 更完整的 MCP 工具清单、接入方式与调试说明：`mcp_server/README.md`

---

本项目保持“最小职责”设计：**服务端负责校验与发布，格式化由 Agent + Prompt 侧完成**。
