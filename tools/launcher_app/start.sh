#!/bin/bash
# Starter of Atlas Launcher.app (version __VERSION__). Opens the launcher in the browser, starting it if needed.
# Every decision is written to the app's log: ~/Library/Application Support/Atlas Launcher/app.log
set -u
VERSION="__VERSION__"
PORT="${ATLAS_LAUNCHER_PORT:-8765}"
SUPPORT="${ATLAS_LAUNCHER_HOME:-$HOME/Library/Application Support/Atlas Launcher}"
OPEN_CMD="${ATLAS_LAUNCHER_OPEN:-open}"
HERE="$(cd "$(dirname "$0")" && pwd)"
APP_PATH="$(cd "$HERE/../.." && pwd)"
mkdir -p "$SUPPORT"
LOG="$SUPPORT/app.log"
log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$LOG"; }
say() {  # a dialog on a Mac; the log elsewhere
  log "MESSAGE: $1"
  if command -v osascript >/dev/null 2>&1; then
    osascript -e "display dialog \"$1\" with title \"Atlas Launcher\" buttons {\"OK\"} default button 1" >/dev/null 2>&1
  fi
}
log "start $VERSION from $APP_PATH"

# 1. Apple silicon: macOS may start apps opened from scripts in Intel emulation; run natively instead.
if [ "$(uname)" = "Darwin" ] && [ "$(sysctl -n sysctl.proc_translated 2>/dev/null)" = "1" ] && [ -z "${ATLAS_LAUNCHER_NATIVE:-}" ]; then
  log "running under Rosetta: restarting natively"
  ATLAS_LAUNCHER_NATIVE=1 exec arch -arm64 /bin/bash "$0" "$@"
fi

# 2. Opened from a temporary copy that macOS makes for downloaded apps: use the copy in Applications instead.
case "$APP_PATH" in
  */AppTranslocation/*)
    if [ -d "/Applications/Atlas Launcher.app" ]; then
      log "opened from a temporary copy: clearing the download flag and opening /Applications/Atlas Launcher.app"
      xattr -dr com.apple.quarantine "/Applications/Atlas Launcher.app" 2>/dev/null
      "$OPEN_CMD" "/Applications/Atlas Launcher.app"
    else
      say "Move Atlas Launcher to your Applications folder, then open it from there."
    fi
    exit 0;;
esac

# 3. Already running at this version: just open it. An older version: stop it first.
URL="http://127.0.0.1:$PORT/"
PING="$(/usr/bin/curl -s --max-time 2 "${URL}ping" 2>/dev/null || true)"
case "$PING" in
  "atlas-launcher $VERSION "*)
    ENGINE_DIR="${PING#atlas-launcher $VERSION }"
    if [ -d "$ENGINE_DIR" ]; then log "already running ($VERSION): opening"; "$OPEN_CMD" "$URL"; exit 0; fi;;
  "atlas-launcher "*)
    log "older launcher running ($PING): stopping it"
    CTL="$(sed -n 's/.*"token": *"\([^"]*\)".*/\1/p' "$SUPPORT/control.json" 2>/dev/null)"
    /usr/bin/curl -s --max-time 3 -X POST -H "X-Control-Token: $CTL" "${URL}api/quit" >/dev/null 2>&1
    sleep 1;;
esac

# 4. Python 3.10 or newer.
PY=""
for c in /opt/homebrew/bin/python3 /usr/local/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /usr/bin/python3 "$(command -v python3 2>/dev/null)"; do
  [ -n "$c" ] && [ -x "$c" ] || continue
  if "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  say "Atlas Launcher needs Python 3.10 or newer. Install it from python.org (Downloads), then open Atlas Launcher again."
  "$OPEN_CMD" "https://www.python.org/downloads/macos/" 2>/dev/null
  exit 1
fi
log "python: $PY ($("$PY" -c 'import sys; print(sys.version.split()[0])'))"

# 5. The engine of this version, copied out of the app (macOS may remove a temporary app copy while it runs).
ENGINE="$SUPPORT/engine-$VERSION"
if [ ! -f "$ENGINE/launcher/server.py" ]; then
  log "copying the engine to $ENGINE"
  rm -rf "$ENGINE.tmp" && cp -R "$HERE/../Resources/engine" "$ENGINE.tmp" && mv "$ENGINE.tmp" "$ENGINE"
fi

# 6. A private Python environment with the one library the engine needs.
PYVER="$("$PY" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
VENV="$SUPPORT/python-$PYVER"
if [ ! -x "$VENV/bin/python" ] || ! "$VENV/bin/python" -c 'import yaml' 2>/dev/null; then
  log "preparing the Python environment in $VENV"
  "$PY" -m venv "$VENV" >> "$LOG" 2>&1 && "$VENV/bin/python" -m pip install -q pyyaml==6.0.2 >> "$LOG" 2>&1 \
    || { say "Could not prepare Python for the launcher (needs the internet once). Details: $LOG"; exit 1; }
fi

# 7. Start it and open the browser once it answers.
log "starting launcher $VERSION on port $PORT"
cd "$ENGINE" || { say "The launcher files are missing in $ENGINE."; exit 1; }
nohup "$VENV/bin/python" -m launcher.server --port "$PORT" >> "$LOG" 2>&1 < /dev/null &
for _ in $(seq 1 40); do
  if /usr/bin/curl -s --max-time 1 "${URL}ping" 2>/dev/null | grep -q "^atlas-launcher $VERSION "; then
    log "ready: opening $URL"; "$OPEN_CMD" "$URL"; exit 0
  fi
  sleep 0.5
done
say "The launcher did not start. Details are in $LOG"
exit 1
