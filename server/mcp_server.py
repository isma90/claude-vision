"""MCP server exposing webcam tools over stdio."""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from .capture import CaptureError, capture
from .devices import list_cameras as enumerate_cameras


mcp = FastMCP("claude-vision")


def _data_dir() -> Path:
    base = os.environ.get("CLAUDE_VISION_DATA_DIR") or os.environ.get("CLAUDE_PLUGIN_DATA")
    if base:
        return Path(base)
    return Path.home() / ".claude" / "plugin-data" / "claude-vision"


def _default_capture_path(prefix: str = "capture") -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    return _data_dir() / "captures" / f"{prefix}-{stamp}.jpg"


@mcp.tool()
def list_cameras() -> dict[str, Any]:
    """List every webcam connected to this machine.

    Returns an object with `cameras`: an array of {index, name, backend, identifier, resolution?}.
    Call this BEFORE capture_image so you know which device_index to use. If only one camera is
    returned, you can capture from it without asking the user.
    """
    devs = enumerate_cameras()
    return {"cameras": [d.to_dict() for d in devs], "count": len(devs)}


@mcp.tool()
def capture_image(
    device_index: int = 0,
    output_path: str | None = None,
    resolution: str | None = None,
) -> dict[str, Any]:
    """Capture a single frame from the specified webcam and save it as JPEG.

    Parameters:
      device_index: Index from list_cameras (default 0).
      output_path:  Absolute path where the JPEG will be written. If omitted, the file is saved
                    under the plugin's data dir with a timestamped name.
      resolution:   Optional WxH string like "1280x720". The backend picks the closest match.

    Returns: {path, device, width?, height?, bytes}. After this call, use the Read tool on
    `path` to actually see the image.
    """
    devices = enumerate_cameras()
    match = next((d for d in devices if d.index == device_index), None)
    if match is None:
        return {"error": f"No camera with index {device_index}. Call list_cameras first.",
                "available": [d.to_dict() for d in devices]}

    out = Path(output_path) if output_path else _default_capture_path(f"cam{device_index}")
    try:
        saved = capture(match, out, resolution=resolution)
    except CaptureError as e:
        return {"error": str(e), "device": match.to_dict()}

    info: dict[str, Any] = {
        "path": str(saved.resolve()),
        "device": match.to_dict(),
        "bytes": saved.stat().st_size,
    }
    try:
        from PIL import Image  # type: ignore
        with Image.open(saved) as im:
            info["width"], info["height"] = im.size
    except Exception:
        pass
    return info


@mcp.tool()
def capture_all_cameras(
    output_dir: str | None = None,
    resolution: str | None = None,
) -> dict[str, Any]:
    """Capture one frame from EVERY webcam connected to the machine.

    Parameters:
      output_dir: Directory where JPEGs will be saved. Defaults to the plugin data captures dir.
      resolution: Optional WxH string applied to every camera.

    Returns: {captures: [{path, device, ...}], errors: [...]} — useful when the user wants to
    compare what each camera sees or when they don't know which camera is which.
    """
    devices = enumerate_cameras()
    out_dir = Path(output_dir) if output_dir else (_data_dir() / "captures")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    captures: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    for d in devices:
        target = out_dir / f"cam{d.index}-{stamp}.jpg"
        try:
            saved = capture(d, target, resolution=resolution)
            captures.append({"path": str(saved.resolve()), "device": d.to_dict(),
                             "bytes": saved.stat().st_size})
        except CaptureError as e:
            errors.append({"device": d.to_dict(), "error": str(e)})
    return {"captures": captures, "errors": errors, "count": len(captures)}


def run() -> None:
    """Entry point used by scripts/server.py."""
    mcp.run()


if __name__ == "__main__":
    run()
