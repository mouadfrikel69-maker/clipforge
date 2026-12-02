from __future__ import annotations

import json
import shutil
import threading
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .. import config
from ..pipeline import Options, run_job, slugify

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="ClipForge", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

JOBS: dict[str, dict] = {}
LOCK = threading.Lock()

PUBLIC_FIELDS = ("id", "status", "progress", "message", "title", "error", "clips", "created", "source", "model", "vertical")


class JobRequest(BaseModel):
    source: str = Field(min_length=3)
    count: int = 5
    min_seconds: float = 15
    max_seconds: float = 60
    target_seconds: float = 40
    vertical: bool = True
    captions: bool = True
    model: str = "small"
    language: str | None = None
    crop_mode: str = "blur"


def _public(job: dict) -> dict:
    return {field: job.get(field) for field in PUBLIC_FIELDS}


def load_existing() -> None:
    root = config.HOME / "jobs"
    if not root.is_dir():
        return
    for manifest in sorted(root.glob("*/manifest.json")):
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except Exception:
            continue
        job_id = manifest.parent.name
        with LOCK:
            JOBS[job_id] = {
                "id": job_id,
                "status": "done",
                "progress": 1.0,
                "message": "Done",
                "title": data.get("title", job_id),
                "error": None,
                "clips": data.get("clips", []),
                "created": data.get("created", ""),
                "source": data.get("source", ""),
                "model": "",
                "vertical": data.get("vertical", True),
                "workdir": str(manifest.parent),
            }


load_existing()


def _run_job(job_id: str, opts: Options, workdir: Path) -> None:
    def progress(value: float, message: str) -> None:
        with LOCK:
            JOBS[job_id]["progress"] = round(value, 3)
            JOBS[job_id]["message"] = message

    try:
        result = run_job(opts, workdir, progress)
        with LOCK:
            job = JOBS[job_id]
            job["status"] = "done"
            job["progress"] = 1.0
            job["message"] = f"{len(result.clips)} clips ready"
            job["title"] = result.title
            job["clips"] = [clip.__dict__ for clip in result.clips]
    except Exception as exc:  # surfaced to the UI
        with LOCK:
            job = JOBS[job_id]
            job["status"] = "error"
            job["error"] = str(exc)
            job["message"] = "Failed"


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse((STATIC / "index.html").read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict:
    return {
        "ffmpeg": shutil.which("ffmpeg") or "",
        "ffprobe": shutil.which("ffprobe") or "",
        "home": str(config.HOME),
        "models": config.MODELS,
    }


@app.get("/api/jobs")
def list_jobs() -> list[dict]:
    with LOCK:
        jobs = list(JOBS.values())
    return [_public(job) for job in sorted(jobs, key=lambda j: j.get("created", ""), reverse=True)]


@app.post("/api/jobs")
def create_job(request: JobRequest) -> dict:
    opts = Options(
        source=request.source,
        count=request.count,
        min_seconds=request.min_seconds,
        max_seconds=request.max_seconds,
        target_seconds=request.target_seconds,
        vertical=request.vertical,
        captions=request.captions,
        model=request.model,
        language=request.language or None,
        crop_mode=request.crop_mode,
        cookies_from_browser=config.COOKIES_FROM_BROWSER,
    ).normalised()

    job_id = f"{slugify(opts.source)}-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
    workdir = config.job_dir(job_id)

    with LOCK:
        JOBS[job_id] = {
            "id": job_id,
            "status": "running",
            "progress": 0.0,
            "message": "Queued",
            "title": "",
            "error": None,
            "clips": [],
            "created": time.strftime("%Y-%m-%d %H:%M:%S"),
            "source": opts.source,
            "model": opts.model,
            "vertical": opts.vertical,
            "workdir": str(workdir),
        }

    thread = threading.Thread(target=_run_job, args=(job_id, opts, workdir), daemon=True)
    thread.start()
    return {"id": job_id}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict:
    with LOCK:
        job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return _public(job)


@app.get("/api/jobs/{job_id}/files/{relpath:path}")
def get_file(job_id: str, relpath: str) -> FileResponse:
    with LOCK:
        job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    base = Path(job["workdir"]).resolve()
    target = (base / relpath).resolve()
    if target != base and base not in target.parents:
        raise HTTPException(status_code=403, detail="outside job folder")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="file not found")
    media_type = "video/mp4" if target.suffix == ".mp4" else "image/jpeg" if target.suffix == ".jpg" else "application/octet-stream"
    return FileResponse(target, media_type=media_type, filename=target.name)
