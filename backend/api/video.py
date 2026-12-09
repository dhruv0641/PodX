"""Local podcast video rendering and caption editing."""
import json
import math
import re
import subprocess
import threading
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend.core.config import settings
from backend.core.video_layout import VideoLayout
from backend.core.video_compositor import build_command
from database.db_manager import db_manager

router = APIRouter(prefix="/api/video", tags=["video"])
VIDEO_DIR = settings.STORAGE_DIR / "video"
VIDEO_DIR.mkdir(exist_ok=True)
jobs = {}
lock = threading.Lock()
render_slot = threading.Semaphore(1)
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class Cue(BaseModel):
    start_time: float = Field(ge=0)
    end_time: float = Field(gt=0)
    text: str = Field(min_length=1, max_length=800)
    speaker: str = "HOST 1"


class RenderRequest(BaseModel):
    source_id: str
    cues: list[Cue]
    title: str = Field(default="Podcast", max_length=100)
    background: str = "082b27"
    accent: str = "a78bfa"
    caption_color: str = "ffffff"
    animation: str = "wave"
    left_image: str | None = None
    right_image: str | None = None
    preview: bool = False
    layout: VideoLayout = Field(default_factory=VideoLayout)


def source_path(source_id: str) -> Path:
    if source_id.startswith("episode-"):
        ep = db_manager.get_episode(source_id.removeprefix("episode-"))
        if not ep or ep.get("status") != "completed":
            raise HTTPException(404, "Completed episode not found")
        path = Path(ep.get("master_wav_path") or ep.get("master_mp3_path") or "")
    else:
        matches = list((VIDEO_DIR / source_id).glob("source.*")) if re.fullmatch(r"[a-f0-9]{32}", source_id) else []
        path = matches[0] if matches else Path("missing")
    if not path.is_file():
        raise HTTPException(404, "Audio file not found")
    return path


def safe_color(value: str) -> str:
    if not re.fullmatch(r"[0-9a-fA-F]{6}", value):
        raise HTTPException(422, "Colors must be six hexadecimal digits")
    return value.lower()


def ass_time(seconds: float) -> str:
    centiseconds = round(seconds * 100)
    hours, remainder = divmod(centiseconds, 360000)
    minutes, remainder = divmod(remainder, 6000)
    whole, fraction = divmod(remainder, 100)
    return f"{hours}:{minutes:02}:{whole:02}.{fraction:02}"


def ass_color(hex_color: str) -> str:
    return f"&H00{hex_color[4:6]}{hex_color[2:4]}{hex_color[0:2]}"


def ass_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", "\\N")


@router.get("/episodes/{episode_id}")
def episode_source(episode_id: str):
    ep = db_manager.get_episode(episode_id)
    if not ep or ep.get("status") != "completed":
        raise HTTPException(404, "Completed episode not found")
    source_path(f"episode-{episode_id}")
    transcript = Path(ep.get("transcript_json_path") or "")
    cues = json.loads(transcript.read_text(encoding="utf-8")) if transcript.is_file() else []
    return {"source_id": f"episode-{episode_id}", "audio_url": f"/api/podcasts/{episode_id}/download/mp3", "title": ep["title"], "cues": cues}


@router.post("/upload")
async def upload_audio(audio: UploadFile = File(...)):
    suffix = Path(audio.filename or "").suffix.lower()
    if suffix not in {".mp3", ".wav", ".m4a", ".flac"}:
        raise HTTPException(422, "Upload MP3, WAV, M4A, or FLAC audio")
    source_id = uuid.uuid4().hex
    folder = VIDEO_DIR / source_id
    folder.mkdir()
    target = folder / f"source{suffix}"
    size = 0
    with target.open("wb") as output:
        while chunk := await audio.read(1024 * 1024):
            size += len(chunk)
            if size > 500 * 1024 * 1024:
                target.unlink(missing_ok=True)
                raise HTTPException(413, "Audio exceeds 500 MB")
            output.write(chunk)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(target)], capture_output=True, text=True, creationflags=NO_WINDOW)
    if probe.returncode or not probe.stdout.strip():
        target.unlink(missing_ok=True)
        raise HTTPException(422, "Invalid audio file")
    return {"source_id": source_id, "audio_url": f"/api/video/audio/{source_id}", "duration": float(probe.stdout.strip()), "cues": []}


@router.get("/audio/{source_id}")
def uploaded_audio(source_id: str):
    if not re.fullmatch(r"[a-f0-9]{32}", source_id):
        raise HTTPException(404, "Audio not found")
    return FileResponse(source_path(source_id))


