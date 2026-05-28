---
name: camera-vision
description: Use when the user asks Claude to physically see something through a webcam — validating a physical layout, checking how something looks on an external monitor, inspecting hardware, reading a whiteboard, or confirming a real-world state. Provides webcam discovery and image capture via the claude-vision MCP server.
allowed-tools: Read, Bash, mcp__claude-vision__list_cameras, mcp__claude-vision__capture_image, mcp__claude-vision__capture_all_cameras
---

# Camera Vision

## When to activate

Activate this skill whenever the user wants Claude to *visually* observe something in the physical world through a connected camera. Examples:

- "Take a look at my whiteboard and tell me what's written"
- "Check how the layout looks on my external monitor"
- "Capture what the webcam is seeing right now"
- "Look at the hardware on my desk and identify the component"
- "Snap a photo and describe what you see"
- "List all cameras connected to this machine"

If the user only mentions screenshots of the screen (no physical world), this skill does NOT apply — use a screen-capture tool instead.

## How to use

The plugin exposes three MCP tools under the `claude-vision` server. Follow this workflow:

### Step 1 — Enumerate devices

Call `list_cameras` first. It returns an array of `{index, name, backend, resolution?}`. Show the list to the user only if there is ambiguity (more than one camera) or if they explicitly asked.

### Step 2 — Pick the right camera

- If exactly one camera, use `index = 0`.
- If multiple, prefer the camera whose name matches the user's hint (e.g. "FaceTime", "Logitech", "external"). If unclear, ask the user which one.

### Step 3 — Capture

Call `capture_image` with the chosen `device_index`. The tool writes a JPEG to disk and returns its absolute path. Default location is under `${CLAUDE_VISION_DATA_DIR}/captures/<timestamp>.jpg`.

Optional parameters:
- `output_path`: override where the file is written
- `resolution`: e.g. `"1280x720"` (the capture backend will negotiate the closest supported mode)

### Step 4 — Read & reason

After capture, use the **Read** tool on the returned path so Claude can actually see the image. Then answer the user's question based on the visual content.

### Capturing from every camera

If the user asks "capture from every camera" or "compare what each camera sees", use `capture_all_cameras` — it returns a list of file paths, one per device.

## Permissions & first-run

On macOS, the first time ffmpeg accesses the camera, macOS will show a TCC permission dialog. If the user reports "no frames captured" on macOS, ask them to grant Camera permission to Terminal/iTerm/Claude Code in System Settings -> Privacy & Security -> Camera.

On Linux, the user running Claude Code must belong to the `video` group. If `list_cameras` returns empty, suggest `sudo usermod -aG video $USER && newgrp video`.

On Windows, capture may be blocked by the global Camera privacy toggle in Settings -> Privacy -> Camera.

## Failure modes

- **No devices found**: re-run `list_cameras` after the user verifies the camera is connected and not in use by another app (Zoom, FaceTime, etc.).
- **Capture timeout**: the camera was busy. Retry once after 2 seconds.
- **FFmpeg missing**: the bootstrap hook should have installed it; if not, point the user to the README troubleshooting section.

## Privacy

All captures are stored on the user's local disk. Nothing is uploaded automatically. If the user wants the image gone after analysis, offer to delete it with the Bash tool.
