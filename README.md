# claude-vision

Give Claude Code eyes. `claude-vision` is a Claude Code plugin that discovers webcams on your machine and captures images so Claude can use them as visual input.

> Now Claude can look at your whiteboard, your external monitor, your hardware, your face, or anything else a connected camera can see.

## Install

```text
/plugin marketplace add isma90/claude-vision
/plugin install claude-vision@claude-vision
```

Restart Claude Code. The first SessionStart will:

1. Auto-install `ffmpeg` (Homebrew on macOS, apt/dnf/pacman on Linux, winget/choco on Windows).
2. Create a private Python venv inside the plugin data directory.
3. Install `mcp`, `opencv-python`, and `Pillow`.

If auto-install of ffmpeg fails, the plugin falls back to OpenCV — capture still works for most webcams.

## Usage

Just ask Claude. The `camera-vision` skill kicks in automatically:

- "Take a photo with my webcam and tell me what you see"
- "List every camera connected to this machine"
- "Capture from the Logitech and the FaceTime camera and compare them"

Under the hood, Claude calls three MCP tools:

| Tool                                      | What it does                                  |
| ----------------------------------------- | --------------------------------------------- |
| `claude-vision.list_cameras`              | Enumerate connected webcams                   |
| `claude-vision.capture_image`             | Capture one frame from a chosen camera        |
| `claude-vision.capture_all_cameras`       | Capture one frame from every connected camera |

Captures are saved under `~/.claude/plugin-data/claude-vision/captures/` by default.

## Troubleshooting

### macOS — first-capture permission dialog

The first time `ffmpeg` (or Claude Code) opens the camera, macOS shows a TCC permission prompt. Allow it. If you missed it: System Settings -> Privacy & Security -> Camera -> enable for Terminal/iTerm/Claude Code.

### Linux — empty camera list

Make sure your user is in the `video` group:

```bash
sudo usermod -aG video $USER
newgrp video
```

Verify with `ls -l /dev/video*`.

### Windows — capture blocked

Settings -> Privacy & Security -> Camera -> "Let desktop apps access your camera" must be ON.

### Captures fail silently

Inspect `~/.claude/plugin-data/claude-vision/bootstrap.log`. Manually re-run:

```bash
bash ~/.claude/plugins/claude-vision/scripts/bootstrap.sh
```

## Privacy

- All captures are stored locally. Nothing is uploaded automatically.
- Captures live in `${CLAUDE_PLUGIN_DATA}/captures/`. Delete them at any time.
- The plugin only opens the camera when Claude calls `capture_image` or `capture_all_cameras`.

## Development

Plugin layout:

```
claude-vision/
├── .claude-plugin/    # plugin.json + marketplace.json
├── .mcp.json          # MCP server registration (stdio)
├── hooks/             # SessionStart auto-bootstrap
├── skills/            # camera-vision skill for auto-activation
├── scripts/           # bootstrap.sh / bootstrap.ps1 / server.py
├── server/            # Python MCP server (devices, capture, tools)
└── requirements.txt   # mcp, opencv-python, pillow
```

The server runs inside a private venv at `${CLAUDE_PLUGIN_DATA}/venv` so it survives plugin updates without polluting the user's system Python.

## License

MIT (c) 2026 Ismael Leiva.
