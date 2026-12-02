# ClipForge

Turn a long video into short clips, on your own machine. Paste a YouTube link (or a file path), pick how many clips you want, and get vertical 9:16 MP4s with burned-in captions, ready for Shorts, Reels and TikTok.

No accounts, no uploads, no per-clip fees. Everything runs locally: `yt-dlp` downloads, Whisper transcribes, ffmpeg cuts.

New here? Follow [SETUP.md](SETUP.md) for a numbered install-and-run guide.

## What it actually does

1. Downloads the video (or reads a local file).
2. Transcribes it with faster-whisper, keeping word-level timings.
3. Groups the transcript into sentences and scores every candidate window (15–60s) on speech density, opening hook, keyword salience, audio energy and whether the thought is complete.
4. Picks the best non-overlapping windows and renders each one with ffmpeg: 1080×1920, blurred background framing (or hard crop), word-by-word karaoke captions.

The scoring is heuristic, not magic — it favours dense, self-contained moments that start with a hook. You always get the transcript of each clip, so you can eyeball why it was picked.

## Requirements

- Python 3.9+
- ffmpeg on your PATH
  - Windows: `winget install Gyan.FFmpeg`
  - macOS: `brew install ffmpeg`
  - Linux: `sudo apt install ffmpeg`

A GPU is optional. On CPU, use the `tiny`/`base`/`small` model (roughly 1–3× realtime for `small`). With an NVIDIA GPU + CUDA, `medium` and `large-v3` become practical.

## Run it

Windows: double-click `start.bat`.

macOS / Linux:

```bash
chmod +x start.sh
./start.sh
```

First run creates `.venv` and installs dependencies (a few minutes, mostly PyPI + the Whisper model on first transcription). Then your browser opens at http://127.0.0.1:8000.

## Command line

The web UI is optional — the CLI does the same thing:

```bash
python -m clipforge "https://youtube.com/watch?v=..." -n 5
python -m clipforge "/path/to/talk.mp4" -n 8 --target-seconds 25
python -m clipforge URL --horizontal --no-captions --model medium --language hi
```

Useful flags: `-n/--count`, `--min-seconds`, `--max-seconds`, `--target-seconds`, `--model`, `--language`, `--horizontal`, `--no-captions`, `--crop blur|crop`, `--cookies-from-browser chrome`.

Clips land in `~/.clipforge/jobs/<job-name>/clips/` along with `transcript.json` and `manifest.json`. Set `CLIPFORGE_HOME` to put them somewhere else.

## Tuning the model

`CLIPFORGE_MODEL=base` and `CLIPFORGE_DEVICE=cuda` are read at startup, or pick them in the UI per run. `large-v3` on CPU is slow but works.

## How the highlight score works

Each candidate window gets a weighted score (`clipforge/highlights.py`):

| Signal | Weight | What it rewards |
|---|---|---|
| density | 0.30 | words per second — talking, not dead air |
| hook | 0.24 | questions, "the biggest…", "turns out…", numbers |
| salience | 0.16 | rare content words over filler |
| completeness | 0.14 | ends on a finished sentence |
| energy | 0.10 | louder-than-average delivery |
| fit | 0.06 | closer to your target length |

Edit `WEIGHTS` or `HOOK_PATTERNS` to change what gets picked.

## Troubleshooting

- **"ffmpeg was not found"** — install it, then restart the launcher (a fresh terminal is needed so PATH refreshes).
- **"Sign in to confirm you're not a bot"** — YouTube is challenging your IP. Tell it to use your browser's login: `python -m clipforge URL --cookies-from-browser chrome` (also `firefox`, `edge`, `brave`). For the web UI, start it with `CLIPFORGE_COOKIES_FROM_BROWSER=chrome` set in the environment (Windows: `set CLIPFORGE_COOKIES_FROM_BROWSER=chrome` before `start.bat`).
- **Download fails** — update the downloader: `.venv/bin/pip install -U yt-dlp` (`\.venv\Scripts\pip` on Windows). YouTube breaks things often; yt-dlp ships fixes fast.
- **Very slow on CPU** — drop to `--model base` or `tiny`.
- **Captions missing** — your ffmpeg build lacks libass; use a standard build (gyan.dev or Homebrew).

## Fair use

Downloading videos you do not own or hold rights to may break YouTube's terms and copyright law. Use it on your own uploads or content you are licensed to reuse.
