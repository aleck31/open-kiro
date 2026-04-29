"""Open Kiro - Main application entry point."""

import logging
import os
import sys
from contextlib import asynccontextmanager

# Ensure non-interactive tool execution (must be set before any imports that read them)
os.environ.setdefault("AWS_PAGER", "")
os.environ.setdefault("STRANDS_NON_INTERACTIVE", "true")

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .config import config
from .core import TokenManager
from .core.client import KiroClient
from .core.health import check_health
from .api.routes import router, init_services
from .api.anthropic_routes import router as anthropic_router, init_anthropic_routes
from .api.agent_routes import router as agent_router, init_agent_routes

# Configure logging
from logging.handlers import RotatingFileHandler
from .log_context import UserTagFilter

_log_fmt = "%(asctime)s [%(levelname)s] %(name)s%(user_tag)s: %(message)s"
_user_filter = UserTagFilter()

# Console handler — follows LOG_LEVEL
_console = logging.StreamHandler()
_console.setLevel(getattr(logging, config.log_level.upper(), logging.INFO))
_console.setFormatter(logging.Formatter(_log_fmt))
_console.addFilter(_user_filter)

# File handler — always DEBUG, 20MB × 10 files
_log_dir = config.data_dir / "logs"
_log_dir.mkdir(parents=True, exist_ok=True)
_file = RotatingFileHandler(
    _log_dir / "openkiro.log", maxBytes=20 * 1024 * 1024, backupCount=10, encoding="utf-8",
)
_file.setLevel(logging.DEBUG)
_file.setFormatter(logging.Formatter(_log_fmt))
_file.addFilter(_user_filter)

logging.basicConfig(level=logging.DEBUG, handlers=[_console, _file])
# Suppress overly verbose third-party debug logs
logging.getLogger("openai._base_client").setLevel(logging.INFO)     # drops per-request options dump
logging.getLogger("strands.models.openai").setLevel(logging.INFO)   # drops "formatted request" dump
logging.getLogger("strands.tools.registry").setLevel(logging.WARNING)  # drops per-tool "loaded tool config" x30
logging.getLogger("mcp.client.streamable_http").setLevel(logging.WARNING)  # suppress SSE reconnect spam
logging.getLogger("httpx").setLevel(logging.WARNING)                # suppress MCP HTTP request logs
logging.getLogger("httpcore").setLevel(logging.INFO)                # drops GeneratorExit false-failure noise
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: init and cleanup."""
    from .config import bootstrap_config_file
    from .config_manager import CONFIG_FILE
    if bootstrap_config_file():
        logger.info("📝 Created default config at %s", CONFIG_FILE)

    tm = TokenManager()
    kiro = KiroClient()
    init_services(tm, kiro)
    init_anthropic_routes(tm, kiro)
    global _health_tm, _health_cw
    _health_tm, _health_cw = tm, kiro
    from .core.health import set_token_manager
    set_token_manager(tm)

    try:
        await tm.get_access_token()
        logger.info(f"✅ Token valid, profile: {tm.profile_arn}")
    except Exception as e:
        logger.error(f"❌ Token validation failed: {e}")
        logger.error("Make sure kiro-cli is logged in: kiro-cli login")

    # Initialize Strands Agent
    mcp_clients = []
    try:
        from .agent import create_agent, get_enabled_servers
        servers = get_enabled_servers()
        agent, mcp_clients = create_agent(servers=servers)
        init_agent_routes(agent, mcp_clients, servers)
        logger.info("✅ Strands Agent initialized")
    except Exception as e:
        logger.warning(f"⚠️ Agent init skipped: {e}")

    yield

    # Cleanup MCP clients
    for client in mcp_clients:
        try:
            client.stop(None, None, None)
        except Exception:
            pass
    await tm.close()
    await kiro.close()


app = FastAPI(
    title="Open Kiro",
    description="Open Kiro - OpenAI-compatible API Gateway powered by Kiro",
    version=__version__,
    lifespan=lifespan,
)

app.include_router(router)
app.include_router(anthropic_router)
app.include_router(agent_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Key authentication middleware
_PUBLIC_PATHS = {"/", "/health", "/metrics"}

if config.api_key:
    from starlette.middleware.base import BaseHTTPMiddleware
    from fastapi.responses import JSONResponse

    class AuthMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request, call_next):
            if request.url.path in _PUBLIC_PATHS:
                return await call_next(request)
            # Accept: Authorization: Bearer <key> OR x-api-key: <key>
            auth = request.headers.get("authorization", "")
            key = auth.removeprefix("Bearer ").strip() if auth.startswith("Bearer ") else ""
            if not key:
                key = request.headers.get("x-api-key", "")
            if key != config.api_key:
                return JSONResponse(status_code=401, content={"error": "Invalid API key"})
            return await call_next(request)

    app.add_middleware(AuthMiddleware)
    logger.info("🔐 API key authentication enabled")

# Store references for health check
_health_tm: TokenManager | None = None
_health_cw: KiroClient | None = None


@app.get("/")
async def root():
    return {
        "name": "Open Kiro",
        "version": __version__,
        "status": "running",
        "endpoints": {
            "models": "/v1/models",
            "chat": "/v1/chat/completions",
            "messages": "/v1/messages",
            "agent_chat": "/v1/agent/chat",
            "agent_tools": "/v1/agent/tools",
            "health": "/health",
            "metrics": "/metrics",
        },
    }


@app.get("/health")
async def health():
    if _health_tm and _health_cw:
        return await check_health(_health_tm, _health_cw)
    return {"status": "starting", "checks": {}}


@app.get("/metrics")
async def metrics():
    from .metrics import get_metrics, get_content_type
    from fastapi.responses import Response
    return Response(content=get_metrics(), media_type=get_content_type())


def run_server():
    """Run API + Dashboard on a single server."""
    from .webui import create_dashboard
    create_dashboard()
    from nicegui import ui
    ui.run_with(app, mount_path="/dashboard")
    logger.info("🌐 Dashboard available at http://localhost:%d/dashboard", config.port)
    uvicorn.run(
        app,
        host=config.host,
        port=config.port,
        log_level=config.log_level,
    )


USAGE = """\
Usage: openkiro <action>

