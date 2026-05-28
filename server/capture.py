"""Image capture: FFmpeg primary, OpenCV fallback."""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path
from typing import Optional

from .devices import CameraDevice


class CaptureError(RuntimeError):
    pass


def _ffmpeg_cmd(device: CameraDevice, output: Path, resolution: Optional[str]) -> list[str]:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    if device.backend == "ffmpeg-avfoundation":
        cmd += ["-f", "avfoundation", "-framerate", "30"]
        if resolution:
            cmd += ["-video_size", resolution]
        cmd += ["-i", device.identifier]
    elif device.backend == "ffmpeg-v4l2":
        cmd += ["-f", "v4l2"]
        if resolution:
            cmd += ["-video_size", resolution]
        cmd += ["-i", device.identifier]
    elif device.backend == "ffmpeg-dshow":
        cmd += ["-f", "dshow"]
        if resolution:
            cmd += ["-video_size", resolution]
        cmd += ["-i", device.identifier]
    else:
        raise CaptureError(f"FFmpeg cannot handle backend {device.backend}")
    # Skip 5 warm-up frames so auto-exposure has time to settle, then grab 1
    cmd += ["-frames:v", "1", "-vf", "select=eq(n\\,5)", "-q:v", "2", str(output)]
    return cmd


def capture_with_ffmpeg(device: CameraDevice, output: Path, resolution: Optional[str]) -> None:
    if not shutil.which("ffmpeg"):
        raise CaptureError("ffmpeg not available on PATH")
    cmd = _ffmpeg_cmd(device, output, resolution)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired as e:
        raise CaptureError(f"ffmpeg timed out for device {device.index}") from e
    if proc.returncode != 0 or not output.exists() or output.stat().st_size == 0:
        raise CaptureError(f"ffmpeg failed for device {device.index}: {proc.stderr.strip()}")


def capture_with_opencv(device: CameraDevice, output: Path, resolution: Optional[str]) -> None:
    try:
        import cv2  # type: ignore
    except ImportError as e:
        raise CaptureError("opencv-python not installed") from e

    idx = int(device.index)
    cap = cv2.VideoCapture(idx)
    if not cap.isOpened():
        raise CaptureError(f"OpenCV could not open device {device.index}")
    if resolution:
        try:
            w, h = (int(x) for x in resolution.lower().split("x"))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        except ValueError:
            pass
    # Warm-up
    for _ in range(5):
        cap.read()
        time.sleep(0.05)
    ok, frame = cap.read()
    cap.release()
    if not ok or frame is None:
        raise CaptureError(f"OpenCV captured no frame from device {device.index}")
    if not cv2.imwrite(str(output), frame):
        raise CaptureError(f"OpenCV failed to write {output}")


def capture(device: CameraDevice, output: Path, resolution: Optional[str] = None) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    last_err: Optional[Exception] = None
    if device.backend.startswith("ffmpeg-"):
        try:
            capture_with_ffmpeg(device, output, resolution)
            return output
        except CaptureError as e:
            last_err = e
    try:
        capture_with_opencv(device, output, resolution)
        return output
    except CaptureError as e:
        last_err = e
    raise CaptureError(f"All capture backends failed: {last_err}")
