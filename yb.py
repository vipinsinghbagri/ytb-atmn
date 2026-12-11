#!/usr/bin/env python3
"""YB-Sync: download a video with yt-dlp and upload it to YouTube.

Usage:
    python3 yb.py --url "<video link>"
    python3 yb.py --url "<video link>" --no-upload   # download only (for testing)

Optional environment variables:
    YB_MAX_HEIGHT   max video height to download (default 1080)
    YB_PRIVACY      public | unlisted | private (default public)
    YB_CATEGORY_ID  YouTube category id (default 24 = Entertainment)
"""
import argparse
import os
import shutil
import sys
import tempfile

import yt_dlp
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# All paths are relative to this file, so it works no matter where it is run from
# (needed for the Termux share hook).
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
CLIENT_SECRET_FILE = os.path.join(BASE_DIR, "client_secret.json")
TOKEN_FILE = os.path.join(BASE_DIR, "token.json")
TEMP_DIR = os.path.join(BASE_DIR, ".tmp_store")

MAX_HEIGHT = int(os.environ.get("YB_MAX_HEIGHT", "1080"))
PRIVACY = os.environ.get("YB_PRIVACY", "public")
CATEGORY_ID = os.environ.get("YB_CATEGORY_ID", "24")

VIDEO_EXTS = (".mp4", ".mkv", ".webm", ".mov")
THUMB_EXTS = (".jpg", ".jpeg", ".png")


# ---------------------------------------------------------------- auth

def _save_token(creds):
    tmp = TOKEN_FILE + ".tmp"
    with open(tmp, "w") as f:
        f.write(creds.to_json())
    os.replace(tmp, TOKEN_FILE)


def get_authenticated_service():
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if creds and not creds.valid and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            _save_token(creds)
        except RefreshError as e:
            print(f"[-] Saved login was rejected by Google: {e}")
            creds = None

    if not creds or not creds.valid:
        if not os.path.exists(CLIENT_SECRET_FILE):
            raise FileNotFoundError(f"'client_secret.json' missing in {BASE_DIR}")
        print("[*] Opening browser for Google login...")
        flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_FILE, SCOPES)
        creds = flow.run_local_server(port=0)
        _save_token(creds)

    return build("youtube", "v3", credentials=creds)


# ---------------------------------------------------------------- download

def _clean_text(text):
    # YouTube rejects titles/descriptions containing '<' or '>'.
    return (text or "").replace("<", "").replace(">", "").strip()


def _limit_tags(tags, max_total=450):
    out, total = [], 0
    for tag in tags or []:
        tag = _clean_text(tag)
        if not tag:
            continue
        total += len(tag) + 1
        if total > max_total:
            break
        out.append(tag)
    return out


def download_video(url, job_dir):
    """Download video + thumbnail into job_dir. Returns (video_path, metadata)."""
    h = MAX_HEIGHT
    ydl_opts = {
        "format": f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best",
        "outtmpl": os.path.join(job_dir, "media.%(ext)s"),
        "merge_output_format": "mp4",
        "writethumbnail": True,
        # YouTube thumbnails come as .webp, which the upload API rejects -> convert to jpg.
        "postprocessors": [
            {"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"}
        ],
        "noplaylist": True,
        # YouTube needs a JS runtime; use whichever is installed (node on Termux/laptop).
        "js_runtimes": {"deno": {}, "node": {}},
        "quiet": False,
    }

    print(f"[*] Downloading (max {h}p): {url}")
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)

    files = [os.path.join(job_dir, f) for f in os.listdir(job_dir)]
    videos = [f for f in files if f.lower().endswith(VIDEO_EXTS)]
    thumbs = [f for f in files if f.lower().endswith(THUMB_EXTS)]
    if not videos:
        raise RuntimeError("Download finished but no video file was found")
    video_path = max(videos, key=os.path.getsize)

    metadata = {
        "title": _clean_text(info.get("title"))[:100] or "Untitled",
        "description": _clean_text(info.get("description"))[:5000],
        "tags": _limit_tags(info.get("tags")),
        "thumbnail_path": thumbs[0] if thumbs else None,
    }
    size_mb = os.path.getsize(video_path) / (1024 * 1024)
    print(f"[+] Download complete: {os.path.basename(video_path)} ({size_mb:.1f} MB)")
    return video_path, metadata


# ---------------------------------------------------------------- upload

def upload_to_youtube(youtube, file_path, metadata):
    """Upload the video. Returns the new video id."""
    print(f"[*] Uploading to YouTube as {PRIVACY}...")
    body = {
        "snippet": {
            "title": metadata["title"],
            "description": metadata["description"],
            "tags": metadata["tags"],
            "categoryId": CATEGORY_ID,
        },
        "status": {"privacyStatus": PRIVACY},
    }
    media = MediaFileUpload(file_path, chunksize=-1, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"[~] Upload progress: {int(status.progress() * 100)}%")

    video_id = response["id"]
    print(f"[+] Upload successful: https://youtu.be/{video_id}")

    thumb = metadata.get("thumbnail_path")
    if thumb and os.path.exists(thumb):
        try:
            youtube.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(thumb)).execute()
            print("[+] Thumbnail set")
        except Exception as e:  # e.g. channel not verified for custom thumbnails
            print(f"[-] Warning: could not set thumbnail: {e}")
    return video_id


# ---------------------------------------------------------------- job

def run_job(url, upload=True):
    """Full pipeline for one link. Each job gets its own temp folder."""
    os.makedirs(TEMP_DIR, exist_ok=True)
    job_dir = tempfile.mkdtemp(prefix="job_", dir=TEMP_DIR)
    keep = not upload
    try:
        # Log in first so a bad login fails fast, before spending data on the download.
        youtube = get_authenticated_service() if upload else None
        video_path, metadata = download_video(url, job_dir)
        if not upload:
            print(f"[*] --no-upload: files kept in {job_dir}")
            return None
        return upload_to_youtube(youtube, video_path, metadata)
    except BaseException:
        keep = False
        raise
    finally:
        if not keep:
            shutil.rmtree(job_dir, ignore_errors=True)
            print("[*] Temp files removed")


def main():
    parser = argparse.ArgumentParser(description="YB-Sync CLI Automator")
    parser.add_argument("--url", required=True, help="Video URL to download and upload")
    parser.add_argument("--no-upload", action="store_true", help="Only download, keep the files")
    args = parser.parse_args()

    try:
        run_job(args.url, upload=not args.no_upload)
    except Exception as e:
        print(f"[-] Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
