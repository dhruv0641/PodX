"""Shared local synthesis settings and checkpoint identity."""
import hashlib
import json
from typing import Any, Dict

from audio_engine.text_normalization import NORMALIZATION_VERSION


def speaking_speed(pace: float, voice: Dict[str, Any]) -> float:
    base = 1.30 if str(voice.get("language", "")).lower().startswith("hi") else 1.0
    return round(max(0.8, min(1.45, base * pace * voice.get("speed_factor", 1.0))), 3)


def checkpoint_name(episode_id: str, sequence_index: int, synthesis_text: str,
                    voice: Dict[str, Any], speed: float, emotion: str) -> str:
    payload = {
        "normalization": NORMALIZATION_VERSION,
        "segment_headroom": "peak-0.95-float-v1",
        "model_revision": "kokoro-v1.0",
        "text": synthesis_text,
        "provider": voice.get("preferred_provider", "kokoro"),
        "voice": voice.get("provider_voice_id"),
        "speed": speed,
        "emotion": emotion,
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True,
                                      ensure_ascii=False).encode("utf-8")).hexdigest()[:12]
    return f"seg_{episode_id}_{sequence_index:04d}_{digest}.wav"
