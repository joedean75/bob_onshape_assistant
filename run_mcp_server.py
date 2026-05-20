#!/usr/bin/env python3
"""
Development runner for Onshape MCP Server.

This script runs the MCP server in a way that can be debugged in VSCode
and connected to from Claude Code without restarting Claude Code every time.
"""

import os
import sys
import asyncio
from pathlib import Path

project_root = Path(__file__).parent.resolve()

# Auto-detect and use virtual environment if it exists
venv_python = project_root / ".venv" / "bin" / "python"
venv_python_resolved = venv_python.resolve()
if venv_python.exists() and sys.executable != str(venv_python) and sys.executable != str(venv_python_resolved):
    # Use the symlink path (not resolved) so Python detects the venv correctly
    os.execl(str(venv_python), str(venv_python), *sys.argv)

# If we reach here, we should be running with the correct Python
# Add project root to Python path
sys.path.insert(0, str(project_root))

# Onshape API credentials MUST be set via environment variables.
# These are NOT optional — the server will fail gracefully if they're missing.
# export ONSHAPE_ACCESS_KEY="your_access_key"
# export ONSHAPE_SECRET_KEY="your_secret_key"

# Import and run the server
from onshape_mcp.server import main

if __name__ == "__main__":
    print("🚀 Starting Onshape MCP Server in development mode...", flush=True)
    print(f"📂 Working directory: {project_root}", flush=True)
    print(f"🔑 Using API credentials from environment", flush=True)
    print("🐛 Debug mode: Ready for VSCode debugger", flush=True)
    print("=" * 60, flush=True)

    main()
