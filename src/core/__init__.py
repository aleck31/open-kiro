"""Token manager - multi-source credential loading and IdC token refresh."""

import json
import sqlite3
import time
import logging
from dataclasses import dataclass
from pathlib import Path

import httpx

from ..config import config

logger = logging.getLogger(__name__)


@dataclass
class TokenData:
    access_token: str
    refresh_token: str
    expires_at: float  # unix timestamp
    client_id: str
    client_secret: str
    client_secret_expires_at: float
    profile_arn: str = ""
    # Auth type: "sso" (has client_id/secret) or "desktop" (no client_id/secret)
    auth_type: str = "sso"


def _parse_ts(s: str) -> float:
    from datetime import datetime, timezone
    s = s.rstrip("Z").split(".")[0]
    dt = datetime.strptime(s, "%Y-%m-%dT%H:%M:%S")
    return dt.replace(tzinfo=timezone.utc).timestamp()


def _load_from_env() -> TokenData | None:
    """Load from REFRESH_TOKEN env var."""
    rt = config.refresh_token
    if not rt:
        return None
    logger.info("Loading credentials from environment variables")
    return TokenData(
        access_token="",
        refresh_token=rt,
        expires_at=0,
        client_id="",
        client_secret="",
        client_secret_expires_at=time.time() + 86400 * 365,
        profile_arn=config.profile_arn,
        auth_type="desktop",
    )


def _load_from_json(path: str) -> TokenData | None:
    """Load from JSON credentials file (Kiro IDE or AWS SSO cache)."""
    p = Path(path).expanduser()
    if not p.exists():
        return None
    logger.info("Loading credentials from %s", p)
    data = json.loads(p.read_text())

    has_sso = "clientId" in data and "clientSecret" in data

    # Try to find companion file in same directory (Kiro IDE has two files)
    companion = {}
    if not has_sso:
        for f in p.parent.glob("*.json"):
            if f == p:
                continue
            try:
                c = json.loads(f.read_text())
                if "clientId" in c and "clientSecret" in c:
                    companion = c
                    break
            except Exception:
                continue

    client_id = data.get("clientId") or companion.get("clientId", "")
    client_secret = data.get("clientSecret") or companion.get("clientSecret", "")

    # Parse expiration
    expires_raw = data.get("expiresAt", data.get("expiresIn", ""))
    if isinstance(expires_raw, str) and "T" in expires_raw:
        expires_at = _parse_ts(expires_raw)
    elif isinstance(expires_raw, (int, float)):
        expires_at = time.time() + expires_raw
    else:
        expires_at = 0

    return TokenData(
        access_token=data.get("accessToken", ""),
        refresh_token=data.get("refreshToken", ""),
        expires_at=expires_at,
        client_id=client_id,
        client_secret=client_secret,
        client_secret_expires_at=time.time() + 86400 * 90,
        profile_arn=config.profile_arn or data.get("profileArn", ""),
        auth_type="sso" if client_id else "desktop",
    )


def _load_from_db(db_path: str) -> TokenData | None:
    """Load from kiro-cli SQLite database."""
    if not Path(db_path).exists():
        return None
    logger.info("Loading credentials from %s", db_path)
    conn = sqlite3.connect(db_path)
    try:
        # Try both key formats for compatibility
        for prefix in ("kirocli", "codewhisperer"):
            row = conn.execute(
                f"SELECT value FROM auth_kv WHERE key='{prefix}:odic:token'"
            ).fetchone()
            if row:
                break
        if not row:
            return None
        token_data = json.loads(row[0])

        reg_data = {}
        for prefix in ("kirocli", "codewhisperer"):
            row = conn.execute(
                f"SELECT value FROM auth_kv WHERE key='{prefix}:odic:device-registration'"
            ).fetchone()
            if row:
                reg_data = json.loads(row[0])
                break

        profile_arn = config.profile_arn
        if not profile_arn:
            row = conn.execute(
                "SELECT value FROM state WHERE key='api.codewhisperer.profile'"
            ).fetchone()
            if row:
                profile = json.loads(row[0])
                profile_arn = profile.get("arn", "")

        return TokenData(
            access_token=token_data["access_token"],
            refresh_token=token_data["refresh_token"],
            expires_at=_parse_ts(token_data["expires_at"]),
            client_id=reg_data.get("client_id", ""),
            client_secret=reg_data.get("client_secret", ""),
            client_secret_expires_at=_parse_ts(
                reg_data["client_secret_expires_at"]
            ) if "client_secret_expires_at" in reg_data else time.time() + 86400 * 90,
            profile_arn=profile_arn,
        )
    finally:
        conn.close()


