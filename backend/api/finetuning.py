"""
PodX FastAPI - Fine-Tuning Lab & Dataset Management Router
Manages training datasets, audio uploads, alignment, and LoRA/PEFT training jobs.
"""
import os
import time
import json
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel

from backend.core.config import settings
from database.db_manager import db_manager

router = APIRouter(prefix="/api/finetuning", tags=["finetuning"])

@router.get("/datasets")
def list_datasets():
    return db_manager.get_all_datasets()

@router.post("/datasets")
def create_dataset(
    name: str = Form(...),
    speaker_name: str = Form(...),
    description: str = Form(""),
    consent_confirmed: bool = Form(False)
):
    if not consent_confirmed:
        raise HTTPException(status_code=400, detail="Voice consent confirmation is mandatory.")
    return db_manager.create_dataset(name, speaker_name, description, consent_confirmed)

@router.get("/jobs")
def list_jobs():
    return db_manager.get_all_finetuning_jobs()

class LaunchJobRequest(BaseModel):
    dataset_id: str
    base_model: Optional[str] = "qwen3-tts-0.6b"
    total_epochs: Optional[int] = 5

@router.post("/jobs")
def launch_training_job(req: LaunchJobRequest):
    ds = db_manager.get_dataset(req.dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")
    if not ds["consent_confirmed"]:
        raise HTTPException(status_code=400, detail="Dataset has no recorded voice consent")
    raise HTTPException(status_code=501, detail="Local model fine-tuning is not implemented yet. No training job was started.")
