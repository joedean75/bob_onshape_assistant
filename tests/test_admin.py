"""Tests for onshape_mcp.admin CLI module."""

from __future__ import annotations

import argparse
import pytest
from unittest.mock import patch

from onshape_mcp import auth
from onshape_mcp import admin


@pytest.fixture(autouse=True)
def temp_auth_db(tmp_path, monkeypatch):
    """Use a temporary SQLite DB for each test."""
    db_path = tmp_path / "test_admin.db"
    monkeypatch.setenv("OSA_AUTH_DB", str(db_path))
    auth.DB_PATH = db_path
    auth.init_db()
    yield
    if db_path.exists():
        db_path.unlink()


class TestCmdGenerate:
    def test_generate_key(self, capsys):
        args = argparse.Namespace(email="test@example.com", tier="pro")
        result = admin.cmd_generate(args)
        assert result == 0
        captured = capsys.readouterr()
        assert "Generated API key" in captured.out
        assert "test@example.com" in captured.out
        assert "pro" in captured.out

    def test_generate_free_key(self, capsys):
        args = argparse.Namespace(email="free@example.com", tier="free")
        result = admin.cmd_generate(args)
        assert result == 0
        captured = capsys.readouterr()
        assert "free" in captured.out


class TestCmdRevoke:
    def test_revoke_key(self, capsys):
        key = auth.generate_api_key("revoke@example.com", tier="pro")
        obj = auth.get_key_by_hash(key)
        args = argparse.Namespace(key_id=obj.key_id)
        result = admin.cmd_revoke(args)
        assert result == 0
        captured = capsys.readouterr()
        assert "Revoked" in captured.out
        assert obj.key_id in captured.out


class TestCmdList:
    def test_list_empty(self, capsys):
        args = argparse.Namespace()
        result = admin.cmd_list(args)
        assert result == 0
        captured = capsys.readouterr()
        assert "No API keys found" in captured.out

    def test_list_with_keys(self, capsys):
        auth.generate_api_key("alice@example.com", tier="pro")
        auth.generate_api_key("bob@example.com", tier="free")
        args = argparse.Namespace()
        result = admin.cmd_list(args)
        assert result == 0
        captured = capsys.readouterr()
        assert "alice@example.com" in captured.out
        assert "bob@example.com" in captured.out
        assert "ACTIVE" in captured.out

    def test_list_shows_revoked(self, capsys):
        key = auth.generate_api_key("revoked@example.com", tier="pro")
        obj = auth.get_key_by_hash(key)
        auth.revoke_key(obj.key_id)
        args = argparse.Namespace()
        result = admin.cmd_list(args)
        assert result == 0
        captured = capsys.readouterr()
        assert "REVOKED" in captured.out


class TestCmdUsage:
    def test_usage_for_existing_key(self, capsys):
        key = auth.generate_api_key("usage@example.com", tier="pro")
        obj = auth.get_key_by_hash(key)
        args = argparse.Namespace(key_id=obj.key_id)
        result = admin.cmd_usage(args)
        assert result == 0
        captured = capsys.readouterr()
        assert "Usage for" in captured.out
        assert "0 / 10000" in captured.out

    def test_usage_for_missing_key(self, capsys):
        args = argparse.Namespace(key_id="nonexistent")
        result = admin.cmd_usage(args)
        assert result == 1
        captured = capsys.readouterr()
        assert "not found" in captured.out

    def test_usage_with_calls(self, capsys):
        key = auth.generate_api_key("usage2@example.com", tier="free")
        obj = auth.get_key_by_hash(key)
        auth.log_usage(obj.key_id, "test_tool")
        auth.log_usage(obj.key_id, "test_tool")
        args = argparse.Namespace(key_id=obj.key_id)
        result = admin.cmd_usage(args)
        assert result == 0
        captured = capsys.readouterr()
        assert "2 / 100" in captured.out
        assert "2.0%" in captured.out


class TestMain:
    def test_main_generate(self):
        with patch("sys.stdout"):
            result = admin.main(["generate", "cli@example.com", "--tier", "team"])
        assert result == 0

    def test_main_list(self):
        auth.generate_api_key("list@example.com", tier="pro")
        with patch("sys.stdout"):
            result = admin.main(["list"])
        assert result == 0

    def test_main_usage(self):
        key = auth.generate_api_key("main_usage@example.com", tier="free")
        obj = auth.get_key_by_hash(key)
        with patch("sys.stdout"):
            result = admin.main(["usage", obj.key_id])
        assert result == 0

    def test_main_revoke(self):
        key = auth.generate_api_key("main_revoke@example.com", tier="pro")
        obj = auth.get_key_by_hash(key)
        with patch("sys.stdout"), patch("sys.stderr"):
            result = admin.main(["revoke", obj.key_id])
        assert result == 0
