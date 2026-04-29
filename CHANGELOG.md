# Changelog

### v1.0.1
- **默认配置自动生成** — 首次启动时若 `~/.config/openkiro/config.toml` 不存在，基于内置默认值自动创建，并在日志中提示

### v1.0.0
- **Open Kiro** — 从 kiro2chat 分叉，定位为 Kiro API Gateway
- **双协议 API** — OpenAI `/v1/chat/completions` + Anthropic `/v1/messages`
- **API Key 认证** — `PROXY_API_KEY` 保护网关（支持 Bearer 和 x-api-key）
- **多认证源** — 环境变量 `REFRESH_TOKEN`、JSON 凭证文件、kiro-cli SQLite（自动检测）
- **模型名归一化** — `claude-sonnet-4-5` / `claude-sonnet-4.5` / 带版本号均可识别
- **请求日志分级** — `DEBUG_MODE=off|errors|all`，保存完整请求/响应到文件
- **NiceGUI Dashboard** — 替代 Gradio，挂载在 API 同端口 `/dashboard`
- **统一单端口** — API + Dashboard 共享同一个 uvicorn 进程
- **简化 CLI** — `openkiro start/stop/restart/status/attach/run`
- **Strands Agent** — 内置 + MCP 工具，通过 OpenAI 兼容 API 自回环
- **三层提示词防御** — anti-prompt 注入 + assistant 确认 + 响应清洗
- **Prometheus 监控** — 请求计数、延迟、token 统计、错误、重试
- 30 个测试
