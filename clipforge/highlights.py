from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Iterable

import numpy as np

from .transcribe import Segment, Word

HOOK_PATTERNS = [
    (r"\b(why|how|what)\b[^?]*\?", 1.0, "opens with a question"),
    (r"\b(here'?s|this is) (how|why|the|what)\b", 0.9, "promises an explanation"),
    (r"\b(the (biggest|worst|best|only|real|main))\b", 0.9, "names the big thing"),
    (r"\b(i (learned|realised|realized|discovered|found)|the thing is|turns out)\b", 0.8, "personal discovery"),
    (r"\b(nobody|everyone|never|always|most people)\b", 0.7, "contrarian claim"),
    (r"\b(secret|mistake|truth|problem|reason|lesson|mistake)\b", 0.7, "names a hook word"),
    (r"\b\d+ ?(%|percent|x|times|dollars|rupees|million|billion|thousand)\b", 0.6, "concrete number"),
]

WEIGHTS = {"density": 0.30, "hook": 0.24, "salience": 0.16, "completeness": 0.14, "energy": 0.10, "fit": 0.06}

STOPWORDS = set(
    "the a an and or but if then than that this these those i you he she it we they me him her us them "
    "is are was were be been being do does did doing have has had having will would can could should may "
    "might must of in on at to for with from by about as into over after before between out up down so "
    "just very really not no yes ok okay like what when where who how why there here my your our their "
    "his its get got go going went come came know think say said thing things want need make made".split()
)

TERMINAL = re.compile(r"[.!?][\"')\]]?$")


@dataclass
class Sentence:
    start: float
    end: float
    text: str
    words: list[Word]


@dataclass
class Clip:
    start: float
    end: float
    text: str
    score: float
    reason: str

    @property
    def duration(self) -> float:
        return round(self.end - self.start, 2)


def sentence_units(segments: Iterable[Segment]) -> list[Sentence]:
    units: list[Sentence] = []
    buf: list[Segment] = []

    def flush() -> Sentence | None:
        if not buf:
            return None
        words = [w for seg in buf for w in seg.words]
        text = " ".join(seg.text.strip() for seg in buf).strip()
        if not text:
            return None
        return Sentence(buf[0].start, buf[-1].end, text, words)

    for seg in segments:
        buf.append(seg)
        text = " ".join(s.text.strip() for s in buf).strip()
        dur = buf[-1].end - buf[0].start
        if (TERMINAL.search(text) and dur >= 1.0) or dur >= 15.0:
            unit = flush()
            if unit:
                units.append(unit)
            buf = []
    unit = flush()
    if unit:
        units.append(unit)
    return units


def _content_words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z']{3,}", text.lower()) if w not in STOPWORDS]


def _normalise(values: list[float]) -> list[float]:
    if not values:
        return []
    lo, hi = min(values), max(values)
    if hi - lo < 1e-9:
        return [0.5] * len(values)
    return [(v - lo) / (hi - lo) for v in values]


def _hook_score(text: str) -> tuple[float, str]:
    head = " ".join(text.split()[:16]).lower()
    best, label = 0.0, ""
    for pattern, weight, why in HOOK_PATTERNS:
        if weight > best and re.search(pattern, head):
            best, label = weight, why
    return best, label


def _overlap(a: tuple[float, float], b: tuple[float, float]) -> float:
    inter = max(0.0, min(a[1], b[1]) - max(a[0], b[0]))
    shortest = min(a[1] - a[0], b[1] - b[0])
    return inter / shortest if shortest > 0 else 0.0


def select_clips(
    segments: list[Segment],
    loudness_db: np.ndarray | None = None,
    *,
    count: int = 5,
    min_seconds: float = 15.0,
    max_seconds: float = 60.0,
    target_seconds: float = 40.0,
    max_overlap: float = 0.3,
) -> list[Clip]:
    units = sentence_units(segments)
    if not units:
        return []

    freq = Counter(w for u in units for w in _content_words(u.text))
    rarity = {w: 1.0 / (1.0 + math.log1p(c)) for w, c in freq.items()}

    windows: list[tuple[int, int, float]] = []
    for i in range(len(units)):
        j = i
        while j < len(units) and units[j].end - units[i].start <= max_seconds:
            dur = units[j].end - units[i].start
            if dur >= min_seconds:
                windows.append((i, j, dur))
            j += 1
        if units[i].end - units[i].start > max_seconds:
            windows.append((i, i, max_seconds))

    if not windows:
        return []

    raws = []
    for i, j, _ in windows:
        part = units[i : j + 1]
        text = " ".join(u.text for u in part).strip()
        words = [w for u in part for w in _content_words(u.text)]
        start = part[0].start
        end = min(part[-1].end, start + max_seconds)
        dur = max(0.1, end - start)
        density = len(words) / dur
        hook, hook_label = _hook_score(text)
        salience = float(np.mean([rarity.get(w, 1.0) for w in words])) if words else 0.0
        complete = 1.0 if TERMINAL.search(part[-1].text) else 0.5
        energy = 0.0
        if loudness_db is not None and loudness_db.size:
            blocks_per_sec = 2
            a = int(start * blocks_per_sec)
            b = int(min(end * blocks_per_sec, loudness_db.size))
            if b > a:
                energy = float(np.mean(loudness_db[a:b]))
        raws.append(
            {
                "start": round(start, 2),
                "end": round(end, 2),
                "text": text,
                "density": density,
                "hook": hook,
                "hook_label": hook_label,
                "salience": salience,
                "complete": complete,
                "energy": energy,
                "dur": dur,
            }
        )

    for key in ("density", "salience", "energy"):
        for item, value in zip(raws, _normalise([r[key] for r in raws])):
            item[f"{key}_n"] = value

    for item in raws:
        fit = max(0.0, 1.0 - abs(item["dur"] - target_seconds) / max(target_seconds, 1.0))
        item["score"] = (
            WEIGHTS["density"] * item["density_n"]
            + WEIGHTS["hook"] * item["hook"]
            + WEIGHTS["salience"] * item["salience_n"]
            + WEIGHTS["completeness"] * item["complete"]
            + WEIGHTS["energy"] * item["energy_n"]
            + WEIGHTS["fit"] * fit
        )

    raws.sort(key=lambda r: r["score"], reverse=True)

    picked: list[dict] = []
    seen_text: set[str] = set()
    for item in raws:
        if len(picked) >= count:
            break
        if item["text"] in seen_text:
            continue
        if any(_overlap((item["start"], item["end"]), (p["start"], p["end"])) > max_overlap for p in picked):
            continue
        seen_text.add(item["text"])
        picked.append(item)

    clips = []
    for item in sorted(picked, key=lambda r: r["start"]):
        reasons = []
        if item["hook"]:
            reasons.append(item["hook_label"])
        if item["density_n"] > 0.6:
            reasons.append("dense speech")
        if item["complete"] == 1.0:
            reasons.append("complete thought")
        clips.append(
            Clip(
                start=max(0.0, item["start"] - 0.1),
                end=item["end"] + 0.15,
                text=item["text"],
                score=round(item["score"], 3),
                reason=", ".join(reasons[:3]) or "best available window",
            )
        )
    return clips
