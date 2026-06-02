"""
youtube_finder.py
Finds a random kids educational animated video and extracts its transcript.
"""

import random
import re
import logging
from googleapiclient.discovery import build
from youtube_transcript_api import YouTubeTranscriptApi, NoTranscriptFound, TranscriptsDisabled

log = logging.getLogger(__name__)

# Search queries rotated randomly to get variety
SEARCH_QUERIES = [
    "animated educational video for kids toddlers",
    "kids learning cartoon animals colors",
    "educational nursery rhymes animation",
    "kids science cartoon preschool",
    "animated story for children learning",
    "cartoon for kids alphabet numbers",
    "kids moral story animated short",
    "preschool learning video cartoon characters",
    "animated kids adventure learning",
    "funny educational cartoon toddlers",
]

# Channels known to publish good kids educational content (used to filter)
SAFE_CHANNEL_KEYWORDS = [
    "kids", "children", "baby", "toddler", "learn", "education",
    "nursery", "preschool", "cartoon", "animated", "junior",
]


def find_random_kids_video(config: dict) -> dict:
    """
    Search YouTube for a random kids animated video and return its transcript.
    Returns a dict with: title, channel, video_id, transcript, description
    """
    api_key = config["youtube"]["api_key"]
    youtube = build("youtube", "v3", developerKey=api_key)

    query = random.choice(SEARCH_QUERIES)
    log.info(f"  Searching YouTube: '{query}'")

    # Search for videos
    search_response = youtube.search().list(
        q=query,
        part="id,snippet",
        type="video",
        videoDuration="short",          # Under 4 minutes — good for kids
        videoCaption="closedCaption",   # Must have captions/transcript
        safeSearch="strict",            # Family safe
        maxResults=25,
        relevanceLanguage="en",
        order="relevance",
    ).execute()

    items = search_response.get("items", [])
    if not items:
        raise ValueError("No videos found in YouTube search.")

    # Shuffle so we get variety day to day
    random.shuffle(items)

    # Try each video until we find one with a usable transcript
    for item in items:
        video_id = item["id"]["videoId"]
        title = item["snippet"]["title"]
        channel = item["snippet"]["channelTitle"]
        description = item["snippet"]["description"]

        # Skip if channel doesn't seem kid-focused
        channel_lower = channel.lower()
        title_lower = title.lower()
        combined = channel_lower + " " + title_lower
        if not any(kw in combined for kw in SAFE_CHANNEL_KEYWORDS):
            log.debug(f"  Skipping (not kid-focused): {title}")
            continue

        # Try to get transcript
        transcript_text = _get_transcript(video_id)
        if not transcript_text:
            # Fall back to description
            if len(description) > 200:
                transcript_text = description
                log.info(f"  Using description as transcript for: {title}")
            else:
                log.debug(f"  Skipping (no transcript/description): {title}")
                continue

        return {
            "video_id": video_id,
            "title": title,
            "channel": channel,
            "description": description,
            "transcript": transcript_text,
            "url": f"https://www.youtube.com/watch?v={video_id}",
        }

    raise ValueError("Could not find a suitable video with transcript after checking all results.")


def _get_transcript(video_id: str) -> str | None:
    """Attempt to fetch transcript for a video. Returns None if unavailable."""
    try:
        transcript_list = YouTubeTranscriptApi.get_transcript(video_id, languages=["en"])
        # Combine all transcript segments into one string
        full_text = " ".join(segment["text"] for segment in transcript_list)
        # Clean up common artifacts
        full_text = re.sub(r"\[.*?\]", "", full_text)   # Remove [Music], [Applause] etc.
        full_text = re.sub(r"\s+", " ", full_text).strip()
        return full_text if len(full_text) > 100 else None
    except (NoTranscriptFound, TranscriptsDisabled):
        return None
    except Exception as e:
        log.debug(f"  Transcript fetch error for {video_id}: {e}")
        return None
