from __future__ import annotations

import os
from pathlib import Path

HOME = Path(os.environ.get("CLIPFORGE_HOME") or Path.home() / ".clipforge")

DEFAULT_MODEL = os.environ.get("CLIPFORGE_MODEL", "small")
DEFAULT_DEVICE = os.environ.get("CLIPFORGE_DEVICE", "auto")
COOKIES_FROM_BROWSER = os.environ.get("CLIPFORGE_COOKIES_FROM_BROWSER") or None

MODELS = ["tiny", "base", "small", "medium", "large-v3"]


def job_dir(name: str) -> Path:
    path = HOME / "jobs" / name
    path.mkdir(parents=True, exist_ok=True)
    return path
