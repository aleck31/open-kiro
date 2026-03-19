# Open Kiro

Open Kiro API 网关 — 将 Kiro 的封闭 API 开放为标准 OpenAI + Anthropic 兼容接口。

**[English](README.md)** | **[中文](README_CN.md)**

> ⚠️ **注意：** Kiro 后端会注入 IDE 系统提示词，包含工具定义（readFile, fsWrite, webSearch 等），这些工具只在 Kiro IDE 内有效。Open Kiro 实现了三层防御（反提示词注入 + 助手确认 + 响应清洗）来对抗这一问题。

## 功能特性

- 🔄 **双协议 API** — OpenAI `/v1/chat/completions` + Anthropic `/v1/messages`
- 🔐 **API Key 认证** — 通过 `PROXY_API_KEY` 保护网关（支持 `Authorization: Bearer` 和 `x-api-key`）
- 🔑 **多认证源** — 环境变量、JSON 凭证文件、kiro-cli SQLite（自动检测）
- 🧹 **提示词清洗** — 三层防御对抗 Kiro IDE 提示词注入
- 🛠️ **Strands Agent** — 内置 + MCP 工具，通过 OpenAI 兼容 API 自回环
- 🌐 **Dashboard** — Gradio 多页面管理面板（Chatbox 演示、监控、设置）
- 📊 **Token 估算** — CJK 感知的 token 计数（tiktoken + 降级方案）
- 📈 **Prometheus 监控** — 请求计数、延迟、token 统计、错误、重试

## 快速开始

```bash
# 前置条件：kiro-cli 已安装并登录
cd ~/repos/open-kiro
uv sync
cp .env.example .env   # 编辑配置

openkiro start         # 后台启动所有服务
openkiro status        # 查看状态
openkiro stop          # 停止
```

> 运行 `openkiro attach` 查看实时输出（`Ctrl+B D` 退出）。

或直接前台运行：

```bash
openkiro api           # 仅 API 网关（端口 8000）
openkiro dashboard     # 仅 Dashboard（端口 7860）
openkiro all           # 两者一起启动
```

### 使用 OpenAI SDK

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="your-proxy-api-key"  # .env 中的 PROXY_API_KEY，未设置则填 "not-needed"
)
response = client.chat.completions.create(
    model="claude-sonnet-4",
    messages=[{"role": "user", "content": "你好！"}],
)
print(response.choices[0].message.content)
```

### 使用 Anthropic SDK

```python
import anthropic

client = anthropic.Anthropic(
    base_url="http://localhost:8000",
    api_key="your-proxy-api-key"
)
message = client.messages.create(
    model="claude-sonnet-4",
    max_tokens=1024,
    messages=[{"role": "user", "content": "你好！"}],
)
print(message.content[0].text)
```

## API 端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/v1/chat/completions` | POST | OpenAI 兼容聊天（流式 + 非流式） |
| `/v1/models` | GET | 列出可用模型 |
| `/v1/messages` | POST | Anthropic Messages API（流式 + 非流式） |
| `/v1/messages/count_tokens` | POST | Token 计数估算 |
| `/v1/agent/chat` | POST | Strands Agent 聊天（SSE 流式） |
| `/v1/agent/tools` | GET | 列出已加载工具 |
| `/v1/agent/reload` | POST | 重新加载 MCP 工具 |
| `/health` | GET | 健康检查 |
| `/metrics` | GET | Prometheus 监控指标 |

## 配置

### 凭证来源（优先级从高到低）

| 来源 | 环境变量 | 说明 |
|------|---------|------|
| 1. 环境变量 | `REFRESH_TOKEN` | 直接传入 token，无需 kiro-cli（desktop auth） |
| 2. JSON 文件 | `KIRO_CREDS_FILE` | Kiro IDE 或 AWS SSO cache JSON 文件 |
| 3. SQLite（默认） | `KIRO_DB_PATH` | kiro-cli 数据库（`~/.local/share/kiro-cli/data.sqlite3`） |

### 环境变量（`.env`）

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `PROXY_API_KEY` | *(无)* | 保护网关的 API Key |
| `REFRESH_TOKEN` | *(无)* | 直接传入 refresh token（无需 kiro-cli） |
| `KIRO_CREDS_FILE` | *(无)* | JSON 凭证文件路径 |
| `KIRO_DB_PATH` | `~/.local/share/kiro-cli/data.sqlite3` | kiro-cli 数据库路径 |
| `PROFILE_ARN` | *(自动检测)* | AWS Profile ARN |
| `HOST` | `0.0.0.0` | 服务绑定地址 |
| `PORT` | `8000` | API 服务端口 |
| `LOG_LEVEL` | `info` | 日志级别 |

### 模型配置（`config.toml`）

通过 Dashboard 或直接编辑 `~/.config/openkiro/config.toml`：

| 配置项 | 说明 |
|--------|------|
| `default_model` | 默认模型名称 |
| `model_map` | 模型名称映射 |
| `assistant_identity` | `kiro`（默认）或 `claude` — 控制身份覆盖和响应清洗 |
| `context_limit` | 最大输入 token 数，超出时拒绝请求（默认：`190000`）|

## 截图

**Dashboard Chatbox** — AI 应用调用演示，支持模型选择和工具调用展示

<img src="docs/screenshots/kiro-webchat.png" width="780">

**MCP 配置** — 启用/禁用 MCP Server，无需重启即可 Reload Agent

<img src="docs/screenshots/setting-mcp.png" width="780">

**模型配置** — 配置 Assistant Identity、Context Limit 和模型映射

<img src="docs/screenshots/setting-model.png" width="780">

## 相关项目

- [kiro2chat](https://github.com/neosun100/kiro2chat) — 基于 ACP 协议的多平台聊天桥接（Telegram、飞书）
- [kiro-gateway](https://github.com/jwadow/kiro-gateway) — 另一个 Kiro API 代理网关
- [feishu-kirocli-bot](https://github.com/terrificdm/feishu-kirocli-bot) — 飞书 ↔ Kiro CLI 桥接（ACP 协议）

## 部署

参见 [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) 了解 systemd、nginx 和监控配置。

## 更新日志

参见 [CHANGELOG.md](CHANGELOG.md)

## 许可证

MIT
