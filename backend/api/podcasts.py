"""
PodX FastAPI - Podcast Projects & Episodes Router
Provides status, SSE live telemetry streams, segment regeneration, and multi-format downloads.
"""
import os
import json
import asyncio
import re
import uuid
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks, Response
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel, Field

from backend.core.config import settings
from database.db_manager import db_manager
from model_providers.manager import provider_manager
import soundfile as sf
import numpy as np
from audio_engine.text_normalization import prepare_speech
from audio_engine.synthesis_plan import speaking_speed, checkpoint_name

router = APIRouter(prefix="/api/podcasts", tags=["podcasts"])

@router.get("")
def list_episodes():
    return db_manager.get_all_episodes()

@router.get("/{episode_id}")
def get_episode_details(episode_id: str):
    ep = db_manager.get_episode(episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found")
    proj = db_manager.get_project(ep["project_id"])
    return {
        "episode": ep,
        "project": proj
    }


@router.get("/{episode_id}/pronunciation-preview")
def get_pronunciation_preview(episode_id: str):
    """Show how the current normalization rules prepare each saved turn."""
    episode = db_manager.get_episode(episode_id)
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")
    voices = {voice["id"]: voice for voice in db_manager.get_all_voices()}
    previews = []
    for segment in episode.get("segments", []):
        voice = voices.get(segment["voice_profile_id"], {})
        prepared = prepare_speech(segment["spoken_text"], voice.get("language", ""),
                                  segment.get("emotion", "neutral"))
        previews.append({
            "segment_id": segment["id"],
            "sequence_index": segment["sequence_index"],
            "speaker": segment["speaker_tag"],
            "source_text": segment["spoken_text"],
            "synthesis_text": prepared.text,
            "converted_hindi_words": list(prepared.converted_words),
            "unresolved_numbers": list(prepared.unresolved_numbers),
        })
    return previews

@router.post("/{episode_id}/resume")
def resume_episode(episode_id: str, background_tasks: BackgroundTasks):
    from backend.api.chat import active_jobs, run_workflow_job
    ep = db_manager.get_episode(episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found")
    if episode_id in active_jobs:
        raise HTTPException(status_code=409, detail="Episode is already queued or generating")
    if ep["status"] == "completed":
        raise HTTPException(status_code=409, detail="Episode is already completed")
    active_jobs[episode_id] = "queued"
    background_tasks.add_task(run_workflow_job, episode_id)
    return {"episode_id": episode_id, "status": "queued"}

@router.get("/{episode_id}/progress")
async def stream_episode_progress(episode_id: str):
    """
    Server-Sent Events (SSE) live progress feed for front-end visualizers.
    """
    async def event_generator():
        last_progress = -1.0
        while True:
            ep = db_manager.get_episode(episode_id)
            if not ep:
                yield f"data: {json.dumps({'error': 'Episode not found'})}\n\n"
                break

            current_progress = ep.get("progress_percent", 0.0)
            status = ep.get("status", "pending")
            stage = ep.get("current_stage", "Queued")

            # Push event if progress changed or status is final
            payload = {
                "episode_id": episode_id,
                "status": status,
                "stage": stage,
                "progress": current_progress,
                "rendered_segments": ep.get("rendered_segments", 0),
                "total_segments": ep.get("total_segments", 0),
                "duration_seconds": ep.get("duration_seconds", 0.0),
                "qa_status": ep.get("qa_status", "pending"),
                "error": ep.get("error_message")
            }
            yield f"data: {json.dumps(payload)}\n\n"

            if status in ["completed", "failed"]:
                break

            await asyncio.sleep(1.0)

    return StreamingResponse(event_generator(), media_type="text/event-stream")

class RegenerateSegmentRequest(BaseModel):
    spoken_text: Optional[str] = Field(default=None, max_length=500)
    voice_profile_id: Optional[str] = None
    pace: Optional[float] = Field(default=None, ge=0.8, le=1.2)
    pitch: Optional[float] = None
    emotion: Optional[str] = None

@router.post("/{episode_id}/segments/{segment_id}/regenerate")
def regenerate_segment(episode_id: str, segment_id: str, req: RegenerateSegmentRequest):
    """
    Selectively re-synthesizes an individual dialogue segment without re-rendering the full podcast.
    """
    from backend.api.chat import generation_lock
    if not generation_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another generation or edit is running")
    try:
        return _regenerate_segment_locked(episode_id, segment_id, req)
    finally:
        generation_lock.release()


def _regenerate_segment_locked(episode_id: str, segment_id: str, req: RegenerateSegmentRequest):
    ep = db_manager.get_episode(episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found")
    if ep.get("status") != "completed":
        raise HTTPException(status_code=409, detail="Wait until the episode is completed before editing")
    from backend.api.chat import active_jobs
    if episode_id in active_jobs:
        raise HTTPException(status_code=409, detail="Wait until episode generation finishes before editing a segment")

    target_seg = None
    for s in ep.get("segments", []):
        if s["id"] == segment_id:
            target_seg = s
            break

    if not target_seg:
        raise HTTPException(status_code=404, detail="Segment not found")
    if target_seg.get("status") != "rendered" or not target_seg.get("audio_path"):
        raise HTTPException(status_code=409, detail="Segment has no completed audio to edit")

    vp_id = req.voice_profile_id or target_seg["voice_profile_id"]
    if vp_id != target_seg["voice_profile_id"]:
        raise HTTPException(status_code=422, detail="A host's voice must stay consistent across the episode")
    vp = db_manager.get_voice(vp_id)
    if not vp:
        raise HTTPException(status_code=422, detail="Voice profile not found")
    voice_dict = {
        "preferred_provider": vp.get("preferred_provider", "kokoro") if vp else "kokoro",
        "provider_voice_id": vp.get("provider_voice_id", "am_adam") if vp else "am_adam",
        "edge_voice_id": vp.get("edge_voice_id", "en-US-GuyNeural") if vp else "en-US-GuyNeural"
    }

    text_to_speak = req.spoken_text if req.spoken_text is not None else target_seg["spoken_text"]
    if not text_to_speak.strip():
        raise HTTPException(status_code=422, detail="Spoken text cannot be empty")
    if re.search(r"\[[^\]]*\]|\*[^*]+\*", text_to_speak):
        raise HTTPException(status_code=422, detail="Remove production directions from spoken-text edits")
    pace = req.pace if req.pace is not None else target_seg.get("pace", 1.0)
    pitch = req.pitch if req.pitch is not None else target_seg.get("pitch", 0.0)
    if pitch != 0:
        raise HTTPException(status_code=422, detail="Pitch adjustment is unsupported by the local voice provider")
    emotion = req.emotion if req.emotion is not None else target_seg.get("emotion", "neutral")
    prepared = prepare_speech(text_to_speak, vp.get("language", ""), emotion)
    speed = speaking_speed(pace, vp)
    audio_arr, sr = provider_manager.synthesize(
        text=prepared.text,
        voice_profile=voice_dict,
        speed=speed, pitch=pitch, emotion=emotion
    )
    audio_arr = np.asarray(audio_arr, dtype=np.float32)
    if (audio_arr.ndim != 1 or sr <= 0 or len(audio_arr) < int(0.2 * sr)
            or not np.isfinite(audio_arr).all() or np.max(np.abs(audio_arr)) < 1e-5):
        raise HTTPException(status_code=502, detail="Synthesis returned invalid or silent audio")
    peak = float(np.max(np.abs(audio_arr)))
    if peak > 0.95:
        audio_arr *= 0.95 / peak

    seg_filename = checkpoint_name(episode_id, target_seg["sequence_index"],
                                   prepared.text, vp, speed, emotion)
    # A manual retry gets a fresh file even when the text and settings match.
    # This keeps the published segment intact until the new master commits.
    seg_filename = seg_filename[:-4] + f"_{uuid.uuid4().hex[:8]}.wav"
    seg_path = str(settings.AUDIO_DIR / seg_filename)
    temporary_path = seg_path + ".tmp.wav"
    sf.write(temporary_path, audio_arr, sr, subtype="FLOAT")
    os.replace(temporary_path, seg_path)

    duration_sec = round(len(audio_arr) / sr, 3)
    try:
        db_manager.update_segment_content(segment_id, text_to_speak, vp_id, pace, pitch, emotion)
        db_manager.update_segment_rendered(segment_id, seg_path, duration_sec)
        from workflows.podcast_workflow import PodcastProductionWorkflow
        rebuilt = PodcastProductionWorkflow(episode_id).rebuild_from_rendered_segments()
    except Exception:
        db_manager.restore_segment_snapshot(target_seg)
        raise

    return {
        "status": "regenerated",
        "segment_id": segment_id,
        "audio_path": seg_path,
        "duration_sec": duration_sec,
        "master_paths": rebuilt["master_paths"],
        "qa_report": rebuilt["qa_report"]
    }

@router.get("/{episode_id}/audio")
def stream_master_audio(episode_id: str):
    ep = db_manager.get_episode(episode_id)
    if not ep or ep.get("status") != "completed":
        raise HTTPException(status_code=404, detail="Master audio not yet ready")

    # Prefer MP3 for browser streaming, fallback to WAV
    audio_file = ep.get("master_mp3_path") or ep.get("master_wav_path")
    if not audio_file or not os.path.exists(audio_file):
        raise HTTPException(status_code=404, detail="Audio file not found on disk")

    media_type = "audio/mpeg" if audio_file.endswith(".mp3") else "audio/wav"
    return FileResponse(audio_file, media_type=media_type,
                        headers={"Cache-Control": "no-store"})

@router.get("/{episode_id}/segments/{segment_id}/audio")
def stream_segment_audio(episode_id: str, segment_id: str):
    """
    Streams individual sentence audio for instant in-studio auditioning.
    """
    ep = db_manager.get_episode(episode_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Episode not found")

    for seg in ep.get("segments", []):
        if seg["id"] == segment_id:
            audio_path = seg.get("audio_path")
            if audio_path and os.path.exists(audio_path):
                return FileResponse(audio_path, media_type="audio/wav",
                                    headers={"Cache-Control": "no-store"})
            break

    raise HTTPException(status_code=404, detail="Segment audio file not found on disk")

@router.get("/{episode_id}/download/{fmt}")
def download_artifact(episode_id: str, fmt: str):
    ep = db_manager.get_episode(episode_id)
    if not ep or ep.get("status") != "completed":
        raise HTTPException(status_code=404, detail="Episode not ready")

    file_map = {
        "wav": ep.get("master_wav_path"),
        "mp3": ep.get("master_mp3_path"),
        "srt": ep.get("srt_path"),
        "vtt": ep.get("vtt_path"),
        "json": ep.get("transcript_json_path")
    }
    file_path = file_map.get(fmt.lower())
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail=f"Format {fmt} not found")

    filename = f"PodX_{ep['title'].replace(' ', '_')}.{fmt.lower()}"
    return FileResponse(file_path, filename=filename)
