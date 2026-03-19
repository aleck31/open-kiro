"""Request debug logging — saves request/response details to files."""

import json
import logging
import time

from ..config import config

logger = logging.getLogger(__name__)

_debug_dir = config.data_dir / "debug_logs"


def _ensure_dir():
    _debug_dir.mkdir(parents=True, exist_ok=True)


def save_debug(
    *,
    request_body: dict | None = None,
    kiro_request: dict | None = None,
    response_raw: str | None = None,
    response_modified: str | None = None,
    error: dict | None = None,
    status_code: int = 200,
):
    """Save request/response debug info based on DEBUG_MODE setting."""
    mode = config.debug_mode
    if mode == "off":
        return
    if mode == "errors" and status_code < 400:
        return

    _ensure_dir()
    ts = str(int(time.time()))

    def _write(name: str, data):
        p = _debug_dir / f"{ts}_{name}"
        if isinstance(data, (dict, list)):
            p.with_suffix(".json").write_text(
                json.dumps(data, indent=2, ensure_ascii=False, default=str)
            )
        else:
            p.with_suffix(".txt").write_text(str(data))

    if request_body:
        _write("request_body", request_body)
    if kiro_request:
        _write("kiro_request", kiro_request)
    if response_raw:
        _write("response_raw", response_raw)
    if response_modified:
        _write("response_modified", response_modified)
    if error:
        _write("error", error)

    logger.debug("Debug log saved to %s (status=%d)", _debug_dir, status_code)
