"""
animation_generator.py
Animates each SDXL scene image into a short video clip using AnimateDiff.

AnimateDiff takes a static image + text prompt and generates ~3-4 seconds
of natural animation: animals breathing, moving, environment animating etc.

GPU requirement: NVIDIA 8GB+ VRAM
"""

import logging
import torch
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)

_animatediff_pipeline = None


def animate_scenes(image_paths: list[str], run_dir: Path, config: dict) -> list[str]:
    """
    Animate each scene image into a short MP4 clip.
    Returns list of clip paths in scene order.
    """
    anim_cfg = config.get("animatediff", {})
    frames = anim_cfg.get("num_frames", 24)       # 24 frames @ 8fps = ~3 seconds
    fps = anim_cfg.get("fps", 8)
    steps = anim_cfg.get("steps", 25)
    guidance = anim_cfg.get("guidance_scale", 7.5)

    clips_dir = run_dir / "clips"
    clips_dir.mkdir(exist_ok=True)
    clip_paths = []

    pipe = _load_animatediff_pipeline()

    for i, img_path in enumerate(image_paths):
        scene_num = i + 1
        log.info(f"  Animating scene {scene_num}/{len(image_paths)}...")

        # Build animation prompt — encourage gentle animal motion
        anim_prompt = (
            "smooth gentle animation, animal breathing and blinking, "
            "leaves rustling in breeze, soft lighting changes, "
            "high quality children's cartoon animation, fluid motion"
        )
        negative_prompt = (
            "static, frozen, ugly, deformed, scary, fast motion, "
            "camera shake, blurry, watermark, adult content"
        )

        # Load source image
        from PIL import Image
        source_image = Image.open(img_path).convert("RGB")

        # Generate animation frames
        output = pipe(
            prompt=anim_prompt,
            negative_prompt=negative_prompt,
            image=source_image,
            num_frames=frames,
            guidance_scale=guidance,
            num_inference_steps=steps,
        )

        frames_list = output.frames[0]  # list of PIL images

        # Save frames and encode to MP4 with FFmpeg
        frames_dir = clips_dir / f"scene_{scene_num:02d}_frames"
        frames_dir.mkdir(exist_ok=True)

        for j, frame in enumerate(frames_list):
            frame.save(str(frames_dir / f"frame_{j:04d}.png"))

        clip_path = clips_dir / f"scene_{scene_num:02d}.mp4"
        _frames_to_mp4(str(frames_dir), str(clip_path), fps)

        clip_paths.append(str(clip_path))
        log.info(f"  Clip saved: {clip_path.name} ({len(frames_list)} frames @ {fps}fps)")

    return clip_paths


def _frames_to_mp4(frames_dir: str, output_path: str, fps: int) -> None:
    """Use FFmpeg to encode PNG frames into an MP4 clip."""
    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(fps),
        "-i", f"{frames_dir}/frame_%04d.png",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "18",
        "-preset", "fast",
        output_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg frame encoding failed: {result.stderr[-500:]}")


def _load_animatediff_pipeline():
    """Load AnimateDiff img2video pipeline, cached after first load."""
    global _animatediff_pipeline

    if _animatediff_pipeline is None:
        log.info("  Loading AnimateDiff pipeline (first load — may take 2-3 minutes)...")

        try:
            # Try AnimateDiff v3 (img2video) — best quality
            from diffusers import AnimateDiffVideoToVideoImg2ImgPipeline, MotionAdapter
            from diffusers.utils import load_image

            adapter = MotionAdapter.from_pretrained(
                "guoyww/animatediff-motion-adapter-v1-5-3",
                torch_dtype=torch.float16,
            )

            from diffusers import AnimateDiffImg2VideoPipeline
            _animatediff_pipeline = AnimateDiffImg2VideoPipeline.from_pretrained(
                "SG161222/Realistic_Vision_V6.0_B1_noVAE",
                motion_adapter=adapter,
                torch_dtype=torch.float16,
            )

        except Exception:
            # Fall back to standard AnimateDiff with img conditioning
            log.warning("  AnimateDiff img2vid not available, using standard pipeline...")
            from diffusers import AnimateDiffPipeline, MotionAdapter, EulerDiscreteScheduler

            adapter = MotionAdapter.from_pretrained(
                "guoyww/animatediff-motion-adapter-v1-5-3",
                torch_dtype=torch.float16,
            )
            _animatediff_pipeline = AnimateDiffPipeline.from_pretrained(
                "emilianJR/epiCRealism",
                motion_adapter=adapter,
                torch_dtype=torch.float16,
            )
            _animatediff_pipeline.scheduler = EulerDiscreteScheduler.from_config(
                _animatediff_pipeline.scheduler.config,
                beta_schedule="linear",
            )

        _animatediff_pipeline.enable_vae_slicing()
        _animatediff_pipeline.enable_attention_slicing()
        _animatediff_pipeline.to("cuda")

        log.info("  AnimateDiff pipeline loaded on GPU.")

    return _animatediff_pipeline
