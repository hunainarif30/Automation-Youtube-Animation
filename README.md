# 🦁 Kids Animal Video Pipeline

Automated pipeline that generates original animal-themed educational cartoon videos
for kids and uploads one to your YouTube channel every day — fully hands-off.

**How each video is made:**
1. Finds a random kids educational YouTube video for theme inspiration
2. Claude writes a completely original animal story script with per-scene image prompts
3. Coqui TTS narrates the script as a warm voiceover
4. Stable Diffusion XL generates a cartoon scene image for every scene
5. AnimateDiff animates each image into a 3-second clip (animals move, breathe, blink)
6. FFmpeg stitches clips + voiceover + music into a polished ~2-minute video
7. Uploads to your YouTube channel automatically

---

## 🖥️ System Requirements

| Component | Minimum | Recommended |
|---|---|---|
| GPU | NVIDIA 8GB VRAM | NVIDIA 10GB+ (RTX 3080 / 4070+) |
| RAM | 16 GB | 32 GB |
| Storage | 20 GB free | 50 GB (models are large) |
| OS | Windows 10/11 | Windows 11 |
| Python | 3.10 | 3.11 |

---

## 🚀 Setup Guide

### Step 1 — Install Python 3.11

Download from https://www.python.org/downloads/
During install, check **"Add Python to PATH"**

### Step 2 — Install CUDA Toolkit

AnimateDiff and SDXL need CUDA 12.1:
https://developer.nvidia.com/cuda-12-1-0-download-archive

### Step 3 — Install FFmpeg

1. Download from https://ffmpeg.org/download.html → Windows builds by BtbN
2. Extract to `C:\ffmpeg`
3. Add `C:\ffmpeg\bin` to System PATH:
   Win+R → `sysdm.cpl` → Advanced → Environment Variables → Path → New → `C:\ffmpeg\bin`
4. Test: open new CMD → `ffmpeg -version`

### Step 4 — Set up the pipeline

```cmd
cd C:\kids_video_pipeline

# Create virtual environment
python -m venv venv
venv\Scripts\activate

# Install PyTorch with CUDA 12.1 support (do this FIRST, separately)
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121

# Install all other dependencies
pip install -r requirements.txt
```

### Step 5 — Download AI models (automatic on first run)

The first time you run the pipeline, Hugging Face will automatically download:

| Model | Size | Purpose |
|---|---|---|
| `stabilityai/stable-diffusion-xl-base-1.0` | ~6.9 GB | Scene image generation |
| `guoyww/animatediff-motion-adapter-v1-5-3` | ~500 MB | Animation |
| `SG161222/Realistic_Vision_V6.0_B1_noVAE` | ~2 GB | Animation base |
| Coqui TTS jenny model | ~150 MB | Voiceover |

**Total: ~10 GB download on first run.** They are cached locally after that.

### Step 6 — Set up YouTube API

#### 6a. Create Google Cloud project
1. Go to https://console.cloud.google.com
2. New Project → name it `kids-video-pipeline`
3. Enable: **YouTube Data API v3**

#### 6b. API Key (for searching YouTube)
Credentials → Create Credentials → API Key → copy to `config.yaml`

#### 6c. OAuth credentials (for uploading to your channel)
Credentials → Create Credentials → OAuth 2.0 Client ID → Desktop app
→ Download JSON → rename to `youtube_client_secret.json` → place in `assets/`

### Step 7 — Configure

```cmd
copy config.yaml.example config.yaml
notepad config.yaml
```

Fill in:
- `anthropic.api_key` — from https://console.anthropic.com
- `youtube.api_key` — from Step 6b
- Leave everything else as default to start

### Step 8 — Test run

```cmd
venv\Scripts\activate
python pipeline.py
```

First run will:
- Open browser once for YouTube OAuth (never again after)
- Download AI models (~10 GB, one time only)
- Take **30-60 minutes** to generate the first video (model loading + 8-10 scenes × SDXL + AnimateDiff)

Subsequent daily runs: **~15-25 minutes** (models stay cached)

Check `logs/` for detailed progress. Check YouTube Studio for the uploaded video (as "unlisted" while testing).

