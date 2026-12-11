#!/data/data/com.termux/files/usr/bin/bash
# One-time Autopilot setup in Termux:  bash ~/yb-sync/autopilot/setup.sh
set -e
YB_DIR="$HOME/yb-sync"
cd "$YB_DIR"

pkg install -y cronie termux-services
[ -f autopilot/config.ini ] || cp autopilot/config.example.ini autopilot/config.ini
chmod +x autopilot/*.sh termux/*.sh

# Cron checks every 15 min; run.sh itself decides if today's run is due.
LINE="*/15 * * * * $PREFIX/bin/bash $YB_DIR/autopilot/run.sh >/dev/null 2>&1"
( crontab -l 2>/dev/null | grep -v 'yb-sync/autopilot/run.sh' || true; echo "$LINE" ) | crontab -

if [ -d "$PREFIX/var/service/crond" ] && command -v sv-enable >/dev/null; then
  sv-enable crond >/dev/null 2>&1 || true
  sv up crond >/dev/null 2>&1 || true
fi
if ! pgrep -x crond >/dev/null; then
  echo "[!] One more step: type  exit  to close Termux, open Termux again, then run this script once more."
  exit 0
fi

echo "[*] Test search (nothing is uploaded):"
venv/bin/python autopilot/hunt.py --dry-run || true
echo "[+] Autopilot is ON. Settings: nano ~/yb-sync/autopilot/config.ini"
