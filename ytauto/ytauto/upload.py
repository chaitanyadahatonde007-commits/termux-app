"""Step 5: upload to YouTube via Data API v3 (resumable, OAuth device-friendly).

Termux has no browser handoff, so we use the console/manual OAuth flow: it
prints a URL, you open it on the phone, paste the code back.
"""
from __future__ import annotations

from pathlib import Path

from .util import Fail, dim, log, ok, warn

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.readonly"]


def _deps():
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
    except ModuleNotFoundError as e:
        raise Fail(
            "YouTube libraries missing. Run:\n"
            "  pip install google-api-python-client google-auth-oauthlib google-auth-httplib2"
        ) from e
    return Request, Credentials, InstalledAppFlow, build, MediaFileUpload


def get_service(cfg: dict):
    Request, Credentials, InstalledAppFlow, build, _ = _deps()
    yt = cfg["youtube"]
    secrets = Path(yt.get("client_secrets", "client_secret.json"))
    token = Path(yt.get("token_file", "token.json"))

    creds = None
    if token.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(token), SCOPES)
        except Exception:
            warn("token.json unreadable — re-authorising.")
            creds = None

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except Exception as e:
            warn(f"Token refresh failed ({e}); re-authorising.")
            creds = None

    if not creds or not creds.valid:
        if not secrets.exists():
            raise Fail(
                f"Missing {secrets}. Create an OAuth 'Desktop app' client in Google Cloud "
                "Console (enable YouTube Data API v3), download the JSON, and save it there."
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(secrets), SCOPES)
        # Google retired the copy-paste "oob" flow, so we run a tiny local
        # server. On a phone the browser is on the same device, so the
        # 127.0.0.1 redirect resolves fine.
        port = int(yt.get("oauth_port", 8080))
        print()
        log("A Google sign-in page is about to open.")
        dim(f"If it does not open, copy the URL printed below into your browser.")
        dim(f"Listening on http://127.0.0.1:{port} for the redirect.")
        try:
            creds = flow.run_local_server(
                port=port,
                open_browser=True,
                prompt="consent",
                access_type="offline",
                authorization_prompt_message="Open this URL to authorise:\n\n{url}\n",
                success_message="Authorised. You can close this tab and return to Termux.",
            )
        except OSError as e:
            raise Fail(
                f"Could not bind port {port} ({e}). Set youtube.oauth_port in config.json "
                "to a free port, e.g. 8765."
            ) from e
        token.write_text(creds.to_json(), encoding="utf-8")
        try:
            token.chmod(0o600)
        except OSError:
            pass
        ok(f"Saved credentials to {token}")

    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload(cfg: dict, video: str, meta: dict, thumbnail: str | None = None) -> str:
    _, _, _, _, MediaFileUpload = _deps()
    yt = cfg["youtube"]
    svc = get_service(cfg)

    body = {
        "snippet": {
            "title": meta["title"][:100],
            "description": meta["description"][:4900],
            "tags": meta.get("tags", [])[:15],
            "categoryId": str(yt.get("category_id", "27")),
        },
        "status": {
            "privacyStatus": yt.get("privacy", "private"),
            "selfDeclaredMadeForKids": bool(yt.get("made_for_kids", False)),
        },
    }
    if yt.get("publish_at"):
        body["status"]["privacyStatus"] = "private"
        body["status"]["publishAt"] = yt["publish_at"]

    log(f"Uploading: {body['snippet']['title']}")
    media = MediaFileUpload(video, chunksize=1024 * 1024 * 4, resumable=True,
                            mimetype="video/mp4")
    req = svc.videos().insert(part="snippet,status", body=body, media_body=media)

    response, last = None, -1
    while response is None:
        status, response = req.next_chunk()
        if status:
            pct = int(status.progress() * 100)
            if pct >= last + 10:
                dim(f"upload {pct}%")
                last = pct
    vid = response["id"]
    ok(f"Published → https://youtu.be/{vid}")

    if thumbnail and Path(thumbnail).exists():
        try:
            svc.thumbnails().set(videoId=vid, media_body=thumbnail).execute()
            ok("Thumbnail set")
        except Exception as e:
            warn(f"Thumbnail upload failed (needs a verified channel): {e}")
    return vid
