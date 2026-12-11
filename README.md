# YB-Sync: Automated YouTube Video Uploader 🚀

YB-Sync ek lightweight Python automation tool hai jo video ko high quality mein download karke seedha aapke YouTube channel par upload kar deta hai. Phone se bas **Share** karo, baaki sab background mein hota hai.

```
YouTube app → Share → Termux → yb.py (download → upload) → notification
```

Runs entirely on an Android phone with Termux. No PC or server needed.

---

## 🌟 Key Features
* **High-Quality Download:** `yt-dlp` fetches the best video + audio (capped at 1080p by default).
* **Smart Metadata:** Source title, description, tags and thumbnail are reused for the upload.
* **OAuth 2.0 Token Caching:** Log in once; `token.json` is reused and refreshed automatically.
* **Phone Share Flow:** Share a link to Termux → queued → uploaded, with notifications.
* **Safe Queue:** Multiple shares run one at a time, each in its own temp folder.
* **Auto Cleanup:** Temp files in `.tmp_store/` are wiped after every job.

---

## 🛠️ Tech Stack
* **Language:** Python 3
* **Libraries:** `yt-dlp`, `google-api-python-client`, `google-auth-oauthlib`
* **Phone:** Termux + Termux:API (Android 7+)

---

## 📁 Files

| File | What it does |
|---|---|
| `yb.py` | Downloads a video with yt-dlp and uploads it via the YouTube Data API |
| `termux/setup.sh` | One-time setup inside Termux |
| `termux/termux-url-opener` | Share hook: Termux runs it when you share a link to Termux |
| `termux/yb-job.sh` | Runs one job: queue, wake lock, upload, notification, log |
| `client_secret.json`, `token.json` | Your Google login (**never commit these**) |

---

## 💻 Laptop Setup

```bash
git clone https://github.com/vipinsinghbagri/ytb-atmn.git yb-sync
cd yb-sync
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Google Cloud Console se apna OAuth **Desktop app** `client_secret.json` download karke project folder mein rakho. The first run opens a browser to log in and creates `token.json`.

```bash
python3 yb.py --url "https://youtu.be/xxxx"
python3 yb.py --url "https://youtu.be/xxxx" --no-upload   # download test only
```

> Keep any VPN **off**. YouTube blocks VPN/cloud IPs with "Sign in to confirm you're not a bot".

---

## 📱 Phone Setup (one time)

1. Install **Termux** and **Termux:API** from **F-Droid**. Both must come from F-Droid, because the Play Store versions don't work together.
2. Copy the project folder to the phone, **including** `client_secret.json` and `token.json` but **without** `venv/`, `.tmp_store/` or `__pycache__/`. Over Wi-Fi from the laptop:
   ```bash
   # laptop: pack and serve only this file
   mkdir -p ~/yb-share && tar czf ~/yb-share/yb-sync.tar.gz --exclude=venv --exclude=.tmp_store --exclude=__pycache__ --exclude=.git --exclude=logs yb-sync
   python3 -m http.server 8000 --directory ~/yb-share
   ```
   ```bash
   # phone (Termux): use the laptop's Wi-Fi IP
   curl -o ~/yb-sync.tar.gz http://<laptop-ip>:8000/yb-sync.tar.gz
   tar xzf ~/yb-sync.tar.gz -C ~ && rm ~/yb-sync.tar.gz
   ```
   Then stop the server (Ctrl+C) and `rm -rf ~/yb-share` on the laptop.
3. Run the setup (installs python, ffmpeg, node and packages, and the share hook):
   ```bash
   bash ~/yb-sync/termux/setup.sh
   ```
4. Android settings for Termux and Termux:API:
   - Battery → **Unrestricted / No restrictions**
   - **Autostart** ON (Xiaomi / Oppo / Vivo / Realme)
   - Notifications allowed
5. Test: in YouTube, tap **Share → Termux** on any video.

---

## 📲 YB-Sync App (optional, recommended)

Without the app, sharing to **Termux** opens the Termux screen. With the app, you share to **YB-Sync Upload**: a Toast appears, you stay in YouTube, and the job runs in Termux in the background.

1. Download the APK on the phone: **https://github.com/vipinsinghbagri/ytb-atmn/releases/latest/download/yb-sync.apk** (or the `yb-share-apk` artifact from the latest *Build APK* run in the Actions tab).
2. Install it (allow "install unknown apps" for your browser if asked).
3. Open **YB-Sync** and follow the 3 steps on screen:
   1. **Grant permission** → allow *Run commands in Termux environment*.
   2. **Copy command** → open Termux → paste → Enter (lets the app talk to Termux; `setup.sh` already does this on new setups).
   3. **Test connection** → you should see "YB-Sync connected to Termux".
4. Use it: YouTube → **Share → YB-Sync Upload**. You can also paste a link in the app and tap **Upload**.

The APK is built by `.github/workflows/build-apk.yml` on every change under `android/`. With the signing secrets set (`YB_KEYSTORE_BASE64`, `YB_KEYSTORE_PASSWORD`, `YB_KEY_ALIAS`, `YB_KEY_PASSWORD`), each build is signed with the same key, so updates install over the old app, and merges to `main` publish a GitHub Release.

---

## 🤖 Autopilot (daily, hands-free)

Every day after `run_at` the phone searches your keywords for rising Shorts, skips anything already uploaded,
uploads up to `per_day` videos and schedules them to go live at your `publish_at` times. One notification at the end.

- Settings: `autopilot/config.ini` (copied from `config.example.ini`): keywords, per_day, run_at, publish_at, hashtags, title_suffix, description_footer.
- Also for manual shares: duplicate guard ("already uploaded"), daily limit with "(3/6 today)" in the notification, hashtags/footer template, and an auto `#Shorts` tag. Upload history is kept in `history.csv`.
- Test the picks (nothing is uploaded): `venv/bin/python autopilot/hunt.py --dry-run`. Run immediately: `bash autopilot/run.sh --now`.
- yt-dlp updates itself before every daily run. Logs: `logs/autopilot-*.log`.

