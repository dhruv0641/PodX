"""
PodX FastAPI - Chat & Script Ingestion Router
Accepts conversational prompts and automatically parses and triggers podcast production.
"""
import time
import uuid
import re
import threading
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field

from database.db_manager import db_manager
from audio_engine.script_parser import ScriptParser
from audio_engine.text_normalization import prepare_speech
from workflows.podcast_workflow import PodcastProductionWorkflow

router = APIRouter(prefix="/api/chat", tags=["chat"])

class ChatRequest(BaseModel):
    conversation_id: Optional[str] = None
    message: str = Field(min_length=1, max_length=200_000)
    mode: Optional[str] = "two-host"
    quality_mode: Optional[str] = "Studio"
    speaker_mapping: Optional[Dict[str, str]] = None
    generate: bool = False
    language: Optional[str] = None

# Active background generation runners
active_jobs: Dict[str, Any] = {}
generation_lock = threading.Lock()

def run_workflow_job(episode_id: str):
    try:
        with generation_lock:
            wf = PodcastProductionWorkflow(episode_id)
            active_jobs[episode_id] = wf
            wf.execute()
    except Exception as e:
        print(f"[Background Job Error for {episode_id}] {e}")
    finally:
        active_jobs.pop(episode_id, None)

@router.get("/conversations")
def list_conversations():
    return db_manager.get_all_conversations()

@router.get("/conversations/{cid}")
def get_conversation(cid: str):
    conv = db_manager.get_conversation(cid)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv

@router.post("")
def handle_chat_message(req: ChatRequest, background_tasks: BackgroundTasks):
    cid = req.conversation_id
    if not cid:
        new_conv = db_manager.create_conversation("Studio Podcast Session")
        cid = new_conv["id"]

    # Record user message in DB
    user_msg = db_manager.add_message(cid, "user", req.message)

    # Detect if user message is a script submission
    is_script = False
    indicators = [
        "PODCAST TITLE:", "TITLE:", "MODE:", "M01:", "M01 [", "F01:", "F01 [",
        "Alexander:", "Sophia:", "HOST 1:", "HOST 2:", "[pause:"
    ]
    if req.generate or any(ind.lower() in req.message.lower() for ind in indicators) or len(req.message.splitlines()) >= 3 or re.search(r"^(?:\*\*)?(?:male|female|host\s*[12])(?:\*\*)?\s*:", req.message, re.I | re.M):
        is_script = True

    if is_script:
        # 1. Parse script
        source_script = req.message
        if req.language and not re.search(r"^LANGUAGE\s*:", source_script, re.I | re.M):
            source_script = f"LANGUAGE: {req.language}\n" + source_script
        try:
            parsed = ScriptParser.parse(source_script, speaker_mapping=req.speaker_mapping)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if req.generate and len(parsed.speakers_detected) != 2:
            raise HTTPException(status_code=422, detail="A two-host podcast needs exactly two speaker labels")
        if req.generate:
            requested = req.speaker_mapping or parsed.speaker_mapping
            voices = [db_manager.get_voice(requested.get(s, "")) for s in parsed.speakers_detected]
            if any(v is None for v in voices) or sorted(v["gender"].lower() for v in voices) != ["female", "male"]:
                raise HTTPException(status_code=422, detail="Choose one valid male and one valid female voice")
            voice_by_speaker = dict(zip(parsed.speakers_detected, voices))
            unknown_numbers = sorted({token for segment in parsed.segments
                                      for token in prepare_speech(
                                          segment.spoken_text,
                                          voice_by_speaker[segment.speaker_tag].get("language", ""),
                                          segment.emotion).unresolved_numbers})
            if unknown_numbers:
                parsed.production_warnings.append(
                    "Spell out these numbers or review their pronunciation: " + ", ".join(unknown_numbers))
        
        # 2. Create project
        proj = db_manager.create_project(
            title=parsed.title,
            raw_script=source_script,
            conversation_id=cid,
            mode=req.mode or parsed.mode,
            quality_mode=req.quality_mode or parsed.quality_mode,
            speaker_mapping=req.speaker_mapping or parsed.speaker_mapping
        )

        # 3. Create episode
        ep = db_manager.create_episode(proj["id"], parsed.title)

        # 4. Enqueue background generation
        active_jobs[ep["id"]] = "queued"
        background_tasks.add_task(run_workflow_job, ep["id"])

        production_notes = "\n".join(f"**Production note**: {warning}" for warning in parsed.production_warnings)
        reply_content = (
            f"🎙️ **Podcast Production Initialized!**\n\n"
            f"**Title**: {parsed.title}\n"
            f"**Mode**: {parsed.mode.title()}\n"
            f"**Speakers Detected**: {', '.join(parsed.speakers_detected) if parsed.speakers_detected else 'Alexander & Sophia'}\n"
            f"**Estimated Duration**: ~{round(parsed.estimated_duration_sec / 60, 1)} minutes ({parsed.total_segments} dialogue chunks)\n"
            f"**Audio Target**: {parsed.quality_mode} (-16 LUFS podcast preset)\n\n"
            f"**Music Cues**: {len(parsed.production_cues)} locally generated\n\n"
            f"{production_notes + chr(10) + chr(10) if production_notes else ''}"
            f"Production is now streaming in the background. You can track live telemetry below or in the **Podcast Studio** view."
        )

        assistant_msg = db_manager.add_message(
            cid, "assistant", reply_content, intent="script_submitted",
            metadata={
                "project_id": proj["id"],
                "episode_id": ep["id"],
                "speakers": parsed.speakers_detected,
                "total_segments": parsed.total_segments,
                "estimated_duration_sec": parsed.estimated_duration_sec,
                "production_cues": parsed.production_cues,
            }
        )

        return {
            "conversation_id": cid,
            "reply": reply_content,
            "project_id": proj["id"],
            "episode_id": ep["id"],
            "is_podcast_job": True,
            "estimated_duration_sec": parsed.estimated_duration_sec,
            "total_segments": parsed.total_segments,
            "production_warnings": parsed.production_warnings,
            "production_cues": parsed.production_cues
        }

    else:
        # Conversational query or directive
        reply = (
            "Welcome to **Elite Knowledge — AI Podcast Studio**.\n\n"
            "You can paste your complete multi-speaker script here, including stage directions like `[calm, thoughtful]` "
            "and pauses like `[pause: 1.5s]`. The studio will automatically isolate speakers, strip stage directions from dialogue, "
            "synthesize multi-track audio with 24 distinct voices, and apply broadcast-grade mastering (-16 LUFS, true peak limiting).\n\n"
            "Paste your script whenever you are ready!"
        )
        assistant_msg = db_manager.add_message(cid, "assistant", reply, intent="general_chat")
        return {
            "conversation_id": cid,
            "reply": reply,
            "is_podcast_job": False
        }
