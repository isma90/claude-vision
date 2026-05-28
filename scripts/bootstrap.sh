#!/usr/bin/env bash
# claude-vision bootstrap (macOS / Linux). Idempotent: safe on every SessionStart.
set -euo pipefail

PLUGIN_ROOT="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
DATA_DIR="${CLAUDE_PLUGIN_DATA:-$HOME/.claude/plugin-data/claude-vision}"
MARKER="$DATA_DIR/.bootstrap_done"
VENV_DIR="$DATA_DIR/venv"
LOG_FILE="$DATA_DIR/bootstrap.log"

mkdir -p "$DATA_DIR"

log() { echo "[claude-vision bootstrap] $*" | tee -a "$LOG_FILE" >&2; }

# Windows under Git Bash / WSL? Delegate to PowerShell.
case "$(uname -s 2>/dev/null || echo unknown)" in
  MINGW*|MSYS*|CYGWIN*)
    log "Windows shell detected, delegating to bootstrap.ps1"
    powershell.exe -ExecutionPolicy Bypass -File "$PLUGIN_ROOT/scripts/bootstrap.ps1"
    exit $?
    ;;
esac

# Fast path: already bootstrapped, venv intact, requirements unchanged.
REQ_HASH_FILE="$DATA_DIR/.requirements.sha256"
CURRENT_HASH="$(shasum -a 256 "$PLUGIN_ROOT/requirements.txt" 2>/dev/null | awk '{print $1}' || echo "")"
if [[ -f "$MARKER" && -d "$VENV_DIR" && -f "$REQ_HASH_FILE" && "$(cat "$REQ_HASH_FILE")" == "$CURRENT_HASH" ]]; then
  exit 0
fi

OS="$(uname -s)"
log "Starting bootstrap (OS=$OS)"

# --- ffmpeg ---
if ! command -v ffmpeg >/dev/null 2>&1; then
  log "ffmpeg not found, attempting auto-install"
  case "$OS" in
    Darwin)
      if command -v brew >/dev/null 2>&1; then
        brew install ffmpeg >>"$LOG_FILE" 2>&1 || log "brew install ffmpeg failed; continuing with OpenCV fallback"
      else
        log "Homebrew not installed. Install from https://brew.sh and re-run, or rely on OpenCV fallback."
      fi
      ;;
    Linux)
      if command -v apt-get >/dev/null 2>&1; then
        log "Running: sudo apt-get install -y ffmpeg (will prompt for password)"
        sudo apt-get update >>"$LOG_FILE" 2>&1 || true
        sudo apt-get install -y ffmpeg >>"$LOG_FILE" 2>&1 || log "apt install failed; continuing with OpenCV fallback"
      elif command -v dnf >/dev/null 2>&1; then
        sudo dnf install -y ffmpeg >>"$LOG_FILE" 2>&1 || log "dnf install failed; continuing with OpenCV fallback"
      elif command -v pacman >/dev/null 2>&1; then
        sudo pacman -S --noconfirm ffmpeg >>"$LOG_FILE" 2>&1 || log "pacman install failed; continuing with OpenCV fallback"
      else
        log "No supported package manager found. Install ffmpeg manually for best results."
      fi
      ;;
    *)
      log "Unsupported OS for auto-install; relying on OpenCV fallback"
      ;;
  esac
else
  log "ffmpeg found: $(command -v ffmpeg)"
fi

# --- Python venv ---
PYTHON_BIN="$(command -v python3 || command -v python || true)"
if [[ -z "$PYTHON_BIN" ]]; then
  log "ERROR: python3 not found in PATH. Install Python 3.10+ and retry."
  exit 1
fi

if [[ ! -d "$VENV_DIR" ]]; then
  log "Creating venv at $VENV_DIR"
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

# Force public PyPI: mcp, opencv-python and pillow are all public packages and
# we don't want a user's corporate pip.conf (private Azure/Artifactory/etc index
# that requires auth) to make the bootstrap hang on a TTY-less hook context.
# --no-input fails fast instead of prompting for credentials.
PIP_OPTS=(--quiet --no-input --disable-pip-version-check --index-url https://pypi.org/simple/)

if ! pip install "${PIP_OPTS[@]}" --upgrade pip >>"$LOG_FILE" 2>&1; then
  log "WARN: pip self-upgrade failed; continuing with bundled pip"
fi

log "Installing requirements"
if ! pip install "${PIP_OPTS[@]}" -r "$PLUGIN_ROOT/requirements.txt" >>"$LOG_FILE" 2>&1; then
  log "ERROR: pip install failed. Tail of $LOG_FILE:"
  tail -n 20 "$LOG_FILE" >&2 || true
  log "Hint: if you are behind a corporate proxy, ensure pypi.org is reachable."
  exit 1
fi

# --- Linux video group hint ---
if [[ "$OS" == "Linux" ]]; then
  if ! id -nG "$USER" | tr ' ' '\n' | grep -qx video; then
    log "NOTE: user '$USER' is not in the 'video' group. Cameras may be inaccessible."
    log "Run: sudo usermod -aG video $USER && newgrp video"
  fi
fi

# --- Mark success ---
echo "$CURRENT_HASH" > "$REQ_HASH_FILE"
date -u +"%Y-%m-%dT%H:%M:%SZ" > "$MARKER"
log "Bootstrap complete"
