"""
script_generator.py
Uses Claude to write an original animal-themed kids story with detailed
image generation prompts for each scene.
"""

import re
import json
import logging
import anthropic

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a professional children's content writer and animation director
for educational animal videos aimed at ages 2-6. You create warm, engaging stories where
animals teach simple concepts (colors, numbers, shapes, emotions, nature facts, etc.).

Your scripts:
- Feature ONE main animal character (lion, elephant, rabbit, owl, bear, etc.)
- Use simple vocabulary a 3-year-old can understand
- Include repetition and gentle humour
- Teach exactly ONE concept clearly
- Run ~90-120 seconds as narration
- End with a positive message

For each scene you also write a detailed image generation prompt for Stable Diffusion XL
so every scene looks like a high-quality children's cartoon."""


def generate_script(video_data: dict, config: dict) -> dict:
    api_key = config["anthropic"]["api_key"]
    client = anthropic.Anthropic(api_key=api_key)

    art_style = config.get("sdxl", {}).get("art_style", "Pixar 3D cartoon")
    source_snippet = video_data["transcript"][:600]

    prompt = f"""Source video theme (for inspiration only — do NOT copy):
Title: "{video_data['title']}"
Excerpt: {source_snippet}

Create a completely ORIGINAL animal-themed kids educational video script inspired
only by the topic/theme above. Choose a fun animal character and a clear concept to teach.

Respond ONLY with valid JSON in this exact structure (no markdown, no extra text):
{{
  "title": "Catchy video title under 60 chars",
  "main_animal": "the animal character name, e.g. Leo the Lion",
  "concept_taught": "e.g. counting to 5, primary colors, big vs small",
  "narration_text": "Full continuous narration as the narrator speaks it. ~90-120 seconds at a slow reading pace. Use natural pauses (...) and enthusiasm (!). This is ONLY the spoken words.",
  "scenes": [
    {{
      "id": 1,
      "duration_seconds": 10,
      "narration_segment": "The exact portion of narration_text spoken during this scene",
      "scene_description": "Brief human-readable description of what happens",
      "sdxl_prompt": "Highly detailed {art_style} style image prompt for Stable Diffusion. Include: animal character appearance, action, environment, lighting, mood, color palette. Example: 'Leo the lion cub, fluffy golden fur, big curious brown eyes, sitting in a sunny meadow surrounded by red and yellow flowers, counting petals with his paw, {art_style}, soft warm lighting, vibrant colors, children's book illustration style, high quality, 4k'",
      "sdxl_negative_prompt": "ugly, deformed, scary, dark, violent, realistic photo, adult, watermark, blurry"
    }}
  ],
  "description": "YouTube description 2-3 sentences, SEO-friendly, mentions animal and concept",
  "tags": ["tag1", "tag2", "tag3", "tag4", "tag5", "tag6", "tag7", "tag8"]
}}

Generate 8 to 10 scenes. Make sure narration_segment fields together form the complete narration_text."""

    log.info("  Calling Claude API for animal story script...")
    message = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=2500,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = message.content[0].text.strip()
    raw = re.sub(r"^```json\s*", "", raw)
    raw = re.sub(r"```$", "", raw).strip()

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        log.error(f"JSON parse error: {e}\nRaw (first 500): {raw[:500]}")
        raise ValueError("Claude returned invalid JSON — see logs.")

    # Build full script text for logging/debugging
    scenes_text = "\n".join(
        f"  Scene {s['id']}: {s['scene_description']}\n"
        f"    Narration: {s['narration_segment']}\n"
        f"    SDXL: {s['sdxl_prompt'][:100]}..."
        for s in data["scenes"]
    )
    data["full_script"] = (
        f"TITLE: {data['title']}\n"
        f"ANIMAL: {data['main_animal']}\n"
        f"CONCEPT: {data['concept_taught']}\n\n"
        f"SCENES:\n{scenes_text}\n\n"
        f"FULL NARRATION:\n{data['narration_text']}\n"
    )

    # Append standard kids tags
    base_tags = ["kids", "children", "educational", "animals", "cartoon", "animated", "toddler", "preschool", "learning"]
    data["tags"] = list(dict.fromkeys(data["tags"] + base_tags))[:15]

    log.info(f"  Script ready: '{data['title']}' | {len(data['scenes'])} scenes | Animal: {data['main_animal']}")
    return data
