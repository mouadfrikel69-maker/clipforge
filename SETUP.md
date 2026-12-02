# ClipForge — setup guide

Follow these in order. Each step tells you what you should see before moving on.

Everything runs on your own computer. The only thing that goes over the internet is downloading the video and, on first use, the Whisper speech model.

---

## Step 0 — What you need

- A computer with **4 GB free RAM** (8 GB+ if you want the bigger models)
- **Python 3.9 or newer**
- An internet connection for the first run

A GPU is optional. Without one it still works, just slower — use the `tiny` or `base` model.

---

## Step 1 — Get the files onto your PC

Pick one route.

**Route A — build it on your own machine (easiest)**

In the ML AI Code desktop app, switch this chat from the cloud computer to **This PC**, then ask for the project again. The files are created directly on your computer and you skip Step 2's download.

**Route B — clone from GitHub**

1. On your PC, install [Git](https://git-scm.com/downloads) if you do not have it.
2. Open PowerShell and create the folder, then clone into it:

```powershell
mkdir C:\Users\qweer\Documents\clipforg -Force
cd C:\Users\qweer\Documents\clipforg
git clone https://github.com/mouadfrikel69-maker/clipforge.git .
```

3. Check the contents:

```powershell
dir
```

You should see `clipforge\`, `start.bat`, `start.sh`, `requirements.txt`, `README.md` and `SETUP.md`.

---

## Step 2 — Install Python

Check whether you already have it. In the terminal:

```bash
python --version
```

If that prints `Python 3.9` or higher, skip to Step 3. Otherwise:

- **Windows:** download from https://www.python.org/downloads/ and during install **tick "Add Python to PATH"**. This tick box matters — without it the launcher cannot find Python.
- **macOS:** `brew install python` (or download from python.org)
- **Linux:** `sudo apt install python3 python3-venv`

Reopen the terminal and run `python --version` again before continuing.

---

## Step 3 — Install ffmpeg

ffmpeg does the actual cutting and caption burning. ClipForge will not start without it.

**Windows**

```powershell
winget install Gyan.FFmpeg
```

Then **close and reopen the terminal** so it picks up the new PATH, and check:

```powershell
ffmpeg -version
```

You should see a version banner. If `winget` is not available, download a build from https://www.gyan.dev/ffmpeg/builds/, unzip it, and add its `bin` folder to your PATH.

**macOS**

```bash
brew install ffmpeg
```

**Linux**

```bash
sudo apt install ffmpeg
```

---

## Step 4 — Start ClipForge

**Windows:** double-click `start.bat`.

**macOS / Linux:** in the project folder run:

```bash
chmod +x start.sh   # first time only
./start.sh
```

What happens on the first run (this takes a few minutes — it is not stuck):

1. A `.venv` folder is created (a private Python environment for this tool).
2. Dependencies install: yt-dlp, faster-whisper, FastAPI.
3. Your browser opens at **http://127.0.0.1:8000**.

The terminal window stays open. That window *is* the app — closing it stops ClipForge. Later runs skip the installation step and start in a couple of seconds.

If the browser does not open by itself, visit http://127.0.0.1:8000 manually.

---

## Step 5 — Make your first clips

1. Paste a YouTube link into **Video link or local file path** (you can also paste a path like `C:\Videos\talk.mp4`).
2. Set **Clips** (how many), **Min/Max seconds**, and leave the model on `small`.
3. Press **Make clips**.

You will see progress: fetching → transcribing → scoring → rendering. A 10-minute video with the `small` model takes roughly 3–10 minutes on a laptop CPU; longer videos take longer.

When it finishes, clip cards appear with a player, a poster, the transcript of that clip, and why it was picked. **Download** saves the MP4.

Files also land on disk:

- Windows: `C:\Users\<you>\.clipforge\jobs\<job-name>\clips\`
- macOS / Linux: `~/.clipforge/jobs/<job-name>/clips/`

Each folder also has `transcript.json` (full transcript with word timings) and `manifest.json` (clip list, scores, reasons).

---

## Step 6 — Tune the results

- **Nothing good picked?** Raise **Min seconds** so it stops picking short fragments, or lower it if clips feel cut off.
- **Slow?** Switch the model to `base` or `tiny`. **Better accuracy?** `medium` (needs more RAM and time).
- **Not vertical?** Untick **Vertical 9:16**.
- **Hard crop instead of blurred bars?** Untick **Blurred background**.
- **Wrong language detected?** Pick it in **Language**. Hindi, English, Spanish and others are listed.

---

## Step 7 — Command line (optional)

The same tool works without the browser:

```bash
# Windows: activate the environment first
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

python -m clipforge "https://www.youtube.com/watch?v=..." -n 5
python -m clipforge "C:\Videos\talk.mp4" -n 8 --target-seconds 25 --model base
```

Flags: `-n/--count`, `--min-seconds`, `--max-seconds`, `--target-seconds`, `--model`, `--language`, `--horizontal`, `--no-captions`, `--crop blur|crop`.

---

## Troubleshooting

**"ffmpeg was not found"** — Step 3 was skipped, or you did not reopen the terminal after installing it. Open a new terminal and check `ffmpeg -version`.

**"Sign in to confirm you're not a bot"** — YouTube is challenging your connection. Tell ClipForge to use your browser's login:

```bash
python -m clipforge "URL" --cookies-from-browser chrome
```

Then log into YouTube in Chrome normally. `firefox`, `edge` and `brave` work too. For the web UI, set the environment variable before starting:

```powershell
set CLIPFORGE_COOKIES_FROM_BROWSER=chrome
start.bat
```

**Download suddenly fails on every video** — YouTube changed something. Update the downloader:

```powershell
.venv\Scripts\pip install -U yt-dlp
```

```bash
.venv/bin/pip install -U yt-dlp
```

**Captions are missing from the video** — your ffmpeg build has no `libass`. Use the gyan.dev Windows build or Homebrew on macOS.

**Very slow, fan loud** — that is the CPU running Whisper. Use `tiny`/`base`, or a shorter video.

**"No speech was found in this video"** — the audio is music-only or silent. Try a different video.

**Port 8000 already in use** — something else is running there. Start on another port: `python -m clipforge serve 8100`, then open http://127.0.0.1:8100.

---

## Optional: use your GPU

With an NVIDIA card and CUDA 12 installed, Whisper runs several times faster and `medium`/`large-v3` become practical. Install the CUDA libraries into the environment once:

```bash
.venv/bin/pip install nvidia-cublas-cu12 nvidia-cudnn-cu12
```

ClipForge detects the GPU automatically. If it crashes with a CUDA error, set `CLIPFORGE_DEVICE=cpu` and it falls back to the processor.

---

## Removing it

Delete the project folder, and delete the `C:\Users\<you>\.clipforge` folder (or `~/.clipforge`) to remove downloaded models and clips.
