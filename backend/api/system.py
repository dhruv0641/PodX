"""
PodX FastAPI - System Hardware & Model Manager Router
Monitors hardware, VRAM, RAM, disk space, and installed audio models.
"""
import os
import shutil
import psutil
from fastapi import APIRouter
from backend.core.config import settings
from scripts.detect_hardware import get_gpu_info, get_system_memory

router = APIRouter(prefix="/api/system", tags=["system"])

@router.get("/hardware")
def get_live_hardware_status():
    gpu = get_gpu_info()
    ram_total, ram_free = get_system_memory()
    d_disk = shutil.disk_usage(str(settings.BASE_DIR))

    cpu_pct = psutil.cpu_percent(interval=None)
    ram_pct = psutil.virtual_memory().percent

    return {
        "cpu": {
            "percent": cpu_pct,
            "cores": psutil.cpu_count(logical=True)
        },
        "ram": {
            "total_gb": ram_total,
            "free_gb": ram_free,
            "percent": ram_pct
        },
        "gpu": gpu,
        "storage": {
            "free_gb": round(d_disk.free / (1024**3), 2),
            "total_gb": round(d_disk.total / (1024**3), 2)
        }
    }

@router.get("/models")
def get_installed_models():
    model_dir = settings.MODELS_DIR / "kokoro"
    kokoro_onnx = model_dir / "kokoro-v1.0.onnx"
    kokoro_voices = model_dir / "voices-v1.0.bin"
    matched = kokoro_onnx.exists() and kokoro_voices.exists()
    installed = matched

    return [
        {
            "id": "kokoro-82m",
            "name": "Kokoro-82M (Studio Production)",
            "family": "Kokoro",
            "installed": installed,
            "model_file": kokoro_onnx.name if installed else None,
            "matched_model_and_voices": matched,
            "size_mb": round((kokoro_onnx.stat().st_size + kokoro_voices.stat().st_size) / (1024*1024), 1) if installed else 0,
            "vram_requirement_mb": 300,
            "recommended_modes": ["Fast Preview", "Balanced Quality", "Studio Quality"]
        },
        {
            "id": "edge-neural",
            "name": "Neural Broadcast Engine",
            "family": "Neural Multi-Accent",
            "installed": False,
            "size_mb": 0,
            "vram_requirement_mb": 0,
            "recommended_modes": [],
            "reason": "Online service; unavailable in local-only production"
        },
        {
            "id": "qwen3-tts-0.6b",
            "name": "Qwen3-TTS 0.6B CustomVoice",
            "family": "Qwen3-TTS",
            "installed": False,
            "size_mb": 0,
            "vram_requirement_mb": 1600,
            "recommended_modes": [],
            "reason": "Provider is a placeholder; model weights and runtime are absent"
        }
    ]
