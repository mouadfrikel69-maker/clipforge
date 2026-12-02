from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from .captions import build_ass
from .highlights import select_clips
from .media import duration, extract_audio, loudness_per_second, poster
from .render import fetch, render_clip
from .transcribe import Word, transcribe

from . import config

Progress = Callable[[float, str], None]


@dataclass
class Options:
    source: str
    count: int = 5
    min_seconds: float = 15.0
    max_seconds: float = 60.0
    target_seconds: float = 40.0
    vertical: bool = True
    captions: bool = True
    model: str = "small"
    language: str | None = None
    crop_mode: str = "blur"
    width: int = 1080
    cookies_from_browser: str | None = None
    cookies_file: str | None = None

    def normalised(self) -> "Options":
        opts = Options(**asdict(self))
        opts.count = max(1, min(int(opts.count), 20))
        opts.min_seconds = max(3.0, float(opts.min_seconds))
        opts.max_seconds = min(60.0, max(opts.min_seconds + 1.0, float(opts.max_seconds)))
        opts.target_seconds = max(opts.min_seconds, min(opts.target_seconds, opts.max_seconds))
        opts.source = opts.source.strip()
        return opts


@dataclass
class ClipResult:
    index: int
    file: str
    poster: str | None
    start: float
    end: float
    duration: float
    score: float
    reason: str
    text: str


@dataclass
class JobResult:
    title: str
    source: str
    source_duration: float
    language: str | None
    clips: list[ClipResult] = field(default_factory=list)
    workdir: str = ""
    created: str = ""
    vertical: bool = True


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]
    return slug or "job"


def _words_between(segments, start: float, end: float) -> list[Word]:
    return [w for seg in segments for w in seg.words if w.end > start and w.start < end]


def run_job(opts: Options, workdir: Path, on_progress: Progress | None = None) -> JobResult:
    def report(value: float, message: str) -> None:
        if on_progress:
            on_progress(max(0.0, min(1.0, value)), message)

    opts = opts.normalised()
    workdir.mkdir(parents=True, exist_ok=True)
    clips_dir = workdir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    report(0.02, "Fetching video")
    video, title = fetch(
        opts.source,
        workdir,
        cookies_from_browser=opts.cookies_from_browser,
        cookies_file=opts.cookies_file,
    )
    total = duration(video)
    report(0.08, f"Video ready ({total / 60:.1f} min)")

    audio = extract_audio(video, workdir / "audio.wav")
    report(0.12, f"Transcribing with {opts.model}")

    segments, meta = transcribe(
        audio,
        model_size=opts.model,
        device=config.DEFAULT_DEVICE,
        on_progress=lambda p: report(0.12 + p * 0.48, "Transcribing"),
        language=opts.language,
    )
    if not segments:
        raise RuntimeError("no speech was found in this video")

    (workdir / "transcript.json").write_text(
        json.dumps(
            {
                "language": meta.get("detected_language"),
                "segments": [
                    {"start": s.start, "end": s.end, "text": s.text,
                     "words": [asdict(w) for w in s.words]}
                    for s in segments
                ],
            },
            indent=1,
        ),
        encoding="utf-8",
    )

    report(0.62, "Scoring highlights")
    loudness = loudness_per_second(audio)
    clips = select_clips(
        segments,
        loudness,
        count=opts.count,
        min_seconds=opts.min_seconds,
        max_seconds=opts.max_seconds,
        target_seconds=opts.target_seconds,
    )
    if not clips:
        raise RuntimeError("could not find a usable clip; try a shorter minimum length")

    (workdir / "audio.wav").unlink(missing_ok=True)

    result = JobResult(
        title=title,
        source=opts.source,
        source_duration=round(total, 2),
        language=meta.get("detected_language"),
        workdir=str(workdir),
        created=time.strftime("%Y-%m-%d %H:%M:%S"),
        vertical=opts.vertical,
    )

    span = 0.32 / max(1, len(clips))
    for i, clip in enumerate(clips, start=1):
        base = 0.64 + span * (i - 1)
        report(base, f"Rendering clip {i}/{len(clips)}")

        name = f"clip-{i:02d}"
        ass_path = None
        if opts.captions:
            words = _words_between(segments, clip.start, clip.end)
            if words:
                height = int(round(opts.width * (16 / 9 if opts.vertical else 9 / 16)))
                ass_path = build_ass(
                    words, clip.start, clip.end, workdir / f"{name}.ass",
                    width=opts.width, height=height, vertical=opts.vertical,
                )

        out = clips_dir / f"{name}.mp4"
        render_clip(
            video, out, clip.start, clip.end,
            vertical=opts.vertical, crop_mode=opts.crop_mode,
            ass_path=ass_path, width=opts.width,
        )
        thumb = clips_dir / f"{name}.jpg"
        try:
            poster(out, thumb, at=(clip.end - clip.start) / 2)
        except Exception:
            thumb = None

        result.clips.append(
            ClipResult(
                index=i,
                file=f"clips/{name}.mp4",
                poster=f"clips/{name}.jpg" if thumb else None,
                start=round(clip.start, 2),
                end=round(clip.end, 2),
                duration=clip.duration,
                score=clip.score,
                reason=clip.reason,
                text=clip.text,
            )
        )

    (workdir / "manifest.json").write_text(json.dumps(asdict(result), indent=2), encoding="utf-8")
    report(1.0, f"Done: {len(result.clips)} clips")
    return result
