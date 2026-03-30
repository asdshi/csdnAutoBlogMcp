# csdnAutoBlogMcp

自动化 CSDN 博客发布工具，支持 MCP 集成。

## 功能列表

- **get_blog_format_prompt**
  - 类型：MCP 工具（tool）
  - 作用：返回严格的 CSDN 博客 Markdown 格式规范和示例 Prompt（不做任何文件处理，仅返回文本）。
  - 用法：
    1. 调用 `get_blog_format_prompt` 获取格式要求和例子。
    2. 将返回的 prompt 交给 Agent，按规范改写你的 Markdown 文件。
    3. 文件修正后再调用 `publish_file` 发布。

- **publish_file**
  - 类型：MCP 工具（tool）
  - 作用：发布指定 Markdown 文件到 CSDN。
  - 约束：
    - 发布前会强制校验格式（不可跳过）。
    - 校验不通过会直接报错，需先修正格式。
  - 用法：
    1. 确保你的 Markdown 文件已完全符合 `get_blog_format_prompt` 返回的规范。
    2. 调用 `publish_file`，参数为文件路径。
    3. 发布成功会返回 ok=true。

## 推荐工作流

1. 调用 `get_blog_format_prompt` 获取格式规范。
2. 让 Agent 按规范修正你的 Markdown 文件。
3. 调用 `publish_file` 发布。

---

本项目极简设计，仅保留上述两个核心功能，所有格式校验、修正均由 Agent+Prompt 侧完成，服务端只负责校验和发布。
