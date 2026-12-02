from __future__ import annotations

import argparse
import sys
import time

from . import config
from .pipeline import Options, run_job, slugify


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="clipforge",
        description="Turn a YouTube link or local video into short, caption-ready clips.",
    )
    parser.add_argument("source", help="YouTube/any yt-dlp URL, or a path to a local video file")
    parser.add_argument("-n", "--count", type=int, default=5, help="how many clips (default 5)")
    parser.add_argument("--min-seconds", type=float, default=15.0)
    parser.add_argument("--max-seconds", type=float, default=60.0)
    parser.add_argument("--target-seconds", type=float, default=40.0)
    parser.add_argument("--model", default=config.DEFAULT_MODEL, help="tiny/base/small/medium/large-v3")
    parser.add_argument("--language", default=None, help="force a language, e.g. en, hi")
    parser.add_argument("--horizontal", action="store_true", help="keep 16:9 instead of vertical 9:16")
    parser.add_argument("--no-captions", action="store_true", help="skip burned-in captions")
    parser.add_argument("--crop", choices=["blur", "crop"], default="blur", help="vertical framing style")
    parser.add_argument(
        "--cookies-from-browser",
        default=config.COOKIES_FROM_BROWSER,
        help="chrome/firefox/edge/brave/safari - use that browser's YouTube login (fixes 'confirm you're not a bot')",
    )
    parser.add_argument("--cookies", default=None, help="path to a cookies.txt file exported from your browser")
    parser.add_argument("--out", default=None, help="output folder (default ~/.clipforge/jobs/<name>)")
    args = parser.parse_args(argv)

    name = f"{slugify(args.source)}-{time.strftime('%Y%m%d-%H%M%S')}"
    workdir = config.job_dir(name) if not args.out else config.HOME / args.out

    opts = Options(
        source=args.source,
        count=args.count,
        min_seconds=args.min_seconds,
        max_seconds=args.max_seconds,
        target_seconds=args.target_seconds,
        vertical=not args.horizontal,
        captions=not args.no_captions,
        model=args.model,
        language=args.language,
        crop_mode=args.crop,
        cookies_from_browser=args.cookies_from_browser,
        cookies_file=args.cookies,
    )

    last = {"message": ""}

    def progress(value: float, message: str) -> None:
        if message != last["message"]:
            last["message"] = message
            print(f"[{value * 100:5.1f}%] {message}", flush=True)

    try:
        result = run_job(opts, workdir, progress)
    except KeyboardInterrupt:
        print("\ncancelled", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"\n{result.title}  ({result.source_duration / 60:.1f} min)")
    for clip in result.clips:
        print(f"  {clip.index:02d}. {clip.start:7.1f}-{clip.end:7.1f}s  score {clip.score:.2f}  {clip.reason}")
    print(f"\nclips: {workdir / 'clips'}")
    return 0
