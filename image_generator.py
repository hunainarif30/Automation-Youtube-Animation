"""
image_generator.py
Generates one cartoon scene image per script scene using
Stable Diffusion XL running locally via the diffusers library.

GPU requirement: NVIDIA 8GB+ VRAM (RTX 3070 / 4060 or better recommended)
Model: stabilityai/stable-diffusion-xl-base-1.0
Optional refiner: stabilityai/stable-diffusion-xl-refiner-1.0
"""

import logging
import torch
from pathlib import Path

log = logging.getLogger(__name__)

# Module-level pipeline cache so we only load the model once per run
_sdxl_pipeline = None
_refiner_pipeline = None


def generate_scene_images(scenes: list[dict], run_dir: Path, config: dict) -> list[str]:
    """
    Generate one 1024x576 PNG image for each scene.
    Returns list of file paths in scene order.
    """
    sdxl_cfg = config.get("sdxl", {})
    use_refiner = sdxl_cfg.get("use_refiner", False)  # Refiner needs extra VRAM
    steps = sdxl_cfg.get("steps", 30)
    guidance = sdxl_cfg.get("guidance_scale", 7.5)
    art_style = sdxl_cfg.get("art_style", "Pixar 3D cartoon")

    pipe, refiner = _load_pipelines(use_refiner)

    images_dir = run_dir / "images"
    images_dir.mkdir(exist_ok=True)
    image_paths = []

    for scene in scenes:
        scene_id = scene["id"]
        prompt = scene["sdxl_prompt"]
        negative = scene.get("sdxl_negative_prompt",
            "ugly, deformed, scary, dark, violent, realistic photo, adult, watermark, blurry, nsfw")

        # Ensure art style is in every prompt
        if art_style.lower() not in prompt.lower():
            prompt = f"{prompt}, {art_style} style"

        log.info(f"  Generating image for scene {scene_id}/{len(scenes)}...")
        log.debug(f"  Prompt: {prompt[:120]}...")

        # Generate base image
        output = pipe(
            prompt=prompt,
            negative_prompt=negative,
            num_inference_steps=steps,
            guidance_scale=guidance,
            width=1024,
            height=576,   # 16:9 aspect ratio for YouTube
        )

        image = output.images[0]

        # Optionally refine (improves detail, costs ~2GB extra VRAM)
        if refiner:
            image = refiner(
                prompt=prompt,
                negative_prompt=negative,
                image=image,
                num_inference_steps=10,
                strength=0.3,
            ).images[0]

        img_path = images_dir / f"scene_{scene_id:02d}.png"
        image.save(str(img_path))
        image_paths.append(str(img_path))
        log.info(f"  Saved: {img_path.name}")

    return image_paths


def _load_pipelines(use_refiner: bool):
    """Load SDXL pipelines, caching them after first load."""
    global _sdxl_pipeline, _refiner_pipeline

    if _sdxl_pipeline is None:
        log.info("  Loading SDXL base model (first load — may take 1-2 minutes)...")
        from diffusers import StableDiffusionXLPipeline, StableDiffusionXLImg2ImgPipeline

        _sdxl_pipeline = StableDiffusionXLPipeline.from_pretrained(
            "stabilityai/stable-diffusion-xl-base-1.0",
            torch_dtype=torch.float16,
            variant="fp16",
            use_safetensors=True,
        )
        _sdxl_pipeline.to("cuda")
        _sdxl_pipeline.enable_attention_slicing()   # Saves VRAM
        log.info("  SDXL base model loaded on GPU.")

    if use_refiner and _refiner_pipeline is None:
        log.info("  Loading SDXL refiner...")
        from diffusers import StableDiffusionXLImg2ImgPipeline
        _refiner_pipeline = StableDiffusionXLImg2ImgPipeline.from_pretrained(
            "stabilityai/stable-diffusion-xl-refiner-1.0",
            torch_dtype=torch.float16,
            variant="fp16",
            use_safetensors=True,
        )
        _refiner_pipeline.to("cuda")
        log.info("  SDXL refiner loaded.")

    return _sdxl_pipeline, _refiner_pipeline if use_refiner else None
