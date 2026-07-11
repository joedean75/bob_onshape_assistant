"""Macro recording and replay system for MCP tool calls.

Captures sequences of tool invocations, persists them as JSON macros,
and replays them on demand. A strong differentiator for workflow automation.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


# Tools that should never be recorded or replayed to avoid recursion/loops
_RECURSION_TOOL_NAMES = frozenset(
    {
        "start_recording",
        "stop_recording",
        "save_macro",
        "list_macros",
        "run_macro",
        "delete_macro",
        "get_audit_log",
        "clear_audit_log",
    }
)


class MacroRecorder:
    """Records, persists, and replays sequences of MCP tool calls."""

    def __init__(self, macros_dir: Optional[str] = None):
        """Initialize the macro recorder.

        Args:
            macros_dir: Directory for macro files. Defaults to ~/.onshape_mcp/macros
        """
        if macros_dir is None:
            macros_dir = os.path.join(os.path.expanduser("~"), ".onshape_mcp", "macros")
        self.macros_dir = Path(macros_dir)
        self.macros_dir.mkdir(parents=True, exist_ok=True)

        self._recording = False
        self._current_macro_name: Optional[str] = None
        self._current_macro_description: str = ""
        self._steps: List[Dict[str, Any]] = []

    def start_recording(self, name: str, description: str = "") -> None:
        """Start capturing tool calls.

        Args:
            name: Working name for the macro being recorded
            description: Optional description of what the macro does

        Raises:
            RuntimeError: If already recording
        """
        if self._recording:
            raise RuntimeError("Already recording a macro. Call stop_recording first.")
        self._recording = True
        self._current_macro_name = name
        self._current_macro_description = description
        self._steps = []

    def stop_recording(self) -> Dict[str, Any]:
        """Stop capturing tool calls and return the recorded steps.

        Returns:
            Dict with name, description, and steps
        """
        if not self._recording:
            raise RuntimeError("Not currently recording a macro.")
        self._recording = False
        return {
            "name": self._current_macro_name,
            "description": self._current_macro_description,
            "step_count": len(self._steps),
            "steps": list(self._steps),
        }

    def record_step(self, tool_name: str, arguments: Dict[str, Any]) -> None:
        """Record a single tool call if currently recording and not a recursion tool.

        Args:
            tool_name: Name of the MCP tool
            arguments: Arguments passed to the tool
        """
        if not self._recording:
            return
        if tool_name in _RECURSION_TOOL_NAMES:
            return
        self._steps.append({"tool_name": tool_name, "arguments": dict(arguments)})

    def is_recording(self) -> bool:
        """Return whether a macro is currently being recorded."""
        return self._recording

    def save_macro(
        self,
        name: str,
        steps: List[Dict[str, Any]],
        description: str = "",
    ) -> Path:
        """Persist a macro to disk.

        Args:
            name: Unique macro name (used as filename)
            steps: List of {tool_name, arguments} steps
            description: Optional description

        Returns:
            Path to the saved macro file
        """
        safe_name = self._sanitize_filename(name)
        file_path = self.macros_dir / f"{safe_name}.json"
        macro = {
            "name": name,
            "description": description,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "step_count": len(steps),
            "steps": steps,
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(macro, f, indent=2)
        return file_path

    def list_macros(self) -> List[Dict[str, Any]]:
        """List all saved macros with metadata.

        Returns:
            List of macro metadata dicts (name, description, created_at, step_count)
        """
        macros = []
        for file_path in sorted(self.macros_dir.glob("*.json")):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    macro = json.load(f)
                macros.append(
                    {
                        "name": macro.get("name", file_path.stem),
                        "description": macro.get("description", ""),
                        "created_at": macro.get("created_at", ""),
                        "step_count": macro.get("step_count", 0),
                    }
                )
            except (json.JSONDecodeError, OSError):
                continue
        return macros

    def get_macro(self, name: str) -> Optional[Dict[str, Any]]:
        """Load a macro by name.

        Args:
            name: Macro name

        Returns:
            Full macro dict or None if not found
        """
        safe_name = self._sanitize_filename(name)
        file_path = self.macros_dir / f"{safe_name}.json"
        if not file_path.exists():
            return None
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)  # type: ignore[no-any-return]
        except (json.JSONDecodeError, OSError):
            return None

    def delete_macro(self, name: str) -> bool:
        """Delete a macro by name.

        Args:
            name: Macro name

        Returns:
            True if deleted, False if not found
        """
        safe_name = self._sanitize_filename(name)
        file_path = self.macros_dir / f"{safe_name}.json"
        if not file_path.exists():
            return False
        file_path.unlink()
        return True

    @staticmethod
    def _sanitize_filename(name: str) -> str:
        """Sanitize a macro name for use as a filename."""
        return "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