class TokenManager:
    """Manages Kiro IdC tokens with automatic refresh.

    Credential sources (in priority order):
    1. REFRESH_TOKEN env var (desktop auth, no kiro-cli needed)
    2. KIRO_CREDS_FILE JSON file (Kiro IDE / AWS SSO cache)
    3. kiro-cli SQLite database (default)
    """

    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or config.kiro_db_path
        self._token: TokenData | None = None
        self._http = httpx.AsyncClient(timeout=15.0)

    def _load_token(self) -> TokenData:
        """Load token from first available source."""
        # 1. Environment variable
        token = _load_from_env()
        if token:
            return token

        # 2. JSON credentials file
        if config.kiro_creds_file:
            token = _load_from_json(config.kiro_creds_file)
            if token:
                return token

        # 3. kiro-cli SQLite database
        token = _load_from_db(self.db_path)
        if token:
            return token

        raise RuntimeError(
            "No credentials found. Set REFRESH_TOKEN, KIRO_CREDS_FILE, "
            "or install kiro-cli and run 'kiro-cli login'."
        )

    async def _refresh_sso(self, token: TokenData) -> str:
        """Refresh via AWS SSO OIDC (has client_id/secret)."""
        resp = await self._http.post(
            config.idc_refresh_url,
            json={
                "clientId": token.client_id,
                "clientSecret": token.client_secret,
                "grantType": "refresh_token",
                "refreshToken": token.refresh_token,
            },
            headers={
                "Content-Type": "application/json",
                "Host": "oidc.us-east-1.amazonaws.com",
                "x-amz-user-agent": "aws-sdk-js/3.738.0 ua/2.1 os/other lang/js md/browser#unknown_unknown api/sso-oidc#3.738.0 m/E KiroIDE",
            },
        )
        if resp.status_code != 200:
            raise RuntimeError(f"SSO token refresh failed: {resp.status_code} {resp.text[:200]}")
        data = resp.json()
        expires_in = data.get("expiresIn", 3600)
        token.access_token = data["accessToken"]
        token.expires_at = time.time() + expires_in
        return token.access_token

    async def _refresh_desktop(self, token: TokenData) -> str:
        """Refresh via Kiro desktop auth endpoint."""
        region = config.kiro_api_endpoint.split(".")[1] if "." in config.kiro_api_endpoint else "us-east-1"
        url = f"https://prod.{region}.auth.desktop.kiro.dev/refreshToken"
        resp = await self._http.post(
            url,
            json={"refreshToken": token.refresh_token},
            headers={"Content-Type": "application/json"},
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Desktop token refresh failed: {resp.status_code} {resp.text[:200]}")
        data = resp.json()
        token.access_token = data.get("accessToken", data.get("access_token", ""))
        token.refresh_token = data.get("refreshToken", data.get("refresh_token", token.refresh_token))
        expires_in = data.get("expiresIn", data.get("expires_in", 3600))
        token.expires_at = time.time() + expires_in
        return token.access_token

    async def _refresh_access_token(self, token: TokenData) -> str:
        """Refresh access token via appropriate endpoint."""
        logger.info("Refreshing access token (auth_type=%s)...", token.auth_type)
        if token.auth_type == "sso" and token.client_id:
            result = await self._refresh_sso(token)
        else:
            result = await self._refresh_desktop(token)
        logger.info("Token refreshed, expires in %ds", int(token.expires_at - time.time()))
        return result

    async def get_access_token(self) -> str:
        """Get a valid access token, refreshing if needed."""
        if self._token is None:
            self._token = self._load_token()

        # Check if client_secret expired (SSO only)
        if (self._token.auth_type == "sso" and self._token.client_id
                and time.time() > self._token.client_secret_expires_at):
            raise RuntimeError(
                "Device registration (client_secret) expired. "
                "Please run 'kiro-cli login' to re-authenticate."
            )

        # Refresh access token if expired or about to expire (5min buffer)
        if time.time() > self._token.expires_at - 300:
            await self._refresh_access_token(self._token)

        return self._token.access_token

    @property
    def profile_arn(self) -> str:
        if self._token is None:
            self._token = self._load_token()
        return self._token.profile_arn

    async def close(self):
        await self._http.aclose()
