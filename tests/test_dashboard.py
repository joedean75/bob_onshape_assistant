"""Tests for onshape_mcp.dashboard module."""

from __future__ import annotations

import pytest

from onshape_mcp import auth
from onshape_mcp import dashboard
from onshape_mcp import workspaces as ws


@pytest.fixture(autouse=True)
def temp_auth_db(tmp_path, monkeypatch):
    """Use a temporary SQLite DB for each test."""
    db_path = tmp_path / "test_dashboard.db"
    monkeypatch.setenv("OSA_AUTH_DB", str(db_path))
    auth.DB_PATH = db_path
    auth.init_db()
    yield
    if db_path.exists():
        db_path.unlink()


class TestRenderDashboard:
    def test_invalid_key(self):
        result = dashboard.render_dashboard("osa_invalid_key")
        assert "Invalid API Key" in result

    def test_valid_key_basic(self):
        key = auth.generate_api_key("user@example.com", tier="pro")
        result = dashboard.render_dashboard(key)
        assert "Usage Dashboard" in result
        assert "user@example.com" in result
        assert "PRO" in result
        assert "0" in result  # usage today
        assert "10000" in result  # pro limit

    def test_usage_progress_bar(self):
        key = auth.generate_api_key("heavy@example.com", tier="free")
        obj = auth.get_key_by_hash(key)
        # Log some usage
        for _ in range(50):
            auth.log_usage(obj.key_id, "test_tool")
        result = dashboard.render_dashboard(key)
        assert "50%" in result or "50" in result
        # Should have green/orange/red bar color
        assert "#22c55e" in result or "#f59e0b" in result or "#ef4444" in result

    def test_workspaces_displayed(self):
        key = auth.generate_api_key("team@example.com", tier="team")
        ws.create_workspace("Design Team", key, tier="team")
        result = dashboard.render_dashboard(key)
        assert "Design Team" in result
        assert "owner" in result.lower()

    def test_no_workspaces_message(self):
        key = auth.generate_api_key("solo@example.com", tier="pro")
        result = dashboard.render_dashboard(key)
        assert "No workspaces yet" in result

    def test_api_key_masked(self):
        key = auth.generate_api_key("mask@example.com", tier="pro")
        result = dashboard.render_dashboard(key)
        assert key[:12] in result
        assert key[-4:] in result
        # Should show ... in between
        assert "..." in result

    def test_subscription_links(self):
        key = auth.generate_api_key("sub@example.com", tier="pro")
        result = dashboard.render_dashboard(key)
        assert "Manage Subscription" in result
        assert "/v1/billing/portal" in result
        assert "Upgrade Plan" in result
