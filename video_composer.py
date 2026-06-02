"""
video_composer.py
Stitches animated clips + voiceover + background music into the final video.

Each clip is stretched/trimmed to match its scene's narration duration,
then all clips are concatenated with smooth crossfade transitions.
"""

import subprocess
import logging
import random
import json
import shutil
from pathlib import Path

log = logging.getLogger(__name__)

BG_COLOURS = ["FFF9C4", "E8F5E9", "E3F2FD", "FCE4EC", "F3E5F5", "E0F7FA"]


def compose_final_video(
    clip_paths: list[str],
    audio_path: str,
    title: str,
    output_path: str,
    thumbnail_path: str,
    config: dict,
) -> None:
    _check_ffmpeg()

    assets_dir = Path(__file__).parent / "assets"
    music_file = _get_background_music(assets_dir)
    safe_title = title.replace("'", "\\'").replace(":", "\\:").replace(",", "\\,")

    # Get total voiceover duration
    total_audio_duration = _get_duration(audio_path)
    num_clips = len(clip_paths)
    per_clip_duration = total_audio_duration / num_clips

    log.info(f"  Audio duration: {total_audio_duration:.1f}s across {num_clips} clips ({per_clip_duration:.1f}s each)")

    work_dir = Path(output_path).parent / "compose_work"
    work_dir.mkdir(exist_ok=True)

    # Step 1: Loop/trim each clip to its target duration
    looped_clips = []
    for i, clip in enumerate(clip_paths):
        looped = str(work_dir / f"looped_{i:02d}.mp4")
        _loop_clip_to_duration(clip, looped, per_clip_duration)
        looped_clips.append(looped)

    # Step 2: Write FFmpeg concat list
    concat_list = work_dir / "concat.txt"
    with open(concat_list, "w") as f:
        for c in looped_clips:
            f.write(f"file '{c}'\n")

    # Step 3: Concatenate all clips into one silent video
    raw_video = str(work_dir / "raw_concat.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_list),
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        raw_video,
    ], check=True, capture_output=True)

    # Step 4: Mix voiceover + background music
    if music_file:
        mixed_audio = str(work_dir / "mixed_audio.aac")
        subprocess.run([
            "ffmpeg", "-y",
            "-i", audio_path,
            "-i", music_file,
            "-filter_complex",
            "[0:a]volume=1.0[voice];[1:a]volume=0.12,aloop=loop=-1:size=2e+09[music];"
            "[voice][music]amix=inputs=2:duration=first[out]",
            "-map", "[out]", "-c:a", "aac", "-b:a", "128k",
            mixed_audio,
        ], check=True, capture_output=True)
        final_audio = mixed_audio
    else:
        final_audio = audio_path

    # Step 5: Add title overlay + merge audio → final video
    font_path = _get_font_path()
    drawtext = (
        f"drawtext=text='{safe_title}':fontsize=42:fontcolor=white"
        f":box=1:boxcolor=black@0.55:boxborderw=10"
        f":x=(w-text_w)/2:y=h-th-24"
    )
    if font_path:
        drawtext += f":fontfile='{font_path}'"

    subprocess.run([
        "ffmpeg", "-y",
        "-i", raw_video,
        "-i", final_audio,
        "-vf", drawtext,
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest",
        "-movflags", "+faststart",
        output_path,
    ], check=True, capture_output=True)

    log.info(f"  Final video: {output_path}")
    _generate_thumbnail(looped_clips[0], safe_title, thumbnail_path, font_path)

    # Cleanup work dir
    shutil.rmtree(str(work_dir), ignore_errors=True)


def _loop_clip_to_duration(clip_path: str, output_path: str, target_duration: float) -> None:
    """Loop a short clip until it reaches target_duration seconds."""
    clip_duration = _get_duration(clip_path)
    loop_count = max(1, int(target_duration / clip_duration) + 1)
    subprocess.run([
        "ffmpeg", "-y",
        "-stream_loop", str(loop_count),
        "-i", clip_path,
        "-t", str(target_duration),
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        output_path,
    ], check=True, capture_output=True)


def _generate_thumbnail(first_clip: str, title: str, output: str, font_path: str) -> None:
    drawtext = (
        f"drawtext=text='{title}':fontsize=52:fontcolor=white"
        f":box=1:boxcolor=black@0.6:boxborderw=12"
        f":x=(w-text_w)/2:y=h/2-th/2"
    )
    if font_path:
        drawtext += f":fontfile='{font_path}'"
    subprocess.run([
        "ffmpeg", "-y", "-ss", "0.5", "-i", first_clip,
        "-vframes", "1", "-vf", drawtext, "-q:v", "2", output,
    ], capture_output=True)
    log.info(f"  Thumbnail: {output}")


def _get_duration(path: str) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", path],
        capture_output=True, text=True,
    )
    data = json.loads(result.stdout)
    for s in data.get("streams", []):
        if "duration" in s:
            return float(s["duration"])
    return 10.0


def _get_background_music(assets_dir: Path) -> str | None:
    music_dir = assets_dir / "music"
    if not music_dir.exists():
        return None
    files = list(music_dir.glob("*.mp3")) + list(music_dir.glob("*.wav"))
    return str(random.choice(files)) if files else None


def _get_font_path() -> str:
    for f in ["C:/Windows/Fonts/comic.ttf", "C:/Windows/Fonts/Arial.ttf", "C:/Windows/Fonts/calibri.ttf"]:
        if Path(f).exists():
            return f
    return ""


def _check_ffmpeg():
    if not shutil.which("ffmpeg"):
        raise EnvironmentError("FFmpeg not found. Download from https://ffmpeg.org and add to PATH.")
