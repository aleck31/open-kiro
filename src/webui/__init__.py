"""Open Kiro Dashboard — NiceGUI-based config & monitoring UI."""

import json
import platform
from datetime import datetime, timezone, timedelta

import httpx
from nicegui import ui

from ..config import config
from ..config_manager import load_config_file, save_config_file, load_mcp_config
from ..agent import get_enabled_server_names, set_enabled_mcp_servers
from ..stats import stats

API_BASE = f"http://localhost:{config.port}"
TZ_CST = timezone(timedelta(hours=8))


def _build_settings():
    """Settings page — model config and MCP config."""
    cfg = load_config_file()

    with ui.tabs().classes("w-full") as tabs:
        mcp_tab = ui.tab("MCP Config")
        model_tab = ui.tab("模型配置")

    with ui.tab_panels(tabs, value=mcp_tab).classes("w-full"):
        # --- MCP Tab ---
        with ui.tab_panel(mcp_tab):
            ui.label("Agent MCP Servers").classes("text-lg font-bold")
            ui.label("Kiro MCP 全局配置 (~/.kiro/settings/mcp.json)").classes("text-sm text-gray-500")

            all_names = list(load_mcp_config().get("mcpServers", {}).keys())
            from ..agent import MCP_CONFIG_PATH
            if MCP_CONFIG_PATH.exists():
                try:
                    own = json.loads(MCP_CONFIG_PATH.read_text())
                    all_names.extend(own.get("mcpServers", {}).keys())
                except Exception:
                    pass
            all_names = list(dict.fromkeys(all_names))
            enabled = get_enabled_server_names()

            checkboxes = {}
            with ui.column().classes("gap-1 my-2"):
                for name in all_names:
                    cb = ui.checkbox(name, value=name in enabled)
                    checkboxes[name] = cb

            async def save_mcp():
                selected = [n for n, cb in checkboxes.items() if cb.value]
                set_enabled_mcp_servers(selected)
                try:
                    resp = httpx.post(f"{API_BASE}/v1/agent/reload", timeout=30)
                    data = resp.json()
                    n = data.get("tool_count", 0)
                    ui.notify(f"已启用 {len(selected)}/{len(all_names)} 个 MCP server，共 {n} tools", type="positive")
                except Exception as e:
                    ui.notify(f"已保存，但 reload 失败: {e}", type="warning")

            ui.button("💾 保存并 Reload", on_click=save_mcp).props("color=primary")

        # --- Model Tab ---
        with ui.tab_panel(model_tab):
            ui.label("模型配置").classes("text-lg font-bold")
            ui.label("修改后保存，重启服务生效。").classes("text-sm text-gray-500 mb-2")

            identity = ui.select(
                {"kiro": "Kiro", "claude": "Claude"},
                value=cfg.get("assistant_identity", config.assistant_identity),
                label="Assistant Identity",
            ).classes("w-64")

            ctx_limit = ui.number(
                label="Context Limit (tokens)",
                value=cfg.get("context_limit", config.context_limit),
                format="%.0f",
            ).classes("w-64")

            default_model = ui.input(
                label="默认模型",
                value=cfg.get("default_model", config.default_model),
            ).classes("w-full")

            ui.label("Model MAP (JSON)").classes("text-sm font-bold mt-2")
            model_map_editor = ui.textarea(
                value=json.dumps(cfg.get("model_map", dict(config.model_map)), indent=2, ensure_ascii=False),
            ).classes("w-full font-mono").props("rows=12")

            def save_model_config():
                try:
                    mm = json.loads(model_map_editor.value) if model_map_editor.value.strip() else {}
                except json.JSONDecodeError as e:
                    ui.notify(f"JSON 格式错误: {e}", type="negative")
                    return
                data = load_config_file()
                data["assistant_identity"] = identity.value
                data["context_limit"] = int(ctx_limit.value)
                data["default_model"] = default_model.value
                data["model_map"] = mm
                try:
                    save_config_file(data)
                    ui.notify("配置已保存！重启服务后生效。", type="positive")
                except Exception as e:
                    ui.notify(f"保存失败: {e}", type="negative")

            ui.button("💾 保存配置", on_click=save_model_config).props("color=primary")


