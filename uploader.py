"""
uploader.py
Uploads the final video to YouTube using the YouTube Data API v3.
Handles OAuth2 authentication with token caching.
"""

import logging
import pickle
from pathlib import Path

from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

log = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
TOKEN_FILE = Path(__file__).parent / "assets" / "youtube_token.pickle"
CREDENTIALS_FILE = Path(__file__).parent / "assets" / "youtube_client_secret.json"


def upload_to_youtube(
    video_path: str,
    thumbnail_path: str,
    title: str,
    description: str,
    tags: list[str],
    config: dict,
) -> str:
    """
    Upload video to YouTube. Returns the uploaded video ID.
    
    On first run: opens browser for OAuth2 consent.
    On subsequent runs: uses cached token automatically.
    """
    youtube = _get_youtube_client()

    # Truncate title to YouTube's 100-char limit
    title = title[:100]

    # Build full description with credit/disclaimer
    full_description = (
        f"{description}\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🌟 Subscribe for new videos every day!\n"
        "📚 Educational content for children ages 2-6\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "#kidslearning #educationalvideo #childrensanimation #preschool #toddlerlearning"
    )

    category_id = config.get("youtube", {}).get("category_id", "27")  # 27 = Education
    privacy = config.get("youtube", {}).get("privacy_status", "public")

    body = {
        "snippet": {
            "title": title,
            "description": full_description,
            "tags": tags,
            "categoryId": category_id,
            "defaultLanguage": "en",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": True,   # IMPORTANT: mark as made for kids (COPPA)
        },
    }

    media = MediaFileUpload(
        video_path,
        mimetype="video/mp4",
        resumable=True,
        chunksize=1024 * 1024 * 10,  # 10 MB chunks
    )

    log.info(f"  Uploading: '{title}'")
    log.info(f"  Privacy: {privacy}")

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            pct = int(status.progress() * 100)
            log.info(f"  Upload progress: {pct}%")

    video_id = response["id"]
    log.info(f"  Upload complete! Video ID: {video_id}")

    # Set thumbnail if available
    if Path(thumbnail_path).exists():
        try:
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(thumbnail_path, mimetype="image/jpeg"),
            ).execute()
            log.info("  Thumbnail set successfully.")
        except Exception as e:
            log.warning(f"  Thumbnail upload failed (non-critical): {e}")

    return video_id


def _get_youtube_client():
    """Get authenticated YouTube API client, using cached token if available."""
    creds = None
    TOKEN_FILE.parent.mkdir(exist_ok=True)

    # Load cached credentials
    if TOKEN_FILE.exists():
        with open(TOKEN_FILE, "rb") as f:
            creds = pickle.load(f)

    # Refresh or re-authenticate if needed
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            log.info("  Refreshing YouTube OAuth token...")
            creds.refresh(Request())
        else:
            if not CREDENTIALS_FILE.exists():
                raise FileNotFoundError(
                    f"YouTube OAuth credentials not found at: {CREDENTIALS_FILE}\n"
                    "See README.md for how to create and download your OAuth client secret."
                )
            log.info("  Opening browser for YouTube OAuth consent (first-time only)...")
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)

        # Cache the credentials
        with open(TOKEN_FILE, "wb") as f:
            pickle.dump(creds, f)
        log.info("  OAuth token cached for future runs.")

    return build("youtube", "v3", credentials=creds)
