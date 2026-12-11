#!/data/data/com.termux/files/usr/bin/bash
# YB-Sync Autopilot daily job. Cron starts it every 15 min; it only works once a day,
# after run_at (so it also catches up if the phone was off at that time).
#   run.sh        normal (cron)
#   run.sh --now  run immediately, ignoring the time check
export PATH="/data/data/com.termux/files/usr/bin:$PATH"
set -uo pipefail
YB_DIR="${YB_DIR:-$HOME/yb-sync}"
PY="$YB_DIR/venv/bin/python"
HUNT="$YB_DIR/autopilot/hunt.py"
have() { command -v "$1" >/dev/null 2>&1; }
notify() {
  have termux-notification && termux-notification --id yb-autopilot --title "$1" --content "$2"
  echo "== $1: $2"
}

if [ "${1:-}" != "--now" ]; then "$PY" "$HUNT" --due || exit 0; fi
mkdir -p "$YB_DIR/logs"
LOG="$YB_DIR/logs/autopilot-$(date +%Y%m%d-%H%M).log"
exec > >(tee -a "$LOG") 2>&1
"$PY" "$HUNT" --mark-done          # mark first, so a crash doesn't retry every 15 min
have termux-wake-lock && termux-wake-lock

echo "[*] Updating yt-dlp..."
"$YB_DIR/venv/bin/pip" install -q -U "yt-dlp[default]" || true

echo "[*] Searching for today's picks..."
if ! PLAN="$("$PY" "$HUNT" --plan)"; then
  notify "Autopilot failed" "Search error (see logs/autopilot-*.log)"
  have termux-wake-unlock && termux-wake-unlock
  exit 1
fi

up=0; dup=0; fail=0; stop=""
exec 9>"$YB_DIR/.queue.lock"       # same queue as manual shares
while IFS=$'\t' read -r url when title; do
  [ -z "$url" ] && continue
  echo "[*] $title  ->  $when"
  flock 9
  OUT="$("$PY" -u "$YB_DIR/yb.py" --url "$url" --publish-at "$when" 2>&1)"; rc=$?
  flock -u 9
  echo "$OUT"
  if [ $rc -eq 3 ]; then stop="daily limit"; break
  elif [ $rc -ne 0 ]; then
    fail=$((fail + 1))
    echo "$OUT" | grep -q quotaExceeded && { stop="API quota"; break; }
  elif echo "$OUT" | grep -q '^\[=\] Already uploaded'; then dup=$((dup + 1))
  else up=$((up + 1)); fi
done <<< "$PLAN"

notify "Autopilot: $up scheduled" "skipped $dup, failed $fail${stop:+, stopped: $stop}"
have termux-wake-unlock && termux-wake-unlock
ls -1t "$YB_DIR"/logs/autopilot-*.log 2>/dev/null | tail -n +31 | xargs -r rm -f