def _build_monitor():
    """Monitor page — stats, system info, logs."""

    def get_data():
        s = stats.get_summary()
        h, rem = divmod(int(s["uptime_seconds"]), 3600)
        m, sec = divmod(rem, 60)

        try:
            resp = httpx.get(f"{API_BASE}/health", timeout=3)
            api_ok = resp.status_code == 200
            data = resp.json() if api_ok else {}
            token_ok = data.get("checks", {}).get("token", {}).get("status") == "ok"
        except Exception:
            api_ok = token_ok = False

        return {
            "uptime": f"{h}h {m}m {sec}s",
            "python": platform.python_version(),
            "api": "🟢 运行中" if api_ok else "🔴 异常",
            "token": "🟢 有效" if token_ok else "🔴 异常",
            "total": s["total_requests"],
            "success": s["total_success"],
            "errors": s["total_errors"],
            "latency": f"{s['avg_latency_ms']:.0f} ms",
        }

    def get_logs():
        records = stats.get_recent(10)
        rows = []
        for r in reversed(records):
            ts = datetime.fromtimestamp(r.timestamp, tz=TZ_CST).strftime("%H:%M:%S")
            icon = "✅" if r.status == "ok" else "❌"
            rows.append({"time": ts, "model": r.model, "latency": f"{r.latency_ms:.0f}ms", "status": icon})
        return rows

    # Layout
    with ui.row().classes("w-full gap-4"):
        with ui.card().classes("flex-1"):
            ui.label("🖥️ 系统信息").classes("font-bold")
            sys_rows = ui.column()

        with ui.card().classes("flex-1"):
            ui.label("🔑 服务状态").classes("font-bold")
            svc_rows = ui.column()

        with ui.card().classes("flex-1"):
            ui.label("📊 请求统计").classes("font-bold")
            stat_rows = ui.column()

    with ui.card().classes("w-full mt-4"):
        ui.label("📋 最近请求").classes("font-bold")
        log_table = ui.table(
            columns=[
                {"name": "time", "label": "时间", "field": "time"},
                {"name": "model", "label": "模型", "field": "model"},
                {"name": "latency", "label": "延迟", "field": "latency"},
                {"name": "status", "label": "状态", "field": "status"},
            ],
            rows=[],
        ).classes("w-full")

    def refresh():
        d = get_data()
        sys_rows.clear()
        with sys_rows:
            ui.label(f"运行时间: {d['uptime']}")
            ui.label(f"Python: {d['python']}")
            ui.label(f"平台: {platform.platform()}")
        svc_rows.clear()
        with svc_rows:
            ui.label(f"API 服务: {d['api']}")
            ui.label(f"IdC Token: {d['token']}")
        stat_rows.clear()
        with stat_rows:
            ui.label(f"总请求: {d['total']}")
            ui.label(f"成功: {d['success']}  错误: {d['errors']}")
            ui.label(f"平均延迟: {d['latency']}")
        log_table.rows = get_logs()
        log_table.update()

    refresh()
    ui.timer(30.0, refresh)


def create_dashboard():
    """Create the NiceGUI dashboard."""

    @ui.page("/")
    def index():
        with ui.header().classes("bg-blue-800 text-white items-center"):
            ui.label("Open Kiro Dashboard").classes("text-lg font-bold")
            with ui.row().classes("ml-auto gap-2"):
                ui.link("⚙️ Settings", "/settings").classes("text-white")
                ui.link("📊 Monitor", "/monitor").classes("text-white")
        with ui.column().classes("w-full max-w-4xl mx-auto p-4"):
            ui.label("Welcome to Open Kiro Dashboard").classes("text-2xl")
            ui.label("Use the navigation above to manage your gateway.").classes("text-gray-500")
            with ui.row().classes("gap-4 mt-4"):
                ui.link("⚙️ Settings", "/settings").classes("text-lg")
                ui.link("📊 Monitor", "/monitor").classes("text-lg")

    @ui.page("/settings")
    def settings_page():
        with ui.header().classes("bg-blue-800 text-white items-center"):
            ui.label("Open Kiro Dashboard").classes("text-lg font-bold")
            with ui.row().classes("ml-auto gap-2"):
                ui.link("🏠 Home", "/").classes("text-white")
                ui.link("📊 Monitor", "/monitor").classes("text-white")
        with ui.column().classes("w-full max-w-4xl mx-auto p-4"):
            ui.label("⚙️ 系统配置").classes("text-2xl mb-4")
            _build_settings()

    @ui.page("/monitor")
    def monitor_page():
        with ui.header().classes("bg-blue-800 text-white items-center"):
            ui.label("Open Kiro Dashboard").classes("text-lg font-bold")
            with ui.row().classes("ml-auto gap-2"):
                ui.link("🏠 Home", "/").classes("text-white")
                ui.link("⚙️ Settings", "/settings").classes("text-white")
        with ui.column().classes("w-full max-w-4xl mx-auto p-4"):
            ui.label("📊 监控面板").classes("text-2xl mb-4")
            _build_monitor()


def run_dashboard():
    """Run the dashboard standalone."""
    create_dashboard()
    ui.run(port=7860, title="Open Kiro Dashboard", favicon="docs/favicon.png", show=False)
