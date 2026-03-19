# Open Kiro

Open Kiro API Gateway — turns Kiro's closed API into standard OpenAI + Anthropic compatible endpoints.

**[English](README.md)** | **[中文](README_CN.md)**

> ⚠️ **Note:** The Kiro backend injects an IDE system prompt with tool definitions (readFile, fsWrite, webSearch, etc.) that only work inside the Kiro IDE. Open Kiro implements a three-layer defense (anti-prompt injection + assistant confirmation + response sanitization) to counteract this.

## Features

- 🔄 **Dual Protocol API** — OpenAI `/v1/chat/completions` + Anthropic `/v1/messages`
- 🔐 **API Key Authentication** — Protect your gateway with `PROXY_API_KEY` (supports `Authorization: Bearer` and `x-api-key`)
- 🔑 **Multi-Source Auth** — Environment variable, JSON credentials file, or kiro-cli SQLite (auto-detect)
- 🧹 **Prompt Sanitization** — Three-layer defense against Kiro IDE prompt injection
- 🛠️ **Strands Agent** — Built-in + MCP tools, loopback through the OpenAI-compatible API
- 🌐 **Dashboard** — Gradio multi-page interface (chatbox demo, monitoring, settings)
- 📊 **Token Estimation** — CJK-aware token counting (tiktoken + fallback)
- 📈 **Prometheus Metrics** — Request counts, latency, tokens, errors, retries

## Quick Start

```bash
# Prerequisites: kiro-cli installed and logged in
cd ~/repos/open-kiro
uv sync
cp .env.example .env   # edit with your config

openkiro start         # start all services in background
openkiro status        # check status
openkiro stop          # stop
```

> Run `openkiro attach` to view live output (detach with `Ctrl+B D`).

Or run directly in foreground:

```bash
openkiro api           # API Gateway only (port 8000)
openkiro dashboard     # Dashboard only (port 7860)
openkiro all           # both together
```

### Usage with OpenAI SDK

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="your-proxy-api-key"  # PROXY_API_KEY from .env, or "not-needed" if unset
)
response = client.chat.completions.create(
    model="claude-sonnet-4",
    messages=[{"role": "user", "content": "Hello!"}],
)
print(response.choices[0].message.content)
```

### Usage with Anthropic SDK

```python
import anthropic

client = anthropic.Anthropic(
    base_url="http://localhost:8000",
    api_key="your-proxy-api-key"
)
message = client.messages.create(
    model="claude-sonnet-4",
    max_tokens=1024,
    messages=[{"role": "user", "content": "Hello!"}],
)
print(message.content[0].text)
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v1/chat/completions` | POST | OpenAI-compatible chat (stream + non-stream) |
| `/v1/models` | GET | List available models |
| `/v1/messages` | POST | Anthropic Messages API (stream + non-stream) |
| `/v1/messages/count_tokens` | POST | Token count estimation |
| `/v1/agent/chat` | POST | Strands Agent chat (SSE stream) |
| `/v1/agent/tools` | GET | List loaded tools |
| `/v1/agent/reload` | POST | Reload MCP tools |
| `/health` | GET | Health check |
| `/metrics` | GET | Prometheus metrics |

## Configuration

### Credential Sources (priority order)

| Source | Env Variable | Description |
|--------|-------------|-------------|
| 1. Environment | `REFRESH_TOKEN` | Direct token, no kiro-cli needed (desktop auth) |
| 2. JSON file | `KIRO_CREDS_FILE` | Kiro IDE or AWS SSO cache JSON file |
| 3. SQLite (default) | `KIRO_DB_PATH` | kiro-cli database (`~/.local/share/kiro-cli/data.sqlite3`) |

### Environment Variables (`.env`)

| Variable | Default | Description |
|----------|---------|-------------|
| `PROXY_API_KEY` | *(none)* | API key to protect your gateway |
| `REFRESH_TOKEN` | *(none)* | Direct refresh token (no kiro-cli needed) |
| `KIRO_CREDS_FILE` | *(none)* | Path to JSON credentials file |
| `KIRO_DB_PATH` | `~/.local/share/kiro-cli/data.sqlite3` | kiro-cli database path |
| `PROFILE_ARN` | *(auto-detect)* | AWS profile ARN |
| `HOST` | `0.0.0.0` | Server bind address |
| `PORT` | `8000` | API server port |
| `LOG_LEVEL` | `info` | Log level |

### Model Config (`config.toml`)

Editable via Dashboard or directly at `~/.config/openkiro/config.toml`:

| Key | Description |
|-----|-------------|
| `default_model` | Default model name |
| `model_map` | Model name mapping |
| `assistant_identity` | `kiro` (default) or `claude` — controls identity override and response sanitization |
| `context_limit` | Max input tokens before rejecting request (default: `190000`) |

## Screenshots

**Dashboard Chatbox** — Demo AI application with model selector and tool call display

<img src="docs/screenshots/kiro-webchat.png" width="780">

**MCP Config** — Enable/disable MCP servers and reload agent without restart

<img src="docs/screenshots/setting-mcp.png" width="780">

**Model Config** — Configure assistant identity, context limit, and model mapping

<img src="docs/screenshots/setting-model.png" width="780">

## Related Projects

- [kiro2chat](https://github.com/neosun100/kiro2chat) — Multi-platform chat bridge (Telegram, Lark) based on ACP protocol
- [kiro-gateway](https://github.com/jwadow/kiro-gateway) — Another Kiro API proxy gateway
- [feishu-kirocli-bot](https://github.com/terrificdm/feishu-kirocli-bot) — Lark ↔ Kiro CLI bridge via ACP

## Deployment

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for systemd, nginx, and monitoring setup.

## Changelog

See [CHANGELOG.md](CHANGELOG.md)

## License

MIT
