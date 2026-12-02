from __future__ import annotations

import shutil
from pathlib import Path

from .media import MediaError, duration, run

URL_PREFIXES = ("http://", "https://", "www.", "youtu.be")


def is_url(source: str) -> bool:
    return source.strip().lower().startswith(URL_PREFIXES)


def _filter_arg(path: Path) -> str:
    safe = str(path).replace("\\", "/").replace(":", r"\:")
    return f"ass='{safe}'"


def fetch(
    source: str,
    workdir: Path,
    cookies_from_browser: str | None = None,
    cookies_file: str | None = None,
) -> tuple[Path, str]:
    """Return (video path, title). Downloads URLs, copies local files."""
    source = source.strip()
    workdir.mkdir(parents=True, exist_ok=True)

    if not is_url(source):
        path = Path(source).expanduser()
        if not path.is_file():
            raise MediaError(f"file not found: {source}")
        return path, path.stem

    from yt_dlp import YoutubeDL

    outtmpl = str(workdir / "source.%(ext)s")
    opts = {
        "format": "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080]/bv*+ba/b",
        "merge_output_format": "mp4",
        "outtmpl": outtmpl,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "restrictfilenames": True,
        "overwrites": True,
    }
    if cookies_from_browser:
        opts["cookiesfrombrowser"] = (cookies_from_browser,)
    if cookies_file:
        opts["cookiefile"] = str(Path(cookies_file).expanduser())
    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(source, download=True)

    if info.get("_type") == "playlist" and info.get("entries"):
        info = info["entries"][0]

    prepared = Path(ydl.prepare_filename(info))
    if not prepared.exists():
        candidates = sorted(workdir.glob("source.*"))
        candidates = [c for c in candidates if c.suffix != ".part"]
        if not candidates:
            raise MediaError("download finished but no video file was produced")
        prepared = candidates[0]

    return prepared, str(info.get("title") or prepared.stem)


def render_clip(
    source: Path,
    out: Path,
    start: float,
    end: float,
    *,
    vertical: bool = False,
    crop_mode: str = "blur",
    ass_path: Path | None = None,
    width: int = 1080,
    crf: int = 20,
    preset: str = "veryfast",
) -> Path:
    from .media import ffmpeg

    start = max(0.0, start)
    length = max(0.2, end - start)
    seek_margin = min(2.0, start)

    out_w, out_h = (width, int(round(width * 16 / 9))) if vertical else (int(round(width * 16 / 9)), width)
    if vertical:
        if crop_mode == "crop":
            base = (
                f"[0:v]scale={out_w}:{out_h}:force_original_aspect_ratio=increase,"
                f"crop={out_w}:{out_h},setsar=1[base]"
            )
        else:
            base = (
                f"[0:v]split=2[bg][fg];"
                f"[bg]scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h},"
                f"boxblur=luma_radius=28:luma_power=2,setsar=1[bgb];"
                f"[fg]scale={out_w}:-2:force_original_aspect_ratio=decrease[fgs];"
                f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2[base]"
            )
    else:
        base = f"[0:v]scale={out_w}:{out_h}:force_original_aspect_ratio=decrease,pad={out_w}:{out_h}:(ow-iw)/2:(oh-ih)/2,setsar=1[base]"

    if ass_path is not None:
        graph = f"{base};[base]{_filter_arg(ass_path)}[v]"
    else:
        graph = f"{base};[base]null[v]"

    cmd = [
        ffmpeg(), "-y", "-v", "error",
        "-ss", f"{max(0.0, start - seek_margin):.3f}",
        "-i", str(source),
        "-ss", f"{seek_margin:.3f}",
        "-t", f"{length:.3f}",
        "-filter_complex", graph,
        "-map", "[v]", "-map", "0:a?",
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart",
        str(out),
    ]
    run(cmd)
    return out


def clean_workdir(path: Path) -> None:
    for pattern in ("source.*", "*.ass"):
        for file in path.glob(pattern):
            if file.is_file():
                file.unlink(missing_ok=True)
