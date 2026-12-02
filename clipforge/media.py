from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np

INSTALL_HINT = (
    "ffmpeg was not found on PATH. Install it and restart the app:\n"
    "  Windows: winget install Gyan.FFmpeg\n"
    "  macOS:   brew install ffmpeg\n"
    "  Linux:   sudo apt install ffmpeg"
)


class MediaError(RuntimeError):
    pass


def ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise MediaError(INSTALL_HINT)
    return exe


def ffprobe() -> str:
    exe = shutil.which("ffprobe")
    if not exe:
        raise MediaError(INSTALL_HINT)
    return exe


def run(cmd: list[str], timeout: int | None = None) -> str:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        tail = "\n".join((proc.stderr or "").strip().splitlines()[-8:])
        raise MediaError(f"command failed: {' '.join(cmd[:5])} ...\n{tail}")
    return proc.stdout


def probe(path: Path) -> dict:
    out = run([ffprobe(), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)])
    return json.loads(out or "{}")


def duration(path: Path) -> float:
    info = probe(path)
    try:
        return float(info["format"]["duration"])
    except (KeyError, TypeError, ValueError):
        return 0.0


def has_audio(path: Path) -> bool:
    return any(s.get("codec_type") == "audio" for s in probe(path).get("streams", []))


def extract_audio(path: Path, out: Path, sr: int = 16000) -> Path:
    run([ffmpeg(), "-y", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(out)])
    return out


def decode_mono(path: Path, sr: int = 16000) -> np.ndarray:
    proc = subprocess.run(
        [ffmpeg(), "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True,
    )
    if proc.returncode != 0:
        raise MediaError("could not decode audio track")
    return np.frombuffer(proc.stdout, dtype=np.float32)


def loudness_per_second(path: Path, sr: int = 16000) -> np.ndarray:
    audio = decode_mono(path, sr)
    if audio.size == 0:
        return np.zeros(0, dtype=np.float32)
    frames = max(1, sr // 2)
    blocks = audio[: audio.size - audio.size % frames].reshape(-1, frames)
    if blocks.size == 0:
        return np.zeros(0, dtype=np.float32)
    rms = np.sqrt(np.mean(blocks.astype(np.float64) ** 2, axis=1))
    return (20 * np.log10(np.maximum(rms, 1e-6))).astype(np.float32)


def poster(video: Path, out: Path, at: float, width: int = 480) -> Path:
    run([ffmpeg(), "-y", "-v", "error", "-ss", f"{max(0.0, at):.3f}", "-i", str(video), "-frames:v", "1",
         "-vf", f"scale={width}:-2", "-q:v", "4", str(out)])
    return out
