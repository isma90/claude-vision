#!/usr/bin/env python3
"""Entry point invoked by Claude Code MCP runtime.

Re-execs inside the plugin's private venv (created by bootstrap) so that the
MCP server runs with its pinned dependencies regardless of the user's system Python.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _venv_python() -> Path | None:
    data_dir = os.environ.get("CLAUDE_VISION_DATA_DIR") or os.environ.get("CLAUDE_PLUGIN_DATA")
    if not data_dir:
        return None
    base = Path(data_dir) / "venv"
    if os.name == "nt":
        cand = base / "Scripts" / "python.exe"
    else:
        cand = base / "bin" / "python"
    return cand if cand.exists() else None


def main() -> None:
    if os.environ.get("CLAUDE_VISION_IN_VENV") == "1":
        plugin_root = os.environ.get("CLAUDE_VISION_PLUGIN_ROOT") or str(Path(__file__).resolve().parent.parent)
        sys.path.insert(0, plugin_root)
        from server.mcp_server import run
        run()
        return

    venv_py = _venv_python()
    if venv_py is None:
        sys.stderr.write(
            "[claude-vision] venv not found. The SessionStart bootstrap hook may not have run yet. "
            "Restart Claude Code or run scripts/bootstrap.sh manually.\n"
        )
        sys.exit(1)

    env = os.environ.copy()
    env["CLAUDE_VISION_IN_VENV"] = "1"
    os.execve(str(venv_py), [str(venv_py), str(Path(__file__).resolve())], env)


if __name__ == "__main__":
    main()