### Step 9 — Schedule daily uploads

1. Win+R → `taskschd.msc`
2. Create Basic Task → name: `Kids Animal Video Pipeline`
3. Trigger: Daily → set time (e.g. 3:00 AM so it's done before morning)
4. Action: Start a program → browse to `run_pipeline.bat`
5. Start in: `C:\kids_video_pipeline`

> 💡 In Power Settings, set your PC to never sleep, or enable Wake Timers
> so it wakes at the scheduled time.

---

## 🎨 Customising the Animation Style

Edit `art_style` in `config.yaml` to change the look of every video:

| Style | Result |
|---|---|
| `"Pixar 3D cartoon"` | Glossy, rounded 3D characters |
| `"Disney 2D animation"` | Classic hand-drawn look |
| `"Studio Ghibli watercolor"` | Soft, painterly, dreamlike |
| `"cute chibi cartoon"` | Small round characters with big eyes |
| `"flat vector illustration"` | Bold colours, minimal shading |

---

## 📁 Project Structure

```
kids_video_pipeline/
├── pipeline.py              ← Run this (main orchestrator)
├── youtube_finder.py        ← Finds source videos for inspiration
├── script_generator.py      ← Claude: writes story + SDXL prompts
├── tts_generator.py         ← Coqui TTS voiceover
├── image_generator.py       ← SDXL: generates scene images
├── animation_generator.py   ← AnimateDiff: animates scenes
├── video_composer.py        ← FFmpeg: final video assembly
├── uploader.py              ← YouTube upload
├── config_loader.py         ← Config reader
├── config.yaml.example      ← Copy → config.yaml
├── requirements.txt         ← pip dependencies
├── run_pipeline.bat         ← Task Scheduler launcher
├── assets/
│   ├── music/               ← Add royalty-free .mp3 files here
│   ├── youtube_client_secret.json   ← You add this (Step 6c)
│   └── youtube_token.pickle         ← Auto-created after first OAuth
├── output/
│   └── YYYYMMDD_HHMMSS/
│       ├── script.txt
│       ├── voiceover.wav
│       ├── images/          ← SDXL scene images
│       ├── clips/           ← AnimateDiff video clips
│       ├── final_video.mp4
│       └── thumbnail.jpg
└── logs/
    └── pipeline_*.log
```

---

## 🎵 Background Music

Place royalty-free `.mp3` or `.wav` files in `assets/music/`. One is picked randomly each day.

Free kids music:
- https://pixabay.com/music/?genre=children
- https://freemusicarchive.org (filter: Children)
- https://www.bensound.com/royalty-free-music/children

---

## ⚡ Performance Tips

- **Out of VRAM?** Set `use_refiner: false` and reduce `steps` to 20
- **Too slow?** Lower `sdxl.steps` to 20 and `animatediff.num_frames` to 16
- **Better quality?** Set `use_refiner: true` (needs ~10GB VRAM), increase steps to 40
- **Change animal style?** Edit `art_style` in config.yaml

---

## 🐞 Troubleshooting

| Problem | Solution |
|---|---|
| CUDA out of memory | Lower `sdxl.steps`, set `use_refiner: false`, close other GPU apps |
| `ffmpeg not found` | Add `C:\ffmpeg\bin` to PATH, open new CMD |
| Models not downloading | Check internet; run `huggingface-cli login` if rate-limited |
| YouTube OAuth won't open | Run `python uploader.py` manually in CMD |
| AnimateDiff import error | `pip install diffusers --upgrade` |
| Poor animation quality | Increase `animatediff.num_frames` to 32, `steps` to 30 |
| Robotic voice | Switch `tts.engine` to `gtts` in config.yaml |

---

## ⚠️ Important Notes

- Keep `privacy_status: unlisted` while testing — change to `public` when satisfied
- Videos are marked **"Made for Kids"** automatically (COPPA compliance)
- Scripts are 100% AI-generated originals — no copyright issues
- YouTube free quota handles daily uploads comfortably
- Each run's files are saved in `output/` — clean this folder periodically
