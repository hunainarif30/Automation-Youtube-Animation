"""
Kids Video Pipeline - Main Orchestrator
Runs daily to find, rewrite, animate, and upload a kids animal video to YouTube.

Flow:
  1. Find a random kids educational YouTube video + extract transcript
  2. Claude rewrites it as an original animal-themed story with scene descriptions
  3. Coqui TTS generates voiceover narration
  4. SDXL generates a cartoon image for each scene
  5. AnimateDiff animates each image into a short clip
  6. FFmpeg stitches clips + voiceover + music into final video
  7. Upload to YouTube
"""

import sys
import logging
from datetime import datetime
from pathlib import Path

from youtube_finder import find_random_kids_video
from script_generator import generate_script
from tts_generator import generate_voiceover
from image_generator import generate_scene_images
from animation_generator import animate_scenes
from video_composer import compose_final_video
from uploader import upload_to_youtube
from config_loader import load_config

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)
log_file = LOG_DIR / f"pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger(__name__)

OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def run_pipeline():
    log.info("=" * 60)
    log.info("  KIDS ANIMAL VIDEO PIPELINE STARTED")
    log.info(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log.info("=" * 60)

    config = load_config()
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = OUTPUT_DIR / run_id
    run_dir.mkdir(exist_ok=True)

    try:
        # ── Step 1: Find source video ─────────────────────────────────────────
        log.info("STEP 1: Finding a random kids educational video...")
        video_data = find_random_kids_video(config)
        log.info(f"  Found: '{video_data['title']}' by {video_data['channel']}")

        # ── Step 2: Generate original animal script ───────────────────────────
        log.info("STEP 2: Generating original animal story script with Claude...")
        script_data = generate_script(video_data, config)
        (run_dir / "script.txt").write_text(script_data["full_script"], encoding="utf-8")
        log.info(f"  Title: '{script_data['title']}'")
        log.info(f"  Scenes: {len(script_data['scenes'])} scenes | Animal: {script_data['main_animal']}")

        # ── Step 3: Generate voiceover ────────────────────────────────────────
        log.info("STEP 3: Generating voiceover with Coqui TTS...")
        audio_path = str(run_dir / "voiceover.wav")
        generate_voiceover(script_data["narration_text"], audio_path, config)

        # ── Step 4: Generate scene images with SDXL ───────────────────────────
        log.info(f"STEP 4: Generating {len(script_data['scenes'])} scene images with SDXL...")
        image_paths = generate_scene_images(script_data["scenes"], run_dir, config)
        log.info(f"  Generated {len(image_paths)} images.")

        # ── Step 5: Animate each image with AnimateDiff ───────────────────────
        log.info("STEP 5: Animating scenes with AnimateDiff...")
        clip_paths = animate_scenes(image_paths, run_dir, config)
        log.info(f"  Generated {len(clip_paths)} animated clips.")

        # ── Step 6: Compose final video ───────────────────────────────────────
        log.info("STEP 6: Composing final video with FFmpeg...")
        final_video = str(run_dir / "final_video.mp4")
        thumbnail = str(run_dir / "thumbnail.jpg")
        compose_final_video(
            clip_paths=clip_paths,
            audio_path=audio_path,
            title=script_data["title"],
            output_path=final_video,
            thumbnail_path=thumbnail,
            config=config,
        )

        # ── Step 7: Upload to YouTube ─────────────────────────────────────────
        log.info("STEP 7: Uploading to YouTube...")
        video_id = upload_to_youtube(
            video_path=final_video,
            thumbnail_path=thumbnail,
            title=script_data["title"],
            description=script_data["description"],
            tags=script_data["tags"],
            config=config,
        )
        log.info(f"  Live at: https://www.youtube.com/watch?v={video_id}")

        log.info("=" * 60)
        log.info("  PIPELINE COMPLETED SUCCESSFULLY")
        log.info("=" * 60)
        return True

    except Exception as e:
        log.error(f"PIPELINE FAILED: {e}", exc_info=True)
        return False


if __name__ == "__main__":
    success = run_pipeline()
    sys.exit(0 if success else 1)
