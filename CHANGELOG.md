# Changelog

All notable changes to claude-vision will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] — 2026-05-27
### Added
- Initial release.
- MCP server with `list_cameras`, `capture_image`, `capture_all_cameras`.
- Cross-platform device enumeration (macOS AVFoundation, Linux V4L2, Windows DirectShow).
- FFmpeg primary capture path with OpenCV fallback.
- `camera-vision` skill teaching Claude when/how to use the tools.
- SessionStart hook that auto-installs FFmpeg and provisions a private Python venv.
- Marketplace manifest so the repo itself serves as the marketplace.
