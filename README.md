# YB-Sync

Share a video link from your phone → it downloads and uploads to your YouTube channel in the background.

```
YouTube app → Share → Termux → yb.py (download → upload) → notification
```

Runs entirely on an Android phone with Termux. No PC or server needed.

## Files

| File | What it does |
|---|---|
| `yb.py` | Downloads a video with yt-dlp and uploads it via the YouTube Data API |
| `termux/setup.sh` | One-time setup inside Termux |
| `termux/termux-url-opener` | Share hook: Termux runs it when you share a link to Termux |
| `termux/yb-job.sh` | Runs one job: queue, wake lock, upload, notification, log |
| `client_secret.json`, `token.json` | Your Google login (**never commit these**) |

## Laptop usage (unchanged)

```bash
source venv/bin/activate
python3 yb.py --url "https://youtu.be/xxxx"
python3 yb.py --url "https://youtu.be/xxxx" --no-upload   # download test only
```

## Phone setup (one time)

1. Install **Termux** and **Termux:API** from **F-Droid**. Both must come from F-Droid, because the Play Store versions don't work together.
2. Open Termux and run:
   ```bash
   termux-setup-storage          # allow access to phone storage
   ```
3. Copy the project folder to the phone, **including** `client_secret.json` and `token.json` but **without** `venv/`, `.tmp_store/` or `__pycache__/`. The easiest way is to put it in the phone's `Download` folder over USB, then:
   ```bash
   cp -r ~/storage/downloads/yb-sync ~/yb-sync
   ```
4. Run the setup (installs python, ffmpeg and packages, and the share hook):
   ```bash
   bash ~/yb-sync/termux/setup.sh
   ```
5. Android settings for Termux:
   - Battery → **Unrestricted / No restrictions**
   - **Autostart** ON (Xiaomi / Oppo / Vivo / Realme)
   - Notifications allowed (Termux and Termux:API)
6. Test: in YouTube, tap **Share → Termux** on any video.

## How it behaves

- Termux opens for a moment and shows the progress. Press **Back/Home** to return to YouTube; the job keeps running.
- You get a notification at each stage: **queued → working → uploaded / failed**.
- Several shares queue up and run **one at a time**.
- Logs are in `~/yb-sync/logs/` (the newest 50 are kept).

## Settings (optional)

Put these in `~/.bashrc` in Termux, or edit the defaults in `yb.py`:

```bash
export YB_MAX_HEIGHT=1080   # 720 saves data
export YB_PRIVACY=public    # public | unlisted | private
```

## Troubleshooting

| Problem | Fix |
|---|---|
| "Saved login was rejected" | `token.json` expired/revoked → run `python3 yb.py --url ...` on the laptop once to log in, copy the new `token.json` to the phone |
| `quotaExceeded` | YouTube API daily limit (~6 uploads/day by default). Wait until the next day (it resets at midnight Pacific Time) |
| "Sign in to confirm you're not a bot" | Switch Wi-Fi ↔ mobile data; update yt-dlp: `~/yb-sync/venv/bin/pip install -U yt-dlp` |
| Download errors on many videos | Update yt-dlp (same command). YouTube changes often |
| Job stops mid-way | Battery optimisation killed Termux → see step 5 |
| Thumbnail warning | Custom thumbnails need a verified channel (phone verification in YouTube Studio) |