@router.post("/transcribe/{source_id}")
def transcribe(source_id: str):
    audio = source_path(source_id)
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel(str(settings.MODELS_DIR / "faster-whisper-base"), device="cpu", compute_type="int8")
        segments, _ = model.transcribe(str(audio), beam_size=5, word_timestamps=True, vad_filter=True)
    except (ImportError, OSError, RuntimeError) as exc:
        raise HTTPException(503, f"Local transcription is unavailable: {exc}") from exc
    cues = [{"start_time": round(s.start, 3), "end_time": round(s.end, 3), "text": s.text.strip(), "speaker": "HOST 1"} for s in segments if s.text.strip()]
    return {"cues": cues}


@router.post("/image")
async def upload_image(image: UploadFile = File(...)):
    suffix = Path(image.filename or "").suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise HTTPException(422, "Upload PNG, JPEG, or WebP")
    image_id = uuid.uuid4().hex
    target = VIDEO_DIR / f"{image_id}{suffix}"
    data = await image.read(12 * 1024 * 1024 + 1)
    if len(data) > 12 * 1024 * 1024:
        raise HTTPException(413, "Image exceeds 12 MB")
    target.write_bytes(data)
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width", "-of", "csv=p=0", str(target)], capture_output=True, text=True, creationflags=NO_WINDOW)
    if probe.returncode or not probe.stdout.strip():
        target.unlink(missing_ok=True)
        raise HTTPException(422, "Invalid image")
    return {"image_id": image_id, "url": f"/api/video/image/{image_id}"}


@router.get("/image/{image_id}")
def get_image(image_id: str):
    if image_id in {"preset-left", "preset-right"}:
        return FileResponse(settings.BASE_DIR / "assets" / f"avatar-{image_id.removeprefix('preset-')}.png")
    if not re.fullmatch(r"[a-f0-9]{32}", image_id):
        raise HTTPException(404, "Image not found")
    matches = list(VIDEO_DIR.glob(f"{image_id}.*"))
    if not matches:
        raise HTTPException(404, "Image not found")
    return FileResponse(matches[0])


def resolve_image(image_id: str) -> Path:
    if image_id in {"preset-left", "preset-right"}:
        path = settings.BASE_DIR / "assets" / f"avatar-{image_id.removeprefix('preset-')}.png"
        if path.is_file():
            return path
    elif re.fullmatch(r"[a-f0-9]{32}", image_id):
        matches = [p for p in VIDEO_DIR.glob(f"{image_id}.*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}]
        if matches:
            return matches[0]
    raise HTTPException(422, "Selected image is missing. Upload it again or choose a default avatar.")


def render(job_id: str, request: RenderRequest):
    folder = VIDEO_DIR / job_id
    folder.mkdir(exist_ok=True)
    try:
        with render_slot:
            audio = source_path(request.source_id)
            probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(audio)], capture_output=True, text=True, creationflags=NO_WINDOW)
            duration = float(probe.stdout.strip())
            if probe.returncode or not math.isfinite(duration) or duration <= 0:
                raise ValueError("Could not read audio duration")
            command = build_command(request, audio, folder, resolve_image, duration)
            result = subprocess.run(command, cwd=folder, capture_output=True, text=True, creationflags=NO_WINDOW)
            if result.returncode:
                raise RuntimeError(result.stderr[-1400:])
        with lock:
            jobs[job_id] = {"status": "completed", "url": f"/api/video/jobs/{job_id}/download"}
    except Exception as exc:
        with lock:
            jobs[job_id] = {"status": "failed", "error": str(exc)}


@router.post("/render")
def start_render(request: RenderRequest, background_tasks: BackgroundTasks):
    source_path(request.source_id)
    for color in (request.background, request.accent, request.caption_color):
        safe_color(color)
    if any(c.end_time <= c.start_time for c in request.cues):
        raise HTTPException(422, "Caption end must follow start")
    if request.animation not in {"wave", "spectrum", "none"}:
        raise HTTPException(422, "Unknown animation")
    for image_id in (request.left_image, request.right_image, request.layout.background_image):
        if image_id:
            resolve_image(image_id)
    job_id = uuid.uuid4().hex
    with lock:
        jobs[job_id] = {"status": "rendering"}
    background_tasks.add_task(render, job_id, request)
    return {"job_id": job_id}


@router.get("/jobs/{job_id}")
def job_status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "Render not found")
    return jobs[job_id]


@router.get("/jobs/{job_id}/download")
def download(job_id: str):
    target = VIDEO_DIR / job_id / "video.mp4" if re.fullmatch(r"[a-f0-9]{32}", job_id) else Path("missing")
    if not target.is_file():
        raise HTTPException(404, "Video not ready")
    return FileResponse(target, media_type="video/mp4", filename="PodX_video.mp4")
