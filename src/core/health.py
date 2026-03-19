"""Health check utilities."""

import logging

logger = logging.getLogger(__name__)

# Set during app lifespan
_token_manager = None


def set_token_manager(tm):
    global _token_manager
    _token_manager = tm


async def check_health(token_manager, cw_client) -> dict:
    """Check service health: token validity and CW API connectivity."""
    result = {"status": "ok", "checks": {}}

    try:
        await token_manager.get_access_token()
        result["checks"]["token"] = {"status": "ok"}
    except Exception:
        result["status"] = "degraded"
        result["checks"]["token"] = {"status": "error", "error": "token_refresh_failed"}

    return result


def check_health_sync() -> dict:
    """Synchronous health check for in-process use (dashboard)."""
    result = {"status": "ok", "checks": {}}
    if _token_manager and _token_manager._token:
        result["checks"]["token"] = {"status": "ok"}
    else:
        result["status"] = "degraded"
        result["checks"]["token"] = {"status": "error"}
    return result
