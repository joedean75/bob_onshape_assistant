"""Audit logging for MCP tool calls.

Logs every tool invocation to a JSON Lines file for compliance,
troubleshooting, and usage analytics.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


class AuditLogger:
    """Simple file-based audit logger for MCP tool calls."""

    def __init__(self, log_dir: Optional[str] = None):
        """Initialize the audit logger.

        Args:
            log_dir: Directory for log files. Defaults to ~/.onshape_mcp/audit
        """
        if log_dir is None:
            log_dir = os.path.join(os.path.expanduser("~"), ".onshape_mcp", "audit")
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = self.log_dir / "audit.log"

    def log(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        success: bool,
        error: Optional[str] = None,
    ) -> None:
        """Log a single tool invocation.

        Args:
            tool_name: Name of the MCP tool that was called
            arguments: Arguments passed to the tool
            success: Whether the call succeeded
            error: Error message if the call failed
        """
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tool_name": tool_name,
            "arguments": self._sanitize_arguments(arguments),
            "success": success,
        }
        if error:
            entry["error"] = error

        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def get_entries(
        self,
        tool_name: Optional[str] = None,
        limit: int = 100,
        since: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Query recent audit log entries.

        Args:
            tool_name: Filter by tool name (optional)
            limit: Maximum number of entries to return
            since: ISO timestamp to filter entries after

        Returns:
            List of audit log entries, newest first
        """
        entries: list[dict[str, Any]] = []
        if not self.log_file.exists():
            return entries

        with open(self.log_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue

                if tool_name and entry.get("tool_name") != tool_name:
                    continue
                if since and entry.get("timestamp", "") <= since:
                    continue
                entries.append(entry)

        # Return newest first, limited to `limit`
        entries.reverse()
        return entries[:limit]

    def clear(self) -> None:
        """Clear all audit log entries."""
        if self.log_file.exists():
            self.log_file.unlink()

    def _sanitize_arguments(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Remove sensitive values from logged arguments.

        Strips API keys and secrets while preserving document/workspace IDs
        for troubleshooting.
        """
        sanitized = {}
        for key, value in arguments.items():
            lower_key = key.lower()
            if any(s in lower_key for s in ("secret", "password", "token", "key", "credential")):
                sanitized[key] = "***REDACTED***"
            else:
                sanitized[key] = value
        return sanitized
