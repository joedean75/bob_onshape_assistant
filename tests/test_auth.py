"""Tests for onshape_mcp.auth module."""

from __future__ import annotations

import os
import pytest
from pathlib import Path

from onshape_mcp import auth


@pytest.fixture(autouse=True)
def temp_auth_db(tmp_path, monkeypatch):
    """Use a temporary SQLite DB for each test."""
    db_path = tmp_path / "test_auth.db"
    monkeypatch.setenv("OSA_AUTH_DB", str(db_path))
    auth.DB_PATH = db_path
    auth.init_db()
    yield
    # Clean up
    if db_path.exists():
        db_path.unlink()


class TestApiKeyLifecycle:
    def test_generate_and_lookup(self):
        key = auth.generate_api_key("alice@example.com", tier="pro")
        assert key.startswith("osa_")
        obj = auth.get_key_by_hash(key)
        assert obj is not None
        assert obj.tier == "pro"
        assert obj.owner_email == "alice@example.com"
        assert obj.revoked_at is None

    def test_invalid_key_returns_none(self):
        assert auth.get_key_by_hash("osa_notavalidkeyatall") is None

    def test_revoke_key(self):
        key = auth.generate_api_key("bob@example.com", tier="free")
        obj = auth.get_key_by_hash(key)
        auth.revoke_key(obj.key_id)
        obj2 = auth.get_key_by_hash(key)
        assert obj2.revoked_at is not None

    def test_update_tier(self):
        key = auth.generate_api_key("charlie@example.com", tier="free")
        obj = auth.get_key_by_hash(key)
        auth.update_key_tier(obj.key_id, "team")
        obj2 = auth.get_key_by_hash(key)
        assert obj2.tier == "team"


class TestRateLimiting:
    def test_free_tier_limit(self):
        key = auth.generate_api_key("free@example.com", tier="free")
        obj = auth.get_key_by_hash(key)
        # Should pass initially
        auth.check_rate_limit(obj)

        # Simulate usage up to the limit
        for _ in range(auth.TIER_LIMITS["free"] + 1):
            auth.log_usage(obj.key_id, "test_tool")

        with pytest.raises(auth.RateLimitExceeded):
            auth.check_rate_limit(obj)

    def test_pro_tier_high_limit(self):
        key = auth.generate_api_key("pro@example.com", tier="pro")
        obj = auth.get_key_by_hash(key)
        auth.check_rate_limit(obj)
        # Pro limit is 10k; logging a few shouldn't trigger it
        for _ in range(100):
            auth.log_usage(obj.key_id, "test_tool")
        auth.check_rate_limit(obj)

    def test_revoked_key_blocked(self):
        key = auth.generate_api_key("revoked@example.com", tier="pro")
        obj = auth.get_key_by_hash(key)
        auth.revoke_key(obj.key_id)
        with pytest.raises(PermissionError, match="revoked"):
            auth.check_rate_limit(auth.get_key_by_hash(key))


class TestUsageLogging:
    def test_log_usage_increments(self):
        key = auth.generate_api_key("usage@example.com", tier="pro")
        obj = auth.get_key_by_hash(key)
        assert auth.get_usage_today(obj.key_id) == 0
        auth.log_usage(obj.key_id, "get_feature_tree")
        assert auth.get_usage_today(obj.key_id) == 1
        auth.log_usage(obj.key_id, "create_extrude", success=False)
        # Failed calls are logged but NOT counted toward daily usage limit
        assert auth.get_usage_today(obj.key_id) == 1


class TestExtractApiKey:
    def test_extract_from_headers(self):
        scope = {
            "headers": [
                [b"x-api-key", b"osa_test123"],
                [b"content-type", b"application/json"],
            ]
        }
        assert auth.extract_api_key(scope) == "osa_test123"

    def test_missing_header(self):
        scope = {"headers": [[b"content-type", b"application/json"]]}
        assert auth.extract_api_key(scope) is None
