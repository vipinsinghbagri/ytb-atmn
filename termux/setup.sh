#!/data/data/com.termux/files/usr/bin/bash
# One-time setup inside Termux. Run:  bash ~/yb-sync/termux/setup.sh
set -e
YB_DIR="$HOME/yb-sync"
cd "$YB_DIR"

echo "[*] Installing system packages..."
pkg update -y
pkg upgrade -y
# build-essential: some pip packages have no Android wheels and must compile.
# python-cryptography: prebuilt, because building it with pip needs Rust.
pkg install -y python ffmpeg termux-api util-linux build-essential nodejs python-cryptography

echo "[*] Creating Python venv + installing requirements..."
rm -rf venv
# --system-site-packages lets the venv use Termux's prebuilt cryptography.
python -m venv --system-site-packages venv
venv/bin/pip install --upgrade pip
venv/bin/pip install -r requirements.txt

echo "[*] Installing share hook..."
mkdir -p "$HOME/bin"
cp termux/termux-url-opener "$HOME/bin/termux-url-opener"
chmod +x "$HOME/bin/termux-url-opener" termux/*.sh

echo "[*] Allowing the YB-Sync app to run commands in Termux..."
mkdir -p "$HOME/.termux"
grep -qs '^allow-external-apps *= *true' "$HOME/.termux/termux.properties" \
  || echo 'allow-external-apps = true' >> "$HOME/.termux/termux.properties"
termux-reload-settings || true

for f in client_secret.json token.json; do
  [ -f "$f" ] || echo "[!] $f is missing in $YB_DIR - copy it from your laptop."
done
echo "[+] Done. Share a YouTube link to Termux to test."