Actions:
  start    Start in background (tmux)
  stop     Stop background service
  restart  Restart background service
  status   Show running status
  attach   Attach to tmux session (Ctrl+B D to detach)
  run      Run in foreground

Options:
  -h, --help  Show this help
"""

_TMUX_SESSION = "openkiro"
_TMUX_CMD = "uv run openkiro run"


def _tmux_running() -> bool:
    import subprocess
    r = subprocess.run(["tmux", "has-session", "-t", _TMUX_SESSION], capture_output=True)
    return r.returncode == 0


def _tmux_start():
    import subprocess
    from pathlib import Path
    cwd = str(Path(__file__).parent.parent)
    subprocess.run(["tmux", "new-session", "-d", "-s", _TMUX_SESSION, "-c", cwd, _TMUX_CMD], check=True)
    print(f"Started (tmux session: {_TMUX_SESSION})")
    print(f"  API:       http://localhost:{config.port}")
    print(f"  Dashboard: http://localhost:{config.port}/dashboard")
    print("  Attach:    openkiro attach")


def _tmux_stop():
    import subprocess
    subprocess.run(["tmux", "kill-session", "-t", _TMUX_SESSION], check=True)
    print(f"Stopped (tmux session: {_TMUX_SESSION})")


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help", "help"):
        print(USAGE)
        return

    cmd = args[0]

    if cmd == "run":
        run_server()
    elif cmd == "start":
        if _tmux_running():
            print(f"Already running (tmux session: {_TMUX_SESSION})")
            sys.exit(1)
        _tmux_start()
    elif cmd == "stop":
        if not _tmux_running():
            print("Not running")
            sys.exit(1)
        _tmux_stop()
    elif cmd == "restart":
        if _tmux_running():
            _tmux_stop()
            import time
            time.sleep(1)
        _tmux_start()
    elif cmd == "status":
        if not _tmux_running():
            print(f"{_TMUX_SESSION}: stopped")
        else:
            import subprocess
            pid = subprocess.run(
                ["tmux", "list-panes", "-t", _TMUX_SESSION, "-F", "#{pane_pid}"],
                capture_output=True, text=True
            ).stdout.strip()
            etime = ""
            if pid:
                r = subprocess.run(["ps", "-o", "etime=", "-p", pid], capture_output=True, text=True)
                etime = r.stdout.strip()
            lines = [f"{_TMUX_SESSION}: running"]
            if etime:
                lines.append(f"  uptime: {etime}")
            if pid:
                lines.append(f"  pid:    {pid}")
            lines.append(f"  api:    http://localhost:{config.port}")
            lines.append(f"  dashboard: http://localhost:{config.port}/dashboard")
            print("\n".join(lines))
    elif cmd == "attach":
        import os
        os.execvp("tmux", ["tmux", "attach", "-t", _TMUX_SESSION])
    else:
        print(f"Unknown command: {cmd}\n")
        print(USAGE)
        sys.exit(1)


if __name__ == "__main__":
    main()
