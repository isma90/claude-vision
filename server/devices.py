"""Cross-platform webcam enumeration.

Strategy:
  - macOS: parse `ffmpeg -f avfoundation -list_devices true -i ""` stderr
  - Linux: glob /dev/video* and read names via v4l2-ctl if present, else fallback names
  - Windows: parse `ffmpeg -f dshow -list_devices true -i dummy` stderr
  - Fallback: probe with OpenCV by opening indices 0..9
"""
from __future__ import annotations

import platform
import re
import shutil
import subprocess
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import List


@dataclass
class CameraDevice:
    index: int
    name: str
    backend: str          # "ffmpeg-avfoundation" | "ffmpeg-v4l2" | "ffmpeg-dshow" | "opencv"
    identifier: str       # what we pass to ffmpeg -i, e.g. "0", "/dev/video0", "video=Cam"
    resolution: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _ffmpeg() -> str | None:
    return shutil.which("ffmpeg")


def _run(cmd: list[str]) -> str:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    # ffmpeg writes device list to stderr
    return (proc.stderr or "") + (proc.stdout or "")


def list_macos() -> List[CameraDevice]:
    if not _ffmpeg():
        return []
    out = _run(["ffmpeg", "-hide_banner", "-f", "avfoundation", "-list_devices", "true", "-i", ""])
    devices: List[CameraDevice] = []
    in_video = False
    pattern = re.compile(r"\[AVFoundation.*?\]\s*\[(\d+)\]\s*(.+)")
    for line in out.splitlines():
        if "AVFoundation video devices" in line:
            in_video = True
            continue
        if "AVFoundation audio devices" in line:
            in_video = False
            continue
        if in_video:
            m = pattern.search(line)
            if m:
                idx = int(m.group(1))
                name = m.group(2).strip()
                devices.append(CameraDevice(
                    index=idx, name=name,
                    backend="ffmpeg-avfoundation", identifier=str(idx),
                ))
    return devices


def list_linux() -> List[CameraDevice]:
    devices: List[CameraDevice] = []
    for p in sorted(Path("/dev").glob("video*")):
        m = re.match(r"video(\d+)$", p.name)
        if not m:
            continue
        idx = int(m.group(1))
        name = p.name
        if shutil.which("v4l2-ctl"):
            try:
                out = subprocess.run(
                    ["v4l2-ctl", "-d", str(p), "--info"],
                    capture_output=True, text=True, timeout=5,
                ).stdout
                m2 = re.search(r"Card type\s*:\s*(.+)", out)
                if m2:
                    name = m2.group(1).strip()
            except Exception:
                pass
        devices.append(CameraDevice(
            index=idx, name=name,
            backend="ffmpeg-v4l2", identifier=str(p),
        ))
    return devices


def list_windows() -> List[CameraDevice]:
    if not _ffmpeg():
        return []
    out = _run(["ffmpeg", "-hide_banner", "-f", "dshow", "-list_devices", "true", "-i", "dummy"])
    devices: List[CameraDevice] = []
    pattern = re.compile(r'"([^"]+)"\s*\(video\)')
    for i, m in enumerate(pattern.finditer(out)):
        name = m.group(1)
        devices.append(CameraDevice(
            index=i, name=name,
            backend="ffmpeg-dshow", identifier=f"video={name}",
        ))
    return devices


def list_via_opencv(max_probe: int = 10) -> List[CameraDevice]:
    try:
        import cv2  # type: ignore
    except ImportError:
        return []
    devices: List[CameraDevice] = []
    for i in range(max_probe):
        cap = cv2.VideoCapture(i)
        if cap is not None and cap.isOpened():
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            devices.append(CameraDevice(
                index=i, name=f"Camera {i}",
                backend="opencv", identifier=str(i),
                resolution=f"{w}x{h}" if w and h else None,
            ))
            cap.release()
    return devices


def list_cameras() -> List[CameraDevice]:
    system = platform.system()
    primary: List[CameraDevice] = []
    if system == "Darwin":
        primary = list_macos()
    elif system == "Linux":
        primary = list_linux()
    elif system == "Windows":
        primary = list_windows()
    if primary:
        return primary
    return list_via_opencv()


if __name__ == "__main__":
    import json
    print(json.dumps([d.to_dict() for d in list_cameras()], indent=2))
