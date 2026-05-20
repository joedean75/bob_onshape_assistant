"""API key authentication and usage metering for hosted MCP endpoints.

This module provides:
- API key generation and validation
- Tier-based rate limiting (free / pro / team / enterprise)
- Usage logging to SQLite
- FastAPI-style dependency injection for ASGI middleware

License: Commercial use of this module requires a valid subscription.
Self-hosted stdio mode is free under the project's open-source license.
"""

from __future__ import annotations

import os
import sqlite3
import secrets
import hashlib
import time
from dataclasses import dataclass
from typing import Optional
from pathlib import Path

from loguru import logger

# ─── Configuration ───────────────────────────────────────────────────────────

DB_PATH = Path(os.getenv("OSA_AUTH_DB", "/tmp/onshape_ai_agent_auth.db"))

TIER_LIMITS: dict[str, int] = {
    "free": 100,  # calls per day
    "pro": 10_000,  # calls per day
    "team": 50_000,  # calls per day
    "enterprise": 1_000_000_000,  # effectively unlimited
}

# ─── Data models ─────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class ApiKey:
    key_id: str
    tier: str
    owner_email: str
    stripe_customer_id: Optional[str]
    stripe_subscription_id: Optional[str]
    created_at: int
    revoked_at: Optional[int]


# ─── Database helpers ────────────────────────────────────────────────────────


def _get_db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create tables if they don't exist."""
    conn = _get_db()
    with conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS api_keys (
                key_id TEXT PRIMARY KEY,
                key_hash TEXT NOT NULL UNIQUE,
                tier TEXT NOT NULL DEFAULT 'free',
                owner_email TEXT NOT NULL,
                stripe_customer_id TEXT,
                stripe_subscription_id TEXT,
                created_at INTEGER NOT NULL,
                revoked_at INTEGER
            );

            CREATE TABLE IF NOT EXISTS usage_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key_id TEXT NOT NULL,
                tool_name TEXT NOT NULL,
                called_at INTEGER NOT NULL,
                success INTEGER NOT NULL DEFAULT 1
            );

            CREATE INDEX IF NOT EXISTS idx_usage_key_date
                ON usage_log(key_id, called_at);
            """
        )
    conn.close()
    logger.info(f"Auth DB initialized at {DB_PATH}")


# ─── Key management ──────────────────────────────────────────────────────────


def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def generate_api_key(email: str, tier: str = "free") -> str:
    """Generate a new API key and store its hash. Returns the plaintext key."""
    init_db()
    key_id = secrets.token_urlsafe(12)
    raw_key = f"osa_{secrets.token_urlsafe(32)}"
    key_hash = _hash_key(raw_key)
    now = int(time.time())

    conn = _get_db()
    with conn:
        conn.execute(
            """
            INSERT INTO api_keys (key_id, key_hash, tier, owner_email, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (key_id, key_hash, tier, email, now),
        )
    conn.close()
    logger.info(f"Generated API key {key_id} for {email} (tier={tier})")
    return raw_key


def get_key_by_hash(key: str) -> Optional[ApiKey]:
    """Look up an API key by its plaintext value."""
    init_db()
    key_hash = _hash_key(key)
    conn = _get_db()
    row = conn.execute("SELECT * FROM api_keys WHERE key_hash = ?", (key_hash,)).fetchone()
    conn.close()
    if row is None:
        return None
    return ApiKey(
        key_id=row["key_id"],
        tier=row["tier"],
        owner_email=row["owner_email"],
        stripe_customer_id=row["stripe_customer_id"],
        stripe_subscription_id=row["stripe_subscription_id"],
        created_at=row["created_at"],
        revoked_at=row["revoked_at"],
    )


def update_key_tier(key_id: str, tier: str) -> None:
    """Update the tier of an existing key (e.g. after Stripe webhook)."""
    conn = _get_db()
    with conn:
        conn.execute(
            "UPDATE api_keys SET tier = ? WHERE key_id = ?",
            (tier, key_id),
        )
    conn.close()
    logger.info(f"Updated key {key_id} to tier={tier}")


def revoke_key(key_id: str) -> None:
    """Revoke an API key."""
    now = int(time.time())
    conn = _get_db()
    with conn:
        conn.execute(
            "UPDATE api_keys SET revoked_at = ? WHERE key_id = ?",
            (now, key_id),
        )
    conn.close()
    logger.info(f"Revoked key {key_id}")


# ─── Usage metering ──────────────────────────────────────────────────────────


def get_usage_today(key_id: str) -> int:
    """Return the number of successful tool calls today for this key."""
    init_db()
    now = int(time.time())
    start_of_day = now - (now % 86_400)
    conn = _get_db()
    row = conn.execute(
        """
        SELECT COUNT(*) as cnt FROM usage_log
        WHERE key_id = ? AND called_at >= ? AND success = 1
        """,
        (key_id, start_of_day),
    ).fetchone()
    conn.close()
    return row["cnt"] if row else 0


def log_usage(key_id: str, tool_name: str, success: bool = True) -> None:
    """Record a tool call."""
    init_db()
    now = int(time.time())
    conn = _get_db()
    with conn:
        conn.execute(
            """
            INSERT INTO usage_log (key_id, tool_name, called_at, success)
            VALUES (?, ?, ?, ?)
            """,
            (key_id, tool_name, now, 1 if success else 0),
        )
    conn.close()


# ─── Rate-limit check ────────────────────────────────────────────────────────


class RateLimitExceeded(Exception):
    """Raised when an API key has exceeded its daily limit."""

    def __init__(self, tier: str, limit: int, used: int):
        self.tier = tier
        self.limit = limit
        self.used = used
        super().__init__(
            f"Rate limit exceeded for tier '{tier}': {used}/{limit} calls today. "
            f"Upgrade at https://onshape-ai-agent.com/pricing"
        )


def check_rate_limit(key: ApiKey) -> None:
    """Verify the key is valid and within its daily limit."""
    if key.revoked_at is not None:
        raise PermissionError("API key has been revoked.")

    limit = TIER_LIMITS.get(key.tier, TIER_LIMITS["free"])
    used = get_usage_today(key.key_id)
    if used >= limit:
        raise RateLimitExceeded(key.tier, limit, used)


# ─── ASGI middleware helpers ─────────────────────────────────────────────────


def extract_api_key(scope: dict) -> Optional[str]:
    """Parse X-API-Key from ASGI headers."""
    headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
    return headers.get("x-api-key")


async def send_json(send, status: int, body: dict):
    """Send a JSON response in ASGI."""
    import json

    payload = json.dumps(body).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [[b"content-type", b"application/json"]],
        }
    )
    await send(
        {
            "type": "http.response.body",
            "body": payload,
        }
    )
