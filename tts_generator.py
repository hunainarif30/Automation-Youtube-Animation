"""
tts_generator.py
Generates voiceover audio from the script using Coqui TTS (free, runs locally).
Falls back to pyttsx3 (Windows built-in) if Coqui is not installed.
"""

import logging
import subprocess
import sys
from pathlib import Path

log = logging.getLogger(__name__)


def generate_voiceover(text: str, output_path: str, config: dict) -> None:
    """
    Generate a WAV voiceover file from the given text.
    Tries Coqui TTS first, falls back to pyttsx3.
    """
    tts_engine = config.get("tts", {}).get("engine", "coqui")

    if tts_engine == "coqui":
        _generate_coqui(text, output_path, config)
    elif tts_engine == "pyttsx3":
        _generate_pyttsx3(text, output_path, config)
    elif tts_engine == "gtts":
        _generate_gtts(text, output_path, config)
    else:
        raise ValueError(f"Unknown TTS engine: {tts_engine}. Use 'coqui', 'pyttsx3', or 'gtts'.")

    log.info(f"  Voiceover generated: {output_path}")


def _generate_coqui(text: str, output_path: str, config: dict) -> None:
    """
    Use Coqui TTS (tts package) to generate audio.
    Model: tts_models/en/ljspeech/glow-tts — good quality, fast, free.
    For a child-friendlier voice try: tts_models/en/jenny/jenny
    """
    model = config.get("tts", {}).get("coqui_model", "tts_models/en/jenny/jenny")

    # Write text to a temp file to avoid shell escaping issues
    text_file = Path(output_path).parent / "narration_text.txt"
    text_file.write_text(text, encoding="utf-8")

    cmd = [
        sys.executable, "-m", "TTS",
        "--text", text,
        "--model_name", model,
        "--out_path", output_path,
    ]

    log.info(f"  Running Coqui TTS with model: {model}")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        log.warning(f"  Coqui TTS failed: {result.stderr[:300]}")
        log.warning("  Falling back to pyttsx3...")
        _generate_pyttsx3(text, output_path, config)
    else:
        text_file.unlink(missing_ok=True)


def _generate_pyttsx3(text: str, output_path: str, config: dict) -> None:
    """
    Use pyttsx3 (Windows SAPI voices) as fallback.
    Works offline, no API key needed.
    """
    try:
        import pyttsx3
    except ImportError:
        raise ImportError("pyttsx3 not installed. Run: pip install pyttsx3")

    engine = pyttsx3.init()

    # Adjust voice settings for a warmer, child-friendly delivery
    rate = config.get("tts", {}).get("rate", 150)  # words per minute (default 200 is too fast)
    volume = config.get("tts", {}).get("volume", 1.0)
    engine.setProperty("rate", rate)
    engine.setProperty("volume", volume)

    # Try to select a female voice (sounds friendlier for kids content)
    voices = engine.getProperty("voices")
    female_voice = next((v for v in voices if "female" in v.name.lower() or "zira" in v.name.lower()), None)
    if female_voice:
        engine.setProperty("voice", female_voice.id)
        log.info(f"  Using voice: {female_voice.name}")
    else:
        log.info(f"  Using default voice: {voices[0].name if voices else 'unknown'}")

    engine.save_to_file(text, output_path)
    engine.runAndWait()


def _generate_gtts(text: str, output_path: str, config: dict) -> None:
    """
    Use Google Text-to-Speech (gTTS) — requires internet, free tier.
    Produces MP3; we convert to WAV with ffmpeg.
    """
    try:
        from gtts import gTTS
    except ImportError:
        raise ImportError("gTTS not installed. Run: pip install gTTS")

    mp3_path = output_path.replace(".wav", ".mp3")
    tts = gTTS(text=text, lang="en", slow=False)
    tts.save(mp3_path)

    # Convert MP3 → WAV for SadTalker compatibility
    subprocess.run(
        ["ffmpeg", "-y", "-i", mp3_path, output_path],
        check=True, capture_output=True,
    )
    Path(mp3_path).unlink(missing_ok=True)
    log.info("  gTTS voiceover + WAV conversion done.")
