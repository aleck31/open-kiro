"""Gradio Web UI for Open Kiro — assembles pages into multi-page app."""

import gradio as gr

from ..config import config as _config
from .chat import build_chat_page
from .monitor import build_monitor_page
from .settings import build_settings_page


def create_ui() -> gr.Blocks:
    with gr.Blocks(title="Open Kiro", fill_height=True) as demo:
        build_chat_page(demo)

    with demo.route("📊 监控面板", "/monitor"):
        build_monitor_page(demo)

    with demo.route("⚙️ 系统配置", "/settings"):
        build_settings_page()

    return demo


# Shared launch kwargs for all entry points
LAUNCH_KWARGS = {
    "server_name": "0.0.0.0",
    "server_port": 7860,
    "favicon_path": "docs/favicon.png",
    "footer_links": [],
    "allowed_paths": ["/tmp", str(_config.data_dir / "output")],
}


def main():
    demo = create_ui()
    demo.launch(**LAUNCH_KWARGS)


if __name__ == "__main__":
    main()
