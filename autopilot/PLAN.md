# YB-Sync Autopilot: build plan

Set up once → every day the phone finds trending Shorts in the owner's niche, uploads them through the
existing pipeline, spreads publish times, and sends one nightly report. Free: no paid APIs, no server, no AI.

## Rules for the build session

- **Budget: about 10% of the owner's weekly usage per session; the owner's other work comes first.** Two sessions:
  Session 1 = trend hunter + history/duplicate guard + title template + `--publish-at` in yb.py (testable on the laptop).
  Session 2 = daily scheduler, nightly report, yt-dlp auto-update, phone migration + setup commands.
  At the end of each session: commit + push to branch `autopilot`, update "Progress" below, stop.
- **Add on top; don't break** the manual flow: `yb.py --url` CLI, `termux/yb-job.sh`, `termux/termux-url-opener`,
  and the `android/` app (it calls `yb-job.sh <url> from-app`) must keep working unchanged.
- Autopilot jobs must go through the **same queue lock** (`$YB_DIR/.queue.lock`, flock) as manual shares.
- Never commit secrets (`client_secret.json`, `token.json`, `*.pickle`, keystores). The repo is **public**.
- Test what you can on the laptop (VPN must be off; YouTube bot-checks VPN/cloud IPs). Test uploads with
  `YB_PRIVACY=private` and delete the test videos afterwards, or ask the owner first. Don't spam the owner's channel.
- The owner only does the final phone steps. Give exact copy-paste commands.

## Owner settings: `autopilot/config.ini` (committed with safe placeholders; real values asked from the owner)

```ini
[autopilot]
keywords   = funny cat, desi comedy        ; comma separated niche searches
per_day    = 6                             ; YouTube API default quota ≈ 6 uploads/day
run_at     = 07:00                         ; local time the daily job starts
publish_at = 09:00, 11:00, 13:00, 15:00, 17:00, 19:00   ; one slot per upload (scheduled publishing)
max_age_days = 3                           ; only consider recent videos
max_duration = 180                         ; seconds (Shorts)
min_views  = 10000
hashtags   = #shorts #viral
title_suffix =                             ; e.g. " | MyChannel"
description_footer =                       ; e.g. links, appended to every description
```

## Components

1. **`yb.py` additions (backwards compatible)**
   - `--publish-at ISO8601` → upload as `privacyStatus=private` + `status.publishAt` (YouTube scheduled publish).
   - Optional `--title-template/--extra-tags/--description-footer`, or read from config, applied to metadata
     (title max 100 chars, no `<>`, tags total ≤ 450 chars). Add `#Shorts` when it's vertical and ≤ 180 s.
   - After a successful upload, append to `history.csv`: date, source_id, source_url, yt_video_id, title.
   - Duplicate guard: if `source_id` is already in history → print `[=] Already uploaded`, exit 0 (the manual flow
     gets this too, and `yb-job.sh` should notify "Already uploaded").
   - Count today's uploads (Pacific day, the API quota day) from history; if ≥ per_day → exit with code 3 and
     message "Daily limit reached".

2. **`autopilot/hunt.py`: trend hunter**
   - For each keyword: `yt-dlp` flat search (`ytsearchdate50:<kw>` and/or `ytsearch50:<kw> shorts`), then fetch full
     info only for candidates (keep requests low to avoid bot checks).
   - Filter: duration ≤ max_duration, uploaded within max_age_days, views ≥ min_views, not in history.
   - Score = views / hours since upload. Pick the top `per_day − already uploaded today`, de-duplicated across keywords.
   - Output a JSON list (id, url, title, score). `--dry-run` prints the table (laptop testing).

3. **`autopilot/run.sh`: the daily job**
   - `termux-wake-lock`; `pip install -U yt-dlp` (silent, daily auto-update); `hunt.py`; for each pick in order,
     assign the next `publish_at` slot (today; if the slot already passed → +1 day) and run the existing `yb-job.sh`
     path (or `yb.py` directly under the same flock) with `--publish-at`.
   - Stop on exit code 3 (daily limit) or `quotaExceeded`.
   - At the end: one `termux-notification` "Autopilot: 6 uploaded ✓ (2 skipped)" plus a log in `logs/autopilot-*.log`.
   - `termux-wake-unlock`.

4. **Scheduler (Termux)**
   - Prefer `cronie` (`pkg install cronie termux-services`, `sv-enable crond`) with a crontab line from `run_at`.
     Fallback: `termux-job-scheduler` (periodic) + a time check in run.sh.
   - Make it survive Termux restarts. Note in the guide: after a phone reboot, open Termux once (or Termux:Boot if
     the owner wants, optional).

5. **Phone migration (one-time, keeps credentials)**
   - The phone's `~/yb-sync` is a copied folder, not a git clone. Provide one command: `pkg install git`, clone the repo
     to `~/yb-sync-new`, move `client_secret.json`, `token.json`, `venv/`, `logs/` across, swap folders, recopy
     `~/bin/termux-url-opener`. After that, updates = `cd ~/yb-sync && git pull`.
   - `autopilot/setup.sh`: installs cronie/termux-services, writes the crontab from config.ini, runs a dry-run hunt and
     prints the picks.

## Owner's final steps (target)

1. Tell the session your keywords and hashtags (or edit `autopilot/config.ini`).
2. In Termux: paste the migration command, then `bash ~/yb-sync/autopilot/setup.sh`.
3. Leave the phone charging on Wi-Fi with the VPN off. Done. A nightly notification shows the result.

## Notes

- YouTube "reused content" policy: an auto re-upload channel is unlikely to be monetized. The owner knows; don't
  lecture, but keep a one-line note in the README.
- The quota day resets at midnight Pacific Time; schedule `run_at` after that (07:00 IST is fine).

## Progress

- Done in one session: yb.py (history, duplicate guard, daily limit, template, --publish-at), hunt.py, run.sh, setup.sh, README. Tested on the laptop (dry-run, guard, limit, fake run). Not yet run on the phone.
