"""Unit tests for audit logging."""

import tempfile
import pytest

from onshape_mcp.audit import AuditLogger


class TestAuditLogger:
    """Test AuditLogger operations."""

    @pytest.fixture
    def audit_logger(self):
        """Provide an AuditLogger instance with a temp directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield AuditLogger(log_dir=tmpdir)

    def test_log_entry(self, audit_logger):
        """Test logging a single entry."""
        audit_logger.log("get_feature_tree", {"documentId": "doc1"}, True)
        entries = audit_logger.get_entries()
        assert len(entries) == 1
        assert entries[0]["tool_name"] == "get_feature_tree"
        assert entries[0]["arguments"]["documentId"] == "doc1"
        assert entries[0]["success"] is True

    def test_log_failure(self, audit_logger):
        """Test logging a failed call."""
        audit_logger.log("get_feature_tree", {"documentId": "doc1"}, False, "API error")
        entries = audit_logger.get_entries()
        assert len(entries) == 1
        assert entries[0]["success"] is False
        assert entries[0]["error"] == "API error"

    def test_sanitize_arguments(self, audit_logger):
        """Test that sensitive arguments are redacted."""
        audit_logger.log(
            "get_feature_tree",
            {"documentId": "doc1", "secretKey": "shh", "apiToken": "tok"},
            True,
        )
        entries = audit_logger.get_entries()
        assert entries[0]["arguments"]["secretKey"] == "***REDACTED***"
        assert entries[0]["arguments"]["apiToken"] == "***REDACTED***"
        assert entries[0]["arguments"]["documentId"] == "doc1"

    def test_get_entries_limit(self, audit_logger):
        """Test limit parameter."""
        for i in range(10):
            audit_logger.log("tool_a", {"i": i}, True)
        entries = audit_logger.get_entries(limit=3)
        assert len(entries) == 3

    def test_get_entries_filter_by_tool(self, audit_logger):
        """Test filtering by tool name."""
        audit_logger.log("tool_a", {"x": 1}, True)
        audit_logger.log("tool_b", {"x": 2}, True)
        audit_logger.log("tool_a", {"x": 3}, True)
        entries = audit_logger.get_entries(tool_name="tool_a")
        assert len(entries) == 2
        assert all(e["tool_name"] == "tool_a" for e in entries)

    def test_get_entries_filter_by_since(self, audit_logger):
        """Test filtering by timestamp."""
        import time
        audit_logger.log("old_tool", {}, True)
        time.sleep(0.01)
        cutoff = audit_logger.get_entries()[0]["timestamp"]
        time.sleep(0.01)
        audit_logger.log("new_tool", {}, True)
        entries = audit_logger.get_entries(since=cutoff)
        assert len(entries) == 1
        assert entries[0]["tool_name"] == "new_tool"

    def test_clear(self, audit_logger):
        """Test clearing the audit log."""
        audit_logger.log("tool_a", {}, True)
        assert len(audit_logger.get_entries()) == 1
        audit_logger.clear()
        assert len(audit_logger.get_entries()) == 0

    def test_empty_log(self, audit_logger):
        """Test querying an empty log."""
        entries = audit_logger.get_entries()
        assert entries == []

    def test_clear_when_no_file(self, audit_logger):
        """Test clearing when log file doesn't exist."""
        audit_logger.clear()
        assert not audit_logger.log_file.exists()

    def test_skips_corrupt_lines(self, audit_logger):
        """Test that corrupt/empty lines are skipped when reading."""
        audit_logger.log("tool_a", {"x": 1}, True)
        # Append a corrupt line and an empty line
        with open(audit_logger.log_file, "a", encoding="utf-8") as f:
            f.write("\n")
            f.write("not valid json\n")
            f.write("\n")
        audit_logger.log("tool_b", {"x": 2}, True)

        entries = audit_logger.get_entries()
        assert len(entries) == 2
        assert entries[0]["tool_name"] == "tool_b"
        assert entries[1]["tool_name"] == "tool_a"
