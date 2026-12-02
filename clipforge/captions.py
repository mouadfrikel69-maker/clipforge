from __future__ import annotations

import math
from pathlib import Path

from .transcribe import Word

MAX_WORDS = 5
MAX_CHARS = 34
MAX_GAP = 1.0
MAX_LINE_SECONDS = 4.5


def _ts(seconds: float) -> str:
    seconds = max(0.0, seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _escape(text: str) -> str:
    return text.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def _chunks(words: list[Word]) -> list[list[Word]]:
    chunks: list[list[Word]] = []
    current: list[Word] = []
    for word in words:
        candidate = current + [word]
        chars = len(" ".join(w.text for w in candidate))
        span = candidate[-1].end - candidate[0].start
        gap = word.start - current[-1].end if current else 0.0
        breaks = bool(current) and (chars > MAX_CHARS or len(candidate) > MAX_WORDS or gap > MAX_GAP or span > MAX_LINE_SECONDS)
        if breaks:
            chunks.append(current)
            current = [word]
        elif current and current[-1].text[-1:] in ".!?":
            current.append(word)
            chunks.append(current)
            current = []
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


def build_ass(
    words: list[Word],
    clip_start: float,
    clip_end: float,
    out_path: Path,
    *,
    width: int = 1920,
    height: int = 1080,
    vertical: bool = False,
    font: str = "Arial",
) -> Path:
    words = [w for w in words if w.end > clip_start and w.start < clip_end]
    size = int(width * (0.062 if vertical else 0.055))
    margin_v = int(height * (0.18 if vertical else 0.07))
    outline = max(2, int(size * 0.07))

    header = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Caption,{font},{size},&H0000D7FF,&H00FFFFFF,&H00141414,&H80000000,"
        f"-1,0,0,0,100,100,0,0,1,{outline},1,2,40,40,{margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    lines = []
    for chunk in _chunks(words):
        start = chunk[0].start - clip_start
        end = chunk[-1].end - clip_start
        if end <= start:
            end = start + 0.3
        parts = []
        for word in chunk:
            cs = max(6, int(round((word.end - word.start) * 100)))
            parts.append(r"{\kf%d}%s" % (cs, _escape(word.text)))
        text = "".join(parts)
        lines.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},Caption,,0,0,0,,{text}")

    out_path.write_text("\n".join(header + lines) + "\n", encoding="utf-8")
    return out_path
