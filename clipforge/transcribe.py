from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass
class Word:
    start: float
    end: float
    text: str


@dataclass
class Segment:
    start: float
    end: float
    text: str
    words: list[Word]


def pick_device(requested: str = "auto") -> str:
    if requested and requested != "auto":
        return requested
    try:
        import ctranslate2

        if ctranslate2.get_cuda_device_count() > 0:
            return "cuda"
    except Exception:
        pass
    return "cpu"


def pick_compute_type(device: str) -> str:
    return "float16" if device == "cuda" else "int8"


def transcribe(
    audio: Path,
    model_size: str = "small",
    device: str = "auto",
    language: str | None = None,
    on_progress: Callable[[float], None] | None = None,
) -> tuple[list[Segment], dict]:
    from faster_whisper import WhisperModel

    dev = pick_device(device)
    model = WhisperModel(model_size, device=dev, compute_type=pick_compute_type(dev))

    raw, info = model.transcribe(
        str(audio),
        language=language or None,
        word_timestamps=True,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
        beam_size=5,
        condition_on_previous_text=False,
    )

    total = float(getattr(info, "duration", 0.0) or 0.0)
    segments: list[Segment] = []
    for seg in raw:
        text = (seg.text or "").strip()
        if not text:
            continue
        words = [
            Word(float(w.start), float(w.end), w.word.strip())
            for w in (seg.words or [])
            if w.word and w.word.strip()
        ]
        segments.append(Segment(float(seg.start), float(seg.end), text, words))
        if on_progress and total > 0:
            on_progress(min(0.99, float(seg.end) / total))

    meta = {"detected_language": getattr(info, "language", None), "duration": total, "device": dev}
    return segments, meta
