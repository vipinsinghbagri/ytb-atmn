#!/data/data/com.termux/files/usr/bin/bash
# One YB-Sync job: pull the link out of the shared text, wait for any running
# job to finish (one at a time), then download + upload with notifications.
set -uo pipefail
YB_DIR="${YB_DIR:-$HOME/yb-sync}"
PY="$YB_DIR/venv/bin/python"
LOG_DIR="$YB_DIR/logs"
mkdir -p "$LOG_DIR"

have() { command -v "$1" >/dev/null 2>&1; }
JOB_ID="$(date +%Y%m%d-%H%M%S)-$$"
LOG="$LOG_DIR/$JOB_ID.log"
notify() {  # notify "title" "text"  (same id -> updates one notification per job)
  have termux-notification && termux-notification --id "yb-$JOB_ID" --title "$1" --content "$2"
  echo "== $1: $2"
}

# Shared text is often "Title https://youtu.be/xyz ..." -> take the first link.
URL="$(printf '%s' "${1:-}" | grep -oE 'https?://[^[:space:]]+' | head -n1)"
if [ -z "$URL" ]; then
  notify "YB-Sync: no link found" "${1:-<empty>}"
  exit 1
fi

# The APK shows its own Toast (it passes "from-app" as the 2nd argument).
[ "${2:-}" = "from-app" ] || { have termux-toast && termux-toast "Queued for YouTube upload"; }
notify "YB-Sync: queued" "$URL"

# One job at a time (old phone, one network). Others wait here.
exec 9>"$YB_DIR/.queue.lock"
flock 9

termux-wake-lock
notify "YB-Sync: working" "$URL"
"$PY" -u "$YB_DIR/yb.py" --url "$URL" 2>&1 | tee "$LOG"; RC=${PIPESTATUS[0]}
if [ "$RC" -eq 3 ]; then
  notify "YB-Sync: daily limit reached" "$(grep -E '^\[!\]' "$LOG" | tail -n1)"
elif [ "$RC" -eq 0 ] && grep -q '^\[=\] Already uploaded' "$LOG"; then
  notify "YB-Sync: already uploaded" "$URL"
elif [ "$RC" -eq 0 ]; then
  VID="$(grep -oE 'https://youtu\.be/[A-Za-z0-9_-]+' "$LOG" | tail -n1)"
  TODAY="$(grep -oE 'Today: [0-9]+/[0-9]+' "$LOG" | tail -n1)"
  notify "YB-Sync: uploaded ${TODAY:+($TODAY)}" "${VID:-$URL}"
else
  notify "YB-Sync: failed" "$(grep -E '^\[-\]' "$LOG" | tail -n1) (log: logs/$JOB_ID.log)"
fi
termux-wake-unlock

# Keep only the newest 50 logs.
ls -1t "$LOG_DIR"/*.log 2>/dev/null | tail -n +51 | xargs -r rm -f
