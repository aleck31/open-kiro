"""Configuration management."""

import os
from pathlib import Path
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


def _load_toml_defaults() -> dict:
    """Load defaults from config.toml (if exists)."""
    try:
        from .config_manager import load_config_file
        return load_config_file()
    except Exception:
        return {}


_file_cfg = _load_toml_defaults()


def _get(key: str, env_key: str | None = None) -> str | None:
    """Get config value: env var > toml file."""
    env = env_key or key.upper()
    val = os.getenv(env)
    if val is not None:
        return val
    val = _file_cfg.get(key)
    if val is not None:
        return str(val)
    return None


@dataclass
class Config:
    port: int = int(_get("port", "PORT") or "8000")
    host: str = _get("host", "HOST") or "0.0.0.0"
    api_key: str | None = os.getenv("PROXY_API_KEY") or os.getenv("API_KEY")
    log_level: str = _get("log_level", "LOG_LEVEL") or "info"

    # Debug logging: off (default), errors (4xx/5xx only), all
    debug_mode: str = os.getenv("DEBUG_MODE", "off")

    # kiro-cli SQLite database path
    kiro_db_path: str = str(Path(
        _get("kiro_db_path", "KIRO_DB_PATH")
        or str(Path.home() / ".local/share/kiro-cli/data.sqlite3")
    ).expanduser())

    # JSON credentials file (Kiro IDE / AWS SSO cache)
    kiro_creds_file: str | None = os.getenv("KIRO_CREDS_FILE")

    # Direct token via env (no kiro-cli needed)
    refresh_token: str | None = os.getenv("REFRESH_TOKEN")

    # Data directory (logs, output, etc.)
    data_dir: Path = Path(
        _get("data_dir", "OPENKIRO_DATA_DIR")
        or str(Path.home() / ".local/share/openkiro")
    ).expanduser()

    # AWS endpoints
    idc_refresh_url: str = (
        _get("idc_refresh_url", "IDC_REFRESH_URL")
        or "https://oidc.us-east-1.amazonaws.com/token"
    )
    kiro_api_endpoint: str = (
        _get("kiro_api_endpoint", "KIRO_API_ENDPOINT")
        or "https://codewhisperer.us-east-1.amazonaws.com/generateAssistantResponse"
    )

    # Kiro profile ARN (read from kiro-cli state)
    profile_arn: str = os.getenv("PROFILE_ARN", "")

    # Model mapping: OpenAI model name -> Kiro model ID
    # config.toml > hardcoded defaults
    model_map: dict[str, str] = field(default_factory=lambda: _file_cfg.get("model_map") or {
        # Opus 4.6
        "claude-opus-4-6 (Krio)": "claude-opus-4.6",
        # Sonnet 4.6
        "claude-sonnet-4-6 (Krio)": "claude-sonnet-4.6",
        # Opus 4.5
        "claude-opus-4-5 (Krio)": "claude-opus-4.5",
        # Sonnet 4.5
        "claude-sonnet-4-5 (Krio)": "CLAUDE_SONNET_4_5_20250929_V1_0",
        # Haiku 4.5
        "claude-haiku-4-5 (Krio)": "claude-haiku-4.5",
        # Sonnet 4
        "claude-sonnet-4 (Krio)": "CLAUDE_SONNET_4_20250514_V1_0"
    })

    # Default model when client doesn't specify
    default_model: str = _get("default_model", "DEFAULT_MODEL") or "claude-sonnet-4-6 (Krio)"

    # Assistant identity presented to users: "kiro" (default) or "claude"
    assistant_identity: str = _file_cfg.get("assistant_identity") or "kiro"

    # Context size limit (tokens) — requests exceeding this are rejected before sending
    context_limit: int = int(_file_cfg.get("context_limit") or 190_000)

    def resolve_model(self, name: str) -> str | None:
        """Resolve a model name to a model_map key, with normalization.

        Tries exact match first, then normalizes both input and keys
        (lowercase, strip version dates, replace separators) for fuzzy match.
        """
        if name in self.model_map:
            return name

        def _norm(s: str) -> str:
            import re
            s = s.lower().split("(")[0].strip()       # drop "(Krio)" suffix
            s = re.sub(r"[-_\s.]+", "", s)             # remove all separators
            s = re.sub(r"\d{8,}", "", s)               # drop date stamps like 20250929
            s = re.sub(r"v\d+$", "", s)                # drop trailing v1, v2
            return s

        norm_input = _norm(name)
        for key in self.model_map:
            if _norm(key) == norm_input:
                return key
        return None

config = Config()


def bootstrap_config_file() -> bool:
    """Create ~/.config/openkiro/config.toml from defaults on first run.

    Returns True if a new file was created, False if it already existed.
    Call from app startup (after logging is configured) so the user sees the notice.
    """
    from .config_manager import CONFIG_FILE, save_config_file
    if CONFIG_FILE.exists():
        return False
    save_config_file({
        "default_model": config.default_model,
        "model_map": config.model_map,
        "assistant_identity": config.assistant_identity,
        "context_limit": config.context_limit,
    })
    return True