**Phone, one time.** Switch `~/yb-sync` to a git copy (keeps your login), then set up:
```bash
pkg install -y git && cd ~ && git clone https://github.com/vipinsinghbagri/ytb-atmn.git yb-sync-new && mv yb-sync/client_secret.json yb-sync/token.json yb-sync/venv yb-sync-new/ && { mv yb-sync/logs yb-sync-new/ 2>/dev/null; true; } && mv yb-sync yb-sync-old && mv yb-sync-new yb-sync && cp yb-sync/termux/termux-url-opener ~/bin/ && chmod +x ~/bin/termux-url-opener yb-sync/termux/*.sh yb-sync/autopilot/*.sh
```
```bash
bash ~/yb-sync/autopilot/setup.sh
```
If it says so, close Termux (`exit`), reopen it, and run `setup.sh` again. Edit keywords: `nano ~/yb-sync/autopilot/config.ini`.
Future updates: `cd ~/yb-sync && git pull`. Keep the phone charging on Wi-Fi with the VPN off; after a reboot, open Termux once.

Note: YouTube's "reused content" policy means an auto re-upload channel is unlikely to be monetized.

---

## 🚀 How It Behaves

- Termux opens for a moment and shows the progress. Press **Back/Home** to return to YouTube; the job keeps running.
- You get a notification at each stage: **queued → working → uploaded / failed**.
- Several shares queue up and run **one at a time**.
- Logs are in `~/yb-sync/logs/` (the newest 50 are kept).

### Settings (optional)

Put these in `~/.bashrc` in Termux, or edit the defaults in `yb.py`:

```bash
export YB_MAX_HEIGHT=1080   # 720 saves data
export YB_PRIVACY=public    # public | unlisted | private
```

---

## 🧰 Troubleshooting

| Problem | Fix |
|---|---|
| "Sign in to confirm you're not a bot" | Turn off VPN; switch Wi-Fi ↔ mobile data; update yt-dlp: `~/yb-sync/venv/bin/pip install -U yt-dlp` |
| Download errors on many videos | Update yt-dlp (same command). YouTube changes often |
| "Saved login was rejected" | `token.json` expired/revoked → run `yb.py` on the laptop once to log in, copy the new `token.json` to the phone |
| `quotaExceeded` | YouTube API daily limit (~6 uploads/day by default). It resets at midnight Pacific Time |
| `cryptography` fails to build in Termux | `pkg install python-cryptography`, recreate venv with `python -m venv --system-site-packages venv` (setup.sh does this) |
| Job stops mid-way | Battery optimisation killed Termux → see Phone Setup step 4 |
| Thumbnail warning | Custom thumbnails need a verified channel (phone verification in YouTube Studio) |

---

## 🔒 Security & Privacy

These files are in `.gitignore` and must never be committed:

- `client_secret.json`, `token.json`, `*.pickle`
- `venv/`, `.tmp_store/`, `logs/`

Before every push, run `git status` and make sure no `.json` or `.pickle` file is listed.
